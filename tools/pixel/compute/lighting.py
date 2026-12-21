"""Link the filtered 95039 lighting passes into both compute kernels."""

import ctypes as ct
from hashlib import sha256
import re
import uuid


def require(ok, why):
    if not ok:
        raise ValueError(why)


def checked(path, digest):
    data = path.read_bytes()
    require(sha256(data).hexdigest() == digest, f"Unexpected version of {path}")
    return data


def replace_span(text, begin, end, code):
    require(text.count(begin) == text.count(end) == 1, f"Native pattern changed: {begin}")
    pos = text.index(begin)
    return text[:pos] + code + text[text.index(end, pos) :]


def nav_ranges(text):
    # 323.625 and up, tagged unit colours and special specular values are
    # monster carriers only. Do not dim native lights in a navigation export.
    require(text.count("5.196250e+02") == 2, "Changed high light range")
    return text.replace("5.196250e+02", "3.226250e+02")


def native_body(clean, mask, *, nav_only=False):
    """Replace the old divergent mask builder with the shared prepass.
    Each 32-bit mask covers consecutive verified exclusions. Beyond entry
    1023 the original scalar tests still process every light.
    """
    native = clean[
        clean.index("define internal void @engineLighting()") : clean.index("define void @main()")
    ]
    for bank, (loop, reg, dest, cursor, end) in enumerate(((3, 816, 5, 1, 983), (5, 1209, 10, 3, 1376))):
        q = f"quick{loop}"
        i = f"%dx.v32.r19.{cursor}"
        load = f"""  %{q}.word = lshr i32 {i}, 5
  %{q}.ix = and i32 %{q}.word, 31
  %{q}.addr = add i32 %{q}.ix, {bank * 32}
  %{q}.ptr = getelementptr [1024 x i32], [1024 x i32] addrspace(3)* {mask}, i32 0, i32 %{q}.addr
  %{q}.v = load i32, i32 addrspace(3)* %{q}.ptr, align 4
  %{q}.low = and i32 {i}, 31
  %{q}.bits = lshr i32 %{q}.v, %{q}.low
  %{q}.skip = and i32 %{q}.bits, 1
  %{q}.active = icmp ult i32 {i}, 1024
  %{q}.high = icmp ne i32 %{q}.skip, 0
  %{q}.omit = and i1 %{q}.active, %{q}.high
  br i1 %{q}.omit, label %nav{loop}.skip, label %{q}.scalar
{q}.scalar:
  %{q}.src = add i32 %{reg}, 0
"""
        advance = f"""  %{q}.not = xor i32 %{q}.bits, -1
  %{q}.first = call i32 @dx.op.unaryBits.i32(i32 32, i32 %{q}.not)
  %{q}.span = call i32 @dx.op.binary.i32(i32 40, i32 %{q}.first, i32 32)
  %nav{loop}.delta = select i1 %{q}.omit, i32 %{q}.span, i32 1
"""
        native = replace_span(native, f"  %{q}.phase =", f"  %{reg+1} = call ", load)
        native = replace_span(native, f"\n{q}.mark:", f"\nnav{loop}.skip:", "")
        native = native.replace(f"label %{q}.advance", f"label %nav{loop}.skip")
        native = native.replace(f"label %{q}.mark", f"label %if{dest}.then")
        native = replace_span(native, f"  %{q}.upper =", f"  %{end} = add i32 ", advance)
        if not nav_only:
            # Only radii 2, 3 and exact .625 fractions can match this filter.
            # Four-row records still pass through the separate quality filter.
            label = "if5.then" if bank == 0 else "lamp.range"
            frac = reg + 9
            key = f"  %g{bank}.redok ="
            require(native.count(key) == 1 and f"%{frac} = fcmp fast oeq" in native, "BIN filter changed")
            native = native.replace(key, f"""  %{q}.maybe = or i1 %g{bank}.small, %{frac}
  br i1 %{q}.maybe, label %{q}.filter, label %{label}
{q}.filter:
""" + key)
    require(
        all(
            s not in native
            for s in ["barrier", "quickMask", "flattenedThreadId", ".advance", ".mark:"]
        ),
        "Native layer still uses group synchronization",
    )
    require(
        native.count("call void @dx.op.bufferStore.i32(") == 18
        and "br i1 %lamp.skip, label %nav5.skip, label %if10.then" in native,
        "Unexpected native filter",
    )
    if nav_only:
        native = nav_ranges(native)
        for i, reg in enumerate((828, 1221)):
            native = replace_span(native, f"  %g{i}.lo =", f"  %{reg+1} =",
                                  f"  %{reg} = or i1 false, %g{i}.known\n")
        native = replace_span(native, "  br i1 %1254, label %lamp.range", "\nnav5.skip:",
                              "  br i1 %1254, label %if10.then, label %nav5.skip\n")
    else:
        # The checked IR predates the dedicated cow code. Keep the original
        # ratio tolerances, including the fallback without a specular tag.
        limit = "float %lamp.rgb.index, 173.0"
        require(native.count(limit) == 1, "BIN monster colour range changed")
        native = native.replace(limit, "float %lamp.rgb.index, 174.0")
    return native.replace("() {\n", "() alwaysinline {\n")


HANDLE = re.compile(
    r"(@dx\.op\.createHandle\(i32 57, i8 )(\d+)(, i32 )(\d+)(, i32 )(\d+)(, i1 false\))"
)


def resources(text):
    return {(m[2], m[6]): m[4] for m in HANDLE.finditer(text)}


def link_bin(raw, clean, *, nav_only=False):
    table = resources(raw)
    expected = {
        (str(t), str(slot))
        for t, slots in enumerate([[5, 8], [0, 1], [3, 10, 12]])
        for slot in slots
    }
    require(set(table) == expected, f"Bad resource list: {table}")
    (mask,) = re.findall(r'^(@"[^"]*\?cells@@[^"]*") = .*global \[1024 x i32\]', raw, re.M)
    native = HANDLE.sub(
        lambda m: m[1] + m[2] + m[3] + table[m[2], m[6]] + m[5] + m[6] + m[7],
        native_body(clean, mask, nav_only=nav_only)
    )
    # Resource handles must match the new shader, not the Clean-only range IDs.
    extra = []
    for row in clean.splitlines():
        if row.startswith("%dx.types.") and " = type " in row:
            name = row.partition(" =")[0]
            if name in native and name + " = type " not in raw:
                extra.append(row)
        if row.startswith("declare "):
            symbol = re.search(r"(@[^ (]+)\(", row)[1]
            if symbol + "(" not in native or re.search(
                r"^declare [^\n]*" + re.escape(symbol) + r"\(", raw, re.M
            ):
                continue
            attr = re.search(r" #(\d+)$", row)
            if attr:
                (flags,) = re.findall(r"^attributes #" + attr[1] + r" = \{ (.*?) \}", clean, re.M)
                row = row[: attr.start()] + " " + flags
            extra.append(row)
    token = "define void @main() {"
    require(raw.count(token) == 1, "entry missing")
    stub = re.search(r"^define internal fastcc void ([^\n]+nativePass[^\n]+)\(\).*?^\}", raw, re.M | re.S)
    require(stub, "Missing native pass")
    call = "call fastcc void " + stub[1] + "()"
    require(raw.count(call) == 1, "Expected exactly one native pass")
    raw = raw.replace(stub[0], "").replace(call, "call void @runLightingOnce()")
    return raw.replace(token, "\n".join(extra) + "\n" + native + token)


def inline(ir, sdk):
    """Run DXC always-inline so both driver paths see a single main body."""
    P, U, ref = ct.c_void_p, ct.c_uint32, ct.byref
    lib = ct.WinDLL(str(sdk / "dxcompiler.dll"))
    keep = []

    def check(hr):
        if hr:
            raise RuntimeError(f"DXC HRESULT 0x{hr & 0xffffffff:08X}")

    def method(obj, index, result, *args):
        ptr = ct.cast(obj, ct.POINTER(ct.POINTER(P)))[0][index]
        return ct.WINFUNCTYPE(result, P, *args)(ptr)

    def create(clsid, iid):
        ptr = P()
        check(lib.DxcCreateInstance(uuid.UUID(clsid).bytes_le, uuid.UUID(iid).bytes_le, ref(ptr)))
        keep.append(ptr)
        return ptr

    try:
        library = create(
            "6245d6af-66e0-48fd-80b4-4d271796748c", "e5204dc7-d18c-4c3c-bdfb-851673980fe7"
        )
        opt = create("ae2cd79f-cc22-453f-9b6b-b124e7a5204c", "25740E2E-9CBA-401B-9119-4FB42F39F270")
        data = ir.encode("utf8")
        buf, mod, text = P(), P(), P()
        check(method(library, 6, U, P, U, U, P)(library, data, len(data), 65001, ref(buf)))
        keep.append(buf)
        # Coalesce repeated addresses and remove dead instructions after linking.
        passes = (ct.c_wchar_p * 4)("-always-inline", "-early-cse", "-dce", "-S")
        hr = method(opt, 5, U, P, P, U, P, P)(opt, buf, passes, len(passes), ref(mod), ref(text))
        keep.extend([mod, text])
        check(hr)
        require(text.value, "DXC returned no IR")
        return (
            ct.string_at(method(text, 3, P)(text), method(text, 4, ct.c_size_t)(text))
            .decode()
            .strip("\0")
        )
    finally:
        for obj in reversed(keep):
            if obj:
                method(obj, 2, U)(obj)


def validate(ir):
    definitions = re.findall(r"^define .*", ir, re.M)
    require(
        len(definitions) == 1 and "@main(" in definitions[0], f"Non-inlined code: {definitions}"
    )
    for line in ir.splitlines():
        if re.search(r"\bcall\s", line.split(";")[0]):
            require(re.search(r"@(?:dx\.op\.|llvm\.)[^ (]+\(", line), f"Non-inlined call {line}")


def three_row_radius(text):
    # Row 0.w carries the radius. Row 1.w retains native attenuation.
    lo = text.index("  %464 = fcmp")
    hi = text.index("  %497 = fcmp")
    require(text[lo:hi].count("%454") == 10, "Unexpected low-radius comparisons")
    return text[:lo] + text[lo:hi].replace("%454", "%437") + text[hi:]


def navigation_grid(clean):
    """Retain the stock Grid dispatch and colour outputs, without an M packet."""
    text = nav_ranges(three_row_radius(clean))
    # Strip monster tests. Split the remaining four-row exclusions across
    # the two existing skip edges, preserving the native accumulator phis.
    text = replace_span(text, "  %110 =", "  %181 =", "  br label %if1.end\nif1.end:\n")
    text = replace_span(text, "  %193 =", "  %194 =", """  %continue = icmp eq i32 %192, 0
  br i1 %continue, label %if3.then, label %if3.end
if3.then:
  %193 = fcmp fast oge float %109, 1.286250e+02
""")
    for first, last, label in [(223, 264, 4), (497, 538, 8)]:
        text = replace_span(text, f"  %{first} =", f"  br i1 %{last},",
                            f"  br label %if{label}.end\nif{label}.end:\n"
                            f"  %{last} = icmp eq i32 %{first-1}, 0\n")
    # The converted IR uses sequential numeric IDs; name them before assembly
    # so that the omitted instructions leave no holes in the numbering.
    text = re.sub(r"%(\d+)\b", r"%r\1", text)
    text = re.sub(r"^declare .+@dx\.op\.tempReg.+$", "", text, flags=re.M)
    return 'target triple = "dxil-ms-dx"\n' + text


def patch_native(source, table):
    text = source.split("define void @main() {")[1].split("\n}")[0]
    text = HANDLE.sub(lambda m: m[1] + m[2] + m[3] + table[m[2], m[6]] + m[5] + m[6] + m[7], text)

    def swap(before, after):
        nonlocal text
        require(text.count(before) == 1, f"Changed 95039 native IR: {before}")
        text = text.replace(before, after)

    # grid.hlsl validates both ranges against the view before any access.
    # A trimmed four-row list no longer ends at the first three-row record.
    swap("[ %86, %if0.end ]", "[ %a, %if0.end ]")
    swap("icmp uge i32 %dx.v32.r15.0, %96", "icmp uge i32 %dx.v32.r15.0, %b")
    swap("i32 126, i32 %dx.v32.r7.0)", "i32 126, i32 %c)")
    swap("icmp uge i32 %dx.v32.r21.0, %430", "icmp uge i32 %dx.v32.r21.0, %d")
    text = three_row_radius(text)
    text, changed = re.subn(
        r"call i32 @dx.op.threadId.i32\(i32 93, i32 (\d)\)",
        lambda m: "add i32 0, %" + "xyz"[int(m[1])],
        text,
    )
    require(changed == 18, "Unexpected Grid thread IDs")
    (store,) = re.findall(
        r"^  call void @dx\.op\.textureStore\.f32\(i32 67, %dx.types.Handle %4, .*?i8 15\)",
        text,
        re.M,
    )
    require("float %dx.v32.r23.0, i8 15" in store, "Native U7 output changed")
    swap(
        store,
        "  %p1.keepW = fcmp oeq float %marker, 1.2345625e+04\n"
        "  %p1.alpha = select i1 %p1.keepW, float %dx.v32.r23.0, float %marker\n"
        + store.replace("%dx.v32.r23.0", "%p1.alpha"),
    )
    return text


def link_grid(ir, native):
    limit = "fcmp fast oge float 1.730000e+02, %175"
    require(native.count(limit) == 1, "Grid monster colour range changed")
    native = native.replace(limit, limit.replace("1.730000", "1.740000"))
    table = resources(ir)
    expected = {
        (str(t), str(slot))
        for t, slots in enumerate([[8], [4, 5, 6, 7], [2, 3, 10, 12]])
        for slot in slots
    }
    require(set(table) == expected, f"Unexpected resources: {table}")
    body = patch_native(native, table)
    stub = re.search(
        r"^(define internal fastcc void [^\n]+lighting[^\n]+\)):? #\d+ \{.*?^\}", ir, re.M | re.S
    )
    require(
        stub and stub[1].endswith("(i32 %x, i32 %y, i32 %z, float %marker, i32 %a, i32 %b, i32 %c, i32 %d)"),
        "Missing DXIL hook",
    )
    ir = ir[: stub.start()] + stub[1] + " alwaysinline {" + body + "\n}" + ir[stub.end() :]
    extra = []
    for line in native.splitlines():
        if not line.startswith("declare "):
            continue
        symbol = re.search(r"(@[^ (]+)\(", line)[1]
        if symbol + "(" in body and not re.search(
            r"^declare [^\n]*" + re.escape(symbol) + r"\(", ir, re.M
        ):
            extra.append(line.split(" #")[0])
    ir = ir.replace("define void @main() {", "\n".join(extra) + "\ndefine void @main() {")
    return ir

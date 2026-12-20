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


def native_body(clean, *, nav_only=False):
    """Keep original light tests and tile math. Replace batched lookahead with
    the identical single-item classification so z=0 never enters a barrier.
    The old 32-lane quickMask cannot be shared inside a divergent 128-lane group.
    """
    native = clean[
        clean.index("define internal void @engineLighting()") : clean.index("define void @main()")
    ]
    for loop, reg, head, then in [(3, 816, 817, 5), (5, 1212, 1213, 10)]:
        q = f"quick{loop}"
        native = replace_span(
            native, f"  %{q}.phase =", f"  %{head} = call ", f"  %{q}.src = add i32 %{reg}, 0\n"
        )
        native = replace_span(native, f"\n{q}.mark:", f"\nnav{loop}.skip:", "")
        native = native.replace(f"label %{q}.advance", f"label %nav{loop}.skip")
        native = native.replace(f"label %{q}.mark", f"label %if{then}.then")
        native = replace_span(
            native,
            f"  %{q}.upper =",
            f"  %{986 if loop==3 else 1382} = add i32 ",
            f"  %nav{loop}.delta = add i32 0, 1\n",
        )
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
        for i, reg in enumerate((831, 1227)):
            native = replace_span(native, f"  %g{i}.lo =", f"  %{reg+1} =",
                                  f"  %{reg} = or i1 false, %g{i}.known\n")
        native = replace_span(native, "  br i1 %1260, label %lamp.range", "\nnav5.skip:",
                              "  br i1 %1260, label %if10.then, label %nav5.skip\n")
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
    native = HANDLE.sub(
        lambda m: m[1] + m[2] + m[3] + table[m[2], m[6]] + m[5] + m[6] + m[7],
        native_body(clean, nav_only=nav_only)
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
    return raw.replace(
        token, "\n".join(extra) + "\n" + native + token + "\n  call void @runLightingOnce()"
    )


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
        passes = (ct.c_wchar_p * 2)("-always-inline", "-S")
        hr = method(opt, 5, U, P, P, U, P, P)(opt, buf, passes, 2, ref(mod), ref(text))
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
    lo = text.index("  %467 = fcmp")
    hi = text.index("  %503 = fcmp")
    require(text[lo:hi].count("%457") == 11, "Unexpected low-radius comparisons")
    return text[:lo] + text[lo:hi].replace("%457", "%440") + text[hi:]


def navigation_grid(clean):
    """Retain the stock Grid dispatch and colour outputs, without an M packet."""
    text = nav_ranges(three_row_radius(clean))
    # Strip monster tests. Split the remaining four-row exclusions across
    # the two existing skip edges, preserving the native accumulator phis.
    text = replace_span(text, "  %110 =", "  %181 =", "  br label %if1.end\nif1.end:\n")
    text = replace_span(text, "  %196 =", "  %197 =", """  %continue = icmp eq i32 %195, 0
  br i1 %continue, label %if3.then, label %if3.end
if3.then:
  %196 = fcmp fast oge float %109, 1.286250e+02
""")
    for first, last, label in [(226, 267, 4), (503, 544, 8)]:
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

    # Guard both loops when b2 requests a range outside the T8 view.
    swap(
        "entry:",
        """entry:
  %p1.valid = icmp ne i32 %safe, 0""",
    )
    for load, count, stop, cursor in [
        (95, 96, 97, "%dx.v32.r15.0"),
        (432, 433, 434, "%dx.v32.r21.0"),
    ]:
        check = f"  %{stop} = icmp uge i32 {cursor}, %{count}"
        swap(
            check,
            f"  %p1.limit{load} = select i1 %p1.valid, i32 %{count}, i32 0\n"
            + check.replace(f"%{count}", f"%p1.limit{load}"),
        )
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
        stub and stub[1].endswith("(i32 %x, i32 %y, i32 %z, float %marker, i32 %safe)"),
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

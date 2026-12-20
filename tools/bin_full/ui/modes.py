"""Specialize the BIN UI for a portable export without compiling on import."""

from pathlib import Path


def _read(name):
    return (Path(__file__).resolve().parent.parent / name).read_text(encoding="utf-8")


def _section(text, start, end):
    a = text.index(start)
    return text[a:text.index(end, a)]


def _navigation(ui, head, runs, widths, s):
    # Replace the Chinese Full build's two tables with the ones used by
    # the sprite and BIN placement pass for this exact profile.
    ui = ui.replace(_section(ui, "#define ADAPTIVE_TEXT", "// Proportional captions"),
                    runs + "\n")
    if s["mode"] in ("Head", "Feet"):
        # Reuse the fixed panel and guide decoder, but never its T48 reader.
        guide = (_section(head, "static const uint WF_CAPACITY", "Texture3D<float4> volume")
                 + _section(head, "int2 pairOf", "// The generated caption"))
        ui = ui.replace(_section(ui, "struct Target{", "static const uint WAYPOINT_ID"), guide)
        y = (0.347 if s["mode"] == "Head" else 0.597) + s["offsetY"] / 1000
        drawing = head[head.index("// Allow 28 design pixels"):]
        return f"#define PANEL_Y {y:.6f}\n" + ui[:ui.index("static const uint4 captionSizes")] + drawing
    if s["mode"] == "Map":
        ui = ui.replace("n%1024,n/1024", "n%896,n/896")
    return ui.replace(_section(ui, "static const uint4 captionSizes", "static const float magnify"),
                      widths + "\n")


def source(s, head, runs, widths, navigation, monster, read=_read):
    """Return a self-contained ps_5_0 source for navwatch's in-memory compiler."""
    flags = dict(
        CUSTOM_UI=1,
        MAP_MODE=int(s["mode"] == "Map"),
        PANEL_MODE=int(s["mode"] in ("Head", "Feet")),
        DRAW_MONSTERS=int(s["monsters"]),
        DIAGNOSTICS=int(s["diagnostics"]),
    )
    if s["mapScale"] != 100:
        flags["MAP_SCALE"] = f"{s['mapScale'] / 100:.4f}"
    ui = "".join(f"#define {name} {value}\n" for name, value in flags.items())
    ui += read("ui/full.hlsl")
    nav = _navigation(read("ui/navigation.hlsli"), head, runs, widths, s)
    for name, data in (
        ("transport", read("ui/transport.hlsli")),
        ("markers", read("ui/markers.hlsli") if s["monsters"] else ""),
        ("navigation", nav),
    ):
        ui = ui.replace(f'#include "{name}.hlsli"', data)
    ui = navigation(ui, s)
    return monster(ui, s) if s["monsters"] else ui

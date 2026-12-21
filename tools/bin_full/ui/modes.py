"""Specialize the BIN UI for a portable export without compiling on import."""

from pathlib import Path


def _read(name):
    return (Path(__file__).resolve().parent.parent / name).read_text(encoding="utf-8")


def _section(text, start, end):
    a = text.index(start)
    return text[a:text.index(end, a)]


def panel_y(s):
    return (0.347 if s["mode"] == "Head" else 0.597) + s["offsetY"] / 1000


def panel_scale(s):
    return s["panelScale"] * s["contentScale"] / 10000


def compact_panel(s):
    # panel.hlsli draws <=4 rows of 30px. Their centers span -2.5 to
    # +0.5 pitches. Keep 4px of margin in the half-height HUD (+/-270).
    # Preserve the horizontal extent to retain native edge rasterization.
    if s["mode"] not in ("Head", "Feet"):
        return False
    y = (panel_y(s) - .5) * 1080
    pitch, scale = 30 + s["rowGap"], panel_scale(s)
    top = 6.5 if s.get("columns", 2) == 1 else 2.5
    return y - (top * pitch + 15) * scale >= -266 and y + (.5 * pitch + 15) * scale <= 266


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
        y = panel_y(s)
        drawing = head[head.index("// Allow 28 design pixels"):]
        return f"#define PANEL_Y {y:.6f}\n" + ui[:ui.index("static const uint4 captionSizes")] + drawing
    return ui.replace(_section(ui, "static const uint4 captionSizes", "static const float magnify"),
                      widths + "\n")


def source(s, head, runs, widths, navigation, monster, read=_read):
    """Return a self-contained ps_5_0 source for navwatch's in-memory compiler."""
    flags = dict(
        CUSTOM_UI=1,
        MAP_MODE=int(s["mode"] == "Map"),
        PANEL_MODE=int(s["mode"] in ("Head", "Feet")),
        COMPACT_PANEL=int(compact_panel(s)),
        DRAW_MONSTERS=int(s["monsters"]),
        DIAGNOSTICS=int(s["diagnostics"]),
    )
    if s["mapScale"] != 100:
        flags["MAP_SCALE"] = f"{s['mapScale'] / 100:.4f}"
    if s["contentScale"] != 100:
        flags["CONTENT_SCALE"] = f"{s['contentScale'] / 100:.4f}"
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

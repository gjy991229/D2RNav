"""Compile the editable target lists for the native shader passes."""
from pathlib import Path

if __package__:
    from .captions import CONFIG, WAYPOINT, LABELS, RESERVED, labels, read_table
else:
    from captions import CONFIG, WAYPOINT, LABELS, RESERVED, labels, read_table


def point(values, key):
    if not isinstance(values, list) or len(values) != 2 or any(
            type(v) is not int or not 0 <= v <= 2048 for v in values):
        raise ValueError(f"Invalid local coordinates at {key}: {values}")
    return f"int2({values[0]},{values[1]})"


def display_order(row, selected, area):
    """Keep omitted doors available to the scene validator, even with no HUD."""
    if not isinstance(selected, list) or any(type(v) is not int or not v for v in selected):
        raise ValueError(f"Area {area}: expected a list of visible IDs")
    remaining = list(row)
    ordered = []
    for target in selected:
        for i, item in enumerate(remaining):
            if (item[0] if isinstance(item, list) else item) == target:
                ordered.append(remaining.pop(i))
                break
        else:
            raise ValueError(f"Area {area}: no remaining destination with ID {target}")
    return ordered + remaining, (1 << len(row)) - (1 << len(selected))


def targets(config=CONFIG, selection=None):
    rows = read_table(config / "targets.json")
    if rows.keys() != set(range(1, 137)):
        raise ValueError("Expected exactly one target list per area 1..136")
    names = labels(config=config)
    orders = [bytes(8)]
    anchors = []
    visible = read_table(Path(selection)) if selection is not None else {}
    if not visible.keys() <= rows.keys():
        raise ValueError("Display overrides must use area IDs 1..136")
    hidden = []
    for area in range(1, 137):
        row = rows[area]
        if not isinstance(row, list) or len(row) > 8:
            raise ValueError(f"Area {area}: expected at most eight targets")
        ids, fixed = [], []
        if area in visible:
            row, mask = display_order(row, visible[area], area)
            if mask:
                hidden.append(f" if(level=={area})return {mask}u;")
        for slot, item in enumerate(row):
            target = item
            if isinstance(item, list) and item:
                target = item[0]
                pos = point(item[1:], area)
                if target == WAYPOINT:
                    fixed.append(f"markWaypoint({pos});")
                else:
                    bank = "pins" if slot < 4 else "extraPins"
                    fixed.append(f"if(all({pos}<=span)){bank}[{slot % 4}]=pack({pos})+1;")
            if (type(target) is not int or not 0 <= target < LABELS
                    or (target and not names[target]) or (not target and isinstance(item, list))):
                raise ValueError(f"Area {area}: missing or invalid target ID {target!r}")
            ids.append(target)
        if ids.count(WAYPOINT) > 1:
            raise ValueError(f"Area {area}: duplicate waypoint")
        orders.append(bytes(ids).ljust(8, b"\0"))
        if fixed:
            anchors.append(f" if(area=={area}){{{''.join(fixed)}return;}}")

    def word(row):
        return f"0x{int.from_bytes(row, 'little'):08x}u"

    # Keep route IDs as immediate operands on Radeon, including custom orders.
    def route_tree(rows, start=0):
        if all(row == rows[0] for row in rows):
            return word(rows[0])
        mid = len(rows) // 2
        left = route_tree(rows[:mid], start)
        right = route_tree(rows[mid:], start + mid)
        return f"(id<{start + mid}u?{left}:{right})"

    lines = [f"static const uint WAYPOINT_ID={WAYPOINT};",
             "uint routeIds(uint id){", f" return {route_tree([row[:4] for row in orders])};", "}",
             "uint tailIds(uint id){"]
    for area, row in enumerate(orders):
        if any(row[4:]):
            lines.append(f" if(id=={area})return {word(row[4:])};")
    lines += [" return 0;", "}", "uint hiddenTargets(uint level){", *hidden,
              " return 0;", "}", "void fixedTargets(){", *anchors, "}"]
    for kind in ("maze", "jungle"):
        offsets = read_table(config / f"{kind}_waypoints.json")
        lines.append(f"int2 {kind}WaypointOffset(uint def){{")
        for key, coords in offsets.items():
            if not 0 < key <= 65535:
                raise ValueError(f"Invalid {kind} room ID {key}")
            lines.append(f" if(def=={key})return {point(coords, key)};")
        lines += [" return -1;", "}"]
    return "\n".join(lines) + "\n"

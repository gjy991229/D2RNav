"""Lightweight live layout sketch. Nothing from this canvas is written into the mod."""

import random
from functools import lru_cache
from math import cos, sin

from PIL import Image, ImageColor, ImageDraw, ImageFont

if __package__:
    from . import navwatch as nw
else:
    import navwatch as nw


@lru_cache(maxsize=80)
def font(size, lang, face=None):
    fallback = "malgun.ttf" if lang == "koKR" else "msyh.ttc"
    if face:
        # Match the exported navigation font. Imported IDs are never paths.
        path = nw.typeface._catalog().get(face, (nw.typeface.SYSTEM / fallback,))[0]
    else:
        path = nw.typeface.SYSTEM / ("malgunbd.ttf" if lang == "koKR" else "msyhbd.ttc")
    return ImageFont.truetype(str(path), size)


@lru_cache(maxsize=3)
def scene(w, h):
    rnd = random.Random(32)
    img = Image.new("RGB", (w, h), "#101519")
    d = ImageDraw.Draw(img)
    unit = h / 18
    for j in range(-21, 22):
        for i in range(-17, 18):
            x = w * 0.5 + (2 * i + j % 2) * unit
            y = h * 0.5 + j * unit * 0.5
            t = rnd.randint(15, 25)
            pts = [
                (x - unit, y),
                (x, y - unit * 0.5),
                (x + unit, y),
                (x, y + unit * 0.5),
            ]
            d.polygon(pts, (t, t + 5, t + 8), outline=(15, 19, 22))
            d.line(pts[:3], fill=(t + 7, t + 11, t + 13))
    shade = (
        Image.radial_gradient("L")
        .resize((w, h))
        .point(lambda v: min(215, int(v * 0.82)))
    )
    return Image.composite(Image.new("RGB", (w, h), "#090d11"), img, shade)


def render(s, width, height, showmap=True, home="center", guides=True, focus=None):
    s = nw.effective(s)
    w = max(width, 400)
    h = max(height, 225)
    k = h / 1080
    img = scene(w, h).copy()
    ink = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(ink)
    lang = s["language"]
    cx = w / 2
    cy = h / 2

    def tint(c, a=1):
        return (*ImageColor.getrgb(c), int(255 * a))

    def point(x, y, r, c):
        d.ellipse((x - r, y - r, x + r, y + r), fill=c)

    def plate(x, y, txt, col, alpha=1, sz=21, bg=0.74, face=None):
        f = font(max(10, round(sz * k)), lang, face)
        tw = f.getlength(txt) / 2 + 5
        th = max(8, sz * k * 0.7 + 2)
        x = min(w - tw, max(tw, x))
        y = min(h - th, max(th, y))
        d.rounded_rectangle(
            (x - tw, y - th, x + tw, y + th),
            radius=3,
            fill=(5, 8, 13, int(255 * alpha * bg)),
        )
        d.text((x, y), txt, font=f, fill=tint(col, alpha), anchor="mm")

    mx, my = (
        (cx, cy)
        if home == "center"
        else (w * (1 / 6 if home == "left" else 5 / 6), h / 6)
    )
    mini = home != "center"
    scale = k * (0.5 if mini else 1)
    if showmap:

        def iso(x, y):
            return mx + (x - y) * scale * 26, my + (x + y) * scale * 13

        polygon = [
            (-11, -3),
            (-7, -3),
            (-7, -7),
            (-3, -7),
            (-3, -10),
            (4, -10),
            (4, -6),
            (8, -6),
            (8, -3),
            (12, -3),
            (12, 3),
            (9, 3),
            (9, 7),
            (5, 7),
            (5, 10),
            (-2, 10),
            (-2, 7),
            (-7, 7),
            (-7, 3),
            (-11, 3),
        ]
        path = [iso(x, y) for x, y in polygon]
        d.polygon(path, fill=(53, 70, 77, 68))
        for wall in [
            polygon + polygon[:1],
            [(-7, -3), (-3, -3), (-3, -7)],
            [(-2, 7), (-2, 3), (0, 3)],
            [(2, 3), (5, 3), (5, 7)],
            [(8, -3), (4, -3), (4, -6)],
            [(-7, 3), (-5, 3), (-5, 1)],
            [(9, 3), (8, 3), (8, 1)],
            [(-2, -10), (-2, -8)],
        ]:
            line = [iso(x, y) for x, y in wall]
            d.line(
                line,
                fill=(154, 175, 180, 130),
                width=max(1, round(k * 4)),
                joint="curve",
            )
            d.line([(x, y - 2) for x, y in line], fill=(196, 215, 201, 76))
        d.line(
            [(mx - 7, my), (mx, my - 4), (mx + 7, my), (mx, my + 4), (mx - 7, my)],
            fill="#76e0f0",
            width=2,
        )
        if s["monsters"]:
            a = s["monsterAlpha"] / 100
            f = scale * s["mapScale"] / 100
            rng = random.Random(47)
            if s["dots"]:
                for group, (gx, gy) in enumerate(
                    [(-197, -12), (161, 78), (55, -104), (-20, 128)]
                ):
                    for _ in range(6):
                        x = mx + (gx + rng.randint(-54, 54)) * f
                        y = my + (gy + rng.randint(-33, 33)) * f
                        color = (
                            s["dotColor"]
                            if s["markerTint"]
                            else (
                                ["#57dfff", "#d794ff", "#ff7658", "#9cdf7a"][group]
                                if s["classColors"]
                                else "#13ffff"
                            )
                        )
                        r = max(1.6, s["dotSize"] * 0.056 * f)
                        point(x, y, r + 1, tint("#060d19", a))
                        point(x, y, r, tint(color, a))
            bx, by = mx - 107 * f, my - 79 * f
            if s["crowns"] and s["eliteDots"]:
                color = s["crownColor"] if s["markerTint"] else (
                    "#57dfff" if s["classColors"] else "#13ffff"
                )
                point(bx, by, max(2, s["dotSize"] * .056 * f), tint(color, a))
            elif s["crowns"]:
                u = max(0.39, f * s["crownSize"] / 100)
                d.polygon(
                    [
                        (bx + x * u, by + y * u)
                        for x, y in [
                            (-13, -8),
                            (-6, 0),
                            (0, -13),
                            (6, 0),
                            (13, -8),
                            (9, 9),
                            (-9, 9),
                        ]
                    ],
                    fill=tint(s["crownColor"] if s["markerTint"] else "#ffc74f", a),
                )
            parts = {
                "zhCN": ["恶", "(审)", "诅电", "火冰"],
                "enUS": ["D", "(Cv)", "Cu Lt", "Fi Co"],
                "koKR": ["악", "(선)", "저전", "화냉"],
            }[lang]
            if not s["auraMask"] & 2:
                parts[1] = ""
            for i, key, masks in [(2, "affixMask", (1, 16)), (3, "immuneMask", (4, 16))]:
                cells = parts[i].split() if lang == "enUS" else list(parts[i])
                parts[i] = (" " if lang == "enUS" else "").join(
                    v for v, bit in zip(cells, masks) if s[key] & bit
                )
            title = (parts[0] if s["family"] else "") + (parts[1] if s["auras"] else "")
            affixes = parts[2] if s["affixes"] else ""
            immunities = parts[3] if s["immunities"] else ""
            words = " | ".join(filter(None, (title, affixes, immunities)))
            if words:
                plate(bx, by - 31 * f, words, "#ffc879", a, 19, s["monsterPlate"] / 100)
            x, y = mx + 222 * f, my - 48 * f
            if s["bosses"]:
                point(
                    x,
                    y,
                    max(4, 10 * f),
                    tint(s["bossColor"] if s["markerTint"] else "#fe7849", a),
                )
                point(x, y, 2, tint("#411918", a))
            if s["names"] and s["dangerNames"]:
                plate(
                    mx - 169 * f, my + 62 * f,
                    {"zhCN": "电鬼", "enUS": "Soul", "koKR": "영혼"}[lang],
                    "#acdcff", a, 19, s["monsterPlate"] / 100,
                )
            if s["names"] and s["bossNames"]:
                plate(
                    x,
                    y + 27 * f,
                    {"zhCN": "墨菲斯托", "enUS": "Mephisto", "koKR": "메피스토"}[lang],
                    "#f8ce85",
                    a,
                    18,
                    s["monsterPlate"] / 100,
                )
    mode = s["mode"]
    rx = cx * s["rangeX"] * 0.01
    ry = cy * s["rangeY"] * 0.01
    floor = min(ry, cy - s["bottom"] * k)
    if mode == "Map":
        zoom = scale / 0.70 if mini else scale
        rx, ry = (285 * zoom, 143 * zoom) if mini else (428 * zoom, 253 * zoom)
        floor = ry
        cx, cy = mx, my
    if guides and mode in ("Full", "Map") and not (mode == "Map" and not showmap):
        if mode == "Full":
            d.rectangle((0, h - s["bottom"] * k, w, h), fill=(168, 112, 41, 19))
        for x in range(int(cx - rx), int(cx + rx), 9):
            for y in (cy - ry, cy + floor):
                d.line((x, y, x + 4, y), fill=(232, 183, 108, 124))
        for y in range(int(cy - ry), int(cy + floor), 9):
            for x in (cx - rx, cx + rx):
                d.line((x, y, x, y + 4), fill=(232, 183, 108, 124))
    labels = nw.label_table(s)
    pts = [
        (focus or 81, -0.86, -0.43),
        (167, 0.36, -0.44),
        (166, 0.92, 0.23),
        (92, -0.39, 0.94),
        (94, -0.11, 0.035),
    ]
    pts = [
        (i, x, y)
        for i, x, y in pts
        if i not in s["hidden"]
        and (i != 167 or s["waypoints"])
        and (i != 92 or s["approximate"])
        and (i != 94 or s["arrived"])
    ]
    a = s["navAlpha"] / 100

    def marker(x, y, theta, col, near, u):
        if not s["arrows"]:
            return
        r = max(3.7, 12 * u * s["markerScale"] / 100)
        verts = (
            [(1, 0), (0, 1), (-1, 0), (0, -1)]
            if near
            else [(1, 0), (-0.72, -0.66), (-0.29, 0), (-0.72, 0.66)]
        )
        poly = [
            (
                x + r * (j * cos(theta) - b * sin(theta)),
                y + r * (b * cos(theta) + j * sin(theta)),
            )
            for j, b in verts
        ]
        if near:
            d.line(poly + poly[:1], fill=tint(col, a), width=2)
        else:
            d.polygon(poly, fill=tint(col, a))

    import math

    for j, (i, x, y) in enumerate(pts):
        col = s[
            "arrivedColor"
            if i == 94
            else "waypointColor"
            if i == 167
            else "goalColor"
            if i >= 140
            else "normalColor"
        ]
        col = s["targetColors"].get(str(i), col)
        if mode == "Map" and not showmap:
            break
        if mode in ("Head", "Feet"):
            u = k * s["panelScale"] / 100
            xx = (
                w * (0.5 + s["offsetX"] / 1000)
                + ((j % 2) - 0.5) * (196 + s["colGap"]) * u
            )
            yy = (
                h * ((0.347 if mode == "Head" else 0.597) + s["offsetY"] / 1000)
                + (j // 2 - 1) * (30 + s["rowGap"]) * u
            )
            if s["labels"]:
                plate(
                    xx,
                    yy,
                    labels[i],
                    col,
                    a,
                    s["fontSize"] * s["panelScale"] / 100,
                    s["plateAlpha"] / 100,
                    s["font"],
                )
            marker(
                xx - (88 * u if s["labels"] else 0),
                yy,
                math.atan2(y, x),
                col,
                i == 94,
                u,
            )
        else:
            dx = x * w
            dy = y * h
            pin = i == 94
            ratio = 1 if pin else max(abs(dx) / rx, abs(dy) / (ry if dy < 0 else floor))
            xx = cx + dx / ratio
            yy = cy + dy / ratio
            if s["labels"]:
                tx = (
                    xx
                    if pin
                    else xx
                    - (
                        math.copysign(91 * k, dx)
                        if abs(dx) / rx >= abs(dy) / (ry if dy < 0 else floor)
                        else 0
                    )
                )
                ty = yy + 36 * k if pin or dy < 0 else yy - 36 * k
                plate(tx, ty, labels[i], col, a, s["fontSize"], s["plateAlpha"] / 100, s["font"])
            marker(xx, yy, math.atan2(dy, dx), col, pin, k)
    if guides:
        y = h - 39 * k
        for j in range(8):
            x = w / 2 + (j - 3.5) * 45 * k
            d.rounded_rectangle(
                (x - 20 * k, y - 19 * k, x + 20 * k, y + 19 * k),
                2,
                fill="#1c2026",
                outline="#57534a",
            )
        for sign, color in [(-1, "#893333"), (1, "#254873")]:
            x = w / 2 + sign * 424 * k
            point(x, h - 101 * k, 85 * k, "#6a5740")
            point(x, h - 101 * k, 80 * k, "#14171b")
            point(x, h - 101 * k, 73 * k, color)
            point(x - 17 * k, h - 124 * k, 27 * k, (255, 255, 255, 30))
    return Image.alpha_composite(img.convert("RGBA"), ink).convert("RGB")

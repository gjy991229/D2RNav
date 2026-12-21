"""Lightweight live layout sketch. Nothing from this canvas is written into the mod."""

import random
import zipfile
from functools import lru_cache
from math import cos, sin

from PIL import Image, ImageColor, ImageDraw, ImageFont
from tools.bin_full.ui.build import DESCRIPTORS
from tools.display import advanced, monster_labels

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


@lru_cache(maxsize=1)
def _monster_glyphs():
    with zipfile.ZipFile(nw.ASSETS / "render.zip") as assets:
        return assets.read("glyphs.bin")


@lru_cache(maxsize=96)
def _sample(lang, title, value, hue, braid, size, plate, plate_color, frame_color):
    # Read the exported cells directly. This keeps long Latin names, original
    # Chinese strokes, and unsupported font errors consistent with the export.
    key = str(title)
    profile = monster_labels.DEFAULT_PROFILE | dict(
        language=lang, hiddenMonsterNames=[i for i in monster_labels.IDS if i != title],
        monsterLabels={lang: {key: value}}, monsterLabelColors={key: hue},
        monsterLabelFrames={key: braid}, monsterLabelSize=size,
    )
    monster_labels.validate(profile)
    rows = monster_labels.artwork(_monster_glyphs(), profile)
    lane = (DESCRIPTORS + title) * 4
    first, count = rows[lane + 2:lane + 4]
    picture = Image.new("RGBA", (count * 24 + 12, 36))
    ImageDraw.Draw(picture).rounded_rectangle(
        (2, 4, picture.width - 3, 31), radius=4, fill=(*ImageColor.getrgb(plate_color), round(255 * plate / 100))
    )
    rgb = ImageColor.getrgb(hue)
    for g in range(count):
        start = rows[(DESCRIPTORS + first + g) * 4]
        for i in range(24 * 24):
            sub = start + i
            code = (rows[sub // 8] >> (4 * (sub % 8))) & 15
            if not code:
                continue
            color = (3, 4, 7, 179) if code == 15 else (
                *(round(c * (code - 1) / 13) for c in rgb), 255
            )
            picture.putpixel((6 + 24 * g + i % 24, 6 + i // 24), color)
    if braid:
        frame = monster_labels.frame_image(count)
        if frame_color:
            overlay = Image.new("RGBA", frame.size, frame_color)
            overlay.putalpha(frame.getchannel("A"))
            frame = overlay
        picture.alpha_composite(frame)
    return picture


def title_sample(s, title):
    return _sample(s["language"], title, monster_labels.name(s, title),
                   monster_labels.color(s, title), monster_labels.framed(s, title),
                   s["monsterLabelSize"], s["monsterPlate"], s["monsterPlateColor"],
                   s["frameColor"] if s["frameTint"] else None)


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


@lru_cache(maxsize=32)
def _widest(face, labels):
    return max(face.getlength(t) for t in labels if t)


def render(s, width, height, showmap=True, home="center", guides=True, focus=None, area=None, status=None):
    s = nw.effective(s)
    if s["mode"] == "Map":
        s["navigation"] &= advanced.visible(s, "nav", home)
    s["navigation"] &= area not in advanced.hidden_areas(s) and (
        s["town"] or area not in (1, 40, 75, 103, 109)
    )
    w = max(width, 400)
    h = max(height, 225)
    k = h / 1080
    content = s["contentScale"] / 100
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

    def plate(x, y, txt, col, alpha=1, sz=21, bg=0.74, face=None, accents=None):
        sz *= advanced.monster_scale(s)/100 if accents else content
        f = font(max(10, round(sz * k)), lang, face)
        tw = f.getlength(txt) / 2 + 5 * content
        th = max(8, sz * k * 0.7 + 2 * content)
        x = min(w - tw, max(tw, x))
        y = min(h - th, max(th, y))
        d.rounded_rectangle(
            (x - tw, y - th, x + tw, y + th),
            radius=3 if accents or s["corners"]=="round" else 0 if s["corners"]=="square" else 2,
            fill=tint(s["monsterPlateColor" if accents else "plateColor"], alpha * bg),
        )
        if accents:
            start = x - f.getlength(txt) / 2
            for part, hue in accents:
                d.text((start, y), part, font=f, fill=tint(hue, alpha), anchor="lm")
                start += f.getlength(part)
        else:
            opacity = alpha*s["labelAlpha"]/100
            if s["shadow"]:
                d.text((x+1,y+1), txt, font=f, fill=tint(s["effectColor"],opacity*.72), anchor="mm")
            d.text((x, y), txt, font=f, fill=tint(col, opacity), anchor="mm",
                   stroke_width=int(s["outline"]), stroke_fill=tint(s["effectColor"],opacity))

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
        if status and s["diagnostics"]:
            dx = s["statusWidth"] * scale / 2
            top = my + s["statusY"] * scale
            d.rectangle((mx-dx, top, mx+dx, top+s["statusHeight"]*scale),
                        fill=tint(s[status], s["diagnosticAlpha"]/100))
        if s["monsters"] and advanced.visible(s, "mob", home):
            a = s["monsterAlpha"] / 100
            f = scale * s["mapScale"] / 100
            artwork = f * advanced.monster_scale(s)/100
            rng = random.Random(47)
            regular = a * s["dotAlpha"] / 100
            elite = a * s["crownAlpha"] / 100
            boss = a * s["bossAlpha"] / 100
            if s["dots"]:
                for group, (gx, gy) in enumerate(
                    [(-197, -12), (161, 78), (55, -104), (-20, 128)]
                ):
                    for index in range(6):
                        x = mx + (gx + rng.randint(-54, 54)) * f
                        y = my + (gy + rng.randint(-33, 33)) * f
                        r = max(1.6, s["dotSize"] * 0.056 * artwork)
                        if advanced.tinted(s, "dot"):
                            point(x, y, r, tint(s["dotColor"], regular))
                        elif s["classColors"] and group:
                            shade = ("magic", "physical", "fire", "lightning", "cold", "poison")[(group*2+index)%6]
                            point(x, y, r+1, tint(s["rimColor"], regular))
                            point(x, y, r, tint(s[shade+"Color"], regular))
                        else:
                            for layer, radius in (("outer", 1), ("middle", .72), ("inner", .48), ("core", .38)):
                                point(x, y, r*radius, tint(s[layer+"Color"], regular))
            if s["cowCache"]:
                r = max(2, s["cowSize"] * .044 * artwork)
                for dx, dy in [(-292, 78), (-271, 70), (-279, 99), (-247, 98)]:
                    x, y = mx + dx*f, my + dy*f
                    d.ellipse((x-r, y-r, x+r, y+r),
                              outline=tint(s["cowColor"], a*s["cowAlpha"]/100),
                              width=max(1, round(r*.36)))
            bx, by = mx - 107 * f, my - 79 * f
            if s["crowns"] and s["eliteDots"]:
                color = s["crownColor"] if advanced.tinted(s,"crown") else (
                    s["coldColor"] if s["classColors"] else s["coreColor"]
                )
                size = s["eliteDotSize"] if s["separateElite"] else s["dotSize"]
                point(bx, by, max(2, size * .056 * artwork), tint(color, elite))
            elif s["crowns"]:
                u = max(0.39, artwork * s["crownSize"] / 100)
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
                    fill=tint(s["crownColor"] if advanced.tinted(s,"crown") else "#ffc74f", elite),
                )
            parts = {
                "zhCN": ["恶", "(审)", "诅电", "火冰"],
                "enUS": ["D", "(Cv)", "Cu Lt", "Fi Co"],
                "koKR": ["악", "(선)", "저전", "화냉"],
            }[lang]
            hues = s["signalColors"]
            gold = "#ffc879"
            accents = [(parts[0], s["familyColor"] if s["familyTint"] else gold)] if s["family"] else []
            if s["auras"] and s["auraMask"] & 2:
                accents.append((parts[1], hues.get("auraMask.1", gold)))
            for i, key, masks in [(2, "affixMask", (1, 16)), (3, "immuneMask", (4, 16))]:
                if not s["affixes" if i == 2 else "immunities"]:
                    continue
                cells = parts[i].split() if lang == "enUS" else list(parts[i])
                first = True
                for symbol, bit in zip(cells, masks):
                    if not s[key] & bit:
                        continue
                    if first and accents:
                        accents.append((" | ", gold))
                    elif not first and lang == "enUS":
                        accents.append((" ", gold))
                    accents.append((symbol, hues.get(f"{key}.{bit.bit_length()-1}", gold)))
                    first = False
            words = "".join(text for text, _ in accents)
            if words:
                plate(bx, by - 31 * f, words, gold, a*s["lineAlpha"]/100, 19*s["lineScale"]/100, s["monsterPlate"] / 100, accents=accents)
            x, y = mx + 222 * f, my - 48 * f
            if s["bosses"]:
                point(
                    x,
                    y,
                    max(3, .1 * s["bossSize"] * artwork),
                    tint(s["bossColor"] if advanced.tinted(s,"boss") else "#fe7849", boss),
                )
                point(x, y, 2, tint("#411918", boss))
            widths = monster_labels.widths(s)
            for title, tx, ty in ((2, bx, by + 33 * f), (6, x, y + 33 * f)):
                if not widths[title - 1]:
                    continue
                sample = title_sample(s, title)
                zoom = max(.48, artwork)
                badge = sample.resize((round(sample.width * zoom), round(sample.height * zoom)),
                                      Image.Resampling.LANCZOS)
                badge.putalpha(badge.getchannel("A").point(lambda v: int(v * a * s["titleAlpha"]/100)))
                ink.alpha_composite(badge, (round(tx - badge.width / 2), round(ty - badge.height / 2)))
    mode = s["mode"]
    rx = cx * s["rangeX"] * 0.01
    ry = cy * s["rangeY"] * 0.01
    floor = min(ry, cy - s["bottom"] * k)
    if mode == "Map":
        zoom = scale / 0.70 if mini else scale
        rx, ry = (285 * zoom, 143 * zoom) if mini else (428 * zoom, 253 * zoom)
        floor = ry
        cx, cy = mx, my
    if s["navigation"] and guides and mode in ("Full", "Map") and not (mode == "Map" and not showmap):
        if mode == "Full":
            d.rectangle((0, h - s["bottom"] * k, w, h), fill=(168, 112, 41, 19))
        for x in range(int(cx - rx), int(cx + rx), 9):
            for y in (cy - ry, cy + floor):
                d.line((x, y, x + 4, y), fill=(232, 183, 108, 124))
        for y in range(int(cy - ry), int(cy + floor), 9):
            for x in (cx - rx, cx + rx):
                d.line((x, y, x, y + 4), fill=(232, 183, 108, 124))
    labels = nw.label_table(s) if s["navigation"] else []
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
        if s["navigation"] and i not in s["hidden"]
        and (i != 167 or s["waypoints"])
        and (i != 92 or s["approximate"])
        and (i != 94 or s["arrived"])
    ]
    a = s["navAlpha"] / 100

    def marker(x, y, theta, col, near, u, approx=False):
        if not s["arrows"]:
            return
        size = s["arrowSize"] if not near and s["separateArrow"] else s["markerScale"]
        r = max(2., (7 if near else 10.5) * u * size / 100)
        alpha = a*s["diamondAlpha" if near else "arrowAlpha"]/100
        hue = tint(col, alpha)
        width = max(1, round(s["stroke"]*.1*u*size/100))
        if near:
            if s["markerShape"] == "circle":
                d.ellipse((x-r*.7,y-r*.7,x+r*.7,y+r*.7), outline=hue, width=width)
            elif s["markerShape"] == "cross":
                d.line((x-r,y,x+r,y), fill=hue, width=width)
                d.line((x,y-r,x,y+r), fill=hue, width=width)
            else:
                d.line([(x+r,y),(x,y+r),(x-r,y),(x,y-r),(x+r,y)], fill=hue, width=width)
            return
        verts = [(-.72,-.66),(1,0),(-.72,.66)]
        if s["arrowShape"] == "classic":
            verts.append((-.29,0))
        poly = [(x+r*(j*cos(theta)-b*sin(theta)),y+r*(b*cos(theta)+j*sin(theta))) for j,b in verts]
        if s["arrowShape"] == "chevron" or (approx and s["estimate"]=="hollow"):
            d.line(poly, fill=hue, width=width)
        else:
            d.polygon(poly, fill=hue)

    import math

    for j, (i, x, y) in enumerate(pts):
        col = s[
            "arrivedColor"
            if i == 94
            else "waypointColor"
            if i == 167
            else "goalColor"
            if advanced.category(i) in ("questTargets", "namedBosses")
            else "normalColor"
        ]
        if s["bossNavTint"] and i in nw.NAMED_BOSSES:
            col = s["bossNavColor"]
        if s["estimateTint"] and i == 92:
            col = s["estimateColor"]
        col = s["targetColors"].get(str(i), col)
        if mode == "Map" and not showmap:
            break
        if mode in ("Head", "Feet"):
            u = k * nw.modes.panel_scale(s)
            cols = s["columns"]
            row, column = divmod(j, cols)
            rows = (len(pts)+cols-1)//cols
            line = pts[row*cols:(row+1)*cols]
            face = font(max(10,round(s["fontSize"]*u)),lang,s["font"])
            sizes = [(face.getlength(labels[key])+40*u if s["labels"] else 44*u) for key,_,_ in line]
            if not s["autoWidth"] and s["labels"]:
                sizes = [_widest(face,tuple(labels))+40*u]*len(line)
            gap = s["colGap"]*u
            span = sum(sizes)+(len(sizes)-1)*gap
            xx = w*(.5+s["offsetX"]/1000)-span*.5+sum(sizes[:column])+column*gap+sizes[column]*.5
            yy = h*nw.modes.panel_y(s)+(row-(rows-1.5 if rows>1 else 0))*(30+s["rowGap"])*u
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
                xx - (sizes[column]/2-15*u if s["labels"] else 0),
                yy,
                math.atan2(y, x),
                col,
                i == 94 or (i == 167 and s["diamondRadius"] >= 10),
                u, i == 92,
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
            marker(xx, yy, math.atan2(dy, dx), col, pin, k * content, i == 92)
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

"""Lightweight live layout sketch. Nothing from this canvas is written into the mod."""

import random
import zipfile
from functools import lru_cache
from math import cos, sin

from PIL import Image, ImageColor, ImageDraw, ImageFont
from tools.pixel import profiles, sdf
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


@lru_cache(maxsize=3)
def _bank(lang):
    local = profiles.ASSETS / lang / "markers.bin"
    if local.is_file():
        return local.read_bytes()
    with zipfile.ZipFile(nw.ASSETS / "render.zip") as assets:
        return assets.read(f"pixel/{lang}/markers.bin")


@lru_cache(maxsize=384)
def _ink(tile, rgb, width, height, zoom):
    """Interpolate distances first, then apply markers.hlsli lineInk at display size."""
    codes = [(word >> shift) & 15 for word in tile for shift in range(0, 32, 4)]
    field = Image.new("F", (24, 24))
    field.putdata(codes)
    field = field.transform((width, height), Image.Transform.EXTENT,
                            (0, 0, width/zoom, height/zoom), Image.Resampling.BILINEAR)
    pixels = []
    for q in field.get_flattened_data() if hasattr(field, "get_flattened_data") else field.getdata():
        dist = (q - 7.5)*.2
        fill = min(1, max(0, (dist+.075)*max(.5, zoom)+.5))
        alpha = min(1, max(0, (dist+1)*max(1, zoom)+.5))
        t = fill / alpha if alpha else 0
        pixels.append((*[round(c*t + edge*(1-t)) for c, edge in zip(rgb, (.255, .51, 1.02))],
                       round(255*alpha)))
    image = Image.new("RGBA", (width, height))
    image.putdata(pixels)
    return image


def _strip(s, cells, zoom, braid=False):
    height = max(1, round(24*zoom))
    pad = round(height/4)
    widths = [max(1, round(height*units/24)) for _, _, units in cells]
    picture = Image.new("RGBA", (sum(widths)+2*pad, height+2*pad))
    edge = round(height/12)
    ImageDraw.Draw(picture).rounded_rectangle(
        (edge, 2*edge, picture.width-edge-1, picture.height-2*edge-1), radius=4,
        fill=(*ImageColor.getrgb(s["monsterPlateColor"]), round(255*s["monsterPlate"]/100)))
    x = pad
    for (tile, rgb, _), width in zip(cells, widths):
        picture.alpha_composite(_ink(tile, rgb, width, height, zoom), (x, pad))
        x += width
    if braid:
        frame = monster_labels.frame_image(len(cells)).resize(picture.size, Image.Resampling.NEAREST)
        if s["frameTint"]:
            overlay = Image.new("RGBA", frame.size, s["frameColor"])
            overlay.putalpha(frame.getchannel("A"))
            frame = overlay
        picture.alpha_composite(frame)
    return picture


def title_sample(s, title, zoom=1):
    monster_labels.validate(s)
    width = monster_labels.cells(monster_labels.name(s, title))
    tiles = sdf.title_tiles(_bank(s["language"]), s, title, width)
    rgb = ImageColor.getrgb(monster_labels.color(s, title))
    return _strip(s, [(tile, rgb, 24) for tile in tiles], zoom, monster_labels.framed(s, title))


def _affix_sample(s, zoom):
    bank = _bank(s["language"])
    cells = []

    def add(index, override=None):
        hue, tile = sdf.symbol_tile(bank, index)
        rgb = ImageColor.getrgb(override) if override else tuple((hue >> k) & 255 for k in (0, 8, 16))
        cells.append((tile, rgb, 12 if index in (15, 20, 21) else 24))

    if s["family"]:
        add(16, s["familyColor"] if s["familyTint"] else None)
    if s["auras"] and s["auraMask"] & 2:
        add(20)
        add(18, s["signalColors"].get("auraMask.1"))
        add(21)
    # Sample curse/lightning and fire/cold with the same masks as the shader.
    for enabled, key, samples in (("affixes", "affixMask", ((0, 0), (4, 5))),
                                  ("immunities", "immuneMask", ((2, 6), (4, 7)))):
        if not s[enabled]:
            continue
        visible = [(bit, glyph) for bit, glyph in samples if s[key] & (1 << bit)]
        if visible and cells:
            add(15)
        for bit, glyph in visible:
            add(glyph, s["signalColors"].get(f"{key}.{bit}"))
    return _strip(s, cells, zoom) if cells else None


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

    def plate(x, y, txt, col, alpha=1, sz=21, bg=0.74, face=None):
        sz *= content
        f = font(max(10, round(sz * k)), lang, face)
        tw = f.getlength(txt) / 2 + 5 * content
        th = max(8, sz * k * 0.7 + 2 * content)
        x = min(w - tw, max(tw, x))
        y = min(h - th, max(th, y))
        d.rounded_rectangle(
            (x - tw, y - th, x + tw, y + th),
            radius=3 if s["corners"]=="round" else 0 if s["corners"]=="square" else 2,
            fill=tint(s["plateColor"], alpha * bg),
        )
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
            def badge(sample, tx, ty, alpha):
                sample.putalpha(sample.getchannel("A").point(lambda v: int(v*a*alpha/100)))
                ink.alpha_composite(sample, (round(tx-sample.width/2), round(ty-sample.height/2)))

            line = _affix_sample(s, max(.48, artwork*s["lineScale"]/100))
            if line is not None:
                badge(line, bx, by - 29*f, s["lineAlpha"])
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
                badge(title_sample(s, title, max(.48, artwork)), tx, ty, s["titleAlpha"])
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

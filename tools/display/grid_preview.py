"""Lightweight live layout sketch. Nothing from this canvas is written into the mod."""

import random
import zipfile
from functools import lru_cache
from math import atan2, copysign, cos, sin

from PIL import Image, ImageColor, ImageDraw, ImageFont
from tools.pixel import profiles, sdf
from tools.display import advanced, monster_labels

if __package__:
    from . import navwatch as nw
else:
    import navwatch as nw


# Preview state only. All exported layouts adapt to the in-game viewport.
RESOLUTIONS = (
    (1280, 720), (1280, 768), (1366, 768), (1600, 900), (1920, 1080), (2560, 1440), (3840, 2160),
    (1280, 800), (1680, 1050), (1920, 1200), (2560, 1600),
    (2560, 1080), (3440, 1440),
)


def fit_size(width, height, resolution):
    """Fit the entire game viewport, including on a narrow or resized canvas."""
    rw, rh = resolution
    fit = min(width / rw, height / rh)
    return max(1, round(rw * fit)), max(1, round(rh * fit))


def _resize(image, ratio):
    size = tuple(max(1, round(length * ratio)) for length in image.size)
    return image if size == image.size else image.resize(size, Image.Resampling.LANCZOS)


@lru_cache(maxsize=80)
def font(size, lang, face=None):
    fallback = "malgun.ttf" if lang == "koKR" else "msyh.ttc"
    if face:
        # Match the exported navigation font. Imported IDs are never paths.
        catalog = nw.typeface._catalog()
        face = nw.typeface.caption_font(lang, face, catalog)
        path = catalog.get(face, (nw.typeface.SYSTEM / fallback,))[0]
    else:
        path = nw.typeface.SYSTEM / ("malgunbd.ttf" if lang == "koKR" else "msyhbd.ttc")
    # The reference exports have embedded glyphs. Keep the editor usable on
    # Windows installations without the optional Chinese font package too.
    if not path.is_file():
        for filename in ("malgun.ttf", "msyh.ttc", "arial.ttf", "segoeui.ttf"):
            path = nw.typeface.SYSTEM / filename
            if path.is_file():
                break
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
    picture = _strip(s, [(tile, rgb, 24) for tile in tiles], max(1, zoom), monster_labels.framed(s, title))
    return _resize(picture, zoom) if zoom < 1 else picture


@lru_cache(maxsize=32)
def _affix_strip(lang, symbols, color, opacity, zoom):
    if zoom < 1:
        # Downsample the complete strip. Rounding each symbol separately
        # accumulates error across the row, especially on corner maps.
        strip = _affix_strip(lang, symbols, color, opacity, 1)
        return _resize(strip, zoom)

    bank = _bank(lang)
    cells = []
    for index, override in symbols:
        hue, tile = sdf.symbol_tile(bank, index)
        rgb = ImageColor.getrgb(override) if override else tuple((hue >> k) & 255 for k in (0, 8, 16))
        cells.append((tile, rgb, 12 if index in (15, 20, 21) else 24))
    return _strip(dict(monsterPlateColor=color, monsterPlate=opacity), cells, zoom)


def _affix_sample(s, zoom):
    symbols = []

    def add(index, override=None):
        symbols.append((index, override))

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
        if visible and symbols:
            add(15)
        for bit, glyph in visible:
            add(glyph, s["signalColors"].get(f"{key}.{bit}"))
    if not symbols:
        return None
    # badge() adjusts alpha in place. Keep the cached sample pristine.
    return _affix_strip(s["language"], tuple(symbols), s["monsterPlateColor"],
                        s["monsterPlate"], zoom).copy()


@lru_cache(maxsize=1)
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
def _widths(labels, lang, face, size, mode):
    """Use the exporter's exact row widths, including the 360-unit cap."""
    face = nw.typeface.caption_font(lang, face)
    style = dict(font=face, mode=mode, fontSize=nw.caption_raster_size({"fontSize": size}),
                 displaySize=size)
    try:
        return nw.adaptive.widths(labels, style)
    except ValueError:
        # An imported font may be unavailable on this machine. Keep layout
        # editing usable while retaining the exporter's strict validation.
        nw.typeface.validate_names(labels)
        f = font(size, lang, face)
        return [min(nw.adaptive.MAX_WIDTH, f.getlength(txt)) for txt in labels]


@lru_cache(maxsize=128)
def _caption(txt, face, color, effect, outline, shadow, width):
    """Rasterize just the text at game resolution, keeping 4K redraws inexpensive."""
    left, top, right, bottom = face.getbbox(txt, stroke_width=outline)
    picture = Image.new("RGBA", (max(1, right-left+shadow), max(1, bottom-top+shadow)))
    d = ImageDraw.Draw(picture)
    if shadow:
        d.text((shadow-left, shadow-top), txt, font=face, fill=effect[:3]+(round(effect[3]*.72),))
    d.text((-left, -top), txt, font=face, fill=color, stroke_width=outline, stroke_fill=effect)
    if picture.width > width:
        picture = picture.resize((width, picture.height), Image.Resampling.LANCZOS)
    return picture


def navigation_preview(s, showmap, home, guides, focus, area):
    """Resolve the same visible navigation for drawing, hints and layout drags."""
    s = nw.effective(s)
    if s["mode"] == "Map":
        s["navigation"] &= showmap and advanced.visible(s, "nav", home)
    s["navigation"] &= area not in advanced.hidden_areas(s) and (
        s["town"] or area not in (1, 40, 75, 103, 109)
    )
    if not s["navigation"]:
        return s, [], []
    labels = nw.label_table(s)
    samples = (
        (focus if focus and focus not in s["hidden"] else 81, -0.86, -0.43),
        (167, 0.36, -0.44),
        (166, 0.92, 0.23),
        (92, -0.39, 0.94),
        (94, -0.11, 0.035),
    )
    pts = [
        (i, x, y)
        for i, x, y in samples
        if i not in s["hidden"] and labels[i]
        and (i != 167 or s["waypoints"])
        and (i != 92 or s["approximate"])
        and (i != 94 or s["arrived"])
    ]
    # Full and Map can still show their layout guides with all samples hidden.
    s["navigation"] = bool(pts) or (guides and s["mode"] in ("Full", "Map"))
    return s, labels, pts


def render(*args, **kwargs):
    """Return just the preview image for callers outside the editor."""
    return render_scene(*args, **kwargs)[0]


def render_scene(s, width, height, showmap=True, home="center", guides=True, focus=None, area=None,
                 status=None, *, resolution=None, monster_focus=None):
    """Draw the selected game resolution and return its effective settings.

    Geometry stays in 1080p units like publishLayout. Snap the map origin and
    sample label ink at game resolution before fitting it to the preview.
    Without a resolution the caller requests a native-size sketch.
    """
    s, labels, pts = navigation_preview(s, showmap, home, guides, focus, area)
    rw, rh = resolution or (width, height)
    w, h = fit_size(width, height, (rw, rh))
    fit = h / rh
    k = h / 1080
    content = s["contentScale"] / 100
    img = scene(w, h)
    ink = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(ink)
    lang = s["navLocale"] or s["language"]
    nav_alpha = s["navAlpha"] / 100
    cx = w / 2
    cy = h / 2

    def tint(c, a=1):
        return (*ImageColor.getrgb(c), int(255 * a))

    def point(x, y, r, c):
        d.ellipse((x - r, y - r, x + r, y + r), fill=c)

    def plate(x, y, tw, u, txt, col, text_offset=0):
        th = 15*u
        left, top, right, bottom = x-tw, y-th, x+tw, y+th
        fill = tint(s["plateColor"], nav_alpha*s["plateAlpha"]/100)
        if s["plateAlpha"] and s["corners"] == "cut":
            r = 4*u
            d.polygon([(left+r,top), (right-r,top), (right,top+r), (right,bottom-r),
                       (right-r,bottom), (left+r,bottom), (left,bottom-r), (left,top+r)], fill=fill)
        elif s["plateAlpha"]:
            radius = round(4*u) if s["corners"] == "round" else 0
            d.rounded_rectangle((left, top, right, bottom), radius=radius, fill=fill)
        if not txt or not s["labelAlpha"]:
            return
        native = u/fit
        f = font(max(1, round(s["fontSize"]*native)), lang, s["font"])
        opacity = nav_alpha*s["labelAlpha"]/100
        stroke = max(1, round(native))
        tile = _caption(txt, f, tint(col, opacity), tint(s["effectColor"], opacity),
                        stroke if s["outline"] else 0, stroke if s["shadow"] else 0,
                        max(1, round(nw.adaptive.MAX_WIDTH*native)))
        tile = _resize(tile, fit)
        ink.alpha_composite(tile, (round(x+text_offset-tile.width/2), round(y-tile.height/2)))

    mini = home != "center"
    tile_scale = .5 if mini else 1
    scale = k * tile_scale
    mx = round(rw * (1/6 if home == "left" else 5/6 if mini else .5)) * w/rw
    my = round(rh * (1/6 if mini else .5)) * fit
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
        # In error-only mode, a valid empty result stays transparent while
        # the unlocated state uses the single error indicator.
        if status and not s["statusDetails"]:
            status = None if status == "noTargetsColor" else "missingColor"
        if status and s["diagnostics"]:
            dx = max(1.5*fit, s["statusWidth"] * scale / 2)
            dy = max(1.5*fit, s["statusHeight"] * scale / 2)
            sy = my + (s["statusY"] + s["statusHeight"]/2) * scale
            d.rectangle((mx-dx, sy-dy, mx+dx, sy+dy),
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
                        r = s["dotSize"] * .065 * artwork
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
                r = s["cowSize"] * .044 * artwork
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
                point(bx, by, size * .065 * artwork, tint(color, elite))
            elif s["crowns"]:
                u = artwork * s["crownSize"] / 100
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
                sample = _resize(sample, fit)
                sample.putalpha(sample.getchannel("A").point(lambda v: int(v*a*alpha/100)))
                ink.alpha_composite(sample, (round(tx-sample.width/2), round(ty-sample.height/2)))

            line = _affix_sample(s, f/fit * advanced.text_scale(s, "lineScale")/100)
            if line is not None:
                badge(line, bx, by - 29*f, s["lineAlpha"])
            x, y = mx + 222 * f, my - 48 * f
            if s["bosses"]:
                point(
                    x,
                    y,
                    .1 * s["bossSize"] * artwork,
                    tint(s["bossColor"] if advanced.tinted(s,"boss") else "#fe7849", boss),
                )
                point(x, y, .02 * s["bossSize"] * artwork, tint("#411918", boss))
            widths = monster_labels.widths(s)
            title_zoom = f/fit * advanced.text_scale(s, "titleScale")/100
            selected = monster_focus if monster_focus in monster_labels.IDS and widths[monster_focus-1] else None
            danger = selected if selected and selected <= 3 else 2
            boss_name = selected if selected and selected > 3 else 6
            for title, tx, ty in ((danger, bx, by + 33 * f), (boss_name, x, y + 33 * f)):
                if not widths[title - 1]:
                    continue
                badge(title_sample(s, title, title_zoom), tx, ty, s["titleAlpha"])
    mode = s["mode"]
    rx = cx * s["rangeX"] * 0.01
    ry = cy * s["rangeY"] * 0.01
    floor = min(ry, cy - s["bottom"] * k)
    unit = k
    if mode == "Map":
        # Match compute/nav/layout.hlsli and the nominal map pitch in
        # pixel/ui/overlay.hlsl. Narrow viewports reach the aspect bound first.
        unit = scale / .70 if mini else scale
        screen = rw * 1080 / rh
        rx = min(285, .16*screen-16) * unit if mini else min(428, .24*screen-16) * unit
        ry = (143 if mini else 253) * unit
        floor = ry
        cx, cy = mx, my
    if s["navigation"] and guides and mode in ("Full", "Map"):
        if mode == "Full":
            d.rectangle((0, h - s["bottom"] * k, w, h), fill=(168, 112, 41, 19))
        for x in range(int(cx - rx), int(cx + rx), 9):
            for y in (cy - ry, cy + floor):
                d.line((x, y, min(cx+rx, x+4), y), fill=(232, 183, 108, 124))
        for y in range(int(cy - ry), int(cy + floor), 9):
            for x in (cx - rx, cx + rx):
                d.line((x, y, x, min(cy+floor, y+4)), fill=(232, 183, 108, 124))
    def marker(x, y, theta, col, near, u, approx=False):
        if not s["arrows"]:
            return
        if s["diamondTint" if near else "arrowTint"]:
            col = s["diamondColor" if near else "arrowColor"]
        size = s["arrowSize"] if not near and s["separateArrow"] else s["markerScale"]
        r = (7 if near else 10.5) * u * size / 100
        alpha = nav_alpha*s["diamondAlpha" if near else "arrowAlpha"]/100
        if not alpha:
            return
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

    if pts and s["labels"]:
        layout = "head" if mode in ("Head", "Feet") else "edge"
        text_widths = _widths(tuple(labels), lang, s["font"], s["fontSize"], layout)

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
        if mode in ("Head", "Feet"):
            u = k * nw.modes.panel_scale(s)
            cols = s["columns"]
            row, column = divmod(j, cols)
            rows = (len(pts)+cols-1)//cols
            line = pts[row*cols:(row+1)*cols]
            sizes = [(text_widths[key]+40 if s["labels"] else 44)*u for key,_,_ in line]
            if not s["autoWidth"] and s["labels"]:
                sizes = [(max(text_widths)+40)*u]*len(line)
            gap = s["colGap"]*u
            span = sum(sizes)+(len(sizes)-1)*gap
            xx = w*(.5+s["offsetX"]/1000)-span*.5+sum(sizes[:column])+column*gap+sizes[column]*.5
            yy = h*nw.modes.panel_y(s)+(row-(rows-1.5 if rows>1 else 0))*(30+s["rowGap"])*u
            plate(xx, yy, sizes[column]/2, u, labels[i] if s["labels"] else "",
                  col, 14*u if s["arrows"] else 0)
            marker(
                xx - (sizes[column]/2-15*u if s["labels"] else 0),
                yy,
                atan2(y, x),
                col,
                i == 94 or (i == 167 and s["diamondRadius"] >= 10),
                u, i == 92,
            )
        else:
            dx, dy = x * w, y * h
            pin = i == 94
            if pin and mode == "Map":
                # A nearby pin belongs to the map, even on ultrawide screens.
                dx, dy = -110*scale, 35*scale
            ratio = 1 if pin else max(abs(dx) / rx, abs(dy) / (ry if dy < 0 else floor))
            xx = cx + dx / ratio
            yy = cy + dy / ratio
            u = unit * content / (.9375 if mode == "Map" else 1)
            if s["labels"]:
                # The placement pass reserves the unscaled caption. Keep the
                # near-edge gap even when the user reduces the text size.
                half = text_widths[i]/2 + 6
                pitch = max(unit, u)
                tx, ty = xx, yy
                if pin:
                    ty += 25*pitch
                elif abs(dx) / rx >= abs(dy) / (ry if dy < 0 else floor):
                    tx -= copysign((half+20)*pitch, dx)
                else:
                    ty -= copysign(29*pitch, dy)
                safe_x = max(0, (cx if pin and mode == "Full" else rx) - (half+2)*pitch)
                safe_y = max(0, (cy if pin and mode == "Full" else ry) - 17*pitch)
                tx = min(cx+safe_x, max(cx-safe_x, tx))
                ty = min(cy+floor-17*pitch, max(cy-safe_y, ty))
                plate(tx, ty, half*u, u, labels[i], col)
            marker(xx, yy, atan2(dy, dx), col, pin, 1.2*u, i == 92)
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
    # Keep a single cached background. Avoid two full-size RGBA conversions
    # while inspecting the original 3840 x 2160 image.
    result = img.copy()
    result.paste(ink, mask=ink)
    return result, s

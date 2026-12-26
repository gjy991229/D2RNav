"""Display options shared by the portable UI, preview and local renderer.

Each group defines key, caption, default and optional slider limits. Compute
options must be supplied by a matching renderer bundle before registration.
"""
from typing import Protocol

from scripts.wayfinder.core.captions import NAMED_BOSSES


class RendererExtension(Protocol):
    """Compiled-in adapters only. Register after both local and portable assets exist."""
    tab: str
    groups: dict
    choices: dict

    def resolve(self, profile: dict) -> None:
        """Validate and normalize the effective copy before pruning files."""
        ...

    def resources(self, profile: dict, archive, sources: dict) -> None:
        """Select loose path -> archive entry. Never write extra files outside the plan."""
        ...

    def specialize(self, profile: dict, stage: str, data, archive, work, assets):
        """Return BIN/Grid bytes or UI source for the current provider."""
        ...


# Scene recovery, actor matching and cow history can register independently.
# Do not expose a knob until its template and dependency rules ship together.
EXTENSIONS: tuple[RendererExtension, ...] = ()


SIDES = ("Center", "Left", "Right")
ACTS = ((1, 39), (40, 74), (75, 102), (103, 108), (109, 136))
GOALS = {20, 25, 37, 100, 102, 108, 131, 132}
PALETTE = ("physical", "magic", "fire", "lightning", "cold", "poison")


def sides(prefix):
    return tuple((prefix + key, name, True) for key, name in zip(SIDES, ("中央地图", "左上小地图", "右上小地图")))


CHOICES = {
    "corners": {"cut": "切角", "round": "圆角", "square": "直角"},
    "arrowShape": {"classic": "经典", "triangle": "三角", "chevron": "折线"},
    "markerShape": {"diamond": "菱形", "circle": "圆环", "cross": "十字"},
    "estimate": {"hollow": "镂空", "solid": "实心"},
}

GROUPS = {
    "标记独立配色": (
        ("arrowTint", "自定义箭头颜色", False),
        ("arrowColor", "箭头颜色", "#FFCF80"),
        ("diamondTint", "自定义落点颜色", False),
        ("diamondColor", "落点颜色", "#50E5A6"),
    ),
    "导航图形": (
        ("corners", "底板边角", "cut"),
        ("arrowShape", "方向箭头", "classic"),
        ("markerShape", "落点形状", "diamond"),
        ("estimate", "近似目标", "hollow"),
        ("stroke", "落点与折线粗细", 33, 20, 38, " ×0.1 px"),
        ("separateArrow", "单独设置箭头大小", False),
        ("arrowSize", "箭头大小", 100, 45, 145),
    ),
    "文字效果": (
        ("outline", "文字描边", False),
        ("shadow", "文字阴影", False),
        ("effectColor", "描边和阴影", "#000000"),
    ),
    "面板排列": (
        ("columns", "每行列数", 2, 1, 4, " 列"),
        ("autoWidth", "按名称调整列宽", True),
    ),
    "精英圆点": (
        ("separateElite", "单独调整精英圆点", False),
        ("eliteDotSize", "精英圆点大小", 100, 50, 125),
    ),
    "显示比例": (
        ("separateScale", "单独调整怪物大小", False),
        ("monsterScale", "怪物内容缩放", 100, 50, 100),
    ),
    "定位提示位置": (
        ("statusWidth", "提示宽度", 5, 2, 24, " px"),
        ("statusHeight", "提示高度", 4, 1, 8, " px"),
        ("statusY", "垂直位置", 12, -32, 32, " px"),
    ),
    "地图导航位置": sides("nav"),
    "怪物显示位置": sides("mob"),
    "导航分类": (
        ("ordinaryTargets", "普通出口", True),
        ("questTargets", "任务目标与关键区域", True),
    ),
    "导航区域": tuple((f"act{i}", f"第{i}幕（{a}–{b}）", True)
                      for i, (a, b) in enumerate(ACTS, 1)),
    "标记与文字": (
        ("arrowAlpha", "方向箭头不透明度", 100, 0, 100),
        ("diamondAlpha", "落点不透明度", 100, 0, 100),
        ("labelAlpha", "文字不透明度", 100, 0, 100),
        ("plateColor", "导航底板", "#000000"),
        ("bossNavTint", "单独设置具名首领颜色", False),
        ("bossNavColor", "具名首领导航", "#FF7468"),
        ("estimateTint", "单独设置近似目标颜色", False),
        ("estimateColor", "近似目标", "#FFDB88"),
    ),
    "面板标记": (("diamondRadius", "切换落点距离", 6, 1, 16, " 格"),),
    "怪物文字与底板": (
        ("lineScale", "词缀行缩放", 100, 50, 125),
        ("titleScale", "名称缩放", 100, 50, 125),
        ("lineAlpha", "词缀行不透明度", 100, 5, 100),
        ("titleAlpha", "名称不透明度", 100, 5, 100),
        ("monsterPlateColor", "文字底板", "#020305"),
        ("emptySymbol", "显示空白属性占位符", True),
        ("familyTint", "自定义怪物类型颜色", False),
        ("familyColor", "怪物类型", "#FFC879"),
        ("frameTint", "自定义名称边框颜色", False),
        ("frameColor", "名称边框", "#FF4030"),
    ),
    "免疫圆点配色": tuple((k + "Color", v, c) for k, v, c in zip(
        PALETTE, ("物理", "魔法", "火焰", "闪电", "冰冷", "毒素"),
        ("#E5EBF6", "#6B2DFF", "#FF1804", "#FFD407", "#05C2FF", "#20E90A"))),
    "无免疫圆点配色": (
        ("coreColor", "圆心", "#00FFFF"),
        ("innerColor", "内圈", "#FFCF00"),
        ("middleColor", "中圈", "#FF0000"),
        ("outerColor", "外圈", "#0100FF"),
        ("rimColor", "免疫圆点描边", "#010104"),
    ),
    "标记独立着色": (
        ("dotTint", "覆盖普通点颜色", False),
        ("crownTint", "覆盖精英标记颜色", False),
        ("bossTint", "覆盖首领标记颜色", False),
    ),
}
for extension in EXTENSIONS:
    if extension.tab not in ("布局", "导航", "怪物") or GROUPS.keys() & extension.groups.keys():
        raise ValueError("重复或未知的编辑器设置组")
    GROUPS.update(extension.groups)
    CHOICES.update(extension.choices)

DEFAULT = {row[0]: row[2] for group in GROUPS.values() for row in group}
RANGES = {row[0]: row[3:5] for group in GROUPS.values() for row in group if len(row) >= 5}


def parse_areas(value):
    ids = set()
    if value.strip():
        for token in value.replace("，", ",").split(","):
            lo, separator, hi = token.partition("-")
            a, b = int(lo), int(hi if separator else lo)
            if not 1 <= a <= b <= 136:
                raise ValueError(token)
            ids.update(range(a, b+1))
    return sorted(ids)


def visible(s, prefix, home):
    return s[prefix + home.capitalize()]


def tinted(s, kind):
    return s["markerTint"] or s[kind + "Tint"]


def monster_scale(s):
    return s["monsterScale"] if s["separateScale"] else s["contentScale"]


def text_scale(s, key):
    """Final percent inside the fixed BIN/Grid line and title coverage boxes."""
    return min(100., monster_scale(s) * s[key] / 100)


def text_ratio(s, key):
    """Relative HLSL scale after the parent transform, without rounding up."""
    parent = monster_scale(s)
    if text_scale(s, key) == 100:
        return f"(1./{parent/100:.4f})"
    return f"{s[key]/100:.4f}"


def category(i):
    if i == 167:
        return "waypoints"
    if i in NAMED_BOSSES:
        return "namedBosses"
    return "questTargets" if i in GOALS or i >= 140 else "ordinaryTargets"


def hidden_areas(s):
    return set(s["hiddenAreas"]).union(
        *(range(a, b + 1) for i, (a, b) in enumerate(ACTS, 1) if not s[f"act{i}"])
    )


def layout_condition(s, prefix):
    center, left, right = (int(s[prefix + k]) for k in SIDES)
    return f"(mini?(right?{right}:{left}):{center})!=0"


def patch(source, anchor, replacement):
    if source.count(anchor) != 1:
        raise ValueError("当前渲染模板不支持此设置 " + anchor[:55])
    return source.replace(anchor, replacement)


def navigation(t, s, color):
    if s["diagnostics"] and any(s[k] != DEFAULT[k] for k in ("statusWidth", "statusHeight", "statusY")):
        y = s["statusY"]
        t = patch(t, "abs(px.x)<3.&&px.y>11.&&px.y<14.",
                  f"abs(px.x)<{s['statusWidth']/2:.1f}&&px.y>{y}.&&px.y<{y+s['statusHeight']}.")
    if not s["navigation"]:
        return t
    panel = s["mode"] in ("Head", "Feet")
    if s["mode"] == "Map" and not all(s["nav"+side] for side in SIDES):
        t = patch(t, "if(localMap&&haveField&&", f"if({layout_condition(s,'nav')}&&localMap&&haveField&&")
    areas = hidden_areas(s)
    if areas:
        words = [sum(1 << (i%32) for i in areas if i//32 == j) for j in range(5)]
        t = "static const uint hiddenAreas[5]={" + ",".join(f"{v}u" for v in words) + "};\n" + t
        anchor = "uint lv = g.area;" if panel else "uint base=259+viewID*82;"
        area = "lv" if panel else "wordAt(239)"
        t = patch(t, anchor, anchor + f"uint areaID={area};if(hiddenAreas[min(areaID/32u,4u)]&(1u<<(areaID%32u)))return 0;")
    signature = "float3 accentFor(Target t, bool arrived) {"
    if s["bossNavTint"]:
        test = "||".join(f"t.id=={i}u" for i in NAMED_BOSSES)
        t = patch(t, signature, signature + f"if(!arrived&&({test}))return {color(s,'bossNavColor')};")
    if s["estimateTint"]:
        t = patch(t, signature, signature + f"if(t.approximate)return {color(s,'estimateColor')};")
    if s["plateColor"] != DEFAULT["plateColor"]:
        t = patch(t, "tint * glyph, paperAlpha", f"tint * glyph+{color(s,'plateColor')}*paperAlpha*(1.-glyph), paperAlpha")
    if s["labelAlpha"] != 100 and not (s["shadow"] or s["outline"]):
        anchor = "textCoverage(t.id, q - float2(14, 0))" if panel else "textCoverage(t.id,r)"
        t = patch(t, anchor, anchor + f"*{s['labelAlpha']/100:.4f}")
    if panel and s["diamondRadius"] != 6:
        t = patch(t, "dot(t.offset, t.offset) <= 36.", f"dot(t.offset, t.offset) <= {s['diamondRadius']**2}.")
    if s["arrows"] and (s["arrowTint"] or s["diamondTint"]):
        # Only change the marker branch. Captions retain the per-target palette.
        arrow = color(s, "arrowColor") if s["arrowTint"] else "tint"
        pin = color(s, "diamondColor") if s["diamondTint"] else "tint"
        if panel:
            t = patch(t, "float glyph;", "float3 tint=accentFor(t, t.arrived); float glyph;")
            t = patch(t, "return panelInk(accentFor(t, t.arrived), glyph);", "return panelInk(tint, glyph);")
            anchor = "glyph = saturate(.55 + sd);"
            t = patch(t, anchor, f"tint=diamond?{pin}:{arrow};" + anchor)
        else:
            anchor = "return float4(tint * glyph, glyph);"
            t = patch(t, anchor, f"tint=onGround?{pin}:{arrow};" + anchor)
    if s["arrowAlpha"] != 100 or s["diamondAlpha"] != 100:
        alpha = f"({'diamond' if panel else 'onGround'}?{s['diamondAlpha']/100:.4f}:{s['arrowAlpha']/100:.4f})"
        anchor = "glyph = saturate(.55 + sd);" if panel else "return float4(tint * glyph, glyph);"
        t = patch(t, anchor, anchor + "glyph*=" + alpha + ";" if panel else "glyph*=" + alpha + ";" + anchor)
    t = shapes(t, s, panel)
    if panel and (s["columns"] != 2 or not s["autoWidth"]):
        t = panel_layout(t, s)
    return t


def shapes(t, s, panel):
    if s["corners"] != "cut":
        def inside(e, w):
            if s["corners"] == "square":
                return "true"
            return f"length(max({e}-float2({w}-4.,11.),0.))<4."
        if panel:
            t = patch(t, "edge.x + edge.y >= halfWidth + 11.", "!("+inside("edge","halfWidth")+")")
        else:
            t = patch(t, "e.x+e.y<hw+11.", inside("e","hw"))
    if s["estimate"] == "solid":
        t = patch(t, "if (approximate) sdf", "if (false) sdf")
        if not panel:
            t = patch(t, "if (onGround && t.approximate) sd", "if (false) sd")
    if s["separateArrow"]:
        t = patch(t, "float ring = abs(abs(q.x)", f"if(!diamond)q*={s['markerScale']/s['arrowSize']:.7f};float ring = abs(abs(q.x)")
    if s["stroke"] != 33 or s["markerShape"] != "diamond":
        dist = {"diamond":"abs(ring-7.)", "circle":"abs(length(q)-4.6)",
                "cross":"max(min(abs(q.x),abs(q.y)),max(abs(q.x),abs(q.y))-5.7)"}[s["markerShape"]]
        t = patch(t, "abs(ring - 7) - 1.65", f"{dist}-{s['stroke']/20:.4f}")
    if s["arrowShape"] != "classic":
        start = t.index("max(y - .51 * (10.5 - x)")
        end = t.index("return -sdf;", start)
        triangle = s["arrowShape"] == "triangle"
        inside = "x+4.9" if triangle else f"min(x+4.9,{s['stroke']*.09:.4f}-outer)"
        hollow = ""
        if s["estimate"] == "hollow":
            cut = f"max({s['stroke']*.052:.4f}-outer,{s['stroke']*.06:.4f}-inside)" if triangle else "abs(x-1.)-1.1"
            hollow = f"if(approximate)sd=min(sd,{cut});"
        t = t[:start] + f"0.;if(diamond)return -sdf;float outer=(8.6-x)*.465-y,inside={inside};float sd=min(outer,inside);{hollow}return sd;" + t[end+len("return -sdf;"):]
    return t


def panel_layout(t, s):
    # Preserve the order of the set bits, including repeated destinations.
    cols, gap, pitch = s["columns"], s["colGap"], 30+s["rowGap"]
    a = t.index("static const float panelRadius =")
    b = t.index("float4 drawPanel", a)
    t = t[:a] + f"static const float panelRadius=({cols}.*(ADAPTIVE_MAX_WIDTH+40.)+{(cols-1)*gap}.)*.5;\n" + t[b:]
    a = t.index("uint rows = (n + 1) / 2;")
    b = t.index("float2 edge = abs(q);", a)
    width = "labelWidth(min(guideLabel(slot),172u))" if s["autoWidth"] else "ADAPTIVE_MAX_WIDTH"
    size = f".5*{width}+20." if s["labels"] else "22."
    t = t[:a] + f"""
    uint rows=(n+{cols-1}u)/{cols}u;
    float y0=rows<=1u?0.:-(float(rows)-1.5)*{pitch}.;
    int row=int(floor((p.y-y0+{pitch*.5})/{pitch}.));
    if(uint(row)>=rows)return 0;
    float dy=p.y-y0-row*{pitch}.;
    if(abs(dy)>=15.)return 0;
    uint bits=g.valid,start=uint(row)*{cols}u;
    [loop]for(uint i=0;i<start;i++)bits&=bits-1u;
    uint count=min({cols}u,n-start);
    float4 widths=0;uint4 slots=0;
    float span=0;
    [unroll]for(uint j=0;j<{cols}u;j++){{
        if(j<count){{
            uint slot=firstbitlow(bits);bits&=bits-1u;
            widths[j]={size};slots[j]=slot;
            span+=2.*widths[j]+{gap}.;
        }}
    }}
    float x=p.x+.5*(span-{gap}.);
    uint col=0;
    [unroll]for(uint k=0;k<{cols-1}u;k++){{
        if(col==k&&k+1u<count&&x>=2.*widths[k]+{gap}.){{x-=2.*widths[k]+{gap}.;col++;}}
    }}
    uint slot=slots[col];
    float halfWidth=widths[col];
    float2 q=float2(x-halfWidth,dy);
    """ + t[b:]
    return t.replace("p.y< -125||p.y>32", "p.y< -480||p.y>52")


def text_effect(t, s, color):
    if not (s["navigation"] and s["labels"] and (s["outline"] or s["shadow"])):
        return t
    panel = s["mode"] in ("Head", "Feet")
    effect = ""
    if s["outline"]:
        effect += """[loop] for(uint i=0;i<4u;i++){
            float2 step=i<2u?float2(i?1:-1,0):float2(0,i==2u?1:-1);
            shade=max(shade,textCoverage(id,pos+step));}"""
    if s["shadow"]:
        effect += "shade=max(shade,.72*textCoverage(id,pos-1.));"
    helper = f"""
float4 captionInk(uint id,float2 pos,float3 tint){{
    float shade=0;{effect}
    float a=textCoverage(id,pos)*{s['labelAlpha']/100:.4f};
    float b=shade*(1.-a)*{s['labelAlpha']/100:.4f};
    return float4(tint*a+{color(s,'effectColor')}*b+{color(s,'plateColor')}*paperAlpha*(1.-a-b),
                  a+b+paperAlpha*(1.-a-b));
}}
"""
    anchor = "float4 drawPanel(" if panel else "static const float magnify"
    t = patch(t, anchor, helper+anchor)
    if panel:
        t = patch(t, "float glyph;", "float glyph=0.;")
        pos = "q - float2(14, 0)" if s["arrows"] else "q"
        return patch(t, f"glyph = textCoverage(t.id, {pos});", f"return captionInk(t.id,{pos},accentFor(t,t.arrived));")
    return patch(t, "panelInk(tint,textCoverage(t.id,r))", "captionInk(t.id,r,tint)")


def monster(t, s, color):
    if not all(s["mob"+side] for side in SIDES):
        t = patch(t, "precise float2 mapPx=px;", "bool drawHere=false;precise float2 mapPx=px;")
        t = patch(t, "float2 home=mini?", f"drawHere={layout_condition(s,'mob')};float2 home=mini?")
        t = patch(t, "if(route!=0u){", "if(drawHere&&route!=0u){")
    if s["eliteDots"] and s["separateElite"]:
        t = patch(t, "?circle(ART_LOCAL(d),", f"?circle(ART_LOCAL(d)*{s['dotSize']/s['eliteDotSize']:.7f},")
    # Transform around the *clamped* label centre, after the producer's
    # coverage checks. Scaling d.x alone displaces edge-clamped labels.
    if s["lineScale"] != 100:
        ratio = text_ratio(s, "lineScale")
        anchor = "if(!prismInRange(d,rootX)||d.y< -48.f||d.y> -15.f)return 0;"
        t = patch(t, anchor, anchor + f"d.y=(d.y+29.)/{ratio}-29.;")
        t = patch(t, "ART_LOCAL(d.x+rootX-origin)", f"ART_LOCAL(d.x+rootX-origin)/{ratio}")
    if s["titleScale"] != 100:
        ratio = text_ratio(s, "titleScale")
        for point in ("d.y", "d.x+(rootX-center)"):
            t = patch(t, f"ART_LOCAL({point})", f"ART_LOCAL({point})/{ratio}")
    if s["lineScale"] != 100 or s["titleScale"] != 100:
        # Keep the plate's antialias transition in screen pixels too. At
        # 100% effective coverage its footprint must match the native plate.
        t = patch(t, "float4 textPlate(float4 glyph", "float4 textPlate(float ratio,float4 glyph")
        t = patch(t, "edge*=mapPixelsPerUnit;", "edge*=mapPixelsPerUnit*ratio;")
        start = t.index("float4 prismLine(")
        mid = t.index("float4 prismTitle(", start)
        t = (t[:start]
             + t[start:mid].replace("textPlate(", f"textPlate({text_ratio(s, 'lineScale')},")
             + t[mid:].replace("textPlate(", f"textPlate({text_ratio(s, 'titleScale')},"))
    scale = monster_scale(s)
    if scale != s["contentScale"]:
        start = t.index("static const uint quickActors")
        end = t.index("static const uint WAYPOINT_ID", start)
        block = t[start:end].replace("#ifdef SCALED_CONTENT", "#if 1")
        block = block.replace("ART_LOCAL(", "MONSTER_LOCAL(").replace("CONTENT_SCALE", f"{scale/100:.4f}")
        t = f"#define MONSTER_LOCAL(p) ((p)/{scale/100:.4f})\n" + t[:start] + block + t[end:]
        t = patch(t, "mapPixelsPerUnit*=CONTENT_SCALE;", f"mapPixelsPerUnit*={scale/100:.4f};")
    if s["lineAlpha"] != 100:
        t = patch(t, "if(ink.w>0)return ink;", f"if(ink.w>0)return ink*float4(1,1,1,{s['lineAlpha']/100:.4f});")
    if s["titleAlpha"] != 100:
        t = patch(t, "if(label.w>0.)return label;", f"if(label.w>0.)return label*float4(1,1,1,{s['titleAlpha']/100:.4f});")
    if s["familyTint"]:
        t = patch(t, "float3 overrideHue=-1.;", f"float3 overrideHue=u<float(title)?{color(s,'familyColor')}:-1.;")
    if s["frameTint"]:
        anchor = "saturate((float(q)*float3(24,27,15)-float3(0,240,150))/255.)"
        t = patch(t, anchor, f"{color(s,'frameColor')}*saturate(float(q)/10.)")
    for key, anchor in (
        ("monsterPlateColor", "float3(.006,.01,.018)"),
        ("coreColor", "float3(0.,1.,1.)"), ("innerColor", "float3(1.,.81,0.)"),
        ("middleColor", "float3(1.,0.,0.)"), ("outerColor", "float3(.004,0.,1.)"),
        ("rimColor", "float3(.0025,.004,.017)"),
    ):
        if s[key] != DEFAULT[key]:
            t = patch(t, anchor, color(s,key))
    return t


def palette(rows, s):
    # Both the circles and their matching diamond sprites read the baked hue.
    for i, kind in enumerate(PALETTE, 1):
        key = kind + "Color"
        if s[key] == DEFAULT[key]:
            continue
        rgb = bytes.fromhex(s[key][1:])
        for sprite in (i, i+7):
            for row in range(sprite*24, sprite*24+24):
                lane = row*4+3
                rows[lane] = (rows[lane] & 0xff000000) | int.from_bytes(rgb, "little")
    return rows

"""HUD shader specializations. T48 is read only from the native UI pass."""


def section(source, start, end):
    a = source.index(start)
    return source[a : source.index(end, a)]


def panel(ui, head, s):
    guide = (
        section(head, "static const uint WF_CAPACITY", "Texture3D<float4> volume")
        + section(ui, "uint wordAt(uint n)", "static const uint WAYPOINT_ID")
        + section(head, "int2 pairOf", "// The generated caption")
    )
    ui = ui.replace(
        section(ui, "struct Target{", "static const uint WAYPOINT_ID"), guide
    ).replace("#define NAV_STYLE 2", "#define NAV_STYLE 1")
    drawing = head[head.index("// Allow 28 design pixels") :]
    ui = ui.replace(section(ui, "@@widths@@", "// Units frame zero"), drawing + "\n")
    y = (0.347 if s["mode"] == "Head" else 0.597) + s["offsetY"] / 1000
    return f"#define PANEL_Y {y:.6f}\n" + ui.replace(
        "float4 ink=renderPins(px,origin,0,0,scale,0,size);",
        """float2 p=px-size*float2(.5,PANEL_Y);
    [branch]if(abs(p.x)>panelRadius||p.y< -125||p.y>32)discard;
    float4 ink=drawPanel(p);""",
    )


# The icon draw supplies its own transformed origin, even when the map is panned.
# Both sizes of the Units atlas reserve transparent space in player frame zero.
OPEN_MAP = """
    if(env[49].z-wordAt(256)<=1u && wordAt(236)==0x57460103u){
      float2 size=float2(asfloat(wordAt(340)),1080.);
      float2 pivot=position.xy/mapPixelsPerUnit-px;
      bool right=pivot.x>size.x;
      bool mini=right || pivot.y<445. || (pivot.x<size.x*.40 && pivot.y<490.);
      // Reconstruct the player quad's screen origin independently of the target.
      // Only the navigation layer uses the stable origin. Do not round target offsets.
      float2 observed=round(position.xy-px*mapPixelsPerUnit);
      float2 home=mini?float2(right?5./6.:1./6.,1./6.):.5;
      // HD Units uses a 15/16 texel pitch. Also support the 1:1 layout.
      // Quantize the inferred scale, not the UV or the projected target.
      float pixelsPerUnit=round(mapPixelsPerUnit.y*120.)/120.;
      float unitScale=pixelsPerUnit*(mini?2.:1.);
      float2 nominal=size*home;
      bool hd=abs(observed.x-nominal.x*unitScale*.9375)<abs(observed.x-nominal.x*unitScale);
      float scale=unitScale*(hd?.9375:1.);
      float2 ref=round((nominal+(hd?float2(2.,mini?-4.:-7.):0.))*scale);
      // The two corner layouts can have different top margins.
      if(mini){
        float shifted=round((nominal.y+(right?35.:44.))*scale);
        if(abs(observed.y-shifted)<abs(observed.y-ref.y))ref.y=shifted;
      }
      float2 offset=observed-ref;
      // Lock out the small alternating displacement. Blend back to the real
      // icon outside the anchor so a manually moved map still follows the user.
      float radius=max(3.,unitScale*5.);
      float2 lock=1.-smoothstep(radius,3.*radius,abs(offset));
      float2 stable=lerp(px,(position.xy-ref)/max(pixelsPerUnit,.001),lock);
      // The player frame provides +/-452 units. Fit both the 285px
      // corner range and its marker radius into the half-sized draw.
      float zoom=mini?.70:1.;
      float2 limit=min((mini?float2(.16,.155):float2(.24,.255))*size-16.,
                       mini?float2(285,143):float2(428,253));
      float2 delta=stable*zoom;
      if(all(abs(delta)<=limit+23.)){
        float4 ink=renderPins(delta,0,limit,0,pixelsPerUnit/zoom,mini?2:1,size);
        if(ink.a>0)return float4(ink.rgb/max(ink.a,.0001),ink.a);
      }
    }
"""


def map_mode(ui):
    """Only player frame zero draws navigation. No HUD widget or screen payload."""
    hud = section(ui, " [branch]if((w==6144", " bool low=w==7968")
    entry = "    // A short status mark"
    if ui.count(entry) != 1 or ui.count("n%1024,n/1024") != 1:
        raise ValueError("原生小地图入口或字体模板不匹配")
    return (
        ui.replace(hud, "")
        .replace(entry, OPEN_MAP + entry)
        .replace("n%1024,n/1024", "n%896,n/896")
    )

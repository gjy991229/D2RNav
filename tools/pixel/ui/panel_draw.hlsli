static const float paperAlpha = 0.7200;

float3 accentFor(Target t, bool arrived) {
    return arrived ? float3(.09, .83, .46) :
           t.id == WAYPOINT_ID ? float3(.65, .58, 1.) :
           isGoal(t.id) ? float3(1, .77, .25) : float3(.52, .87, 1);
}

// Positive distance inside the marker. Preserve each preset's silhouette.
float markerDistance(float2 q, float2 direction, bool diamond, bool approximate) {
    float ring = abs(abs(q.x) + abs(q.y));
    float2 dir = direction * rsqrt(max(dot(direction, direction), .0001));
    float x = dot(q, dir), y = abs(dot(q, float2(-dir.y, dir.x)));
    float sdf = diamond ? abs(ring - 7) - 1.65 :
                max(y - .51 * (10.5 - x), -x - 2.1 - y * .86);
    if (approximate) sdf = max(sdf, min(.51 * (6 - x) - y, x + .75 + y * .86));
    return -sdf;
}

float4 panelInk(float3 tint, float glyph) {
    return float4(tint * glyph, paperAlpha + glyph * (1. - paperAlpha));
}

// Allow 28 design pixels for the marker and a 6px rim on each side of
// the text. A centred row contains at most two cells with a 4px gutter.
static const float panelRadius = ADAPTIVE_MAX_WIDTH + 44.0;

float4 drawPanel(float2 p) {
    Guide g;
    if (!loadGuide(g)) return 0;
    uint lv = g.area;

#if defined(NAV_BUILDER) && HIDE_TARGETS
    uint todo=g.valid;
    [loop]while(todo){
        uint i=firstbitlow(todo);todo&=todo-1;
        if(targetHidden(guideLabel(i)))g.valid&=~(1u<<i);
    }
    if(!g.valid)return 0;
#endif
    uint todo=g.valid;
    [loop]while(todo){
        uint slot=firstbitlow(todo);todo&=todo-1;
        Target t;if(!readTarget(g,slot,t)||skipID(t.id)||false)g.valid&=~(1u<<slot);
    }
    if(!g.valid)return 0;uint n = countbits(g.valid);
    uint rows = (n + 1) / 2;
    float y0 = rows <= 1 ? 0 : -17.0 - 34. * (rows - 2);
    int row = int(floor((p.y - y0 + 17.0) / 34));
    if (uint(row) >= rows) return 0;
    float dy = p.y - (y0 + 34 * row);
    if (abs(dy) >= 15.) return 0;

    // Skip holes in the source mask, preserving repeated target IDs.
    uint bits = g.valid;
    [loop] for (uint i = 0; i < uint(row * 2); ++i) bits &= bits - 1;
    uint slot = firstbitlow(bits);
    float halfWidth = .5 * labelWidth(min(guideLabel(slot), 172u)) + 20.;
    float centre = 0.;
    bits &= bits - 1;
    if (bits) {
        uint second = firstbitlow(bits);
        float other = .5 * labelWidth(min(guideLabel(second), 172u)) + 20.;
        bool right = p.x >= halfWidth - other;
        centre = right ? halfWidth + 2.0 : -other - 2.0;
        if (right) {
            slot = second;
            halfWidth = other;
        }
    }
    float2 q = float2(p.x - centre, dy);
    float2 edge = abs(q);
    if (edge.x >= halfWidth || edge.x + edge.y >= halfWidth + 11.) return 0;

    Target t;
    if (halfWidth <= 20. || !readTarget(g, slot, t)) return 0;
    float glyph;
    [branch] if (q.x + halfWidth < 28.) {
        // The fixed panel still needs a bearing outside the six-subtile radius.
        // Keep the four-subtile arrival color shared with the edge layout.
        bool diamond = !t.approximate && dot(t.offset, t.offset) <= 36.;
        float sd = markerDistance((q + float2(halfWidth - 15., 0))/1.00000, isometric(t.offset), diamond, t.approximate);
        glyph = saturate(.55 + sd);
    } else {
        glyph = textCoverage(t.id, q - float2(14, 0));
    }
    return panelInk(accentFor(t, t.arrived), glyph);
}

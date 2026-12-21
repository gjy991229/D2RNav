// Proportional captions. All arrays live in the shader's immediate data.
uint runInfo(uint id) {
    return labelRuns[id >> 2][id & 3];
}

float labelWidth(uint id) {
    return min(float(runInfo(id) >> 15), ADAPTIVE_LIMIT);
}

#include "font.hlsli"
float glyphColumn(uint letter, int2 p, float fraction, int density) {
    p -= int2(letter >> 14, (letter >> 9) & 31)*density;
    uint w=INK_W*density, h=INK_H*density;
    if (uint(p.x) >= w || p.y < -1 || p.y >= int(h)) return 0.;
    uint base = (letter & 511) * w * h + uint(p.x);
    uint y0 = uint(max(0, p.y)), y1 = min(h - 1, uint(p.y + 1));
    float upper = p.y < 0 ? 0. : glyphTexel(base + y0 * w);
    float lower = y1 == y0 && p.y >= 0 ? 0. : glyphTexel(base + y1 * w);
    return lerp(upper, lower, fraction);
}

float textCoverage(uint id, float2 pos) {
    uint info = runInfo(id);
    float w = float(info >> 15);
    if (!info || abs(pos.x) >= min(ADAPTIVE_LIMIT, w) * .5 + .5 ||
        abs(pos.y) >= float(TILE_Y) * .5 + .5) return 0.;
    pos.x *= max(w / ADAPTIVE_LIMIT, 1.);
    int density=1;
#ifdef HD_FONT_OFFSET
    density=hdCaption?2:1;
#endif
    float2 uv = pos*density + .5 * (float2(w, TILE_Y)*density - 1.);
    int2 p = int2(floor(uv));
    float2 f = frac(uv);
    // Find the letter covering the right column of this 2x2 sample.
    // Each vector holds four starts, so 40 characters take <= 4 probes.
    uint x = uint(max(0, p.x + 1)) >> (density-1);
    uint lo = info & 2047, hi = lo + ((info >> 11) & 15) - 1;
    [loop] while (lo < hi) {
        uint mid = (lo + hi + 1) >> 1;
        if ((readGroup(mid).x >> 14) <= x) lo = mid;
        else hi = mid - 1;
    }
    uint4 group = readGroup(lo);
    uint k = (group.w >> 14) <= x ? 3 : (group.z >> 14) <= x ? 2 :
             (group.y >> 14) <= x ? 1 : 0;
    uint right = group[k], left = right;
    if ((right >> 14) == x && x != 0 && ((p.x+1)&(density-1))==0) {
        left = k ? group[(k - 1) & 3] : readGroup(max(lo,1u) - 1).w;
    }
    return lerp(glyphColumn(left, p, f.y, density),
                glyphColumn(right, p + int2(1,0), f.y, density), f.x);
}

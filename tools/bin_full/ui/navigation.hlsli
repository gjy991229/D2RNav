// WayfinderSeedT3 label IDs. Both renderers choose their own palette.
bool isGoal(uint id) {
    return id == 20 || id == 25 || id == 37 || id == 100 || id == 102 ||
           id == 108 || id == 131 || id == 132 || id >= 140;
}

bool isArrived(float2 delta, bool approximate) {
    return !approximate && dot(delta, delta) <= 16;
}

struct Target{uint id;float2 offset;bool approximate,arrived;};

static const uint WAYPOINT_ID=167;
#define ADAPTIVE_TEXT 1
#define ADAPTIVE_MAX_WIDTH 189.0
#define ADAPTIVE_LIMIT 360.0
#define TILE_X 22u
#define TILE_Y 24u
static const uint4 labelRuns[44]={
uint4(0u,2754560u,2754561u,2721794u),
uint4(2754563u,2754564u,2754565u,2754566u),
uint4(2754567u,3444744u,4821002u,3444748u),
uint4(3444750u,3444752u,4821010u,3444756u),
uint4(3444758u,2754584u,1378329u,2033690u),
uint4(2754587u,4821020u,4821022u,4821024u),
uint4(4821026u,4821028u,2721830u,2754599u),
uint4(1378344u,3444777u,3444779u,3444781u),
uint4(2689071u,2066480u,4821041u,4821043u),
uint4(4821045u,4821047u,3444793u,4132923u),
uint4(2197565u,2754622u,3444799u,3412033u),
uint4(3444803u,2754629u,3444806u,4132936u),
uint4(4132938u,4132940u,4821070u,4821072u),
uint4(4821074u,4821076u,4821078u,4821080u),
uint4(4821082u,4821084u,6199390u,4821089u),
uint4(4821091u,6199397u,4821096u,4821098u),
uint4(4821100u,2754670u,4755567u,4886641u),
uint4(4853875u,4886645u,4853879u,4886649u),
uint4(4886651u,4264061u,3444863u,4132993u),
uint4(2754691u,2754692u,2754693u,4132998u),
uint4(4100232u,4133002u,4133004u,2066574u),
uint4(2754703u,2754704u,4821137u,4821139u),
uint4(4821141u,4821143u,4821145u,4821147u),
uint4(4133021u,4133023u,2754721u,3444898u),
uint4(3412132u,2754726u,3444903u,3412137u),
uint4(5509291u,5509293u,5509295u,2754737u),
uint4(3444914u,2754740u,2754741u,2754742u),
uint4(3444919u,2721977u,2754746u,2721979u),
uint4(3444924u,2754750u,1345727u,2721984u),
uint4(3444929u,2721987u,2754756u,1345733u),
uint4(4821190u,4821192u,2754762u,2754763u),
uint4(2754764u,2001101u,2721998u,2754767u),
uint4(6199504u,6199507u,6199510u,3444953u),
uint4(4133083u,2754781u,2754782u,2722015u),
uint4(3444960u,0u,0u,0u),
uint4(1378530u,1345763u,2066660u,2754789u),
uint4(3444966u,2754792u,0u,0u),
uint4(0u,0u,5509353u,4133099u),
uint4(4133101u,1378543u,2066672u,2754801u),
uint4(1378546u,2722035u,4133108u,1378550u),
uint4(6166775u,2722042u,1378555u,0u),
uint4(2754812u,4133117u,2754815u,2066688u),
uint4(2722049u,0u,0u,0u),
uint4(0u,0u,0u,0u)};
#define FONT_OFFSET 4128u
// Proportional captions. All arrays live in the shader's immediate data.
uint runInfo(uint id) {
    return labelRuns[id >> 2][id & 3];
}

float labelWidth(uint id) {
    return min(float(runInfo(id) >> 15), ADAPTIVE_LIMIT);
}

#if MAP_MODE
float readFont(uint n){return unitsFont(n);}
#else
float readFont(uint n){return atlas.Load(int3(n%1024,n/1024,0)).a;}
#endif
uint readStart(uint i){
 uint k=4*i;
 return uint(round(readFont(k)*255))|(uint(round(readFont(k+1)*255))<<8)
       |(uint(round(readFont(k+2)*255))<<16)|(uint(round(readFont(k+3)*255))<<24);
}
uint4 readGroup(uint i){return uint4(readStart(i*4),readStart(i*4+1),readStart(i*4+2),readStart(i*4+3));}
float glyphTexel(uint offset){
#ifdef HD_FONT_OFFSET
    float sampleValue=readFont(hdCaption?HD_FONT_OFFSET+(offset>>2):offset+FONT_OFFSET);
    uint packed=uint(round(sampleValue*255.));
    return hdCaption?float((packed>>((offset&3u)*2u))&3u)/3.:sampleValue;
#else
    return readFont(offset+FONT_OFFSET);
#endif
}
float glyphColumn(uint letter, int2 p, float fraction, int density) {
    p -= int2(letter >> 14, (letter >> 9) & 31)*density;
    uint w=TILE_X*density, h=TILE_Y*density;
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

static const float paperAlpha = .72;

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

static const uint4 captionSizes[44]={
uint4(0u,3888u,3888u,3888u),
uint4(3888u,3888u,3888u,3888u),
uint4(3888u,3899u,3920u,3899u),
uint4(3899u,3899u,3920u,3899u),
uint4(3899u,3888u,3867u,3877u),
uint4(3888u,3920u,3920u,3920u),
uint4(3920u,3920u,3888u,3888u),
uint4(3867u,3899u,3899u,3899u),
uint4(3887u,3878u,3920u,3920u),
uint4(3920u,3920u,3899u,3909u),
uint4(3880u,3888u,3899u,3898u),
uint4(3899u,3888u,3899u,3909u),
uint4(3909u,3909u,3920u,3920u),
uint4(3920u,3920u,3920u,3920u),
uint4(3920u,3920u,3941u,3920u),
uint4(3920u,3941u,3920u,3920u),
uint4(3920u,3888u,3919u,3921u),
uint4(3920u,3921u,3920u,3921u),
uint4(3921u,3911u,3899u,3909u),
uint4(3888u,3888u,3888u,3909u),
uint4(3909u,3909u,3909u,3878u),
uint4(3888u,3888u,3920u,3920u),
uint4(3920u,3920u,3920u,3920u),
uint4(3909u,3909u,3888u,3899u),
uint4(3898u,3888u,3899u,3898u),
uint4(3930u,3930u,3930u,3888u),
uint4(3899u,3888u,3888u,3888u),
uint4(3899u,3888u,3888u,3888u),
uint4(3899u,3888u,3867u,3888u),
uint4(3899u,3888u,3888u,3867u),
uint4(3920u,3920u,3888u,3888u),
uint4(3888u,3877u,3888u,3888u),
uint4(3941u,3941u,3941u,3899u),
uint4(3909u,3888u,3888u,3888u),
uint4(3899u,0u,0u,0u),
uint4(3867u,3867u,3878u,3888u),
uint4(3899u,3888u,0u,0u),
uint4(0u,0u,3930u,3909u),
uint4(3909u,3867u,3878u,3888u),
uint4(3867u,3888u,3909u,3867u),
uint4(3940u,3888u,3867u,0u),
uint4(3888u,3909u,3888u,3878u),
uint4(3888u,0u,0u,0u),
uint4(0u,0u,0u,0u)};

float reserveWidth(uint id){return float(captionSizes[id>>2][id&3]&255);}
float reserveHeight(uint id){return float(captionSizes[id>>2][id&3]>>8);}

static const float magnify=1.2,reach=22.8;

float4 paintEdge(float4 scene, float2 r, float2 q, float2 direction,
                 bool onGround, Target t, float scale) {
    uint run = runInfo(t.id);
    if (!run) return 0;
    float3 tint = accentFor(t, onGround && t.arrived);
    float2 e=abs(r);
    float hw=.5*labelWidth(t.id)+6.;
    [branch] if(e.x<hw && e.y<15. && e.x+e.y<hw+11.)
        return panelInk(tint,textCoverage(t.id,r));
    if(any(abs(q)>reach))return 0.; // Rounded cache box beyond the cut corner.
    q /= magnify;
    float sd = markerDistance(q, direction, onGround, !onGround && t.approximate);
    // Edge distinguishes estimated ground points with a split diamond.
    if (onGround && t.approximate) sd = min(sd, abs(q.x) - 1.6);
    // Same 50% contour and bearing. Bound the antialias transition
    // in scene pixels, with a milder slope for diagonal diamond edges.
    float slope = clamp((onGround ? .96 : 1.20) * scale, 1., 2.2);
    float a = saturate(.5 + (sd + .05) * slope);
    float glyph = lerp(a, a*a*(3.-2.*a), .30);
    return float4(tint * glyph, glyph);
}

static const uint PIN_BIT=1024;
#if MAP_MODE
// placement_grid reserves halfWidth+20 beside an arrow and up to 29
// vertically. Retain that clearance when the physical quad rounds down.
static const float2 captionSpan=float2(.5*ADAPTIVE_MAX_WIDTH+7.,15.);
static const float2 captionGap=captionSpan+float2(20.,14.);
// The producer bins unscaled plates. When a map step makes them larger
// in local units, include neighbouring cells before rejecting a pixel.
uint mapCaptionMask(uint base,float2 delta,float2 bounds,float2 inkRatio){
    float2 cells=float2(64.,36.);
    float2 p=(.5+.5*delta/bounds)*cells;
    uint2 cell=uint2(clamp(p,0.,cells-1.));
    uint mx=p3NByte(base+cell.x/4u,cell.x&3u);
    uint my=p3NByte(base+16u+cell.y/4u,cell.y&3u);
    [branch]if(any(inkRatio>1.0001)){
        float2 extra=max(0.,inkRatio-1.)*(captionSpan+captionGap);
        float2 pad=extra*.5*cells/bounds;
        uint2 lo=uint2(clamp(p-pad,0.,cells-1.));
        uint2 hi=uint2(clamp(p+pad,0.,cells-1.));
        [loop]for(uint x=lo.x;x<=hi.x;++x)if(x!=cell.x)mx|=p3NByte(base+x/4u,x&3u);
        [loop]for(uint y=lo.y;y<=hi.y;++y)if(y!=cell.y)my|=p3NByte(base+16u+y/4u,y&3u);
    }
    return mx&my;
}
float4 renderPins(float2 px,float2 inkRatio,float scale,uint viewID,uint mask){
    const float2 origin=0.;
#else
float4 renderPins(float2 px,float2 origin,float2 limit,float2 units,float scale,uint viewID,float2 size){
#endif
    float4 layer=0,scene=0;
    uint base=259+viewID*82;
    #if !MAP_MODE
    float2 bounds=viewID?limit+23.:size*.5;

    uint2 cell=min(uint2(saturate(.5+.5*(px-origin)/bounds)*uint2(64,36)),uint2(63,35));
    uint mask=p3NByte(base-216u+cell.x/4u,cell.x&3u)&p3NByte(base-200u+cell.y/4u,cell.y&3u);
    #endif

    Target label=(Target)0;float2 saved=0.;bool nearTarget=false;
    [loop]while(mask) {
        uint idx=firstbitlow(mask);mask&=mask-1;
        uint bits;
        float2 mark,lab,d;

        uint pos=base+25+7*idx;
        mark=origin+asfloat(uint2(wordAt(pos+1),wordAt(pos+2)));
        lab=origin+asfloat(uint2(wordAt(pos+3),wordAt(pos+4)));
        #if MAP_MODE
        precise float2 q=(px-mark)/inkRatio;
        lab+=clamp(lab-mark,-captionGap,captionGap)*max(0.,inkRatio-1.);
        precise float2 r=(px-lab)/inkRatio;
        if(any(abs(q)>reach)&&any(abs(r)>captionSpan))continue;
        #else
        if(any(abs(px-mark)>reach)&&any(abs(px-lab)>float2(.5*ADAPTIVE_MAX_WIDTH+7.,15.)))continue;
        #endif
        bits=wordAt(pos);
        Target t=(Target)0;
        t.id=bits&255;
        if(t.id==0 || t.id>=173 || skipID(t.id))continue;
        t.approximate=(bits&256)!=0;t.arrived=(bits&512)!=0;
        bool pin=(bits&PIN_BIT)!=0;
        // Give the 2.1.0 marker priority at a close caption boundary.
        #if !MAP_MODE
        precise float2 q=ART_LOCAL(px-mark);
        precise float2 r=ART_LOCAL(px-lab);
        #endif
        [branch]if(all(abs(q)<=reach)){
            d=asfloat(uint2(wordAt(pos+5),wordAt(pos+6)));
            float4 ink=paintEdge(scene,1000.,q,d,pin,t,scale);
            if(ink.a>0.){layer=ink;mask=0u;}
        }
        if(label.id==0 && all(abs(r)<float2(.5*ADAPTIVE_MAX_WIDTH+7.,15.))){
            float2 room=float2(reserveWidth(t.id),reserveHeight(t.id))-abs(r);
            if(all(room>0.) && room.x+room.y>4.){
                label=t;saved=r;nearTarget=pin;
            }
        }
    }
    [branch]if(layer.a==0. && label.id!=0)
        layer=paintEdge(scene,saved,1000.,0.,nearTarget,label,scale);
 return layer;
}

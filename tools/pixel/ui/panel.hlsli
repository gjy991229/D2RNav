static const uint WF_CAPACITY = 8;
static const uint WF_LIMIT = 216;
static const uint WF_SEED = 217;
static const uint WF_FLAGS = 225;
static const uint WF_POSITION = 227;
static const uint WF_FILTERED = 228;
static const uint WF_FRACTION = 229;
static const uint WF_STATUS = 236;
static const uint WF_AREA = 239;
static const uint WF_ORIGIN = 240;
static const uint WF_SPAN = 241;
static const uint WF_POINTS = 244;
static const uint WF_IDS = 252;
static const uint WF_VERSION = 0x57460100u;
static const uint WF_EMPTY = 0;
static const uint WF_SEEDED = 1;
static const uint WF_LOCATED = 2;
static const uint WF_GUIDING = 3;

int2 pairOf(uint p){return int2(p&65535,p>>16);}
bool readGuide(out uint area,out uint valid,out uint approx){
 area=wordAt(WF_AREA);
 uint flags=wordAt(WF_FLAGS);
 valid=(flags>>8)&255;approx=(flags>>16)&255;
 return area>=1 && area<=136 && valid!=0 && !(approx&~valid);
}
uint guideLabel(uint slot){return (wordAt(WF_IDS+(slot>>2))>>(8*(slot&3)))&255;}
// Preserve slot identity, including sparse masks and repeated destination IDs.
struct Guide {
    uint area, valid, approx;
    int2 hero;
    float2 fine;
};

float2 targetOffset(Guide g, uint slot) {
    float2 v = float2(pairOf(wordAt(WF_POINTS + slot)) - g.hero) - g.fine;
    // Aim at the HD tower opening. Keep the original logical warp point.
    if (g.area == 6 && ((wordAt(WF_IDS+(slot>>2)) >> (8*(slot&3))) & 255) == 20)
        v += float2(.75, -4.);
    return v;
}


bool loadGuide(out Guide g) {
    g = (Guide)0;
    if (!readGuide(g.area, g.valid, g.approx)) return false;
    uint position = wordAt(WF_FILTERED);
    uint fraction = wordAt(WF_FRACTION);
    g.valid &= ~(fraction >> 8);
    if (!g.valid) return false;
    uint code = fraction & 255;
    g.fine = float2(int(code << 28) >> 28, int(code << 24) >> 28) / 16.;
    g.hero = pairOf(position) - pairOf(wordAt(WF_ORIGIN));
    return true;
}

struct Target {
    uint id;
    float2 offset;
    bool approximate, arrived;
};

bool readTarget(Guide g, uint slot, out Target t) {
    t.id = guideLabel(slot);
    t.offset = targetOffset(g, slot);
    t.approximate = ((g.approx >> slot) & 1) != 0;
    t.arrived = isArrived(t.offset, t.approximate);
    return t.id > 0 && t.id < 173;
}

float2 isometric(float2 d){return float2(d.x-d.y,.5*(d.x+d.y));}
#define NAV_EDGE 2
#define NAV_PANEL 1
static const uint WAYPOINT_ID=167;

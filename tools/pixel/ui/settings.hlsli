#define PANEL_Y @PANEL_Y@
#define COW_TINT float4(float3(0.8000000,0.6235294,1.0000000),0.8500)
#define COW_SCALE 1.0000
#define BOSS_SCALE 1.0000
#define GLYPH_COUNT @GLYPHS@
#define COW_CACHE 1
#define CROWN_ONLY 0
#define FIXED_MARKER 0
#define SHOW_BOSS 1
#define SHOW_CROWN 1
#define SHOW_DOT 1
#define SHOW_NAMES 1
#define BOSS_NAMES 1
#define DANGER_NAMES 1
#define SHOW_LINE 1
static const uint omitted[6]={0u,0u,0u,0u,738385920u,64u};
bool skipID(uint id){return (omitted[min(id/32,5)]&(1u<<(id%32)))!=0;}
#define CUSTOM_UI 1
#define MAP_MODE @MAP@
#define PANEL_MODE @PANEL@
#define COMPACT_PANEL @COMPACT@
#define DRAW_MONSTERS 1
#define DIAGNOSTICS 1
#define CONTENT_SCALE 0.8000

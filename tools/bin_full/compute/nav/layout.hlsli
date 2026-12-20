#include "display.hlsli"
#define pairOf unpack
#include "offset_grid.hlsli"
#undef pairOf
#include "placement_grid.hlsli"

#ifdef NAV_LAYOUT_TEMPLATE
// One identifiable instruction, replaced by the editor's packed constant
// after DXC has optimized all consumers of the three independent fields.
uint navOptions(uint nonce){return min(nonce,0x34512812u);}
#else
// Full zhCN defaults. Both limits are percentages.
uint navOptions(uint nonce){return 80u|(80u<<8)|(240u<<16);}
#endif
// One lane per layout. Local offsets keep corner and centre maps movable.
void publishLayout(uint viewID){
 uint start=viewID*82;
 float2 size=float2(1080.*cam[1].w/cam[1].z,1080.);
 if(!(size.x>=640 && size.x<=8000))size.x=1920.;
 float2 units=float2(cam[21].x*size.x,-cam[21].y*1080.);
 if(!(units.x>7.2&&units.x<172.8&&units.y>2.88&&units.y<86.4))units=float2(28.8,14.4);
 float2 bounds=.5*size;
 uint options=navOptions(env[49].z);
 float2 limit=bounds*float2(options&255,(options>>8)&255)*.01;
 float reserve=float((options>>16)&1023);
 if(viewID){
  bool mini=viewID==2;
  limit=min((mini?float2(.16,.155):float2(.24,.255))*size-16.,mini?float2(285,143):float2(428,253));
  // Units already halves the corner quad. Match the local .70 zoom in
  // hud_modes.OPEN_MAP so nearby pins coincide with the same map point.
  units=3.2*(mini?.70:1.)*float2(1.,.5);
  bounds=limit+23.;
 }
 Guide g=(Guide)0;
 uint flags=packet[WF_FLAGS-216];
 uint fraction=packet[WF_FRACTION-216];
 g.area=packet[WF_AREA-216];
 g.valid=((flags>>8)&255)&~(fraction>>8);
 g.approx=(flags>>16)&255;
 g.hero=unpack(packet[WF_FILTERED-216])-unpack(packet[WF_ORIGIN-216]);
 g.fine=float2(int(fraction<<28)>>28,int(fraction<<24)>>28)/16.;
 uint n=0;
 if(packet[WF_STATUS-216]==(WF_VERSION|WF_GUIDING)&&g.area>=1&&g.area<=136)
  n=placeTargets(g,limit,units,viewID,.5*size,reserve);
 // Word 422 holds the render height for the map's UV pitch check.
 cells[start+81]=viewID==1?uint(round(rcp(max(cam[1].w,1.e-6)))):asuint(size.x);
 [loop]for(uint i=0;i<n;i++){
  uint4 a=lookup[viewID*16+i],b=lookup[viewID*16+i+8];
  uint pos=start+25+i*7;
  cells[pos]=b.w;cells[pos+1]=a.x;cells[pos+2]=a.y;
  cells[pos+3]=b.x;cells[pos+4]=b.y;cells[pos+5]=a.z;cells[pos+6]=a.w;
  float2 m=asfloat(a.xy),l=asfloat(b.xy);
  float2 extent=float2(asfloat(b.z),15.);
  float2 lo=min(m-23.,l-extent)-1.;
  float2 hi=max(m+23.,l+extent)+1.;
  uint2 first=min(uint2(saturate(.5+.5*lo/bounds)*uint2(64,36)),uint2(63,35));
  uint2 last=min(uint2(saturate(.5+.5*hi/bounds)*uint2(64,36)),uint2(63,35));
  [loop]for(uint x=first.x;x<=last.x;x++)cells[start+x/4]|=(1u<<i)<<((x%4)*8);
  [loop]for(uint y=first.y;y<=last.y;y++)cells[start+16+y/4]|=(1u<<i)<<((y%4)*8);
 }
}

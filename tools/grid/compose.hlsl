#include "map.hlsli"
#include "display.hlsli"
#include "contract.hlsli"
Texture3D<float4> volume:register(t48);
cbuffer Env:register(b10){uint4 env[50];}
uint part(uint k){
 return uint(round(-2048*volume.Load(int4(k%32,k/1024,(k/32)%32,0)).w))-1;
}
uint wordAt(uint slot){
 uint k=3*(896+slot-216);
 return part(k)|(part(k+1)<<11)|(part(k+2)<<22);
}
int2 pairOf(uint p){return int2(p&65535,p>>16);}
bool readGuide(out uint area,out uint valid,out uint approx){
 area=wordAt(WF_AREA);
 uint flags=wordAt(WF_FLAGS);
 valid=(flags>>8)&255;approx=(flags>>16)&255;
 return area>=1 && area<=136 && valid!=0 && !(approx&~valid);
}
uint guideLabel(uint slot){return (wordAt(WF_IDS+(slot>>2))>>(8*(slot&3)))&255;}
#include "target.hlsli"
float2 isometric(float2 d){return float2(d.x-d.y,.5*(d.x+d.y));}
#define NAV_EDGE 2
#define NAV_PANEL 1
#include "drawing.hlsli"
#if NAV_STYLE==NAV_PANEL
#include "panel.hlsli"
#else
#include "edge.hlsli"
#include "layout_ps.hlsli"
#endif

float4 overlay(float2 uv){
 uint w,h;UI.GetDimensions(w,h);
 float2 pixels=float2(w,h);
 if(w<640||h<360)return 0;
 float scale=h/1080.;
 float2 size=pixels/scale;
 float2 px=(floor(uv*pixels)+.5)/scale;
#if NAV_STYLE==NAV_PANEL
 float2 p=px-size*float2(.5,PANEL_Y);
 [branch]if(abs(p.x)>panelRadius||p.y< -125||p.y>32)return 0;
#elif MINI_MAP
 bool middle=all(abs(uv-.5)<float2(.26,.29));
 bool side=uv.y<.40 && abs(uv.x-.5)>.14;
 [branch]if(!middle&&!side)return 0;
#endif
 uint3 dim;volume.GetDimensions(dim.x,dim.y,dim.z);
 [branch]if(any(dim!=uint3(32,8,32)))return 0;
 [branch]if(env[49].z-wordAt(256)>1 || wordAt(WF_STATUS)!=(WF_VERSION|WF_GUIDING))return 0;
#if NAV_STYLE==NAV_PANEL
 return drawPanel(p);
#else
 uint viewID=0;
 float2 origin=.5*size;
 float2 limit=origin*RANGE_FACTOR;
 float2 units=float2(asfloat(wordAt(257)) * size.x,-asfloat(wordAt(258))*1080.);
 if(!(units.x>7.2&&units.x<172.8&&units.y>2.88&&units.y<86.4))units=float2(28.8,14.4);
#if MINI_MAP
 float2 anchor=0;float width=0;
 float sc=clamp(scale,.8,2.5);
 bool mini=false;
 // The corner and centre rectangles overlap. Test the icon before
 // choosing a projection so labels spanning that overlap stay intact.
 uint seen=findMap(.5,pixels,sc,anchor,width);
 if(!seen){
  mini=true;
  seen=findMap(float2(1./6.,1./6.),pixels,sc,anchor,width);
  if(!seen)seen=findMap(float2(5./6.,1./6.),pixels,sc,anchor,width);
 }
 if(!seen){
  if(FOLLOW_MAP)return 0;
  mini=MAP_SIDE!=0;
  anchor=(mini?float2(MAP_SIDE==1?1./6.:5./6.,1./6.):.5)*pixels+float2(2,-8)*scale;
  width=(mini?8.:16.)*scale;
 }
 viewID=mini?2:1;
 origin=anchor/scale;
 limit=min((mini?float2(.16,.155):float2(.24,.255))*size-16.,mini?float2(285,143):float2(428,253));
 units=float2(1,.5)*max(.125,round(width*.25)*.125)*6.4/scale;
 [branch]if(any(abs(px-origin)>limit+reach))return 0;
#endif
#ifdef CACHED
 return renderPins(px,origin,limit,units,scale,viewID,size);
#else
 return renderPins(px,origin,limit,units,scale);
#endif
#endif
}
float4 main(Fragment f):SV_Target{
 float4 ink=overlay(f.packed.zw);
 // Single exit so the stock composition always runs.
 return ink;
}

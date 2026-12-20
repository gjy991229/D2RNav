#include "transport.hlsli"
#if DRAW_MONSTERS
#include "markers.hlsli"
#endif
#include "navigation.hlsli"

float4 main(float4 position:SV_Position,float2 uv:TEXCOORD0):SV_Target{
 uint w,h;atlas.GetDimensions(w,h);
 uint now=env[49].z;
 #if !MAP_MODE
 [branch]if((w==6144&&h==2160)||(w==3072&&h==1080)){
    float scale=rcp(max(.0001,abs(ddy(uv.y))*1080.));
    float2 local=(uv-.5)*float2(3072,1080);
    #if PANEL_MODE
    // A fixed panel is independent of the screen-edge coverage masks.
    [branch]if(p3HasField()){
       float2 size=float2(asfloat(p3FastWord(2u,124u)),1080.);
       float2 px=local+.5*size;
       float2 p=px-size*float2(.5,PANEL_Y);
       [branch]if(abs(p.x)>panelRadius||p.y< -125||p.y>32)discard;
       P3Stream nav=p3Packet(2u,now);
       [branch]if(nav.state==0u&&nav.mode==0x57460103u&&size.x>=640.&&size.x<=8000.){
          float4 ink=drawPanel(p);
          if(ink.a>0)return float4(ink.rgb/max(ink.a,.0001),ink.a);
       }
    }
    #else
    // Only prefilter on coverage. No text or target is drawn until the full
    // original header and independent N stamp have passed.
    [branch]if(p3HasField()){
    uint iy=min(uint(saturate(.5+local.y/1080.)*36.),35u);
    uint yMask=p3NByte(59u+iy/4u,iy&3u);
    [branch]if(yMask){
    float2 size=float2(asfloat(p3FastWord(2u,124u)),1080.);
    [branch]if(size.x>=640.&&size.x<=8000.){
    float2 origin=.5*size;
    uint ix=min(uint(saturate(.5+local.x/size.x)*64.),63u);
    [branch]if(yMask&p3NByte(43u+ix/4u,ix&3u)){
    P3Stream nav=p3Packet(2u,now);
    [branch]if(nav.state==0u&&nav.mode==0x57460103u){
       float4 ink=renderPins(local+origin,origin,0,0,scale,0,size);
       if(ink.a>0)return float4(ink.rgb/max(ink.a,.0001),ink.a);
    }
    }}}}
    #endif
    discard;
 }
 #endif
 #if DRAW_MONSTERS || MAP_MODE || DIAGNOSTICS
 bool low=w==7968&&h==668;
 [branch]if(low||(w==15920&&h==1332)){
   float2 q=uv*float2(w,h);
   float pitch=low?996:1990;
   uint frame=uint(floor((q.x+.5)/pitch));
   float2 center=float2(frame*pitch+(low?497:994),low?332.5:665);
   float2 px=(q-center)*(low?.9375:.46875);
   mapPixelsPerUnit=rcp(max(float2(abs(ddx(px.x)),abs(ddy(px.y))),.001));
   [branch]if(frame==0u&&all(abs(px)<float2(452,305))){
      bool haveField=p3HasField();
      #if DIAGNOSTICS
      // The small status mark belongs to the native player glyph.
      [branch]if(haveField&&abs(px.x)<3.&&px.y>11.&&px.y<14.){
         P3Stream status=p3Packet(2u,now);
         if(!status.state&&status.mode!=0x57460103u)
            return float4(status.mode==0x57460101u?float3(1,.65,0):
                          status.mode==0x57460102u?float3(.2,.55,1):float3(1,.12,.05),1);
      }
      #endif
      #if DRAW_MONSTERS || MAP_MODE
      #if DRAW_MONSTERS
      P3Stream g=p3Volume(now),b=p3Empty();
      [branch]if(g.state==0u && g.stamp!=now && haveField && !p4GridOnly()){
        [branch]if(p3Raw(928u)==(now&7u))b=p3Packet(1u,now);
      }
      uint route=p3Pick(b,g);
      [branch]if(route!=0u||haveField){
         p3UseGrid=(route==2u);
         uint camera;
         [branch]if(p3UseGrid)camera=p3Grid(104u);
         else camera=p3FastWord(1u,104u);
         float2 dimensions=float2(camera&65535u,camera>>16);
      #else
      [branch]if(haveField){
         float2 dimensions=0;
      #endif
      #if MAP_MODE
         // N carries its own viewport even when neither M route is live.
         // Prefer the current monster camera when Grid alone is available.
         [branch]if(haveField&&now-p3FastWord(2u,40u)<=1u){
            float width=asfloat(p3FastWord(2u,124u));
            uint height=p3FastWord(2u,206u);
            if(width>=640.&&width<=8000.&&height>0u)
               dimensions=float2(width*height/1080.,height);
         }
      #endif

    precise float2 mapPx=px;
    float2 size=float2(1080.*dimensions.x/max(1.,dimensions.y),1080.);
    if(dimensions.y>0. && size.x>=640. && size.x<=8000.){
      float2 pivot=position.xy/mapPixelsPerUnit-px;
      bool right=pivot.x>size.x;
      bool mini=right || pivot.y<445. || (pivot.x<size.x*.40 && pivot.y<490.);
      // Reconstruct the player quad's screen origin independently of the target.
      // Only the reference point snaps to pixels. Keep subpixel target offsets.
      float2 observed=round(position.xy-px*mapPixelsPerUnit);
      float2 home=mini?float2(right?5./6.:1./6.,1./6.):.5;
      // Recover a whole viewport height, not a rounded texel scale. At 900p
      // a 1/120 step misplaced the right corner by eight physical pixels.
      // The native miniTileScale is 1/2; the HD atlas pitch is 15/16.
      float tileScale=mini?.5:1.;
      float unitScale=mapPixelsPerUnit.y/tileScale;
      float2 nominal=size*home;
      // Distinguish the two possible atlas pitches using scale before
      // position. Moving the map changes position but not the measured scale.
      float rawHeight=unitScale*1080.;
      float cameraHeight=dimensions.y;
      // Try a nearby quarter-step UI ratio, but only accept a viewport matched
      // to within four physical pixels. Otherwise use the measured geometry.
      float ratio=clamp(round(3.875*rawHeight/max(cameraHeight,1.)),4.,8.)*.25;
      float viewport=round(cameraHeight*ratio);
      bool hd=abs(rawHeight*.9375-viewport)<4. ||
              (abs(rawHeight-viewport)>=4. && abs(observed.x-nominal.x*unitScale*.9375)<abs(observed.x-nominal.x*unitScale));
      float pitchScale=hd?.9375:1.;
      float inferred=rawHeight*pitchScale;
      float scale=(abs(inferred-viewport)<4.?viewport:round(inferred))/1080.;
      float pixelsPerUnit=scale*tileScale/pitchScale;
      float2 ref=round((nominal+(hd?float2(2.,mini?-4.:-7.):0.))*scale);
      // The two corner layouts can have different top margins.
      if(mini){
        float shifted=round((nominal.y+(right?35.:44.))*scale);
        if(abs(observed.y-shifted)<abs(observed.y-ref.y))ref.y=shifted;
      }
      float2 offset=observed-ref;
      // Lock out the small alternating displacement. Blend back to the real
      // icon outside the anchor so a manually moved map still follows the user.
      float radius=max(3.,scale*5.);
      float2 drift=smoothstep(radius,3.*radius,abs(offset));
      float2 anchor=(position.xy-ref)/max(pixelsPerUnit,.001);
      mapPx=anchor+(px-anchor)*drift;
      // Affix plate edges use this derivative too.
      mapPixelsPerUnit=lerp(pixelsPerUnit.xx,mapPixelsPerUnit,drift);
      #if MAP_MODE
      // Match publishLayout's local units before consulting the N mask.
      float zoom=mini?.70:1.;
      float2 limit=min((mini?float2(.16,.155):float2(.24,.255))*size-16.,
                       mini?float2(285,143):float2(428,253));
      float2 delta=mapPx*zoom;
      [branch]if(haveField&&all(abs(delta)<=limit+23.)){
         uint viewID=mini?2u:1u,base=43u+viewID*82u;
         uint2 cell=min(uint2(saturate(.5+.5*delta/(limit+23.))*uint2(64,36)),uint2(63,35));
         uint mask=p3NByte(base+cell.x/4u,cell.x&3u)&p3NByte(base+16u+cell.y/4u,cell.y&3u);
         [branch]if(mask){
            P3Stream nav=p3Packet(2u,now);
            [branch]if(nav.state==0u&&nav.mode==0x57460103u){
               float4 ink=renderPins(delta,0,limit,0,pixelsPerUnit/zoom,viewID,size);
               if(ink.a>0)return float4(ink.rgb/max(ink.a,.0001),ink.a);
            }
         }
      }
      #endif
    }

         #if DRAW_MONSTERS
         #ifdef MAP_SCALE
         mapPx/=MAP_SCALE;
         #endif
         [branch]if(route==0u&&p3Visible(mapPx)){
             b=p3Packet(1u,now);route=p3Pick(b,g);
         }
         [branch]if(route!=0u){
         float4 ink=drawMap(mapPx);
         if(ink.w>0)return markerColor(ink);
         }
         #endif
      }
      #endif
   }
   if(any(abs(px)>float2(17,9)))discard;
 }
 #endif
 return 12345.625;
}

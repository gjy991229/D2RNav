#ifndef CONTENT_SCALE
#define CONTENT_SCALE 1.0
#define ART_LOCAL(p) p
#else
// Leave unscaled expressions intact for the standalone 100% FXC baseline.
#define SCALED_CONTENT 1
#define ART_LOCAL(p) ((p)/CONTENT_SCALE)
#endif
#include "transport.hlsli"
#if DRAW_MONSTERS
#include "markers.hlsli"
#endif
#include "navigation.hlsli"


float4 main(float4 position:SV_Position,float2 uv:TEXCOORD0):SV_Target{
 uint w,h;atlas.GetDimensions(w,h);
 uint now=env[49].z;
 #if !MAP_MODE
 #if COMPACT_PANEL
 const uint2 canvas=uint2(3072,540);
 #else
 const uint2 canvas=uint2(3072,1080);
 #endif
 [branch]if(all(uint2(w,h)==canvas*2u)||all(uint2(w,h)==canvas)){
    float scale=CONTENT_SCALE*rcp(max(.0001,abs(ddy(uv.y))*float(canvas.y)));
    #ifdef CUSTOM_UI
    hdCaption=scale>1.2;
    #endif
    float2 local=(uv-.5)*float2(canvas);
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
 #if COW_CACHE
 bool low=w==16368&&(h==1264||h==2768);
 [branch]if(low||(w==16368&&(h==2524||h==5536))){
   float pitch=2046;
   float2 origin=float2(1022,h*.5-(low?1.5:1.));
 #else
 bool low=w==7968&&h==668;
 [branch]if(low||(w==15920&&h==1332)){
   float pitch=low?996:1990;
   float2 origin=float2(low?497:994,low?332.5:665);
 #endif
   float2 q=uv*float2(w,h);
   uint frame=uint(floor((q.x+.5)/pitch));
   float2 center=float2(frame*pitch+origin.x,origin.y);
   float2 px=(q-center)*(low?.9375:.46875);
   mapPixelsPerUnit=rcp(max(float2(abs(ddx(px.x)),abs(ddy(px.y))),.001));
   bool localMap=all(abs(px)<float2(452,305));
   [branch]if(frame==0u){
      [branch]if(!localMap){
         #if DRAW_MONSTERS && COW_CACHE
         // M82's fixed-index flag is only a cheap reject for the expanded margin.
         // Drawing still needs validated M and N packets for this visit.
         if(!p3HasField())discard;
         uint3 dim;volume.GetDimensions(dim.x,dim.y,dim.z);
         bool anyCow=gridBit(82u,16u);
         if(all(dim==uint3(32,8,32)))anyCow=anyCow||((p3Piece(247u)&32u)!=0u);
         if(!anyCow)discard;
         #else
         discard;
         #endif
      }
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
      #if MAP_MODE && DRAW_MONSTERS
      // The current N viewport wins in Map. Do not fetch a camera that
      // will be overwritten, or validate M before a pixel can use it.
      float2 dimensions=0.;
      [branch]if(haveField && now-p3FastWord(2u,40u)<=1u){
         float width=asfloat(p3FastWord(2u,124u));
         uint height=p3FastWord(2u,206u);
         if(width>=640.&&width<=8000.&&height>0u)
            dimensions=float2(width*height/1080.,height);
      }
      bool deferM=haveField && dimensions.y>0.;
      P3Stream g=p3Empty(),b=p3Empty();
      uint route=0u;
      [branch]if(!deferM){
         route=chooseMarkers(now,haveField,b,g);
         uint camera=0u;
         [branch]if(p3UseGrid)camera=p3Grid(104u);
         else if(haveField)camera=p3FastWord(1u,104u);
         dimensions=float2(camera&65535u,camera>>16);
      }
      [branch]if(route!=0u||haveField){
      #else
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

      #endif

    precise float2 mapPx=px;
    float2 mapPerFrame=1.;
    float2 size=float2(1080.*dimensions.x/max(1.,dimensions.y),1080.);
    if(dimensions.y>0. && size.x>=640. && size.x<=8000.){
      #if MAP_MODE
      float2 observed=round(position.xy-px*mapPixelsPerUnit);
      // Even at 2x output the lowest corner anchor is 224*2/1080
      // scene heights. Side panels can move the centre across either X cutoff.
      bool cornerY=observed.y<dimensions.y*.45;
      bool right=cornerY && observed.x>mapPixelsPerUnit.y*size.x;
      bool mini=right || (cornerY && observed.x<dimensions.x*.4);
      #else
      float2 pivot=position.xy/mapPixelsPerUnit-px;
      bool right=pivot.x>size.x;
      bool mini=right || pivot.y<445. || (pivot.x<size.x*.40 && pivot.y<490.);
      // Reconstruct the player quad's screen origin independently of the target.
      // Only the reference point snaps to pixels. Keep subpixel target offsets.
      float2 observed=round(position.xy-px*mapPixelsPerUnit);
      #endif
      float2 home=mini?float2(right?5./6.:1./6.,1./6.):.5;
      // Recover a whole viewport height, not a rounded texel scale. At 900p
      // a 1/120 step misplaced the right corner by eight physical pixels.
      // The native miniTileScale is 1/2; the HD atlas pitch is 15/16.
      float tileScale=mini?.5:1.;
      float unitScale=mapPixelsPerUnit.y/tileScale;
      float2 nominal=size*home;
      float rawHeight=unitScale*1080.;
      float cameraHeight=dimensions.y;
      #if MAP_MODE
      // The camera can be downscaled, and the map pitch can be rounded
      // independently of the HUD. Recover the UI ratio from the origin.
      // A pan must not change it when the atlas already matches the UI.
      // The waypoint panel translates the centre horizontally. Measure
      // height on the unaffected axis and retain X for map translation only.
      float axis=mini?observed.x:observed.y;
      float expected=mini?nominal.x:nominal.y-7.;
      float originHeight=axis*1080./expected;
      float ratio=clamp(round(4.*originHeight/cameraHeight),4.,8.)*.25;
      float viewport=round(cameraHeight*ratio);
      float pitchViewport=round(cameraHeight*.25*clamp(round(3.875*rawHeight/cameraHeight),4.,8.));
      if(min(abs(rawHeight-pitchViewport),abs(rawHeight*.9375-pitchViewport))<4. &&
         abs(axis-expected*pitchViewport/1080.)<32.)viewport=pitchViewport;
      bool hd=abs(rawHeight-viewport)>=4.;
      float pitchScale=hd?.9375:1.;
      float scale=viewport/1080.;
      // Snap native pitch independently of the output scale to keep
      // positions stable when either edge of the quad rounds by one pixel.
      float measured=rawHeight*pitchScale;
      const float pitchStep=1080./16.;
      float stepped=round(measured/pitchStep)*pitchStep;
      float mapHeight=abs(measured-viewport)<4.?viewport:
                      (abs(measured-stepped)<4.?stepped:measured);
      float pitchY=mapHeight/1080.*tileScale/pitchScale;
      float pitchX=mapPixelsPerUnit.x;
      float snappedX=round(100.*pitchX/pitchY)*.01*pitchY;
      float frameWidth=pitch*(low?.9375:.46875);
      #if COW_CACHE
      if(abs(pitchX-snappedX)*frameWidth<(low?2.:1.25))pitchX=snappedX;
      #else
      if(abs(pitchX-snappedX)*frameWidth<1.25)pitchX=snappedX;
      #endif
      float2 pixelsPerUnit=float2(pitchX,pitchY);
      #else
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
      #endif
      #if MAP_MODE
      // Atlas pitch and HUD margin are independent. A unit-pitch quad
      // with HD margins would sit outside the centre dead zone at rest.
      bool hdOrigin=hd || (!mini && abs(observed.y-round((nominal.y-7.)*scale))<=max(2.,3.*scale));
      float2 ref=round((nominal+(hdOrigin?float2(2.,mini?-4.:-7.):0.))*scale);
      #else
      float2 ref=round((nominal+(hd?float2(2.,mini?-4.:-7.):0.))*scale);
      #endif
      // The two corner layouts can have different top margins.
      if(mini){
        float shifted=round((nominal.y+(right?35.:44.))*scale);
        if(abs(observed.y-shifted)<abs(observed.y-ref.y)){
          ref.y=shifted;
          #if MAP_MODE
          ref.x=round((nominal.x+2.)*scale);
          #endif
        }
      }
      float2 offset=observed-ref;
      // Lock out the small alternating displacement. Blend back to the real
      // icon outside the anchor so a manually moved map still follows the user.
      float radius=max(3.,scale*5.);
      float2 drift=smoothstep(radius,3.*radius,abs(offset));
      float2 anchor=(position.xy-ref)/max(pixelsPerUnit,.001);
      mapPx=anchor+(px-anchor)*drift;
      mapPerFrame=lerp(mapPixelsPerUnit/max(pixelsPerUnit,.001),1.,drift);
      // Affix plate edges use this derivative too.
      #if MAP_MODE
      mapPixelsPerUnit=lerp(pixelsPerUnit,mapPixelsPerUnit,drift);
      #else
      mapPixelsPerUnit=lerp(pixelsPerUnit.xx,mapPixelsPerUnit,drift);
      #endif
      #if MAP_MODE
      // Match publishLayout's local units before consulting the N mask.
      float zoom=mini?.70:1.;
      float2 limit=min((mini?float2(.16,.155):float2(.24,.255))*size-16.,
                       mini?float2(285,143):float2(428,253));
      // Preserve each layout's 1080p typography. Only the marker and
      // caption centres follow the map, never the glyph or plate size.
      float inkScale=CONTENT_SCALE*scale*tileScale/(.9375*zoom);
      hdCaption=inkScale>1.2;
      float2 localScale=mapPixelsPerUnit/zoom;
      float2 delta=mapPx*zoom;
      float2 inkRatio=inkScale/localScale;
      [branch]if(localMap&&haveField&&all(abs(delta)<=limit+23.*max(1.,inkRatio))){
         uint viewID=mini?2u:1u,base=43u+viewID*82u;
         uint mask=mapCaptionMask(base,delta,limit+23.,inkRatio);
         [branch]if(mask){
            P3Stream nav=p3Packet(2u,now);
            [branch]if(nav.state==0u&&nav.mode==0x57460103u){
               float4 ink=renderPins(delta,inkRatio,inkScale,viewID,mask);
               if(ink.a>0)return float4(ink.rgb/max(ink.a,.0001),ink.a);
            }
         }
      }
      #endif
    }

         #if DRAW_MONSTERS
         // Transform the native frame along with the snapped map. The
         // resulting bounds are constant across the player sprite.
         float2 frameCenter=mapPx-px*mapPerFrame;
         float2 frameExtent=origin*(low?.9375:.46875)*mapPerFrame;
         #ifdef MAP_SCALE
         mapPx/=MAP_SCALE;
         frameCenter/=MAP_SCALE;
         frameExtent/=MAP_SCALE;
         #endif
         // Scale only the artwork. Keep the original map projection and marker lookup.
         mapPixelsPerUnit*=CONTENT_SCALE;
         #if MAP_MODE
         [branch]if(!deferM || possibleMarker(mapPx)){
            if(deferM)route=chooseMarkers(now,haveField,b,g);
         #endif
         [branch]if(route==0u&&p3Visible(mapPx)){
             b=p3Packet(1u,now);route=p3Pick(b,g);
         }
         [branch]if(route!=0u){
            float4 ink=drawMap(mapPx,frameCenter,frameExtent,p3UseGrid?g.regular:b.regular,localMap?(p3UseGrid?g.special:b.special):0u);
            if(ink.w>0)return markerColor(ink);
         }
         #if MAP_MODE
         }
         #endif
         #endif
      }
      #endif
   }
   if(any(abs(px)>float2(17,9)))discard;
 }
 #endif
 return 12345.625;
}

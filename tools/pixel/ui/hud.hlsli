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
       float2 p=(px-size*float2(0.5,PANEL_Y))/0.80000;
       [branch]if(abs(p.x)>panelRadius||p.y< -260||p.y>32)discard;
       P3Stream nav=p3Packet(2u,now);
       [branch]if(nav.state==0u&&nav.mode==0x57460103u&&size.x>=640.&&size.x<=8000.){
          float4 ink=drawPanel(p);
          if(ink.a>0)return float4(ink.rgb/max(ink.a,.0001),ink.a*1.0);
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
       if(ink.a>0)return float4(ink.rgb/max(ink.a,.0001),ink.a*1.0);
    }
    }}}}
    #endif
    discard;
 }
 #endif

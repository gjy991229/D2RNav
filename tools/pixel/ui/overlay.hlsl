float4 main(float4 position:SV_Position,float4 plane:TEXCOORD0,
            nointerpolation float4 box:TEXCOORD1,float4 frame:TEXCOORD2):SV_Target{
    plane=plane.zwxy;
    float2 uv=plane.zw;
    uint w,h;atlas.GetDimensions(w,h);
    #if !MAP_MODE
    uint now=env[49].z;
    #include "hud.hlsli"
    #endif
    bool low=w==288&&h==18;
    bool units=low||(w==560&&h==36);
    bool roundedEdge=false;
    bool corner=box.w<0.;
    box.w=abs(box.w);
    [branch]if(!units || (frame.w<0. && (frame.w>=-.99998 || box.z>=0.))){
        uv=nativeUV(plane.zwxy,box,frame);
        box=0.;units=false;
    }else [branch]if(frame.w<0.){
        float2 slope=float2(ddx(plane.x),ddy(plane.y));
        float2 image=round(rcp(max(slope,.00001)));
        float2 edge=float2(low?34.:68.,frame.z*h);
        roundedEdge=box.z< -2.5;
        bool fromRight=(roundedEdge?box.z+2.:box.z)< -1.5;
        float width=box.w*(image.y/image.x)*edge.x/edge.y;
        [branch]if(roundedEdge){
            // frame.x interpolates original screen X, box.x is the flat
            // edge. t is signed distance from that edge in sprite widths.
            float t=uv.x*w/edge.x-(fromRight?1.:0.);
            float measured=(frame.x-box.x)/t;
            // Quantize interpolation noise before rounding the map origin.
            width=round(measured*image.x*64.)/(image.x*64.);
        }
        box.x+=width*(fromRight?-.5:.5);
        box.z=width;
        frame=float4(0,0,edge/float2(w,h));
    }
    [branch]if(box.z>0 && any(abs(plane.xy-box.xy)>box.zw*float2(15.75,24.))){
        uint packed=(uint)round(saturate(-volume.Load(int4(23,0,7,0)).w)*2048.);
        if((p3Raw(880u)&1u)==0u&&(packed==0u||((packed-1u)&32u)==0u)){discard;return 0;}
    }
    // This indicator fits inside the original sprite even when no VS expansion took place.
    if(box.z<=0. && units && uv.x<.125 && abs(uv.x-.061)<.015 && abs(uv.y-.50)<.16)
        return float4(1.,.12,.05,1.);
    [branch]if(box.z>0.){
        float2 rel=0;

        [branch]if(units){
            #if MAP_MODE
            uint now=env[49].z;
            #endif
            float2 screen=round(rcp(max(float2(ddx(plane.x),ddy(plane.y)),.00001)));
            float scale=screen.y/1080.;
            float2 size=float2(screen.x/scale,1080.);
            float2 observed=round(box.xy*screen);
            float2 pitch=screen*box.zw/((frame.zw-frame.xy)*float2(w,h)*(low?.9375:.46875)*scale);
            float2 sprite=screen*box.zw;
            if(roundedEdge)pitch.y=pitch.x;
            // The geometry supplies the layout even for fixed-size icons.
            // Keep the pitch test for a small map dragged off its anchor.
            bool mini=corner || pitch.y<.75;
            bool right=mini&&box.x>.5;
            float tileScale=mini?.5:1.;
            float fitted=abs(pitch.x-pitch.y)<.075*tileScale?dot(pitch,float2(.67,.33)):pitch.y;
            // The 15/18 crop can keep the full quad height. Only its
            // horizontal pitch reliably identifies the native tile step.
            bool lowCrop=!mini && low && abs(frame.w-15./18.)<.00002 &&
                         abs(observed.y-533.*scale)<4.*scale+.5;
            if(lowCrop)fitted=pitch.x;
            bool hdPitch=abs(fitted-tileScale/.9375)<abs(fitted-tileScale);
            float standard=tileScale/(hdPitch?.9375:1.);
            float2 halfIcon=(frame.zw-frame.xy)*float2(w,h)*.5;
            float unit=low?.9375:.46875;
            bool haveField=p3HasField();
            float2 screenDelta=position.xy-observed;
            // Leave healthy / located-without-target status entirely transparent.
            [branch]if(abs(screenDelta.x)<max(1.5,2.5*scale*tileScale)&&
                       abs(screenDelta.y-14.*scale*tileScale)<max(1.5,2.*scale*tileScale)){
                if(!haveField)return float4(1.,.12,.05,1.);
                P3Stream status=p3Packet(2u,now);
                if(status.state || (status.mode & ~1u)!=0x57460102u)
                    return float4(1.,.12,.05,1.);
            }
            pitch=lerp(pitch,standard,abs(pitch-standard)*halfIcon*unit*scale<.72);
        float2 original=max((lowCrop?pitch.xx:pitch)*scale,.001);
        // An independently scaled HD icon spans 34 x 18 pixels per
        // 16 x 8 map tile. Recover the tile step before dividing out
        // the icon size (25.5 px can rasterize as 25 or 26). Cropping
        // V may or may not shrink the quad. Keep one pitch for X and Y.
        if(!mini && (frame.w>.94 || lowCrop) && abs(sprite.x-31.875*standard*scale)>.75){
            float measured=sprite.x/34.;
            float stepped=round(measured*16.)/16.;
            // Full quads can report a fractional width with interpolation
            // noise. Stabilize exact steps without rounding arbitrary zoom.
            float error=abs(sprite.x-34.*stepped);
            bool snapped=error<.01 || (error<=1.001 && abs(sprite.x-round(sprite.x))<.01);
            float actual=snapped?stepped:measured;
            float full=18.*actual;
            if(min(abs(sprite.y-full),abs(sprite.y-full*frame.w))<=1.001)original=actual;
        }
        float2 px=(position.xy-observed)/original;
        float2 nominal=size*(mini?float2(right?5./6.:1./6.,1./6.):.5);
        bool hdOrigin=hdPitch||(!mini&&abs(observed.y-round((nominal.y-7.)*scale))<=max(2.,scale*3.));
        float2 ref=round((nominal+(hdOrigin?float2(2.,mini?-4.:-7.):0.))*scale);
        if(mini){
            float shifted=round((nominal.y+(right?35.:44.))*scale);
            if(abs(observed.y-shifted)<abs(observed.y-ref.y))ref=float2(round((nominal.x+2.)*scale),shifted);
        }
        float radius=max(3.,scale*5.);
        float2 anchor=lerp(ref,observed,smoothstep(radius,3.*radius,abs(observed-ref)));
        float2 mapPx=(position.xy-anchor)/original;
        mapPixelsPerUnit=original;
        bool localMap=all(abs(px)<float2(452,305));
        [branch]if(!localMap){
            if(!haveField){discard;return 0;}
            uint packed=(uint)round(saturate(-volume.Load(int4(23,0,7,0)).w)*2048.);
            if((p3Raw(880u)&1u)==0u&&(packed==0u||((packed-1u)&32u)==0u)){discard;return 0;}
        }

            #if MAP_MODE
            [branch]if(localMap&&haveField){
                float zoom=mini?.70:1.;
                float2 limit=min((mini?float2(.16,.155):float2(.24,.255))*size-16.,
                                 mini?float2(285,143):float2(428,253));
                float inkScale=CONTENT_SCALE*scale*tileScale/(.9375*zoom);
                float2 delta=mapPx*zoom;
                float2 inkRatio=inkScale*zoom/original;
                uint viewID=mini?2u:1u;
                uint base=43u+viewID*82u;
                if(all(abs(delta)<=limit+23.*max(1.,inkRatio))){
                    uint mask=mapCaptionMask(base,delta,limit+23.,inkRatio);
                    [branch]if(mask){
                        P3Stream nav=p3Packet(2u,now);
                        [branch]if(nav.state==0u&&nav.mode==0x57460103u){
                            float4 ink=renderPins(delta,inkRatio,inkScale,viewID,mask);
                            if(ink.a>0)return float4(ink.rgb/max(ink.a,.0001),ink.a);
                        }
                    }
                }
            }
            #endif
            uint count=0u,special=0u;
            [branch]if(!haveField||possibleMarker(mapPx)){
                P3Stream b,g;
                uint route=chooseMarkers(now,haveField,b,g);
                [branch]if(!route&&haveField&&p3Visible(mapPx)){
                    b=p3Packet(1u,now);route=p3Pick(b,g);
                }
                [branch]if(route){
                    p3UseGrid=route==2;
                    count=p3UseGrid?g.regular:b.regular;
                    special=localMap?(p3UseGrid?g.special:b.special):0;
                    fixedFarm=gridBit(82,16);
                }
            }
            [branch]if(count|special){
               mapPixelsPerUnit*=CONTENT_SCALE;
               float4 ink=drawMap(mapPx,count,special);
               if(ink.w>0)return markerColor(ink);
            }
        }
        rel=(plane.xy-box.xy)/box.zw;
        if(any(abs(rel)>.5)){discard;return 0;}
        uv=lerp(frame.xy,frame.zw,rel+.5);
    }
    return float4(uv,12345.625,12345.625);
}

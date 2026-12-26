// Match the subpixel raster grid and quantize after cropping. A tiny
// interpolation error can change the sampled row, or the sampled column
// in the two-texture programs. Derivatives work in clip space as well.
float nativeCoord(float pos,float pixel,float mid,float span,float uv0,float uv1){
    float size=round(rcp(max(pixel,1.e-8)));
    float p=floor(pos*size)+.5;
    float lo=round((mid-.5*span)*size*256.)/256.;
    float hi=round((mid+.5*span)*size*256.)/256.;
    if(hi<=lo)discard;
    return round(65536.*uv0+(p-lo)*(65536.*(uv1-uv0))/(hi-lo))/65536.;
}

// Compact edges carry the original X, height and upper V multiplied by
// their interpolation weight. Ordinary vertices have zero weight. This
// also works on a triangle whose leading vertex was not expanded.
float2 nativeUV(float4 plane, float4 box, float4 frame){
    float2 uv=plane.xy;
    [branch]if(frame.w!=0. || box.z<0.){
        box.w=abs(box.w);
        // Derivatives must include helper pixels beyond the unmoved edge.
        float3 slope=ddx(float3(plane.xz,frame.w));
        float pixelY=ddy(plane.w);
        // The fixed edge can have interpolation noise of either sign.
        // No division is safe there. Keep its UV and clip the bottom
        // corner of the triangle if the other edge supplied flat bounds.
        [branch]if(abs(frame.w)<=1.e-5){
            if(box.z<0. && abs(plane.w-box.y+pixelY/512.)>=.5*box.w)discard;
        }else if(frame.w<0.){
            float weight=-frame.w;
            float vMax=frame.z/weight;
            float height=box.z<0.?box.w:frame.y/weight;
            float mid=box.z<0.?box.y:box.y+(box.w>.5?-.5:.5)*height;
            float y=plane.w-mid;
            // Match the rasterizer's half-open coverage at pixel centres.
            if(abs(y+pixelY/512.)>=.5*height)discard;
            uv.y=nativeCoord(plane.w,pixelY,mid,height,0.,vMax);
            if(slope.z!=0.){
                bool left=slope.z>0.;
                float edge=box.z<0.?box.x:frame.x/weight;
                float x=plane.z-edge;
                if((x+slope.y/512.<0.)==left)discard;
                // The interpolation weight is zero on the stationary edge.
                float2 other=plane.xz+weight*slope.xy/slope.z;
                float end=other.x-slope.x/slope.z;
                float moved=left?0.:(end>.12?68./560.:34./288.);
                #ifdef DUAL_TEXTURE_UI
                uv.x=nativeCoord(plane.z,slope.y,(edge+other.y)*.5,abs(edge-other.y),
                                 left?moved:other.x,left?other.x:moved);
                #else
                uv.x=lerp(moved,other.x,x/(other.y-edge));
                #endif
            }else{
                // A non-unit sprite can also share all four icon UVs.
                float span=abs(slope.x/slope.y);
                if(span>.25)span/=3.;
                float uMax=span>.12?68./560.:34./288.;
                bool right=box.z==-2. || box.z==-4.;
                float t=plane.x/uMax-(right?1.:0.);
                float width=(frame.x-box.x)/t;
                float x=plane.z-box.x+(right?width:0.);
                if(!(x+slope.y/512.>=0. && x+slope.y/512.<width))discard;
                #ifdef DUAL_TEXTURE_UI
                uv.x=nativeCoord(plane.z,slope.y,box.x+(right?-.5:.5)*width,width,0.,uMax);
                #else
                uv.x=x/width*uMax;
                #endif
            }
        }else{
            if(box.z<=0. || box.w<=0.)discard;
            float2 delta=plane.zw-box.xy;
            if(any(abs(delta+float2(slope.y,pixelY)/512.)>=.5*box.zw))discard;
            #ifdef DUAL_TEXTURE_UI
            uv.x=nativeCoord(plane.z,slope.y,box.x,box.z,frame.x,frame.z);
            #else
            uv.x=lerp(frame.x,frame.z,delta.x/box.z+.5);
            #endif
            uv.y=nativeCoord(plane.w,pixelY,box.y,box.w,frame.y,frame.w);
        }
    }
    return uv;
}

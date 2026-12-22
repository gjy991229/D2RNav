// geometry.hlsl: plane = (source UV, raster position in normalized screen space).
// This path must also work for the solid PS, which has no texture bindings.
float2 nativeUV(float4 plane, float4 box, float4 frame){
    float2 uv=plane.xy;
    [branch]if(frame.w!=0.){
        // Helper pixels outside the unmoved edge can have the opposite sign.
        // Take derivatives before testing that sign or the last column can vanish.
        float3 a=ddx(frame.xyw), b=ddy(frame.xyw);
        float3 du=ddx(plane.xyz);
        float2 dv=ddy(plane.xy);
        [branch]if(frame.w<0.){
            // Compact edge: frame.xy retains original positions on both sides.
            float2 q=plane.zw-frame.xy;
            float det=a.x*b.y-a.y*b.x;
            if(abs(det)<1.e-16)discard;
            float2 delta=float2(q.x*b.y-q.y*b.x,a.x*q.y-a.y*q.x)/det;
            uv+=delta.x*du.xy+delta.y*dv;
            // Use the original height when the leading vertex supplied it.
            // The inverse alone loses precision on long, narrow triangles.
            if(box.z<0.)uv.y=((plane.w-box.y)/box.w+.5)*(frame.z/-frame.w);
            // At the original pixel the moved edge has weight 1, the other 0.
            // This also clips partially filled bars with cropped source UVs.
            float2 dw=float2(a.z,b.z);
            float weight=-frame.w-dot(delta,dw);
            if(weight<-.0001 || weight>1.0001 || any(uv<0.) || uv.x>1. ||
               uv.y*(-frame.w)>frame.z)discard;
            // Both edges moved: weight is constant. geometry.hlsl maps the U
            // interval to the whole screen or one third of its width.
            float span=abs(du.x/du.z);
            if(all(dw==0.) && uv.x>span*(span>2.*68./560.?1./3.:1.))discard;
        }else{
            // A positive frame with no valid flat box cannot be reconstructed.
            if(box.z<=0. || box.w<=0.)discard;
            float2 rel=(plane.zw-box.xy)/box.zw;
            if(any(abs(rel)>.5))discard;
            uv=lerp(frame.xy,frame.zw,rel+.5);
        }
    }
    return uv;
}

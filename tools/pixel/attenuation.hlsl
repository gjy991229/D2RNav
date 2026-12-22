cbuffer Env:register(b10){uint4 env[87];}
uint nwords(uint sid){return sid==1u?896u:289u;}
uint blockCount(uint sid){return sid==1u?15u:5u;}
uint fullMask(uint sid){return sid==1u?32767u:31u;}
uint startPoint(uint sid){return sid==1u?0u:9568u;}
uint hashIn(uint h,uint x){return (h^x)*16777619u;}
uint fold5(uint a,uint b,uint c,uint d,uint e){
 return hashIn(hashIn(hashIn(hashIn(hashIn(2166136261u,a),b),c),d),e);
}
struct Block{uint words[256];};
StructuredBuffer<uint> counts:register(t4);
StructuredBuffer<Block> bins:register(t5);
uint used(uint c){return (c&63)+((c>>6)&1023)+((c>>16)&255)+(c>>24);}
float embed(float original,uint bits){
 uint h=f32tof16(saturate(original));
 uint lo=clamp((max(h,1024u)-bits)&65528u,1024u,15352u)+bits;
 uint hi=min(lo+8u,bits==0u?15360u:15352u+bits);
 float a=f16tof32(lo),b=f16tof32(hi);
 return bits==0u&&original<0.000030517578125?0:(abs(original-a)<=abs(original-b)?a:b);
}
uint tileOf(uint sid,uint k,uint pitch){return (k>>3)*pitch+(sid-1u)*8u+(k&7u);}
bool available(uint sid,uint k,uint pitch,uint n,uint stamp){
 uint ix=tileOf(sid,k,pitch);
 bool ok=false;
 [branch]if(ix<n){
 uint c=counts[ix];
 [branch]if(used(c)<=192u)ok=bins[ix].words[252]==0xb2010000u+256u*sid+k&&bins[ix].words[253]==stamp&&
      bins[ix].words[254]==pitch&&bins[ix].words[255]==c;
 }return ok;
}
uint selectWord(uint i,uint h0,uint h1,uint h2,uint h3,uint h4,uint h5){
 return i==0?h0:i==1?h1:i==2?h2:i==3?h3:i==4?h4:h5;
}
float main(float4 pos:SV_POSITION,float4 packed:TEXCOORD0):SV_Target{
 // Packed.x is rewritten to the stock attenuation result. v1.zw is the unscaled fullscreen UV.
 float original=packed.x;
 float2 slope=abs(float2(ddx(packed.z),ddy(packed.w)));
 uint tick=env[49].z;
 // Fullscreen UV steps are reciprocals of the actual target dimensions.
 // Keep the same layout for both streams, including the full cow extension.
 if(!all(slope>0.)||any(slope*float2(287.5,167.5)>1.))return original;
 bool compact=any(slope*float2(575.5,281.5)>1.);
 uint2 p=uint2(pos.xy)-(compact?uint2(32,12):uint2(64,126));
 uint col=compact?p.x:p.x>>1;
 uint row=p.y>>1;
 [branch]if(col>=256u||row>=78u||
            (compact?((p.x^p.y)&1u):((p.x|p.y)&1u)))return original;
 uint i=(row-1u)*256u+col;
 bool header=row==0u;
 [branch]if(header?col>=128u:i>=19712u)return original;
 bool ext=!header && i>=12672u;
 // Segment 1 carries monsters, segment 2 carries navigation.
 uint sid=ext?1u:1u+uint(header?col>=64u:i>=9568u);
#ifdef NAV_ONLY
 [branch]if(sid==1u)return original;
#else
 // When Grid owns the frame, never publish a stale monster block.
 [branch]if(sid==1u && env[85].w!=0u && env[86].w!=0u)return original;
#endif
 uint j=ext?i-12672u:header?(col&63u):i-startPoint(sid);
 uint n,nb,stride,sb;
 counts.GetDimensions(n,stride);bins.GetDimensions(nb,sb);n=min(n,nb);
 [branch]if(ext){
    if(n<2u || stride!=4u || sb!=1024u)return original;
    if(used(counts[0])>192u)return original;
    if(bins[0].words[192]<=368u)return original;
 }
 uint ix=(sid-1u)*8u;
 uint stamp=0,pitch=0;
 bool root=false;
 [branch]if(ix<n && stride==4u && sb==1024u){
   uint count=counts[ix];
   [branch]if(used(count)<=192u){
     // Block zero supplies the stamp and pitch. Check its other two
     // fields here instead of fetching its complete header again.
     stamp=bins[ix].words[253];pitch=bins[ix].words[254];
     root=pitch>=16u&&pitch<=65535u&&pitch<=n/2u&&
          bins[ix].words[252]==0xb2010000u+256u*sid&&bins[ix].words[255]==count;
   }
 }
 uint bit=3u*j,w=bit>>5,shift=bit&31u;
 uint low=0,high=0;
 [branch]if(header){
   uint mask=0,h4=0;
   [branch]if(root){
    mask=1u;
    [loop]for(uint k=1u;k<blockCount(sid);k++)mask|=uint(available(sid,k,pitch,n,stamp))<<k;
    if(sid==1u&&mask==32767u&&bins[0].words[192]>368u&&(bins[1].words[214]&65536u)){
      [loop]for(uint k=16u;k<27u;k++)if(!available(1u,k,pitch,n,stamp))mask=0u;
    }
    if(mask==fullMask(sid)){
      uint last=tileOf(sid,blockCount(sid)-1u,pitch);
      h4=bins[last].words[sid==1u?249u:243u];
    }
   }
   uint h0=0xd2440100u+sid+16u*uint(mask==fullMask(sid)),h3=(nwords(sid)<<16)|mask;
   uint h5=fold5(h0,stamp,tick,h3,h4);
   low=selectWord(w,h0,stamp,tick,h3,h4,h5);
   high=selectWord(w+1u,h0,stamp,tick,h3,h4,h5);
 }else{
   if(!root)return original;
   // 60 words occupy exactly 640 three-bit samples. A symbol can
   // straddle two words, but never straddles two tiles.
   [branch]if(ext){
      if(!available(1u,1u,pitch,n,stamp)||!(bins[1].words[214]&65536u))return original;
      uint usedExtra=bins[0].words[192]-368u;
      if(w>=usedExtra && !(usedExtra==656u && w==656u))return original;
   }
   uint k=j/640u+(ext?16u:0u);
   [branch]if(!available(sid,k,pitch,n,stamp))return original;
   uint tile=tileOf(sid,k,pitch),offset=192u+w-60u*(j/640u);
   if(w<nwords(sid))low=bins[tile].words[offset];
   if(shift>=30u&&w+1u<nwords(sid))high=bins[tile].words[offset+1u];
 }
 uint sym=low>>shift;
 if(shift>=30u)sym|=high<<(32u-shift);
 return embed(original,sym&7u);
}

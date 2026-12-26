bool closeLabel(float2 a,float2 b){return all(abs(a-b)<float2(82,25));}

// The resolve pass tests 112 x 92 tiles. Compose runs exactly the same
// expansion and collision logic at the corresponding viewport transform.
float4 layoutInk(float2 px,float2 limit,float unit,float scale,uint meta,uint4 a,uint4 b){
 uint level = meta & 255, valid = (meta >> 8) & 255;
 uint2 labels = uint2(routeIds(min(level,136u)), tailIds(level));
 float2 fine = fraction8(meta >> 24);
 float2 labs[8],marks[8];uint filled=0;
 float4 result=0;
 [loop]while(valid){
  uint i=firstbitlow(valid);
  valid &= valid-1;
  uint label = (labels[i >> 2] >> (8 * (i & 3))) & 255;
  if (!label) continue;
  uint raw = (i < 4 ? a : b)[i & 3];
  float2 v = float2(raw & 4095, raw >> 12) - 2048. - fine;
  float2 d=float2(v.x-v.y,(v.x+v.y)*.5)*unit;
  float2 dir=d/max(length(d),.001);
  float ratio=max(abs(d.x)/limit.x,abs(d.y)/limit.y);
  float2 m=d/max(1,ratio);
  if(filled && ratio>1){
   [loop]for(uint z=0;z<filled;z++){
    bool conflict=false;
    [loop]for(uint t=0;t<filled;t++){float2 e=m-marks[t];conflict=conflict||dot(e,e)<441;}
    if(!conflict)break;
    m-=dir*22;
   }
  }
  float2 offset=m/max(max(abs(m.x)/54.,abs(m.y)/26.),.001);
  float2 lab=m-offset;
  lab=clamp(lab,38-limit,limit-38);
  float y=lab.y;
  [loop]for(uint j=1;j<=10;j++){
    bool conflict=all(abs(lab)<float2(51,19))||all(abs(lab-m)<float2(49,18));
    [unroll]for(uint prev=0;prev<7;prev++){
      if(prev<filled)conflict=conflict||closeLabel(lab,labs[prev])||all(abs(lab-marks[prev])<float2(49,18));
    }
    if(!conflict)break;
    lab.y=clamp(y+(j%2?1.:-1.)*float((j+1)/2)*26,14-limit.y,limit.y-14);
  }
  labs[filled]=lab;marks[filled]=m;filled++;
#ifdef TILE_HINT
  // Half a tile plus the ink support, including anti-aliasing and rounding.
  if(all(abs(px-lab)<=float2(97,61))||all(abs(px-m)<=float2(75,66)))return 1;
#else
  bool approximate=((meta>>16)&(1u<<i))!=0;
  bool here=isArrived(v,approximate);
  float3 c=here?float3(.09,.83,.46):isGoal(label)?float3(1,.77,.25):float3(.52,.87,1);
  float2 q=px-m;
  float x=dot(q,dir),s=abs(dot(q,float2(-dir.y,dir.x)));
  bool pin=ratio<=1;
  float arrow=min((.51*(11-x)-s)*.891,(x+3+s*.8)*.781);
  float diamond=(1.9-abs(abs(q.x)+abs(q.y)-7))*.70710678;
  // An approximate gate has a hollow arrow or an open diamond, never an arrival.
  if(approximate){
    arrow=min(arrow,max(s-.51*(6-x),-x-.75-s*.86));
    diamond=min(diamond,abs(q.x)-1.25);
  }
  float markCover=saturate(.5+scale*(pin?diamond:arrow));
  if(markCover>0)result=float4(c,markCover);
  float2 r=px-lab;
  float2 extent=abs(r);
  float edge=min(min(38-extent.x,12-extent.y),(47-extent.x-extent.y)*.70710678);
  float fill=saturate(.5+scale*edge);
  [branch]if(fill>0){
    float alpha=0;
    [branch]if(all(extent<float2(33.5,10.5)))alpha=filteredType(label,r);
    float3 paper=float3(.023,.038,.052);
    float3 color=sqrt(lerp(paper*paper,c*c,alpha));
    result=float4(color,fill);
  }
#endif
 }
 return result;
}

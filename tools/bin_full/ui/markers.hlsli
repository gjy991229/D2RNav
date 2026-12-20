static const uint quickActors[87]={8388608u,813826048u,277086208u,545783808u,814227456u,277610496u,9437184u,814759936u,815284224u,10485760u,815800320u,815824896u,10616832u,279183360u,12582912u,549519360u,817955840u,818020352u,818479104u,282066944u,819003392u,819986432u,820051968u,25296896u,25690112u,27262976u,27295744u,27262976u,293601280u,293732352u,294125568u,294649856u,295698432u,297795584u,562036736u,562561024u,562569216u,563085312u,831537152u,832569344u,832602112u,834666496u,864550912u,596639744u,866123776u,898105344u,898170880u,901840896u,905773056u,931135488u,931659776u,932184064u,933232640u,966787072u,817889281u,814743554u,814759938u,818954242u,813826051u,814219267u,814743555u,815792131u,25165828u,29360132u,25165829u,25165830u,30408710u,25165831u,25690119u,25165832u,27262984u,8388617u,10485769u,25165834u,817889291u,276824076u,8388621u,8388622u,830472207u,830472208u,813694993u,25165842u,814219283u,8921235u,814743572u,9453844u,815792149u};
uint actorInfo(uint k){return k<87u?quickActors[min(k,86u)]:0u;}

cbuffer Artwork:register(b7){uint4 prismRows[3723];}
static const uint PRISM_COUNT=3723u;
static const uint PRISM_LENGTH3=3678752u;
static const uint PRISM_LENGTH4=479442u;
static const uint PRISM_LENGTH6=2048u;
static const uint GOLD16=502u;
static const uint GOLD20=516u;
static const uint GOLD22=534u;

// Baked RGB values are preconditioned for the particle pass, with straight alpha.
float4 prismPixel(uint row,uint x){
 if(row>=PRISM_COUNT||x>=24u)return 0;
 uint4 v=prismRows[min(row,PRISM_COUNT-1u)];
 uint packed=x<8u?v.x:x<16u?v.y:v.z;
 uint q=(packed>>((x&7u)*4u))&15u;
 if(q==0u)return 0;
 if((row>=336u&&row<360u)||row>=502u){
  if(q<=8u)return float4(.009,.012,.026,q<4u?.25f*float(q):q==8u?.64f:1.f);
 }
 float3 dark=float3(4.f,5.f,10.f)*(1.f/255.f);
 float3 white=float3(.34f,.43f,.57f);
 if(q<4u)return float4(white,float(q)*.25f);
 if(q<=8u)return float4(lerp(dark,white,float(q-4u)*.25f),1.f);
 if(q==9u&&(v.w>>24))return (v.w>>24)==1u?float4(.92f,.62f,.13f,1.f):float4(.87f,.37f,.025f,1.f);
 float3 hue=float3(v.w&255u,(v.w>>8)&255u,(v.w>>16)&255u)*(1.f/255.f);
 return float4(lerp(dark,hue,float(q-8u)*(1.f/7.f)),1.f);
}
// 0..6 purple, physical, magic, fire, lightning, cold, poison. 7..13 diamonds.
// 14 crown, 15 player, 16 boss. The caller passes floor(pixel minus marker).
float4 prismSprite(uint id,int2 p){
 if(id>=17u||any(p<int2(-18,-12))||any(p>=int2(18,12)))return 0;
 return prismPixel(24u*id+uint(p.y+12),uint(max(p.x,-1-p.x)));
}
uint prismRank(uint flags,uint n){
 [unroll]for(uint j=0u;j<5u;j++)if(j<n)flags&=flags-1u;
 return min(firstbitlow(flags),5u);
}
uint prismElements(uint v){return ((v&1u)<<1)|((v&2u)>>1)|(v&12u);}
bool prismInRange(float2 d,float rootX){
 // Bitwise checks reject infinities, NaNs and coordinates too large for integer conversion.
 return all((asuint(float3(d,rootX))&0x7fffffffu)<=asuint(float3(512.f,128.f,8192.f)));
}
float density(){return 1.f;}
uint sizeOfType(float scale){return scale<.59f?14u:scale<.72f?16u:scale<.92f?18u:24u;}
// Four-bit coverage. A glyph may have several colours. No runtime neighbour taps.
float4 hinted(uint glyph,uint n,uint x,uint y){
 if(glyph>=94u||x>=n||y>=n)return 0;
 uint2 map=prismRows[408u+min(glyph,93u)].xy;
 uint offset=n==14u?0u:n==16u?196u:n==18u?452u:776u;
 uint sub=map.x+offset+y*n+x;
 uint4 z=prismRows[min(sub>>5u,PRISM_COUNT-1u)];
 uint v=(sub&16u)?((sub&8u)?z.w:z.z):((sub&8u)?z.y:z.x);
 uint code=(v>>(4u*(sub&7u)))&15u;
 uint hue=map.y;
 float3 tint=float3(hue&255u,(hue>>8)&255u,(hue>>16)&255u)*(1.f/255.f);
 float3 face=tint;
 float3 ink=lerp(float3(.001f,.002f,.004f),face,saturate((float(code)-1.f)/13.f));
 return code==15u?float4(.011,.014,.027,.70):float4(ink,code==0u?0.f:1.f);
}
// Straight-alpha source-over. The plate follows the clamped text origin,
// so the outer corners are continuous across glyphs and separators.
float4 textPlate(float4 glyph,float2 local,float2 extent){
 float2 edge=abs(local-.5*extent)-.5*extent-float2(4.,2.);
 edge*=mapPixelsPerUnit;
 float2 q=edge+4.;
 float distance=length(max(q,0.))+min(max(q.x,q.y),0.)-4.;
 float under=.76*saturate(.5-distance)*(1.-glyph.a);
 float alpha=glyph.a+under;
 return float4((glyph.rgb*glyph.a+float3(.006,.01,.018)*under)/max(alpha,.0001),alpha);
}
// Layout in internal pixels. A single snapped origin keeps all three columns together.
float4 prismLine(float2 d,float rootX,uint family,uint flags,bool demon,uint aura){
 if(!prismInRange(d,rootX)||d.y< -48.f||d.y> -15.f)return 0;
 float scale=density();
 uint n=sizeOfType(scale);
 int y=int(floor(d.y*scale+.005f))+int(round(scale*17.f))+int(n);
 if(y< -2||y>=int(n)+2)return 0;
 uint mid=(flags&7u)|(prismElements((flags>>3)&7u)<<3);
 uint top=((flags>>6)&3u)|(prismElements((flags>>8)&15u)<<2);
 uint sep=(n+1u)/2u;
 bool hasAura=aura!=0u; uint names=countbits(aura)*n;
 uint title=demon?n:0u;
 uint first=title+(hasAura?2u*sep+names:0u);
 uint mw=max(1u,countbits(mid))*n;
 uint iw=max(1u,countbits(top))*n;
 // No phantom cell or leading divider when neither a type nor a named aura is present.
 uint middle=first+(first!=0u?sep:0u);
 uint width=middle+mw+sep+iw;
 float hw=.5f*float(width),bound=449.f*scale;
 float origin=clamp(rootX*scale,hw-bound,bound-hw);
 float u=d.x*scale+rootX*scale-origin+hw;
 float2 local=float2(floor(u)+.5,y+.5);
 if(u<0.f||u>=float(width)||y<0||y>=int(n))
  return textPlate(0,local,float2(width,n));
 uint x=uint(floor(u)),glyph;
 if(x<title)glyph=family>0u&&family<=4u?10u+family:86u;
 else if(hasAura&&x<title+sep){glyph=90u;x-=title;}
 else if(hasAura&&x<title+sep+names){x-=title+sep; glyph=87u+prismRank(aura,x/n); x%=n;}
 else if(x<first){glyph=91u;x-=title+sep+names;}
 else if(x<middle){glyph=15u;x-=first;}
 else if(x<middle+mw){
   x-=middle;
   uint k=prismRank(mid,x/n);
   glyph=mid==0u?93u:k<3u?k:2u+k;
   x%=n;
 }else if(x<middle+mw+sep){glyph=15u;x-=middle+mw;}
 else{
   x-=middle+mw+sep;
   glyph=top==0u?93u:3u+prismRank(top,x/n);
   x%=n;
 }
 return textPlate(hinted(glyph,n,x,uint(y)),local,float2(width,n));
}
float4 prismTitle(float2 d,float rootX,uint title){
 if(!prismInRange(d,rootX)||title==0u||title>=22u)return 0;
 float scale=density();
 uint n=sizeOfType(scale);
 float y=d.y*scale+float(n)*.5f;
 if(y< -2.f||y>=float(n)+2.f)return 0;
 #ifdef CUSTOM_UI
 // FXC can fold the prefix mask to UBFE with the packed actor as its
 // width. Glyph descriptors carry the first glyph and count explicitly.
 uint2 titleRange=prismRows[408u+title].zw;
 uint cells=titleRange.y;
 #else
 uint bit=1u<<(title&31u);
 uint cells=2u+uint((PRISM_LENGTH3&bit)!=0u)+2u*uint((PRISM_LENGTH4&bit)!=0u)+4u*uint((PRISM_LENGTH6&bit)!=0u);
 #endif
 float hw=float(n*cells)*.5f,bound=449.f*scale;
 float center=clamp(rootX*scale,hw-bound,bound-hw);
 float u=d.x*scale+(rootX*scale-center)+hw;
 float2 local=floor(float2(u,y))+.5;
 if(u<0.f||u>=2.f*hw||y<0.f||y>=float(n))return textPlate(0,local,float2(hw*2,n));
 #ifdef CUSTOM_UI
 uint g=titleRange.x-16u;
 #else
 uint prior=bit-1u;
 uint g=2u*(title-1u)+countbits(PRISM_LENGTH3&prior)+2u*countbits(PRISM_LENGTH4&prior)+4u*countbits(PRISM_LENGTH6&prior);
 #endif
 uint x=uint(floor(u)),token=x/n;
 return textPlate(hinted(16u+g+token,n,x-token*n,uint(floor(y))),local,float2(hw*2,n));
}

// Apply once to marker ink only. Keep coverage and the underlying game UI intact.
float4 markerColor(float4 ink){
 return float4(saturate(ink.rgb*.965f+.036f),ink.a);
}
static const float dotSearch2=72.25f; // includes pixel snap and rim
float4 fixedMarker(float2 d,uint unused){
 float scale=density();
 float2 p=scale>=.92f?floor(d+.004f)+.5f:d*scale;
 float r=length(p);
 float scaleDot=max(scale,.57f);
 float4 fade=saturate(r+.5f-scaleDot*float4(2.48f,3.08f,4.64f,6.5f));
 float3 c=lerp(float3(0.,1.,1.),float3(1.,.81,0.),fade.x);
 c=lerp(c,float3(1.,0.,0.),fade.y);
 c=lerp(c,float3(.004,0.,1.),fade.z);
 return float4(c,1.-fade.w);
}
uint liveTint(uint m){
#if FIXED_MARKER
 return 0u;
#else
 return m&8u?4u:m&4u?3u:m&16u?5u:m&32u?6u:m&1u?1u:m&2u?2u:0u;
#endif
}
void considerDot(float2 d,uint m,inout float best,inout float2 delta,inout uint mask){
 float q=dot(d,d);
 if(q<best||(q==best&&m<mask)){best=q;delta=d;mask=m;}
}
// Keep the explicit marker scale: removing the division changes FXC output.
float4 circle(float2 d,uint m){
 #ifndef CUSTOM_UI
 d/=1.0000;
 #endif
 uint id=liveTint(m);
 if(!id)return fixedMarker(d,0u);
 float scale=density();
 float4 result=0;
 // Separate each core from the navy outline with the baked darker tint of its own hue.
 float2 pos=scale>=.92f?floor(d+.004f)+.5f:d*scale;
 float r=length(pos);
 float center=max(2.04f,3.92f*scale);
 float sep=max(.85f,1.04f*scale);
 float edge=max(3.03f,5.28f*scale)+1.36f;
 float face=saturate(center+.5f-r);
 float rim=saturate((r-center-sep)*1.16f+.5f);
 uint hue=prismRows[id*24u].w;
 float3 tint=float3(hue&255u,(hue>>8)&255u,(hue>>16)&255u)/255.f;
 uint mid=prismRows[id*24u].x;
 float3 bridge=float3(mid&255u,(mid>>8)&255u,(mid>>16)&255u)/255.f;
 float3 outline=float3(.0025,.004,.017);
 result=float4(lerp(lerp(bridge,outline,rim),tint,face),saturate((edge-r)*1.15f));
 return result;
}
float4 crown(float2 d){
 float s=density();
 float4 result=0;
 [branch]if(s>=.92f)result=prismSprite(14u,int2(floor(d+.004f)));
 else{
 int2 p=int2(floor(d*s+.005f));
 int h=s<.59f?7:s<.72f?9:10;
 int x=max(p.x,-p.x-1);
 if(x<=h&&p.y>= -h&&p.y<h)result=prismPixel((h==7?GOLD16:h==9?GOLD20:GOLD22)+uint(p.y+h),uint(x));
 }
 return result;
}
float4 body(float2 d,uint type,uint m,bool marked){
 float4 result=0;
 #ifdef CUSTOM_UI
 [branch]if(type<4u&&marked)result=crown(d);
 #else
 [branch]if(type<4u&&marked)result=crown(d/1.0000);
 #endif
 else if(!type)result=circle(d,m);
 #if FIXED_MARKER
 else if(type<4u)result=circle(d,0u);
 else result=prismSprite(16u,int2(floor(d+.004f)));
 #else
 else result=prismSprite(type>=4u?16u:liveTint(m)+7u,int2(floor(d+.004f)));
 #endif
 return result;
}
float4 caption(float2 d,float x,uint title){return prismTitle(d+.004f,x,title);}
float4 lettering(float2 d,float x,uint info,uint flags){
 if(CROWN_ONLY||!(flags&16383u)||(flags&524288u))return 0;

 // Suppress the line if either channel is missing. Keep the crown.
 if((flags&49152u)!=49152u)return 0;
 uint value=flags&4095u;
 return prismLine(d+.004f,x,(info>>25u)&7u,value,(info&0x1000000u)!=0u,(flags&4096u)?((flags>>16)&7u):0u);
}

uint mapWord(uint i){return gridWord(112+i);}
#define RECORD(i) gridWord((i)-144)
uint head(uint j){return (mapWord(j/3)>>((j%3)*10))&1023;}
float4 drawMap(float2 px){
 uint total=RECORD(144),special=RECORD(145);
 if(total>512||special>32)return 0;
 float2 canvas=px+float2(448,256);
 uint2 cell=(uint2)clamp(canvas,0.,float2(895.,511.));
 uint covered=(cell.x>>5)+28u*(cell.y>>6);
 bool hot=(RECORD(153+(covered>>5))&(1u<<(covered&31)))!=0;
 [branch]if(!total&&!special)return 0;
 [branch]if(RECORD(146)==0x505216u){
  if(!(mapWord(632u+(cell.x>>3u))&(1u<<(cell.y>>4u))))return 0;
 }else [branch]if(!hot){
  if(!special)return 0;
  if((mapWord(776u+(covered>>5))&(1u<<(covered&31)))==0)return 0;
 }
 float4 label=0;
 [branch]if(special){
  uint2 ij=cell>>6;
  uint bits=mapWord(152+ij.x+ij.y*14);
  [loop]while(bits){
   uint slot=firstbitlow(bits);bits&=bits-1u;
   uint raw=RECORD(160+slot);
   float2 xy=.25*float2(raw&4095,(raw>>12)&4095)-float2(448,256);
   float2 d=px-xy;
   uint span=(raw>>24)&31u,where=raw>>29;
   bool onMark=all(abs(d)<float2(16.2,14.2));
   float hw=258.f;
   bool onLine=!CROWN_ONLY&&(abs(d.x)<=hw+max(0.f,abs(xy.x)+hw-449.f))&&(d.y>=-48.&&d.y<=-15.);
   if(!onMark&&!onLine&&(!where||abs(abs(d.y)-26.)>15.1))continue;
   uint extra=RECORD(192+slot);
   uint flags=(extra&16383u)|((mapWord(slot)>>30)<<14),info=actorInfo((extra>>14)&127u),type=info&31u;
   flags|=span<<16;
   bool activeGold=(flags&16383u)!=0u;
   if(onMark && (type>=4u?SHOW_BOSS:(activeGold?SHOW_CROWN:SHOW_DOT))){
    float4 c=body(d,type,(info>>17)&63u,activeGold);if(c.w)return c;
   }
   [branch]if(activeGold&&onLine&&SHOW_LINE){
    float4 ink=lettering(d,xy.x,info,flags);if(ink.w>0)return ink;
   }
   if(SHOW_NAMES&&(type>=4u?BOSS_NAMES:DANGER_NAMES)&&where&&type&&!label.w&&(!activeGold||type>=4u)){
    float2 z=d-float2(0,where==1u?-26.:26.);
    if(all(abs(z)<=float2(210.,15.1)))label=caption(z,xy.x,type);
   }
  }
 }
 if(label.w>0.)return label;
 float best=dotSearch2;float2 delta=0;uint mask=0;
 [branch]if(hot&&total){
  int2 a=max(0,int2(floor((canvas-8.5f)/32.f)));
  int2 b=min(int2(27,15),int2(floor((canvas+8.5f)/32.f)));
  [loop]for(int y=a.y;y<=b.y&&a.x<=b.x;y++){
   uint j=head(uint(y*28+a.x)),end=min(total,head(uint(y*28+b.x+1)));
   [loop]for(;j<end;j++){
    uint e=mapWord(264u+j);
    float2 d=canvas-.25*float2(e&4095u,(e>>12)&4095u);
    considerDot(d,e>>24,best,delta,mask);
   }
  }
 }
 if(best<dotSearch2)return circle(delta,mask);
 return 0;
}

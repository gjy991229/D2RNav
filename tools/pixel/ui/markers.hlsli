#if DRAW_MONSTERS
static const uint quickActors[88]={8388608u,813826048u,277086208u,545783808u,814227456u,277610496u,9437184u,814759936u,815284224u,10485760u,815800320u,815824896u,10616832u,279183360u,12582912u,549519360u,817955840u,818020352u,818479104u,282066944u,819003392u,819986432u,820051968u,25296896u,25690112u,27262976u,27295744u,27262976u,293601280u,293732352u,294125568u,294649856u,295698432u,297795584u,562036736u,562561024u,562569216u,563085312u,831537152u,832569344u,832602112u,834666496u,864550912u,596639744u,866123776u,898105344u,898170880u,901840896u,905773056u,931135488u,931659776u,932184064u,933232640u,966787072u,817889281u,814743554u,814759938u,818954242u,813826051u,814219267u,814743555u,815792131u,25165828u,29360132u,25165829u,25165830u,30408710u,25165831u,25690119u,25165832u,27262984u,8388617u,10485769u,25165834u,817889291u,276824076u,8388621u,8388622u,830472207u,830472208u,813694993u,25165842u,814219283u,8921235u,814743572u,9453844u,815792149u,8388608u};
uint actorInfo(uint k){return k<88u?quickActors[min(k,87u)]:0u;}

// All map zooms scale the coordinates, never the underlying glyph lattice.
static const uint GLYPH_SIDE=24u;
static const uint EXTRA_GLYPH=GLYPH_COUNT-8u;
static const uint PRISM_COUNT=408u+GLYPH_COUNT*(1u+GLYPH_SIDE*GLYPH_SIDE/32u);
cbuffer Artwork:register(b7){uint4 prismRows[@ROWS@];}

// Baked RGB values are preconditioned for the particle pass, with straight alpha.
float4 prismPixel(uint row,uint x){
 if(row>=PRISM_COUNT||x>=24u)return 0;
 uint4 v=prismRows[min(row,PRISM_COUNT-1u)];
 uint packed=x<8u?v.x:x<16u?v.y:v.z;
 uint q=(packed>>((x&7u)*4u))&15u;
 if(q==0u)return 0;
 if(row>=336u&&row<360u){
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
// Text tiles hold 4-bit signed distances. The woven frame keeps its palette codes.
uint glyphCode(uint sub){
 uint4 z=prismRows[min(sub>>5u,PRISM_COUNT-1u)];
 uint v=(sub&16u)?((sub&8u)?z.w:z.z):((sub&8u)?z.y:z.x);
 return (v>>(4u*(sub&7u)))&15u;
}
float4 lineInk(uint glyph,uint n,uint x,uint y,float2 subpixel,float3 overrideHue,float scale){
 if(glyph>=GLYPH_COUNT||x>=n||y>=n)return 0;
 uint2 map=prismRows[408u+min(glyph,GLYPH_COUNT-1u)].xy;
 uint hue=map.y;
 float3 tint=float3(hue&255u,(hue>>8)&255u,(hue>>16)&255u)*(1.f/255.f);
 float3 face=overrideHue.x<0.f?tint:overrideHue;
 float2 uv=float2(x,y)+subpixel-.5;
 int2 p=int2(floor(uv));
 float2 f=frac(uv);
 uint2 a=uint2(clamp(p,0,23)),b=uint2(clamp(p+1,0,23));
 float q=lerp(lerp(glyphCode(map.x+24*a.y+a.x),glyphCode(map.x+24*a.y+b.x),f.x),
              lerp(glyphCode(map.x+24*b.y+a.x),glyphCode(map.x+24*b.y+b.x),f.x),f.y);
 // Five levels per local pixel. The 0.075 bias keeps fine strokes visible.
 float dist=(q-7.5)*.2;
 float fill=saturate((dist+.075)*max(.5,scale)+.5);
 float alpha=saturate((dist+1.)*max(1.,scale)+.5);
 return float4(face*fill+float3(.001,.002,.004)*(alpha-fill),alpha);
}
// Premultiplied glyph in, straight-alpha plate out. Follow the clamped origin,
// so the outer corners are continuous across glyphs and separators.
float4 textPlate(float4 glyph,float2 local,float2 extent){
 float2 edge=abs(local-.5*extent)-.5*extent-float2(4.,2.);
 edge*=mapPixelsPerUnit;
 float2 q=edge+4.;
 float distance=length(max(q,0.))+min(max(q.x,q.y),0.)-4.;
 float under=0.7600*saturate(.5-distance)*(1.-glyph.a);
 float alpha=glyph.a+under;
 return float4((glyph.rgb+float3(.006,.01,.018)*under)/max(alpha,.0001),alpha);
}
// Layout in internal pixels. A single snapped origin keeps all three columns together.
float4 prismLine(float2 d,float rootX,uint family,uint flags,bool demon,uint aura){
 if(!prismInRange(d,rootX)||d.y< -48.f||d.y> -15.f)return 0;
 #ifdef SCALED_CONTENT
 // Shrink inside the original coverage mask, about the strip centre (-41..-17).
 d.y=d.y/CONTENT_SCALE+29.f*(1.f/CONTENT_SCALE-1.f);
 #endif
 uint n=GLYPH_SIDE;
 int y=int(floor(d.y+.005f))+17+int(n);
 if(y< -2||y>=int(n)+2)return 0;
 uint mid=(flags&7u)|(prismElements((flags>>3)&7u)<<3);
 uint top=((flags>>6)&3u)|(prismElements((flags>>8)&15u)<<2);
 uint sep=(n+1u)/2u;
 bool hasAura=aura!=0u; uint names=countbits(aura)*n;
 uint title=demon?n:0u;
 uint first=title+(hasAura?2u*sep+names:0u);
 uint mw=max(1u,countbits(mid))*n;
 uint iw=max(1u,countbits(top))*n;
 // A single empty side provides context. A pair of placeholders does
 // not. Keep a real family or named aura on its own, with no divider.
 if(!(mid|top)){mw=0u;iw=0u;}
 uint middle=first+(first!=0u&&(mw+iw)>0u?sep:0u);
 uint divider=(mw&&iw)?sep:0u;
 uint width=middle+mw+divider+iw;
 if(!width)return 0;
 float hw=.5f*float(width),bound=449.f;
 float origin=clamp(rootX,hw-bound,bound-hw);
 float u=ART_LOCAL(d.x+rootX-origin)+hw;
 float2 local=float2(floor(u)+.5,y+.5);
 if(u<0.f||u>=float(width)||y<0||y>=int(n))
  return textPlate(0,local,float2(width,n));
 uint x=uint(floor(u)),glyph;
 if(x<title)glyph=family>0u&&family<=4u?10u+family:EXTRA_GLYPH;
 else if(hasAura&&x<title+sep){glyph=EXTRA_GLYPH+4u;x-=title;}
 else if(hasAura&&x<title+sep+names){x-=title+sep; glyph=EXTRA_GLYPH+1u+prismRank(aura,x/n); x%=n;}
 else if(x<first){glyph=EXTRA_GLYPH+5u;x-=title+sep+names;}
 else if(x<middle){glyph=15u;x-=first;}
 else if(x<middle+mw){
   x-=middle;
   uint k=prismRank(mid,x/n);
   glyph=mid==0u?EXTRA_GLYPH+7u:k<3u?k:2u+k;
   x%=n;
 }else if(x<middle+mw+divider){glyph=15u;x-=middle+mw;}
 else{
   x-=middle+mw+divider;
   glyph=top==0u?EXTRA_GLYPH+7u:3u+prismRank(top,x/n);
   x%=n;
 }
 float3 overrideHue=-1.;
 return textPlate(lineInk(glyph,n,x,uint(y),frac(float2(u,d.y+.005)),overrideHue,mapPixelsPerUnit.y),local,float2(width,n));
}
float4 prismTitle(float2 d,float rootX,uint title){
 if(!prismInRange(d,rootX)||title==0u||title>=22u)return 0;
 uint n=GLYPH_SIDE;
 float y=ART_LOCAL(d.y)+float(n)*.5f;
 if(y< -6.f||y>=float(n)+6.f)return 0;
 // FXC can fold the prefix mask to UBFE with the packed actor as its
 // width. Glyph descriptors carry the first glyph and count explicitly.
 uint4 desc=prismRows[408u+title];
 uint cells=desc.w;
 if(!cells)return 0;
 float hw=float(n*cells)*.5f,bound=442.f;
 #ifdef MAP_SCALE
 // The atlas guard runs before projection scaling. Clamp a visible anchor
 // to its scaled window, including the full six-pixel braid on both sides.
 bound=min(448.f,450.f/MAP_SCALE)-6.f;
 #endif
 float center=clamp(rootX,hw-bound,bound-hw);
 float u=ART_LOCAL(d.x+(rootX-center))+hw;
 float2 local=floor(float2(u,y))+.5;
 if(u<0.f||u>=2.f*hw||y<0.f||y>=float(n)){
  // Reflect a single tile at all corners. The two woven strands repeat
  // twice per cell without a new texture or time-dependent effects.
  [branch]if((desc.y>>24u)!=0u && u>=-6.f && u<2.f*hw+6.f){
   float2 extent=float2(hw,12.);
   uint2 edge=uint2(extent+6.-abs(local-extent));
   edge.x=edge.x<6u?edge.x:6u+(edge.x-6u)%12u;
   uint first=(408u+GLYPH_COUNT)*32u+(EXTRA_GLYPH-1u)*576u;
   uint q=glyphCode(first+edge.y*24u+edge.x);
   if(q)return float4(saturate((float(q)*float3(24,27,15)-float3(0,240,150))/255.),1.);
  }
  return textPlate(0,local,float2(hw*2,n));
 }
 uint x=uint(floor(u)),token=x/n;
 return textPlate(lineInk(desc.z+token,n,x-token*n,uint(floor(y)),frac(float2(u,y)),-1.,mapPixelsPerUnit.y),local,float2(hw*2,n));
}

// Apply once to marker ink only. Keep coverage and the underlying game UI intact.
float4 markerColor(float4 ink){
 return float4(saturate(ink.rgb*.965f+.036f),ink.a);
}
static const float dotSearch2=72.25f; // includes pixel snap and rim
float4 fixedMarker(float2 d){
 float2 p=floor(d+.004f)+.5f;
 #ifdef CUSTOM_UI
 if(mapPixelsPerUnit.y>1.22)p=d;
 #endif
 float r=length(p);
 float4 fade=saturate(r+.5f-float4(2.48f,3.08f,4.64f,6.5f));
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
uint hellImmunity(uint info){return (info>>17)&63u;}
void considerDot(float2 d,uint code,bool tagged,inout float best,inout float2 delta,inout uint selected){
 float q=dot(d,d);
 bool take=q<best;
 // Keep the original Hell-mask ordering on ties, independent of tag numbering.
 [branch]if(q==best&&code!=selected){
  take=tagged?hellImmunity(actorInfo(code))<hellImmunity(actorInfo(selected)):(code>>1)<(selected>>1);
 }
 if(take){best=q;delta=d;selected=code;}
}
// Keep the explicit marker scale: removing the division changes FXC output.
float4 circle(float2 d,uint m){d/=1.0000;
 #ifndef CUSTOM_UI
 d/=1.0000;
 #endif
 uint id=liveTint(m);
 if(!id)return fixedMarker(d);
 float4 result=0;
 // Separate each core from the navy outline with the baked darker tint of its own hue.
 float2 pos=floor(d+.004f)+.5f;
 #ifdef CUSTOM_UI
 if(mapPixelsPerUnit.y>1.22)pos=d;
 #endif
 float r=length(pos);
 float center=3.92f,sep=1.04f,edge=5.28f+1.36f;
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
 #ifdef CUSTOM_UI
 float4 result=0;
 [branch]if(mapPixelsPerUnit.y>1.22){
  int2 p=int2(floor(d-.5));
  float2 f=smoothstep(.15,.85,frac(d-.5));
  float4 a=prismSprite(14u,p),b=prismSprite(14u,p+int2(1,0));
  float4 c=prismSprite(14u,p+int2(0,1)),e=prismSprite(14u,p+1);
  a.rgb*=a.a;b.rgb*=b.a;c.rgb*=c.a;e.rgb*=e.a;
  float4 ink=lerp(lerp(a,b,f.x),lerp(c,e,f.x),f.y);
  result=float4(ink.rgb/max(ink.a,.0001),ink.w);
 }else result=prismSprite(14u,int2(floor(d+.004f)));
 return result;
 #else
 return prismSprite(14u,int2(floor(d+.004f)));
 #endif
}
// Preserve the normal red boss core. Only the qualified Cow King has
// the two outward gold horns. These fit the existing marker footprint.
float4 cowKingIcon(float2 d){
 float4 core=prismSprite(16u,int2(floor(d+.004f)));
 float2 p=float2(abs(d.x),-d.y);
 float2 v=p-float2(6.,2.5);
 float t=saturate(dot(v,float2(5.,2.))/29.);
 float a=length(v-t*float2(5.,2.))-lerp(1.55,1.25,t);
 v=p-float2(11.,4.5);
 float u=saturate(dot(v,float2(1.,5.))/26.);
 float b=length(v-u*float2(1.,5.))-lerp(1.25,.30,u);
 float edge=min(a,b);
 if(edge>=1.25)return core;
 float3 gold=lerp(float3(1.,.49,.025),float3(1.,.95,.46),saturate((p.y-2.)*.17));
 float3 ink=lerp(float3(.02,.008,.003),gold,saturate(.58-edge));
 return float4(lerp(core.rgb,ink,saturate(1.25-edge)),max(core.a,saturate(1.25-edge)));
}
float4 body(float2 d,uint type,uint m,bool marked){
 float4 result=0;
 #ifdef CUSTOM_UI
 if(type>=4u)d/=BOSS_SCALE;
 [branch]if(type<4u&&marked)result=crown(d/1.0000);
 #else
 [branch]if(type<4u&&marked)result=crown(d/1.0000);
 #endif
 else if(type==17u)result=cowKingIcon(d);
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
uint head(uint j,uint limit){
 uint v=(mapWord(j/3)>>((j%3)*10))&1023;
 [branch]if(limit==1024u){if(j>=gridWord(1552u))v=1024u;}
 return v;
}

static bool fixedFarm=false;

// Keep the original Hell tint until a valid, same-frame N excludes Hell.
// The cheap N18 check can only skip validation, never authorize a lower grade.
uint baseImmunity(uint info){
 uint result=0u;
 #if !FIXED_MARKER
 result=hellImmunity(info);
 [branch]if((info&0x7fffe0u)&&p3HasField()){
  uint rules=7u^(p3NByte(18u,3u)>>5);
  [branch]if(rules>0u&&rules<4u){
   P3Stream n=p3Packet(2u,env[49].z);
   [branch]if(n.state==0u&&(n.mode&~1u)==0x57460102u&&n.stamp==gridWord(87u)){
    result=63u;
    if(rules&1u)result&=info>>5;
    if(rules&2u)result&=info>>11;
   }
  }
 }
 #endif
 return result;
}
float4 drawMap(float2 px,uint total,uint special){
 if(total>1024u||special>32u)return 0;
 float2 canvas=px+float2(448,256);
 float2 lookupPx=dotCell(px);
 uint2 cell=(uint2)lookupPx;
 uint covered=(cell.x>>5)+28u*(cell.y>>6);
 bool hot=false;
 [branch]if(!total&&!special)return 0;
 bool fine=gridBit(2u,1u);
 [branch]if(fine){
  uint2 micro=coverageCell(px,fixedFarm);
  if(!gridBit(744u+micro.x,micro.y))return 0;
 }
 hot=gridBit(9u+(covered>>5),covered&31u);
 [branch]if(!fine&&!hot){
  if(!special)return 0;
  if(!gridBit(888u+(covered>>5u),covered&31u))return 0;
 }
 // M402 stores a six-bit Hell mask at bit 24, M403 a seven-bit tag at 23.
 bool tagged=gridBit(111u,0u);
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
   if(!onMark&&!onLine&&(!where||d.y< -82.1||d.y>51.1))continue;
   uint extra=RECORD(192+slot);
   uint flags=(extra&16383u)|((mapWord(slot)>>30)<<14),info=actorInfo((extra>>14)&127u),type=info&31u;
   flags|=span<<16;
   bool activeGold=(flags&16383u)!=0u;
   if(onMark && (type>=4u?SHOW_BOSS:(activeGold?SHOW_CROWN:SHOW_DOT))){
    uint baseMask=0u;
    [branch]if(type<4u)baseMask=tagged?baseImmunity(info):hellImmunity(info);
    float4 c=body(ART_LOCAL(d),type,baseMask,activeGold);if(c.w)return c;
   }
   [branch]if(activeGold&&onLine&&SHOW_LINE){
    float4 ink=lettering(d,xy.x,info,flags);if(ink.w>0)return ink;
   }
   if(SHOW_NAMES&&(type>=4u?BOSS_NAMES:DANGER_NAMES)&&where&&type&&!label.w){
    float row=where==2u?33.f:where==3u?-64.f:-33.f;
    #ifdef MAP_SCALE
    // A zoomed-in marker may fit while its caption falls off the quad.
    // Flip only the title, keeping the affix strip and marker untouched.
    if(any(abs(xy)>=float2(452.,305.)/MAP_SCALE+float2(16.2,14.2)))continue;
    float limit=304.f/MAP_SCALE-18.f;
    if(xy.y+row>limit)row=activeGold?-64.f:-33.f;
    if(xy.y+row< -limit)row=33.f;
    #endif
    float2 z=d-float2(0,row);
    if(all(abs(z)<=float2(175.,18.1)))label=caption(z,xy.x,type);
   }
  }
 }
 if(label.w>0.)return label;
 float best=dotSearch2;float2 delta=0;uint selected=0;
 #if COW_CACHE
 // Check N once, after live markers have had priority. Keep separate
 // coverage so an invalid old batch cannot obscure an overlapping new one.
 float4 early=0,late=0;
 float2 cowHero=0;bool haveCowHero=false;
 uint batches=0u;
 #endif
 [branch]if(total&&hot){
  float reach=8.5;
  int2 a=max(0,int2(floor((lookupPx-reach)/32.f)));
  int2 b=min(int2(27,15),int2(floor((lookupPx+reach)/32.f)));
  [loop]for(int y=a.y;y<=b.y&&a.x<=b.x;y++){
   uint j=head(uint(y*28+a.x),total),end=min(total,head(uint(y*28+b.x+1),total));
   [loop]for(;j<end;j++){
    uint e;
    uint at=fixedFarm && j>=368u?896u+j-368u:376u+j;
    [branch]if(p3UseGrid)e=p3Grid(at);
    else e=p3FastWord(1u,at);
    float2 d=canvas-.25*float2(e&4095u,(e>>12)&2047u);
    [branch]if(e>>31u){
     #if COW_CACHE
     // Only a history hit needs the camera. Decode it once per pixel.
     [branch]if(!haveCowHero){
      cowHero=asfloat(uint2(gridWord(4u),gridWord(5u)))-float2(50000.,11480.);
      haveCowHero=true;
     }
     float2 gap=float2(e&16383u,(e>>14u)&16383u)/16.-cowHero;
     d=px-.25*round(float2(gap.x-gap.y,(gap.x+gap.y)*.5)*6.4);
     float scale=clamp(COW_SCALE,.5f,1.5f)*CONTENT_SCALE;
     float alpha=saturate(.5f+1.00f*scale-abs(length(d)-4.4f*scale));
     if(alpha>0.f){
      uint batch=(e>>28u)&7u;
      batches|=1u<<batch;
      float4 a=alpha*float4((batch&3u)==uint4(0,1,2,3));
      if(batch<4u)early=max(early,a);else late=max(late,a);
     }
     #endif
     continue;
    }
    if(SHOW_DOT)considerDot(d,(e>>23)&127u,tagged,best,delta,selected);
   }
  }
 }
 #ifdef SCALED_CONTENT
 delta/=CONTENT_SCALE;
 #endif
 [branch]if(best<dotSearch2){
  uint mask=tagged?baseImmunity(actorInfo(selected)):selected>>1;
  return circle(delta,mask);
 }
 #if COW_CACHE
 [branch]if(batches){
  uint stamp=0u,run=confirmedCowRun(stamp);
  float ring=0.f;
  [loop]while(batches&&run){
   uint k=firstbitlow(batches);batches&=batches-1u;
   uint word=k==0u?83u:k==1u?86u:k<6u?103u+k:k==6u?110u:262u;
   {
    uint age=stamp-gridWord(word);
    if(!age||age>run)continue;
   }
   ring=max(ring,k<4u?early[k&3u]:late[k&3u]);
  }
  if(ring>0.f)return COW_TINT*float4(1,1,1,ring);
 }
 #endif
 return 0;
}

#endif

#ifndef CONTENT_SCALE
#define CONTENT_SCALE 1.0
#define ART_LOCAL(p) p
#else
// Leave unscaled expressions intact for the standalone 100% FXC baseline.
#define SCALED_CONTENT 1
#define ART_LOCAL(p) ((p)/CONTENT_SCALE)
#endif
#ifndef CUSTOM_UI
#define DRAW_MONSTERS 1
#define CROWN_ONLY 0
#define SHOW_BOSS 1
#define SHOW_CROWN 1
#define SHOW_DOT 1
#define SHOW_NAMES 1
#define BOSS_NAMES 1
#define DANGER_NAMES 1
#define SHOW_LINE 1
static const uint omitted[6]={0u,0u,0u,0u,0u,0u};
bool skipID(uint id){return (omitted[min(id/32,5)]&(1u<<(id%32)))!=0;}
#endif
#if DRAW_MONSTERS
Texture3D<float4> volume:register(t48);
#endif
Texture2D<float4> atlas:register(t10);
cbuffer Environment:register(b10){uint4 env[87];}

static float2 mapPixelsPerUnit;
#ifdef CUSTOM_UI
static bool hdCaption;

#endif

Texture2D<float4> p3Field:register(t44);
static const uint VOID32=0xffffffffu;
static bool p3UseGrid=false;
// The SRV may exceed the active viewport. Row zero holds both headers.
uint2 p3Coord(uint col,uint row){
 return uint2(32u+col,12u+2u*row+(col&1u));
}
uint p3Fold(uint h,uint v){return (h^v)*16777619u;}
uint p3Raw(uint j){
 return f32tof16(p3Field.Load(int3(p3Coord(j&255u,1u+(j>>8u)),0)).x)&7u;
}
uint p3T44(uint sid,uint i){
 uint bit=i*32u;
 uint first=bit/3u;
 uint offset=bit-first*3u;
 first+=sid==1u?0u:9568u;
 uint v=0;
 [loop]for(uint k=0;k<11u+uint(offset==2u);++k){
    uint symbol=p3Raw(first+k);
    v|=(k==0u?symbol>>offset:symbol<<((3u*k-offset)&31u));
 }
 return v;
}
// Fixed-coordinate reads run on full-screen paths. Keep them parallel.
uint p3FastWord(uint sid,uint i){
 bool ext=sid==1u&&i>=896u;
 if(ext)i-=896u;
 uint start=(ext?12672u:(sid==1u?0u:9568u))+i*32u/3u;
 uint skip=i*32u%3u;
 uint v=p3Raw(start)>>skip;
 [unroll]for(uint k=1u;k<11u;k++)v|=p3Raw(start+k)<<(3u*k-skip);
 if(skip==2u)v|=p3Raw(start+11u)<<31u;
 return v;
}
uint p3B(uint i){return p3FastWord(1u,i);}
uint wordAt(uint n){return p3FastWord(2u,n-216u);}
#if DRAW_MONSTERS
uint p3Piece(uint k){
 float v=volume.Load(int4(k&31u,k>>10u,(k>>5u)&31u,0)).w;
 return (uint(round(saturate(-v)*2048.0))-1u)&2047u;
}
uint p3Grid(uint i){
 uint k=i*3u;
 return p3Piece(k)|(p3Piece(k+1u)<<11u)|(p3Piece(k+2u)<<22u);
}
// A coverage query needs only the symbol containing its bit. Grid pads
// each word to three 11-bit pieces. T44 packs words without padding.
bool gridBit(uint i,uint bit){
 uint value=0;
 [branch]if(p3UseGrid)value=p3Piece(3u*i+bit/11u)>>(bit%11u);
 else{
  uint j=i*32u+bit;
  value=p3Raw(j/3u)>>(j%3u);
 }
 return (value&1u)!=0;
}
uint gridWord(uint i){
 uint v=0u;
 [branch]if(p3UseGrid)v=p3Grid(i);
 else v=p3B(i);
 return v;
}
#endif
struct P3Stream { uint state,stamp,mode,regular,special; };
P3Stream p3Empty(){
 P3Stream r={1u,VOID32,VOID32,VOID32,VOID32};
 return r;
}
uint p3Header(uint j){
 return f32tof16(p3Field.Load(int3(p3Coord(j,0u),0)).x)&7u;
}
// Two 96-bit groups occupy exactly 64 symbols. In each group symbols 10
// and 21 straddle adjacent words. Read the six independent lanes together.
bool p3Committed(uint sid,uint now,out uint stamp){
 uint start=(sid-1u)*64u;
 uint3 head=0,tail=0;
 [loop]for(uint k=0;k<10u;++k){
    uint j=start+k;
    head|=uint3(p3Header(j),p3Header(j+11u),p3Header(j+22u))<<(3u*k);
    tail|=uint3(p3Header(j+32u),p3Header(j+43u),p3Header(j+54u))<<(3u*k);
 }
 uint x=p3Header(start+10u),y=p3Header(start+21u);
 uint a=head.x|(x<<30),b=(head.y<<1)|(x>>2)|(y<<31),c=(head.z<<2)|(y>>1);
 x=p3Header(start+42u);y=p3Header(start+53u);
 uint d=tail.x|(x<<30),e=(tail.y<<1)|(x>>2)|(y<<31),f=(tail.z<<2)|(y>>1);
 stamp=b;
 uint check=p3Fold(p3Fold(p3Fold(p3Fold(p3Fold(2166136261u,a),b),c),d),e);
 uint descriptor=sid==1u?(896u<<16)|32767u:(289u<<16)|31u;
 return a==0xd2440110u+sid&&d==descriptor&&
        check==f&&now-c<=1u&&c-b<=1u&&now-b<=1u;
}
// M402 and M403 differ only in the live regular point's immunity payload.
// Its decoder uses bit zero of this same word on the selected route.
bool p3MonsterVersion(uint version){
 return (version&~1u)==0x4d570402u;
}
// Every caller already checked p3HasField. Only complete, current packets
// may transition to state zero. Keep the payload's independent stamp check.
P3Stream p3Packet(uint sid,uint now){
 P3Stream r=p3Empty();
 [branch]if(p3Header((sid-1u)*64u)==sid){
  [branch]if(p3Committed(sid,now,r.stamp)){
    [branch]if(p3FastWord(sid,sid==1u?87u:40u)==r.stamp){
       if(sid==2u){
          r.mode=p3FastWord(2u,20u);
          if(r.mode==0u || (r.mode&0xfffffffcu)==0x57460100u)r.state=0u;
       }else{
          r.mode=p3FastWord(1u,80u);
          [branch]if((r.mode&0xffffff30u)==0x50334d20u && p3MonsterVersion(p3FastWord(1u,111u))){
             r.regular=p3FastWord(1u,0u);r.special=p3FastWord(1u,1u);
             if(r.regular<=1024u&&r.special<=32u)r.state=0u;
          }
       }
    }
  }
 }
 return r;
}
#if DRAW_MONSTERS
P3Stream p3Volume(uint now){
 P3Stream r=p3Empty();
 uint3 dims;volume.GetDimensions(dims.x,dims.y,dims.z);
 [branch]if(all(dims==uint3(32,8,32))){
    // Low 11 bits alone can rule out a stale frame even across rollover.
    // Read the rest only after this test. No quality flag can rule out a
    // valid Grid, and a stale BIN cannot mask a fresh Grid result.
    uint lo=p3Piece(261u);
    r.state=5u;
    [branch]if(((now-lo)&2047u)<=1u){
       r.stamp=lo|(p3Piece(262u)<<11u)|(p3Piece(263u)<<22u);
       [branch]if(now-r.stamp<=1u){
          r.state=3u;r.mode=p3Grid(80u);
          [branch]if((r.mode&0xffffff10u)==0x50334d10u){
             r.state=7u;
             [branch]if((r.mode&32u)&&p3MonsterVersion(p3Grid(111u))){
                r.regular=p3Grid(0u);r.special=p3Grid(1u);
                r.state=(r.regular<=1024u&&r.special<=32u)?0u:4u;
             }
          }
       }
    }
 }
 return r;
}
uint p3Pick(P3Stream bin,P3Stream grid){
  // Both LIVE packets are either current or one frame old. This subtraction
  // also handles tick zero immediately after 0xffffffff.
  return grid.state==0u && (bin.state!=0u||bin.stamp-grid.stamp!=1u)?2u:bin.state==0u?1u:0u;
}
#endif
bool p3HasField(){
 uint2 size;p3Field.GetDimensions(size.x,size.y);
 return all(size>=uint2(288,168))&&all(size<=32768u);
}
uint p3NByte(uint word,uint lane){
 uint bit=word*32u+lane*8u;
 uint j=9568u+bit/3u;
 uint v=p3Raw(j)|(p3Raw(j+1u)<<3)|(p3Raw(j+2u)<<6)|(p3Raw(j+3u)<<9);
 return (v>>(bit%3u))&255u;
}
// Keep this transform in sync with cowTilePosition. Fold only the lookup
// cells, never the coordinates used for drawing or camera projection.
float2 dotCell(float2 delta){
 #if !defined(CUSTOM_UI) || COW_CACHE
 float2 size=float2(896,512),p=delta+.5*size;
 p-=sign(delta)*clamp(abs(delta)-.5*size,0.,float2(8,84));
 return min(abs(p-2.*size*round(p/(2.*size))),size-.25);
 #else
 return clamp(delta+float2(448,256),0.,float2(895.75,511.75));
 #endif
}
// M82.16 selects the projection used by the producer for M744..855.
// The two routes may refer to different ticks. Decode each independently.
uint2 coverageCell(float2 delta, bool mixed){
 if(mixed)return uint2(clamp(floor(delta*float2(.0625,.03125))+float2(56,16),0.,float2(111,31)));
 return uint2(dotCell(delta))>>uint2(3,4);
}
bool p3Visible(float2 delta){
 if((p3Raw(21u)&4u)==0u)return true;
 uint2 cell=coverageCell(delta,(p3Raw(880u)&1u)!=0u);
 uint bit=(744u+cell.x)*32u+cell.y;
 return (p3Raw(bit/3u)&(1u<<(bit%3u)))!=0u;
}

bool p4GridOnly(){return env[85].w!=0u&&env[86].w!=0u;}
#if DRAW_MONSTERS
// The validated navigation packet is the only scene authority. Both
// routes already enforce the UI one-tick limit. Date the observation
// against N's entry frame even if Grid and N straddle a presentation.
uint confirmedCowRun(out uint stamp){
 uint now=env[49].z;
 stamp=0u;
 if(!p3HasField())return 0u;
 P3Stream n=p3Packet(2u,now);
 if(n.state!=0u||(n.mode&~1u)!=0x57460102u||p3FastWord(2u,23u)!=39u)return 0u;
 uint flags=p3FastWord(2u,9u);
 uint run=((flags>>25u)<<16u)|(p3FastWord(2u,13u)>>16u);
 stamp=gridWord(87u);
 uint elapsed=stamp-(n.stamp-run);
 return elapsed<=0x800000u?elapsed:0u;
}
#endif

#if DRAW_MONSTERS
uint chooseMarkers(uint now,bool haveField,out P3Stream b,out P3Stream g){
 g=p3Volume(now);
 b=p3Empty();
 [branch]if(g.state==0u&&g.stamp!=now&&haveField&&!p4GridOnly()){
    [branch]if(p3Raw(928u)==(now&7u))b=p3Packet(1u,now);
 }
 uint route=p3Pick(b,g);
 p3UseGrid=(route==2u);
 return route;
}
bool possibleMarker(float2 px){
 bool hasBin=p3Header(0u)==1u && p3Visible(px);
 uint3 dim;volume.GetDimensions(dim.x,dim.y,dim.z);
 [branch]if(all(dim==uint3(32,8,32))){
    uint2 gc=coverageCell(px,(p3Piece(247u)&32u)!=0u);
    uint word=744u+gc.x,bit=gc.y;
    bool hasGrid=(p3Piece(6u)&2u)==0u||((p3Piece(3u*word+bit/11u)>>(bit%11u))&1u)!=0u;
    hasBin=hasGrid||hasBin;
 }else [branch]if(hasBin&&(p3Raw(21u)&4u)==0u){
    uint regular=p3Raw(0u)|p3Raw(1u)|p3Raw(2u)|(p3Raw(3u)&1u);
    uint special=(p3Raw(10u)>>2u)|p3Raw(11u)|(p3Raw(12u)&3u);
    hasBin=(regular|special)!=0u;
 }
 return hasBin;
}
#endif

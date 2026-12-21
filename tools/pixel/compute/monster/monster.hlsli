// Reuse the spatial hash links only after all light matching is complete.
// Prefix sums occupy 0..511. The next 896 words publish one M packet.
#define RESULT(i) arena[2048+512+(i)-144]
// Conservative frame-local text bounds in units of four pixels.
// Four accessory bits per root. Keep the 14-bit primary payload intact.
#ifdef BIN_PRODUCER
// M and N execute in separate groups with independent shared memory.
// In M, use the 289-word N packet for the 256 accessory and 32 title words.
#define ACCESSORY(i) packet[i]
#define TITLE_NAMES(i) packet[256u+(i)]
#else
groupshared uint accessory[256],spans[32];
#define ACCESSORY(i) accessory[i]
#define TITLE_NAMES(i) spans[i]
#endif
uint halfWord(uint info,uint flags,uint names){
 // Empty paired channels retain the elite marker but need no text box.
 if(!flags||(!(flags&4095u)&&!names&&!(info&0x1000000u)))return 0u;
 uint a=max(1u,countbits(flags&63u));
 uint b=max(1u,countbits(((flags>>6)&63u)|((info>>17)&63u)));
 uint prefix=uint((info&0x1000000u)!=0u)+1u+((flags&4096u)?1u+max(1u,countbits(names&7u)):0u);
 return 1u+((prefix+a+b)*28u+7u)/8u;
}
// Rebuilt in both producer templates from the exact same 21 title lengths
// used to pack the UI. Store width once per selected actor, outside the loops.
#ifdef MONSTER_LABEL_TEMPLATE
static const uint monsterTitleCells[21]={6,5,4,3,2,1,6,5,4,3,2,1,6,5,4,3,2,1,4,5,6};
#else
static const uint monsterTitleCells[21]={PIXEL_TITLES};
#endif
float titleRadius(uint kind){return float((kind>>5u)*12u+6u);}
float titleCenter(float x,float radius){return clamp(x,radius-448.f,448.f-radius);}
// Placement 3 clears the entire affix strip when the lower row is blocked.
float titleRow(uint place){return place==2u?33.f:place==3u?-64.f:-33.f;}
#include "palette.hlsli"
#include "pulse.hlsli"
#ifndef GRADE
#define GRADE 2
#endif
// Called by 128 workers, with the same scratch and strides in BIN and Grid.
groupshared uint raisedFloor,ncand,boundPresent,nreg,nroots,widest;
groupshared uint arena[5120];
// cells[0..1023] is the signal list until assignSignals finishes. The
// history/candidate pass then uses 0..543, leaving room for 450 tile heads.
#define TILE_HEAD(i) cells[544u+(i)]
groupshared uint specials[112], picks[32], kinds[32], placements[32];
groupshared float2 points[32];
groupshared uint profiles[32];
static const uint NIL=0xffffffffu;
void storeMap(uint i,uint v){
 arena[2048+624+i]=v;
}
uint bucket(int2 p){return (uint(p.x)&31)+32*(uint(p.y)&31);}
float2 planar(float3 d){return d.x*cam[9].xz+d.y*cam[10].xz+d.z*cam[11].xz;}
// Only a native unit light may publish coordinates.
static const uint gateBit=0x1000u, eliteBit=0x2000u;
uint unitOffset(uint j){return arena[2048u+j]>>16;}
uint unitTag(uint j){return (arena[j]>>14)&127u;}
// Light=17 keeps positions at 34/51, or 14/21 after the engine applies
// quality. A paired code carries the exact 3.1 Full actor tag and a bit
// for types eligible for binding. Zero remains valid.
static const uint legalCodes[6]={0x55555555u,0xbaaa9555u,0xaaeafbfau,0x55555aaau,0xa5555555u,0x00005555u};
uint lightKind(float4 c,uint k){
 bool quality=min(abs(c.w-14.),abs(c.w-21.))<.075;
 if(!quality && min(abs(c.w-34.),abs(c.w-51.))>=.075)return 0;
 bool unit=asuint(lights[k+3].y)==0xfbffffffu;
 float2 rb=(c.rb*251.)/max(c.g,1.e-7);
 float2 cell=round((rb-float2(15.,17.))/float2(17.,18.));
 float2 residual=abs(rb-(float2(15.,17.)+float2(17.,18.)*cell));
 bool inRange=c.g>1.e-7 && all(cell>=0.) && all(cell<=float2(13,12));
 uint2 ij=uint2(clamp(cell,0.,float2(13.,12.)));
 uint code=ij.x+14u*ij.y;
 bool known=inRange&&((legalCodes[code>>5u]>>(code&31u))&1u)!=0u;
 // A champion may be assigned a random RGB. Never invent an actor tag from
 // an arbitrary radius. Require tight agreement on lights without a spec ID.
 bool encoded=known&&all(residual<=(unit&&!quality?2.5:.35));
 if(!encoded&&!unit)return 0u;
 uint actorId=encoded?code/2u:127u;
 return (actorId+1u)|(encoded&&(code&1u)?gateBit:0u)|(quality?eliteBit:0u);
}
// Scan on explicit negative evidence only. Missing old particle signals
// do not indicate a friendly actor. Ties never suppress multiple dots.
void excludeBound(uint at,uint n){
 float3 anchor=lights[at].xyz;
 float2 location=worldXZ(anchor)/5.25;
 int2 cell=int2(floor(location));
 int2 step=int2(frac(location.x)<.5?-1:1,frac(location.y)<.5?-1:1);
 float best=1.e9,second=1.e9;
 uint candidate=NIL;
 [loop]for(uint corner=0;corner<4;corner++){
  uint j=arena[4096+bucket(cell+step*int2(corner&1,corner>>1))];
  [loop]while(j<n){
   uint link=arena[2048u+j];
   float2 delta=planar(anchor-lights[link>>16].xyz);
   float d=dot(delta,delta);
   if(d<best){second=best;best=d;candidate=j;}
   else second=min(second,d);
   j=link&4095u;
  }
 }
 if(candidate!=NIL&&best<=2.25f&&second-best>.0625f){
  if(arena[2048+candidate]&gateBit)InterlockedOr(specials[candidate>>5u],1u<<(candidate&31u));
 }
}

uint nearestUnit(uint at,uint count,bool aura){
 float3 anchor=lights[at].xyz;
 float2 location=worldXZ(anchor)/5.25f;
 int2 base=int2(floor(location));
 float2 origin=frac(location);
 int2 direction=int2(origin.x<.5f?-1:1,origin.y<.5f?-1:1);
 float2 edge=min(origin,1.f-origin)*5.25f;
 uint best=NIL,runner=NIL;
 [loop]for(uint corner=0;corner<4;corner++){
  if(corner!=0u&&best<0x00020000u&&min(edge.x,edge.y)>.1f&&(arena[2048u+(best&2047u)]&eliteBit))break;
  uint j=arena[4096+bucket(base+direction*int2(corner&1,corner>>1))];
  [loop]while(j<count){
   uint link=arena[2048u+j],k=link>>16;
   float3 diff=anchor-lights[k].xyz;
   float2 dv=round(planar(diff)*1024.)/1024.;
   float ds=dot(dv,dv);
   bool known=(link&eliteBit)!=0;
   bool ok=ds<=(aura?.25f:known?6.25f:.25f);
   if(ok){
    uint key=(uint(round(ds*4096.f))<<16)|j;
    // A closer bound or ordinary unit vetoes the signal at its own position.
    runner=min(runner,max(best,key));best=min(best,key);
   }
   j=link&4095u;
  }
 }
 if(best==NIL||(runner>>16)<=(best>>16)+1u)return NIL;
 uint winner=arena[2048u+(best&2047u)];
 if(!(winner&eliteBit)&&runner!=NIL)return NIL;
 return (winner&0x4000u)?NIL:best;
}

#include "association.hlsli"
uint getMask(uint info){return (info>>(5+GRADE*6))&63u;}
uint sortKey(uint code,bool elite,bool marked,float2 d,uint i){
 uint rank=code>=4?0:marked?1:code&&elite?2:elite?3:4;
 // Same radial bucket: prefer the same angular sector when a light changes
 // tables. The atomic root index is only the last tie breaker (2048 roots).
 float t=abs(d.y)/max(abs(d.x)+abs(d.y),0.00001f);
 uint sector=(d.x<0.f?16u:0u)|(d.y<0.f?8u:0u)|min(7u,uint(t*8.f));
 return (rank<<29)|(min(8191u,uint(dot(d,d)*.125))<<16)|(sector<<11)|(i&2047u);
}
float2 screenDelta(float2 d){return round(float2(d.x-d.y,(d.x+d.y)*.5)*6.4)*.25;}
// Visit the few live roots around a signal, instead of matching every root against the entire signal list.
uint match(uint i){if(i>=2048u)return 0;return arena[0+i]&16383u;}
// 32 x 64 cells for regular markers.
groupshared uint inks[7], cover[7];
// After the sort arena[4096+128..239] holds a 112 by 32 conservative microtile mask.
void microRect(float2 p,float2 r){
 int2 a=clamp(int2(floor((p-r)*float2(.125,.0625))),0,int2(111,31));
 int2 b=clamp(int2(floor((p+r)*float2(.125,.0625))),0,int2(111,31));
 uint bits=(0xffffffffu<<a.y)&(0xffffffffu>>(31-b.y));
 [loop]for(int col=a.x;col<=b.x;col++)InterlockedOr(arena[4096+128+col],bits);
}
void coverDot(float2 xy){
 float2 p=xy+float2(448.,256.);
 float reach=8.5f;
 uint2 lo=(uint2)max(0.,(p-reach)/float2(32.,64.));
 uint2 hi=(uint2)min(float2(27.,7.),(p+reach)/float2(32.,64.));
 uint span=hi.x-lo.x+1u;
 uint bits=(1u<<span)-1u;
 [loop]for(uint y=lo.y;y<=hi.y;y++){
  uint q=y*28+lo.x,shift=q&31u;
  InterlockedOr(inks[q>>5],bits<<shift);
  if(shift+span>32u)InterlockedOr(inks[(q>>5)+1u],bits>>(32u-shift));
 }
}
void regular(float2 xy,uint mask){
 uint2 v=uint2(round((xy+float2(448,256))*4.));
 uint tile=(v.y>>7)*28+(v.x>>7);
 uint slot;InterlockedAdd(nreg,1,slot);
 if(slot>=512)return;
 coverDot(xy);
 InterlockedAdd(TILE_HEAD(tile),1u);
 arena[4096+480+slot]=v.x|(v.y<<12)|(mask<<24);

}
groupshared uint sortN;
#include "history.hlsli"
#include "cow.hlsli"
void fallbackDot(uint key,float2 player,bool farm){
 if(key==NIL)return;
 uint id=key&2047u;
 uint tag=unitTag(id);
 bool observedCow=farm&&cowType(tag);
 if(observedCow)InterlockedOr(COW_HERE,1u);
 regular(screenDelta(worldXZ(lights[unitOffset(id)].xyz)-player),getMask(actorInfo(tag))|(observedCow?64u:0u));
}
void insertKey(uint key,float2 player,bool farm){
  [loop]for(uint b=0;b<32;b++){
   uint old;InterlockedMin(picks[b],key,old);
   key=max(key,old);if(key==NIL)break;
  }
  fallbackDot(key,player,farm);
}
void header(uint flags){
 RESULT(144+7)=asuint(cam[21].x);
 RESULT(144+8)=asuint(cam[21].y);
 RESULT(144+80)=0x50334d20u|sourceFlag|vfx()|flags;
 RESULT(144+81)=nroots;
 RESULT(144+87)=env[49].z;
 RESULT(144+104)=viewSize();
 RESULT(144+109)=ncand;
}
void emptyPacket(uint lane,uint flags){
 [loop]for(uint w=lane;w<896u;w+=128u)arena[2560+w]=0;
 GroupMemoryBarrierWithGroupSync();
 if(!lane)header(flags);
}
// The view ray alone cannot distinguish zoom from a platform moving
// along that ray. The two observed native lamp lifts depend on the model,
// not just the radius. Use them only as evidence for a common floor;
// projecting each lamp's full height would also project its attachment.
float mountError(float y,float radius){
 float2 gap=abs(y-radius*float2(.45f,.5f));
 return min(abs(y),min(gap.x,gap.y));
}
void solve(uint lane){
 uint entries;lights.GetDimensions(entries);
 if(!lane){
  raisedFloor=0;sortN=0;
  ncand=0;boundPresent=0;nreg=0;nroots=0;widest=0;
 }
 if(lane<7){inks[lane]=0;cover[lane]=0;}
#ifdef BIN_PRODUCER
 if(lane<128u)
#endif
 { [unroll]for(uint ai=0;ai<2;ai++)ACCESSORY(ai*128+lane)=0; }
 if(lane<32){picks[lane]=NIL;placements[lane]=0;}
 [loop]for(uint h=lane;h<1024;h+=128)arena[4096+h]=NIL;
 if(lane<112u)specials[lane]=0;
 GroupMemoryBarrierWithGroupSync();
// Preserve both T8 segments even if unrelated effects push light-list
 // indices past 2047. Only the native candidates use Full's 2048 slots.
 uint f=layout[2].y,b=layout[3].x,headStart=7*layout[2].x;
 uint start=headStart+3*f+4*layout[2].z;
 bool frontOK=layout[2].x<=9362u&&f<=21845u&&layout[2].z<=16384u&&b<=16384u&&start+4*b<=entries;
 bool tailOK=tail.x<=entries&&tail.y<=21845u&&tail.z<=16384u&&
             tail.x+3*tail.y+4*tail.z==entries&&(!frontOK||start+4*b<=tail.x);
 if(entries==0u||entries>65536u){frontOK=false;tailOK=false;}
 uint flags=(frontOK?64u:0u)|(tailOK?128u:0u);
 if(!frontOK||(sourceFlag!=0u&&(!tailOK||!sceneCamera()))){
  emptyPacket(lane,flags);
  return;
 }
 uint four=tailOK?tail.z:0u,three=tailOK?tail.y:0u;
 uint lightsN=f+b+four+three;
 // 95039 HD camera-space centre measured in moving frames. This
 // estimates the floor displacement, never the navigation coordinate.
 float rise=cam[12].y+cam[10].y*.70710678f-cam[11].y*885.108f;
 [loop]for(uint t=lane;t<lightsN;t+=128u){
  bool head3=t<f,end3=t>=f+b+four;
  uint k=head3?headStart+3*t:t<f+b?start+4*(t-f):end3?tail.x+4*four+3*(t-f-b-four):tail.x+4*(t-f-b);
  float4 c=lights[k+1];
  if(end3)c.w=lights[k].w;
  if(!head3&&!end3){
   uint kind=lightKind(c,k);
   if(kind){
    // Fold the evidence into the existing scan and fence. No search
    // for a particular actor, and no correction without corroboration.
    [branch]if(abs(rise)>.25f){
     float3 v=lights[k].xyz;
     float y=dot(v,float3(cam[9].y,cam[10].y,cam[11].y))+cam[12].y;
     if(mountError(y-rise,c.w)<.125f&&mountError(y,c.w)>.125f)
       InterlockedOr(raisedFloor,1u);
    }
    uint j;InterlockedAdd(nroots,1u,j);
    if(j<2048u){
     uint prev;
     InterlockedExchange(arena[4096+bucket(int2(floor(worldXZ(lights[k].xyz)/5.25f)))],j,prev);
     arena[2048u+j]=(k<<16)|(kind&0x3000u)|(prev&4095u);
     uint direct=(kind&255u)-1u;
     // An unencoded, spec-tagged quality unit gets the ordinary crown.
     // Zero carries no named title, no elemental mask and no species prefix.
     uint type=direct<ACTORS?direct:0u;
     arena[j]=(type<<14)|(kind&eliteBit)|((kind&gateBit)<<18u)|
              ((direct>=ACTORS||!(kind&eliteBit))?0x200000u:0u);
    }
    continue;
   }
  }
  if(c.w==518.625)InterlockedOr(boundPresent,1u);
  uint id=(c.w>=323.625 && c.w<=514.625 && frac(c.w)==.625)?224u+uint(c.w-323.625):
          ((c.w>=515.625 && c.w<=517.625 && frac(c.w)==.625)?84u+uint(c.w-515.625):0);
  if(id){
   uint p;InterlockedAdd(ncand,1u,p);
   if(p<1024u)cells[p]=(id<<16)|k;
  }
 }
 GroupMemoryBarrierWithGroupSync();
 // Native actor lamps carry world XZ plus an independent vertical
 // attachment. Keep the same XZ for the spatial hash, history and display.
 // Navigation uses subtiles. One subtile equals two world units.
 float2 player=2.f*cameraPlayer(cam[12].xyz,cam[11].xyz);
 if(raisedFloor)player+=cam[11].xz*(rise/cam[11].y);
 bool farm=cowEnabled()&&cowStorageFits(player)&&nroots<=512u&&ncand<=1024u;
 if(!nroots&&(!farm||!cowHeader(priorWord(82u)))){emptyPacket(lane,flags);return;}
 uint n=min(nroots,2048u);
 // Only a bound-demon overlay requires a second pass. A color change
 // never causes a search for an old locator or a previous identity.
 if(boundPresent!=0u){
  [loop]for(uint m=lane;m<lightsN;m+=128u){
   bool end3=m>=f+b+four;
   uint k=m<f?headStart+3*m:m<f+b?start+4*(m-f):end3?tail.x+4*four+3*(m-f-b-four):tail.x+4*(m-f-b);
   float r=end3?lights[k].w:lights[k+1].w;
   if(r==518.625)excludeBound(k,n);
  }
  GroupMemoryBarrierWithGroupSync();
  [loop]for(uint j=lane;j<n;j+=128u){
   if(specials[j>>5]&(1u<<(j&31u))){arena[2048+j]|=0x4000u;}
  }
  GroupMemoryBarrierWithGroupSync();
  if(lane<64u)specials[lane]=0;
 }
 assignSignals(lane,n);
 GroupMemoryBarrierWithGroupSync();
 [loop]for(uint u=lane;u<450;u+=128)TILE_HEAD(u)=0;
 restoreAffixes(lane,n,player);
 GroupMemoryBarrierWithGroupSync();
 [branch]if(farm){
  cowPrepare(lane,n,player);
  GroupMemoryBarrierWithGroupSync();
 }
 [loop]for(uint j=lane;j<n;j+=128u){
  if(arena[2048+j]&0x4000u)continue;
  if(arena[j]&0x80000000u){
   arena[j]=(arena[j]&~(16383u|(3u<<28u)|(63u<<22u)))|(arena[2048u+j]&eliteBit);
   InterlockedAnd(ACCESSORY(j>>3u),~(15u<<((j&7u)*4u)));
  }
  uint k=unitOffset(j);

  float2 d=worldXZ(lights[k].xyz)-player;
  float2 xy=screenDelta(d);
  if(any(abs(xy)>float2(428,252)))continue;

  if((arena[j]&eliteBit)&&!(arena[2048+j]&eliteBit))
   qualifyPair(j,k,xy,player);
  // The King's minions can share code 160. Resolve only after the
  // native quality check and the isolated, sustained affix pair check.
  // Keep the original tag for matching. Ordinary followers use the
  // Hell Bovine mask and never occupy a boss or title slot.
  uint vote=match(j),tag=unitTag(j);
  if(tag==80u&&!(vote&eliteBit))tag=87u;
  uint info=actorInfo(tag),mark=info&31u;
  bool elite=vote!=0;

  if(!mark&&!elite){
    bool observedCow=farm&&tag==87u;
    if(observedCow)InterlockedOr(COW_HERE,1u);
    regular(xy,getMask(info)|(observedCow?64u:0u));
    continue;
  }
  uint key=sortKey(mark,elite,(vote&8191u)!=0,d,j);
  // The root lookup has finished; reuse its scratch for the sort.
  uint slot;InterlockedAdd(sortN,1u,slot);
  if(slot<256u){arena[4096+128u+slot]=key;continue;}
  insertKey(key,player,farm);
 }
 GroupMemoryBarrierWithGroupSync();
 if(sortN>256u){
  // Preserve the previous unbounded candidate path for dense groups.
  [loop]for(uint v=lane;v<256u;v+=128u)insertKey(arena[4096+128u+v],player,farm);
 }else{
  [loop]for(uint i=lane;i<sortN;i+=128u){
   uint key=arena[4096+128u+i],r=0u;
   [loop]for(uint q=0u;q<sortN;q+=16u){
    [unroll]for(uint e=0u;e<16u;e++)r+=uint(q+e<sortN && arena[4096+128u+q+e]<key);
   }
   if(r<32u){picks[r]=key;continue;}
   fallbackDot(key,player,farm);
  }
 }
 GroupMemoryBarrierWithGroupSync();
 // The native offset list shares storage with UI words 0..895.
 // Save the winning offsets only after all fallback dot reads are complete.
 if(lane<32u && picks[lane&31u]!=NIL){
  uint j=picks[lane]&2047u;
  picks[lane]=(unitOffset(j)<<16)|j;
 }
 GroupMemoryBarrierWithGroupSync();
 [branch]if(farm) cowAppend(lane,player);
 bool ext=farm&&COW_TOTAL!=0u&&nreg>368u;
 bool micro=nreg<=368u||ext;
 [loop]for(uint w=lane;w<(ext?1556u:896u);w+=128u)arena[2560+w]=0;
 [unroll(4)]for(uint fineIdx=lane;fineIdx<112u;fineIdx+=128u)arena[4096+128u+fineIdx]=0u;
 // Count 15 cells locally. Prefix over 30 lanes, reusing retired spatial hash scratch.
 uint base=lane*15u;
 uint total=0;
 if(lane<30){
  [unroll]for(uint c=0;c<15;c++){
   uint old=TILE_HEAD(base+c);TILE_HEAD(base+c)=total;total+=old;
  }
 }
 if(lane<30)arena[2048+480+lane]=total;
 GroupMemoryBarrierWithGroupSync();
 if(!lane){
  header(flags);
  RESULT(144+3)=session();
  RESULT(144+4)=asuint(player.x);
  RESULT(144+5)=asuint(player.y);
  RESULT(144+6)=env[2].w;
  if(micro&&cells[511u]>0u&&cells[511u]<=16u)
    RESULT(144+263)=0x50355000u|cells[511u];
 }
 if(lane<30){
  uint start=0;
  [loop]for(uint bl=0;bl<lane;bl++)start+=arena[2048+480+bl];
  [unroll]for(uint f=0;f<15;f++){
   uint sum=start+TILE_HEAD(base+f);TILE_HEAD(base+f)=sum;arena[2048+base+f]=sum;
  }
 }
 GroupMemoryBarrierWithGroupSync();
 // 369..512 dot frames own these words. Never write candidate data there.
 if(micro&&cells[511u]<=16u&&lane<2u*cells[511u])
   RESULT(144+856+lane)=cells[512u+lane];
 [loop]for(uint jj=lane;jj<min(nreg,ext?1024u:512u);jj+=128u){
  uint e=arena[jj<512u?4576u+jj:1024u+jj-512u];
  uint2 v=uint2(e&4095u,(e>>12u)&2047u);
  [branch]if(e>>31u){
    v=cowCoverage(e,player);
    float2 d=screenDelta(cowPosition(e)-(player-cowBase));
    if(micro&&farm&&COW_TOTAL)microRect(.5*d+float2(448,256),float2(4.5,4.5));
  }else{
    float2 d=.25f*float2(v)-float2(448,256);
    if(micro&&farm&&COW_TOTAL)microRect(.5*d+float2(448,256),float2(4.5,4.5));
  }
  if(micro&&!(farm&&COW_TOTAL))microRect(.25f*float2(v),float2(8.5f,8.5f));
  uint cell=(v.y>>7u)*28u+(v.x>>7u),index;

  InterlockedAdd(arena[2048+cell],1u,index);storeMap(ext&&index>=368u?784u+index-368u:264u+index,e);
  if(ext&&nreg==1024u)InterlockedMax(RESULT(144u+1552u),cell+1u);
  if(farm)InterlockedXor(RESULT(144+84),cowHash(e,index));
 }
 if(lane<32 && picks[lane&31]!=NIL){
  uint j=picks[lane]&65535u,k=picks[lane]>>16,info=actorInfo(unitTag(j));
  uint vote=match(j);
  uint code=info&31;
  uint count=code&&code<=21u?monsterTitleCells[min(code-1u,20u)]:0u;
  kinds[lane]=count?(count<<5u)|code:0u;
  points[lane]=screenDelta(worldXZ(lights[k].xyz)-player);
  profiles[lane]=vote|(unitTag(j)<<14)|(j<<21);
 }
 [loop]for(uint q=lane;q<150;q+=128){
  uint a=q*3;
  // Each packed head has two spare bits for the corresponding elite.
  uint seen=0;
  if(q<32u&&picks[min(q,31u)]!=NIL)seen=(arena[0+picks[min(q,31u)]&2047u]>>28)&3u;
  storeMap(q,(seen<<30)|(TILE_HEAD(a)&1023u)|((TILE_HEAD(a+1)&1023u)<<10)|((TILE_HEAD(a+2)&1023u)<<20));
 }
 GroupMemoryBarrierWithGroupSync();
 if(lane<32 && picks[lane&31]!=NIL){
  uint kind=kinds[lane];
  float2 xy=points[lane];
  uint meta=profiles[lane],info=actorInfo((meta>>14)&127u);
  uint rootId=meta>>21u;
  uint shift=(rootId&7u)*4u;
  uint names=(ACCESSORY(rootId>>3u)>>shift)&15u;
  uint carried=carryState(arena[rootId]);
  // A single owned name survives transient mixtures. Empty names can resolve later.
  if(carried&8u)names=carried&7u;
  if(!(meta&4096u)||(arena[rootId]>>28u&3u)!=3u)names=0u;
  TITLE_NAMES(lane)=names;
  uint span=halfWord(info,meta&16383u,names);
  float hw=float(span*4u)+1.f;
  // High bits keep the conservative affix half-width for the placement pass.
  placements[lane]=span<<3u;
  // The UI can inset a title by its radius plus a partial marker at 150%.
  // Include the alternate elite row above the strip (-64 +/- 18).
  float radius=titleRadius(kind);
  float inset=min(radius+17.f,max(0.f,abs(xy.x)+radius-300.f));
  float reach=kind?radius+inset+1.f:17.f;
  float ex=max(reach,hw+max(0.f,abs(xy.x)+hw-449.f));
  float up=kind?(span?83.f:52.f):span?49.f:15.f;
  if(micro){
   float r=(farm&&COW_TOTAL)?.5:1.;
   float2 p=xy*r+float2(448,256);
   microRect(p,r*float2(reach,kind?52.f:15.f));
   if(kind&&span)microRect(p-r*float2(0.,64.),r*float2(reach,19.));
   if(span)microRect(p-r*float2(0.,31.5),r*float2(ex,17.5));
  }
  int2 l=clamp(int2(floor((xy-float2(ex,up)+float2(448,256))/64.)),int2(0,0),int2(13,7));
  int2 r=clamp(int2(floor((xy+float2(ex,kind?52.:15.)+float2(448,256))/64.)),int2(0,0),int2(13,7));
  [loop]for(int y=l.y;y<=r.y;y++)[loop]for(int x=l.x;x<=r.x;x++){
   InterlockedOr(specials[14*y+x],1u<<lane);
   uint idx=(14*y+x)*2;
   InterlockedOr(cover[idx>>5],3u<<(idx&31));
  }
 }
 GroupMemoryBarrierWithGroupSync();
 [loop]for(uint sk=lane;sk<112;sk+=128){
  storeMap(152+sk,specials[sk]);
  if(micro)storeMap(632+sk,arena[4096+128+sk]);
 }
 if(lane<7){RESULT(153+lane)=inks[lane];storeMap(776u+lane,inks[lane]|cover[lane]);}
 if(lane<32 && picks[lane&31]!=NIL){
  uint2 uv=uint2(round((points[lane]+float2(448,256))*4.));
  saveAffixes(lane,uv,player);
  if(farm){
   uint e=cowSpecial(uv.x|(uv.y<<12u),(profiles[lane]>>14u)&127u);
   if(e){
    InterlockedOr(COW_HERE,1u);
    InterlockedXor(RESULT(144+84),cowHash(e,1032u+lane));
   }
  }
  if(!kinds[lane])RESULT(160+lane)=uv.x|(uv.y<<12)|(TITLE_NAMES(lane)<<24);
 }
 GroupMemoryBarrierWithGroupSync();
 if(lane)return;

 uint cnt=0;
 [loop]for(uint a=0;a<32;a++){
  if(picks[a]==NIL)break;
  cnt++;if(!kinds[a])continue;
  uint kind=kinds[a],place=0;
  float2 xy=points[a];
  {
   uint title=kind&31u;
   bool elite=(profiles[a]&16383u)!=0u;
   bool up=xy.y>(elite?-222.:-205.),down=elite||xy.y<205.;
   float width=titleRadius(kind),center=titleCenter(xy.x,width);
   // Group captions use the outermost member, not the one closest to the player.
   if(title<=3u&&!elite){
    [loop]for(uint h=0;h<32;h++){
     if(picks[h]==NIL)break;
     float2 dv=points[h]-xy;
     if(kinds[h]==kind&&abs(dv.x)<width+20&&abs(dv.y)<36.&&
        (xy.y>=0?dv.y>0:dv.y<0)&&abs(points[h].y)<205.){up=false;down=false;break;}
    }
   }
   // An unnamed or later-ranked elite can still cover this title. Include
   // every live strip and marker, but only already placed captions.
   float2 rows=float2(elite?-64.f:-33.f,33.f);
   [loop]for(uint b=0;b<32;b++){
    if(picks[b]==NIL||(!up&&!down))break;
    if(b==a)continue;
    float2 v=xy-points[b],dy=v.y+rows;
    uint record=placements[b],other=record&7u;
    float strip=float(record>>3u)*4.f+1.f;
    bool2 clear=true;
    if(abs(center-points[b].x)<width+17.f)clear=abs(dy)>=33.f;
    if(record>=8u&&abs(center-points[b].x)<width+strip+max(0.f,abs(points[b].x)+strip-449.f))
      clear=and(clear,abs(dy+29.f)>=33.f);
    up=up&&clear.x;down=down&&clear.y;
    if(!other)continue;
    uint bb=kinds[b];
    float ww=titleRadius(bb);
    if(abs(center-titleCenter(points[b].x,ww))>width+ww+3)continue;
    if(!elite&&title<=3u&&kind==bb&&abs(v.y)<39.){up=down=false;break;}
    bool2 apart=abs(dy-titleRow(other))>=37.f;
    up=up&&apart.x;down=down&&apart.y;
   }
   place=down?2u:up?(elite?3u:1u):0u;
   if(elite&&!place)place=2u;
   if(title>=4u&&!place)place=xy.y>0?1:2;
  }
  placements[a]|=place;
  uint2 uv=uint2(round((xy+float2(448,256))*4.));
  RESULT(160+a)=uv.x|(uv.y<<12)|(TITLE_NAMES(a)<<24)|(place<<29);

 }
 if(farm){commitParked(cnt);cowCommit(player);}
 RESULT(144)=min(nreg,ext?1024u:512u);
 RESULT(145)=cnt;
 RESULT(146)=micro?0x505216u:0u;
 // The UI consumes the merged records directly. No secondary lookup table.
 RESULT(231)=env[49].z;
 RESULT(255)=0x4d570400u+GRADE;
}
#undef RESULT
#undef TILE_HEAD
#undef ACCESSORY
#undef TITLE_NAMES

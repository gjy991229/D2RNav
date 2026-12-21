// N owns scene identity and the start of the current visit. The M workers
// do not locate areas. The origin is for compact world coordinate storage.
static const uint cowPacket=0xc04c0000u;
static const uint cowMapIndex=0x10000u;
bool cowHeader(uint word){return (word&~(cowMapIndex|2047u))==cowPacket;}
static const float2 cowBase=float2(50000.f,11480.f);
bool cowStorageFits(float2 player){
 float2 d=player-cowBase;
 return all(d>=-4.f)&&all(d<804.f);
}
// Ordinary M entries retain their original local XY and 6 immunity bits.
// Bit 30 marks a live, unambiguous bovine. Bit 31 instead denotes a static
// record: a 3-bit observation batch, plus 28 bits for the position.
// These eight spare M words are outside both live layouts and affix history.
uint cowStampWord(uint batch){
 return batch==0u?83u:batch==1u?86u:batch<6u?103u+batch:batch==6u?110u:262u;
}
float2 cowPosition(uint e){
 return float2(e&16383u,(e>>14u)&16383u)/16.f;
}
// Only the cheap per-frame visibility masks fold. An alias can cause
// an extra lookup but cannot move an entry or select the wrong bucket.
uint2 cowCoverage(uint e,float2 player){
 float2 xy=screenDelta(cowPosition(e)-(player-cowBase));
 float2 size=float2(896,512),q=xy+.5*size;
 // Match the original clamped border throughout the live caption margin.
 q-=sign(xy)*clamp(abs(xy)-.5*size,0.,float2(8,84));
 float2 folded=abs(q-2.f*size*round(q/(2.f*size)));
 return uint2(min(folded*4.f,float2(3583,2047)));
}
uint cowHash(uint e,uint i){
 uint h=e^(i*0x9e3779b9u);
 h=(h^(h>>16u))*0x7feb352du;
 return h^(h>>15u);
}
uint cowSeal(uint tick,uint clock,uint2 hero,uint oldest,uint count,uint digest){
 return cowHash(tick^clock^oldest*31u^count,hero.x)^cowHash(digest,hero.y)^session();
}
// Only entered with <=512 roots. Reuse unused native offset words
// 3456..3999 for 512 dots + 32 specials. Signal matching has retired cells 994..1023.
#define COW_OCC(i) cells[994u+(i)]
#define COW_DEPART cells[1000]
#define COW_DOTS cells[1001]
#define COW_BATCHES cells[998]
#define COW_MERGE cells[999]
#define COW_PREVIOUS cells[1002]
#define COW_DIGEST cells[1003]
#define COW_TOTAL cells[1004]
#define COW_NEXT cells[1005]
#define COW_COUNT cells[1006]
#define COW_HERE cells[1007]
#define COW_STAMP(i) cells[1008u+(i)]
bool cowType(uint tag){return tag==80u||tag==87u;}
// Only the position survives unloading. Exclude label placement, name
// and affix data, which are still finalized after the history seal.
uint cowSpecial(uint pos,uint tag){
 return cowType(tag)?0x40000000u|(pos&0x007fffffu):0u;
}
uint cowCell(float2 p){
 uint2 c=uint2(p*(1.f/80.f));
 return c.x+10u*c.y;
}
// The native spatial hash is still intact here. A fresh root within
// 1.875 subtiles also cancels a stale point across a cell boundary.
bool cowOverlap(float2 p,uint n){
 float2 here=p+cowBase;
 int2 base=int2(floor((here-3.75f)/5.25f));
 int2 hi=int2(floor((here+3.75f)/5.25f));
 [loop]for(int z=base.y;z<=hi.y;z++)[loop]for(int x=base.x;x<=hi.x;x++){
  uint j=arena[4096u+bucket(int2(x,z))];
  [loop]while(j<n){
   float2 d=worldXZ(lights[unitOffset(j)].xyz)-here;
   if(dot(d,d)<=14.0625f)return true;
   j=arena[2048u+j]&4095u;
  }
 }
 return false;
}
// Park a departing special in unused live-title slots, beyond M1. It is not
// visible, cannot become an affix source, and never displaces a live record.
groupshared uint2 parkedCow[32];
uint parkedSeal(uint pos,uint state,uint tick){
 return cowHash(pos^session(),tick^state)&0xffff0000u;
}
uint cowCandidate(uint e,float2 before,float2 hero,uint n,bool special,uint slotIndex,uint state){
 if(!(e&0xc0000000u))return 0u;
 bool old=(e>>31u)!=0u;
 float2 p=cowPosition(e);
 if(!old&&!state){
  float2 d=.25f*float2(e&4095u,(e>>12u)&2047u)-float2(448,256);
  p=before+float2(d.y+.5f*d.x,d.y-.5f*d.x)/1.6f;
 }
 uint2 q=uint2(round(p*16.f));
 if(any(p<0.f)||any(q>=12800u))return 0u;
 p=float2(q)/16.f;
 // Only observations that are still in the live marker window can
 // replace a record. A clipped lamp can linger after leaving the map.
 if(all(abs(screenDelta(p-hero))<=float2(428,252))){
  float2 gap=abs(p-hero);
  float range=max(gap.x,gap.y);
  // A special may unload one teleport earlier than the rest of the room.
  // Keep only on a departure, never over an observed live unit.
  if(special){
   // Live roots at this position always win. A neighbour elsewhere in the
   // same 80-unit cell can keep it hidden, but cannot immediately erase it.
   if(cowOverlap(p,n))return 0u;
   float2 prior=abs(before-p);
   uint initial=state?(state>>6u):uint(round(max(prior.x,prior.y)));
   uint age=state&63u;
   uint cell=cowCell(p);
   bool seen=(COW_OCC(cell>>5u)&(1u<<(cell&31u)))!=0u;
   bool moved=range>=float(initial)+7.5 && range>=max(prior.x,prior.y)-.25;
   if(seen||range<28.f||(!moved&&range<=160.f)){
    if(age<32u && range>=float(initial)-4.f){
     uint pos=q.x|(q.y<<14u)|0x40000000u;
     parkedCow[slotIndex&31u]=uint2(pos,(min(initial,1023u)<<6u)|(age+1u));
    }
    return 0u;
   }
   InterlockedOr(COW_BATCHES,256u);
   return q.x|(q.y<<14u)|0x40000000u;
  }
  if(range<=64.f){
   if(!old||range<28.f)return 0u;
   float2 prev=abs(before-p);
   if(range+.25f<max(prev.x,prev.y))return 0u;
  }
  if(cowOverlap(p,n))return 0u;
  float2 lo=80.f*floor(p/80.f)-80.f,hi=lo+240.f;
  bool inside=all(hero>=lo)&&all(hero<hi);
  bool crossing=inside&&(any(before<lo)||any(before>=hi));
  bool jump=any(abs(hero-before)>=32.f);
  // Do not use movement as permission to save. It only delays treating
  // an incomplete stream as a refreshed room immediately after a jump.
  float2 start=abs(cowPosition(COW_DEPART)-p),was=abs(before-p);
  bool leaving=COW_DEPART!=0u&&range>max(start.x,start.y)&&range>=max(was.x,was.y);
  uint cell=cowCell(p);
  bool observed=(COW_OCC(cell>>5u)&(1u<<(cell&31u)))!=0u;
  if(observed)return 0u;
  if(!leaving){
   if(!old&&(inside||observed))return 0u;
   if(old&&!jump&&(crossing||observed))return 0u;
  }
 }
 if(old){
  uint batch=(e>>28u)&7u;
  if(env[49].z-COW_STAMP(batch)>0x7fffffu)return 0u;
  InterlockedOr(COW_BATCHES,1u<<batch);
  return e;
 }
 InterlockedOr(COW_BATCHES,256u);
 return q.x|(q.y<<14u)|0x40000000u;
}
void cowPrepare(uint lane,uint n,float2 player){
 if(lane<32u)parkedCow[lane]=0u;
 if(lane<14u)cells[994u+lane]=0u;
 if(lane<8u)COW_STAMP(lane)=priorWord(cowStampWord(lane));
 GroupMemoryBarrierWithGroupSync();
 uint tick=env[49].z;
 float2 oldHero=asfloat(uint2(priorWord(4u),priorWord(5u)));
 if(!lane){
  uint depart=priorWord(895u);
  uint header=priorWord(82u),count=header&2047u,first=priorWord(83u);
  // Validate the producer and the data itself. View size and local
  // light-list flags can change without changing the navigation area.
  if(cowHeader(header)&&count<=1024u&&count==priorWord(0u)&&
     (priorWord(0u)>368u||count<=368u)&&priorWord(87u)==tick-1u&&
     priorWord(111u)==0x4d570402u&&priorWord(3u)==session()&&
     priorWord(1u)<=32u&&cowStorageFits(oldHero)&&priorWord(85u)==
     cowSeal(tick-1u,priorWord(6u),asuint(oldHero),first,count,priorWord(84u)^depart)){
   COW_DOTS=count;
   COW_PREVIOUS=count+((priorWord(1u)<32u && priorWord(47u)!=0u)?32u:priorWord(1u));
   if(any(abs(player-oldHero)>=12.f)){
    uint2 origin=uint2(round(max(oldHero-cowBase,0.f)*16.f));
    COW_DEPART=0x70000000u|origin.x|(origin.y<<14u);
   }else if((depart>>28u)>1u)COW_DEPART=depart-0x10000000u;
  }
 }
 GroupMemoryBarrierWithGroupSync();
 if(!COW_PREVIOUS)return;
 // Only bovines can refresh an occupied cow room. Neither a different
 // monster nor a displaced, clipped lamp can clear it.
 [loop]for(uint j=lane;j<n;j+=128u){
  uint tag=unitTag(j);
  if(!cowType(tag))continue;
  float2 here=worldXZ(lights[unitOffset(j)].xyz);
  float2 p=here-cowBase;
  if(all(p>=0.f)&&all(p<800.f)&&all(abs(screenDelta(here-player))<=float2(428,252))){
   uint cell=cowCell(p);
   InterlockedOr(COW_OCC(cell>>5u),1u<<(cell&31u));
  }
 }
 GroupMemoryBarrierWithGroupSync();
 uint h=lane<8u?cowHash(COW_STAMP(lane&7u),1024u+lane):0u;
 [loop]for(uint i=lane;i<COW_PREVIOUS;i+=128u){
  uint e,state=0u;
  if(i<COW_DOTS){
   e=priorWord(i>=368u&&(priorWord(82u)&cowMapIndex)?896u+i-368u:376u+i);
   h^=cowHash(e,i);
  }else{
   uint s=i-COW_DOTS;
   uint pos=priorWord(16u+s),info=priorWord(48u+s);
   if(s<priorWord(1u)){
    e=cowSpecial(pos,(info>>14u)&127u);
    if(e)h^=cowHash(e,1032u+s);
   }else{
    state=info&65535u;
    e=((pos>>28)==4u && (state&63u) && (info>>16u)==(parkedSeal(pos,state,tick-1u)>>16u))?pos:0u;
   }
  }
  arena[i<544u?3456u+i:512u+(i-544u)]=cowCandidate(e,oldHero-cowBase,player-cowBase,n,i>=COW_DOTS,i-COW_DOTS,state);
 }
 InterlockedXor(COW_DIGEST,h);
 // The caller fences before retiring the spatial hash.
}
void cowAppend(uint lane,float2 player){
 // All live slots, including special overflow, are allocated first.
 // Keep the 369+ layout transition entirely under live-dot control.
 uint limit=CACHE_WIDE?1024u:(nreg<=368u?368u:512u);
 if(!COW_PREVIOUS||nreg>=limit||COW_DIGEST!=priorWord(84u))return;
 uint room=limit-nreg;
 // A ninth observation must not erase the first herd. Coalesce two
 // existing batches under the earlier timestamp, never the later one.
 // The fresh group always gets its own timestamp for the scene-age test.
 if(!lane && (COW_BATCHES&256u)){
  uint free=(~COW_BATCHES)&255u;
  uint next=0u;
  if(free)next=firstbitlow(free);
  else{
   uint oldest=0u,second=0u,keep=0u;
   [loop]for(uint k=0u;k<8u;k++){
    uint age=env[49].z-COW_STAMP(k);
    if(age>oldest){second=oldest;next=keep;oldest=age;keep=k;}
    else if(age>second){second=age;next=k;}
   }
   COW_MERGE=1u+keep;
  }
  COW_NEXT=next;
  COW_STAMP(next)=env[49].z-1u;
 }
 GroupMemoryBarrierWithGroupSync();
 [loop]for(uint i=lane;i<COW_PREVIOUS;i+=128u){
  uint e=arena[i<544u?3456u+i:512u+(i-544u)];
  if(!e)continue;
  bool old=(e>>31u)!=0u;
  if(old&&COW_MERGE&&((e>>28u)&7u)==COW_NEXT)
   e=(e&0x8fffffffu)|((COW_MERGE-1u)<<28u);
  if(!old)e=(e&0x0fffffffu)|(COW_NEXT<<28u)|0x80000000u;
  uint slot;InterlockedAdd(COW_COUNT,1u,slot);
  if(slot>=room)continue;
  uint dest=nreg+slot;
  arena[dest<512u?4576u+dest:1024u+dest-512u]=e;
  uint2 v=cowCoverage(e,player);
  coverDot(.25f*float2(v)-float2(448,256));
  InterlockedAdd(TILE_HEAD((v.y>>7u)*28u+(v.x>>7u)),1u);
 }
 GroupMemoryBarrierWithGroupSync();
 if(!lane){
  uint kept=min(room,COW_COUNT);
  if(kept){
   nreg+=kept;
   COW_TOTAL=nreg;
  }
 }
 GroupMemoryBarrierWithGroupSync();
}
void cowCommit(float2 player){
 uint count=max(nreg,COW_TOTAL);
 if(count>1024u||(!COW_TOTAL&&!COW_HERE))return;
 RESULT(144+82)=cowPacket|count|(COW_TOTAL?cowMapIndex:0u);
 uint h=RESULT(144+84);
 [loop]for(uint k=0u;k<8u;k++){
  uint stamp=COW_TOTAL?COW_STAMP(k):env[49].z;
  RESULT(144+cowStampWord(k))=stamp;
  h^=cowHash(stamp,1024u+k);
 }
 RESULT(144+84)=h;
 if(!COW_HERE&&!COW_TOTAL)COW_DEPART=0u;
 RESULT(144+895)=COW_DEPART;
 RESULT(144+85)=cowSeal(env[49].z,env[2].w,asuint(player),RESULT(144+83),count,h^COW_DEPART);
}

// Commit only after verifying the original packet and allocating live slots.
void commitParked(uint live){
 if(!COW_PREVIOUS||COW_DIGEST!=priorWord(84u))return;
 uint tail=32u;
 [loop]for(uint i=0;i<32u&&tail>live;i++){
  uint2 w=parkedCow[i];
  if(!w.x)continue;
  --tail;
  RESULT(160u+tail)=w.x;
  RESULT(192u+tail)=w.y|parkedSeal(w.x,w.y,env[49].z);
  COW_HERE=1u;
 }
}

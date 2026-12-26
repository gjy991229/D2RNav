// Positions, actor tags and quality must be observed now.
// In particular, a random RGB specular unit and an encoded tag 0 remain distinct.
#ifndef M_PACKET_VERSION
// The original Full renderer still stores a static mask in each live dot.
#define M_PACKET_VERSION 0x4d570402u
#endif
#ifdef MONSTER_GRID
static const uint sourceFlag=16u;
#else
static const uint sourceFlag=0u;
#endif
uint vfx(){return 10u*uint(env[85].w!=0u)+uint(env[86].w!=0u);}
uint session(){return 0x464e4900u|sourceFlag;}
uint viewSize(){
 uint2 size=uint2(round(rcp(max(cam[1].zw,1.e-6f))));
 return min(size.x,65535u)|(min(size.y,65535u)<<16u);
}
uint priorWord(uint i){
 return MONSTER_PRIOR(i);
}
// Only the producer uses the high 11 meta bits. The UI reads tag and
// affixes from the low 21 bits. Use a separate key for unknown colours:
// no invented class, no association between encoded tag 0 and a random hue.
uint colourKey(uint j,uint k){
 if(!(arena[j]&0x200000u))return 0u;
 float3 c=lights[k+1u].xyz;
 uint3 q=uint3(round(saturate(c/max(max(c.x,c.y),max(c.z,1e-6f)))*7.f));
 return 1u+q.x+8u*q.y+64u*q.z;
}
bool singleAura(uint mask){return countbits(mask&7u)==1u;}
uint carryState(uint raw){return cells[256u+((raw>>22u)&63u)];}
// The sealed position includes the selected name in bits 24..26.
uint seal(uint pos,uint meta,uint flags,uint2 hero,uint frame,uint time){
 uint h=pos^(meta*0x9e3779b9u)^(flags*0x85ebca6bu)^hero.x^(hero.y*31u)^frame^(time*0x27d4eb2du)^session();
 h^=h>>16u;h^=h>>8u;
 return flags|((h&255u)<<8u);
}
uint uniqueRoot(float2 last,uint tag,uint n,bool weak){
 float2 cc=last/5.25f;
 int2 base=int2(floor(cc)),step=int2(frac(cc.x)<.5?-1:1,frac(cc.y)<.5?-1:1);
 uint result=NIL;
 [loop]for(uint i=0;i<4u;i++){
  uint j=arena[4096u+bucket(base+step*int2(i&1,i>>1))];
  [loop]while(j<n){
   uint link=arena[2048u+j];
   // Any nearby quality lamp with the same tag or an unknown identity blocks transfer.
   if((link&eliteBit)&&(weak||unitTag(j)==tag||(arena[j]&0x200000u))){
    float2 d=worldXZ(lights[link>>16].xyz)-last;
    if(dot(d,d)<=2.25f){
     if(result!=NIL||(link&0x4000u)||weak!=((arena[j]&0x200000u)!=0u))return NIL;
     if(weak&&dot(d,d)>.25f)return NIL;
     result=j;
    }
   }
   j=link&4095u;
  }
 }
 return result;
}
void restoreAffixes(uint lane,uint n,float2 player){
 // Reuse cells after the last signal is read. One carry record per old
 // special slot. The 6 unused bits of arena[root] address records 1..32.
 if(!lane)cells[511u]=0u;
 if(lane<=32u)cells[256u+lane]=0u;
 uint target=NIL,meta=0u,elapsed=0u,name=0u;
 if(lane<32u)cells[160u+lane]=0u;
 uint previous=lane<32u?priorWord(1u):0u;
 if(lane<previous&&previous<32u&&nroots<=2048u&&ncand<=1024u){
  uint frame=priorWord(87u),gap=env[49].z-frame;
  uint time=priorWord(6u);
  float now=asfloat(env[2].w),then=asfloat(time);
  uint prevFlags=priorWord(80u);
  if(gap==1u&&then>0.f&&now>=then&&now<131072.f&&now-then<.125f&&
     priorWord(3u)==session()&&priorWord(111u)==M_PACKET_VERSION&&priorWord(104u)==viewSize()&&
     (prevFlags&~15u)==(sourceFlag?0x50334df0u:0x50334d60u)&&
     priorWord(81u)<=2048u&&priorWord(109u)<=1024u){
   uint ms=uint(round(now*1000.f))-uint(round(then*1000.f));
   uint2 hero=uint2(priorWord(4u),priorWord(5u));
   uint uv=priorWord(16u+lane)&0x0fffffffu;
   name=(uv>>24u)&7u;
   meta=priorWord(48u+lane);
   uint record=(priorWord(88u+(lane>>1u))>>((lane&1u)*16u))&65535u;
   uint flags=record&255u;
   // On a quantized/stalled clock the two channels must both be live.
   // A zero time step can never refresh a borrowed value.
   elapsed=ms>0u?(flags&127u)+ms-1u:127u;
   float2 xy=.25f*float2(uv&4095u,(uv>>12)&4095u)-float2(448,256);
   float2 last=asfloat(hero)+float2(xy.y+.5f*xy.x,xy.y-.5f*xy.x)/1.6f;
   cells[160u+lane]=meta;
   cells[192u+lane]=asuint(last.x);
   cells[224u+lane]=asuint(last.y);
   if((flags&127u)&&(priorWord(112u+lane)>>30u)==3u&&
      record==seal(uv,meta,flags,hero,frame,time)&&all(abs(asfloat(hero)-player)<=16.f)){
    uint colour=(meta>>21u)&1023u;
    target=uniqueRoot(last,(meta>>14u)&127u,n,colour!=0u);
    if(target!=NIL){
     if(colourKey(target,unitOffset(target))!=colour||
        ((arena[target]>>23u)&128u)!=(flags&128u))target=NIL;
    }
   }
  }
 }
 if(lane<32u)cells[lane]=target;
 GroupMemoryBarrierWithGroupSync();
 if(target==NIL)return;
 float2 current=worldXZ(lights[unitOffset(target)].xyz);
 // Only previously published slots can compete for this target.
 [loop]for(uint i=0;i<previous;i++){
  if(i==lane)continue;
  if(cells[i]==target)return;
  uint other=cells[160u+i];
  if((other&eliteBit)&&(!(((meta^other)>>14u)&127u)||((meta|other)&0x7fe00000u))){
   float2 d=current-asfloat(uint2(cells[192u+i],cells[224u+i]));
   if(dot(d,d)<=2.25f)return;
  }
 }
 uint raw=arena[target],seen=(raw>>28u)&3u;
 bool collision=(raw&0x80000000u)!=0u;
 bool weak=(meta&0x7fe00000u)!=0u;
 bool stable=(meta>>31u)!=0u;
 if(!(raw&eliteBit)||(collision&&!(raw&0x08000000u)))return;
 if((seen&1u)&&((raw^meta)&63u))return;
 // Loss of ownership is negative evidence. Never promote a previously
 // unowned monster from an incoming aura bit alone.
 if((seen&2u)&&(meta&4096u)&&!(raw&4096u))return;
 // A competing B can bridge a transition only when the immutable bits agree.
 // Never use the bitwise union of competing immunities as a new observation.
 if(collision&&((raw^meta)&4096u))return;
 if(seen!=3u&&(weak||elapsed>(stable?120u:56u)))return;
 bool complete=seen==3u&&!collision;
 bool confirmed=stable||(!weak&&complete&&((meta^raw)&4096u)==0u);
 // Independent decisions: remember one owner name, accept current immunity
 // on the first clean pair, and time missing data from the last real pair.
 uint immune=(complete?raw:meta)&4032u;
 uint keep=(!complete||singleAura(name))?(name|8u):0u;
 uint age=complete?0u:min(elapsed,126u);
 cells[257u+lane]=keep|(age<<6u)|(uint(confirmed)<<19u);
 arena[target]=(raw&0x403fe000u)|(meta&4159u)|immune|(3u<<28u)|((lane+1u)<<22u);
}
// A normal-radius entry carries no quality identity. Keep a small list of
// *candidates* outside the render records. Only an isolated encoded root
// with live co-located channels on every frame may finish qualification.
void qualifyPair(uint j,uint k,float2 xy,float2 player){
 uint raw=arena[j];
 uint ordinary=raw&0x403fc000u;
 arena[j]=ordinary;
 if((raw>>28u&3u)!=3u||(raw&0x80000000u))return;
 uint tag=(lightKind(lights[k+1u],k)&255u)-1u;
 if(tag>=ACTORS)return;
 uint slot;InterlockedAdd(cells[511u],1u,slot);
 if(slot>=16u)return;
 uint name=(ACCESSORY(j>>3u)>>((j&7u)*4u))&7u;
 uint signature=(raw&0x1fffffu)|((raw&4096u)?(name<<21u):0u)|((raw>>6u)&0x1000000u);
 uint age=0u;
 uint lastHeader=priorWord(263u);
 uint count=lastHeader&31u;
 [branch]if((lastHeader&~31u)==0x50355000u&&count>0u&&count<=16u&&
     priorWord(0u)<=368u&&priorWord(2u)==0x505216u&&priorWord(3u)==session()&&
     priorWord(87u)==env[49].z-1u&&priorWord(111u)==M_PACKET_VERSION&&priorWord(104u)==viewSize()){
   float then=asfloat(priorWord(6u)),now=asfloat(env[2].w);
   uint dt=uint(round(now*1000.f))-uint(round(then*1000.f));
   float2 hero=asfloat(uint2(priorWord(4u),priorWord(5u)));
   if(then>0.f&&now>then&&dt>0u&&dt<125u&&all(abs(hero-player)<=16.f)){
     uint hits=0u,first=0u;
     [loop]for(uint t=0u;t<count;t++){
       uint before=priorWord(857u+t*2u);
       if(((signature^before)&0x011ff03fu)!=0u)continue;
       uint pos=priorWord(856u+t*2u);
       float2 d=.25f*float2(pos&4095u,(pos>>12u)&4095u)-float2(448,256);
       float2 gap=hero+float2(d.y+.5f*d.x,d.y-.5f*d.x)/1.6f-worldXZ(lights[k].xyz);
       if(dot(gap,gap)>2.25f||!all(isfinite(gap)))continue;
       hits++;first=before;age=min(80u,(pos>>24u)+dt);
     }
     if(hits!=1u)age=0u;
     else if(singleAura(first>>21u))
       signature=(signature&~0x00e00000u)|(first&0x00e00000u);
   }
 }
 uint2 uv=uint2(round((xy+float2(448,256))*4.));
 cells[512u+2u*slot]=uv.x|(uv.y<<12u)|(age<<24u);
 cells[513u+2u*slot]=signature;
 if(age<80u)return;
 // Keep the current payload even when an older name is still authoritative.
 cells[289u+slot]=0x800008u|((signature>>21u)&7u);
 arena[j]=ordinary|(signature&16383u)|(3u<<28u)|((33u+slot)<<22u);
}
void saveAffixes(uint slot,uint2 uv,float2 player){
 uint meta=profiles[slot],j=meta>>21u,raw=arena[j];
 uint seen=(raw>>28u)&3u;
 uint state=carryState(raw);
 uint colour=colourKey(j,picks[slot]>>16u);
 meta=(meta&0x1fffffu)|(colour<<21u)|((state&0x80000u)<<12u);
 RESULT(192u+slot)=meta;
 if((state&0x800000u)||seen!=3u||(raw&0x80000000u)||ncand>1024u||nroots>2048u)return;
 uint flags=(((state>>6u)&127u)+1u)|((raw>>23u)&128u);
 uint pos=uv.x|(uv.y<<12)|(TITLE_NAMES(slot)<<24);
 uint record=seal(pos,meta,flags,asuint(player),env[49].z,env[2].w);
 InterlockedOr(RESULT(232u+(slot>>1u)),record<<((slot&1u)*16u));
}

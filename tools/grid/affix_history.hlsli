// The current root, elite evidence and position always come from this dispatch.
// Reuse reserved words of the previous MAP_OVERLAY UI packet. No additional
// grid voxels, light scans or persistent actor IDs are needed.
static const uint historyMarker=0x4e574831u;
uint priorWord(uint i){return readWord(3u*i);}
uint historyCheck(uint uv,uint meta,uint age,uint2 hero,uint frame){
 uint h=uv^(meta*0x9e3779b9u)^(age*0x85ebca6bu)^hero.x^(hero.y*31u)^frame;
 h^=h>>16;h^=h>>8;
 return (h&255u)<<8;
}

// The two upper bits of the packed tile head say which payloads arrived.
// Keep their presence distinct from their value (zero is valid). Ages occupy
// scratch bits 14..21, unused by the integrated path's single merged list.
void saveAffix(uint slot,uint2 uv,uint meta,uint span,float3 player){
 uint j=meta>>21,raw=arena[j];
 if(((raw>>28)&3u)!=3u)return;
 uint age=(raw>>14)&255u;
 uint pos=uv.x|(uv.y<<12)|(span<<24);
 uint record=age|historyCheck(pos,meta,age,asuint(worldXZ(player)),env[49].z);
 InterlockedOr(RESULT(232u+(slot>>1)),record<<((slot&1u)*16u));
}

// Search the same live-root hash used by both signals. Two nearby roots of
// the same kind make identity ambiguous even if just one appears elite.
uint uniqueRoot(float2 previous,uint tag,uint n){
 float2 cell=previous/5.25f;
 int2 base=int2(floor(cell)),step=int2(frac(cell.x)<.5?-1:1,frac(cell.y)<.5?-1:1);
 uint target=NIL;
 [loop]for(uint i=0;i<4;i++){
  uint j=arena[4096u+bucket(base+step*int2(i&1,i>>1))];
  [loop]while(j<n){
   uint link=arena[2048u+j];
   if((link>>12)==tag){
    float2 d=worldXZ(lights[lightOffset(j)].xyz)-previous;
    if(dot(d,d)<=2.25f){
     if(target!=NIL)return NIL;
     target=j;
    }
   }
   j=link&4095u;
  }
 }
 return target;
}

void restoreAffixes(uint lane,uint n,float3 player){
 uint target=NIL,meta=0,uv=0,age=0,dt=0;
 if(lane<32u&&lane<priorWord(1u)){
  uint frame=priorWord(87u);
  dt=env[49].z-frame;
  if(dt>=1u&&dt<=3u&&priorWord(3u)==historyMarker&&priorWord(111u)==0x4d570402u&&
     (priorWord(112u+lane)>>30)==3u){
   uint2 hero=uint2(priorWord(4u),priorWord(5u));
   uv=priorWord(16u+lane)&0x0fffffffu;
   meta=priorWord(48u+lane);
   uint record=(priorWord(88u+(lane>>1u))>>((lane&1u)*16u))&65535u;
   age=record&255u;
   if(record==(age|historyCheck(uv,meta,age,hero,frame))&&
      all(abs(asfloat(hero)-worldXZ(player))<=16.f)){
    float2 xy=.25f*float2(uv&4095u,(uv>>12)&4095u)-float2(448,256);
    // Inverse of screenDelta. The old marker is only an association hint.
    float2 delta=float2(xy.y+.5f*xy.x,xy.y-.5f*xy.x)/1.6f;
    target=uniqueRoot(asfloat(hero)+delta,(meta>>14)&127u,n);
   }
  }
 }
 // Signal matching has finished. Reject two previous tracks converging on
 // one current recipient. Do not use light-list ordering as an actor ID.
 if(lane<32u)cells[lane]=target;
 GroupMemoryBarrierWithGroupSync();
 if(target==NIL)return;
 [loop]for(uint i=0;i<32u;i++)if(i!=lane&&cells[i]==target)return;
 uint raw=arena[target],seen=(raw>>28)&3u;
 if(!(raw&8192u))return;
 // An observed change to a fixed modifier invalidates identity. Immunities
 // may legitimately change. A fresh pair always takes precedence.
 if((seen&1u)&&((raw^meta)&63u))return;
 uint elapsed=0;
 if(seen!=3u){
  elapsed=(age&15u)+dt;
  if(elapsed>(seen?8u:3u))return;
  if(!(seen&1u))raw|=meta&63u;
  if(!(seen&2u))raw|=meta&8128u;
  raw|=3u<<28;
 }
 // Aura presence is part of the immunity channel. Its named overlay may
 // also arrive intermittently. Never restore a removed or ambiguous aura.
 uint shift=(target&7u)*4u,prior=(uv>>24)&7u;
 uint current;
 InterlockedOr(accessory[target>>3u],0u,current);
 if((raw&meta&4096u)&&countbits(prior)==1u&&!((current>>shift)&7u)){
  uint auraAge=(age>>4)+dt;
  if(auraAge<=8u){
   InterlockedOr(accessory[target>>3u],prior<<shift);
   elapsed|=auraAge<<4;
  }
 }
 arena[target]=raw|(elapsed<<14);
}

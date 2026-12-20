// Classify each signal once using the original spatial hash. During this
// phase arena[root].bits[0..10] are free, and cells are no longer needed
// in acquisition order. Store 1-based links, including entry 1024.
void assignSignals(uint lane,uint n){
 if(ncand>1024u||nroots>2048u||ncand==0u)return;
 [loop]for(uint ix=lane;ix<ncand;ix+=128u){
  uint rec=cells[ix],id=rec>>16u,k=rec&65535u;
  bool aura=id<224u;
  uint best=nearestUnit(k,n,aura);
  if(best==NIL)continue;
  uint j=best&2047u;
  if(aura){
   InterlockedOr(accessory[j>>3u],(1u<<(id-84u))<<((j&7u)*4u));
   continue;
  }
  // An ordinary-radius candidate also needs BOTH observations and
  // consecutive support, checked after resolving the list below.
  if(!(arena[2048u+j]&eliteBit)&&(best>>16)>1024u)continue;
  uint base,old;
  InterlockedOr(arena[j],0u,base);
  InterlockedExchange(arena[j],(base&~2047u)|(ix+1u),old);
  cells[ix]=k|((old&2047u)<<16u);
 }
 GroupMemoryBarrierWithGroupSync();
 [loop]for(uint j=lane;j<n;j+=128u){
  uint base=arena[j],head=base&2047u;
  if(!head)continue;
  float3 root=lights[unitOffset(j)].xyz;
  uint best=NIL;
  // Resolve independently of atomic arrival order. The anchor may be as
  // far as 2.5 units from the root. Only other signals near it may join.
  [loop]for(uint p=head;p!=0u;){
   uint rec=cells[p-1u],k=rec&65535u;
   float2 d=planar(lights[k].xyz-root);
   best=min(best,(uint(round(dot(d,d)*4096.f))<<16u)|k);
   p=rec>>16u;
  }
  uint anchor=best&65535u;
  bool ordinary=(base&eliteBit)==0u;
  uint value=base&~2047u,errors=0u;
  [loop]for(uint q=head;q!=0u;){
   uint item=cells[q-1u],k=item&65535u;
   q=item>>16u;
   if(k!=anchor){
    float2 delta=round(planar(lights[k].xyz-lights[anchor].xyz)*1024.f)/1024.f;
    if(dot(delta,delta)>(ordinary?.015625f:.25f))continue;
   }
   uint code=uint(lamp(k).w-323.625f);
   uint raw=decoded(code+160u);
   uint flag=(raw&49152u)<<14;
   if(value&flag)errors|=(value^raw)&(code<64u?63u:8128u);
   value|=(raw&16383u)|flag;
  }
  // Keep immunity-only disagreements distinct from a different owner
  // or fixed affix. Bit 27 is temporary and only meaningful with bit 31.
  if(errors)value|=(errors&4159u)?0x80000000u:0x88000000u;
  if(ordinary&&(errors!=0u||((value>>28u)&3u)!=3u))value=base&~2047u;
  arena[j]=value;
 }
}

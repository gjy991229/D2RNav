// One active group solves navigation. All groups retain the
// same x/y coverage for the native 8 x 4 light binning pass in z=0.
#ifdef WF_BIN_PACKET
// With a lock, 221/222/224 are private: either six reference tiles or
// the two fingerprints and provisional seed of a multi-frame search.
// The sealed session carries the cursor and the candidate-present bit.
groupshared uint replacement;
static const uint HAS_RESULT=65536u, FIXED_GRID=131072u, CHECK_INTERVAL=60u;
// Only meaningful with zero fingerprints and no running search. The upper
// two bits must stay clear so this cannot describe a valid reference key.
static const uint FIXED_RETRY=0x027019b0u;
static const uint CHECK_SAMPLE=1u, CHECK_FULL=2u, CHECK_ATTEMPT=3u;
// After native binning, cells[0..960] are the exact room grid. Six masks
// in the unused tail collect reference tiles during the existing scene scan.
static const uint SAMPLE_BASE=961u;
uint referenceKey(){
 return (packet[5]>>30)|((packet[6]>>30)<<2)|((packet[8]>>30)<<4);
}
uint referenceTile(uint3 samples,uint i){
 return (samples[i>>1]>>(15u*(i&1u)))&32767u;
}
bool differentTile(uint item,uint mask){
 // Zero or multiple values for a cell cannot contradict the reference.
 return item&&mask&&(mask&(mask-1u))==0u&&mask!=(1u<<((item>>10)-1u));
}
void probeTile(uint key,uint2 tile,uint value){
 // The exact anchor isn't known until all lanes finish scanning. Use the
 // last camp or nominal town origin only to request precise realignment.
 uint2 origin=key<=40u?unpackKey(camps[min(key-1u,39u)]):
   key==44u?uint2(1030,1040):key==45u?uint2(1023,1033):
   key==46u?uint2(1009,1008):uint2(1019,1004);
 int2 d=int2(tile)-int2(origin);
 if(any(abs(d)>15))return;
 uint pos=uint((d.y+15)*31+d.x+15);
 uint3 samples=uint3(packet[5],packet[6],packet[8]);
 [unroll]for(uint i=0;i<6;i++){
   if((referenceTile(samples,i)&1023u)==pos)
      InterlockedOr(cells[SAMPLE_BASE+i],1u<<value);
 }
}
bool probeConflict(uint key){
 if(face<4u){
   if(key>40u||camps[min(key-1u,39u)]!=anchor)return true;
 }else if(key!=40u+face)return true;
 uint3 samples=uint3(packet[5],packet[6],packet[8]);
 [unroll]for(uint i=0;i<6;i++)
    if(differentTile(referenceTile(samples,i),cells[SAMPLE_BASE+i]))return true;
 return false;
}
bool inObservedTown(){
 // Use this frame's marker and player, never the prior seed or area.
 // The anchor's 160-unit light radius extends past the gates.
 int2 player=int2(round(cameraPlayer(cam[12].xyz,cam[11].xyz)));
 if(face<4u){
   int2 offset=face==0?int2(130,35):face==1?int2(150,65):
               face==2?int2(130,120):int2(60,90);
   return inside(player,int2(unpackKey(anchor))*5-offset,int2(280,200));
 }
 int2 size=face==4?int2(280,280):face==5?int2(320,240):
           face==6?int2(160,120):int2(200,200);
 return inside(player,int2(5000,5000),size);
}
void checkTown(uint key){
 if(!inObservedTown()){stage=0;return;}
 if(needSeed||!key)return;
 // Missing lights defer to the periodic check. For Kurast fewer than
 // fifteen markers cannot pass the evidence budget even without duplicates.
 if(face==5u&&observed<15u)return;
 if(countbits(sceneActs&ACT_BITS)<=1&&probeConflict(key))needSeed=CHECK_SAMPLE;
}
uint townKey(){
 // 40 camp locations and the other four towns fit in six bits.
 if(face>=4)return 40u+face;
 [loop]for(uint i=0;i<40;i++)if(camps[i]==anchor)return i+1;
 return 0;
}
// Save three observed cells per room. The high two bits of each word
// identify the layout. A disappearing light is not a contradictory tile.
void rememberTown(uint views){
 // Sample the alignment that actually matched. With several possible
 // alignments wait for the next scheduled check instead of guessing one.
 if(countbits(views)!=1){packet[5]=0;packet[6]=0;packet[8]=0;return;}
 uint view=firstbitlow(views);
 int shift=((view&1)?alternate.x:0)+((view&2)?31*alternate.y:0);
 uint key=townKey();
 uint3 samples=uint3(key,key>>2,key>>4)<<30;
 [loop]for(uint room=0;room<2;room++){
    uint n=room?guardSize(face):ruleAt(3),count=0;
    [loop]for(uint i=0;i<n&&count<3u;i++){
       uint tag=room?getguardWords(i):getroomWords(i);
       uint pos=uint(int(tag&1023u)+shift),v=cells[pos];
       if(v){
          uint slot=room*3+count++;
          samples[slot>>1]|=(pos|(v<<10))<<(15u*(slot&1u));
       }
    }
 }
 packet[5]=samples.x;packet[6]=samples.y;packet[8]=samples.z;
}
bool sampleMatches(){
 uint3 samples=uint3(packet[5],packet[6],packet[8]);
 uint key=referenceKey();
 if(!key)return false;
 if(face<4){
    if(key>40||camps[min(key-1,39u)]!=anchor)return false;
 }else if(key!=40u+face)return false;
 uint compared=0;
 [unroll]for(uint i=0;i<6;i++){
    uint item=referenceTile(samples,i);
    uint mask=cells[min(item&1023u,960u)];
    if(item&&mask&&(mask&(mask-1))==0){
       if(differentTile(item,mask))return false;
       compared|=i<3u?1u:2u;
    }
 }
 // Missing or conflicting lights supply no evidence. A different set of
 // visible cells can still contain enough information to identify a game.
 return compared==3u;
}
void navigate(uint lane){
 uint priorWork=0;
 bool direct=false;
 uint entries;lights.GetDimensions(entries);
#else
static const bool needSeed=true;
[numthreads(8,4,WORKERS/32)]
void main(uint3 group:SV_GroupID,uint lane:SV_GroupIndex){
 if(any(group))return;
 uint nd,sz,nc,nb,entries;
 depthBounds.GetDimensions(nd,sz);counts.GetDimensions(nc,sz);bins.GetDimensions(nb,sz);lights.GetDimensions(entries);
 if(!nd||min(nc,nb)<4)return;
 AllMemoryBarrierWithGroupSync();
 if(used(counts[0])>WF_LIMIT)return;
#endif
 uint total=layout[2].y+layout[3].x;
 if(lane==0){
#ifdef WF_BIN_PACKET
  priorWork=replacement;
  replacement=0;
#endif
#ifndef WF_BIN_PACKET
  // The private BIN record is always finalized by publish(). On a cold
  // frame lane 20 may still be clearing its status word at this point.
  WF_WORD(WF_STATUS)=0;
#endif
  mapStep=1;
  landmarkIndex=0xffffffffu;stage=0;nowAct=0;face=4;stHash=0;
  gridFromTown=0;nearestRank=0xffffffffu;gridHash=0;ready=0;alternate=0;phase=0;
  found=0;failed=0;chosen=0xffffffff;maximum=0;evidenceHash=0;resumeAt=0;moreWork=0;anchor=0;
  matching=0;
  observed=0;floors=0;firstFloor=0xffffffffu;ranked=0;fullViews=0;useGuard=0;
  actIndex=0xffffffffu;actorIndex=0xffffffffu;
  siteIndex=0xffffffffu;sceneActs=0;
 }
 // Only the first 128 words hold the 4096 occupancy bits.
 if(lane<128u)WORK_AT(lane).x=0;
#ifdef WF_BIN_PACKET
 if(lane<6u)cells[SAMPLE_BASE+lane]=0;
#endif
 GroupMemoryBarrierWithGroupSync();
#ifdef WF_BIN_PACKET
 // The barrier also completes the cold packet clear in p3ReadN. A pending
 // page stores fingerprints in these words and must never be sampled.
 uint probeKey=needSeed?0u:referenceKey();
 bool cold=WF_WORD(216)!=SEED_KEY;
 uint2 coldTiles=0;
#else
 const uint probeKey=0u;
#endif
 LOOP for(uint i=lane;i<total&&i<65536;i+=WORKERS){
   uint k=lightOffset(i);if(k+1>=entries)break;
   float r=lights[k+1].w;
   if(r>=288.625&&r<=299.625&&frac(r)==.625){
    uint2 tile=uint2(round((worldXZ(lights[k].xyz)-5)*.1));
#ifdef WF_BIN_PACKET
    if(probeKey&&probeKey<=40u)probeTile(probeKey,tile,uint(r)-288u);
#endif
    uint bit=occupancy(tile);
    InterlockedOr(WORK_AT(bit>>5).x,1u<<(bit&31));
    InterlockedMin(firstFloor,pairKey(tile));
    InterlockedAdd(floors,1);
   }else if(r>=128.625&&r<=152.625&&frac(r)==.625){
    if(needSeed||probeKey)InterlockedAdd(observed,1);
#ifdef WF_BIN_PACKET
    if(cold){
      // Before choosing an IV/V origin, identify the room independently
      // of that choice. Reuse two idle sample masks on cold frames only.
      uint tile=pairKey(uint2(round(stationXZ(lights[k].xyz))));
      uint h=(tile*0x9e3779b9u)^uint(r);
      h=(h^(h>>16))*0x85ebca6bu;
      InterlockedXor(cells[SAMPLE_BASE],h);
      InterlockedAdd(cells[SAMPLE_BASE+1u],(tile^(h>>13))*(2u*h+1u));
    }else if(probeKey>=44u){
      float2 p=(stationXZ(lights[k].xyz)-5.f)*.1f;
      if(all(abs(p-round(p))<=.25f))probeTile(probeKey,uint2(round(p)),uint(r)-128u);
    }
#endif
   }else if(r==48.625||(((r>=224.625&&r<=228.625)||(r>=301.625&&r<=309.625)||r==175.625||r==176.625)&&frac(r)==.625)){
    observeAct(i,r,(r>=305.625?stationXZ(lights[k].xyz):worldXZ(lights[k].xyz))*.5);
    if(!needSeed&&!probeKey)continue;
    // This priority applies only to the town seed solver.
    uint priority=(r==175.625||r==176.625)?0:r<300?1:r<305?2:3;
    if(priority==3){
      float2 v=lights[k].xy;
      uint rank=min(65534u,uint(dot(v,v)*2));
      InterlockedMin(actIndex,0x80000000u|(min(rank,32766u)<<16)|i);
    }else InterlockedMin(actIndex,i+(priority<<16));
   }else if(r>=310.625&&r<=322.625&&frac(r)==.625){
    float d=sceneRange((worldXZ(lights[k].xyz)-5)*.5);
    if(d<=160){
     InterlockedOr(sceneActs,1u<<(FIX_SHIFT+(r<317?3:4)));
     InterlockedMin(landmarkIndex,(uint(d*64)<<16)|i);
    }
#ifndef NAV_DIRECT
   }else if(r==47.625){
    float2 pos=lights[k].xy;
    float dist=dot(pos,pos);
    if(dist<1024.)InterlockedMin(actorIndex,(uint(dist*63)<<16)|i);
#endif
   }
 }
 GroupMemoryBarrierWithGroupSync();
#ifdef WF_BIN_PACKET
 // A waypoint alone is not
 // town evidence, except for the IV/V fallback with room tiles below.
 // Keep cold acquisition and Act I's markerless camp scoring independent.
 if(!lane&&actIndex!=0xffffffffu&&WF_WORD(216)==SEED_KEY&&!(sceneActs&ACT_BITS)){
   if(actIndex<0x80000000u||!observed)actIndex=0xffffffffu;
 }
#endif
 if(!lane&&actIndex==0xffffffffu&&landmarkIndex!=0xffffffffu){
  float radius=lights[lightOffset(landmarkIndex&65535)+1].w;
  nowAct=radius<317?3:4;
 }
 if(!lane&&actIndex!=0xffffffffu){
   uint k=lightOffset(actIndex&65535);
   float r=lights[k+1].w;
#ifdef WF_BIN_PACKET
   direct=r==48.625||(r>=175.625&&r<=228.625);
#endif
   if(r>=175.625&&r<=228.625){
    bool fixedTile=r<200;
    uint2 tile=uint2(round((worldXZ(lights[k].xyz)-5)*.1));
    if(fixedTile)tile=uint2(int2(tile)+(r==175.625?int2(0,0):int2(0,-1)));
    face=fixedTile?uint(r)-169:max(4u,uint(r)-221);
    anchor=pairKey(tile);nowAct=face-2;stage=1;
   }else if(r>=305.625&&r<=309.625){
    nowAct=siteAct(r,int2(stationXZ(lights[k].xyz)*.5));
   }
   else {
    nowAct=r==48.625?1:uint(r-299.625);
    if(nowAct==1){
     uint2 tile=uint2(round((worldXZ(lights[k].xyz)-5)*.1));
     face=orient(tile);
     anchor=pairKey(tile);stage=face<4?1:0;
    }else if(observed){
     // The HD town beacon has a known displacement from the room grid even if
     // the primary marker was culled. Match its location to the spawn frame.
     int2 shift=int2(-1,-1);
     uint2 tile=uint2(round((worldXZ(lights[k].xyz)+shift-5)*.1));
     anchor=pairKey(tile);face=nowAct+2;stage=1;
    }
   }
 }
 // A waypoint sometimes loads before the anchor. Relative cell coordinates
 // can still be obtained from the fixed town origin in acts IV and V.
 if(!lane&&!stage&&actIndex!=0xffffffffu&&observed&&(nowAct==4||nowAct==5)){
   float2 wp=stationXZ(lights[lightOffset(actIndex&65535)].xyz);
   if(all(wp>=9990)&&all(wp<(nowAct==4?float2(10330,10250):float2(10410,10410)))){
     gridFromTown=nowAct;
     face=nowAct+2;stage=1;
     anchor=pairKey(nowAct==4?uint2(1009,1008):uint2(1019,1004));
   }
 }
 if(!lane&&stage&&face>=6){
   bool fixedOrigin=WF_WORD(216)!=SEED_KEY&&WF_WORD(224)==(0x427019b0u^face);
#ifdef WF_BIN_PACKET
   if(cold){
     coldTiles=uint2(cells[SAMPLE_BASE]^anchor,cells[SAMPLE_BASE+1u]);
     // The fixed attempt saw different tiles. If the original view
     // returns, try its missing origin immediately, including any pages.
     if(WF_WORD(223)==SEED_REJECTED&&WF_WORD(233)==(FIXED_RETRY^face)&&
        all(coldTiles==uint2(WF_WORD(234),WF_WORD(235)))){
       fixedOrigin=true;
       WF_WORD(224)=0x427019b0u^face;
     }
   }else{
     fixedOrigin=priorWork?(priorWork&FIXED_GRID)!=0u:
       (WF_WORD(221)==0u&&WF_WORD(222)==0u&&WF_WORD(224)==(FIXED_RETRY^face));
   }
#endif
   if(fixedOrigin){
     gridFromTown=face-2;
     anchor=pairKey(face==6?uint2(1009,1008):uint2(1019,1004));
   }
 }
#ifdef WF_BIN_PACKET
 // An anchor with no tiles cannot confirm or contradict the lock.
 // Reject residual town geometry before clearing cells and rescanning lights.
 if(!lane&&stage){
   if((WF_WORD(216)==SEED_KEY&&!(face<4u?floors:observed))||
      sceneRange(float2(unpackKey(anchor))*5.f+(direct?3.f:2.5f))>160.f)stage=0;
   else checkTown(probeKey);
 }
#endif

 GroupMemoryBarrierWithGroupSync();
 // A room may spawn its special tiles before the separate anchor entity.
 // Score the known camp layouts against occupancy before inverting any seed.
 if(!stage&&floors&&nowAct<=1&&(needSeed||!(sceneActs&ACT_BITS))){
  if(lane<40){
   uint2 t=unpackKey(camps[lane]);
   if(all(abs(int2(t)-int2(unpackKey(firstFloor)))<=int2(56,40))){
    uint f=orient(t),score=0;
    LOOP for(uint j=campOffsets[f];j<campOffsets[f+1];j++){
     uint pos=campPositions[j];
     uint bit=occupancy(t+uint2(pos%31,pos/31)-15);
     score+=(WORK_AT(bit>>5).x>>(bit&31))&1;
    }
    if(score)InterlockedMax(ranked,(score<<8)|lane);
   }
  }
  GroupMemoryBarrierWithGroupSync();
  if(!lane&&ranked){
   anchor=camps[ranked&255];face=orient(unpackKey(anchor));stage=1;nowAct=1;
#ifdef WF_BIN_PACKET
   if(sceneRange(float2(unpackKey(anchor))*5.f+2.5f)>160.f)stage=0;
   else checkTown(probeKey);
#endif
  }
  GroupMemoryBarrierWithGroupSync();
 }
 // Camp scoring also locates Act I without a direct marker.
 if(needSeed&&stage){
  LOOP for(uint i=lane;i<961;i+=WORKERS)cells[i]=0;
  if(face>=4){
   LOOP for(uint i=lane;i<total&&i<65536;i+=WORKERS){
    uint k=lightOffset(i);if(k+1>=entries)break;
    float r=lights[k+1].w;
    if(r<128.625||r>152.625||frac(r)!=.625)continue;
    float2 d=rankDelta(k);
    if(all(abs(d)<=15.5))InterlockedMin(nearestRank,(uint(dot(d,d)*128)<<16)|i);
   }
   GroupMemoryBarrierWithGroupSync();
   if(!lane&&nearestRank!=0xffffffffu){
    // A fused projection can move a half-cell tie to the opposite side.
    // Preserve the rounding and the cache key used before the map rewrite.
    precise float2 delta=rankDelta(lightOffset(nearestRank&65535));
    precise float2 residual=delta-round(delta);
    phase=residual;
    // Near half a tile either neighbour can be the correct integer origin.
    precise int2 direction=int2(abs(phase.x)>.30?(phase.x>0?-1:1):0,abs(phase.y)>.30?(phase.y>0?-1:1):0);
    alternate=direction;
   }
  }
  GroupMemoryBarrierWithGroupSync();
  LOOP for(uint i=lane;i<total&&i<65536;i+=WORKERS){
    uint k=lightOffset(i);if(k+1>=entries)break;
    float val=lights[k+1].w-(face<4?288.625:128.625);
    if(val<0||val>(face<4?11:24)||val!=floor(val))continue;
    float2 p;
    if(face<4)p=(worldXZ(lights[k].xyz)-5)*.1-float2(unpackKey(anchor));
    else p=rankDelta(k)-phase;
    int2 c=int2(round(p));
    if(any(abs(c)>15)||any(abs(p-c)>(face<4?.25:.32)))continue;
    uint slot=31*(c.y+15)+c.x+15;
    InterlockedOr(cells[slot],1u<<uint(val));
  }
  GroupMemoryBarrierWithGroupSync();
#ifdef WF_BIN_PACKET
  // Only an early hint may be dismissed by realigning the six samples.
  // On the periodic check keep matching samples for a sparse view, but
  // never use them to veto a full comparison with the existing lock.
  bool consistentSamples=false;
  [branch]if(!lane&&!priorWork&&WF_WORD(216)==SEED_KEY){
    consistentSamples=sampleMatches();
    if(consistentSamples&&needSeed==CHECK_SAMPLE)stage=0;
  }
  GroupMemoryBarrierWithGroupSync();
  if(stage)
#endif
  LOOP for(uint j=lane;j<961;j+=WORKERS){
    uint mask=cells[j];
    if(mask){
      if((mask&(mask-1))!=0){
        cells[j]=0;
        // Quarantine this cell, not other independent tiles in the same town.
      }else cells[j]=firstbitlow(mask)+1;
      int2 local=int2(j%31,j/31)-15;
      int4 box=face==4?int4(-5,1,9,7):face==5?int4(2,-3,7,4):face==6?int4(8,-5,11,6):int4(-1,6,12,11);
      if(face>=4&&(any(local<box.xy-abs(alternate))||any(local>box.zw+abs(alternate))))continue;
      uint h=(j*0x9e3779b9u)^mask;
      h=(h^(h>>16))*0x85ebca6bu;h=(h^(h>>13))*0xc2b2ae35u;
      InterlockedXor(gridHash,h^(h>>16));
      // Also retain a separately mixed sum. Equal 32-bit XOR fingerprints
      // from different towns must not bypass the room checks.
      uint v=mask*0x27d4eb2du+j;
      InterlockedAdd(evidenceHash,(v^(v>>15))*(j*2+1));
    }
  }
  GroupMemoryBarrierWithGroupSync();
  if(!lane&&stage){
   uint h=(gridFromTown*0xb382127bu)^gridHash^(anchor*16777619u)^(face<<27)^uint(alternate.x*123+alternate.y*733);
   stHash=h;
   uint cached=WF_WORD(217);
   bool known=WF_WORD(216)==SEED_KEY&&WF_WORD(218)==~cached;
   bool same=WF_WORD(221)==h&&WF_WORD(222)==evidenceHash;
#ifdef WF_BIN_PACKET
   if(known){
     if(priorWork&&!same)stage=0; // Cancel the page, wait for the next check.
     if(priorWork&&same){
       resumeAt=priorWork&65535u;
       if(priorWork&HAS_RESULT){chosen=maximum=WF_WORD(224);found=1;}
     }
   }else if(same&&WF_WORD(223)==SEED_REJECTED&&env[49].z-WF_WORD(232)<CHECK_INTERVAL)stage=0;
#else
   if(same && ((known&&WF_WORD(223)==SEED_OK)||(!known&&WF_WORD(223)==SEED_REJECTED)))stage=0;
#endif
   if(stage){
    loadTownRules(face);
    // Only cold acquisition may borrow the geometry words.
    if(!known&&same&&WF_WORD(223)==SEED_BUSY&&
       WF_WORD(235)==(h^evidenceHash^WF_WORD(232)^WF_WORD(233)^WF_WORD(234))){
     resumeAt=WF_WORD(232);
     if(WF_WORD(233)){chosen=maximum=WF_WORD(234);found=1;}
    }
   }
  }
  GroupMemoryBarrierWithGroupSync();
  if(stage){
   uint view=lane/16;
   bool activeView=view<4&&(!(view&1)||alternate.x!=0)&&(!(view&2)||alternate.y!=0);
   invertOrder=false;
   if(activeView&&lane==16*view){
    gridDelta=((view&1)?alternate.x:0)+((view&2)?31*alternate.y:0);
    uint present=0,extra=0,tail=0;
    float mainSpace=1.,checkSpace=1.;
    LOOP for(uint j=0;j<ruleAt(3);j++){
     uint item=getroomWords(ruleAt(2)+j);
     if(cells[int(item&1023)+gridDelta]){
      present++;
      mainSpace*=face<4?12u:item>>18;
     }
    }
    LOOP for(uint j=0;j<guardSize(face);j++){
     uint item=getguardWords(j);
     if(cells[int(item&1023)+gridDelta]){
      extra++;if(face!=7||j>=5)tail++;checkSpace*=face<4?12u:item>>18;
     }
    }
    // Budget validation by the actual tile alphabets and number of
    // alternative room starts. Counts from different alignments cannot mix.
    uint hypotheses=guardCount(face)*(face>=6?50u:1u);
    // Pick the cheaper of the two actual inversion vectors. A hole
    // outside the vector only affects verification and costs no guesses.
    bool pivot=false;
    if(face>=5&&present<ruleAt(3)){
     uint holes=(face==5?6:face==6?9:10)-tail;
     LOOP for(uint m=0;m<modelCount(face)&&!pivot;m++){
      uint base=ruleAt(6*m+2)+ruleAt(6*m+3),missing=0;
      LOOP for(uint k=0;k<ruleAt(6*m+4);k++){
       uint refTag=getroomWords(base+k);
       if(refTag)missing+=uint(!cells[int(refTag&1023)+gridDelta]);
      }
      pivot=missing>holes;
     }
    }
    if(pivot)InterlockedOr(useGuard,1u<<view);
    float independent=pivot?mainSpace:checkSpace;
    uint checks=pivot?modelCount(face)*(face>=6?50u:1u):hypotheses;
    bool strong=independent>=16.*checks &&
                mainSpace*checkSpace>=4294967296.*hypotheses*modelCount(face);
    bool complete=present==ruleAt(3)&&extra==guardSize(face);
#ifdef WF_BIN_PACKET
    // A partial search cannot enumerate the extra schedules. Count them
    // in the evidence budget before allowing a new seed, even on cold
    // acquisition. Require 12 spare bits overall and 8 in the other room.
    // Kurast has only 12.1 spare bits even with all 15 cells.
    if(strong&&!complete){
     uint primary=modelCount(face)+edgeRange(2u*face).y;
     uint secondary=guardCount(face)+edgeRange(2u*face+1u).y;
     uint orders=face>=6?50u:1u;
     strong=independent>=256.*orders*(pivot?primary:secondary)&&
            mainSpace*checkSpace>=4294967296.*4096.*orders*primary*secondary;
    }
#endif
    if(strong){
     InterlockedOr(ready,1u<<view);
     if(complete)InterlockedOr(fullViews,1u<<view);
    }
    uint cached=WF_WORD(217);
#ifdef WF_BIN_PACKET
    bool verify=strong;
    // A partial view can corroborate an existing lock. Starting a new
    // edge search below still requires a unique full view.
    edgePass=strong;
#else
    bool verify=strong&&present==ruleAt(3)&&extra==guardSize(face);
#endif
    if(verify&&WF_WORD(216)==SEED_KEY&&WF_WORD(218)==~cached&&confirmGame(cached,face))
     InterlockedOr(matching,1u<<view);
   }
   GroupMemoryBarrierWithGroupSync();
#ifdef WF_BIN_PACKET
   edgePass=false;
#endif
   // A full room footprint resolves half-cell aliases before comparing
   // partial hypotheses that simply put whole rows outside the room.
   uint aligned=fullViews?fullViews:ready;
#ifdef WF_BIN_PACKET
   // Weak portal observations cannot invalidate a lock. A compatible
   // alignment is sufficient to keep it even when the view is ambiguous.
   bool reuse=(matching&aligned)!=0u;
#else
   bool reuse=countbits(aligned)==1&&(matching&aligned)!=0;
#endif
   if(!reuse&&aligned){
#ifdef WF_BIN_PACKET
    // Keep QR stores outside the view loops. The in-loop version failed
    // at startup on affected RTX 5060 Ti drivers even without searchCamp.
    // Both passes accumulate into the same min/max and failure flags.
    // A complete primary search always fits page zero. Later Kurast
    // pages with the same fingerprint carry the guard retry only.
    bool kurast=face==5&&countbits(fullViews)==1;
    [branch]if((aligned&~useGuard)!=0u&&!(kurast&&resumeAt)){
     loadTownQR(face,lane);
     GroupMemoryBarrierWithGroupSync();
     LOOP for(uint views=aligned&~useGuard;views;views&=views-1){
      fromGuard=false;
#include "search_view.hlsli"
     }
    }
    [branch]if((aligned&useGuard)!=0u){
     loadGuardQR(face,lane);
     GroupMemoryBarrierWithGroupSync();
     LOOP for(uint views=aligned&useGuard;views;views&=views-1){
      fromGuard=true;
#include "search_view.hlsli"
     }
    }
    // A simulator-only variant requires both complete rooms and a single
    // alignment. Never expand a partial, ambiguous or unfinished search.
    bool retry=face>=2&&countbits(fullViews)==1&&(!found||(kurast&&resumeAt))&&!failed&&!moreWork;
    GroupMemoryBarrierWithGroupSync();
    if(retry&&kurast&&resumeAt<4u&&!lane)moreWork=1u;
    [branch]if(retry&&(!kurast||resumeAt)){
     edgePass=true;
     fromGuard=face>=5;
     if(fromGuard)loadGuardQR(face,lane);
     if(face==5)loadKurastRetry(lane);
     GroupMemoryBarrierWithGroupSync();
     LOOP for(uint bank=0;bank<(face==3?2u:1u);bank++){
      if(bank)loadCampRetry(lane);
      GroupMemoryBarrierWithGroupSync();
      uint views=fullViews;
#define EDGE_RETRY
#include "search_view.hlsli"
#undef EDGE_RETRY
     }
    }
#else
    LOOP for(uint views=aligned;views;views&=views-1){
#include "search_view.hlsli"
    }
#endif
   }
#ifdef WF_BIN_PACKET
   if(!lane&&!aligned&&consistentSamples)stage=0;
#else
   if(!lane&&!aligned&&matching)stage=0;
#endif
   if(!lane&&stage){
    bool unique=found&&maximum==chosen;
    bool pending=moreWork&&!failed&&(!found||unique);
    bool commit=reuse||(!pending&&!failed&&unique);
#ifdef WF_BIN_PACKET
    // Only a real check can advance the deadline early. A page continues
    // the same job. On final failure give it a full interval before retry.
    if(!priorWork||(!commit&&!pending))needSeed=CHECK_ATTEMPT;
    if(!commit&&WF_WORD(216)==SEED_KEY){
      // Geometry, departure proofs and both routes remain live until a
      // unique replacement is ready. Never borrow geometry for a cursor.
      if(pending){
        WF_WORD(221)=stHash;WF_WORD(222)=evidenceHash;WF_WORD(224)=chosen;
        replacement=(resumeAt+1u)|(found?HAS_RESULT:0u)|(gridFromTown?FIXED_GRID:0u);
      }else{
        // A failed relative solve can be caused by just the anchor. Try
        // the fixed IV/V origin once on the next periodic check. Never
        // overwrite the candidate slot while a page is outstanding.
        WF_WORD(221)=0;WF_WORD(222)=0;
        WF_WORD(224)=face>=6&&!gridFromTown?(FIXED_RETRY^face):0u;
      }
    }else
#endif
    {
     bool changed=!reuse&&(!commit||WF_WORD(217)!=chosen||WF_WORD(216)!=SEED_KEY);
     if(changed){
        WF_WORD(237)=0;WF_WORD(220)=0;WF_WORD(233)=0;
        WF_WORD(231)=0;WF_WORD(230)=0;
#ifdef WF_BIN_PACKET
        [unroll]for(uint k=0;k<8u;k++)routeMemo[k]=0;
#endif
#ifndef WF_BIN_PACKET
        // Old shadow slots must not resurrect the previous game.
        [unroll]for(uint s=1;s<4;s++)if(used(counts[s])<=252)bins[s].words[255]=0;
#endif
     }
#ifdef WF_BIN_PACKET
     // Throttle the rejected relative grid only after both origins have
     // seen the same observation. A change leaves its fixed retry open.
     bool keepRelative=!commit&&!pending&&gridFromTown&&WF_WORD(223)==SEED_REJECTED&&
                       WF_WORD(224)==(0x427019b0u^face);
     if(keepRelative&&any(coldTiles!=uint2(WF_WORD(234),WF_WORD(235))))
       WF_WORD(233)=FIXED_RETRY^face;
     if(!commit&&!pending&&face>=6&&!gridFromTown){
       WF_WORD(234)=coldTiles.x;WF_WORD(235)=coldTiles.y;
     }
     if(!keepRelative)
#endif
     {WF_WORD(221)=stHash;WF_WORD(222)=evidenceHash;}
     if(commit){
      if(!reuse){
       WF_WORD(217)=chosen;WF_WORD(218)=~chosen;WF_WORD(216)=SEED_KEY;
      }
      WF_WORD(223)=SEED_OK;
#ifdef WF_BIN_PACKET
      rememberTown(reuse?matching&aligned:aligned);
#endif
     }else{
      WF_WORD(216)=0;
      WF_WORD(223)=pending?SEED_BUSY:SEED_REJECTED;
#ifdef WF_BIN_PACKET
      if(!pending)WF_WORD(232)=env[49].z;
#endif
      if(pending){
       WF_WORD(232)=resumeAt+1;WF_WORD(233)=found;WF_WORD(234)=chosen;
       WF_WORD(235)=stHash^evidenceHash^(resumeAt+1)^found^chosen;
       stage=0;
      }
     }
    }
   }
  }
 }
#undef WF_WORD
 [branch]if(lane==0){
#ifdef WF_BIN_PACKET
  if(priorWork&&!stage&&!replacement&&packet[0]==SEED_KEY){
    packet[5]=0;packet[6]=0;packet[8]=0;
  }
#endif
  stepOnce=mapStep;
  locateAndPublish();
 }
}

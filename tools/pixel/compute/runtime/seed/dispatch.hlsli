// One active group solves navigation. All groups retain the
// same x/y coverage for the native 8 x 4 light binning pass in z=0.
#ifdef WF_BIN_PACKET
// Town anchors fit below bit 31. This bit records a verified fade, so a
// second, even thinner frame at the same camera is not a fresh bare spawn.
static const uint TOWN_FADING=0x80000000u;
// The packet reader already checked the clock and both integrity fields.
// A departure can leave a bare anchor behind, even across a long load.
bool leavingTown(uint g,uint marker,bool moved){
 // A real camp anchor has a fixed position in Act I. The two Act II
 // layouts share a position but use different marker types.
 uint previous=WF_WORD(224)&~TOWN_FADING;
 if(marker&&previous&&(marker<256u)==(previous<256u)&&previous!=marker)return false;
 uint act=WF_WORD(219),motion=WF_WORD(226);
 if(!moved&&(priorOk!=N_CONTINUOUS||act!=nowAct||!(WF_WORD(224)&TOWN_FADING)))return false;
 if(act!=nowAct&&!(sceneActs>>CLOSE_SITE_SHIFT&ACT_BITS))return false;
 return priorOk&&WF_WORD(223)==SEED_OK&&act>=1u&&act<=5u&&
        WF_WORD(220)==proof(g,act)&&WF_WORD(238)==g&&
        WF_WORD(230)==(proof(g,act)^WF_WORD(242)^motion);
}
void navigate(uint lane){
 uint marker=0;
 bool direct=false;
 uint entries;lights.GetDimensions(entries);
#else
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
#ifndef WF_BIN_PACKET
  // The private BIN record is always finalized by publish(). On a cold
  // frame lane 20 may still be clearing its status word at this point.
  WF_WORD(WF_STATUS)=0;
#endif
  mapStep=1;
  stHash=0;landmarkIndex=0xffffffffu;gridFromTown=0;nearestRank=0xffffffffu;gridHash=0;ready=0;matching=0;alternate=0;phase=0;stage=0;found=0;failed=0;chosen=0xffffffff;maximum=0;evidenceHash=0;resumeAt=0;moreWork=0;face=4;anchor=0;nowAct=0;
  observed=0;floors=0;firstFloor=0xffffffffu;ranked=0;fullViews=0;useGuard=0;
  actIndex=0xffffffffu;actorIndex=0xffffffffu;
  siteIndex=0xffffffffu;sceneActs=0;
 }
 // Only the first 128 words hold the 4096 occupancy bits.
 if(lane<128u)WORK_AT(lane).x=0;
 GroupMemoryBarrierWithGroupSync();
 LOOP for(uint i=lane;i<total&&i<65536;i+=WORKERS){
   uint k=lightOffset(i);if(k+1>=entries)break;
   float r=lights[k+1].w;
   if(r>=288.625&&r<=299.625&&frac(r)==.625){
    uint2 tile=uint2(round((worldXZ(lights[k].xyz)-5)*.1));
    uint bit=occupancy(tile);
    InterlockedOr(WORK_AT(bit>>5).x,1u<<(bit&31));
    InterlockedMin(firstFloor,pairKey(tile));
    InterlockedAdd(floors,1);
   }else if(r>=128.625&&r<=152.625&&frac(r)==.625){
    InterlockedAdd(observed,1);
   }else if(r==48.625||(((r>=224.625&&r<=228.625)||(r>=301.625&&r<=309.625)||r==175.625||r==176.625)&&frac(r)==.625)){
    observeAct(i,r,(r>=305.625?stationXZ(lights[k].xyz):worldXZ(lights[k].xyz))*.5);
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
 if(!lane&&actIndex==0xffffffffu&&landmarkIndex!=0xffffffffu){
  float radius=lights[lightOffset(landmarkIndex&65535)+1].w;
  nowAct=radius<317?3:4;
 }
 if(!lane&&actIndex!=0xffffffffu){
   uint k=lightOffset(actIndex&65535);
   float r=lights[k+1].w;
#ifdef WF_BIN_PACKET
   direct=r==48.625||(r>=175.625&&r<=228.625);
   if(r==224.625||r==225.625)marker=uint(r);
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
 if(!lane&&stage&&face>=6&&WF_WORD(224)==(0x427019b0u^face)){
   gridFromTown=face-2;
   anchor=pairKey(face==6?uint2(1009,1008):uint2(1019,1004));
 }

 GroupMemoryBarrierWithGroupSync();
 // A room may spawn its special tiles before the separate anchor entity.
 // Score the known camp layouts against occupancy before inverting any seed.
 if(!stage&&floors&&nowAct<=1){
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
  }
  GroupMemoryBarrierWithGroupSync();
 }
#ifdef WF_BIN_PACKET
 if(!lane&&!stage)WF_WORD(224)&=~TOWN_FADING;
#endif
 if(stage){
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
  if(!lane){
   uint h=(gridFromTown*0xb382127bu)^gridHash^(anchor*16777619u)^(face<<27)^uint(alternate.x*123+alternate.y*733);
   stHash=h;
   uint cached=WF_WORD(217);
   bool known=WF_WORD(216)==SEED_KEY&&WF_WORD(218)==~cached;
   bool same=WF_WORD(221)==h&&WF_WORD(222)==evidenceHash;
   if(same && ((known&&WF_WORD(223)==SEED_OK)||(!known&&WF_WORD(223)==SEED_REJECTED)))stage=0;
#ifdef WF_BIN_PACKET
   if(face<4u&&direct)marker=anchor;
   // Apply the same locality test as observeAct. A town still streaming
   // out behind a distant landing must not launch an inversion there.
   float distance=sceneRange(float2(unpackKey(anchor))*5.f+(direct?3.f:2.5f));
   if(distance>160.f){stage=0;WF_WORD(224)&=~TOWN_FADING;}
   else if(stage&&known&&leavingTown(cached,marker,distance>(direct?.75f:2.f)))stage=2;
#endif
   if(stage){
    loadTownRules(face);
    // Only invalid (unpublished) state may carry a continuation. The world
    // geometry fields are not live until the seed has been committed.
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
    if(strong){
     InterlockedOr(ready,1u<<view);
     bool complete=present==ruleAt(3)&&extra==guardSize(face);
     if(complete)InterlockedOr(fullViews,1u<<view);
    }
    // Verifying an existing seed needs no enumeration of missing tiles.
    // A partial pair can support a prior but never qualify a new seed.
    uint cached=WF_WORD(217);
#ifdef WF_BIN_PACKET
    // Require both rooms and at least 16 bits after accounting for all
    // model/start choices when checking a single pre-existing candidate.
    bool verify=strong||(present&&extra&&mainSpace*checkSpace>=65536.*hypotheses*modelCount(face));
#else
    bool verify=strong&&present==ruleAt(3)&&extra==guardSize(face);
#endif
    if(verify&&WF_WORD(216)==SEED_KEY&&WF_WORD(218)==~cached&&confirmGame(cached,face))
     InterlockedOr(matching,1u<<view);
   }
   GroupMemoryBarrierWithGroupSync();
   // A full room footprint resolves half-cell aliases before comparing
   // partial hypotheses that simply put whole rows outside the room.
   uint aligned=fullViews?fullViews:ready;
   bool reuse=countbits(aligned)==1&&(matching&aligned)!=0;
   if(!reuse&&aligned){
    // Keep observations for each alignment separate. Check uniqueness
    // over all matching views, both orders and both room schedules.
    LOOP for(uint views=aligned;views;views&=views-1){
     uint slot=firstbitlow(views);
     gridDelta=((slot&1)?alternate.x:0)+((slot&2)?31*alternate.y:0);
     fromGuard=(useGuard&(1u<<slot))!=0;
     uint models=fromGuard?guardCount(face):modelCount(face);
     uint width=WORKERS/models,extra=WORKERS%models;
     uint job=lane<extra*(width+1)?lane/(width+1):(lane-extra)/width;
     uint share=width+uint(job<extra);
     uint task=lane-job*width-min(job,extra);
#if defined(WF_BIN_PACKET) && WORKERS == 512
     // Kurast's twelve primary schedules have unequal search costs.
     // Give each a contiguous range and number its tasks from zero.
     if(face==5u&&!fromGuard){
        if(lane<32u){job=lane<16u?0u:4u;share=16u;task=lane&15u;}
        else if(lane<128u){job=lane<64u?2u:lane<96u?6u:9u;share=32u;task=lane&31u;}
        else if(lane<320u){job=lane<192u?1u:lane<256u?5u:11u;share=64u;task=lane&63u;}
        else{job=lane<368u?3u:lane<416u?7u:lane<464u?8u:10u;share=48u;task=(lane-320u)%48u;}
     }
#endif
     bool partial=!(fullViews&(1u<<slot));
     if(fromGuard)loadGuardQR(face,lane);
     else loadTownQR(face,lane);
     GroupMemoryBarrierWithGroupSync();
     LOOP for(uint pass=0;pass<2;pass++){
      invertOrder=pass!=0;
      searchCamp(job,face,share,task);
      GroupMemoryBarrierWithGroupSync();
      bool stop=pass||face<6||failed||(found&&!partial&&countbits(aligned)==1);
      // Finish reading the previous pass before another wave can change
      // found/failed or begin writing a different alignment's tables.
      GroupMemoryBarrierWithGroupSync();
      if(stop)break;
     }
    }
   }
   // Keep the confirmed fingerprint when the view is too weak to solve.
   if(!lane&&!aligned&&(stage==2u||matching))stage=0;
   if(!lane&&stage){
    bool unique=found&&maximum==chosen;
    bool pending=moreWork&&!failed&&(!found||unique);
    bool commit=reuse||(!pending&&!failed&&unique);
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
    WF_WORD(221)=stHash;WF_WORD(222)=evidenceHash;
    if(commit){
     if(!reuse){
      WF_WORD(217)=chosen;WF_WORD(218)=~chosen;WF_WORD(216)=SEED_KEY;
     }
     WF_WORD(223)=SEED_OK;
#ifdef WF_BIN_PACKET
     // Word 224 is only needed for an alternate grid while unseeded.
     WF_WORD(224)=marker|((reuse&&!fullViews)?TOWN_FADING:0u);
#endif
    }else{
     WF_WORD(216)=0;
     WF_WORD(223)=pending?SEED_BUSY:SEED_REJECTED;
     if(pending){
      WF_WORD(232)=resumeAt+1;WF_WORD(233)=found;WF_WORD(234)=chosen;
      WF_WORD(235)=stHash^evidenceHash^(resumeAt+1)^found^chosen;
      stage=0;
     }
    }
   }
  }
 }
#undef WF_WORD
 [branch]if(lane==0){
  stepOnce=mapStep;
  locateAndPublish();
 }
}

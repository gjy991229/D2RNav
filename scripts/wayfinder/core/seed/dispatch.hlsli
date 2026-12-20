// One active 8 x 4 x 4 group solves navigation. All groups retain the
// same x/y coverage for the native 8 x 4 light binning pass in z=0.
[numthreads(8,4,WORKERS/32)]
void main(uint3 group:SV_GroupID,uint lane:SV_GroupIndex){
 if(any(group))return;
 uint nd,sz,nc,nb,entries;
 depthBounds.GetDimensions(nd,sz);counts.GetDimensions(nc,sz);bins.GetDimensions(nb,sz);lights.GetDimensions(entries);
 if(!nd||min(nc,nb)<4)return;
 AllMemoryBarrierWithGroupSync();
 if(used(counts[0])>WF_LIMIT)return;
 uint total=layout[2].y+layout[3].x;
 if(lane==0){
  bins[0].words[WF_STATUS]=0;
  mapStep=1;
  stHash=0;landmarkIndex=0xffffffffu;gridFromTown=0;nearestRank=0xffffffffu;gridHash=0;ready=0;matching=0;alternate=0;phase=0;stage=0;found=0;failed=0;chosen=0xffffffff;maximum=0;bad=0;face=4;anchor=0;nowAct=0;
  observed=0;floors=0;firstFloor=0xffffffffu;ranked=0;primaryCount=0;extraCount=0;
  actIndex=0xffffffffu;actorIndex=0xffffffffu;
  siteIndex=0xffffffffu;sceneActs=0;
 }
 // 4096 occupancy bits, one word per lane.
 WORK_AT(lane).x=0;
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
 if(!lane&&!stage&&actIndex!=0xffffffffu&&observed>=12&&(nowAct==4||nowAct==5)){
   float2 wp=stationXZ(lights[lightOffset(actIndex&65535)].xyz);
   if(all(wp>=9990)&&all(wp<(nowAct==4?float2(10330,10250):float2(10410,10410)))){
     gridFromTown=nowAct;
     face=nowAct+2;stage=1;
     anchor=pairKey(nowAct==4?uint2(1009,1008):uint2(1019,1004));
   }
 }
 if(!lane&&stage&&face>=6&&bins[0].words[224]==(0x427019b0u^face)){
   gridFromTown=face-2;
   anchor=pairKey(face==6?uint2(1009,1008):uint2(1019,1004));
 }

 GroupMemoryBarrierWithGroupSync();
 // A room may spawn its special tiles before the separate anchor entity.
 // Score the known camp layouts against occupancy before inverting any seed.
 if(!stage&&floors>=15&&nowAct<=1){
  if(lane<40){
   uint2 t=unpackKey(camps[lane]);
   if(all(abs(int2(t)-int2(unpackKey(firstFloor)))<=int2(56,40))){
    uint f=orient(t),score=0;
    LOOP for(uint j=campOffsets[f];j<campOffsets[f+1];j++){
     uint pos=campPositions[j];
     uint bit=occupancy(t+uint2(pos%31,pos/31)-15);
     score+=(WORK_AT(bit>>5).x>>(bit&31))&1;
    }
    if(score>=15)InterlockedMax(ranked,(score<<8)|lane);
   }
  }
  GroupMemoryBarrierWithGroupSync();
  if(!lane&&ranked){
   anchor=camps[ranked&255];face=orient(unpackKey(anchor));stage=1;nowAct=1;
  }
  GroupMemoryBarrierWithGroupSync();
 }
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
        if(face<4)InterlockedOr(bad,1);
      }else cells[j]=firstbitlow(mask)+1;
      int2 local=int2(j%31,j/31)-15;
      int4 box=face==4?int4(-5,1,9,7):face==5?int4(2,-3,7,4):face==6?int4(8,-5,11,6):int4(-1,6,12,11);
      if(face>=4&&(any(local<box.xy-abs(alternate))||any(local>box.zw+abs(alternate))))continue;
      uint h=(j*0x9e3779b9u)^mask;
      h=(h^(h>>16))*0x85ebca6bu;h=(h^(h>>13))*0xc2b2ae35u;
      InterlockedXor(gridHash,h^(h>>16));
    }
  }
  GroupMemoryBarrierWithGroupSync();
  if(!lane){
   uint h=(gridFromTown*0xb382127bu)^gridHash^(anchor*16777619u)^(face<<27)^uint(alternate.x*123+alternate.y*733);
   stHash=h;
   uint cached=bins[0].words[217];
   bool known=bins[0].words[216]==SEED_KEY&&bins[0].words[218]==~cached;
   if(bad||(known&&bins[0].words[221]==h))stage=0;
   if(face>=4&&bins[0].words[222]==h&&bins[0].words[223]==~h)stage=0;
   // Hot and rejected grids skip materializing the solver tables.
   if(stage)loadTownRules(face);
  }
  GroupMemoryBarrierWithGroupSync();
  if(stage){
   loadTownQR(face,lane);
   GroupMemoryBarrierWithGroupSync();
   uint view=face<4?0:lane/16;
   bool activeView=view<4&&(!(view&1)||alternate.x!=0)&&(!(view&2)||alternate.y!=0);
   if(activeView)gridDelta=((view&1)?alternate.x:0)+((view&2)?31*alternate.y:0);
   if(activeView&&lane==16*view){
    uint at=0,cnt=0,extra=0;
    LOOP for(uint j=0;j<ruleAt(at+3);j++){
     int pos=int(getroomWords(ruleAt(at+2)+j)&1023)+gridDelta;
     cnt+=uint(cells[pos]!=0);
    }
    LOOP for(uint j=0;j<guardSize(face);j++){
     int pos=int(getguardWords(j)&1023)+gridDelta;
     extra+=uint(cells[pos]!=0);
    }
    InterlockedMax(primaryCount,cnt);InterlockedMax(extraCount,extra);
    bool together=extra>=4||(face>=6&&extra>=2&&cnt>=(face==6?12:15));
    if(cnt>=(face<4?15:8)&&together){
     InterlockedOr(ready,1u<<view);
     uint cached=bins[0].words[217];
     if(bins[0].words[216]==SEED_KEY&&bins[0].words[218]==~cached)if(confirmGame(cached,face))
      InterlockedOr(matching,1);
    }
   }
   GroupMemoryBarrierWithGroupSync();
   if(!matching&&ready){
    uint models=modelCount(face);
    // A model and its alignment occupy one contiguous lane range. The
    // first remainder jobs each get one more lane than the other jobs.
    uint jobs=models*countbits(ready);
    uint width=WORKERS/jobs, extra=WORKERS%jobs;
    uint job=lane<extra*(width+1)?lane/(width+1):(lane-extra)/width;
    uint share=width+uint(job<extra);
    uint task=lane-job*width-min(job,extra);
    uint which=job/models, mask=ready;
    UNROLL for(uint t=0;t<3;t++)if(t<which)mask&=mask-1;
    uint slot=firstbitlow(mask);
    gridDelta=((slot&1)?alternate.x:0)+((slot&2)?31*alternate.y:0);
    // At most two passes. Only a complete, unresolved observation can
    // retry the opposite tile order. No lane exits across a group barrier.
    LOOP for(uint pass=0;pass<2;pass++){
     searchCamp(job%models,face,share,task);
     GroupMemoryBarrierWithGroupSync();
     if(pass||face<6||failed||found||primaryCount!=(face==6?14:18)||extraCount!=(face==6?9:15))break;
     LOOP for(uint idx=lane;idx<961;idx+=WORKERS){
      uint v=cells[idx],m=face==6?16:10;
      if(v&&v<=m)cells[idx]=m+1-v;
     }
     GroupMemoryBarrierWithGroupSync();
    }
   }
   if(!lane){
    // Commit only a unique candidate checked against both rooms. No speculative
    // invalidation of either the current seed or the shadow copies.
    if(matching||(!failed&&found&&maximum==chosen)){
     if(!matching){
      if(bins[0].words[217]!=chosen||bins[0].words[216]!=SEED_KEY){
       bins[0].words[237]=0;bins[0].words[220]=0;bins[0].words[233]=0;
       bins[0].words[231]=0;bins[0].words[230]=0;
       // Old shadow slots must not resurrect the previous game if the
       // first valid observation arrived before the player marker.
       [unroll]for(uint s=1;s<4;s++)if(used(counts[s])<=252)bins[s].words[255]=0;
      }
      bins[0].words[217]=chosen;bins[0].words[218]=~chosen;
      bins[0].words[216]=SEED_KEY;
     }
     bins[0].words[221]=stHash;
     bins[0].words[222]=0;bins[0].words[223]=0;
    }else if(face>=4&&ready){
     bins[0].words[222]=stHash;bins[0].words[223]=~stHash;
    }
   }
  }
 }

 [branch]if(lane==0){
  stepOnce=mapStep;
  locateAndPublish();
 }
}

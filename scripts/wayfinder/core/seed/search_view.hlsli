// Intentionally included once per loop body. All lanes must reach both barriers.
uint slot=firstbitlow(views);
gridDelta=((slot&1)?alternate.x:0)+((slot&2)?31*alternate.y:0);
#ifndef WF_BIN_PACKET
fromGuard=(useGuard&(1u<<slot))!=0;
#endif
uint models=fromGuard?guardCount(face):modelCount(face);
#ifdef EDGE_RETRY
if(bank)models=5;
if(face==5)models=resumeAt==4u?2u:4u;
#endif
uint width=WORKERS/models,extra=WORKERS%models;
uint job=lane<extra*(width+1)?lane/(width+1):(lane-extra)/width;
uint share=width+uint(job<extra);
uint task=lane-job*width-min(job,extra);
#ifdef EDGE_RETRY
if(face==5)job+=4u*(resumeAt-1u);
#endif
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
#ifndef WF_BIN_PACKET
if(fromGuard)loadGuardQR(face,lane);
else loadTownQR(face,lane);
GroupMemoryBarrierWithGroupSync();
#endif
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

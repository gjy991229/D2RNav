#include "sites.hlsli"
#include "snow_waypoint.hlsli"

#if defined(WF_BIN_PACKET) && !defined(WF_WALK)
#include "route_cache.hlsli"
#endif

// Resolve exactly one act. Geometry can select an area, never a different act.
void findArea(uint act){
 area=0;orig=0;span=0;
#ifdef WF_BIN_PACKET
 if(findVariable(act))return;
#endif
#ifdef WF_PIXEL_MAP
 if(act==1){initMaps();locateFirst();}else locateOther(act);
#else
 if(act==1){initMaps();locateFirst();recoverFirst();}else locateOther(act);
#endif
}
// Expand exits only after the transition has a possible witness.
void resolveArea(uint act){
#ifdef WF_PIXEL_MAP
 approximate=0;mazeRequest=0;pending=0;
#else
 pins=0;extraPins=0;approximate=0;mazeRequest=0;pending=0;
#endif
 // Defer the two fixed spider cavern presets to the same table load
 // as the generated rooms. All other levels can omit this bank on hits.
 bool spider=WF_EITHER(area==84,area==85);
 // Field and snow bounds are final here. The monastery and the bridge
 // can still move during expansion, so recheck before publishing below.
 bool observedSite=WF_BOTH(stationAct==act,inside(stationPos,orig,span));
#ifdef WF_BIN_PACKET
 if(adaptiveInfo)mazeRequest=adaptiveInfo;
 else
#endif
 if(act==1)identify();
 else if(!spider)otherActs(observedSite);
 bool field=WF_EITHER(WF_EITHER((WF_BOTH(area>=2,area<=7)),area==39),WF_EITHER((WF_BOTH(area>=41,area<=44)),(WF_BOTH(area==106,!(riverPin.x&&inside(riverPin,orig,span))))));
#ifdef WF_WALK
 // The city perimeter and the river still need their traversable cells
 // when a landmark has already supplied the destination.
 field=field||area==104u||area==106u;
#endif
#if defined(WF_BIN_PACKET) && !defined(WF_WALK)
 // Areas 28 and 107 modify their own bounds. 106 depends on a live river
 // observation. Geometry corrections to other fields belong in the key.
 bool eligible=WF_EITHER((WF_BOTH(WF_BOTH(mazeRequest,area!=28),area!=107)),(WF_BOTH(field,area!=106)));
 uint layoutKey=field?(act==1?cfgA|(cfgB<<8):sandRow|(sandTail<<10)):mazeRequest;
 bool adaptive=adaptiveInfo!=0;
 uint full=act==1?(mazeRequest&255):((mazeRequest>>8)&255);
 uint rules=adaptive?sameLimit(roomLimit(1u<<firstbitlow(allowedRules),full),full):0;
 uint key=p3Hash(game^0x524d0101u,layoutKey^rules);
 uint first=pending;
#ifdef WF_PIXEL_MAP
 [branch]if((WF_EITHER(!eligible,(WF_BOTH(adaptive,(allowedRules&~rules))))||!recallRoute(key,observedSite))){
#else
 [branch]if(WF_EITHER(!eligible,(WF_BOTH(adaptive,(allowedRules&~rules))))||!recallRoute(key,observedSite)){
#endif
#endif
#ifdef WF_PIXEL_MAP
  if(WF_EITHER(field,izualPending))solveField(act==1,observedSite);
#else
  if(field)solveField(act==1,observedSite);
#endif
  if(WF_EITHER(mazeRequest,spider)){
#ifdef WF_WALK
   if(!adaptiveInfo)
#elif defined(WF_BIN_PACKET)
   if(!adaptive)
#endif
   {if(act==1)loadWarps();else loadRoomRows();}
   if(spider)spiderTargets();else buildMaze(mazeRequest,act==1);
  }
#if defined(WF_BIN_PACKET) && !defined(WF_WALK)
  if(eligible){
   if(adaptive){
    rules=sameLimit(roomLimit(1u<<firstbitlow(allowedRules),full),full);
    key=p3Hash(game^0x524d0101u,layoutKey^rules);
   }
   // A highest-match fallback must never populate a confirmed route.
   if(WF_EITHER(!adaptive,!(allowedRules&~rules)))rememberRoute(key,first);
  }
 }
#endif
 if(WF_EITHER(area-111u<2u,area==117))snowWaypoint(observedSite);
 if(!area)return;
#ifdef WF_PIXEL_MAP
 UNROLL for(uint slot=0;slot<8;slot++)cells[PIN_BASE+slot]=0u;
#endif
 fixedTargets();
 if(stationArea(area)){
  if(WF_BOTH(stationAct==act,inside(stationPos,orig,span)))markWaypoint(stationPos-orig);
  if(waypoint)assignTarget(WAYPOINT_ID,unpack(waypoint-1),waypointEstimate);
 }
 resolveTargets();
}

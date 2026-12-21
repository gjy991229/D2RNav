#include "sites.hlsli"
#include "snow_waypoint.hlsli"

#ifdef WF_BIN_PACKET
#include "route_cache.hlsli"
#endif

// Resolve exactly one act. Geometry can select an area, never a different act.
void findArea(uint act){
 area=0;orig=0;span=0;
#ifdef WF_BIN_PACKET
 if(findVariable(act))return;
#endif
 if(act==1){initMaps();locateFirst();recoverFirst();}else locateOther(act);
}
// Expand exits only after the transition has a possible witness.
void resolveArea(uint act){
 pins=0;extraPins=0;approximate=0;mazeRequest=0;pending=0;
 // Defer the two fixed spider cavern presets to the same table load
 // as the generated rooms. All other levels can omit this bank on hits.
 bool spider=area==84||area==85;
 // Field and snow bounds are final here. The monastery and the bridge
 // can still move during expansion, so recheck before publishing below.
 bool observedSite=stationAct==act&&inside(stationPos,orig,span);
#ifdef WF_BIN_PACKET
 if(adaptiveInfo)mazeRequest=adaptiveInfo;
 else
#endif
 if(act==1)identify();
 else if(!spider)otherActs(observedSite);
 bool field=(area>=2&&area<=7)||area==39||(area>=41&&area<=44)||
            (area==106&&!(riverPin.x&&inside(riverPin,orig,span)));
#ifdef WF_BIN_PACKET
 // Areas 28 and 107 modify their own bounds. 106 depends on a live river
 // observation. Geometry corrections to other fields belong in the key.
 bool eligible=(mazeRequest&&area!=28&&area!=107)||(field&&area!=106);
 uint layoutKey=field?(act==1?cfgA|(cfgB<<8):sandRow|(sandTail<<10)):mazeRequest;
 bool adaptive=adaptiveInfo!=0;
 uint full=act==1?(mazeRequest&255):((mazeRequest>>8)&255);
 uint rules=adaptive?sameLimit(roomLimit(1u<<firstbitlow(allowedRules),full),full):0;
 uint key=p3Hash(game^0x524d0101u,layoutKey^rules);
 uint first=pending;
 [branch]if(!eligible||(adaptive&&(allowedRules&~rules))||!recallRoute(key,observedSite)){
#endif
  if(field)solveField(act==1,observedSite);
  if(mazeRequest||spider){
#ifdef WF_BIN_PACKET
   if(!adaptive)
#endif
   {if(act==1)loadWarps();else loadRoomRows();}
   if(spider)spiderTargets();else buildMaze(mazeRequest,act==1);
  }
#ifdef WF_BIN_PACKET
  if(eligible){
   if(adaptive){
    rules=sameLimit(roomLimit(1u<<firstbitlow(allowedRules),full),full);
    key=p3Hash(game^0x524d0101u,layoutKey^rules);
   }
   // A highest-match fallback must never populate a confirmed route.
   if(!adaptive||!(allowedRules&~rules))rememberRoute(key,first);
  }
 }
#endif
 if(!observedSite&&(area==112||area==117))snowWaypoint();
 if(!area)return;
 fixedTargets();
 if(stationArea(area)){
  if(stationAct==act&&inside(stationPos,orig,span))markWaypoint(stationPos-orig);
  if(waypoint)assignTarget(WAYPOINT_ID,unpack(waypoint-1),waypointEstimate);
 }
 resolveTargets();
}

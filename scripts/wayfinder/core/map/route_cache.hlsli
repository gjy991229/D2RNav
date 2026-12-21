// Two deterministic room results. Each has an optional predicted waypoint,
// up to two raw targets in original order and a check. Observed coordinates
// belong only to the current public scene.
// New solves evict the older entry. Live waypoint fixes, configured targets
// and the public packet are rebuilt after a hit. Never cache corrected pins.
// Bits 0..7 hold the level/target ID. Bits 8..31 hold two 12-bit subtiles.
uint routeHash(uint key,uint header,uint a,uint b){
 return p3Hash(p3Hash(p3Hash(key,header),a),b);
}
uint2 routePoint(uint p){return uint2((p>>8)&4095u,p>>20);}
bool recallRoute(uint key,bool observedSite){
 [unroll]for(uint k=0;k<8;k+=4){
  uint header=routeMemo[k],a=routeMemo[k+1],b=routeMemo[k+2];
  if((header&255u)!=area||routeMemo[k+3]!=routeHash(key,header,a,b))continue;
  // A landing with a real beacon can cache just the exits. On a later
  // approach by foot, require a prediction before accepting those exits.
  if(!(header>>8)&&!observedSite&&stationArea(area))continue;
  // A new landing can contradict an earlier inference. Check both
  // cached stairs and the predicted waypoint before replaying any pin.
  if(adaptiveInfo){
   uint3 predicted=uint3(pack(routePoint(a))+1,b?pack(routePoint(b))+1:0,
                        (header>>8)?pack(routePoint(header-256u))+1:0);
   // Invalidating a route must not widen the caller's difficulty mask.
   if(!atLanding(predicted))return false;
  }
  if(a)mark(a&255u,routePoint(a));
  if(b)mark(b&255u,routePoint(b));
  // The predicted waypoint stores x+1 so that zero can mean absent.
  if(header>>8)markWaypoint(routePoint(header-256u));
  return true;
 }
 return false;
}
void rememberRoute(uint key,uint first){
 // Only complete encodings fit. Leave longer lists on the original path.
 if(pending-first>2u||waypointEstimate||(!waypoint&&pending==first))return;
 uint header=area;
 if(waypoint){
  uint2 wp=unpack(waypoint-1u);
  if(any(wp>4094u))return;
  header|=((wp.x+1u)<<8)|(wp.y<<20);
 }
 uint2 targets=0;
 [unroll]for(uint i=0;i<2;i++){
  if(first+i>=pending)break;
  uint k=(first+i)*3u;
  uint id=cells[k],x=cells[k+1],y=cells[k+2];
  if(!id||id>255u||x>4095u||y>4095u)return;
  targets[i]=id|(x<<8)|(y<<20);
 }
 [unroll]for(uint j=0;j<4;j++)routeMemo[4+j]=routeMemo[j];
 routeMemo[0]=header;routeMemo[1]=targets.x;routeMemo[2]=targets.y;
 routeMemo[3]=routeHash(key,header,targets.x,targets.y);
}

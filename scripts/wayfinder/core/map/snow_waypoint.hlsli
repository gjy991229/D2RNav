// Arreat Plateau and Frozen Tundra. A barricade fills an entire strip
// across the four interior cells, so a bit per two-cell strip suffices.
void snowWaypoint(bool observedSite){
 bool tall=span.y>span.x;
 if(any(span!=(tall?int2(320,800):int2(800,320))))return;
 bool sideGate=area==112&&any(rect(111).zw!=span);
 uint walls=1u|(1u<<9);
 int2 portalCell=0;
 uint2 r=levelRng(area);
 // The border rotates 14 distinct presets, plus the Highlands exit on
 // the Plateau. Of the two wall rules only one can match. The other
 // still shuffles 39 positions, before the wide rule or after the tall.
 uint skip=(area==112?15:14)+(tall?0:78);
 LOOP for(uint j=0;j<skip;j+=stepOnce)roll(r);
 LOOP for(uint pass=0;pass<3;pass+=stepOnce){
  uint n=pass?108:15;
  // These outdoor areas don't use the maze workspace. Keep all scratch
  // below the level rectangles at WORK_AT(200) and the queued gates.
  LOOP for(uint j=0;j<n;j+=stepOnce)WORK_AT(j).x=j;
  LOOP for(uint j=0;j<n;j+=stepOnce){
   uint a=roll(r)%n;
   uint b=roll(r)%n;
   uint old=WORK_AT(a).x;
   WORK_AT(a).x=WORK_AT(b).x;WORK_AT(b).x=old;
  }
  LOOP for(uint j=0;j<n;j+=stepOnce){
   uint k=WORK_AT(j).x;
   if(!pass){
    uint strip=1+(k>>1);
    // Leave one clear strip to either side and protect the side exit.
    if((sideGate&&strip>=7)||(walls&(7u<<(strip-1))))continue;
    walls|=1u<<strip;
    roll(r); // All eight wall variants have the same footprint.
    continue;
   }
   // The red portal takes a 2x2 footprint before the 1x1 waypoint.
   uint width=tall?6:18;
   int2 p=1+int2(k%width,k/width);
   int2 q=tall?p:p.yx; // (across, along)
   int extra=pass==1?1:0;
   if(q.x<2||q.x+extra>5)continue;
   if(walls&((1u<<(q.y>>1))|(1u<<((q.y+extra)>>1))))continue;
   if(pass==1){
    portalCell=p;
    mark(area==112?126:127,p*40+(tall?int2(27,25):int2(25,27)));
    if(observedSite)return;
    break;
   }
   if(inside(p,portalCell,int2(2,2)))continue;
   markWaypoint(p*40+19);
   return;
  }
  if(!pass&&tall){LOOP for(uint j=0;j<78;j+=stepOnce)roll(r);}
  if(pass==1&&!portalCell.x)return;
 }
}

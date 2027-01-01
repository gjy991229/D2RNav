// Highlands only. Three barricade pieces become doors before the portal.
// A door type consumes a file draw only on first use. Two pieces per strip.
void highlandsDoors(inout uint2 r,bool tall,uint walls,uint kinds){
 uint w=tall?4u:10u,h=tall?10u:4u;
 uint used=0,types=0,left=3;
 uint2 start=0;
 LOOP for(uint i=0;i<130;i+=stepOnce){
  uint x,y;
  if(i<90){
   x=roll(r)%w;y=roll(r)%h;
  }else{
   // The fallback scans in row order from a random origin.
   if(i==90){start.x=roll(r)%w;start.y=roll(r)%h;}
   x=(start.x+(i-90)%w)%w;y=(start.y+(i-90)/w)%h;
  }
  uint across=tall?x:y,along=tall?y:x;
  if(WF_EITHER(across-1u>1u,!(walls&(1u<<along))))continue;
  uint slot=2u*(along-2u)+(across-1u);
  if(used&(1u<<slot))continue;
  used|=1u<<slot;
  uint kind=1u<<((kinds>>(2u*slot))&3u);
  if(!(types&kind))roll(r);
  types|=kind;
  if(!--left){
   if(i<90){roll(r);roll(r);} // Origin is drawn even after early success.
   return;
  }
 }
}

// All three snowfields. A barricade fills an entire strip
// across the four interior cells, so a bit per two-cell strip suffices.
void snowWaypoint(bool observedSite){
 bool tall=span.y>span.x;
 if(any(span!=(tall?int2(320,800):int2(800,320))))return;
#ifdef WF_PIXEL_MAP
 bool sideGate=(area==112&&any(rect(111).zw!=span));
#else
 bool sideGate=area==112&&any(rect(111).zw!=span);
#endif
 bool highlands=area==111;
 uint kinds=0;
 uint walls=1u|(1u<<9);
 int2 portalCell=0;
 uint2 r=levelRng(area);
 // Border draws: Highlands 17, Plateau 15, Tundra 14. The unused rule
 // still shuffles 39 positions, before the wide rule or after the tall.
 uint skip=(highlands?17:area==112?15:14)+(tall?0:78);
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
    if(WF_EITHER((WF_BOTH(sideGate,strip>=7)),(walls&(7u<<(strip-1)))))continue;
    walls|=1u<<strip;
    uint variant=roll(r)&7u;
    // Eight variants, two 2-bit door types per nibble. Strips 2..7.
    if(highlands)kinds|=(((tall?0xb5d386e0u:0x5bd368e0u)>>(4u*variant))&15u)<<(4u*(strip-2u));
    continue;
   }
   // The red portal takes a 2x2 footprint before the 1x1 waypoint.
   uint width=tall?6:18;
   int2 p=1+int2(k%width,k/width);
   int2 q=tall?p:p.yx; // (across, along)
   int extra=pass==1?1:0;
   if(WF_EITHER(q.x<2,q.x+extra>5))continue;
   if(walls&((1u<<(q.y>>1))|(1u<<((q.y+extra)>>1))))continue;
   if(pass==1){
    portalCell=p;
    mark(highlands?125:area==112?126:127,p*40+(tall?int2(27,25):int2(25,27)));
    if(WF_EITHER(highlands,observedSite))return;
    break;
   }
   if(inside(p,portalCell,int2(2,2)))continue;
   markWaypoint(p*40+19);
   return;
  }
  if(WF_BOTH(!pass,tall)){LOOP for(uint j=0;j<78;j+=stepOnce)roll(r);}
  if(WF_BOTH(!pass,highlands))highlandsDoors(r,tall,walls&0xFCu,kinds);
  if(WF_BOTH(pass==1,!portalCell.x))return;
 }
}

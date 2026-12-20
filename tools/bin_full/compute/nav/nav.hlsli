// The producer dispatches one 128-thread group for the N packet.
// The linker aliases the 4608-word lookup table with the monster scratch arena.
namespace nav {
#define NAV_DIRECT 1
#define RANGE_FACTOR 0.8
// The linker runs the original 8 x 4 lighting pass in the z=0 plane.
#define WORKERS 128

float2 stationXZ(float3 v){
 float height=v.x*cam[9].y+v.y*cam[10].y+v.z*cam[11].y+cam[12].y;
 return worldXZ(v)-height*1.22474487;
}

static const uint SEED_KEY=0x57465331u;
#include "seed/tables.hlsli"
#define WF_BIN_PACKET 1
#include "seed/invert.hlsli"

#include "map/common.hlsli"
#include "map/targets.hlsli"
#include "map/first.hlsli"
#include "map/field.hlsli"
#include "map/world.hlsli"
#include "contract.hlsli"

uint proof(uint g,uint a){return 0x85ce1207u^g*0x9e3779b9u^a;}

// The cache and the published result share immutable geometry until a miss.
// Exclude player motion so a cache hit only writes motion.
uint sceneProof(uint seed,uint level,uint origin,uint extent,uint flags){
 uint h=proof(seed,level)^origin^(extent*0x9e3779b9u)^(flags&0xffffffu);
 UNROLL for(uint i=0;i<WF_CAPACITY+2;i++){
    h=(h^packet[WF_POINTS+i-216])*16777619u;
 }
 return h;
}
void publish(uint state){
 DeviceMemoryBarrier();
 packet[WF_STATUS-216]=WF_VERSION|state;
}
void clearScene(uint state,uint act){
 packet[WF_FLAGS-216]=act;
 packet[WF_AREA-216]=0;
 packet[WF_ORIGIN-216]=0;
 packet[WF_SPAN-216]=0;
 packet[WF_FILTERED-216]=0;
 packet[WF_FRACTION-216]=0;
 packet[237-216]=0;
 // WAIT publishes no geometry. The last confirmed departure is private
 // and must survive a loading gap until the destination can be validated.
 if(state==WF_EMPTY){packet[238-216]=0;packet[230-216]=0;}
 UNROLL for(uint i=0;i<WF_CAPACITY+2;i++)packet[WF_POINTS+i-216]=0;
 publish(state);
}
uint storeTargets(uint level,uint act){
 uint mask=0;
 uint2 ids=0;
 uint2 order=uint2(routeIds[level],tailIds(level));
 UNROLL for(uint slot=0;slot<WF_CAPACITY;slot++){
    uint i=slot&3;
    uint value=slot<4?pins[i]:extraPins[i];
    uint label=order[slot>>2]&(255u<<(i*8));
    bool valid=value!=0&&label!=0;
    packet[WF_POINTS+slot-216]=valid?value-1:0;
    if(valid){mask|=1u<<slot;ids[slot>>2]|=label;}
 }
 packet[WF_IDS-216]=ids.x;
 packet[WF_IDS+1-216]=ids.y;
 return act|(mask<<8)|((approximate&mask)<<16);
}

// Physical connections, independent of display labels and optional target slots.
// Compare the lower area ID first. Stairs can be traversed in either direction.
bool townArea(uint id){
 return id==1||id==40||id==75||id==103||id==109;
}
bool stationArea(uint id){
 uint u=id>>5;
 uint bits=u==0?0x2800007au:u==1?0x2115d09u:u==2?0xbfc00u:u==3?0x86baca0u:2u;
 return (bits&(1u<<(id&31)))!=0;
}
bool connected(uint from,uint to){
 uint a=min(from,to),b=max(from,to);
 if(a<40){
  if(a==1)return b==2||b==39;
  if(a<=7)return (a<7&&a!=4&&b==a+1)||b==a+(a<=4?6:5)||(a==3&&b==17)||(a==4&&b==38)||
     (a==6&&b==20)||(a==7&&b==26);
  if(a>=9&&a<=12)return b==a+4;
  if(a==17)return b==18||b==19;
  return ((a>=20&&a<25)||(a>=26&&a<37))&&b==a+1;
 }
 if(a<75){
  if(a==40)return b==41||b==47||b==50;
  if(a<=45)return (a<45&&b==a+1)||(a<=42&&b==a+14)||(a==43&&b==62)||
                      (a==44&&b==65)||(a==45&&b==58);
  if(a==46)return (b>=66&&b<=72)||b==74;
  if(a==54)return b==74;
  if(a>=66&&a<=72)return b==73;
  return (a==55&&b==59)||(a==57&&b==60)||(a==58&&b==61)||
         (((a>=47&&a<49)||(a>=50&&a<54)||a==56||(a>=62&&a<64))&&b==a+1);
 }
 if(a<103){
  if(a<=83)return (a<83&&b==a+1)||(a==76&&(b==78||b==84||b==85))||
      (a==78&&(b==86||b==88))||((a==80||a==81)&&b==92)||
      (a>=80&&a<=82&&(b==94+2*(a-80)||b==95+2*(a-80)))||(a==83&&b==100);
  if(a==86||a==88||a==92||a==100||a==101)return b==a+1;
  return (a==87&&b==90)||(a==89&&b==91);
 }
 if(a<=108)return a<108&&b==a+1;
 if(a==109)return b==110||b==121||(b>=133&&b<=136);
 if(a==111||a==112||a==117)return b==a+1||b==(a==117?127:a+14);
 if(a==113||a==115||a==118)return b==a+1||b==a+2;
 if(a==120)return b==128;
 return (a==110||(a>=121&&a<124)||(a>=128&&a<132))&&b==a+1;
}

bool atExit(uint from,uint to,uint flags,int2 local){
 if(from==46&&to>=66&&to<=72)return all(abs(local-tombDoor(to))<=12);
 if((from==109&&(to==121||to>=133))||(from==1&&to==39))return true;
 uint exact=(flags>>8)&~(flags>>16)&255;
 LOOP while(exact){
  uint i=firstbitlow(exact);exact&=exact-1;
  uint id=(packet[WF_IDS+(i>>2)-216]>>(8*(i&3)))&255;
  if(id==to&&all(abs(local-unpack(packet[WF_POINTS+i-216]))<=12))return true;
 }
 return false;
}

// A missed sample between a waypoint and a door can look like a transfer.
// Validate a real exit on the newly resolved map, even after a pending frame
// discarded the old public slots. A boss, chest or approximate gate won't do.
bool atResolvedExit(uint to){
 uint2 order=uint2(routeIds[area],tailIds(area));
 LOOP for(uint i=0;i<WF_CAPACITY;i++){
  uint id=(order[i>>2]>>(8*(i&3)))&255;
  if(!id||id>136||(to&&id!=to)||(approximate&(1u<<i)))continue;
  uint p=i<4?pins[i&3]:extraPins[i&3];
  if(p&&all(abs(person-orig-unpack(p-1))<=12))return true;
 }
 return false;
}

#include "snow_waypoint.hlsli"

// Resolve exactly one act. Geometry can select an area, never a different act.
void resolveArea(uint act){
 area=0;orig=0;span=0;
 if(act==1){initMaps();locateFirst();}else locateOther(act);
 pins=0;extraPins=0;approximate=0;mazeRequest=0;pending=0;
 loadRoomRows();
 if(act==1)identify();else otherActs(act);
 if((area>=2&&area<=7)||area==39||(area>=41&&area<=44)||
    (area==106&&!(riverPin.x&&inside(riverPin,orig,span))))solveField(act==1);
 if(mazeRequest)buildMaze(mazeRequest,act==1);
 if(area==112||area==117)snowWaypoint();
 if(!area)return;
 fixedTargets();
 if(stationArea(area)){
  if(stationAct==act&&inside(stationPos,orig,span))markWaypoint(stationPos-orig);
  if(waypoint)assignTarget(WAYPOINT_ID,unpack(waypoint-1),waypointEstimate);
 }
 resolveTargets();
}

#include "seed/scan.hlsli"

void locateAndPublish(){
 uint g=packet[217-216],act=packet[219-216];
 bool fresh=packet[216-216]==SEED_KEY&&packet[218-216]==~g;
 if(face<6||!observed||(fresh&&packet[221-216]==stHash))packet[224-216]=0;
 else if(stage&&face>=6&&observed)packet[224-216]=0x427019b0u^face;
 packet[WF_POSITION-216]=0;
 if(!fresh){
  packet[216-216]=0;packet[WF_SEED-216]=0;packet[218-216]=0;
  clearScene(WF_EMPTY,0);
  return;
 }
 uint prior=(act>=1&&act<=5&&packet[220-216]==proof(g,act))?act:0;
 act=prior;
 float2 hero=cameraPlayer(cam[12].xyz,cam[11].xyz);
 game=g;person=int2(round(hero));
 packet[WF_POSITION-216]=pack(person);
 // Five-bit act masks for town, waypoint, close waypoint, close town,
 // and landmarks. Distant outgoing anchors cannot eclipse a landing.
 uint towns=sceneActs&ACT_BITS,sites=(sceneActs>>SITE_SHIFT)&ACT_BITS,marks=(sceneActs>>FIX_SHIFT)&ACT_BITS;
 if(ranked&&nowAct==1)towns|=2;
 uint close=((sceneActs>>CLOSE_SITE_SHIFT)|(sceneActs>>CLOSE_TOWN_SHIFT))&ACT_BITS;
 uint candidates=close?close:(sites|marks|towns);
 if(countbits(candidates)>1){clearScene(WF_SEEDED,prior);return;}
 if(candidates)act=firstbitlow(candidates);
 if(!act){clearScene(WF_SEEDED,0);return;}
 uint bit=1u<<act;
 uint lv=packet[WF_AREA-216],o=packet[WF_ORIGIN-216],z=packet[WF_SPAN-216];
 uint flags=packet[WF_FLAGS-216]&0xffffffu;
 uint prev=packet[242-216],motion=packet[226-216];
 bool history=prior&&g==packet[238-216]&&packet[230-216]==(proof(g,prior)^prev^motion);
 uint last=history?((motion>>8)&255):0;
 uint portal=history&&act==prior?motion>>24:0;
 bool validLast=last&&lv==last&&act==prior&&(flags&7)==act&&
      packet[237-216]==sceneProof(g,lv,o,z,flags);
 if((marks&bit)&&landmarkIndex!=0xffffffffu){
  uint k=lightOffset(landmarkIndex&65535);
  uint kind=uint(lamp(k).w);
  if((kind<317?3:4)==act){
   fixKind=kind;
   landmark=int2(round((worldXZ(lights[k].xyz)-5)*.5));
  }
 }
 if((sites&bit)&&siteIndex!=0xffffffffu){
   uint k=lightOffset(siteIndex&65535);
   float2 p=stationXZ(lights[k].xyz)*.5;
   if(siteAct(lamp(k).w,int2(p))==act){
    stationAct=act;stationPos=int2(round(p));
   }
 }
 // Geometry corrections are valid only in their original game.
 uint geom=packet[232-216],gh=packet[234-216],rh=packet[235-216],lastSignal=packet[243-216];
 bool geomValid=packet[233-216]==(proof(g,0x48443133u)^geom^(gh*0x9e3779b9u)^(rh*16777619u)^lastSignal);
 if(geomValid){
   savedWest=geom&127;savedEast=(geom>>7)&127;
   savedSand=(geom>>14)&511;forestKey=(geom>>23)&63;savedIce=geom>>29;
   gateHint=unpack(gh);riverHint=unpack(rh);
 }
 // Keep the actual observed station centre for a possible later departure.
 // Landmark hashes use the high bit, outside the supported world bounds.
 uint evidence=pack(stationPos);
 if(fixKind)evidence=0x80000000u|((fixKind*0x45d9f3bu)^(pack(landmark)*16777619u)^evidence);
 // Late waypoint/preset information takes precedence even within a cached
 // rectangle. Losing the marker alone does not invalidate a measured exit.
 bool hit=validLast&&inside(person,unpack(o),unpack(z))&&(!evidence||(geomValid&&lastSignal==evidence));
 if(packet[231-216]==(proof(g,42)^packet[254-216]^(packet[255-216]*16777619u))){
  desertA=unpack(packet[254-216]);desertB=unpack(packet[255-216]);
 }
 int2 travel=abs(person-unpack(prev));
 bool localStep=history&&all(travel<=96);
 bool nearStation=history&&geomValid&&lastSignal&&!(lastSignal&0x80000000u)&&
                  all(abs(unpack(prev)-unpack(lastSignal))<=12);
 bool transfer=history&&!localStep&&(nearStation||townArea(last));
 // A landing can lie *inside* the old town rectangle. Don't keep drawing
 // that town while the waypoint streams in. Small connected walks still work.
 bool townGap=!candidates&&townArea(last)&&any(travel>16);
 if(!localStep||townGap)hit=false;
 [branch]if(!hit){
   resolveArea(act);
   if(!area||!inside(person,orig,span)){
    // Permit the old edge only after testing the adjacent rectangle.
    if(!candidates&&!townGap&&validLast&&localStep&&inside(person,unpack(o)-2,unpack(z)+4)){
     hit=true;
    }else{
     clearScene(WF_SEEDED,prior);
     return;
    }
   }
   if(!hit){
    bool siteHere=stationAct&&inside(stationPos,orig-2,span+4)&&(stationArea(area)||area==134);
    bool townHere=(towns&bit)&&townArea(area);
    bool fixedHere=fixKind&&(act==3?(area>=79&&area<=83):(area>=104&&area<=107));
    bool witnessed=siteHere||townHere||fixedHere;
    if(!witnessed){
     bool same=last==area&&!townGap&&(!transfer||atResolvedExit(0));
     bool returning=townArea(last)&&portal==area;
     bool door=last&&connected(last,area);
     if(door&&transfer){
      // An actual doorway can be close to a waypoint. Use the previous
      // logical exit, not the visual arrow offset or an approximate pin.
      door=validLast?atExit(last,area,flags,unpack(prev)-unpack(o)):atResolvedExit(last);
     }
     bool home=!townArea(last)&&!transfer&&townArea(area);
     if(act!=prior||!last||!(same||returning||door||home)){
      clearScene(WF_SEEDED,prior);
      return;
     }
    }
    if(townArea(area)&&last&&!townArea(last)&&act==prior)portal=last;
    if(!townArea(area))portal=0;
    lv=area;o=pack(orig);z=pack(span);
    if(act==2&&desertA.x){
     packet[254-216]=pack(desertA);packet[255-216]=pack(desertB);
     packet[231-216]=proof(g,42)^pack(desertA)^(pack(desertB)*16777619u);
    }
    geom=savedWest|(savedEast<<7)|(savedSand<<14)|(forestKey<<23)|(savedIce<<29);
    gh=pack(gateHint);rh=pack(riverHint);
    packet[232-216]=geom;packet[234-216]=gh;packet[235-216]=rh;packet[243-216]=evidence;
    packet[233-216]=proof(g,0x48443133u)^geom^(gh*0x9e3779b9u)^(rh*16777619u)^evidence;
    packet[238-216]=g;packet[WF_AREA-216]=lv;
    packet[WF_ORIGIN-216]=o;packet[WF_SPAN-216]=z;
    flags=storeTargets(lv,act);
    packet[237-216]=sceneProof(g,lv,o,z,flags);
   }
 }
 packet[219-216]=act;packet[220-216]=proof(g,act);
 // Preserve the optional filtered sample separately from the logical position.
 float2 display=hero;
 if(hit&&all(travel<=8)){
  float2 last=unpack(prev)+(float2(unpack(motion&0x00ff00ffu))-128.)/32.;
  float2 diff=display-last;
  if(dot(diff,diff)<6.25){
   float length2=dot(diff,diff);
   display=length2<.0025?last:last+diff*(length2<.25?.38:.67);
  }
 }
 // Quantize the visual position separately; an extra signed nibble per axis.
 int2 fine=int2(round(display*16));
 int2 whole=(fine+8)>>4;
 uint fracCode=uint(fine.x&15)|(uint(fine.y&15)<<4);
 // Each signed residual fits in one byte. Use the two spare bytes for
 // the trusted departure and the same-act town portal return level.
 motion=(pack(int2(round((display-person)*32))+128)&0x00ff00ffu)|(lv<<8)|(portal<<24);
 packet[226-216]=motion;
 packet[230-216]=proof(g,act)^pack(person)^motion;
 // Byte 0 holds the signed residuals. Byte 1 hides selected HUD slots
 // without removing their coordinates from physical door validation.
 packet[WF_FILTERED-216]=pack(whole);
 packet[WF_FRACTION-216]=fracCode|(hiddenTargets(lv)<<8);
 packet[WF_FLAGS-216]=flags;
 packet[242-216]=pack(person);
 publish((flags&0xff00u)?WF_GUIDING:WF_LOCATED);
}

#include "seed/dispatch.hlsli"
#undef WF_BIN_PACKET

#include "layout.hlsli"

void solve(uint lane){
 GroupMemoryBarrierWithGroupSync();
 navigate(lane);
 GroupMemoryBarrierWithGroupSync();
 // Clear inactive slots too. They used to expose stale solver scratch.
 [loop]for(uint i=lane;i<246u;i+=128u)cells[i]=0u;
 if(!lane){
  packet[40]=env[49].z;
  packet[41]=asuint(cam[21].x);
  packet[42]=asuint(cam[21].y);
 }
 GroupMemoryBarrierWithGroupSync();
 if(lane<3u)publishLayout(lane);
 GroupMemoryBarrierWithGroupSync();
 [loop]for(uint j=lane;j<246u;j+=128u)packet[43u+j]=cells[j];
 GroupMemoryBarrierWithGroupSync();
}
} // nav
#undef HIGH_PRODUCT
#undef LOOP
#undef LOW_BIT
#undef MU_PUBLISH
#undef NAV_DIRECT
#undef NB
#undef NCITIES
#undef NSAND
#undef RANGE_FACTOR
#undef UNROLL
#undef WAYFINDER_DISPLAY_HLSLI
#undef WAYFINDER_LOCAL_PHASES
#undef WORKERS
#undef WORKSPACE
#undef WORK_AT
#undef pairOf

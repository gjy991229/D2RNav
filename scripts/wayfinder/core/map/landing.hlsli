// These eight levels grow identical prefixes across difficulties. Only
// the stopping count changes. Inspect a prefix without changing its RNG,
// room list or links. The crypt and Durance exit presets are single-file.
static uint allowedRules,landingFrom;
static uint adaptiveInfo;
// A tower floor has no waypoint or landmark. Its checked signal word can
// hold the other down stair when exactly one lower rule competes with Hell.
// Mark it as non-station evidence. Never use it as an arrival by itself.
static uint otherTowerStair;
static bool leftOtherStair;
// Fixed, disjoint 1000-subtile rectangles. Resolve before loading the
// outdoor atlas. The level family and room size are the only maze fields
// used by this path, so the non-entrance preset banks stay untouched.
bool findVariable(uint act){
 if((act!=1&&act!=3)||person.y<5000)return false;
 int base=act==3?17500:person.x<12500?10000:12500;
 int row=(person.y-5000)/1500;
 int2 start=int2(base,5000+row*1500);
 if(row>=(base==12500?4:2)||!inside(person,start,1000))return false;
 orig=start;span=1000;
 area=(act==3?100:base==10000?18:21)+row;
 if(act==1)adaptiveInfo=(40u<<16)|(40u<<8)|(base==10000?36u:24u-4u*uint(row));
 else adaptiveInfo=(60u<<16)|((row==0?16u:48u)<<8)|22u;
 return true;
}

// Three bits, ordered Normal, Nightmare, Hell. Some rules coincide.
uint roomLimit(uint bit,uint full){
 if(bit==4)return full;
 if(area>=100)return bit==1?(area==100?10:12):full;
 return (area<=19?12u:6u)*bit;
}
uint sameLimit(uint rooms,uint full){
 return (rooms==full?4u:0u)|(rooms==roomLimit(2,full)?2u:0u)|(rooms==roomLimit(1,full)?1u:0u);
}
int2 stairOffset(uint turn,bool up){
 // 139..146 and 784..791 indexed by turn, not preset number.
 if(area<100){
  if(up)return turn==0?int2(15,21):turn==1?int2(10,11):int2(20,6);
  return turn==1?int2(1,21):turn==3?int2(21,16):int2(6,21);
 }
 if(up)return turn==0?int2(11,35):turn==1?int2(11,30):turn==2?int2(30,11):int2(30,6);
 return turn==0?int2(6,30):turn==1?int2(11,30):turn==2?int2(30,11):int2(20,11);
}
int2 duranceSite(uint turn){
 return turn==0?int2(34,39):turn==1?int2(24,24):turn==2?int2(24,29):int2(19,24);
}

// Pick the newest matching dead end or attach a new room at the first
// free neighbour. A parent that gained a link is no longer a dead end,
// but may still provide another extension. No later growth reads this work.
uint3 inspectStops(int2 low,int pitch){
 uint2 trial=rng;
 uint turn=roll(trial)&3;
 int2 up=0,down=0,wp=0,one=100,two=100;
 uint count=area==101?3:2;
 int usedA=-1,usedB=-1;
 LOOP for(uint j=0;j<count;j+=stepOnce){
  uint dir=(turn+3)&3,mask=maskFor((dir+2)&3);
  int2 delta=stepDir(dir);
  int index=-1,parent=-1;
  int2 slotPos=0;
  // Consecutive stops use distinct doorway bits. A previously chosen
  // leaf cannot match this mask, and a previous extension disqualifies
  // its parent. Only look for free space when no matching leaf exists.
  LOOP for(int i=int(nroom)-1;i>=0;i-=int(stepOnce)){
   if(i!=usedA&&i!=usedB&&WORK_AT(64+i).x==mask){slotPos=cell(i);index=i;break;}
  }
  if(index<0){
   LOOP for(int i=int(nroom)-1;i>=0;i-=int(stepOnce)){
    int2 p=cell(i);
    if(all(p==one)||all(p==two))continue;
    if(!occupied(p+delta)&&any(p+delta!=one)&&any(p+delta!=two)){parent=i;break;}
   }
   if(parent<0)return 0;
   slotPos=cell(parent)+delta;
   low=min(low,slotPos);
   if(j==0)usedA=parent;else usedB=parent;
  }
  if(j==0){one=slotPos;up=slotPos*pitch+stairOffset(turn,true);}
  else if(j==1&&area==101){two=slotPos;wp=slotPos*pitch+duranceSite(turn);}
  else down=slotPos*pitch+stairOffset(turn,false);
  turn=(turn+1)&3;
 }
 int2 offset=low*pitch;
 return uint3(pack(up-offset)+1,area<=19?0:pack(down-offset)+1,area==101?pack(wp-offset)+1:0);
}
uint previousLevel(){return area<=19?17:area==100?83:area-1;}

// This distance admits candidates. A delayed first sample can be closer
// to another layout's entrance, even exactly on it.
uint landingDistance(uint3 pins){
 bool site=area==101&&stationAct==3&&inside(stationPos,orig,span);
 if(!site&&!landingFrom)return 0;
 uint entry=site?pins.z:landingFrom==previousLevel()?pins.x:pins.y;
 if(!entry)return 0xffffffffu;
 int2 delta=abs((site?stationPos:person)-orig-unpack(entry-1));
 uint distance=uint(max(delta.x,delta.y));
 return distance<=(site?3u:12u)?distance:0xffffffffu;
}
bool atLanding(uint3 pins){
 return landingDistance(pins)!=0xffffffffu;
}
void publishStops(uint3 p){
 if(p.x)mark(previousLevel(),unpack(p.x-1));
 if(p.y)mark(area+1,unpack(p.y-1));
 if(p.z)markWaypoint(unpack(p.z-1));
}

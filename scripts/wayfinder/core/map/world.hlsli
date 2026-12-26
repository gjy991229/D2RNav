#include "banks.hlsli"
static uint boss,staff,roomType;
// Bits 25..31 index the variable-length sequence of room families.
// The high byte of each piece descriptor is its destination rule.

uint pieceInfo(uint i){return get_pieceData((get_pieceTable(i>>2)>>(8u*(i&3)))&255u);}
uint getOffset(uint i,uint j){return get_coordinates(((pieceInfo(i)&0xffffff)>>(3+7*(j&3)))&127);}

void tombRoll(inout uint2 r){
 LOOP for(uint k=0;k<24;k+=stepOnce){boss=66+roll(r)%7;staff=66+roll(r)%7;if(boss!=staff)break;}
}
uint getBest(uint side){
 int peak=-1000,anchorRoom=-1;
 int2 vec=stepDir(side);
 LOOP for(int i=int(nroom)-1;i>=0;i-=int(stepOnce)){
  int2 v=cell(i);int val=v.x*vec.x+v.y*vec.y;
  if(val<=peak||(area!=28&&WORK_AT(64+i).y)||(WORK_AT(64+i).x&maskFor(side)))continue;
  roll(rng);
  if(!occupied(v+vec)){peak=val;anchorRoom=i;}
 }
 return uint(anchorRoom);
}
#ifdef WF_BIN_PACKET
#include "landing.hlsli"
#endif
// A single growth stream preserves the per-room and level draws in order.
// Stage 1 creates the initial star or circuit, then expands random rooms.
void buildMaze(uint info,bool firstAct){
 uint want=firstAct?(info&255):((info>>8)&255),size=firstAct?info>>16:(info>>16)&511;
 int2 extent=firstAct?int2((info>>8)&255,size):int2(size,size);
 roomType=firstAct?0:info&255;
 rng=levelRng(area);
 LOOP for(uint j=0;j<64u;j+=8u){
  UNROLL for(uint k=0;k<8u;k++)WORK_AT(128+j+k)=0;
 }
 lowRoom=highRoom=0;
 indexRoom(0,0);
 nroom=1;WORK_AT(0)=uint4(0,0,newRoom(rng));WORK_AT(64)=0;
 uint turn=0,sewer=0,bridge=0;
 bool tomb=roomType==17,stone=roomType==34;
 if(!firstAct&&area==boss)want*=3;
 if(!firstAct&&area==staff)want*=2;
 bool crossShape=firstAct&&area>=34;
 bool circle=firstAct?(area>=28&&area<=31):(!tomb&&!stone&&roomType!=28&&area!=133);
 uint axis=0,count=0,sideLength=area==92?4:1;
 if(crossShape){
  if(area!=34)axis=1-(roll(rng)&1);
  count=area==34?4:2;
 }else if(tomb||stone){
  axis=roll(rng)&3;
  count=3;
 }else if(circle)count=4*sideLength-1;
#ifdef WF_BIN_PACKET
 bool adaptive=adaptiveInfo!=0;
 uint pendingRules=allowedRules,matched=0,bestDistance=0xffffffffu;
 uint3 chosen=0;
 uint stopAt=adaptive?roomLimit(1u<<firstbitlow(pendingRules),want):want;
#endif
 uint cap=firstAct?1024:2048;
 LOOP for(uint t=0;t<count+cap;t+=stepOnce){
  uint at,dir;
  if(t<count){
   at=circle?nroom-1:0;
   dir=circle?(5-t/sideLength)&3:crossShape?(area==34?(1+t)&3:axis+2*t):(axis+t)&3;
  }else{
   if(t==count){
    if(crossShape)WORK_AT(64).y=area==34?290:288+axis;
    if(tomb||stone){
     uint rem=(axis+3)&3;
     WORK_AT(64).y=stone?(rem==0?1075:rem==1?1077:rem==2?1076:1074):(rem==0?447:rem==1?444:rem==2?446:445);
     turn=rem==0?2:rem==1?3:rem==2?0:1;
    }
    if(circle)joinRooms(nroom-1,0,2);
    if(area==92){
     LOOP for(uint z=0;z<4;z+=stepOnce){
      uint m=z<2?5+z:7+z;
      LOOP for(int i=int(nroom)-1;i>=0;i-=int(stepOnce))if(WORK_AT(64+i).x==m&&!WORK_AT(64+i).y){WORK_AT(64+i).y=735+z;break;}
     }
    }
   }
#ifdef WF_BIN_PACKET
   if(adaptive&&nroom==stopAt){
    uint group=sameLimit(nroom,want)&pendingRules;
    uint3 proposal=inspectStops(lowRoom,int(size));
    if(!proposal.x)return;
    uint distance=landingDistance(proposal);
    if(distance!=0xffffffffu){
     // Visits are ordered by difficulty. Keep the closer low-tier layout
     // if Hell is inadmissible. A valid Hell layout wins unless an exact
     // departure AND arrival independently corroborate the other layout.
     bool hell=(group&4u)!=0;
     if(hell&&area>=21&&area<=23&&(matched==1u||matched==2u)){
      int2 other=unpack(chosen.y-1);
      if(any(abs(other-unpack(proposal.y-1))>24))
       otherTowerStair=0x80000000u|pack(orig+other);
     }
     if(distance<=bestDistance||(hell&&!(leftOtherStair&&bestDistance==0))){
      chosen=proposal;bestDistance=distance;
     }
     matched|=group;
    }
    pendingRules&=~group;
    if(!pendingRules){
     allowedRules=matched?matched:7u;
     publishStops(chosen);
     return;
    }
    stopAt=roomLimit(1u<<firstbitlow(pendingRules),want);
   }
#endif
   if(nroom>=want)break;
   at=nroom-1-roll(rng)%nroom;
   dir=roomRoll(at)&3;
   if(WORK_AT(64+at).y)continue;
  }
  grow(at,dir,true);
 }
#ifdef WF_BIN_PACKET
 if(adaptive)return;
#endif
 if(nroom!=want)return;
 if(roomType==13)sewer=((roll(rng)&1)*2)+1;
 if(firstAct){if(area==28)turn=court;else turn=roll(rng)&3;}
 else if(!tomb&&roomType!=28)turn=roll(rng)&3;
 // Both ends of the sewers and the bridge use the same extremal search.
 uint extensions=area==28?1:area==47?7:area==107?4:0;
 LOOP for(uint j=0;j<extensions;j+=stepOnce){
  bool head=area==47?(j==0||j==3):area==107?j<2:true;
  uint dir=area==28?(court+2)&3:area==107?(j?1:3):j<2?1:j==2?0:j<5?2:sewer;
  uint from=nroom-1;
  if(head){from=getBest(dir);if(from>=nroom)return;}
  bool ok=grow(from,dir,area==47&&(j<2||j==3||j==4));
  if(!ok&&(area==28||(area==47&&j!=6)||(area==107&&j<2)))return;
  if(area==28)WORK_AT(64+nroom-1).y=167;
  if(area==47&&(j==2||j==5))WORK_AT(64+nroom-1).y=j==2?333:336;
  if(area==107)WORK_AT(64+nroom-1).y=!j?852:j==1?855:856;
 }
 if(area==107){bridge=nroom-1;turn=roll(rng)&1;}
 uint n=5,packedFamilies=0;
 if(firstAct){
  n=2;
  if(area==28){
   orig=(court==0?int2(14950,4900):court==1?int2(15110,4730):int2(15280,4905))-cell(nroom-1)*extent;
   packedFamilies=(roll(rng)&1)?(198|202<<8):(202|198<<8);
  }else{
   if(area<=12){packedFamilies=83|((area==8?95:91)<<8)|((area==9?99:87)<<16);n=(area==9||area==10)?3:2;}
   else if(area<=24)packedFamilies=139|((area==18?147:area==19?151:143)<<8);
   else if(area<=31){packedFamilies=236|((area==29?248:area==30?252:244)<<8)|(240<<16);n=area==31?2:3;}
   else{packedFamilies=291|(295<<8);n=area==35?2:1;}
  }
 }
 LOOP for(uint j=0;j<n;j+=stepOnce){
  uint fam=0;
  if(firstAct)fam=((packedFamilies>>(8*j))&255)+(area>=34?256:0);
  else{
   uint at=(info>>25)+j;
   fam=(get_families(at>>1)>>(16*(at&1)))&65535;
   if(fam==2000)fam=area==boss?460:472;
   if(fam==2001)fam=area==staff?468:0;
   if(fam==2002)fam=turn?854:853;
   if(area==64&&j==1)turn=3;
  }
  if(!fam)break;
  uint dir=(turn+3)&3;
  uint special=fam+(((fam>=1034?0x3120u:0x0213u)>>(turn*4))&15);
  if(area==64&&j<2){special=fam;dir=j+1;}
  if(area==107){special=fam;dir=turn?0:2;}
  uint mask=maskFor((dir+2)&3);
  int chosenRoom=-1;
  LOOP for(int i=int(nroom)-1;i>=0;i-=int(stepOnce))if(!WORK_AT(64+i).y&&WORK_AT(64+i).x==mask){chosenRoom=i;break;}
  if(chosenRoom<0){
   LOOP for(int k=int(nroom)-1;k>=0;k-=int(stepOnce)){
    if(WORK_AT(64+k).y)continue;
    if(grow(k,dir,false)){chosenRoom=int(nroom)-1;break;}
   }
  }
  if(chosenRoom<0)return;
  WORK_AT(64+chosenRoom).y=special;
  turn=(turn+1)&3;
 }
 // All waypoint/exit presets have now been assigned. Later decorations
 // only change the RNG stream. Keep the bounds of *all* rooms, but stop
 // the reverse file walk after the lowest numbered special room.
 int2 lo=lowRoom,hi=highRoom;int firstSpecial=int(nroom);
 LOOP for(uint r=0;r<nroom;r+=stepOnce){
  if(WORK_AT(64+r).y)firstSpecial=min(firstSpecial,int(r));
 }
 if(area==28){orig+=lo*extent;span=(hi-lo+1)*extent;mark(27,(court==0?int2(15000,4940):court==1?int2(15141,4800):int2(15280,4940))-orig);}
 if(area==107){
  lo.x--;hi+=1;
  orig=int2(7740,5600)+(lo-cell(bridge))*120;
  span=(hi-lo+1)*120;
  pin(108,7800-orig.x,0);
  LOOP for(int y=0;y<32;y+=int(stepOnce))WORK_AT(160+y).x=0;
  LOOP for(uint h=0;h<nroom;h+=stepOnce){
   int2 p=cell(h)+15;
   if(h==bridge)WORK_AT(160+p.y).x|=1u<<p.x;
   else LOOP for(int y=-1;y<=1;y+=int(stepOnce))WORK_AT(160+p.y+y).x|=7u<<(p.x-1);
  }
  uint cellsUsed=0;
  LOOP for(int y=0;y<32;y+=int(stepOnce))cellsUsed+=countbits(WORK_AT(160+y).x);
  uint steps=8*(nroom-1)+10*(cellsUsed-nroom);
  LOOP for(uint z=0;z<steps&&z<900;z+=stepOnce)roll(rng);
 }
 // Only these families choose between different warp files. All other
 // offsets are fixed once the special room and its direction are known.
 bool variant=firstAct?(area<=12||area>=34):(tomb||roomType==24||area==107||stone);
 if(variant&&((firstAct&&area!=8)||tomb||roomType==24)) {
  uint slot=roll(rng)%15;
  LOOP for(uint i=0;i<15;i+=stepOnce)WORK_AT(128+i)=uint4(i,0,0,0);
  LOOP for(uint i=0;i<15;i+=stepOnce){
   uint a=roll(rng)%15;uint b=roll(rng)%15;
   uint v=WORK_AT(128+a).x;WORK_AT(128+a).x=WORK_AT(128+b).x;WORK_AT(128+b).x=v;
  }
  uint need=max(2u,nroom/5+1);
  LOOP for(uint k=0;k<nroom*2&&need;k+=stepOnce){
   uint target=WORK_AT(128+slot).x;
   // A decoration prevents the extra draw for a new mask. Its actual
   // preset has no warp or waypoint, so only the occupied flag matters.
   LOOP for(int i=int(nroom)-1;i>=0;i-=int(stepOnce))if(!WORK_AT(64+i).y&&WORK_AT(64+i).x==target){WORK_AT(64+i).y=1;need--;break;}
   slot=(slot+1)%15;
  }
 }
 uint seenMask=0;
 uint draws=firstAct?(area<=12?9:1):(size==120?9:size>60?4:1);
 LOOP for(int i=int(nroom)-1;i>=firstSpecial;i-=int(stepOnce)){
  uint mask=WORK_AT(64+i).x,d=WORK_AT(64+i).y;
  uint raw=0;
  if(variant){
   raw=roll(rng);
   if(!d&&!(seenMask&(1u<<mask))){seenMask|=1u<<mask;roll(rng);}
   if(i>firstSpecial)LOOP for(uint k=0;k<draws;k+=stepOnce)roll(rng);
  }
  // Special room presets include waypoints. Their offsets are independent
  // of the warp file selection and consume no additional random draws.
  if(d>1){
   int2 offset=mazeWaypointOffset(d);
   if(offset.x>=0)markWaypoint((cell(i)-lo)*extent+offset);
   if(firstAct){
    uint def=d;
    uint file=def>=83&&def<=94?raw&1:def==288||def==289?raw&3:def>=291&&def<=294?raw&1:0;
    uint xy=warpXY(def*4+file);
    if(xy){
     uint slot=(def>=87&&def<=90)?2:((def>=91&&def<=94)||(def>=143&&def<=146)||(def>=240&&def<=247)||(def>=291&&def<=294))?1:0;
     uint exitId=area<=12?(slot==2?5:slot==1?area+4:area-(area<=10?6:5)):
                 area<=19?17:area==28?29:slot==1?area+1:area-1;
     mark(exitId,(cell(i)-lo)*extent+int2(xy&255,xy>>8));
    }
   }else{
    uint desc=pieceInfo(d),id=desc>>24;
    if(id){
     uint file=area==47&&d<=336?0:raw%max(1u,desc&7);
     int2 base=(cell(i)-lo)*int(size),p=base+unpack(getOffset(d,file));
     if(id==106)p=base+(file?int2(20,50):int2(40,30));
     if(id==161)p=base+int2(d==853?61:41,55);
     if(id==200)id=area+1;
     if(id==201)id=area==47?40:area==65?44:area-1;
     if(id==202)id=area==55?41:area==56?42:area==57?56:area==58?45:area==59?55:area==60?57:46;
     if(id==203)id=area==55?59:area==56?57:area==57?60:61;
     if(id==204)id=area==62?43:area-1;
     if(id==205)id=area==86||area==88?78:area-1;
     if(id==206)id=area==87?90:area==89?91:area+1;
     if(id==207)id=area==100?83:100;
     if(id==208)id=area==113?112:area==115?113:117;
     if(id==209)id=area==113?115:area==115?117:120;
     if(id==210)id=area==128?120:area-1;
     mark(id,p);
    }
   }
  }
 }
}
static uint2 jungleState;

int4 rect(uint k){return asint(WORK_AT(200+k));}
void setRect(uint k,int2 xy,int2 wh){WORK_AT(200+k)=asuint(int4(xy,wh));}
// Use literal rectangles to avoid the RX 580 failure where the packed
// dimensions contained the bit pattern of the player's X coordinate.
void initOtherRects(uint act){
 [branch]if(act==2){
  setRect(40,int2(5000,5000),int2(280,280));
  setRect(41,int2(5000,4600),int2(400,400));
  setRect(42,int2(4600,4360),int2(400,400));
  setRect(43,int2(4200,4120),int2(400,400));
  setRect(44,int2(3960,3720),int2(400,400));
  setRect(45,int2(3960,3560),int2(160,160));
  setRect(46,int2(12500,5000),int2(400,400));
  setRect(47,int2(7500,5000),int2(1000,1000));
  setRect(48,int2(7500,6500),int2(1000,1000));
  setRect(49,int2(7500,8000),int2(1000,1000));
  setRect(50,int2(10000,5000),int2(80,95));
  setRect(51,int2(10000,5595),int2(500,500));
  setRect(52,int2(10000,6595),int2(500,500));
  setRect(53,int2(10000,7595),int2(500,500));
  setRect(54,int2(10000,8595),int2(500,500));
  setRect(55,int2(15000,5000),int2(1000,1000));
  setRect(56,int2(15000,6500),int2(1000,1000));
  setRect(57,int2(15000,8000),int2(1000,1000));
  setRect(58,int2(15000,9500),int2(1000,1000));
  setRect(59,int2(15000,11000),int2(1000,1000));
  setRect(60,int2(15000,12500),int2(1000,1000));
  setRect(61,int2(15000,14000),int2(1000,1000));
  setRect(62,int2(17500,5000),int2(1000,1000));
  setRect(63,int2(17500,6500),int2(1000,1000));
  setRect(64,int2(17500,8000),int2(1000,1000));
  setRect(65,int2(20000,5000),int2(1000,1000));
  setRect(66,int2(22500,5000),int2(1000,1000));
  setRect(67,int2(22500,6500),int2(1000,1000));
  setRect(68,int2(22500,8000),int2(1000,1000));
  setRect(69,int2(22500,9500),int2(1000,1000));
  setRect(70,int2(22500,11000),int2(1000,1000));
  setRect(71,int2(22500,12500),int2(1000,1000));
  setRect(72,int2(22500,14000),int2(1000,1000));
  setRect(73,int2(22500,15500),int2(160,235));
  setRect(74,int2(25000,5000),int2(1000,1000));
 }
 [branch]if(act==3){
  setRect(75,int2(5000,5000),int2(320,240));
  setRect(76,int2(5000,4040),int2(320,960));
  setRect(77,int2(5320,3720),int2(320,960));
  setRect(78,int2(5000,3080),int2(320,960));
  setRect(79,int2(4960,2760),int2(400,320));
  setRect(80,int2(4960,2440),int2(400,320));
  setRect(81,int2(4960,2120),int2(400,320));
  setRect(82,int2(5040,2040),int2(240,80));
  setRect(83,int2(5000,1720),int2(320,320));
  setRect(84,int2(7500,5000),int2(1000,1000));
  setRect(85,int2(7500,6500),int2(1000,1000));
  setRect(86,int2(10000,5000),int2(1000,1000));
  setRect(87,int2(10000,6500),int2(1000,1000));
  setRect(88,int2(10000,8000),int2(1000,1000));
  setRect(89,int2(10000,9500),int2(1000,1000));
  setRect(90,int2(10000,11000),int2(200,200));
  setRect(91,int2(10000,11700),int2(200,200));
  setRect(92,int2(12500,5000),int2(1000,1000));
  setRect(93,int2(12500,6500),int2(90,110));
  setRect(94,int2(15000,5000),int2(120,120));
  setRect(95,int2(15000,5620),int2(120,120));
  setRect(96,int2(15000,6240),int2(120,120));
  setRect(97,int2(15000,6860),int2(120,120));
  setRect(98,int2(15000,7480),int2(120,120));
  setRect(99,int2(15000,8100),int2(120,120));
  setRect(100,int2(17500,5000),int2(1000,1000));
  setRect(101,int2(17500,6500),int2(1000,1000));
  setRect(102,int2(17500,8000),int2(205,145));
 }
 [branch]if(act==4){
  setRect(103,int2(5000,5000),int2(160,120));
  setRect(104,int2(5160,4840),int2(400,320));
  setRect(105,int2(5080,5160),int2(320,400));
  setRect(106,int2(5400,5320),int2(400,320));
  setRect(107,int2(7380,5600),int2(600,1080));
  setRect(108,int2(7500,5000),int2(600,600));
 }
 [branch]if(act==5){
  setRect(109,int2(5000,5000),int2(200,200));
  setRect(110,int2(3800,5000),int2(1200,240));
  setRect(111,int2(3000,4840),int2(800,320));
  setRect(112,int2(2680,4360),int2(320,800));
  setRect(113,int2(10000,5000),int2(1000,1000));
  setRect(114,int2(10000,6500),int2(320,320));
  setRect(115,int2(10000,7320),int2(1000,1000));
  setRect(116,int2(10000,8820),int2(160,160));
  setRect(117,int2(10000,9480),int2(800,320));
  setRect(118,int2(10000,10380),int2(1000,1000));
  setRect(119,int2(10000,11880),int2(160,160));
  setRect(120,int2(10000,12540),int2(100,140));
  setRect(121,int2(10000,13180),int2(110,135));
  setRect(122,int2(10000,13815),int2(400,400));
  setRect(123,int2(10000,14715),int2(400,400));
  setRect(124,int2(12500,5000),int2(420,420));
  setRect(125,int2(12500,5920),int2(1000,1000));
  setRect(126,int2(12500,7420),int2(1000,1000));
  setRect(127,int2(12500,8920),int2(1000,1000));
  setRect(128,int2(12500,10420),int2(1000,1000));
  setRect(129,int2(12500,11920),int2(1000,1000));
  setRect(130,int2(12500,13420),int2(1000,1000));
  setRect(131,int2(15000,5000),int2(200,260));
  setRect(132,int2(15000,5760),int2(275,275));
  setRect(133,int2(20000,7500),int2(1000,1000));
  setRect(134,int2(20000,8500),int2(400,400));
  setRect(135,int2(20000,14420),int2(1000,1000));
  setRect(136,int2(25000,5000),int2(215,240));
 }
}
#include "atlas.hlsli"
static uint sandRow,sandTail,iceRow,kurastSide;
static uint savedSand,forestKey,savedIce;
static int2 gateHint,riverHint;
static int2 desertA,desertB;
int2 fromAtlas(uint u){return int2(u&255,(u>>8)&255)*40;}
// The three intermediate origins use 4, 5 and 6 bits per axis.
// Each coordinate is on the two-cell lattice around the town.
int2 desertOrigin(uint row,uint j){
 if(j==0)return row<180?int2(4600,5000):int2(5000,4600);
 uint i=min(j,3u),width=i+3,mask=(1u<<width)-1;
 uint packed=sandCoords(row)>>(i==1?0:i==2?8:18);
 int2 origin=115-10*int(i)+2*int2(packed&mask,(packed>>width)&mask);
 if(j>=4){
  uint d=(sandEnd(row>>2)>>(8*(row&3)+2*(j-4)))&3;
  origin+=d==0?int2(0,10):d==1?int2(-4,0):d==2?int2(0,-4):int2(10,0);
 }
 return origin*40;
}
void sandLayout(uint row){
 sandRow=row;
 LOOP for(uint i=0;i<5;i+=stepOnce)setRect(41+i,desertOrigin(row,i==4?i+sandTail:i),i==4?int2(160,160):int2(400,400));
}
int4 iceBox(uint row,uint i){
 uint v=fetch_iceXY(row*3+i);
 return int4(fromAtlas(v),v>>16?int2(800,320):int2(320,800));
}
void snowLayout(uint row){
 iceRow=row;
 [loop]for(uint i=0;i<3;i+=stepOnce){
  int4 b=iceBox(row,i);setRect(i==2?117:111+i,b.xy,b.zw);
 }
}
void cityLayout(int2 xy){
 setRect(79,xy,int2(400,320));setRect(80,xy-int2(0,320),int2(400,320));
 setRect(81,xy-int2(0,640),int2(400,320));setRect(82,xy+int2(80,-720),int2(240,80));
 setRect(83,xy+int2(40,-1040),int2(320,320));
}
void treeLayout(uint key){
 uint packed=fetch_trees(key);
 int2 b=fromAtlas(packed),c=fromAtlas(packed>>16);
 WORK_AT(395)=uint4(5000,4040,0,0);
 WORK_AT(396)=uint4(b,key/10,0);WORK_AT(397)=uint4(c,key%5,(key%10)/5);
 bool swap=b.y<c.y;WORK_AT(398).x=swap?1:2;
 setRect(76,int2(5000,4040),int2(320,960));
 setRect(77,swap?c:b,int2(320,960));setRect(78,swap?b:c,int2(320,960));
 cityLayout(rect(78).xy-int2(40,320));
}
// The only seed work for world coordinates is selecting the atlas index.
void layoutAct(uint act){
 if(act==2)loadAtlas2();else if(act==3)loadAtlas3();else if(act==4)loadAtlas4();else loadAtlas5();
 uint2 r=uint2(game,666);roll(r);
 if(act==2){
  tombRoll(r);
  setRect(40,int2(5000,5000),int2(280,280));
  uint k=roll(r)&1;
  [loop]for(uint i=0;i<3;i+=stepOnce)k=k*8+(roll(r)&7);
  sandTail=(roll(r)&7)>>1;
  sandLayout(savedSand?savedSand-1:desertRow(k));
 }else if(act==3){
  kurastSide=roll(r)&1u;roll(r);uint head=10*(roll(r)%5);
  uint k=0;
  LOOP for(uint i=0;i<39;i+=stepOnce){
   uint parent=roll(r)&1;k=head+parent*5+roll(r)%5;
   if(fetch_trees(k))break;
  }
  jungleState=r;treeLayout(forestKey?forestKey-1:fetch_trees(k)?k:0);
 }else if(act==4){
  setRect(103,int2(5000,5000),int2(160,120));
  uint k=roll(r)&1;
  [loop]for(uint i=0;i<2;i+=stepOnce)k=k*4+(roll(r)&3);
  [loop]for(uint j=0;j<3;j+=stepOnce)setRect(104+j,fromAtlas(fetch_hellXY(k*3+j)),j==1?int2(320,400):int2(400,320));
 }else if(act==5){
  uint k=roll(r)&1;k|=(roll(r)&1)<<1;snowLayout(savedIce?savedIce-1:k);
 }
}
bool desertContains(int2 xy,int2 base){
 int2 local=xy-base;return all(local>=59)&&all(local<=339);
}
void recoverDesert(int2 station){
 if(any(station<3000)||any(station>7000))return;
 int2 q=int2(round(float2(station-19)/40.))*40+19;
 if(any(abs(q-station)>6))return;
 bool history=desertA.x!=0&&any(desertA!=q);
 bool fitsSeed=false,fitsA=!history,fitsB=!desertB.x||all(desertB==q);
 [loop]for(uint i=42;i<=44;i+=stepOnce){
  int4 box=rect(i);
  if(desertContains(q,box.xy)&&inside(person,box.xy,box.zw))fitsSeed=true;
  if(desertContains(desertA,box.xy))fitsA=true;
  if(desertContains(desertB,box.xy))fitsB=true;
 }
 // The three interiors in each atlas row are disjoint. Matching every
 // observation maximizes the history score, and the seed bonus (+12)
 // exceeds any difference in level preference and aligned origins (<=6).
 if(!fitsSeed||(history&&!(fitsA&&fitsB))){
  int best=-1;uint bestRow=sandRow;
  LOOP for(uint j=0;j<NSAND;j+=stepOnce){
   int score=0;bool ok=false;
   [loop]for(uint i=1;i<=3;i+=stepOnce){
    int2 b=desertOrigin(j,i);
    if(desertContains(q,b)&&inside(person,b,int2(400,400))){score+=4-int(i);ok=true;}
    if(history&&desertContains(desertA,b))score+=32;
    if(desertB.x&&any(desertB!=q)&&desertContains(desertB,b))score+=32;
    if(all(b==rect(i+41).xy))score++;
   }
   if(j==sandRow)score+=12;
   if(ok&&score>best){best=score;bestRow=j;}
  }
  if(best>=0&&bestRow!=sandRow){sandLayout(bestRow);savedSand=bestRow+1;}
 }
 if(any(desertA!=q)){desertB=desertA;desertA=q;}
}

// The layout rectangles survive until resolveTargets. Queue the edge ID in
// order and compute intersections once at the common target emission site.
void gate(uint id){
 uint i=pending++*3;
 cells[i]=id|131072;cells[i+1]=0;cells[i+2]=0;
}

#define NB 136
uint relkey(uint id){int2 d=(rect(id).xy-orig+1200)/40;return uint(d.x+64*d.y);}
void obstacle(int x,int y,int sx,int sy){
 LOOP for(int j=0;j<sy;j+=int(stepOnce))LOOP for(int i=0;i<sx;i+=int(stepOnce))WORK_AT((y+j)*10+x+i).x=0x200;
}
int2 kurastPreset(uint levelId,bool emitPins);
// Dry Hills goes straight to the waypoint shuffle. Far Oasis and Lost City
// draw a starting preset and place two or four obstacles before that pass.
void desertWaypoint(int2 entrance){
 obstacle(entrance.x,entrance.y,1,1);
 uint n=area==42?0:area==43?2:4;
 // HLSL 2018 evaluates both branches of ?:, including RNG side effects.
 uint start=0;
 if(n)start=advanceRng()&(n-1);
 LOOP for(uint j=0;j<=n;j+=stepOnce){
  uint kind=(start+j)&3;
  int w=(area==44&&kind==3)?1:2,h=(area==44&&kind==2)?1:2;
  shuffleRooms(64);
  LOOP for(uint k=0;k<64;k+=stepOnce){
   uint cellId=WORK_AT(121+k).x;int x=1+(cellId&7),y=1+(cellId>>3);
   if(!isFree(x,y))continue;
   if(j==n){markWaypoint(40*int2(x,y)+19);return;}
   if((w==2&&!isFree(x+1,y))||(h==2&&!isFree(x,y+1))||
      (w==2&&h==2&&!isFree(x+1,y+1)))continue;
   obstacle(x,y,w,h);advanceRng();break;
  }
 }
}
void mesaWaypoint(int2 lava){
 markWaypoint(lava+((lava.x%40==17)?int2(12,-13):int2(22,17)));
}
void solveField(bool first,bool observedSite){
 initFields();
 fieldRng=levelRng(area);
 if(first)setupField();
 else {
  W=10;H=span.y/40;regionFlags=0;

  loadOutdoorRows();
  uint key=relkey(area-1)+(area==106?0:(relkey(area+1)<<12))+(area<<24);
  uint idx=NB;
  LOOP for(uint k=0;k<NB;k+=stepOnce)if(get_bkey(k)==key){idx=get_bval(k);break;}
  if(idx==NB)return;
  uint tag=get_layoutInfo(3*idx);regionFlags=(tag>>8)&255;
  LOOP for(uint k=0;k<(tag&255);k+=stepOnce)advanceRng();
  LOOP for(int y=0;y<H;y+=int(stepOnce)){
   uint row=(get_layoutInfo(3*idx+((y+2)>>2))>>(8*((y+2)&3)))&255;
   UNROLL for(int x=0;x<10;x++){
    uint v=(get_rows10(row*5+x/2)>>(16*(x&1)))&65535;
    WORK_AT(y*10+x).x=(v&4095)|((v>>12)<<20);
   }
  }
  if(area==41){
   if(orig.y<5000)obstacle(0,9,7,1);else obstacle(9,0,1,7);
   advanceRng();
  }else if(area!=106){
   uint row=advanceRng()&7,seen=0;
   LOOP for(uint j=0;j<5;j+=stepOnce){
    uint w=get_desertRows(row*5+j),d=(w>>8)&15;
    if(w>=4096 && !(seen&(1u<<d))){advanceRng();seen|=1u<<d;}
    obstacle((w&255)%10,(w&255)/10,d<=2||d==6?2:1,d>=3?2:1);
   }
  }
 }
 // The wilderness and the shuffled layouts use the same border solver.
 LOOP for(uint j=0;j<(first?4:3);j+=stepOnce){
  borderSubs(first?j:j==2?3:area==106?j+1:2-j);
  if(!first||area==39)continue;
  if((j==0&&(regionFlags&12))||(j==2&&(regionFlags&16)))river(j==0?W-2:W/2-1);
  if(j==0){
   features();
   // Once the cave is stamped, the later substitutions cannot replace
   // it. Keep the middle river (flag 16) and all draws needed for the
   // stones, tower, cow portal or a still unobserved forest waypoint.
   bool fixedExit=(regionFlags&64)&&!(regionFlags&16);
   if(fixedExit&&(area<4||area==7||(area==5&&observedSite))){
    transitions();break;
   }
  }
  if(j==2)transitions();
  if(j==2&&(area<4||area>6||(area==5&&observedSite)))break;
 }
 if(first){finishOutdoor(observedSite);return;}

 uint count=(H-2)*8;
 shuffleRooms(count);
 LOOP for(uint k=0;k<count;k+=stepOnce){
  uint p=WORK_AT(121+k).x;int x=1+(p&7),y=1+(p>>3);
  if(!isFree(x,y))continue;
  uint f=(advanceRng()+1)&3;
  int2 d=area==43?int2(18,22):area==44?int2(15,30):area==106?((f&1)?int2(17,22):int2(12,17)):f<2?int2(31,26):f==2?int2(26,32):int2(21,32);
  mark(area==41?55:area==42?56:area==43?62:area==44?65:107,40*int2(x,y)+d);
  if(area==106)mesaWaypoint(40*int2(x,y)+d);
  if(!observedSite&&area>=42&&area<=44)desertWaypoint(int2(x,y));
  break;
 }
}
static int gw;
static bool jungleReady;
int neighbor(int c,uint dir){return c+(dir==0?-gw:dir==1?gw:dir==2?1:-1);}
bool pathAt(int k){return lookup[k].w>0&&lookup[k].w<15;}
int jungleIdx(uint part,int i){return WORK_AT(401+part).x+i%2+gw*(i/2);}
void jungle(){
 jungleReady=false;
 int left=min(5000,min(rect(77).x,rect(78).x)),top=rect(78).y;
 int right=max(5000,max(rect(77).x,rect(78).x))+320;
 gw=(right-left)/160+2;
 int len=gw*((5000-top)/160+2);
 uint which=area==76?0:area==77?3-WORK_AT(398).x:WORK_AT(398).x;
 LOOP for(uint k=0;k<3;k+=stepOnce){
  int2 p=(int2(WORK_AT(395+k).xy)-int2(left,top))/160+1;
  WORK_AT(401+k).x=p.x+gw*p.y;
 }
 uint2 r=jungleState;
 bool done=false;
 LOOP for(uint trial=0;trial<12&&!done;trial+=stepOnce){
  LOOP for(int t=0;t<len;t+=int(stepOnce))lookup[t]=0;
  LOOP for(uint part=0;part<3;part+=stepOnce){
   uint side;if(part==0)side=roll(r)&1;else side=WORK_AT(395+part).z&1;
   int start=WORK_AT(401+part).x;int branches=0;
   LOOP for(uint count=0;count<16&&branches<2;count+=stepOnce){
    LOOP for(int j=0;j<12;j+=int(stepOnce))lookup[jungleIdx(part,j)]=uint4(part+1,0,0,0);
    int row=5;
    if(part){lookup[start+5*gw+side].z=1;lookup[start+5*gw+1-side].z=2;}
    LOOP for(uint child=1;child<=2;child+=stepOnce){
     if(WORK_AT(395+child).w!=part)continue;
     uint d=WORK_AT(395+child).z;
     lookup[start+gw*(d==0?0:d<=2?3:1)+((d==2||d==4)?1:0)].z=1;
    }
    branches=part!=0;int steps=0;
    int number=(part+1)*100;
    LOOP for(int h=0;h<14&&row>=0;h+=int(stepOnce)){
     lookup[start+row*gw+side].y=number++;
     if(steps>0&&row>0){uint a=roll(r);if(a%3==0){steps=0;side^=1;continue;}}
     steps++;
     int beside=start+row*gw+1-side;
     if(steps>1&&beside/gw>1)if(!lookup[beside].z){branches++;lookup[beside].z=2;}
     row--;
    }
   }
   LOOP for(uint tries=0;branches>3&&tries<8;tries+=stepOnce){
    int drop=roll(r)%branches;
    LOOP for(int j=0;j<12;j+=int(stepOnce)){
     int pos=jungleIdx(part,j);
     if(lookup[pos].z==2){if(!drop){lookup[pos].z=0;break;}drop--;}
    }
    branches--;
   }
  }
  LOOP for(int k=gw;k<len-gw;k+=int(stepOnce)){
   uint4 v=lookup[k];if(!v.x)continue;
   uint dir=0;
   if(v.z==1){
    uint best=10000;
    LOOP for(uint j=0;j<4;j+=stepOnce){
     int u=neighbor(k,j);uint4 w=lookup[u];
     if(w.y&&w.y<best&&v.x==w.x){dir=8u>>j;best=w.y;}
    }
    LOOP for(uint j=0;j<4;j+=stepOnce){
     int u=neighbor(k,j);
     if(dir&(8u>>j))lookup[u].w|=8u>>(j^1);
     if(lookup[u].z==1&&v.x!=lookup[u].x)dir|=8u>>j;
    }
   }
   if(v.y)LOOP for(uint j=0;j<4;j+=stepOnce)if(abs(int(v.y)-int(lookup[neighbor(k,j)].y))==1)dir|=8u>>j;
   lookup[k].w|=dir;
  }
  done=true;
  LOOP for(int k=0;k<len;k+=int(stepOnce)){
   uint start=roll(r)&3;
   if(lookup[k].z!=2)continue;
   uint own=lookup[k].x,v=lookup[k].w;bool empty=!v;
   LOOP for(uint j=0;j<4;j+=stepOnce){
    uint d=(j+start)&3;int u=neighbor(k,d);
    if(lookup[u].x==own&&pathAt(u)){v|=128u>>d;break;}
   }
   if(!v){done=false;break;}
   if(empty){
    bool none=true;
    LOOP for(uint j=0;j<4;j+=stepOnce){
     uint d=(j+start)&3;int u=neighbor(k,d);
     if(lookup[u].x!=own&&lookup[u].z==2){v|=128u>>d;none=false;break;}
    }
    uint chance=roll(r)&1,again=roll(r)&3;
    if(none&&chance)LOOP for(uint j=0;j<4;j+=stepOnce){
     uint d=(j+again)&3;if(pathAt(neighbor(k,d))&&!(v&(128u>>d))){v|=128u>>d;break;}
    }
   }
   LOOP for(uint j=0;j<4;j+=stepOnce)if(v&(128u>>j))lookup[neighbor(k,j)].w|=128u>>(j^1);
   lookup[k].z=0;lookup[k].w|=v;
  }
 }
 if(!done)return;
 jungleReady=true;
 uint total=0;
 LOOP for(int j=0;j<12;j+=int(stepOnce)){uint v=lookup[jungleIdx(which,j)].w;if(v>15&&!(v&15))total++;}
 uint2 random=levelRng(area);uint order=roll(random)%(total==3?6:2),idx=0;
 LOOP for(int j=0;j<12;j+=int(stepOnce)){
  if((area==76&&j>=10)||(area==78&&j<2))continue;
  uint v=lookup[jungleIdx(which,j)].w;if(v<=15||(v&15))continue;
  uint code=(v>>4)&15;uint def=code<7?574+code:code<=10?573+code:584;if(!def||idx>=3)continue;
  uint permutation=order==0?36u:order==1?33u:order==2?24u:order==3?9u:order==4?18u:6u;uint f=(permutation>>(2*idx))&3;idx++;
  if(!f){
   int2 offset=jungleWaypointOffset(def+10*(area-76));
   if(offset.x>=0)markWaypoint(offset+160*int2(j%2,j/2));
  }
  if(f==2||area==77)continue;
  int2 delta=0;uint item=(area==76?0:20)+(def-575)*2+f;
  if(item==0)delta=int2(75,71);
  if(item==1)delta=int2(110,86);
  if(item==2)delta=int2(75,71);
  if(item==3)delta=int2(50,51);
  if(item==4)delta=int2(75,71);
  if(item==5)delta=int2(50,51);
  if(item==6)delta=int2(75,71);
  if(item==7)delta=int2(55,31);
  if(item==8)delta=int2(75,51);
  if(item==9)delta=int2(110,86);
  if(item==10)delta=int2(75,71);
  if(item==11)delta=int2(55,31);
  if(item==12)delta=int2(75,71);
  if(item==13)delta=int2(110,86);
  if(item==14)delta=int2(100,66);
  if(item==15)delta=int2(110,86);
  if(item==16)delta=int2(75,71);
  if(item==17)delta=int2(80,91);
  if(item==18)delta=int2(100,66);
  if(item==19)delta=int2(110,86);
  if(item==20)delta=int2(60,60);
  if(item==21)delta=int2(106,44);
  if(item==22)delta=int2(60,60);
  if(item==23)delta=int2(56,89);
  if(item==24)delta=int2(60,60);
  if(item==25)delta=int2(56,89);
  if(item==26)delta=int2(65,50);
  if(item==27)delta=int2(56,54);
  if(item==28)delta=int2(100,50);
  if(item==29)delta=int2(106,44);
  if(item==30)delta=int2(65,60);
  if(item==31)delta=int2(56,54);
  if(item==32)delta=int2(50,60);
  if(item==33)delta=int2(26,44);
  if(item==34)delta=int2(95,75);
  if(item==35)delta=int2(41,109);
  if(item==36)delta=int2(50,60);
  if(item==37)delta=int2(41,109);
  if(item==38)delta=int2(95,75);
  if(item==39)delta=int2(111,54);
  int2 targetPoint=delta+160*int2(j%2,j/2);
  mark(area==76?84+f:86+2*f,targetPoint);
 }
}

// Work only on a cache miss. All units below are subtiles.
static uint fixKind;
static int2 landmark,kurastBase,riverPin;
bool fits(int2 p, int4 b){return inside(p,b.xy,b.zw);}
int2 snapBase(int2 xy,int2 base,int pitch){
 return base+int2(round(float2(xy-base)/float(pitch)))*pitch;
}
bool plausibleCity(int2 b){
 return b.x>=4320&&b.x<=5600&&b.y>=1800&&b.y<=3400;
}
#include "act4.hlsli"
#include "izual.hlsli"
#include "kurast.hlsli"
#include "alignment.hlsli"

void locateOther(uint act){
 uint start=act==2?40:act==3?75:act==4?103:109;
 uint end=act==2?74:act==3?102:act==4?108:136;
 initOtherRects(act);
 layoutAct(act);
 calibrate(act);

 if(act==3&&kurastBase.x!=0){
   LOOP for(uint id=79;id<=83;id+=stepOnce){
    int4 b=rect(id);if(fits(person,b)){area=id;orig=b.xy;span=b.zw;return;}
   }
 }
 LOOP for(uint i=start;i<=end;i+=stepOnce){
  if(i==107)continue;
  int4 b=rect(i);
  // Before expansion all sides are at most 1200 subtiles. An invalid
  // rectangle must not shadow a later match or the river fallback.
  if(any(b.zw<=0)||any(b.zw>1200))continue;
  if(inside(person,b.xy,b.zw)){area=i;orig=b.xy;span=b.zw;break;}
 }
 if(!area&&act==4&&inside(person,int2(6000,5600),int2(3600,2100)))area=107;
}
// Only advance a room's own RNG. Keep side effects outside selection expressions.
uint roomVariant(uint id,uint skip,uint count){
 uint2 r=levelRng(id);
 LOOP for(uint j=0;j<skip;j+=stepOnce)roll(r);
 return roll(r)%count;
}
void otherActs(bool observedSite){
 if(!area||area==73||area==108||area>=131)return;
 uint a=area;
 if(a==50||a==51||a==61||a==93||a==102||a==120||a==121)return;
 if(a==74){
  uint k=roomVariant(a,62,4);
  // The Summoner spawns nine subtiles southeast of the journal.
  mark(154,k==0?int2(440,870):k==1?int2(20,455):k==2?int2(440,20):int2(875,440));
  return;
 }
 if(a==90){
  uint k=roomVariant(a,0,6);
  mark(87,k==1?int2(23,161):k==2?int2(163,151):k==3?int2(53,81):
          k==5?int2(173,161):int2(173,11));
  return;
 }
 if(a==91){
  uint k=roomVariant(a,0,6);
  mark(89,k==0?int2(48,56):k==1?int2(168,156):k==2?int2(28,166):
          k==3?int2(18,6):k==4?int2(148,126):int2(108,106));
  mark(151,k==3?int2(184,179):k==4?int2(97,97):int2(14,(k==1||k==5)?179:14));
  return;
 }
 if(a==94){
  uint k=roomVariant(a,0,3);
  mark(80,k==0?int2(1,57):k==1?int2(57,1):int2(22,11));
  mark(169,k==0?int2(65,60):k==1?int2(56,70):int2(86,105));
  return;
 }
 if(a>=95&&a<=99){
  uint k=roomVariant(a,0,2);
  if(a==95)pin(80,57,k?21:11);
  if(a==96)mark(81,k?int2(57,6):int2(6,12));
  if(a==97)mark(81,k?int2(1,62):int2(62,96));
  if(a==98)mark(82,k?int2(1,47):int2(52,6));
  if(a==99)mark(82,k?int2(52,1):int2(67,6));
  return;
 }
 if(a==114){
  uint k=roomVariant(a,2,4);
  mark(113,k==0?int2(100,11):k==1?int2(10,150):k==2?int2(5,275):int2(290,86));
  mark(153,k==0?int2(63,267):k==1?int2(171,57):k==2?int2(50,58):int2(53,67));
  return;
 }
 if(a==116||a==119){
  uint k=roomVariant(a,1,6);
  mark(a-1,k==0?int2(130,1):k==1?int2(75,91):k==2?int2(25,21):
           k==3?int2(45,145):k==4?int2(5,135):int2(25,16));
  return;
 }
 if(a==122||a==123){
  uint k=roomVariant(a,4,3);
  if(a==123)markWaypoint(k==0?int2(279,279):k==1?int2(344,119):int2(14,119));
  mark(a+1,k==0?int2(68,333):k==1?int2(258,368):int2(228,13));
  return;
 }
 if(a==124){
  uint k=roomVariant(a,0,4);
  mark(155,k==0?int2(394,205):k==1?int2(205,20):k==2?int2(206,391):int2(20,205));
  return;
 }
 if(a>=125&&a<=127){
  uint2 r=levelRng(a);
  uint2 child=newRoom(r);
  uint k=roll(child)&3;
  mark(156,k==0?int2(140,459):k==1?int2(174,174):k==2?int2(185,220):int2(415,169));
  return;
 }
 if(a==40){gate(41);return;}
 if(a>=41&&a<=45){gate(a-1);if(a<45)gate(a+1);return;}
 if(a==46){mark(162,tombDoor(boss));return;}
 if(a>=52&&a<=54){
  uint2 r=levelRng(a);LOOP for(uint j=0;j<4;j+=stepOnce)roll(r);
  LOOP for(uint k=0;k<4;k+=stepOnce){
   uint f=roll(r)&1;
   if(k==0)pin(a-1,0,(a==52?155:152)-5*f);
   if(k==1){if(a==54)pin(74,73,73);else pin(a+1,12,15);}
   if(k==2)pin(a-1,(a==52?149:147)-10*f,0);
   if(k==3&&a!=54){if(a==52)f=0;pin(a+1,132+10*f,135+10*f);}
   LOOP for(uint t=0;t<4;t+=stepOnce)roll(r);
  }return;
 }

 if(a>=75&&a<=83){
  if(a==75)gate(76);
  if(a>=76&&a<=78){if(a==76)gate(75);if(a==78)gate(79);LOOP for(uint i=76;i<=78;i+=stepOnce)if(a!=i)gate(i);}
  if(a>=79){gate(a-1);if(a!=83)gate(a+1);}
  if(a>=76&&a<=78)jungle();
  if(a>=79&&a<=81){
   if(!observedSite){
    int2 wp=kurastPreset(area,false);
    if(wp.x)markWaypoint(wp);
   }
   if(a>=80)kurastPreset(area,true);
  }
  return;
 }
 if(a==106&&riverPin.x&&inside(riverPin,orig,span)){
   gate(105);
   mark(107,riverPin-orig);mesaWaypoint(riverPin-orig);return;
 }
 if(a>=103&&a<=106){
  if(a!=103)gate(a-1);
  if(a!=106)gate(a+1);
  if(a==105)izual();
  return;
 }

 if(a==111)markWaypoint(span.x==800?int2(779,269):int2(299,749));
 if(a>=109&&a<=112){if(a!=109)gate(a-1);if(a!=112)gate(a+1);else if(span.x==320)pin(113,171,47);else pin(113,47,146);return;}
 if(a==117){if(span.x==800){pin(115,737,152);pin(118,52,146);}else{pin(115,152,742);pin(118,146,57);}return;}
 loadMazeInfo();mazeRequest=get_mInfo(area);
}

void spiderTargets(){
 uint a=area;
 uint2 r=levelRng(a);LOOP for(uint j=0;j<4;j+=stepOnce)roll(r);
 LOOP for(uint k=0;k<4;k+=stepOnce){
  uint f=roll(r)%3;
  if(k==2)mark(76,int2(80,0)+unpack(getOffset(659,f)));
  if(k==3&&a==85)mark(165,int2(80,80)+unpack(getOffset(663,f)));
  LOOP for(uint t=0;t<4;t+=stepOnce)roll(r);
 }
}

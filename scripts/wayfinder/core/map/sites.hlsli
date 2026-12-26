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
 if(from==109&&(to==121||to>=133))return true;
 uint exact=(flags>>8)&~(flags>>16)&255;
 LOOP while(exact){
  uint i=firstbitlow(exact);exact&=exact-1;
  uint id=(WF_WORD(WF_IDS+(i>>2))>>(8*(i&3)))&255;
  if(id==to&&all(abs(local-unpack(WF_WORD(WF_POINTS+i)))<=12))return true;
 }
 return false;
}

// A missed sample between a waypoint and a door can look like a transfer.
// Validate a real exit on the newly resolved map, even after a pending frame
// discarded the old public slots. A boss, chest or approximate gate won't do.
bool atResolvedExit(uint to){
 uint2 order=uint2(routeIds(area),tailIds(area));
 LOOP for(uint i=0;i<WF_CAPACITY;i++){
  uint id=(order[i>>2]>>(8*(i&3)))&255;
  if(!id||id>136||(to&&id!=to)||(approximate&(1u<<i)))continue;
  uint p=i<4?pins[i&3]:extraPins[i&3];
  if(p&&all(abs(person-orig-unpack(p-1))<=12))return true;
 }
 return false;
}

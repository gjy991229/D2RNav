// The mesa exit occupies one 8x8-tile border preset. Even-length seams
// select the lower of the two middle cells, not the line between them.
int2 mesaDoor(int4 a,int4 b){
 int2 lo=max(a.xy,b.xy),hi=min(a.xy+a.zw,b.xy+b.zw);
 return (lo+hi)/2-(hi.x>lo.x?int2(20,0):int2(0,20));
}
bool gatePosition(uint id,out int2 p){
 if(area>=103&&area<=106){
  p=(min(area,id)==103?int2(5160,5086):mesaDoor(rect(area),rect(id)))-orig;
  return true;
 }
 int4 b=rect(id);
 int2 lo=max(orig,b.xy),hi=min(orig+span,b.xy+b.zw);
 p=(lo+hi)/2-orig;
 return !any(hi<lo)&&any(hi!=lo);
}
bool lavaInside(int2 p,int4 city){
 // WarpLava can only occupy a non-border cell.
 return inside(p,city.xy+40,city.zw-80);
}
void calibrateHell(){
 riverPin=0;
 int2 door=0,lava=0;
 if(fixKind>=317&&fixKind<=322){
  int2 tile=snapBase(landmark,int2(0,0),40);
  if(all(abs(landmark-tile)<=9)){
   if(fixKind<=318)lava=tile+(fixKind==317?int2(12,17):int2(17,22));
   else door=tile+(fixKind==319?int2(20,40):fixKind==320?int2(0,20):
                    fixKind==321?int2(20,0):int2(40,20));
  }
 }
 // Prefer the actual WarpLava scene to a nearby or outgoing waypoint.
 if(!lava.x&&stationAct==4&&all(abs(stationPos-person)<96)){
  int2 q=stationPos;
  int2 a=snapBase(q,int2(29,9),40),b=snapBase(q,int2(34,34),40);
  if(all(abs(q-a)<=4))lava=a+int2(-12,13);
  else if(all(abs(q-b)<=4))lava=b-int2(22,17);
 }
 if(any(abs(door-person)>160))door=0;
 if(any(abs(lava-person)>160)||!inside(lava,int2(4680,4120),int2(1600,1880)))lava=0;
 if(!door.x&&!lava.x&&!gateHint.x&&!riverHint.x)return;

 int4 a0=rect(104),b0=rect(105),c0=rect(106);
 int2 entrance=mesaDoor(a0,b0),exitDoor=mesaDoor(b0,c0);
 int2 stair=lava.x?lava:riverHint;
 bool entrySeen=all(door==entrance);
 bool exact=(!door.x||entrySeen||all(door==exitDoor))&&
            (!gateHint.x||all(gateHint==exitDoor))&&(!stair.x||lavaInside(stair,c0));
 if(!exact){
  // A doorway identifies both adjacent rectangles. For a staircase alone,
  // retain as much of the seed layout as possible. Never synthesize a city
  // box around the player, which would capture the adjacent plains.
  int best=0;
  int4 ra=a0,rb=b0,rc=c0;
  LOOP for(uint k=0;k<32;k+=stepOnce){
   int4 a=int4(fromAtlas(fetch_hellXY(k*3)),a0.zw);
   int4 b=int4(fromAtlas(fetch_hellXY(k*3+1)),b0.zw);
   int4 c=int4(fromAtlas(fetch_hellXY(k*3+2)),c0.zw);
   int2 firstDoor=mesaDoor(a,b),lastDoor=mesaDoor(b,c);
   bool direct=all(door==firstDoor)||all(door==lastDoor);
   bool known=all(gateHint==lastDoor);
   bool warp=lavaInside(stair,c);
   if(!direct&&!known&&!warp)continue;
   int score=(direct?512:0)+(known?256:0)+(warp?128:0);
   if(fits(person,a)||fits(person,b)||fits(person,c))score+=32;
   if(warp&&fits(person,c)&&all(abs(stair-person)<=32))score+=16;
   if(all(c.xy==c0.xy))score+=4;
   if(all(b.xy==b0.xy))score+=2;
   if(all(a.xy==a0.xy))score++;
   if(score>best){best=score;ra=a;rb=b;rc=c;}
  }
  if(best){
   setRect(104,ra.xy,ra.zw);setRect(105,rb.xy,rb.zw);setRect(106,rc.xy,rc.zw);
   exitDoor=mesaDoor(rb,rc);
  }
 }
 if(all(door==exitDoor))gateHint=exitDoor;
 if(lavaInside(stair,rect(106)))riverHint=stair;
 if(lavaInside(riverHint,rect(106)))riverPin=riverHint;
}

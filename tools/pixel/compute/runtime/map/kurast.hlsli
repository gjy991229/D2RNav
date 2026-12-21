// Lower Kurast, Bazaar and Upper Kurast use the same waypoint preset.
// The shuffle is local to the level. Never advance the forest RNG here.
static uint templeLevel;
static uint2 temples;
int2 kurastPreset(uint levelId,bool emitPins){
 if(emitPins&&templeLevel==levelId){
  UNROLL for(uint i=0;i<2;i++)if(temples[i])mark(94+(levelId-80)*2+i,unpack(temples[i]-1));
  return 0;
 }
 templeLevel=levelId;temples=0;
 W=10;H=8;regionFlags=0;
 fieldRng=levelRng(levelId);
 skipRng(10);
 LOOP for(uint k=0;k<80;k+=stepOnce)WORK_AT(k).x=(k%10==0||k%10==9||k<10||k>=70)?512:0;
 bool bazaar=levelId==80;
 if(levelId!=79){
  obstacle(3,bazaar?3:4,1,1);obstacle(6,bazaar?3:4,1,1);
  if(!bazaar)obstacle(4,1,2,1);
 }
 // Temples occupy 2x2; the last optional pass places the waypoint.
 LOOP for(uint j=levelId==79?2:0;j<(emitPins?2:3);j+=stepOnce){
  shuffleRooms(48);
  LOOP for(uint k=0;k<48;k+=stepOnce){
   uint p=WORK_AT(121+k).x;int x=1+(p&7),y=1+(p>>3);
   if(!isFree(x,y))continue;
   if(j==2)return int2(x,y)*40+14;
   if(!isFree(x+1,y)||!isFree(x,y+1)||!isFree(x+1,y+1))continue;
   obstacle(x,y,2,2);
   int2 u=int2(40*x+(bazaar&&!j?30:20),40*y+(bazaar?(j?35:20):(j?30:20)));
   if(j)temples.y=pack(u)+1;else temples.x=pack(u)+1;
   if(emitPins)mark((bazaar?94:96)+j,u);
   break;
  }
 }
 return 0;
}
bool cityInAtlas(int2 xy){
 LOOP for(uint j=0;j<NCITIES;j+=stepOnce)if(all(fromAtlas(fetch_cities(j))==xy))return true;
 return false;
}
// Always switch all three jungle rectangles together. Keeping just a shifted
// Flayer rectangle would leave its cells and upstream gates in the old layout.
void applyForest(uint key){
 treeLayout(key);
 forestKey=key+1;
 kurastBase=rect(79).xy;
}
void alignCity(int2 city){
 if(all(city==rect(79).xy)){kurastBase=city;return;}
 int shortest=100000;uint pick=50;
 LOOP for(uint j=0;j<50;j+=stepOnce){
  uint v=fetch_trees(j);if(!v)continue;
  int2 b=fromAtlas(v),c=fromAtlas(v>>16);
  int2 flayer=b.y<c.y?b:c;
  if(any(flayer!=city+int2(40,320)))continue;
  int2 d=abs((b.y<c.y?c:b)-rect(77).xy);
  int score=d.x+d.y;
  if(score<shortest){shortest=score;pick=j;}
 }
 if(pick<50)applyForest(pick);
}
int2 chooseCity(){
 int2 city=rect(79).xy;
 if(fixKind>=310&&fixKind<=316){
  int2 offset=fixKind==310?int2(160,280):fixKind==311?int2(120,-200):fixKind==312?int2(240,-200):
              fixKind==313?int2(120,-480):fixKind==314?int2(240,-480):fixKind==315?int2(80,-720):int2(40,-880);
  int2 b=snapBase(landmark-offset,int2(4960,3080),320);
  if(all(abs(landmark-offset-b)<=14)&&cityInAtlas(b)){return b;}
 }
 bool station=stationAct==3&&all(abs(stationPos-person)<=160);
 int2 q=station?stationPos:person;
 if(q.y>=5000||q.x<4320||q.x>=6000)return 0;
 bool jungleHere=fits(q,rect(76))||fits(q,rect(77))||fits(q,rect(78));
 bool cityHere=inside(q,city-int2(0,1040),int2(400,1360));
 // An unmarked player in a known area is never a reason to change its map.
 if(!station&&(cityHere||jungleHere))return 0;
 int2 rel=q-int2(99,-856),trav=snapBase(rel,int2(4960,3080),320);
 bool travMatch=all(abs(rel-trav)<=6)&&cityInAtlas(trav)&&inside(person,trav+int2(40,-1040),int2(320,320));
 // A shifted city beacon can resemble Travincal in another layout.
 // An exact match to this layout wins before considering alternate rows.
 if(travMatch&&all(trav==city)){return trav;}
 int2 wp=snapBase(q,int2(14,14),40);
 // A marsh fix can leave several plausible Flayer origins. A later, tight
 // city-grid observation can disambiguate them even inside the cached forest.
 bool refineForest=forestKey&&station&&all(abs(wp-q)<=3);
 // Some sewer/temple doors are six subtiles off the (14,14) waypoint
 // lattice. Never displace a valid city on that loose a match.
 if(q.y<3720&&all(abs(wp-q)<=(cityHere?3:6))&&(!jungleHere||refineForest)){
  // Match only the interior 8x6 lattice and require the player in the same
  // rectangle. Reconstruct each local station once, even for overlapping rows.
  // Prefer the expected level. An exact match in the current layout
  // has score zero; reuse the temple locations from this shuffle.
  int best=100000;int2 chosenCity=0;
  uint preferred=79+uint(max(0,city.y+319-wp.y))/320;
  bool tryFirst=false; if(cityHere&&wp.y>=city.y-640&&preferred<=81)tryFirst=fits(person,rect(preferred));
  LOOP for(int j=tryFirst?-1:0;j<3;j+=int(stepOnce)){
   uint id=j<0?preferred:79+j;
   int2 local=kurastPreset(id,false);
   if(j<0){
    if(all(wp==rect(id).xy+local)){kurastBase=city;return 0;}
    continue;
   }
   LOOP for(uint k=0;k<NCITIES;k+=stepOnce){
    int2 base=fromAtlas(fetch_cities(k)),origin=base-int2(0,320*j);
    int2 d=wp-origin;
    if(any(d<54)||any(d>int2(334,254))||!inside(person,origin,int2(400,320)))continue;
    bool exact=all(d==local);
    if(!exact&&!station)continue;
    int2 dist=abs(base-city);
    int score=(exact?0:8192)+dist.x+dist.y;
    if(score<best){best=score;chosenCity=base;}
   }
  }
  if(chosenCity.x&&(best<8192||!travMatch)){return chosenCity;}
 }
 if(travMatch){return trav;}
 if(!station||cityHere||jungleHere)return 0;
 uint pick=50;int score=100000;
 LOOP for(uint j=0;j<50;j+=stepOnce){
  uint v=fetch_trees(j);if(!v)continue;
  int2 b=fromAtlas(v),c=fromAtlas(v>>16);
  int2 swamp=b.y<c.y?c:b,flayer=b.y<c.y?b:c;
  bool marsh=inside(q,swamp,int2(320,960));
  if(!marsh&&!inside(q,flayer,int2(320,960)))continue;
  int2 origin=marsh?swamp:flayer;
  if(!inside(person,origin,int2(320,960)))continue;
  int2 d=abs(q-origin-int2(160,480));
  int2 drift=abs(flayer-int2(40,320)-city);
  int s=d.x+d.y+(marsh?0:320)+(drift.x+drift.y)/4;
  if(s<score){score=s;pick=j;}
 }
 if(pick<50)applyForest(pick);
 return 0;
}
void calibrateKurast(){
 int2 chosen=chooseCity();
 if(chosen.x)alignCity(chosen);
}

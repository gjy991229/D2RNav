void locateAndPublish(){
 uint g=bins[0].words[217],act=bins[0].words[219];
 bool fresh=bins[0].words[216]==SEED_KEY&&bins[0].words[218]==~g;
 if(!fresh){
  // Only restore a consistent seed. A replica cannot prove where the hero
  // landed while bin zero was unavailable.
  bool disagree=false;
  LOOP for(uint i=1;i<4;i++){
   if(used(counts[i])>252)continue;
   uint h=bins[i].words[252],a=bins[i].words[253];
   if(a<1||a>5||bins[i].words[254]!=~h||bins[i].words[255]!=proof(h,a))continue;
   if(fresh&&h!=g)disagree=true;
   g=h;fresh=true;
  }
  fresh=fresh&&!disagree;
  if(fresh){
   bins[0].words[216]=SEED_KEY;bins[0].words[217]=g;bins[0].words[218]=~g;
   bins[0].words[220]=0;bins[0].words[221]=0;act=0;
   bins[0].words[237]=0;bins[0].words[230]=0;
  }
 }
 if(face<6||!observed||(fresh&&bins[0].words[221]==stHash))bins[0].words[224]=0;
 else if(stage&&face>=6&&observed>=12)bins[0].words[224]=0x427019b0u^face;
 bins[0].words[WF_POSITION]=0;
 if(!fresh){
  bins[0].words[216]=0;bins[0].words[WF_SEED]=0;bins[0].words[218]=0;
  clearScene(WF_EMPTY,0);
  return;
 }
 uint prior=(act>=1&&act<=5&&bins[0].words[220]==proof(g,act))?act:0;
 act=prior;
 float3 eye=cam[12].xyz,back=cam[11].xyz;
#ifdef NAV_DIRECT
 if(abs(back.y)<.025){clearScene(WF_SEEDED,act);return;}
 float2 hero=cameraPlayer(eye,back);
 bool seen=false;
#else
 float2 hero=eye.xz;
 if(abs(back.y)>.025)hero-=back.xz*(eye.y/back.y);
 bool seen=actorIndex!=0xffffffffu;
 if(seen)hero=worldXZ(lights[lightOffset(actorIndex&65535)].xyz);
 hero*=.5;
#endif
 if(any(hero<0)||any(hero>65534)){clearScene(WF_SEEDED,act);return;}
 game=g;person=int2(round(hero));
 bins[0].words[WF_POSITION]=pack(person);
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
 uint lv=bins[0].words[WF_AREA],o=bins[0].words[WF_ORIGIN],z=bins[0].words[WF_SPAN];
 uint flags=bins[0].words[WF_FLAGS]&0xffffffu;
 uint prev=bins[0].words[242],motion=bins[0].words[226];
 bool history=prior&&g==bins[0].words[238]&&bins[0].words[230]==(proof(g,prior)^prev^motion);
 uint last=history?((motion>>8)&255):0;
 uint portal=history&&act==prior?motion>>24:0;
 bool validLast=last&&lv==last&&act==prior&&(flags&7)==act&&
      bins[0].words[237]==sceneProof(g,lv,o,z,flags);
 if((marks&bit)&&landmarkIndex!=0xffffffffu){
  uint k=lightOffset(landmarkIndex&65535);
  uint kind=uint(lights[k+1].w);
  if((kind<317?3:4)==act){
   fixKind=kind;
   landmark=int2(round((worldXZ(lights[k].xyz)-5)*.5));
  }
 }
 if((sites&bit)&&siteIndex!=0xffffffffu){
   uint k=lightOffset(siteIndex&65535);
   float2 p=stationXZ(lights[k].xyz)*.5;
   if(siteAct(lights[k+1].w,int2(p))==act){
    stationAct=act;stationPos=int2(round(p));
   }
 }
 // Geometry corrections are valid only in their original game.
 uint geom=bins[0].words[232],gh=bins[0].words[234],rh=bins[0].words[235],lastSignal=bins[0].words[243];
 bool geomValid=bins[0].words[233]==(proof(g,0x48443133u)^geom^(gh*0x9e3779b9u)^(rh*16777619u)^lastSignal);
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
 if(bins[0].words[231]==(proof(g,42)^bins[0].words[254]^(bins[0].words[255]*16777619u))){
  desertA=unpack(bins[0].words[254]);desertB=unpack(bins[0].words[255]);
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
     bins[0].words[254]=pack(desertA);bins[0].words[255]=pack(desertB);
     bins[0].words[231]=proof(g,42)^pack(desertA)^(pack(desertB)*16777619u);
    }
    geom=savedWest|(savedEast<<7)|(savedSand<<14)|(forestKey<<23)|(savedIce<<29);
    gh=pack(gateHint);rh=pack(riverHint);
    bins[0].words[232]=geom;bins[0].words[234]=gh;bins[0].words[235]=rh;bins[0].words[243]=evidence;
    bins[0].words[233]=proof(g,0x48443133u)^geom^(gh*0x9e3779b9u)^(rh*16777619u)^evidence;
    bins[0].words[238]=g;bins[0].words[WF_AREA]=lv;
    bins[0].words[WF_ORIGIN]=o;bins[0].words[WF_SPAN]=z;
    flags=storeTargets(lv,act);
    bins[0].words[237]=sceneProof(g,lv,o,z,flags);
   }
 }
 bins[0].words[219]=act;bins[0].words[220]=proof(g,act);
 LOOP for(uint j=1;j<4;j++)if(used(counts[j])<=252){
  bins[j].words[252]=g;bins[j].words[253]=act;bins[j].words[254]=~g;bins[j].words[255]=proof(g,act);
 }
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
 bins[0].words[226]=motion;
 bins[0].words[230]=proof(g,act)^pack(person)^motion;
 // Byte 0 holds the signed residuals. Byte 1 hides selected HUD slots
 // without removing their coordinates from physical door validation.
 bins[0].words[WF_FILTERED]=pack(whole);
 bins[0].words[WF_FRACTION]=fracCode|(hiddenTargets(lv)<<8);
 bins[0].words[WF_FLAGS]=flags|(uint(seen)<<24);
 bins[0].words[242]=pack(person);
#ifdef NAV_EDGE_CACHE
 if(flags&0xff00u){ DeviceMemoryBarrier(); muLayout(); }
#endif
 publish((flags&0xff00u)?WF_GUIDING:WF_LOCATED);
}

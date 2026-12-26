// The Plains use an 8 x 10 mesa, with the same substitutions as the City.
// Only the two protected stairs vary before the first substitution pass.
void izual(){
 initFields();
 W=8;H=10;regionFlags=0;
 fieldRng=levelRng(105);
 skipRng(8); // First rotation of each of the four edges and four corners.
 LOOP for(int i=0;i<80;i+=int(stepOnce)){
  int x=i%8,y=i/8;
  // Normalize mesa presets 799..806 to the border solver's IDs 4..11.
  uint d=y==0?(x==0?9:x==7?10:6):y==9?(x==0?8:x==7?11:4):x==0?5:x==7?7:0;
  WORK_AT(i).x=d?(d<<20)|0x201u:0u;
 }
 UNROLL for(uint j=0;j<2;j++){
  int2 p=(mesaDoor(rect(105),rect(104+2*j))-orig)/40;
  p=clamp(p,int2(0,0),int2(7,9));
  WORK_AT(p.y*8+p.x).x|=0x400u;
 }
 LOOP for(uint pass=1;pass<=3;pass+=stepOnce)borderSubs(pass);

 // 817, 818 twice, 819 twice, 820 twice, then Izual (822).
 // A preset consumes a rotation only on its first successful placement.
 uint used=0;
 LOOP for(uint j=0;j<8;j+=stepOnce){
  uint kind=(j+1)/2;
  int w=kind==0?3:kind<=2?2:1;
  int h=kind==0?3:kind==1||kind==3?2:1;
  shuffleRooms(48);
  LOOP for(uint k=0;k<48;k+=stepOnce){
   uint cell=WORK_AT(121+k).x;
   int x=1+int(cell%6),y=1+int(cell/6);
   if(x+w>W||y+h>H)continue;
   bool fits=true;
   LOOP for(int v=0;v<h&&fits;v+=int(stepOnce))
    LOOP for(int u=0;u<w;u+=int(stepOnce))
     if(!isFree(x+u,y+v)){fits=false;break;}
   if(!fits)continue;
   if(j==7){mark(163,40*int2(x,y)+18);return;}
   if(!(used&(1u<<kind))){used|=1u<<kind;advanceRng();}
   LOOP for(int v=0;v<h;v+=int(stepOnce))
    LOOP for(int u=0;u<w;u+=int(stepOnce))WORK_AT((y+v)*8+x+u).x=0x200u;
   break;
  }
 }
}

// All seven doors are traversable even though only the true tomb is drawn.
int2 tombDoor(uint id){
 return id==66?int2(35,35):id==67?int2(29,126):id==68?int2(30,206):id==69?int2(24,285):id==70?int2(133,32):id==71?int2(214,25):int2(295,32);
}
// Only the publisher is active here. The solver no longer needs cells.
// Each maze room contributes at most one target plus at most eight configured anchors.
static uint pending;
void assignTarget(uint id,int2 p,bool estimated){
 uint i=pending++*3;
 cells[i]=id|(uint(estimated)<<16);
 cells[i+1]=asuint(p.x);
 cells[i+2]=asuint(p.y);
}
void pin(uint name,int x,int y){assignTarget(name,int2(x,y),false);}
void mark(uint name,int2 p){assignTarget(name,p,false);}

// The actual beacon supersedes a predicted room, never a different area.
static uint waypoint;
static bool waypointEstimate;
void markWaypoint(int2 p){waypoint=pack(p)+1;waypointEstimate=false;}
void estimateWaypoint(int2 p){waypoint=pack(p)+1;waypointEstimate=true;}

#include "nav_targets.hlsli"

bool gatePosition(uint id,out int2 p);
void resolveTargets(){
 uint first=routeIds(area),more=tailIds(area);
 LOOP for(uint n=0;n<pending;n+=stepOnce){
   uint entry=cells[n*3];
   int2 p=asint(uint2(cells[n*3+1],cells[n*3+2]));
   uint id=entry&65535;
   bool estimated=(entry&65536)!=0;
   if(entry&131072){
    if(!gatePosition(id,p))continue;
    estimated=area<103||area>106;
   }
   if(!id||any(p<0)||any(p>span))continue;
   LOOP for(uint s=0;s<(more?8:4);s+=stepOnce){
    uint i=s&3;
    if((((s<4?first:more)>>(8*i))&255)!=id)continue;
    if((s<4?pins[i]:extraPins[i])!=0)continue;
    if(s<4)pins[i]=pack(p)+1;else extraPins[i]=pack(p)+1;
    if(estimated)approximate|=1u<<s;
    break;
   }
 }
}

// The producer dispatches one 128-thread group for the N packet.
// The linker aliases the 4608-word lookup table with the monster scratch arena.
namespace nav {
#define NAV_DIRECT 1
#define RANGE_FACTOR 0.8
// The linker runs the original 8 x 4 lighting pass in the z=0 plane.
#define WORKERS 128

// Intersect the view ray with the DS1 plane. HD terrain displaces the
// actor along the ray; a constant eye-to-actor height leaves that displacement
// in both logical axes (about 21 subtiles on the Fortress platform).
float2 cameraPlayer(float3 eye,float3 back){
 return (eye.xz-back.xz*(eye.y/back.y))*.5-.5;
}
float2 stationXZ(float3 v){
 float height=v.x*cam[9].y+v.y*cam[10].y+v.z*cam[11].y+cam[12].y;
 return worldXZ(v)-height*1.22474487;
}

static const uint SEED_KEY=0x57465331u;
#include "seed/tables.hlsli"
#include "plane.hlsli"
static int gridDelta=0;
// The sampling grid is centered on the selected town anchor.
groupshared uint bad,face,stage,anchor,stHash,chosen,maximum,found,failed;
groupshared uint primaryCount,extraCount;

uint pairKey(uint2 v){return v.x|(v.y<<16);}
uint2 unpackKey(uint v){return uint2(v&65535,v>>16);}
uint zone(uint f){return f<4?1u:f==4?40u:f==5?75u:f==6?103u:109u;}
uint roomSeed(uint g,uint k,uint f){
    uint2 s=uint2(g*marshMul+666u+zone(f),666);
    [loop]for(uint j=0;j<k;j++)s=next64(s);
    return s.x*marshMul+666;
}
bool guardAt(uint game,uint f,uint step){
    uint root=roomSeed(game,step,f);
    uint start=0,size=guardSize(f);
    [loop]for(uint j=0;j<guardCount(f);j++){
        uint2 s=uint2(root,666);uint tick=0;bool ok=true;
        [loop]for(uint i=0;i<size;i++){
            uint tag=getguardWords(start+size*j+i);
            uint v=cells[int(tag&1023)+gridDelta]; if(!v)continue;
            [loop]while(tick<((tag>>10)&255)){s=next64(s);tick++;}
            if((f<4?s.x%12+1:(tag>>18)-s.x%max(1u,tag>>18))!=v){ok=false;break;}
        }
        if(ok)return true;
    }
    return false;
}

bool guardPass(uint game,uint f){return guardAt(game,f,guardTick(f));}
bool confirmGame(uint g,uint f){
    uint root=roomSeed(g,primaryTick(f),f);
    [loop]for(uint j=0;j<modelCount(f);j++){
        uint base=6*j,start=ruleAt(base+2),size=ruleAt(base+3),tick=0;
        uint2 s=uint2(root,666);bool match=true;
        [loop]for(uint i=0;i<size;i++){
            uint tag=getroomWords(start+i),v=cells[int(tag&1023)+gridDelta];if(!v)continue;
            [loop]while(tick<((tag>>10)&255)){s=next64(s);tick++;}
            if((f<4?s.x%12+1:(tag>>18)-s.x%max(1u,tag>>18))!=v){match=false;break;}
        }
        if(match)return guardPass(g,f);
    }
    return false;
}
void checkRoot(uint root,uint start,uint size,uint f){
    uint2 s=uint2(root,666);uint tick=0;
    [loop]for(uint i=0;i<size;i++){
        uint tag=getroomWords(start+i),v=cells[int(tag&1023)+gridDelta];if(!v)continue;
        [loop]while(tick<((tag>>10)&255)){s=next64(s);tick++;}
        if((f<4?s.x%12+1:(tag>>18)-s.x%max(1u,tag>>18))!=v)return;
    }

    // Only a complete two-room observation permits alternate room ticks.
    bool full=f>=6&&primaryCount==size&&extraCount==guardSize(f);
    [loop]for(int shift=full?-2:0;shift<=(full?2:0);shift++){
        uint k=primaryTick(f)+shift;
        Plane p=planeAt(k,(root-666u)*0x8a3e6e0du);
        [loop]for(uint a=0;a<p.width;a++){
            uint2 xx=p.firstX,yy=p.firstY;
            p.firstX=wideAdd(p.firstX,p.colX);
            p.firstY=wideAdd(p.firstY,p.colY);
            [loop]for(uint b=0;b<p.height;b++){
                bool fits=(xx.y|yy.y)==0 && yy.x<marshMul;
                uint g=(xx.x-667u)*0x8a3e6e0du;
                xx=wideAdd(xx,p.rowX);
                yy=wideAdd(yy,p.rowY);
                if(!fits)continue;
                g-=(zone(f)-1)*0x8a3e6e0du;
                if(roomSeed(g,k,f)!=root)continue;
                bool valid=false;
                // Test the primary tick first, then -2, -1, +1, +2
                // only for a complete two-room observation.
                [loop]for(int d=0;d<=(full?4:0);d++){
                    if(guardAt(g,f,guardTick(f)+(d==0?0:d<=2?d-3:d-2))){valid=true;break;}
                }
                if(!valid)continue;
                InterlockedMin(chosen,g);InterlockedMax(maximum,g);InterlockedOr(found,1);
            }
        }
    }
}
float coeffAt(uint baseAt,uint idx,float scale){
    uint w=matrixAt(baseAt+(idx>>1));
    return float(int(w<<((idx&1)?0:16))>>16)*scale;
}
// Four packed QR coefficients per dot. The unused lanes in a tail are
// zero, including the last short block of a row.
float rowDot(uint base, uint index, float4 x){
    uint i=base+(index>>1);
    uint2 w=uint2(matrixAt(i),matrixAt(i+1));
    if(index&1)w=(w>>16)|(uint2(w.y,matrixAt(i+2))<<16);
    int4 q=int4(w.x<<16,w.x,w.y<<16,w.y)>>16;
    return dot(float4(q),x);
}
void invert(uint model,uint f,uint guess,uint share,uint task){
    uint at=6*model;
    uint off=ruleAt(at),n=ruleAt(at+1),src=ruleAt(at+2),size=ruleAt(at+3);
    uint Q=off+n,R=Q+((n*n+1)>>1);
    float target[18],z[18],budget[19];
    int coef[18],upper[18];
    // Shift observations in from the high row down to row zero. A dynamic
    // private array here made RDNA reserve a scratch stack for every thread.
    // Preserve the ascending dot-product order and the final 0.5 component.
    float4 u0=float4(.5,0,0,0),u1=0,u2=0,u3=0,u4=0;
    uint carry=0;
    [loop]for(int ii=int(n)-2;ii>=0;--ii){
        uint refTag=getroomWords(src+size+uint(ii)),code=cells[refTag?int(refTag&1023)+gridDelta:0];
        uint value;
        if(f>=4){
            uint modN=(refTag>>10)&31;
            if(!modN)carry=0;
            else{
             if(!code){code=1+(guess-1)%modN;guess=1+(guess-1)/modN;}
             if(!code||code>modN)return;
             carry=(2*modN-code+carry*((refTag>>15)&31)-(refTag>>20))%modN;
            }
            value=carry;
        }else{
            if(!code)code=guess;
            if(code>12)return;
            uint r=(code-1)&3;
            carry=(carry+code-1)%3;
            r+=4*((carry+3-r)%3);
            if(refTag&4096)carry=0;
            value=r;
        }
        float obs=float(value)+.5-asfloat(getroomWords(src+size+n-1+ii));
        u4=float4(u3.w,u4.xyz);u3=float4(u2.w,u3.xyz);
        u2=float4(u1.w,u2.xyz);u1=float4(u0.w,u1.xyz);
        u0=float4(obs,u0.xyz);
    }
    [loop]for(uint i=0;i<n;i++){
        float sum=0;
        float4 a0=u0,a1=u1,a2=u2,a3=u3,a4=u4;
        [loop]for(uint k=0;k<n;k++){
            sum+=coeffAt(Q,i*n+k,1.0/32767)*a0.x;
            a0=float4(a0.yzw,a1.x);a1=float4(a1.yzw,a2.x);
            a2=float4(a2.yzw,a3.x);a3=float4(a3.yzw,a4.x);
            a4=float4(a4.yzw,0);
        }
        target[i]=sum;
    }
    // Maintain QR coordinates in registers, nearest row first.
    float4 a=0,b=0,c=0,d=0;
    uint paths[19],partial[19];partial[n]=0;
    paths[n]=((share<<8)-1)<<16;
    int row=int(n)-1;budget[n]=float(n)*.25+.002;bool enter=true;
    // Bound all branches to avoid stalling the renderer on bad input.
    [loop]for(uint iter=0;iter<80000;iter++){
        if(row>=int(n))return;
        uint baseR=uint(row)*n-(uint(row)*uint(row+1))/2;
        float diag=coeffAt(R,baseR+row,1.0/4096);
        if(enter){
            float mid=target[row];
            uint offset=baseR+row+1;
            uint count=n-1-row;
            float sum=rowDot(R,offset,a)+rowDot(R,offset+4,b);
            if(count>8)sum+=rowDot(R,offset+8,c);
            if(count>12)sum+=rowDot(R,offset+12,d);
            mid-=sum*(1.0/4096);
            mid/=diag;z[row]=mid;
            float w=sqrt(max(0,budget[row+1]))/abs(diag)+.00003;
            coef[row]=int(ceil(mid-w));upper[row]=int(floor(mid+w));
        }else coef[row]++;
        if(coef[row]>upper[row]){
            a=float4(a.yzw,b.x);b=float4(b.yzw,c.x);
            c=float4(c.yzw,d.x);d=float4(d.yzw,0);
            row++;enter=false;continue;
        }
        // Each model worker owns 256 integer slots. High nodes may span
        // several workers. Below row 6, a single midpoint owner walks the
        // entire subtree. A tiny or zero weight still has one integer slot.
        [branch]if(share>1&&row>=6){
            uint interval=paths[row+1], first=interval&65535, last=interval>>16;
            [branch]if((first>>8)!=(last>>8)){
                float mid=z[row], limit=budget[row+1];
                float radius=sqrt(max(0,limit))/abs(diag)+.00003;
                int lower=int(ceil(mid-radius));
                precise float total=0, below=0, through=0;
                [loop]for(int x=lower;x<=upper[row];x++){
                    float dx=(float(x)-mid)*diag;
                    float e=max(0,limit-dx*dx);
                    float w=e*e;w*=w;
                    if(x==coef[row])below=total;
                    total+=w;
                    if(x==coef[row])through=total;
                }
                if(total>0){
                    uint count=last-first+1;
                    uint lowerCut=min(count-1,uint(round(count*(below/total))));
                    uint upperCut=min(count,uint(round(count*(through/total))));
                    last=first+max(lowerCut+1,upperCut)-1;
                    first+=lowerCut;
                }
                if(task<(first>>8)||task>(last>>8)){enter=false;continue;}
            }
            if(row==6&&task!=((first+last)>>9)){enter=false;continue;}
            paths[row]=first|(last<<16);
        }
        uint root=partial[row+1]+matrixAt(off+row)*uint(coef[row]);
        if(!row){
            checkRoot(root,src,size,f);enter=false;
        }else{
            d=float4(c.w,d.xyz);c=float4(b.w,c.xyz);
            b=float4(a.w,b.xyz);a=float4(coef[row],a.xyz);
            partial[row]=root;
            float dist=(float(coef[row])-z[row])*diag;
            budget[row]=budget[row+1]-dist*dist;row--;enter=true;
        }
    }
    InterlockedOr(failed,1);
}
void searchCamp(uint model,uint f,uint share,uint task){
    uint at=6*model;
    uint base=ruleAt(at+2)+ruleAt(at+3),limit=1,missing=0;
    [loop]for(uint k=0;k<ruleAt(at+4);k++){
        uint item=getroomWords(base+k);
        if(item) if(!cells[int(item&1023)+gridDelta]){missing++;limit*=f>=4?((item>>10)&31):12;}
    }
    if(missing>(f>=6?2:1))return;
    // A single inversion call site keeps the traversal stack shared between
    // missing-cell guesses, town models and both sampling orders.
    [loop]for(uint guess=task;guess<max(limit,share);guess+=share){
       uint pick=guess%limit;
       invert(model,f,pick+1,limit>share?1:(share-1-pick)/limit+1,limit>share?0:task/limit);
    }
}

#include "map/common.hlsli"
#include "map/targets.hlsli"
#include "map/first.hlsli"
#include "map/field.hlsli"
#include "map/world.hlsli"
#include "contract.hlsli"

uint proof(uint g,uint a){return 0x85ce1207u^g*0x9e3779b9u^a;}

// The cache and the published result share immutable geometry until a miss.
// Exclude the player and actor signal so a cache hit only writes motion.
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

static const uint camps[40]={52954170u,55378894u,55378950u,55706668u,57148378u,58197130u,59245690u,59573102u,59573158u,59900876u,60621694u,60949684u,61670470u,61867146u,63374474u,64488650u,64619700u,64815902u,67044490u,67241204u,68158666u,68485918u,69665994u,70911220u,71107422u,72352874u,73336010u,73728878u,74056652u,74777438u,75105428u,75826190u,75826246u,76153964u,77530218u,78578810u,80020398u,80020454u,80348172u,82773018u};
groupshared uint landmarkIndex,gridFromTown,actIndex,nearestRank,gridHash,ready,matching;
groupshared float2 phase;
groupshared int2 alternate;
// Transform a vector, avoiding loss of precision from two large absolute positions.
// Project height back onto the isometric ground plane.
float2 rankDelta(uint k){
 if(gridFromTown){
   float3 p=lights[k].xyz;
   float3 w=p.x*cam[9].xyz+p.y*cam[10].xyz+p.z*cam[11].xyz+cam[12].xyz;
   float2 base=gridFromTown==4?float2(10095,10085):float2(10195,10045);
   return (w.xz-1.22474487*w.y-base)*.1;
 }
 uint a=lightOffset(actIndex&65535);
 float3 v=lights[k].xyz-lights[a].xyz;
 float3 d=v.x*cam[9].xyz+v.y*cam[10].xyz+v.z*cam[11].xyz;
 float tag=lamp(a).w;
 float2 centre=tag==176.625?float2(0,10):tag==175.625?float2(0,0):float2(1,1);
 return (d.xz-1.22474487*d.y+centre)*.1;
}
groupshared uint floors,firstFloor,ranked,observed;
uint orient(uint2 tile){
 uint p=(tile.x&7)+8*(tile.y&7);
 return p==58?0:p==46?1:p==2?2:p==20?3:4;
}
uint occupancy(uint2 t){return (t.x&63)|((t.y&63)<<6);}
groupshared uint nowAct,actorIndex;

// Seed anchors compete by tile type. Location evidence must instead be
// collected independently at the player's position, before the cache check.
groupshared uint sceneActs,siteIndex;
// Each group is a bit set indexed by act (1..5). Keep all conflicts until
// the scan barrier, including equal-distance lamps from different acts.
static const uint ACT_BITS=62u, SITE_SHIFT=6, CLOSE_SITE_SHIFT=12, CLOSE_TOWN_SHIFT=18, FIX_SHIFT=24;
uint siteAct(float r,int2 p){
 uint a=uint(r-304.625);
 // The desert waypoint is reused in the Act V event area.
 return a==2&&inside(p,int2(20000,8500),int2(400,400))?5:a;
}
float sceneRange(float2 p){
#ifdef NAV_DIRECT
 if(abs(cam[11].y)<.025)return 65535.;
 float2 hero=cameraPlayer(cam[12].xyz,cam[11].xyz);
#else
 float2 hero=cam[12].xz;
 if(abs(cam[11].y)>.025)hero-=cam[11].xz*(cam[12].y/cam[11].y);
 hero*=.5;
#endif
 float2 d=abs(p-hero);
 return max(d.x,d.y);
}
void observeAct(uint i,float r,float2 p){
 float dist=sceneRange(p);
 if(r>=305.625){
  if(dist>64)return;
  uint bit=1u<<siteAct(r,int2(p));
  InterlockedOr(sceneActs,(bit<<SITE_SHIFT)|(dist<=16?bit<<CLOSE_SITE_SHIFT:0));
  InterlockedMin(siteIndex,(uint(dist*64)<<16)|i);
 }else if(dist<=160){
  uint a=r==48.625?1:r<200?uint(r)-171:r<300?max(2u,uint(r)-223):uint(r-299.625);
  uint bit=1u<<a;
  InterlockedOr(sceneActs,bit|(dist<=16?bit<<CLOSE_TOWN_SHIFT:0));
 }
}

void locateAndPublish(){
 uint g=packet[217-216],act=packet[219-216];
 bool fresh=packet[216-216]==SEED_KEY&&packet[218-216]==~g;
 if(face<6||!observed||(fresh&&packet[221-216]==stHash))packet[224-216]=0;
 else if(stage&&face>=6&&observed>=12)packet[224-216]=0x427019b0u^face;
 packet[WF_POSITION-216]=0;
 if(!fresh){
  packet[216-216]=0;packet[WF_SEED-216]=0;packet[218-216]=0;
  clearScene(WF_EMPTY,0);
  return;
 }
 uint prior=(act>=1&&act<=5&&packet[220-216]==proof(g,act))?act:0;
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
 packet[WF_FLAGS-216]=flags|(uint(seen)<<24);
 packet[242-216]=pack(person);
 publish((flags&0xff00u)?WF_GUIDING:WF_LOCATED);
}

void navigate(uint lane){
 uint entries; lights.GetDimensions(entries);
 uint total=layout[2].y+layout[3].x;
 if(lane==0){
  packet[WF_STATUS-216]=0;
  mapStep=1;
  stHash=0;landmarkIndex=0xffffffffu;gridFromTown=0;nearestRank=0xffffffffu;gridHash=0;ready=0;matching=0;alternate=0;phase=0;stage=0;found=0;failed=0;chosen=0xffffffff;maximum=0;bad=0;face=4;anchor=0;nowAct=0;
  observed=0;floors=0;firstFloor=0xffffffffu;ranked=0;primaryCount=0;extraCount=0;
  actIndex=0xffffffffu;actorIndex=0xffffffffu;
  siteIndex=0xffffffffu;sceneActs=0;
 }
 // 4096 occupancy bits, one word per lane.
 WORK_AT(lane).x=0;
 GroupMemoryBarrierWithGroupSync();
 LOOP for(uint i=lane;i<total&&i<65536;i+=WORKERS){
   uint k=lightOffset(i);if(k+1>=entries)break;
   float r=lamp(k).w;
   if(r>=288.625&&r<=299.625&&frac(r)==.625){
    uint2 tile=uint2(round((worldXZ(lights[k].xyz)-5)*.1));
    uint bit=occupancy(tile);
    InterlockedOr(WORK_AT(bit>>5).x,1u<<(bit&31));
    InterlockedMin(firstFloor,pairKey(tile));
    InterlockedAdd(floors,1);
   }else if(r>=128.625&&r<=152.625&&frac(r)==.625){
    InterlockedAdd(observed,1);
   }else if(r==48.625||(((r>=224.625&&r<=228.625)||(r>=301.625&&r<=309.625)||r==175.625||r==176.625)&&frac(r)==.625)){
    observeAct(i,r,(r>=305.625?stationXZ(lights[k].xyz):worldXZ(lights[k].xyz))*.5);
    // This priority applies only to the town seed solver.
    uint priority=(r==175.625||r==176.625)?0:r<300?1:r<305?2:3;
    if(priority==3){
      float2 v=lights[k].xy;
      uint rank=min(65534u,uint(dot(v,v)*2));
      InterlockedMin(actIndex,0x80000000u|(min(rank,32766u)<<16)|i);
    }else InterlockedMin(actIndex,i+(priority<<16));
   }else if(r>=310.625&&r<=322.625&&frac(r)==.625){
    float d=sceneRange((worldXZ(lights[k].xyz)-5)*.5);
    if(d<=160){
     InterlockedOr(sceneActs,1u<<(FIX_SHIFT+(r<317?3:4)));
     InterlockedMin(landmarkIndex,(uint(d*64)<<16)|i);
    }
#ifndef NAV_DIRECT
   }else if(r==47.625){
    float2 pos=lights[k].xy;
    float dist=dot(pos,pos);
    if(dist<1024.)InterlockedMin(actorIndex,(uint(dist*63)<<16)|i);
#endif
   }
 }
 GroupMemoryBarrierWithGroupSync();
 if(!lane&&actIndex==0xffffffffu&&landmarkIndex!=0xffffffffu){
  float radius=lamp(lightOffset(landmarkIndex&65535)).w;
  nowAct=radius<317?3:4;
 }
 if(!lane&&actIndex!=0xffffffffu){
   uint k=lightOffset(actIndex&65535);
   float r=lamp(k).w;
   if(r>=175.625&&r<=228.625){
    bool fixedTile=r<200;
    uint2 tile=uint2(round((worldXZ(lights[k].xyz)-5)*.1));
    if(fixedTile)tile=uint2(int2(tile)+(r==175.625?int2(0,0):int2(0,-1)));
    face=fixedTile?uint(r)-169:max(4u,uint(r)-221);
    anchor=pairKey(tile);nowAct=face-2;stage=1;
   }else if(r>=305.625&&r<=309.625){
    nowAct=siteAct(r,int2(stationXZ(lights[k].xyz)*.5));
   }
   else {
    nowAct=r==48.625?1:uint(r-299.625);
    if(nowAct==1){
     uint2 tile=uint2(round((worldXZ(lights[k].xyz)-5)*.1));
     face=orient(tile);
     anchor=pairKey(tile);stage=face<4?1:0;
    }else if(observed){
     // The HD town beacon has a known displacement from the room grid even if
     // the primary marker was culled. Match its location to the spawn frame.
     int2 shift=int2(-1,-1);
     uint2 tile=uint2(round((worldXZ(lights[k].xyz)+shift-5)*.1));
     anchor=pairKey(tile);face=nowAct+2;stage=1;
    }
   }
 }
 // A waypoint sometimes loads before the anchor. Relative cell coordinates
 // can still be obtained from the fixed town origin in acts IV and V.
 if(!lane&&!stage&&actIndex!=0xffffffffu&&observed>=12&&(nowAct==4||nowAct==5)){
   float2 wp=stationXZ(lights[lightOffset(actIndex&65535)].xyz);
   if(all(wp>=9990)&&all(wp<(nowAct==4?float2(10330,10250):float2(10410,10410)))){
     gridFromTown=nowAct;
     face=nowAct+2;stage=1;
     anchor=pairKey(nowAct==4?uint2(1009,1008):uint2(1019,1004));
   }
 }
 if(!lane&&stage&&face>=6&&packet[224-216]==(0x427019b0u^face)){
   gridFromTown=face-2;
   anchor=pairKey(face==6?uint2(1009,1008):uint2(1019,1004));
 }

 GroupMemoryBarrierWithGroupSync();
 // A room may spawn its special tiles before the separate anchor entity.
 // Score the known camp layouts against occupancy before inverting any seed.
 if(!stage&&floors>=15&&nowAct<=1){
  if(lane<40){
   uint2 t=unpackKey(camps[lane]);
   if(all(abs(int2(t)-int2(unpackKey(firstFloor)))<=int2(56,40))){
    uint f=orient(t),score=0;
    LOOP for(uint j=campOffsets[f];j<campOffsets[f+1];j++){
     uint pos=campPositions[j];
     uint bit=occupancy(t+uint2(pos%31,pos/31)-15);
     score+=(WORK_AT(bit>>5).x>>(bit&31))&1;
    }
    if(score>=15)InterlockedMax(ranked,(score<<8)|lane);
   }
  }
  GroupMemoryBarrierWithGroupSync();
  if(!lane&&ranked){
   anchor=camps[ranked&255];face=orient(unpackKey(anchor));stage=1;nowAct=1;
  }
  GroupMemoryBarrierWithGroupSync();
 }
 if(stage){
  LOOP for(uint i=lane;i<961;i+=WORKERS)cells[i]=0;
  if(face>=4){
   LOOP for(uint i=lane;i<total&&i<65536;i+=WORKERS){
    uint k=lightOffset(i);if(k+1>=entries)break;
    float r=lamp(k).w;
    if(r<128.625||r>152.625||frac(r)!=.625)continue;
    float2 d=rankDelta(k);
    if(all(abs(d)<=15.5))InterlockedMin(nearestRank,(uint(dot(d,d)*128)<<16)|i);
   }
   GroupMemoryBarrierWithGroupSync();
   if(!lane&&nearestRank!=0xffffffffu){
    // A fused projection can move a half-cell tie to the opposite side.
    // Preserve the rounding and the cache key used before the map rewrite.
    precise float2 delta=rankDelta(lightOffset(nearestRank&65535));
    precise float2 residual=delta-round(delta);
    phase=residual;
    // Near half a tile either neighbour can be the correct integer origin.
    precise int2 direction=int2(abs(phase.x)>.30?(phase.x>0?-1:1):0,abs(phase.y)>.30?(phase.y>0?-1:1):0);
    alternate=direction;
   }
  }
  GroupMemoryBarrierWithGroupSync();
  LOOP for(uint i=lane;i<total&&i<65536;i+=WORKERS){
    uint k=lightOffset(i);if(k+1>=entries)break;
    float val=lamp(k).w-(face<4?288.625:128.625);
    if(val<0||val>(face<4?11:24)||val!=floor(val))continue;
    float2 p;
    if(face<4)p=(worldXZ(lights[k].xyz)-5)*.1-float2(unpackKey(anchor));
    else p=rankDelta(k)-phase;
    int2 c=int2(round(p));
    if(any(abs(c)>15)||any(abs(p-c)>(face<4?.25:.32)))continue;
    uint slot=31*(c.y+15)+c.x+15;
    InterlockedOr(cells[slot],1u<<uint(val));
  }
  GroupMemoryBarrierWithGroupSync();
  LOOP for(uint j=lane;j<961;j+=WORKERS){
    uint mask=cells[j];
    if(mask){
      if((mask&(mask-1))!=0){
        cells[j]=0;
        if(face<4)InterlockedOr(bad,1);
      }else cells[j]=firstbitlow(mask)+1;
      int2 local=int2(j%31,j/31)-15;
      int4 box=face==4?int4(-5,1,9,7):face==5?int4(2,-3,7,4):face==6?int4(8,-5,11,6):int4(-1,6,12,11);
      if(face>=4&&(any(local<box.xy-abs(alternate))||any(local>box.zw+abs(alternate))))continue;
      uint h=(j*0x9e3779b9u)^mask;
      h=(h^(h>>16))*0x85ebca6bu;h=(h^(h>>13))*0xc2b2ae35u;
      InterlockedXor(gridHash,h^(h>>16));
    }
  }
  GroupMemoryBarrierWithGroupSync();
  if(!lane){
   uint h=(gridFromTown*0xb382127bu)^gridHash^(anchor*16777619u)^(face<<27)^uint(alternate.x*123+alternate.y*733);
   stHash=h;
   uint cached=packet[217-216];
   bool known=packet[216-216]==SEED_KEY&&packet[218-216]==~cached;
   if(bad||(known&&packet[221-216]==h))stage=0;
   if(face>=4&&packet[222-216]==h&&packet[223-216]==~h)stage=0;
   // Hot and rejected grids skip materializing the solver tables.
   if(stage)loadTownRules(face);
  }
  GroupMemoryBarrierWithGroupSync();
  if(stage){
   loadTownQR(face,lane);
   GroupMemoryBarrierWithGroupSync();
   uint view=face<4?0:lane/16;
   bool activeView=view<4&&(!(view&1)||alternate.x!=0)&&(!(view&2)||alternate.y!=0);
   if(activeView)gridDelta=((view&1)?alternate.x:0)+((view&2)?31*alternate.y:0);
   if(activeView&&lane==16*view){
    uint at=0,cnt=0,extra=0;
    LOOP for(uint j=0;j<ruleAt(at+3);j++){
     int pos=int(getroomWords(ruleAt(at+2)+j)&1023)+gridDelta;
     cnt+=uint(cells[pos]!=0);
    }
    LOOP for(uint j=0;j<guardSize(face);j++){
     int pos=int(getguardWords(j)&1023)+gridDelta;
     extra+=uint(cells[pos]!=0);
    }
    InterlockedMax(primaryCount,cnt);InterlockedMax(extraCount,extra);
    bool together=extra>=4||(face>=6&&extra>=2&&cnt>=(face==6?12:15));
    if(cnt>=(face<4?15:8)&&together){
     InterlockedOr(ready,1u<<view);
     uint cached=packet[217-216];
     if(packet[216-216]==SEED_KEY&&packet[218-216]==~cached)if(confirmGame(cached,face))
      InterlockedOr(matching,1);
    }
   }
   GroupMemoryBarrierWithGroupSync();
   if(!matching&&ready){
    uint models=modelCount(face);
    // A model and its alignment occupy one contiguous lane range. The
    // first remainder jobs each get one more lane than the other jobs.
    uint jobs=models*countbits(ready);
    uint width=WORKERS/jobs, extra=WORKERS%jobs;
    uint job=lane<extra*(width+1)?lane/(width+1):(lane-extra)/width;
    uint share=width+uint(job<extra);
    uint task=lane-job*width-min(job,extra);
    uint which=job/models, mask=ready;
    UNROLL for(uint t=0;t<3;t++)if(t<which)mask&=mask-1;
    uint slot=firstbitlow(mask);
    gridDelta=((slot&1)?alternate.x:0)+((slot&2)?31*alternate.y:0);
    // At most two passes. Only a complete, unresolved observation can
    // retry the opposite tile order. No lane exits across a group barrier.
    LOOP for(uint pass=0;pass<2;pass++){
     searchCamp(job%models,face,share,task);
     GroupMemoryBarrierWithGroupSync();
     if(pass||face<6||failed||found||primaryCount!=(face==6?14:18)||extraCount!=(face==6?9:15))break;
     LOOP for(uint idx=lane;idx<961;idx+=WORKERS){
      uint v=cells[idx],m=face==6?16:10;
      if(v&&v<=m)cells[idx]=m+1-v;
     }
     GroupMemoryBarrierWithGroupSync();
    }
   }
   if(!lane){
    // Commit only a unique candidate checked against both rooms. No speculative
    // invalidation of either the current seed or the shadow copies.
    if(matching||(!failed&&found&&maximum==chosen)){
     if(!matching){
      if(packet[217-216]!=chosen||packet[216-216]!=SEED_KEY){
       packet[237-216]=0;packet[220-216]=0;packet[233-216]=0;
       packet[231-216]=0;packet[230-216]=0;

      }
      packet[217-216]=chosen;packet[218-216]=~chosen;
      packet[216-216]=SEED_KEY;
     }
     packet[221-216]=stHash;
     packet[222-216]=0;packet[223-216]=0;
    }else if(face>=4&&ready){
     packet[222-216]=stHash;packet[223-216]=~stHash;
    }
   }
  }
 }

 [branch]if(lane==0){
  stepOnce=mapStep;
  locateAndPublish();
 }
}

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

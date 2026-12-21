// Native filtered binning is inlined before the first UAV fence.
// Every write after that fence is in an unused portion of a tile owned by this group.
struct Cluster { uint words[256]; };
StructuredBuffer<uint2> depthBounds : register(t5);
RWStructuredBuffer<Cluster> bins : register(u1);
RWStructuredBuffer<uint> counts : register(u0);
#define BIN_PRODUCER 1
#define BIN_WORKERS 512
#include "monster/common.hlsli"
groupshared uint cells[1024],packet[289];
// Block 4 already writes zero padding outside the public N packet.
// Leave 243..245 (H4 and animation clock) and the mirror untouched.
groupshared uint routeMemo[8];
uint memoOffset(uint i){return i<2u?241u+i:244u+i;}
groupshared uint extraOK,extraPrior;
#define CACHE_WIDE (extraOK!=0u)
groupshared uint tileUsed[15], priorOk, freshH4, navH4;
static const uint N_RESUMED=1u,N_CONTINUOUS=2u;
uint used(uint c) {return (c&63u)+((c>>6)&1023u)+((c>>16)&255u)+(c>>24);}
uint p3Hash(uint a,uint b){return (a^b)*16777619u;}
uint slot(uint sid,uint k,uint span,uint pitch){
    return span+(k>>3)*pitch+(sid-1u)*8u+(k&7u);
}
uint token(uint sid,uint k){return 0xb2010000u+256u*sid+k;}
uint p3Prior(uint i){
    [branch] if(priorOk==0u || i>=1553u)return 0u;
    uint w=layout[0].x,base=w*layout[0].y;
    [branch]if(i>=896u){
      if(!extraPrior)return 0u;
      return bins[slot(1u,16u+(i-896u)/60u,base,w)].words[192u+(i-896u)%60u];
    }
    return bins[slot(1u,i/60u,base,w)].words[192u+i%60u];
}
uint lightOffset(uint i){
    uint f=layout[2].y;
    return 7*layout[2].x+3*min(i,f)+(i<f?0:4*(layout[2].z+i-f));
}
// A paused or unavailable animation clock cannot date the game seed.
bool p3PriorTile(uint sid,uint k,uint span,uint pitch,uint tick);
float p3Elapsed(uint span,uint pitch,uint stamp){
    if(!p3PriorTile(2u,4u,span,pitch,stamp+1u))return 0.f;
    uint t=slot(2u,4u,span,pitch),time=bins[t].words[244];
    if(!(asfloat(time)>0.f&&asfloat(env[2].w)>0.f)||bins[t].words[245]!=p3Hash(stamp,time))return 0.f;
    return asfloat(env[2].w)-asfloat(time);
}
#include "camera.hlsli"
#include "nav/nav.hlsli"
#define MONSTER_PRIOR(i) p3Prior(i)
namespace monster {
#include "monster/monster.hlsli"
}
#undef MONSTER_PRIOR

uint p3Word(uint sid,uint i){
    [branch]if(sid==1u)return monster::arena[2560u+i];
    return packet[i];
}
bool p3PriorTile(uint sid,uint k,uint span,uint pitch,uint tick){
    uint t=slot(sid,k,span,pitch);
    if(tileUsed[k]>192u)return false;
    return bins[t].words[252]==token(sid,k)&&bins[t].words[253]==tick-1u &&
           bins[t].words[254]==pitch && used(bins[t].words[255])<=192u;
}
// A blocked mirror can lag a newer primary, including a rejection. Stage
// its replacement in the unused layout slice until all five tiles pass.
bool p3RecoverPrimary(uint span,uint pitch,uint stamp){
    [loop]for(uint b=0u;b<5u;b++)
        if(!p3PriorTile(2u,b,span,pitch,stamp+1u))return false;
    uint h=2166136261u;
    // Twelve consecutive reads divide both the 60-word stride and the
    // 48-word prefix of the last tile. Its final payload word is slot 240.
    [loop]for(uint tile=0u;tile<5u;++tile){
        uint t=slot(2u,tile,span,pitch);
        uint count=tile==4u?48u:60u;
        [loop]for(uint off=0u;off<count;off+=12u){
            [unroll]for(uint j=0u;j<12u;j++){
                uint i=tile*60u+off+j;
                uint x=bins[t].words[192u+off+j];
                if(i<40u)packet[44u+i]=x;
                if(i==40u&&x!=stamp)return false;
                h=p3Hash(h,x);
            }
        }
    }
    h=p3Hash(h,bins[slot(2u,4u,span,pitch)].words[240]);
    if(h!=bins[slot(2u,4u,span,pitch)].words[243])return false;
    [loop]for(uint j=0u;j<40u;++j)packet[j]=packet[44u+j];
    return true;
}
void p3ReadN(uint lane,uint span,uint pitch,uint tick){
    uint a=slot(2u,5u,span,pitch);
    if(lane<44u){
        uint v=0u;
        [branch]if(tileUsed[5]<=192u)v=bins[a].words[192u+lane];
        packet[lane]=v;
    }
    GroupMemoryBarrierWithGroupSync();
    if(!lane){
        uint stamp=packet[40];
        bool good=packet[41]==span&&packet[42]==pitch&&p3PriorTile(2u,5u,span,pitch,stamp+1u);
        [branch]if(good){
            uint h=2166136261u;
            [loop]for(uint i=0;i<40u;i+=8u)
                [unroll]for(uint j=0;j<8u;++j)h=p3Hash(h,packet[i+j]);
            h=p3Hash(p3Hash(p3Hash(h,packet[40]),packet[41]),packet[42]);
            good=h==packet[43];
        }
        [branch]if((!good||tick-stamp>1u)&&tileUsed[0]<=192u){
            uint primary=bins[slot(2u,0u,span,pitch)].words[253];
            [branch]if((!good||tick-primary<tick-stamp)&&p3RecoverPrimary(span,pitch,primary)){
                // Memo readers after the fence need the selected stamp,
                // even when the mirror still describes an older frame.
                stamp=primary;
                packet[40]=primary;
                good=true;
            }
        }
        // Render ticks can advance for the whole loading screen while
        // animation time stands still. Only continuity depends on the gap.
        // Reject backwards counters, allowing natural uint wraparound.
        priorOk=0u;
        uint delta=tick-stamp;
        [branch]if(good&&delta<0x80000000u){
            float dt=p3Elapsed(span,pitch,stamp);
            if(dt>=0.f){
                if(delta==1u&&dt<=1.f)priorOk=N_CONTINUOUS;
                else if(packet[0]==nav::SEED_KEY&&packet[2]==~packet[1]&&packet[7]==nav::SEED_OK){
                    // Preserve the confirmed town and checked departure for
                    // door/portal validation. Rebuild all visible geometry.
                    priorOk=N_RESUMED;
                    nav::clearScene(nav::WF_SEEDED,packet[3]);
                }
            }
        }
    }
    GroupMemoryBarrierWithGroupSync();
    if(lane<8u){
        uint v=0u;
        [branch]if(priorOk&&p3PriorTile(2u,4u,span,pitch,packet[40]+1u)){
            v=bins[slot(2u,4u,span,pitch)].words[memoOffset(lane)];
        }
        routeMemo[lane]=v;
    }
    if(lane<40u&&!priorOk)packet[lane]=0u;
    // navigate's initialization barrier covers both clears and memo reads.
    // Only a continuous (already validated) packet may be read before it.
}
// The linker replaces only this call. All lanes prepare a conservative
// skip mask before the z=0 plane enters native illumination.
[noinline] void nativePass(){counts[0]=0u;}
void prepareMasks(uint lane){
 uint num3=layout[2].y,num4=layout[3].x;
 if((num3|num4)==0u)return;
 if(lane<64u)cells[lane]=0u;
 GroupMemoryBarrierWithGroupSync();
 // Unknown or incomplete lists fall back to the original scalar filter.
 uint rows;lights.GetDimensions(rows);
 if(layout[2].x>9362u||num3>21845u||layout[2].z>16384u||num4>16384u)return;
 uint start=7u*layout[2].x;
 if(start+3u*num3+4u*(layout[2].z+num4)>rows)return;
 [loop]for(uint i=lane;i<min(num3,1024u);i+=BIN_WORKERS){
  if(signalLight(start+3u*i,false))InterlockedOr(cells[i>>5],1u<<(i&31u));
 }
 start+=3u*num3+4u*layout[2].z;
 [loop]for(uint j=lane;j<min(num4,1024u);j+=BIN_WORKERS){
  if(signalLight(start+4u*j,true))InterlockedOr(cells[32u+(j>>5)],1u<<(j&31u));
 }
 GroupMemoryBarrierWithGroupSync();
}
[numthreads(8,4,BIN_WORKERS/32)]
void main(uint3 group : SV_GroupID, uint lane : SV_GroupIndex) {
    prepareMasks(lane);
    nativePass();
    // All accepted groups fence before reusing cells for solver scratch.
    // Only the groups that read back their own tiles need a UAV fence.
#ifdef NAV_ONLY
    // Specialize the whole dispatch to N. Keep its tile ownership and packet
    // layout unchanged, including the mirror read by global attenuation.
    if (group.x!=1u || group.y!=0u || group.z!=0u) return;
    const uint sid=2u;
#else
    if (group.x>=2u || group.y!=0u || group.z!=0u) return;
    // No monster pulse or history traffic on the Grid-only path. Uniform
    // across group 0, after the native pass. GA applies the same skip.
    [branch]if(group.x==0u && env[85].w!=0u && env[86].w!=0u)return;
    uint sid=group.x+1u;
#endif
    uint tick=env[49].z;
    uint nc, nb, nd, stride, rows;
    counts.GetDimensions(nc,stride);
    bins.GetDimensions(nb,stride);
    depthBounds.GetDimensions(nd,stride);
    lights.GetDimensions(rows);
    uint width=layout[0].x, height=layout[0].y, pitch=layout[1].y;
    if (width<16u || height<2u || pitch<16u || height>65535u || width>65535u || pitch>65535u) return;
    uint span=width*height;
    if (span>min(nc,nb)/2u || pitch+16u>min(nd,span)) return;
    // A route can remain valid in an unlit room. With no front actors
    // there is no BIN monster work, but the N group still owns its cache.
    if(!sceneCamera())return;
    uint ax=layout[2].x,af=layout[2].y,az=layout[2].z,ab=layout[3].x;
    if(rows==0u || rows>65536u || ax>9362u || af>21845u || az>16384u || ab>16384u ||
       pitch!=width || pitch+16u>span) return;
#ifndef NAV_ONLY
    if(sid==1u && af+ab==0u &&
       !(monster::cowEnabled()&&monster::cowStorageFits(2.f*cameraPlayer(cam[12].xyz,cam[11].xyz))))return;
#endif
    uint head=7u*ax, origin=head+3u*af+4u*az;
    if(origin+4u*ab>rows)return;

    AllMemoryBarrierWithGroupSync();
    uint size=sid==1u?896u:289u,blocks=sid==1u?15u:5u;
    uint slots=blocks+uint(sid==2u),checkPos=sid==1u?249u:243u;
    if(lane<slots)tileUsed[lane]=used(counts[slot(sid,lane,span,pitch)]);
    if(!lane){priorOk=1u;extraOK=uint(sid==1u&&height>=4u&&mayUseFarmStorage());extraPrior=extraOK;}
    GroupMemoryBarrierWithGroupSync();
    [branch]if(sid==2u){
        p3ReadN(lane,span,pitch,tick);
        nav::solve(lane);
    }else{
        // Secondary tiles in the same 8 by 4 owner, rows 2 and 3.
        if(height>=4u&&lane<11u&&mayUseFarmStorage()){
           uint k=16u+lane;
           uint t=slot(1u,k,span,pitch);
           if(used(counts[t])>192u){InterlockedAnd(extraOK,0u);InterlockedAnd(extraPrior,0u);}
           else if(bins[t].words[252]!=token(1u,k)||bins[t].words[253]!=tick-1u||
              bins[t].words[254]!=pitch||used(bins[t].words[255])>192u)InterlockedAnd(extraPrior,0u);
        }
        // Guard all inputs used by history. Never read through an occupied tile.
        if(lane<15u && !p3PriorTile(1u,min(lane,14u),span,pitch,tick))InterlockedAnd(priorOk,0u);
        GroupMemoryBarrierWithGroupSync();
        if(!lane && priorOk){
            if(p3Prior(87u)!=tick-1u || p3Prior(111u)!=0x4d570402u ||
                (p3Prior(80u)&0xfffffff0u)!=0x50334d60u)priorOk=0u;
        }
        GroupMemoryBarrierWithGroupSync();
        // Keep the same 128 workers as Grid. Extra lanes must reach every
        // barrier, but their start index is past even the largest light list.
        monster::solve(lane<128u?lane:65536u);
    }
    AllMemoryBarrierWithGroupSync();
    bool publishWide=sid==1u&&extraOK&&monster::arena[2560u]>368u&&(monster::arena[2642u]&65536u);
    if(publishWide){
      if(lane<11u){
        uint t=slot(1u,16u+lane,span,pitch);
        bins[t].words[252]=0u;
        bins[t].words[253]=tick;
        bins[t].words[254]=pitch;
        bins[t].words[255]=counts[t];
      }
      [loop]for(uint a=lane;a<660u;a+=BIN_WORKERS)
       bins[slot(1u,16u+a/60u,span,pitch)].words[192u+a%60u]=monster::arena[3456u+a];
    }
    if(lane<slots && tileUsed[min(lane,14u)]<=192u)
        bins[slot(sid,lane,span,pitch)].words[252]=0u;
    if(!lane){
        uint h=2166136261u;
        [branch]if(sid==2u){
            [loop]for(uint j=0u;j<40u;j+=8u)
                [unroll]for(uint k=0u;k<8u;++k)h=p3Hash(h,packet[j+k]);
            navH4=p3Hash(p3Hash(p3Hash(h,tick),span),pitch);
            h=p3Hash(p3Hash(p3Hash(h,packet[40]),packet[41]),packet[42]);
            // Only newly cleared layouts have known zero tails. The
            // primary recovery path must still validate all 289 words.
            // An FNV step on zero multiplies by 16777619 modulo 2^32.
            [loop]for(uint v=0;v<3u;v++){
                uint start=43u+v*82u;
                uint n=cells[v];
                if(n){
                    [loop]for(uint m=0;m<25u;m+=5u)
                        [unroll]for(uint j=0;j<5u;j++)h=p3Hash(h,packet[start+m+j]);
                    [loop]for(uint i=0;i<n;i++)
                        [unroll]for(uint k=0;k<7u;k++)h=p3Hash(h,packet[start+25u+i*7u+k]);
                    // Skip 0..7 unused records of seven words each.
                    uint skip=8u-n;
                    h*=(skip&1u?0x34555cfbu:1u)*(skip&2u?0xd8735e19u:1u)*(skip&4u?0xdd0c5e71u:1u);
                }else h*=0x04b01753u; // 25 mask words and 56 target words
                h=p3Hash(h,packet[start+81u]);
            }
        }else if(!monster::arena[2560u+111u]){
            // Only emptyPacket leaves the format word (111) zero. It
            // writes header() alone. Fold runs of zeros in the
            // checksum by multiplying by 16777619^runLength modulo 2^32.
            h*=0x34555cfbu; // 0..6
            h=p3Hash(h,monster::arena[2560u+7u]);
            h=p3Hash(h,monster::arena[2560u+8u]);
            h*=0xe26c4ffbu; // 9..79
            h=p3Hash(h,monster::arena[2560u+80u]);
            h=p3Hash(h,monster::arena[2560u+81u]);
            h=p3Hash(h*0x46a747c3u,monster::arena[2560u+87u]);
            h=p3Hash(h*0x345b8241u,monster::arena[2560u+104u]);
            h=p3Hash(h*0x502c3f11u,monster::arena[2560u+109u]);
            h*=0x73e732a9u; // 110..895
        }else{
            // In a fresh packet the unused dot records up to the microtile
            // mask are zero. Dense frames also own the mask, so skip none.
            uint skip=(368u-min(368u,monster::arena[2560u]))>>3u;
            [loop]for(uint j=0u;j<896u;j+=8u){
                if(j==744u-(skip<<3u)){
                    h*=(skip&1u?0x5d615f21u:1u)*(skip&2u?0x345b8241u:1u)*(skip&4u?0x447c1481u:1u)*
                       (skip&8u?0x669c6901u:1u)*(skip&16u?0xf049d201u:1u)*(skip&32u?0x50d7a401u:1u);
                    j=744u;
                }
                [unroll]for(uint r=0;r<8u;r++)h=p3Hash(h,monster::arena[2560u+j+r]);
            }
        }
        freshH4=h;
    }
    GroupMemoryBarrierWithGroupSync();
    [loop]for(uint j=lane;j<blocks*60u;j+=BIN_WORKERS){
        uint k=j/60u, off=192u+j%60u;
        if(tileUsed[k]<=192u){
            uint value=j<size?p3Word(sid,min(j,size-1u)):(off==checkPos?freshH4:0u);
            if(sid==2u&&k==4u){
                if(off==241u||off==242u||off>=246u)
                    value=routeMemo[min(7u,off-(off<243u?241u:244u))];
                if(off==244u)value=env[2].w;
                if(off==245u)value=p3Hash(tick,env[2].w);
            }
            bins[slot(sid,k,span,pitch)].words[off]=value;
        }
    }
    if(sid==2u && lane<44u && tileUsed[5]<=192u)
        bins[slot(2u,5u,span,pitch)].words[192u+lane]=
          lane<40u?packet[lane]:lane==40u?tick:lane==41u?span:lane==42u?pitch:navH4;
    if(lane<slots && tileUsed[min(lane,14u)]<=192u){
        uint a=slot(sid,lane,span,pitch);
        bins[a].words[253]=tick;
        bins[a].words[254]=pitch;
        bins[a].words[255]=counts[a];
    }
    AllMemoryBarrierWithGroupSync();
    if(publishWide&&lane<11u)bins[slot(1u,16u+lane,span,pitch)].words[252]=token(1u,16u+lane);
    if(lane<slots && tileUsed[min(lane,14u)]<=192u)
        bins[slot(sid,lane,span,pitch)].words[252]=token(sid,lane);
}

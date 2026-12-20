// Native filtered binning is inlined before the first UAV fence.
// Every write after that fence is in an unused portion of a tile owned by this group.
struct Cluster { uint words[256]; };
Buffer<float4> lights : register(t8);
StructuredBuffer<uint2> depthBounds : register(t5);
RWStructuredBuffer<Cluster> bins : register(u1);
RWStructuredBuffer<uint> counts : register(u0);
cbuffer Camera : register(b3) { float4 cam[38]; }
cbuffer LightLists : register(b12) { uint4 layout[4]; }
// BIN has no reliable b2 range. The shared shader sees an empty tail.
static const uint4 tail=uint4(0,0,0,0);
groupshared uint entrance;
cbuffer Environment : register(b10) { uint4 env[89]; }

groupshared uint cells[1024],packet[289];
groupshared uint tileUsed[15], priorOk, freshH4, navH4;
uint used(uint c) {return (c&63u)+((c>>6)&1023u)+((c>>16)&255u)+(c>>24);}
uint p3Hash(uint a,uint b){return (a^b)*16777619u;}
uint slot(uint sid,uint k,uint span,uint pitch){
    return span+(k>>3)*pitch+(sid-1u)*8u+(k&7u);
}
uint token(uint sid,uint k){return 0xb2010000u+256u*sid+k;}
uint p3Prior(uint i){
    [branch] if(priorOk==0u || i>=896u)return 0u;
    uint w=layout[0].x,base=w*layout[0].y;
    return bins[slot(1u,i/60u,base,w)].words[192u+i%60u];
}
uint lightOffsetFrontEnd(){return 7*layout[2].x+3*layout[2].y+4*(layout[2].z+layout[3].x);}
uint lightOffset(uint i){
    uint f=layout[2].y;
    return 7*layout[2].x+3*min(i,f)+(i<f?0:4*(layout[2].z+i-f));
}
float4 lamp(uint k){return lights[k+1u];}
float2 worldXZ(float3 p){return p.x*cam[9].xz+p.y*cam[10].xz+p.z*cam[11].xz+cam[12].xz;}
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
// Normal frames read only 44 mirror words. The entire N packet is read
// solely on a broken mirror, if all original producer tiles still agree.
bool p3RecoverPrimary(uint span,uint pitch,uint stamp){
    [loop]for(uint b=0u;b<5u;b++)
        if(!p3PriorTile(2u,b,span,pitch,stamp+1u))return false;
    uint h=2166136261u;
    [loop]for(uint i=0u;i<289u;++i){
        uint x=bins[slot(2u,i/60u,span,pitch)].words[192u+i%60u];
        if(i<40u)packet[i]=x;
        if(i==40u&&x!=stamp)return false;
        h=p3Hash(h,x);
    }
    return h==bins[slot(2u,4u,span,pitch)].words[243];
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
            [loop]for(uint i=0;i<43u;i++)h=p3Hash(h,packet[i]);
            good=h==packet[43];
        }
        [branch]if(!good && tileUsed[0]<=192u){
            stamp=bins[slot(2u,0u,span,pitch)].words[253];
            if(tick-stamp<=240u)good=p3RecoverPrimary(span,pitch,stamp);
        }
        priorOk=good&&tick-stamp==1u?40u:0u;
        // A short scene change can retire the player for a few frames.
        // Keep just the seed and its proof, dropping world and layout caches.
        [branch]if(good&&tick-stamp>1u&&tick-stamp<=240u&&
                   p3PriorTile(2u,4u,span,pitch,stamp+1u)&&
                   packet[0]==0x57465331u&&packet[2]==~packet[1]){
            uint t=slot(2u,4u,span,pitch),time=bins[t].words[244];
            float dt=asfloat(env[2].w)-asfloat(time);
            if(asfloat(time)>0.f&&dt>0.f&&dt<=1.f&&
               bins[t].words[245]==p3Hash(stamp,time))priorOk=3u;
        }
    }
    GroupMemoryBarrierWithGroupSync();
    if(lane<40u&&lane>=priorOk)packet[lane]=0u;
    GroupMemoryBarrierWithGroupSync();
}
[numthreads(8,4,4)]
void main(uint3 group : SV_GroupID, uint lane : SV_GroupIndex) {
    // Every lane participates before uniform group rejection. No intergroup
    // waiting. All published slots are owned by this group's native XY lanes.
    AllMemoryBarrierWithGroupSync();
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
    // Only native lighting runs if no front-table player was observed.
    // Uniform group decision. No lookup into reserved bin space, history or
    // inactive T8 data until the known front table contains a nearby anchor.
    uint ax=layout[2].x,af=layout[2].y,az=layout[2].z,ab=layout[3].x;
    if(rows==0u || rows>65536u || ax>9362u || af>21845u || az>16384u || ab>16384u ||
       pitch!=width || pitch+16u>span || af+ab==0u) return;
    uint head=7u*ax, origin=head+3u*af+4u*az;
    if(origin+4u*ab>rows)return;
    if(lane==0u)entrance=0u;
    GroupMemoryBarrierWithGroupSync();
    [loop]for(uint j=lane;j<af+ab;j+=128u){
        uint k=j<af?head+3u*j:origin+4u*(j-af);
        float2 xy=lights[k].xy;
        if(lights[k+1u].w==47.625f && dot(xy,xy)<1024.f)InterlockedOr(entrance,1u);
    }
    GroupMemoryBarrierWithGroupSync();
    if(entrance==0u)return;

    uint size=sid==1u?896u:289u,blocks=sid==1u?15u:5u;
    uint slots=blocks+uint(sid==2u),checkPos=sid==1u?249u:243u;
    if(lane<slots)tileUsed[lane]=used(counts[slot(sid,lane,span,pitch)]);
    if(!lane)priorOk=1u;
    GroupMemoryBarrierWithGroupSync();
    [branch]if(sid==2u){
        p3ReadN(lane,span,pitch,tick);
        nav::solve(lane);
    }else{
        // Guard all inputs used by history. Never read through an occupied tile.
        if(lane<15u && !p3PriorTile(1u,min(lane,14u),span,pitch,tick))InterlockedAnd(priorOk,0u);
        GroupMemoryBarrierWithGroupSync();
        if(!lane && priorOk){
            if(p3Prior(87u)!=tick-1u || p3Prior(111u)!=0x4d570402u ||
                (p3Prior(80u)&0xfffffff0u)!=0x50334d60u)priorOk=0u;
        }
        GroupMemoryBarrierWithGroupSync();
        monster::solve(lane);
    }
    AllMemoryBarrierWithGroupSync();
    if(lane<slots && tileUsed[min(lane,14u)]<=192u)
        bins[slot(sid,lane,span,pitch)].words[252]=0u;
    if(!lane){
        uint h=2166136261u;
        [branch]if(sid==2u){
            [loop]for(uint j=0u;j<40u;++j)h=p3Hash(h,packet[j]);
            navH4=p3Hash(p3Hash(p3Hash(h,tick),span),pitch);
            [loop]for(uint i=40u;i<289u;i++)h=p3Hash(h,packet[i]);
        }else{
            [loop]for(uint j=0u;j<896u;++j)h=p3Hash(h,monster::arena[2560u+j]);
        }
        freshH4=h;
    }
    GroupMemoryBarrierWithGroupSync();
    [loop]for(uint j=lane;j<blocks*60u;j+=128u){
        uint k=j/60u, off=192u+j%60u;
        if(tileUsed[k]<=192u){
            uint value=j<size?p3Word(sid,min(j,size-1u)):(off==checkPos?freshH4:0u);
            if(sid==2u&&k==4u){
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
    if(lane<slots && tileUsed[min(lane,14u)]<=192u)
        bins[slot(sid,lane,span,pitch)].words[252]=token(sid,lane);
}

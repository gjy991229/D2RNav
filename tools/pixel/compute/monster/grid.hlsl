#include "common.hlsli"
#include "../camera.hlsli"
groupshared uint cells[1024];
uint3 voxel(uint k){return uint3(k%32,k/1024,(k/32)%32);}
float piece(uint word,uint k){return -float(1u+((word>>(11u*(k%3u)))&2047u))/2048.f;}
uint loadPart(uint k){
 float v=-grid[voxel(k)].w*2048.f;
 return v>=1.f&&v<=2048.f&&round(v)==v ? uint(v)-1u : 0u;
}
uint readWord(uint k){return loadPart(k)|(loadPart(k+1u)<<11u)|(loadPart(k+2u)<<22u);}
#define MONSTER_GRID 1
#define CACHE_WIDE true
#define MONSTER_PRIOR(i) readWord(3u*(i))
namespace monster {
#include "monster.hlsli"
}
#undef MONSTER_PRIOR
RWTexture3D<float4> a4:register(u4);
RWTexture3D<float4> a5:register(u5);
RWTexture3D<float4> a6:register(u6);
// The packet owner lights 21 voxels per lane. Trim only runs of definite
// signal lights at either end of each list. Interior rows (including
// near misses and untagged colours) retain the full native filter.
uint4 trim(uint lane,uint4 lists){
 // solve has finished. Words 0..3 of the arena are free until dispatch end.
 if(lane<4u)monster::arena[lane]=(lane&1u)?0u:0xffffffffu;
 GroupMemoryBarrierWithGroupSync();
 [loop]for(uint t=lane;t<lists.y+lists.w;t+=128u){
  bool four=t<lists.y;
  uint i=four?t:t-lists.y;
  if(signalLight(four?lists.x+4u*i:lists.z+3u*i,four))continue;
  uint a=four?0u:2u;
  InterlockedMin(monster::arena[a],i);
  InterlockedMax(monster::arena[a+1u],i+1u);
 }
 GroupMemoryBarrierWithGroupSync();
 uint2 stop=uint2(monster::arena[1],monster::arena[3]);
 uint2 start=min(stop,uint2(monster::arena[0],monster::arena[2]));
 lists.xz+=start*uint2(4,3);
 lists.yw=stop-start;
 return lists;
}
// Replaced by native 95039 Grid DXIL with the Clean filters.
[noinline] void lighting(uint x,uint y,uint z,float marker,uint a,uint b,uint c,uint d){
 uint3 p=uint3(x,y,z);
 a4[p]=marker+a;a5[p]=marker+b;a6[p]=marker+c;grid[p]=marker+d;
}
[numthreads(8,4,4)]
void main(uint3 group:SV_GroupID,uint lane:SV_GroupIndex){
 uint rows;lights.GetDimensions(rows);
 bool safe=tail.x<=rows&&tail.y<=rows/3u&&tail.z<=rows/4u&&4u*tail.z+3u*tail.y<=rows-tail.x;
 bool ok=all(dim.xyz==uint3(32,8,32));
 bool localWide=mayUseFarmStorage();
 uint end=localWide?1553u*3u:896u*3u;
 uint4 lists=safe?uint4(tail.x,tail.z,tail.x+4u*tail.z,tail.y):0u;
 bool owner=ok&&!any(group);
 if(owner){
  monster::solve(lane);
  AllMemoryBarrierWithGroupSync();
  if(lists.y+lists.w)lists=trim(lane,lists);
 }
 uint3 v=group*uint3(8,1,8)+uint3(lane%8,0,lane/8);
 uint index=(v.y*32+v.z)*32+v.x;
 // The owner's entire stock 8x1x8 tile lies inside the packet. Keep
 // just one call site so the linker emits a single native lighting loop.
 if(!owner&&(lane>=64u||any(v>=dim.xyz)||(ok&&index<end)))return;
 [loop]for(uint k=lane;k<(owner?end:128u);k+=128u){
  float marker=12345.625f;
  if(owner){
   v=voxel(k);
   uint indexWord=k/3u;
   uint payload=0;
   if(indexWord<896u || (monster::arena[2560u]>368u && (monster::arena[2642u]&65536u)))payload=monster::arena[2560u+indexWord];
   marker=piece(payload,k);
  }
  lighting(v.x,v.y,v.z,marker,lists.x,lists.y,lists.z,lists.w);
 }
}

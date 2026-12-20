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
#define MONSTER_PRIOR(i) readWord(3u*(i))
namespace monster {
#include "monster.hlsli"
}
#undef MONSTER_PRIOR
RWTexture3D<float4> a4:register(u4);
RWTexture3D<float4> a5:register(u5);
RWTexture3D<float4> a6:register(u6);
// Replaced by native 95039 Grid DXIL with the Clean filters.
[noinline] void lighting(uint x,uint y,uint z,float marker,uint safe){
 uint3 p=uint3(x,y,z);
 a4[p]=marker+x;a5[p]=marker+y;a6[p]=marker+z;grid[p]=marker+safe;
}
[numthreads(8,4,4)]
void main(uint3 group:SV_GroupID,uint lane:SV_GroupIndex){
 uint rows;lights.GetDimensions(rows);
 bool safe=tail.x<=rows&&tail.y<=rows/3u&&tail.z<=rows/4u&&4u*tail.z+3u*tail.y<=rows-tail.x;
 bool ok=all(dim.xyz==uint3(32,8,32));
 const uint end=896u*3u;
 if(ok&&!any(group)){
  monster::solve(lane);
  AllMemoryBarrierWithGroupSync();
  [loop]for(uint k=lane;k<end;k+=128u){
   uint3 p=voxel(k);
   uint word=monster::arena[2560u+k/3u];
   lighting(p.x,p.y,p.z,piece(word,k),uint(safe));
  }
 }
 uint3 v=group*uint3(8,1,8)+uint3(lane%8,0,lane/8);
 uint index=(v.y*32+v.z)*32+v.x;
 if(lane<64u&&all(v<dim.xyz)&&(!ok||index>=end))
  lighting(v.x,v.y,v.z,12345.625f,uint(safe));
}

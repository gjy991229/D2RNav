#include "common.hlsli"
groupshared uint stateWords[43];
#include "nav.hlsli"
#ifdef CACHE_LAYOUT
#include "layout.hlsli"
#endif
uint3 voxel(uint k){return uint3(k%32,k/1024,(k/32)%32);}
float piece(uint word,uint k){return -float(1+((word>>(11*(k%3)))&2047))/2048.;}
uint loadPart(uint k){return uint(round(-grid[voxel(k)].w*2048))-1;}
uint readWord(uint k){return loadPart(k)|(loadPart(k+1)<<11)|(loadPart(k+2)<<22);}
#ifndef NAV_ONLY
namespace monster {
#include "monster.hlsli"
}
#endif
RWTexture3D<float4> a4:register(u4);
RWTexture3D<float4> a5:register(u5);
RWTexture3D<float4> a6:register(u6);
// Replaced by the filtered original light grid in the DXIL linker.
[noinline] void lighting(uint x,uint y,uint z,float w){
 uint3 p=uint3(x,y,z);
 a4[p]=w+x;a5[p]=w+y;a6[p]=w+z;grid[p]=w;
}
// Persistent solver history is independent of the short-lived UI frame stamp.
static const uint replica=8064;
groupshared uint shadow[41],restoreMode;
uint fingerprint(bool mirror){
 uint h=2166136261u;
 [loop]for(uint j=0;j<40;j++)h=(h^(mirror?shadow[j]:stateWords[j]))*16777619u;
 return h;
}
[numthreads(8,4,4)]
void main(uint3 group:SV_GroupID,uint lane:SV_GroupIndex){
 bool ok=all(dim.xyz==uint3(32,8,32));
 uint base=896*3;
 if(ok && all(group==uint3(1,0,0))){
  if(lane<40)stateWords[lane]=readWord(base+lane*3);
  if(lane<41)shadow[lane]=readWord(replica+lane*3);
  AllMemoryBarrierWithGroupSync();
  if(!lane){
   bool good=fingerprint(false)==shadow[40];
   bool copy=fingerprint(true)==shadow[40];
   restoreMode=good?0u:copy?1u:2u;
  }
  GroupMemoryBarrierWithGroupSync();
  if(lane<40 && restoreMode)stateWords[lane]=restoreMode==1?shadow[lane]:0;
  GroupMemoryBarrierWithGroupSync();
  navigate(lane);
  if(!lane){
   stateWords[40]=env[49].z;
   stateWords[41]=asuint(cam[21].x);
   stateWords[42]=asuint(cam[21].y);
  }
  GroupMemoryBarrierWithGroupSync();
#ifdef CACHE_LAYOUT
  if(lane<75)cells[(lane/25)*82+lane%25]=0;
  GroupMemoryBarrierWithGroupSync();
  if(lane<3)publishLayout(lane);
  GroupMemoryBarrierWithGroupSync();
  [loop]for(uint j=lane;j<3*246;j+=128){
   uint3 p=voxel(base+129+j);
   lighting(p.x,p.y,p.z,piece(cells[j/3],j));
  }
#endif
  if(!lane)shadow[40]=fingerprint(false);
  GroupMemoryBarrierWithGroupSync();
  if(lane<123){
   uint3 p=voxel(replica+lane);
   uint word=lane>=120?shadow[40]:stateWords[lane/3];
   lighting(p.x,p.y,p.z,piece(word,lane));
  }
  for(uint j=lane;j<129;j+=128){
   uint3 p=voxel(base+j);
   lighting(p.x,p.y,p.z,piece(stateWords[j/3],j));
  }
 }
#ifndef NAV_ONLY
 if(ok && !any(group)){
  if(!lane)monster::heroIndex=0xffffffff;
  GroupMemoryBarrierWithGroupSync();
  monster::solve(lane);
  // Finish reading the prior UI packet before any lane overwrites it.
  AllMemoryBarrierWithGroupSync();
  [loop]for(uint k=lane;k<base;k+=128){
   uint3 p=voxel(k);
   uint word=monster::heroIndex!=0xffffffff?monster::arena[2560+k/3]:0;
   lighting(p.x,p.y,p.z,piece(word,k));
  }
 }
#endif
 uint3 v=group*uint3(8,1,8)+uint3(lane%8,0,lane/8);
 uint index=(v.y*32+v.z)*32+v.x;
 bool nativeCell=index>=base+129+CACHE_CELLS && (index<replica||index>=replica+123);
#ifdef NAV_ONLY
 nativeCell=nativeCell||index<base;
#endif
 if(lane<64 && all(v<dim.xyz) && (!ok || nativeCell))
  lighting(v.x,v.y,v.z,12345.625);
}


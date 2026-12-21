// The producer dispatches one group for the N packet.
// The linker aliases the 4608-word lookup table with the monster scratch arena.
namespace nav {
#define NAV_DIRECT 1
#define RANGE_FACTOR 0.8
// The linker runs the original 8 x 4 lighting pass in the z=0 plane.
#define WORKERS BIN_WORKERS

float2 stationXZ(float3 v){
 float height=v.x*cam[9].y+v.y*cam[10].y+v.z*cam[11].y+cam[12].y;
 return worldXZ(v)-height*1.22474487;
}

static const uint SEED_KEY=0x57465331u;
#include "seed/tables.hlsli"
#define WF_BIN_PACKET 1
#include "seed/invert.hlsli"

#include "map/common.hlsli"
#include "map/targets.hlsli"
#include "map/first.hlsli"
#include "map/field.hlsli"
#include "map/world.hlsli"
#include "frame.hlsli"
#include "map/choose.hlsli"
#include "seed/scan.hlsli"
#include "locate.hlsli"
#include "seed/dispatch.hlsli"
#undef WF_BIN_PACKET

#include "layout.hlsli"

void solve(uint lane){
#ifndef NAV_ONLY
 // Snapshot the validated navigation record before navigate replaces it.
 // The same WF_AREA used for captions owns the lifetime of a farm visit.
 uint run=0u,previousSeed=0u;
 if(!lane&&priorOk==N_CONTINUOUS&&packet[WF_AREA-216]==39u){
  previousSeed=packet[WF_SEED-216];
  run=min(0x7fffffu,1u+((packet[WF_FLAGS-216]>>25u)<<16u)+(packet[WF_FRACTION-216]>>16u));
 }
#endif
 navigate(lane);
 // Navigation owns 0..39. Clear the three disjoint layout slices
 // directly in the packet, including every inactive slot.
 [loop]for(uint i=43u+lane;i<289u;i+=WORKERS)packet[i]=0u;
 if(!lane){
#ifndef NAV_ONLY
  // Keep the 23-bit continuous run in unused high bits of the N mirror.
  // An unlocated frame, a scene transition, or a new seed resets the run.
  if(run&&packet[WF_AREA-216]==39u&&previousSeed==packet[WF_SEED-216]){
   packet[WF_FLAGS-216]|=(run>>16u)<<25u;
   packet[WF_FRACTION-216]|=run<<16u;
  }
#endif
  packet[40]=env[49].z;
  packet[41]=asuint(cam[21].x);
  packet[42]=asuint(cam[21].y);
 }
 GroupMemoryBarrierWithGroupSync();
 // Separate independent layout walks on 32-lane waves. Correctness
 // depends only on the disjoint packet slices, for any wave size.
 if(lane<96u&&(lane&31u)==0u)publishLayout(lane>>5u);
 // The caller synchronizes all lanes before reading the completed packet.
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

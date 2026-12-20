struct Cluster {uint words[256];};
RWStructuredBuffer<Cluster> bins:register(u1);
Buffer<float4> lights:register(t8);
cbuffer Camera:register(b3){float4 cam[38];}
cbuffer LightLists:register(b12){uint4 layout[4];}
uint lightOffset(uint i){
 uint start=7*layout[2].x;
 if(i<layout[2].y)return start+3*i;
 return start+3*layout[2].y+4*layout[2].z+4*(i-layout[2].y);
}
RWStructuredBuffer<uint> counts:register(u0);
uint used(uint p){return (p&63)+((p>>6)&1023)+((p>>16)&255)+(p>>24);}
StructuredBuffer<uint2> depthBounds:register(t5);
float2 worldXZ(float3 v){return v.x*cam[9].xz+v.y*cam[10].xz+v.z*cam[11].xz+cam[12].xz;}
#ifdef NAV_DIRECT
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
#endif
#ifndef NAV_DIRECT
#define stationXZ worldXZ
#endif

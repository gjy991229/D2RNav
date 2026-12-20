#define MAP_OVERLAY 1
Buffer<float4> lights:register(t8);
cbuffer Camera:register(b3){float4 cam[38];}
cbuffer LightLists:register(b12){uint4 layout[4];}
cbuffer Environment:register(b10){uint4 env[89];}
cbuffer Grid:register(b2){uint4 tail;uint4 dim;uint4 more[2];}
RWTexture3D<float4> grid:register(u7);

uint lightOffsetFrontEnd(){
 return 7*layout[2].x+3*layout[2].y+4*(layout[2].z+layout[3].x);
}
uint lightOffset(uint i){
 uint n=layout[2].y+layout[3].x;
 if(i>=n){
  uint j=i-n,four=min(j,tail.z);
  return tail.x+4*four+3*(j-four);
 }
 uint start=7*layout[2].x;
 if(i<layout[2].y)return start+3*i;
 return start+3*layout[2].y+4*(layout[2].z+i-layout[2].y);
}
float4 lamp(uint k){
 float4 c=lights[k+1];
 if(tail.y&&k>=tail.x+4*tail.z)c.w=lights[k].w;
 return c;
}
float2 worldXZ(float3 p){return p.x*cam[9].xz+p.y*cam[10].xz+p.z*cam[11].xz+cam[12].xz;}

Buffer<float4> lights:register(t8);
cbuffer Camera:register(b3){float4 cam[38];}
cbuffer LightLists:register(b12){uint4 layout[4];}
cbuffer Environment:register(b10){uint4 env[89];}
#ifdef BIN_PRODUCER
// Only Grid has a reliable b2 tail range.
static const uint4 tail=0;
#else
cbuffer Grid:register(b2){uint4 tail;uint4 dim;uint4 more[2];}
RWTexture3D<float4> grid:register(u7);
#endif

float4 lamp(uint k){
 float4 c=lights[k+1];
 if(tail.y&&k>=tail.x+4*tail.z)c.w=lights[k].w;
 return c;
}
float2 worldXZ(float3 p){return p.x*cam[9].xz+p.y*cam[10].xz+p.z*cam[11].xz+cam[12].xz;}

// Only exact matches can skip the original, more permissive light filter.
// Tail three-row records store the radius in row 0, all front records in row 1.
bool signalLight(uint row,bool four){
#ifdef BIN_PRODUCER
 float r=lights[row+1u].w;
#else
 float r=lights[row+uint(four)].w;
#endif
#ifdef NAV_ONLY
 const float last=322.625f;
#else
 const float last=519.625f;
 if(four&&(r==14.f||r==21.f||r==34.f||r==51.f))
  return asuint(lights[row+3u].y)==0xfbffffffu;
#endif
 return frac(r)==.625f&&(r==48.625f||(r>=128.625f&&r<=152.625f)||
        (r>=175.625f&&r<=176.625f)||(r>=224.625f&&r<=228.625f)||
        (r>=288.625f&&r<=last));
}

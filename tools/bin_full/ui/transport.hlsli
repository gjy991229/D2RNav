#ifndef CUSTOM_UI
#define DRAW_MONSTERS 1
#define CROWN_ONLY 0
#define SHOW_BOSS 1
#define SHOW_CROWN 1
#define SHOW_DOT 1
#define SHOW_NAMES 1
#define BOSS_NAMES 1
#define DANGER_NAMES 1
#define SHOW_LINE 1
static const uint omitted[6]={0u,0u,0u,0u,0u,0u};
bool skipID(uint id){return (omitted[min(id/32,5)]&(1u<<(id%32)))!=0;}
#endif
#if DRAW_MONSTERS
Texture3D<float4> volume:register(t48);
#endif
Texture2D<float4> atlas:register(t10);
cbuffer Environment:register(b10){uint4 env[87];}

static float2 mapPixelsPerUnit;

Texture2D<float4> p3Field:register(t44);
static const uint VOID32=0xffffffffu;
static bool p3UseGrid=false;
uint p3Fold(uint h,uint v){return (h^v)*16777619u;}
uint p3T44(uint sid,uint i,bool header){
 uint bit=i*32u;
 uint first=bit/3u;
 uint offset=bit-first*3u;
 uint start=header?(sid-1u)*64u:(sid==1u?0u:9568u);
 first+=start;
 uint v=0;
 [loop]for(uint k=0;k<11u+uint(offset==2u);++k){
    uint j=first+k;
    uint2 q=uint2(64u+2u*(j&255u),header?126u:128u+2u*(j>>8u));
    uint symbol=f32tof16(p3Field.Load(int3(q,0)).x)&7u;
    v|=(k==0u?symbol>>offset:symbol<<((3u*k-offset)&31u));
 }
 return v;
}
uint p3B(uint i){return p3T44(1u,i,false);}
uint wordAt(uint n){return p3T44(2u,n-216u,false);}
#if DRAW_MONSTERS
uint p3Piece(uint k){
 float v=volume.Load(int4(k&31u,k>>10u,(k>>5u)&31u,0)).w;
 return (uint(round(saturate(-v)*2048.0))-1u)&2047u;
}
uint p3Grid(uint i){
 uint k=i*3u;
 return p3Piece(k)|(p3Piece(k+1u)<<11u)|(p3Piece(k+2u)<<22u);
}
uint gridWord(uint i){
 uint v=0u;
 [branch]if(p3UseGrid)v=p3Grid(i);
 else v=p3B(i);
 return v;
}
#endif
struct P3Stream { uint state,stamp,mode,regular,special; };
P3Stream p3Empty(){
 P3Stream r={1u,VOID32,VOID32,VOID32,VOID32};
 return r;
}
// 0 LIVE, 1 no resource, 2 incomplete commit, 3 bad header, 4 payload,
// 5 expired or future, 6 BIN solve disabled, 7 no valid player/solver result.
P3Stream p3Packet(uint sid,uint now){
 P3Stream r=p3Empty();
 uint2 size;p3Field.GetDimensions(size.x,size.y);
 [branch]if(all(size>=uint2(576,228))&&all(size<=32768u)){
    uint a=p3T44(sid,0,true);
    r.state=3u;
    [branch]if((a&0xffffffefu)==0xd2440100u+sid){
       uint b=p3T44(sid,1,true),c=p3T44(sid,2,true),d=p3T44(sid,3,true);
       uint e=p3T44(sid,4,true),f=p3T44(sid,5,true);
       uint check=p3Fold(p3Fold(p3Fold(p3Fold(p3Fold(2166136261u,a),b),c),d),e);
       [branch]if(check==f&&(d>>16)==(sid==1u?896u:289u)){
          r.state=2u;r.stamp=b;
          [branch]if((a&16u)&&(d&65535u)==(sid==1u?32767u:31u)){
             r.state=5u;
             [branch]if(now-c<=1u&&c-b<=1u&&now-b<=1u){
                r.state=4u;
                [branch]if(p3T44(sid,sid==1u?87u:40u,false)==b){
                   if(sid==2u){
                      r.mode=wordAt(236);
                      if(r.mode==0u || (r.mode&0xfffffffcu)==0x57460100u)r.state=0u;
                   }else{
                      r.mode=p3B(80u);
                      [branch]if((r.mode&0xffffff10u)==0x50334d00u){
                         r.state=6u;
                         [branch]if(r.mode&32u){
                            r.state=7u;
                            [branch]if(p3B(111u)==0x4d570402u){
                               r.regular=p3B(0u);r.special=p3B(1u);
                               r.state=(r.regular<=512u&&r.special<=32u)?0u:4u;
                            }
                         }
                      }
                   }
                }
             }
          }
       }
    }
 }
 return r;
}
#if DRAW_MONSTERS
P3Stream p3Volume(uint now){
 P3Stream r=p3Empty();
 uint3 dims;volume.GetDimensions(dims.x,dims.y,dims.z);
 [branch]if(all(dims==uint3(32,8,32))){
    // Low 11 bits alone can rule out a stale frame even across rollover.
    // Read the rest only after this test. No quality flag can rule out a
    // valid Grid, and a stale BIN cannot mask a fresh Grid result.
    uint lo=p3Piece(261u);
    r.state=5u;
    [branch]if(((now-lo)&2047u)<=1u){
       r.stamp=lo|(p3Piece(262u)<<11u)|(p3Piece(263u)<<22u);
       [branch]if(now-r.stamp<=1u){
          r.state=3u;r.mode=p3Grid(80u);
          [branch]if((r.mode&0xffffff10u)==0x50334d10u){
             r.state=7u;
             [branch]if((r.mode&32u)&&p3Grid(111u)==0x4d570402u){
                r.regular=p3Grid(0u);r.special=p3Grid(1u);
                r.state=(r.regular<=512u&&r.special<=32u)?0u:4u;
             }
          }
       }
    }
 }
 return r;
}
uint p3Pick(P3Stream bin,P3Stream grid){
  // Both LIVE packets are either current or one frame old. This subtraction
  // also handles tick zero immediately after 0xffffffff.
  return grid.state==0u && (bin.state!=0u||bin.stamp-grid.stamp!=1u)?2u:bin.state==0u?1u:0u;
}
#endif
bool p3HasField(){
 uint2 size;p3Field.GetDimensions(size.x,size.y);
 return all(size>=uint2(576,228))&&all(size<=32768u);
}
uint p3Raw(uint j){
 return f32tof16(p3Field.Load(int3(64u+2u*(j&255u),128u+2u*(j>>8u),0)).x)&7u;
}
uint p3NByte(uint word,uint lane){
 uint bit=word*32u+lane*8u;
 uint j=9568u+bit/3u;
 uint v=p3Raw(j)|(p3Raw(j+1u)<<3)|(p3Raw(j+2u)<<6)|(p3Raw(j+3u)<<9);
 return (v>>(bit%3u))&255u;
}
uint p3FastWord(uint sid,uint i){
 uint start=(sid==1u?0u:9568u)+i*32u/3u;
 uint skip=i*32u%3u;
 uint v=p3Raw(start)>>skip;
 [unroll]for(uint k=1u;k<11u;k++)v|=p3Raw(start+k)<<(3u*k-skip);
 if(skip==2u)v|=p3Raw(start+11u)<<31u;
 return v;
}
bool p3Visible(float2 delta){
 // M2 is exactly 0 or 0x505216. The second-lowest bit distinguishes
 // the two encodings. For dense frames use the full renderer.
 uint key=2u*32u+1u;
 if((p3Raw(key/3u)&(1u<<(key%3u)))==0u)return true;
 uint2 cell=(uint2)clamp(delta+float2(448,256),0.,float2(895.,511.));
 uint bit=(744u+(cell.x>>3u))*32u+(cell.y>>4u);
 return (p3Raw(bit/3u)&(1u<<(bit%3u)))!=0u;
}

bool p4GridOnly(){return env[85].w!=0u&&env[86].w!=0u;}

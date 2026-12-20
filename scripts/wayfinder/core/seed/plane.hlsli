// Low word first. Signed coefficients use two's complement modulo 2^64.
// The quotient keeps its sign even when its magnitude exceeds INT_MAX.
#include "basis.hlsli"
static const uint marshMul=0x6ac690c5u;
uint hiProduct(uint a,uint b);
uint2 fullProduct(uint a,uint b){return uint2(a*b,hiProduct(a,b));}
uint2 wideAdd(uint2 a,uint2 b){
    uint low=a.x+b.x;
    return uint2(low,a.y+b.y+uint(low<a.x));
}
uint2 wideMul(uint2 a,uint2 b){
    return uint2(a.x*b.x,hiProduct(a.x,b.x)+a.x*b.y+a.y*b.x);
}
uint2 next64(uint2 a){return wideAdd(fullProduct(a.x,marshMul),uint2(a.y,0));}

uint2 negateWide(uint2 a){return uint2(0u-a.x,~a.y+uint(a.x==0));}

// floor((signedSlope * inputWord + fraction) / 2^32). Guard ticks
// 2, 5 and 12 also use slopes between one and two 32-bit words.
uint2 projected(uint2 slope,uint inputWord,uint fraction){
    uint2 p=fullProduct(slope.x,inputWord);
    uint2 q=uint2(p.y+uint(p.x+fraction<p.x),0);
    if(!slope.y)return q;
    if(slope.y==1)return wideAdd(q,uint2(inputWord,0));
    uint2 delta=negateWide(uint2(inputWord,0));
    return wideAdd(q,slope.y==0xffffffffu?delta:wideAdd(delta,delta));
}

struct Plane {
    uint2 firstX, firstY, colX, colY, rowX, rowY;
    uint width, height;
};

Plane planeAt(uint k,uint u0){
    uint j=basisIndex(k);
    uint4 c=basis[4*j],r=basis[4*j+1],origin=basis[4*j+2],meta=basis[4*j+3];
    uint2 i=projected(negateWide(r.xy),u0,meta.x);
    uint2 t=projected(c.xy,u0,meta.y);
    Plane p;
    p.colX=c.xy;p.colY=c.zw;p.rowX=r.xy;p.rowY=r.zw;
    p.firstX=wideAdd(origin.xy,wideAdd(wideMul(i,c.xy),wideMul(t,r.xy)));
    p.firstY=wideAdd(origin.zw,wideAdd(wideMul(i,c.zw),wideMul(t,r.zw)));
    p.firstY=wideAdd(p.firstY,negateWide(fullProduct(marshMul,u0)));
    p.width=meta.z;p.height=meta.w;
    return p;
}

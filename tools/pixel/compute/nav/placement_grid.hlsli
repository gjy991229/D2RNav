#define MU_PUBLISH
// One implementation of the centre layout. Normally executed only by the
// publishing compute lane. The Resolve fallback is mutually exclusive with
// a valid cache, just like release 2.1.0.
#ifdef MU_PUBLISH
#define WORKSPACE lookup
#else
#define WORKSPACE fallbackScratch
#endif
#ifdef MU_PUBLISH
#include "widths.hlsli"
#endif
static const uint PIN_BIT = 1024;
#ifdef MU_PUBLISH
uint placeTargets(Guide g, float2 size,float2 units,uint viewID,float2 fullView,float reserve) {
#else
uint placeTargets(Guide g, float2 size, float2 units, out uint4 fallbackScratch[16]) {
    [unroll]for(uint z=0;z<16;++z)fallbackScratch[z]=0;
#endif
    float2 limit=size;
    float2 viewport=(viewID!=0)?limit:fullView;
    float bottom=(viewID!=0)?limit.y:min(limit.y,540.-reserve);
#ifdef NAV_BUILDER
    limit*=EDGE_RANGE;
#endif
    uint pending=g.valid, n=0;
    [loop]while(pending) {
        uint slot=firstbitlow(pending);
        pending&=pending-1;
        uint id=(packet[WF_IDS+(slot>>2)-216]>>(8*(slot&3)))&255;
        float2 v=targetOffset(g,slot);
        if(!id || id>=173 || any(abs(v)>2049.))continue;
#if defined(NAV_BUILDER) && HIDE_TARGETS
        if(targetHidden(id))continue;
#endif
#if defined(NAV_BUILDER) && HIDE_ARRIVED
        if(isArrived(v,((g.approx>>slot)&1)!=0))continue;
#endif
        float2 d=float2(v.x-v.y,v.x+v.y)*units;
        float2 dir=d*rsqrt(max(.000001,dot(d,d)));
        float ratio=max(abs(d.x)/limit.x,abs(d.y)/(d.y>0?bottom:limit.y));
        bool pin=(viewID!=0)?ratio<=1.:all(abs(d)<viewport);
        float2 m=pin?d:d/max(1.,ratio);
        if(!pin && n) {
            uint blocked=0;
            [loop]for(uint k=0;k<n;++k) {
                float2 e=m-asfloat(WORKSPACE[16*viewID+k].xy);
                int l=clamp(int(floor(dot(e,dir)/22.)),0,7);
                e-=l*22.*dir;
                if(dot(e,e)<441.)blocked|=1u<<l;
                e-=22.*dir;
                if(dot(e,e)<441.)blocked|=2u<<l;
            }
            float retreat=22.*min(n,uint(firstbitlow(~blocked)));
            m-=dir*min(retreat,max(0.,length(m)-24.));
        }
        bool approx=((g.approx>>slot)&1)!=0;
        uint bits=id|(uint(approx)<<8)|(uint(isArrived(v,approx))<<9)|(uint(pin)<<10);
        WORKSPACE[16*viewID+n]=asuint(float4(m,d));
        WORKSPACE[16*viewID+8+n]=uint4(0,0,asuint(reserveWidth(id)),bits);
        ++n;
    }

    // Keep captions in their own column. Pins prefer the space below them,
    // so a nearby top-edge arrow cannot flip a pin label from left to right.

    [loop]for(uint i=0;i<n;++i) {
        float2 m=asfloat(WORKSPACE[16*viewID+i].xy);
        bool pin=(WORKSPACE[16*viewID+8+i].w&PIN_BIT)!=0;
        float halfW=asfloat(WORKSPACE[16*viewID+8+i].z);
        float halfH=reserveHeight(WORKSPACE[16*viewID+8+i].w&255u);
        float2 safe=(pin?viewport:limit)-float2(halfW+2.,halfH+2.);
        float lower=min(safe.y,bottom-halfH-2.);
        float2 edgeBounds=float2(limit.x,m.y>0?bottom:limit.y);
        float2 centre;
        bool sideEdge=abs(m.x)*edgeBounds.y>=abs(m.y)*limit.x;
        if(pin) {
            centre=m+float2(0.,halfH+10.);
        } else {
            float2 edge=m/max(.001,max(abs(m.x)/limit.x,abs(m.y)/edgeBounds.y));
            float2 offset=float2(halfW+20.,halfH+14.);
            centre=m-sign(m)*offset*saturate(1.-(edgeBounds-abs(edge))/(offset+8.));
            float2 axis=sideEdge?float2(sign(m.x),0):float2(0,sign(m.y));
            float2 guard=sideEdge?float2(110.,46.):float2(68.,halfW+24.);
            float inset=0.;
            [loop]for(uint k=0;k<n;k++)if((WORKSPACE[16*viewID+8+k].w&PIN_BIT)==0) {
                float2 sep=m-asfloat(WORKSPACE[16*viewID+k].xy);
                float depth=dot(sep,axis);
                float tangent=abs(dot(sep,axis.yx));
                if(depth<guard.x)inset=max(inset,depth*saturate((guard.y-tangent)/12.));
            }
            centre-=axis*inset;
        }
        centre=clamp(centre,-safe,float2(safe.x,lower));
        // Expand the blocked interval in both directions. Each moving
        // endpoint permanently clears at least one obstacle per sweep.
        // Only a fully blocked column requires a horizontal change.
        [loop]for(uint col=0;col<5;++col) {
            float x=centre.x;
            if(col) {
                float side=(col&1)?1.:-1.;
                x=col<=2?clamp(m.x+side*(halfW+21.),-safe.x,safe.x):side*safe.x;
            }
            float2 ends=centre.yy;
            [loop]for(uint sweep=0;sweep<=n+i;++sweep) {
                float2 start=ends;
                [loop]for(uint j=0;j<n+i;++j) {
                    bool text=j>=n;
                    uint k=text?j-n:j;
                    float3 pos=asfloat(WORKSPACE[16*viewID+(text?8:0)+k].xyz);
                    float radius=(WORKSPACE[16*viewID+8+k].w&PIN_BIT)?10.:(k==i?13.5:18.);
                    if(abs(x-pos.x)>=halfW+(text?pos.z+3.:radius))continue;
                    float gap=text?32.:14.75+radius;
                    if(abs(ends.x-pos.y)<gap)ends.x=pos.y-gap-.25;
                    if(abs(ends.y-pos.y)<gap)ends.y=pos.y+gap+.25;
                }
                if(all(ends==start) || (ends.x < -safe.y && ends.y > lower))break;
            }
            bool up=ends.x>=-safe.y, down=ends.y<=lower;
            if(!up && !down)continue;
            // Pins stay below their diamond when possible. Side arrows
            // can slide a few pixels to clear a pin without crossing it.
            bool below=down && (!up || pin || ends.y-centre.y<=centre.y-ends.x);
            centre=float2(x,below?ends.y:ends.x);
            break;
        }
        WORKSPACE[16*viewID+8+i].xy=asuint(centre);
    }
    return n;
}
#undef WORKSPACE

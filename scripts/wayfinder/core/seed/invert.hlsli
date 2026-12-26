#include "plane.hlsli"
static int gridDelta=0;
// The sampling grid is centered on the selected town anchor.
#ifndef WF_BIN_PACKET
groupshared uint cells[961];
#endif
groupshared uint face,stage,anchor,stHash,chosen,maximum,found,failed;
groupshared uint evidenceHash, useGuard, fullViews, resumeAt, moreWork;
static bool invertOrder,fromGuard;
static const uint SEED_OK=0x53454f4bu,SEED_BUSY=0x53454259u,SEED_REJECTED=0x53454e4fu;

uint observedTile(int index,uint f){
    uint v=cells[index];
    uint radix=f==6?16:10;
    return invertOrder && v && v<=radix ? radix+1-v : v;
}
#include "windows.hlsli"
#ifdef WF_BIN_PACKET
#include "edges.hlsli"
static bool edgePass=false;
// All complete Kurast primary schedules begin with four consecutive
// draws. Reject an impossible prefix before testing individual schedules.
bool kurastPrefix(uint root){
    uint4 want;
    [unroll]for(uint j=0;j<4;j++){
        uint tag=getroomWords(j);
        uint cellValue=cells[int(tag&1023)+gridDelta];
        if(!cellValue)return true; // Partial confirmation still checks every observed tile.
        want[j]=(tag>>18)-cellValue;
    }
    uint2 s=uint2(root,666);
    uint4 values=0;
    [unroll]for(uint i=1;i<=12;i++){
        s=next64(s);
        values=uint4(values.yzw,s.x);
        if(i==4||i==5||i>=9){
            if(all(values%uint4(22,7,22,8)==want))return true;
        }
    }
    return false;
}
// A whole schedule must match. Never choose a different model per tile.
bool matchesEdge(uint root,uint f,bool secondary,uint size){
    uint3 range=edgeRange(2*f+uint(secondary));
    [loop]for(uint j=0;j<range.y;j++){
        uint2 mask=edgeMasks[range.x+j];
        uint2 s=uint2(root,666);
        uint tick=0;
        bool valid=true;
        [loop]for(uint i=0;i<size;i++){
            uint tag=secondary?getguardWords(i):getroomWords(i);
            uint v=observedTile(int(tag&1023)+gridDelta,f);
            uint next=range.z+(mask.x?firstbitlow(mask.x):32+firstbitlow(mask.y));
            if(mask.x)mask.x&=mask.x-1;else mask.y&=mask.y-1;
            if(!v)continue;
            [loop]while(tick<next){s=next64(s);tick++;}
            if((f<4?s.x%12+1:(tag>>18)-s.x%max(1u,tag>>18))!=v){valid=false;break;}
        }
        if(valid)return true;
    }
    return false;
}
#endif

uint pairKey(uint2 v){return v.x|(v.y<<16);}
uint2 unpackKey(uint v){return uint2(v&65535,v>>16);}
uint zone(uint f){return f<4?1u:f==4?40u:f==5?75u:f==6?103u:109u;}
uint roomSeed(uint g,uint k,uint f){
    uint2 s=uint2(g*marshMul+666u+zone(f),666);
    [loop]for(uint j=0;j<k;j++)s=next64(s);
    return s.x*marshMul+666;
}
bool matchesRoom(uint root,uint f,bool secondary,uint start,uint size){
    uint2 s=uint2(root,666);uint tick=0;
    [loop]for(uint i=0;i<size;i++){
        uint tag=secondary?getguardWords(start+i):getroomWords(start+i);
        uint v=observedTile(int(tag&1023)+gridDelta,f);if(!v)continue;
        [loop]while(tick<((tag>>10)&255)){s=next64(s);tick++;}
        if((f<4?s.x%12+1:(tag>>18)-s.x%max(1u,tag>>18))!=v)return false;
    }
    return true;
}
bool verifyRoom(uint g,uint f,bool secondary,uint step){
    uint root=roomSeed(g,step,f);
#ifdef WF_BIN_PACKET
    if(edgePass&&f==5&&!secondary&&!kurastPrefix(root))return false;
#endif
    uint models=secondary?guardCount(f):modelCount(f);
    uint size=secondary?guardSize(f):ruleAt(3);
    [loop]for(uint j=0;j<models;j++){
        uint start=secondary?j*size:ruleAt(6*j+2);
        if(matchesRoom(root,f,secondary,start,size))return true;
    }
#ifdef WF_BIN_PACKET
    if(edgePass)return matchesEdge(root,f,secondary,size);
#endif
    return false;
}
bool verifyStarts(uint g,uint f,bool secondary){
    uint base=secondary?guardTick(f):primaryTick(f);
    // Try the usual room start first, then -2, -1, +1, +2 in Acts IV/V.
    [loop]for(int d=0;d<=(f>=6?4:0);d++)
        if(verifyRoom(g,f,secondary,base+(d==0?0:d<=2?d-3:d-2)))return true;
    return false;
}
bool confirmGame(uint g,uint f){
    // Match the same ordering and room schedules accepted by searchCamp.
    // Both rooms must agree on the order, but can start at different ticks.
    [loop]for(uint pass=0;pass<=(f>=6?1u:0u);pass++){
        invertOrder=pass!=0;
        if(verifyStarts(g,f,false)&&verifyStarts(g,f,true))return true;
    }
    return false;
}
void checkRoot(uint root,uint start,uint size,uint f){
    if(!matchesRoom(root,f,fromGuard,start,size))return;

    // Each supported start step must agree with every available primary
    // and guard observation, including the cells outside the chosen window.
    bool tryTicks=f>=6;
    [loop]for(int shift=tryTicks?-2:0;shift<=(tryTicks?2:0);shift++){
        uint k=(fromGuard?guardTick(f):primaryTick(f))+shift;
        Plane p=planeAt(k,(root-666u)*0x8a3e6e0du);
        [loop]for(uint a=0;a<p.width;a++){
            uint2 xx=p.firstX,yy=p.firstY;
            p.firstX=wideAdd(p.firstX,p.colX);
            p.firstY=wideAdd(p.firstY,p.colY);
            [loop]for(uint b=0;b<p.height;b++){
                bool fits=(xx.y|yy.y)==0 && yy.x<marshMul;
                uint g=(xx.x-667u)*0x8a3e6e0du;
                xx=wideAdd(xx,p.rowX);
                yy=wideAdd(yy,p.rowY);
                if(!fits)continue;
                g-=(zone(f)-1)*0x8a3e6e0du;
                if(roomSeed(g,k,f)!=root)continue;
                if(!verifyStarts(g,f,!fromGuard))continue;
                InterlockedMin(chosen,g);InterlockedMax(maximum,g);InterlockedOr(found,1);
            }
        }
    }
}
float coeffAt(uint baseAt,uint idx,float scale){
    uint w=matrixAt(baseAt+(idx>>1));
    return float(int(w<<((idx&1)?0:16))>>16)*scale;
}
// Four packed QR coefficients per dot. The unused lanes in a tail are
// zero, including the last short block of a row.
float rowDot(uint base, uint index, float4 x){
    uint i=base+(index>>1);
    uint2 w=uint2(matrixAt(i),matrixAt(i+1));
    if(index&1)w=(w>>16)|(uint2(w.y,matrixAt(i+2))<<16);
    int4 q=int4(w.x<<16,w.x,w.y<<16,w.y)>>16;
    return dot(float4(q),x);
}
uint vectorStart(uint model,uint f){
    if(fromGuard)return 1024+192*model+(f==5?60:f==6?90:166);
    return ruleAt(6*model+2)+ruleAt(6*model+3);
}
void invert(uint model,uint f,uint width,uint guess,uint share,uint task){
    uint at=6*model;
    uint off=fromGuard?192*model:ruleAt(at),n=width,refs=vectorStart(model,f);
    uint size=fromGuard?guardSize(f):ruleAt(at+3),src=fromGuard?size*model:ruleAt(at+2);
    uint Q=off+n,R=Q+((n*n+1)>>1);
    float target[18],z[18],budget[18];
    int coef[18],upper[18];
    // Shift observations in from the high row down to row zero. A dynamic
    // private array here made RDNA reserve a scratch stack for every thread.
    // Preserve the ascending dot-product order and the final 0.5 component.
    float4 u0=float4(.5,0,0,0),u1=0,u2=0,u3=0,u4=0;
    uint carry=0;
    [loop]for(int ii=int(n)-2;ii>=0;--ii){
        uint refTag=getroomWords(refs+uint(ii)),code=observedTile(refTag?int(refTag&1023)+gridDelta:0,f);
        uint value;
        if(f>=4){
            uint modN=(refTag>>10)&31;
            if(!modN)carry=0;
            else{
             if(!code){code=1+(guess-1)%modN;guess=1+(guess-1)/modN;}
             if(!code||code>modN)return;
             carry=(2*modN-code+carry*((refTag>>15)&31)-(refTag>>20))%modN;
            }
            value=carry;
        }else{
            if(!code){code=1+(guess-1)%12;guess=1+(guess-1)/12;}
            if(code>12)return;
            uint r=(code-1)&3;
            carry=(carry+code-1)%3;
            r+=4*((carry+3-r)%3);
            if(refTag&4096)carry=0;
            value=r;
        }
        float obs=float(value)+.5-asfloat(getroomWords(refs+n-1+ii));
        u4=float4(u3.w,u4.xyz);u3=float4(u2.w,u3.xyz);
        u2=float4(u1.w,u2.xyz);u1=float4(u0.w,u1.xyz);
        u0=float4(obs,u0.xyz);
    }
    [loop]for(uint i=0;i<n;i++){
        float sum=0;
        // The observation vector is zero-padded after the last 0.5.
        // Shift once per four coefficients, keeping scalar accumulation
        // order. Up to three extra packed coefficients multiply by zero.
        float4 a0=u0,a1=u1,a2=u2,a3=u3,a4=u4;
        [loop]for(uint k=0;k<n;k+=4){
            [unroll]for(uint j=0;j<4;j++)
                sum+=coeffAt(Q,i*n+k+j,1.0/32767)*a0[j];
            a0=a1;a1=a2;a2=a3;a3=a4;
        }
        target[i]=sum;
    }
    // Maintain QR coordinates in registers, nearest row first.
    float4 a=0,b=0,c=0,d=0;
    // Keep the parent and remaining budget live on descent. Only the
    // reverse step needs the saved state of a row with a candidate.
    uint paths[19],partial[18];uint parent=0;
    paths[n]=((share<<8)-1)<<16;
    int row=int(n)-1;float available=float(n)*.25+.002;bool enter=true;
    // The six guard tags in Kurast produce much shorter vectors. Split
    // them down to row 3 to keep the model's workers occupied.
    int splitRow=fromGuard&&f==5?3:6;
    // Bound all branches to avoid stalling the renderer on bad input.
    [loop]for(uint iter=0;iter<80000;iter++){
        if(row>=int(n))return;
        uint baseR=uint(row)*n-(uint(row)*uint(row+1))/2;
        float diag=coeffAt(R,baseR+row,1.0/4096);
        if(!diag){InterlockedOr(failed,1);return;}
        int pick,end;
        float mid;
        if(enter){
            mid=target[row];
            uint offset=baseR+row+1;
            uint count=n-1-row;
            float sum=rowDot(R,offset,a)+rowDot(R,offset+4,b);
            if(count>8)sum+=rowDot(R,offset+8,c);
            if(count>12)sum+=rowDot(R,offset+12,d);
            mid-=sum*(1.0/4096);
            mid/=diag;
            float w=sqrt(max(0,available))/abs(diag)+.00003;
            pick=int(ceil(mid-w));end=int(floor(mid+w));
        }else{
            parent=partial[row];available=budget[row];
            mid=z[row];pick=coef[row]+1;end=upper[row];
        }
        if(pick>end){
            a=float4(a.yzw,b.x);b=float4(b.yzw,c.x);
            c=float4(c.yzw,d.x);d=float4(d.yzw,0);
            row++;enter=false;continue;
        }
        if(enter){
            partial[row]=parent;budget[row]=available;
            upper[row]=end;z[row]=mid;
        }
        coef[row]=pick;
        // Each model worker owns 256 integer slots. High nodes may span
        // several workers. Below the split, one midpoint owner walks the
        // entire subtree. A tiny or zero weight still has one integer slot.
        [branch]if(share>1&&row>=splitRow){
            uint interval=paths[row+1], first=interval&65535, last=interval>>16;
            [branch]if((first>>8)!=(last>>8)){
                float limit=available;
                float radius=sqrt(max(0,limit))/abs(diag)+.00003;
                int lower=int(ceil(mid-radius));
                precise float total=0, below=0, through=0;
                [loop]for(int x=lower;x<=end;x++){
                    float dx=(float(x)-mid)*diag;
                    float e=max(0,limit-dx*dx);
                    float w=e*e;w*=w;
                    if(x==pick)below=total;
                    total+=w;
                    if(x==pick)through=total;
                }
                if(total>0){
                    uint count=last-first+1;
                    uint lowerCut=min(count-1,uint(round(count*(below/total))));
                    uint upperCut=min(count,uint(round(count*(through/total))));
                    last=first+max(lowerCut+1,upperCut)-1;
                    first+=lowerCut;
                }
                if(task<(first>>8)||task>(last>>8)){enter=false;continue;}
            }
            if(row==splitRow&&task!=((first+last)>>9)){enter=false;continue;}
            paths[row]=first|(last<<16);
        }
        uint root=parent+matrixAt(off+row)*uint(pick);
        if(!row){
            checkRoot(root,src,size,f);enter=false;
        }else{
            d=float4(c.w,d.xyz);c=float4(b.w,c.xyz);
            b=float4(a.w,b.xyz);a=float4(pick,a.xyz);
            parent=root;
            float dist=(float(pick)-mid)*diag;
            available=available-dist*dist;row--;enter=true;
        }
    }
    InterlockedOr(failed,1);
}
void searchCamp(uint model,uint f,uint share,uint task){
    uint n=fromGuard?(f==5?(model?8:7):f==6?10:14):ruleAt(6*model+1);
#ifdef WF_BIN_PACKET
    if(fromGuard&&f==5)n=kurastWidth(model);
#endif
    uint base=vectorStart(model,f),limit=1;
#ifdef WF_BIN_PACKET
    uint missing=0;
#endif
    [loop]for(uint k=0;k<n-1;k++){
        uint item=getroomWords(base+k);
        if(item)if(!cells[int(item&1023)+gridDelta]){
#ifdef WF_BIN_PACKET
            // Limit only the selected inversion vector, after pivoting.
            // Skipping a model invalidates the entire search, so a partial
            // enumeration can never make a candidate look unique.
            if(++missing>2u){InterlockedOr(failed,1);return;}
#endif
            uint radix=f>=4?((item>>10)&31):12;
#ifdef WF_BIN_PACKET
            // BIN rejects a third hole above. Two 5-bit radices give at
            // most 31*31, so avoid the dynamic UINT_MAX divide that
            // prevents PSO creation on NVIDIA 595.xx.
            if(radix==0u){InterlockedOr(failed,1);return;}
#else
            if(limit>0xffffffffu/radix){InterlockedOr(failed,1);return;}
#endif
            limit*=radix;
        }
    }
    // Keep the inexpensive towns' single-hole search in one dispatch.
    // Kurast's mixed tags leave many more room roots per guess. Give
    // one guess all workers in its model, and page the rest across frames.
    // Preserve the 128-worker camp page sizes when widening BIN. Page
    // boundaries also determine when a repeat observation can resume.
    uint batch=f==0?32u:f<4?24u:f==4?100u:f==5?1u:f==6?32u:1u;
    uint page=resumeAt;
#ifdef WF_BIN_PACKET
    if(edgePass&&f==5)page=0; // The caller partitions models, not missing cells.
    // Longer jobs wait for a repeated fingerprint. Keep the short
    // one/two-hole schedules unchanged. Page 1 runs deferred batch 0.
    if(limit>8u*batch){
        if(!page){InterlockedOr(moreWork,1);return;}
        --page;
    }
#endif
    if(page>(limit-1)/batch)return;
    uint first=page*batch,remaining=limit-first;
    if(remaining>batch)InterlockedOr(moreWork,1);
    uint left=min(batch,remaining);
    [loop]for(uint j=task;j<max(left,share);j+=share){
        uint which=j%left;
        invert(model,f,n,first+which+1,left>share?1:(share-1-which)/left+1,
               left>share?0:task/left);
    }
}

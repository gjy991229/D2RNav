// Time only controls scene continuity. The session lock survives interruptions.
static const uint N_RESTORED=3u;
bool p3PriorTile(uint sid,uint k,uint span,uint pitch,uint tick);
float p3Elapsed(uint span,uint pitch,uint stamp){
    if(!p3PriorTile(2u,4u,span,pitch,stamp+1u))return 0.f;
    uint t=slot(2u,4u,span,pitch),time=bins[t].words[244];
    if(!(asfloat(time)>0.f&&asfloat(env[2].w)>0.f)||bins[t].words[245]!=p3Hash(stamp,time))return 0.f;
    return asfloat(env[2].w)-asfloat(time);
}
bool p3PriorTile(uint sid,uint k,uint span,uint pitch,uint tick){
    uint t=slot(sid,k,span,pitch);
    if(tileUsed[k]>192u)return false;
    return bins[t].words[252]==token(sid,k)&&bins[t].words[253]==tick-1u &&
           bins[t].words[254]==pitch && used(bins[t].words[255])<=192u;
}
// A blocked mirror can lag a newer primary, including a rejection. Stage
// its replacement in the unused layout slice until all five tiles pass.
bool p3RecoverPrimary(uint span,uint pitch,uint stamp){
    [loop]for(uint b=0u;b<5u;b++)
        if(!p3PriorTile(2u,b,span,pitch,stamp+1u))return false;
    uint h=2166136261u;
    // Twelve consecutive reads divide both the 60-word stride and the
    // 48-word prefix of the last tile. Its final payload word is slot 240.
    [loop]for(uint tile=0u;tile<5u;++tile){
        uint t=slot(2u,tile,span,pitch);
        uint count=tile==4u?48u:60u;
        [loop]for(uint off=0u;off<count;off+=12u){
            [unroll]for(uint j=0u;j<12u;j++){
                uint i=tile*60u+off+j;
                uint x=bins[t].words[192u+off+j];
                if(i<40u)packet[44u+i]=x;
                if(i==40u&&x!=stamp)return false;
                h=p3Hash(h,x);
            }
        }
    }
    h=p3Hash(h,bins[slot(2u,4u,span,pitch)].words[240]);
    if(h!=bins[slot(2u,4u,span,pitch)].words[243])return false;
    [loop]for(uint j=0u;j<40u;++j)packet[j]=packet[44u+j];
    return true;
}
void p3ReadN(uint lane,uint span,uint pitch,uint tick){
    uint a=slot(2u,5u,span,pitch);
    if(lane<44u){
        uint v=0u;
        [branch]if(!skipHistory&&tileUsed[5]<=192u)v=bins[a].words[192u+lane];
        packet[lane]=v;
    }
    GroupMemoryBarrierWithGroupSync();
    if(!lane){
        bool reset=skipHistory!=0u;
        uint stamp=packet[40];
        bool good=!reset&&packet[41]==span&&packet[42]==pitch&&p3PriorTile(2u,5u,span,pitch,stamp+1u);
        [branch]if(good){
            uint h=2166136261u;
            [loop]for(uint i=0;i<40u;i+=8u)
                [unroll]for(uint j=0;j<8u;++j)h=p3Hash(h,packet[i+j]);
            h=p3Hash(p3Hash(p3Hash(h,packet[40]),packet[41]),packet[42]);
            good=h==packet[43];
        }
        [branch]if(!reset&&(!good||tick-stamp>1u)&&tileUsed[0]<=192u){
            uint primary=bins[slot(2u,0u,span,pitch)].words[253];
            [branch]if((!good||tick-primary<tick-stamp)&&p3RecoverPrimary(span,pitch,primary)){
                // Memo readers after the fence need the selected stamp,
                // even when the mirror still describes an older frame.
                stamp=primary;
                packet[40]=primary;
                good=true;
            }
        }
        // Render ticks can advance for the whole loading screen while
        // animation time stands still. Only continuity depends on the gap.
        // Reject backwards counters, allowing natural uint wraparound.
        priorOk=0u;
        uint delta=tick-stamp;
        [branch]if(good&&delta<0x80000000u){
            float dt=p3Elapsed(span,pitch,stamp);
            if(dt>=0.f){
                if(delta==1u&&dt<=1.f)priorOk=N_CONTINUOUS;
                else if(packet[0]==nav::SEED_KEY&&packet[2]==~packet[1]&&packet[7]==nav::SEED_OK){
                    // Preserve the confirmed town and checked departure for
                    // door/portal validation. Rebuild all visible geometry.
                    priorOk=N_RESUMED;
                    nav::clearScene(nav::WF_SEEDED,packet[3]);
                }
            }
        }
        bool known=priorOk&&packet[0]==nav::SEED_KEY&&packet[2]==~packet[1]&&packet[7]==nav::SEED_OK;
        if(known&&(session.state&RETIRED)){
            priorOk=0u;known=false;
        }
        if(session.state&LOCKED){
            if(!known||packet[1]!=session.seed){
                // Reconstruct the seed and a verified departure only. No old
                // screen geometry, pending inversion or route memo may leak.
                [loop]for(uint i=0;i<40u;i++)packet[i]=0;
                packet[0]=nav::SEED_KEY;packet[1]=session.seed;packet[2]=~session.seed;
                packet[7]=nav::SEED_OK;packet[3]=(session.state>>ACT_SHIFT)&7u;
                packet[4]=nav::proof(session.seed,packet[3]);
                if(session.state&HAS_DEPARTURE){
                    packet[10]=session.motion;packet[26]=session.departure;
                    packet[14]=packet[4]^session.motion^session.departure;packet[22]=session.seed;
                }
                nav::clearScene(nav::WF_SEEDED,packet[3]);
                priorOk=N_RESTORED;
            }
            known=true;
        }
        // Never resume a candidate from a stale mirror or after restoring
        // the lock. A gap by itself is not a reason to revalidate.
        nav::replacement=known&&priorOk==N_CONTINUOUS?session.state>>WORK_SHIFT:0u;
        if(!nav::replacement&&(session.state>>WORK_SHIFT)){
            packet[5]=0;packet[6]=0;packet[8]=0;
        }
        // A healthy location and six equal tiles can both survive a game
        // change. Periodic checks must verify all available room evidence.
        bool due=!known||nav::replacement!=0u||tick-session.stamp>=nav::CHECK_INTERVAL;
        needSeed=due?nav::CHECK_FULL:0u;
    }
    GroupMemoryBarrierWithGroupSync();
    if(lane<8u){
        uint v=0u;
        [branch]if(priorOk&&priorOk!=N_RESTORED&&p3PriorTile(2u,4u,span,pitch,packet[40]+1u)){
            v=bins[slot(2u,4u,span,pitch)].words[memoOffset(lane)];
        }
        routeMemo[lane]=v;
    }
    if(lane<40u&&!priorOk)packet[lane]=0u;
    // navigate's initialization barrier covers both clears and memo reads.
    // Only a continuous (already validated) packet may be read before it.
}

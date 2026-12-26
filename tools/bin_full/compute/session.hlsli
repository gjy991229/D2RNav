// N owns first-plane row zero x=12..15. Each copy fits behind 248
// native indices. A longer list overwrites the tag before its payload.
// The record survives pitch changes within an allocation, not UAV recreation.
static const uint SESSION_OFFSET=248u;
static const uint SESSION_TAG=0x534e4233u, WAIT_ENV=1u, PROBE=2u, CANDIDATE=4u,
    LOCKED=8u,HAS_DEPARTURE=16u,ACT_SHIFT=5u,WORLD_SEEN=256u,RETIRED=512u;
// Once locked, stamp dates the last periodic probe or exact check.
// The upper bits carry a replacement search cursor, never a lock veto.
static const uint WORK_SHIFT=10u;
struct Session {uint stamp,state,seed,departure,motion;};
groupshared Session session;
// skipHistory is shared with p3ReadN. Values 0/1 mean reuse/reset.
static const uint SKIP_WORLD=2u;

uint sessionSeal(Session s,uint shape){
    uint h=p3Hash(SESSION_TAG,shape);
    h=p3Hash(p3Hash(h,s.stamp),s.state);
    return p3Hash(p3Hash(p3Hash(h,s.seed),s.departure),s.motion);
}

Session loadSession(out uint shape){
    Session s=(Session)0;
    shape=0;
    [loop]for(uint t=12;t<16;t++){
        if(used(counts[t])>SESSION_OFFSET)continue;
        if(bins[t].words[248]!=SESSION_TAG)continue;
        uint size=bins[t].words[249];
        Session v={bins[t].words[250],bins[t].words[251],bins[t].words[252],bins[t].words[253],bins[t].words[254]};
        if(sessionSeal(v,size)==bins[t].words[255]){shape=size;return v;}
    }
    return s;
}

void storeSession(Session s,uint pitch){
    uint shape=pitch|(layout[0].y<<16),h=sessionSeal(s,shape);
    [loop]for(uint t=12;t<16;t++){
        [branch]if(used(counts[t])<=SESSION_OFFSET){
            bins[t].words[248]=SESSION_TAG;bins[t].words[249]=shape;
            bins[t].words[250]=s.stamp;bins[t].words[251]=s.state;
            bins[t].words[252]=s.seed;bins[t].words[253]=s.departure;
            bins[t].words[254]=s.motion;bins[t].words[255]=h;
        }
    }
}

// The signature may exist for a single BIN dispatch. A loading gap alone
// never discards a lock. Check all three front/middle ranges, including z.
bool exitSignature(){
    return env[52].w==0u && layout[2].y==0u && layout[2].z==0u && layout[3].x==0u &&
           abs(asfloat(env[53].z)-.1f)<.0001f && abs(asfloat(env[53].x)-499.9f)<.05f &&
           (env[49].x==0u || env[49].x==asuint(.5f));
}

// Called by N lane zero after native writes. The existing tile barrier
// publishes this decision to all lanes. No separate HUD or history pass.
void beginSession(uint pitch,uint tick,bool world){
    uint shape;
    Session s=loadSession(shape);
    bool changed=shape!=(pitch|(layout[0].y<<16));
    skipHistory=uint(changed);
    if(env[52].w==0u && ((s.state&WAIT_ENV)||((s.state&WORLD_SEEN)&&exitSignature()))){
        // Also forget a transient old town when another exit sample arrives.
        s=(Session)0;
        s.state=WAIT_ENV|RETIRED;
        s.stamp=tick;
        storeSession(s,pitch);
        skipHistory=SKIP_WORLD;
        return;
    }
    if(!world)return;
    if(s.state&WAIT_ENV){
        skipHistory=1u;
        uint dt=tick-s.stamp;
        bool gap=dt>1u&&dt<0x80000000u;
        if(gap||((s.state&PROBE)&&dt!=0u)){
            // Never promote an observation across a gap or layout change.
            if(dt==1u&&!changed&&(s.state&CANDIDATE)){
                // A single old-town frame can follow the exit. Keep its
                // candidate for a bare landing but check this frame before
                // publishing when the new town is already visible.
                s.state=LOCKED|(s.state&(HAS_DEPARTURE|(7u<<ACT_SHIFT)));
                s.stamp=tick-nav::CHECK_INTERVAL;
            }else{
                s=(Session)0;
                s.state=RETIRED;
            }
        }else{
            // Stage even a single frame of town evidence without exposing it.
            s=(Session)0;
            s.state=WAIT_ENV|PROBE|RETIRED;
        }
    }else if(!shape)s.state=RETIRED;
    if(!(s.state&LOCKED))s.stamp=tick;
    session=s;
}

void finishSession(uint pitch){
    Session s=session;
    if(packet[0]==nav::SEED_KEY&&packet[2]==~packet[1]&&packet[7]==nav::SEED_OK){
        // A unique replacement invalidates the previous departure proof too.
        if((s.state&LOCKED)&&s.seed!=packet[1]){
            s.state&=WORLD_SEEN;
            s.motion=s.departure=0u;
        }
        if(!(s.state&LOCKED)||needSeed==nav::CHECK_ATTEMPT||
           env[49].z-s.stamp>=nav::CHECK_INTERVAL)s.stamp=env[49].z;
        if(!(s.state&LOCKED)){
            s.seed=packet[1];
            if(s.state&PROBE)s.state|=CANDIDATE;
            else s.state=(s.state&~RETIRED)|LOCKED;
        }
        uint act=packet[3],proof=nav::proof(s.seed,act);
        if(act>=1u&&act<=5u&&packet[4]==proof){
            s.state=(s.state&~(HAS_DEPARTURE|(7u<<ACT_SHIFT)))|(act<<ACT_SHIFT);
            if(packet[22]==s.seed&&packet[14]==(proof^packet[26]^packet[10])){
                s.state|=HAS_DEPARTURE;s.departure=packet[26];s.motion=packet[10];
            }
        }
    }
    s.state=(s.state&((1u<<WORK_SHIFT)-1u))|(nav::replacement<<WORK_SHIFT);
    if(env[52].w==1u&&!(s.state&PROBE))s.state|=WORLD_SEEN;
    storeSession(s,pitch);
}

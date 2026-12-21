// Geometry only. Actor and navigation resources belong to the pixel stage.
cbuffer Projection:register(b0){float4 rows[4];}
void main(float3 v:ATTR0,float2 uv:ATTR1,out float4 pos:SV_Position,
          out float4 plane:TEXCOORD0,out nointerpolation float4 box:TEXCOORD1,
          out float4 frame:TEXCOORD2){
    precise float4 p=v.y*rows[1];
    p=mad(rows[0],v.x,p);
    p=mad(rows[2],v.z,p);
    pos=(p+rows[3])*float4(1,-1,1,1);
    float2 screen=.5+.5*float2(pos.x,-pos.y)/max(pos.w,1.e-12);
    plane=float4(uv,screen);
    box=0;
    frame=float4(screen,0,0);
    bool right=abs(uv.x-68./560.)<.00002 || abs(uv.x-34./288.)<.00002;
    bool left=abs(uv.x)<.00002;
    bool yEdge=abs(uv.y)<.00002 || abs(uv.y-1.)<.00002 ||
               abs(uv.y-34./36.)<.00002 || abs(uv.y-15./18.)<.00002;
    bool compact=WaveGetLaneCount()==8u;
    if(!WaveActiveAnyTrue((right||(compact&&left))&&yEdge))return;
    if((left||right)&&yEdge&&pos.w>0){

        float4 geometry=float4(screen,uv);
        float4 lo=WaveActiveMin(geometry);
        float4 hi=WaveActiveMax(geometry);
        float2 span=hi.xy-lo.xy;
        uint index=(right?1:0)+(uv.y>.5?2:0);
        uint corners=WaveActiveBitOr(1u<<index);
        bool aligned=all(abs(screen-float2(right?hi.x:lo.x,uv.y>.5?hi.y:lo.y))<.00001);
        // The 8-lane indexed path can see just one vertical edge.
        // Require both UV endpoints, one x, and the native projected height.
        if(compact && (corners==5u||corners==10u) && span.x<.000001 && WaveActiveAllTrue(aligned)){
            float height=span.y*1080.;
            bool mini=height<12.;
            float normal=height*(mini?2.:1.);
            bool match=abs(hi.w-1.)<.00002?
                 min(abs(normal-18.),abs(normal-16.875))<.08:
                 abs(hi.w-34./36.)<.00002?abs(normal-17.)<.08:abs(normal-14.0625)<.08;
            if(!match||lo.w>.00002||any(lo.xy<0.)||any(hi.xy>1.))return;
            bool sideMap=mini&&hi.y<.43&&abs(lo.x-.5)>.18;
            float leftX=sideMap&&lo.x>.5?2./3.:0.;
            float2 corner=float2(leftX+(right?(sideMap?1./3.:1.):0.),uv.y>.5?(sideMap?.44:1.):0.);
            pos.xy=(corner*2.-1.)*float2(1,-1)*pos.w;
            plane=float4(uv,corner);
            box=float4(lo.x,.5*(lo.y+hi.y),right?-2.:-1.,span.y);
            frame=float4(screen,hi.w,-1.);
            return;
        }
        if(countbits(corners)<3||!WaveActiveAllTrue(aligned)||any(span<.0005)||any(span>.10))return;
        float2 center=.5*(lo.xy+hi.xy);
        bool mini=span.y<.012 && center.y<.43 && abs(center.x-.5)>.18;
        float2 boundsMin=0.,boundsMax=1.;
        if(mini){
            float x=center.x>.5?2./3.:0.;
            boundsMin=float2(x,0.);
            boundsMax=float2(x+1./3.,.44);
        }
        float2 corner=float2(right?boundsMax.x:boundsMin.x,uv.y>.5?boundsMax.y:boundsMin.y);
        pos.xy=(corner*2.-1.)*float2(1,-1)*pos.w;
        plane=float4(uv,corner);
        box=float4(center,span);
        frame=float4(lo.zw,hi.zw);
    }
}

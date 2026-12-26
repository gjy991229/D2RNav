// Geometry only. Actor and navigation resources belong to the pixel stage.
cbuffer Projection:register(b0){float4 rows[4];}

// Coordinates below are in the game's UI layout units. Icon scale is
// independent of layout scale on some clients.
float cornerError(float2 mid){
    float dy=mid.y*1080.-180.;
    return min(abs(dy+4.),abs(dy-(mid.x>.5?35.:44.)));
}
bool cornerIcon(float2 mid,float height){
    return abs(abs(mid.x-.5)-1./3.)<2.*height && cornerError(mid)<3.1;
}

// A compact wave may see only one edge. In clip space the viewport
// cannot be inferred from that edge. Use vertical layout and UV evidence,
// then recover the horizontal scale from both edges in the sprite PS.
bool anchoredEdge(float2 mid,float height,float vMax,bool right,bool side){
    float y=mid.y*1080.;
    float x=side?(mid.x>.5?5./6.:1./6.):.5;
    float dx=(mid.x-x)*(right?1.:-1.);
    float dy=y-(side?180.:540.);
    float error=side?cornerError(mid):abs(dy+7.);
    bool plain=abs(vMax-15./18.)<.00002 && abs(dy)<1.51;
    if(plain)error=abs(dy);
    // The icon and the HUD can have independent scales. Do not use the
    // projected height to choose the map location.
    float radius=side?8.5:17.;
    float offset=plain?0.:(right?-2.:2.);
    float expected=(side?9.:18.)*vMax;
    // Rounding an endpoint can shift the centre by at most half the
    // height tolerance. Do not grant an independent full-height margin.
    bool scaled=error<.751 && min(abs(height-expected),abs(height-expected*.9375))<=1.501;
    // Icon and viewport scales can also diverge on the centre map.
    // Allow subpixel snapping and slight icon motion only at the HD
    // anchor. The low-end atlas also has a 15/18 cropped frame.
    bool centered=!side && error<min(4.,height*.25) && height>=expected*.75;
    bool lowCrop=!plain && abs(vMax-15./18.)<.00002;
    bool independent=(side?error<3.1 && vMax>.94:centered && (vMax>.94 || lowCrop))
                     && height<2.*expected;
    if(dx<=0. || !(scaled||independent))return false;
    float sx=abs(rows[0].x),sy=abs(rows[1].y);
    // An identity transform supplies clip coordinates, not an aspect ratio.
    if(sx>0. && sy>0. && (sx!=1. || sy!=1.)){
        float extent=dx*(1080.*sy/sx)+offset;
        float halfWidth=height*(17./18.);
        float edgeError=abs(extent-halfWidth/vMax);
        // A cropped V can still occupy the uncropped physical quad.
        // Keep the original corner tolerance. At the centre a single
        // edge includes the movement of the centre as well as rounding.
        bool fits=side?edgeError<=1.85:
            min(edgeError,abs(extent-halfWidth))<=min(4.,height*.25)+1.;
        return (scaled && abs(extent-radius*.96875)<=radius*.03125+.8) ||
               (independent && fits);
    }
    // A rounded icon can share a clip-space edge with a tiled control.
    // Rejecting either edge loses the entire icon. The pixel stage sees
    // the atlas and both endpoints and restores non-unit and mixed quads.
    return dx<=2.*height/1080.;
}

void main(float3 v:ATTR0,float2 uv:ATTR1,out float4 pos:SV_Position,
          out float4 plane:TEXCOORD0,out nointerpolation float4 box:TEXCOORD1,
          out float4 frame:TEXCOORD2){
    precise float4 p=v.y*rows[1];
    p=mad(rows[0],v.x,p);
    p=mad(rows[2],v.z,p);
    pos=(p+rows[3])*float4(1,-1,1,1);
    float2 screen=.5+.5*float2(pos.x,-pos.y)/max(pos.w,1.e-12);
    plane=float4(uv,screen);
    // Unmoved leading vertices supply the opposite endpoint for native
    // restoration when only one vertical edge qualifies for expansion.
    box=float4(screen,0,uv.y);
    frame=0;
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
            if(lo.w>.00002||any(lo.xy<0.)||any(hi.xy>1.))return;
            float2 mid=.5*(lo.xy+hi.xy);
            bool sideMap=mid.y<.43 && abs(mid.x-.5)>.18;
            // A single right edge still identifies the atlas. The two
            // cropped V endpoints belong to different U ranges.
            if(right && !sideMap && hi.w<.999 &&
               ((hi.z>.12)!=(hi.w>.94)))return;
            if(!match && !anchoredEdge(mid,height,hi.w,right,sideMap))return;
            if(match)sideMap=sideMap&&(mini||cornerIcon(mid,span.y));
            float leftX=sideMap&&lo.x>.5?2./3.:0.;
            float2 corner=float2(leftX+(right?(sideMap?1./3.:1.):0.),uv.y>.5?(sideMap?.44:1.):0.);
            pos.xy=(corner*2.-1.)*float2(1,-1)*pos.w;
            plane=float4(uv,corner);
            // -1/-2 preserve the original left/right path. -3/-4 ask the
            // sprite PS to measure width instead of trusting rounded height.
            float side=right?-2.:-1.;
            // The sign of the flat height carries the layout to the PS.
            box=float4(lo.x,mid.y,match?side:side-2.,sideMap?-span.y:span.y);
            // Raster interpolation multiplies these values by the moved
            // edge weight on mixed triangles. Unmoved vertices output zero.
            frame=float4(screen.x,span.y,hi.w,-1.);
            return;
        }
        if(countbits(corners)<3||!WaveActiveAllTrue(aligned)||any(span<.0005)||any(span>.10))return;
        float2 center=.5*(lo.xy+hi.xy);
        bool mini=center.y<.43 && abs(center.x-.5)>.18 &&
                  (span.y<.012 || cornerIcon(center,span.y));
        float2 boundsMin=0.,boundsMax=1.;
        if(mini){
            float x=center.x>.5?2./3.:0.;
            boundsMin=float2(x,0.);
            boundsMax=float2(x+1./3.,.44);
        }
        float2 corner=float2(right?boundsMax.x:boundsMin.x,uv.y>.5?boundsMax.y:boundsMin.y);
        pos.xy=(corner*2.-1.)*float2(1,-1)*pos.w;
        plane=float4(uv,corner);
        box=float4(center,span.x,mini?-span.y:span.y);
        frame=float4(lo.zw,hi.zw);
    }
}

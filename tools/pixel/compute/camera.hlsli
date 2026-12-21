// Intersect the view ray with the DS1 plane. HD terrain displaces the
// actor along the ray; a constant eye-to-actor height leaves that displacement
// in both logical axes (about 21 subtiles on the Fortress platform).
float2 cameraPlayer(float3 eye,float3 back){
 return (eye.xz-back.xz*(eye.y/back.y))*.5-.5;
}

// Conservative dispatch-uniform resource ownership for both possible camera planes.
// Not a scene decision. The original area, visit, and age checks remain authoritative.
bool mayUseFarmStorage(){
 float2 p=2.f*cameraPlayer(cam[12].xyz,cam[11].xyz);
 float h=cam[12].y+cam[10].y*.70710678f-cam[11].y*885.108f;
 float2 q=p+cam[11].xz*(h/cam[11].y);
 float2 mid=float2(50400.f,11880.f);
 return all(abs(p-mid)<420.f)||all(abs(q-mid)<420.f);
}
// Reject missing or unpopulated scene cameras before reading history.
// This decision is uniform per dispatch, independent of the light lists.
bool sceneCamera(){
 float3 back=cam[11].xyz;
 if(!(abs(back.y)>.025f && abs(back.y)<=1.001f && all(cam[1].zw>0.f)))return false;
 float2 player=cameraPlayer(cam[12].xyz,back);
 return all(player>=0.f)&&all(player<=65534.f);
}

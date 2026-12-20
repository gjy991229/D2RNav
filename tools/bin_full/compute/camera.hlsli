// Intersect the view ray with the DS1 plane. HD terrain displaces the
// actor along the ray; a constant eye-to-actor height leaves that displacement
// in both logical axes (about 21 subtiles on the Fortress platform).
float2 cameraPlayer(float3 eye,float3 back){
 return (eye.xz-back.xz*(eye.y/back.y))*.5-.5;
}

// Reject missing or unpopulated scene cameras before reading history.
// This decision is uniform per dispatch, independent of the light lists.
bool sceneCamera(){
 float3 back=cam[11].xyz;
 if(!(abs(back.y)>.025f && abs(back.y)<=1.001f && all(cam[1].zw>0.f)))return false;
 float2 player=cameraPlayer(cam[12].xyz,back);
 return all(player>=0.f)&&all(player<=65534.f);
}

#include <d3d11.h>
#include <d3dcompiler.h>
#include <dxgi1_2.h>
#include <wrl/client.h>
#include <DirectXPackedVector.h>
#include <fstream>
#include <vector>
#include <algorithm>
#include <cmath>
#include <iostream>
#include <string>
using namespace Microsoft::WRL;
using namespace DirectX::PackedVector;
using namespace std;
void ck(HRESULT hr){if(FAILED(hr)){cerr<<hex<<hr<<endl;exit(1);}}
vector<char> load(const string& path){
 ifstream f(path,ios::binary);if(!f)throw runtime_error(path);
 return {istreambuf_iterator<char>(f),{}};
}
int main(int argc,char** argv){
 ComPtr<IDXGIFactory1> factory;ck(CreateDXGIFactory1(IID_PPV_ARGS(&factory)));
 ComPtr<IDXGIAdapter1> ad;ck(factory->EnumAdapters1(atoi(argv[1]),&ad));
 ComPtr<ID3D11Device> d;ComPtr<ID3D11DeviceContext> c;
 ck(D3D11CreateDevice(ad.Get(),D3D_DRIVER_TYPE_UNKNOWN,0,0,nullptr,0,D3D11_SDK_VERSION,&d,nullptr,&c));
 UINT w=1920,h=1080;
 if(auto size=getenv("NAV_MAP_SIZE")){
  if(!getenv("NAV_UNITS")||getenv("MAP_ICON")||sscanf_s(size,"%ux%u",&w,&h)!=2||
     w<320||h<240||w>8192||h>8192)return 2;
 }
 D3D11_TEXTURE2D_DESC t{w,h,1,1,DXGI_FORMAT_R8G8B8A8_UNORM,{1,0},D3D11_USAGE_DEFAULT,D3D11_BIND_RENDER_TARGET|D3D11_BIND_SHADER_RESOURCE};
 ComPtr<ID3D11Texture2D> rt,ui,read;
 ck(d->CreateTexture2D(&t,nullptr,&rt));
 ck(d->CreateTexture2D(&t,nullptr,&ui));
 ComPtr<ID3D11RenderTargetView> rtv,ut;
 ck(d->CreateRenderTargetView(rt.Get(),nullptr,&rtv));
 ck(d->CreateRenderTargetView(ui.Get(),nullptr,&ut));
 float bg[]={.08,.08,.08,1};c->ClearRenderTargetView(ut.Get(),bg);
 if(auto mode=getenv("MAP_ICON")){
  int n=atoi(mode);
  int x=n==1?320:n==2?1600:960,y=n?180:540;
  int dx=n?4:8,dy=n?2:4;
  vector<UINT> image(w*h,0xff141414);
  for(int j=-dy-1;j<=dy;j++)for(int i=-dx-1;i<=dx;i++)
    image[(y+j)*w+x+i]=(i>=-dx&&i<dx&&j>=-dy&&j<dy)?0xffffdd00:0xff0099ff;
  c->UpdateSubresource(ui.Get(),0,nullptr,image.data(),w*4,0);
 }
 ComPtr<ID3D11ShaderResourceView> srv;ck(d->CreateShaderResourceView(ui.Get(),nullptr,&srv));
 for(int i=10;i<=12;i++)c->PSSetShaderResources(i,1,srv.GetAddressOf());
 auto hud=getenv("NAV_HUD");
 ComPtr<ID3D11Texture2D> canvas;ComPtr<ID3D11ShaderResourceView> plane;
 if(hud){
   auto bytes=load(hud);auto desc=t;
   memcpy(&desc.Width,bytes.data()+8,4);memcpy(&desc.Height,bytes.data()+12,4);
   D3D11_SUBRESOURCE_DATA source{bytes.data()+40,desc.Width*4,0};
   ck(d->CreateTexture2D(&desc,&source,&canvas));ck(d->CreateShaderResourceView(canvas.Get(),nullptr,&plane));
   c->PSSetShaderResources(10,1,plane.GetAddressOf());c->ClearRenderTargetView(rtv.Get(),bg);
 }
 t.Usage=D3D11_USAGE_STAGING;t.BindFlags=0;t.CPUAccessFlags=D3D11_CPU_ACCESS_READ;
 ck(d->CreateTexture2D(&t,nullptr,&read));
 auto data=load(argv[2]);auto a=(UINT*)data.data();
 vector<HALF> buf(8192*4);
 for(UINT k=0;k<3*data.size()/4;k++){
  UINT idx=(k/32%32)*256+(k/1024)*32+k%32;
  buf[idx*4+3]=XMConvertFloatToHalf(-float(1+((a[k/3]>>(11*(k%3)))&2047))/2048);
 }
 D3D11_TEXTURE3D_DESC vol{32,8,32,1,DXGI_FORMAT_R16G16B16A16_FLOAT,D3D11_USAGE_DEFAULT,D3D11_BIND_SHADER_RESOURCE};
 D3D11_SUBRESOURCE_DATA vd{buf.data(),256,2048};ComPtr<ID3D11Texture3D> tex;ck(d->CreateTexture3D(&vol,&vd,&tex));
 ComPtr<ID3D11ShaderResourceView> grid;ck(d->CreateShaderResourceView(tex.Get(),nullptr,&grid));
 c->PSSetShaderResources(48,1,grid.GetAddressOf());
 UINT env[356]={};env[49*4+2]=a[936]+atoi(argv[3]);
 D3D11_BUFFER_DESC bd{sizeof(env),D3D11_USAGE_DEFAULT,D3D11_BIND_CONSTANT_BUFFER};
 D3D11_SUBRESOURCE_DATA init{env};ComPtr<ID3D11Buffer> cb;ck(d->CreateBuffer(&bd,&init,&cb));
 c->PSSetConstantBuffers(10,1,cb.GetAddressOf());c->PSSetConstantBuffers(4,1,cb.GetAddressOf());
 D3D11_SAMPLER_DESC sm{};sm.AddressU=sm.AddressV=sm.AddressW=D3D11_TEXTURE_ADDRESS_CLAMP;sm.MaxLOD=10;sm.ComparisonFunc=D3D11_COMPARISON_ALWAYS;
 ComPtr<ID3D11SamplerState> sampler;ck(d->CreateSamplerState(&sm,&sampler));
 for(int i=0;i<3;i++)c->PSSetSamplers(i,1,sampler.GetAddressOf());
 const char* vs="void main(uint i:SV_VERTEXID,out float4 p:SV_POSITION,out float2 a:TEXCOORD0,out float2 b:TEXCOORD1){b=float2((i<<1)&2,i&2);a=b;p=float4(b*float2(2,-2)+float2(-1,1),0,1);}";
 if(hud)vs="void main(uint i:SV_VERTEXID,out float4 p:SV_POSITION,out float2 a:TEXCOORD0){float2 b=float2((i<<1)&2,i&2);a=(b-.5)*float2(1920./3072.,1)+.5;p=float4(b*float2(2,-2)+float2(-1,1),0,1);}";
 string icon;
 if(auto side=getenv("NAV_UNITS")){
  int n=atoi(side);
  D3D11_TEXTURE2D_DESC desc{};canvas->GetDesc(&desc);
  bool low=desc.Width==7968;
  // Bound the synthetic player triangle to its native atlas frame.
  D3D11_RASTERIZER_DESC raster{};
  raster.FillMode=D3D11_FILL_SOLID;raster.CullMode=D3D11_CULL_NONE;
  raster.ScissorEnable=TRUE;raster.DepthClipEnable=TRUE;
  ComPtr<ID3D11RasterizerState> state;ck(d->CreateRasterizerState(&raster,&state));
  c->RSSetState(state.Get());
  double x=n==1?w/6.:n==2?w*5./6.:w*.5,y=n?h/6.:h*.5;
  if(auto dx=getenv("NAV_OFFSET_X"))x+=atof(dx);
  if(auto dy=getenv("NAV_OFFSET_Y"))y+=atof(dy);
  bool hdPitch=getenv("NAV_HD_PITCH")!=nullptr;
  double pxPerUnit=(h/1080.)/((n?2.:1.)*(hdPitch?.9375:1.));
  double ux=(low?996:1990)*(low?.9375:.46875);
  double uy=desc.Height*(low?.9375:.46875);
  double rx=.5*ux*pxPerUnit,ry=.5*uy*pxPerUnit;
  if(getenv("NAV_SNAP")){
   double left=round(x-rx),top=round(y-ry);
   rx=(round(x+rx)-left)*.5;ry=(round(y+ry)-top)*.5;
   x=left+rx;y=top+ry;
  }
  D3D11_RECT rect{LONG(x-rx),LONG(y-ry),LONG(x+rx),LONG(y+ry)};
  c->RSSetScissorRects(1,&rect);
  icon="void main(uint i:SV_VERTEXID,out float4 p:SV_POSITION,out float2 a:TEXCOORD0){"
       "float2 b=float2((i<<1)&2,i&2);p=float4(b*float2(2,-2)+float2(-1,1),0,1);"
       "float2 px=(b*float2("+to_string(w)+","+to_string(h)+")-float2("+to_string(x)+","+to_string(y)+"))/"
       "float2("+to_string(2*rx/ux)+","+to_string(2*ry/uy)+");"
       "a=(px/"+(low?".9375+float2(497,332.5)":".46875+float2(994,665)")+")/float2("+to_string(desc.Width)+","+to_string(desc.Height)+");}";
  vs=icon.c_str();
 }
 ComPtr<ID3DBlob> v;ck(D3DCompile(vs,strlen(vs),nullptr,nullptr,nullptr,"main","vs_5_0",0,0,&v,nullptr));
 ComPtr<ID3D11VertexShader> shader;ck(d->CreateVertexShader(v->GetBufferPointer(),v->GetBufferSize(),nullptr,&shader));
 c->VSSetShader(shader.Get(),nullptr,0);c->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
 c->OMSetRenderTargets(1,rtv.GetAddressOf(),nullptr);
 D3D11_VIEWPORT viewport{0,0,float(w),float(h),0,1};c->RSSetViewports(1,&viewport);
 for(int i=4;i<argc;i++){
  auto blob=load(argv[i]);ComPtr<ID3D11PixelShader> ps;ck(d->CreatePixelShader(blob.data(),blob.size(),nullptr,&ps));
  c->PSSetShader(ps.Get(),nullptr,0);
  vector<double> times;
  for(int r=getenv("NAV_SINGLE_DRAW")?14:0;r<15;r++){
   ComPtr<ID3D11Query> q,x,y;
   D3D11_QUERY_DESC desc{D3D11_QUERY_TIMESTAMP_DISJOINT};
   ck(d->CreateQuery(&desc,&q));desc.Query=D3D11_QUERY_TIMESTAMP;ck(d->CreateQuery(&desc,&x));ck(d->CreateQuery(&desc,&y));
   c->Begin(q.Get());c->End(x.Get());c->Draw(3,0);c->End(y.Get());c->End(q.Get());
   auto fetch=[&](auto& query,auto& val){HRESULT hr;while((hr=c->GetData(query.Get(),&val,sizeof(val),0))==S_FALSE)Sleep(0);ck(hr);};
   UINT64 start,end;D3D11_QUERY_DATA_TIMESTAMP_DISJOINT clock;
   fetch(q,clock);fetch(x,start);fetch(y,end);
   if(r>=3&&!clock.Disjoint)times.push_back(1000.*(end-start)/clock.Frequency);
  }
  sort(times.begin(),times.end());
  c->CopyResource(read.Get(),rt.Get());D3D11_MAPPED_SUBRESOURCE m;ck(c->Map(read.Get(),0,D3D11_MAP_READ,0,&m));
  ofstream f(string(argv[i])+".rgba",ios::binary);
  UINT count=0;
  for(UINT y=0;y<h;y++){
   auto row=(char*)m.pData+y*m.RowPitch;
   f.write(row,w*4);
   for(UINT j=0;j<w;j++)count+=((UINT*)row)[j]!=0xff141414;
  }
  c->Unmap(read.Get(),0);
  cout<<argv[1]<<" "<<argv[i]<<" "<<count<<" "<<times.at(times.size()/2)<<endl;
 }
}

import statistics
import struct
import sys

from .build import out, root, sp, write

sys.path.insert(0, str(root / "tools"))
import nav_gpu as gpu


def harness():
    src = (
        (root / "tools/nav_replay.cpp")
        .read_text()
        .replace("../scripts/", (root / "scripts").as_posix() + "/")
    )

    def section(a, b, s):
        nonlocal src
        i = src.index(a)
        j = src.index(b, i)
        src = src[:i] + s + src[j:]

    section(
        "    // 4 x 4",
        "    auto upload",
        r"""
    constexpr UINT bytes=65536, maxLights=2304;
    Resource grids[4];
    D3D12_HEAP_PROPERTIES hp{D3D12_HEAP_TYPE_DEFAULT};
    D3D12_RESOURCE_DESC td{};
    td.Dimension=D3D12_RESOURCE_DIMENSION_TEXTURE3D;
    td.Width=32;td.Height=8;td.DepthOrArraySize=32;td.MipLevels=td.SampleDesc.Count=1;
    td.Format=DXGI_FORMAT_R16G16B16A16_FLOAT;td.Flags=D3D12_RESOURCE_FLAG_ALLOW_UNORDERED_ACCESS;
    for(auto& r:grids)check(dev->CreateCommittedResource(&hp,D3D12_HEAP_FLAG_NONE,&td,uav,nullptr,IID_PPV_ARGS(&r)));
    D3D12_TEXTURE_COPY_LOCATION tex{grids[3].Get(),D3D12_TEXTURE_COPY_TYPE_SUBRESOURCE_INDEX};
    D3D12_TEXTURE_COPY_LOCATION buf{nullptr,D3D12_TEXTURE_COPY_TYPE_PLACED_FOOTPRINT};
    dev->GetCopyableFootprints(&td,0,1,0,&buf.PlacedFootprint,nullptr,nullptr,nullptr);
    D3D12_QUERY_HEAP_DESC qh{D3D12_QUERY_HEAP_TYPE_TIMESTAMP,2};
    ComPtr<ID3D12QueryHeap> query;
    check(dev->CreateQueryHeap(&qh,IID_PPV_ARGS(&query)));
    UINT64 freq;check(queue->GetTimestampFrequency(&freq));
""",
    )
    src = (
        src.replace("bytes + 1024", "bytes + 3072")
        .replace("4112", "65552")
        .replace("UAV,6", "UAV,9")
    )
    section(
        "    D3D12_UNORDERED_ACCESS_VIEW_DESC",
        "    auto transition",
        r"""
    for(int i=0;i<4;i++)dev->CreateUnorderedAccessView(grids[i].Get(),nullptr,nullptr,cpu(i));
    D3D12_SHADER_RESOURCE_VIEW_DESC sd{};
    sd.ViewDimension=D3D12_SRV_DIMENSION_BUFFER;
    sd.Shader4ComponentMapping=D3D12_DEFAULT_SHADER_4_COMPONENT_MAPPING;
    sd.Format=DXGI_FORMAT_R32G32B32A32_FLOAT;
    auto cbv=[&](int i,int offset,UINT n){
      D3D12_CONSTANT_BUFFER_VIEW_DESC cb{upload->GetGPUVirtualAddress()+bytes+offset,n};
      dev->CreateConstantBufferView(&cb,cpu(i));
    };
    cbv(5,1024,256);cbv(6,0,768);cbv(7,1280,1536);cbv(8,768,256);
    auto grid=(UINT*)(mapped+bytes+1024);
    grid[4]=32;grid[5]=8;grid[6]=32;
    auto env=(UINT*)(mapped+bytes+1280);
""",
    )
    src = src.replace("cpu(3)", "cpu(4)").replace(
        "layout[9] = size;",
        'layout[9] = size;env[49*4+2]=frame*(std::getenv("NAV_GAP")?271:1);grid[0]=size*3+4;',
    )
    # A three-row back list carries the radius in row 0 instead of row 1.
    src = src.replace(
        "std::fill_n(light+size*3,4,Vec{});",
        """
        std::fill_n(light+size*3,4,Vec{});
        if(std::getenv("GRID_TAIL")){
          UINT count=std::getenv("NAV_ALL_TAIL")?size:3;
          layout[9]=size-count;
          grid[0]=(size-count)*3+4;grid[1]=count;
          auto from=light+(size-count)*3;
          memmove(from+4,from,3*count*sizeof(Vec));std::fill_n(from,4,Vec{});
          for(UINT i=0;i<count;i++){
            auto r=from+4+i*3;
            r[0][3]=r[1][3];r[1][3]=0;
          }
        }""",
    )
    section(
        "        cmd->CopyBufferRegion(counts",
        "        ID3D12DescriptorHeap",
        r"""
        if(!reset && std::getenv("NAV_DAMAGE")){
          // Drop just the first five state words at k=2688, leaving the replica.
          transition(grids[3],uav,dest);buf.pResource=upload.Get();
          D3D12_BOX box{0,0,0,15,1,1};
          cmd->CopyTextureRegion(&tex,0,2,20,&buf,&box);transition(grids[3],dest,uav);
        }
        if(reset){
          transition(grids[3],uav,dest);buf.pResource=upload.Get();
          cmd->CopyTextureRegion(&tex,0,0,0,&buf,nullptr);transition(grids[3],dest,uav);
        }
""",
    )
    section(
        "        cmd->Dispatch",
        "        check(cmd->Close",
        r"""
        cmd->EndQuery(query.Get(),D3D12_QUERY_TYPE_TIMESTAMP,0);
        cmd->Dispatch(4,8,4);
        cmd->EndQuery(query.Get(),D3D12_QUERY_TYPE_TIMESTAMP,1);
        cmd->ResolveQueryData(query.Get(),D3D12_QUERY_TYPE_TIMESTAMP,0,2,output.Get(),65536);
        transition(grids[3],uav,src);buf.pResource=output.Get();
        cmd->CopyTextureRegion(&buf,0,0,0,&tex,nullptr);
        transition(grids[3],src,uav);
""",
    )
    src = src.replace(
        "std::cout.write(data,65552);",
        r"""
        UINT packet[1185]={};
        for(UINT k=0;k<1185*3;k++){
          UINT idx=(k/32%32)*256+(k/1024)*32+k%32;
          UINT h=((unsigned short*)data)[idx*4+3];
          UINT exp=(h>>10)&31;
          UINT val=exp==15?2048:0;
          if(exp>=4&&exp<=14)val=(1024+(h&1023))>>(14-exp);
          packet[k/3]|=((val-1)&2047)<<(11*(k%3));
        }
        auto stamp=(UINT64*)(data+65536);
        double ms=1000.*(stamp[1]-stamp[0])/freq;
        std::cout.write((char*)packet,sizeof packet);
        std::cout.write((char*)&ms,8);
""",
    )
    write("nav_replay.cpp", src)
    gpu.HERE = out
    try:
        gpu._compile(out)
    finally:
        gpu.HERE = root / "tools"


def run(card, name="grid", extra=0, tail=False, gap=False, damage=False):
    cases = list(gpu._cases())
    data = bytearray()
    for index, (_, _, _, raw) in enumerate(cases):
        reset, n, x, z, _y = struct.unpack_from("<II3f", raw)
        data += (
            struct.pack("<II", reset, n + extra + 1 + 2 * (extra == 1))
            + raw[8:]
            + struct.pack("<3f", x, z, 47.625)
        )
        data += b"".join(
            struct.pack("<3f", x + i % 17 - 8, z + i // 17 - 6, 1.751953125)
            for i in range(extra)
        )
        if extra == 1:
            for radius in (323.625 + index % 64, 387.625 + index % 128):
                data += struct.pack("<3f", x - 8, z - 6, radius)
    code = (out / (name + ".dxil")).read_bytes()
    payload = (
        struct.pack("<5QI", 240, 256, 0, 0, 0x140C, len(code))
        + code
        + struct.pack("<I", len(cases))
        + data
    )
    import os

    env = os.environ.copy()
    if gap:
        env["NAV_GAP"] = "1"
    if damage:
        env["NAV_DAMAGE"] = "1"
    if tail:
        env["GRID_TAIL"] = "1"
        if tail == "all":
            env["NAV_ALL_TAIL"] = "1"
    raw = sp.check_output(
        [out / "nav_replay.exe", "--replay", str(card)],
        input=payload,
        timeout=240,
        env=env,
    )
    if tail:
        name += "-alltail" if tail == "all" else "-tail"
    if gap:
        name += "-gap"
    if damage:
        name += "-damage"
    (out / f"{name}-{card}-{extra}.bin").write_bytes(raw)
    frames = list(struct.iter_unpack("<1185Id", raw))
    assert len(frames) == len(cases)
    errors = []
    for i, (r, (seed, level, exp, _)) in enumerate(zip(frames, cases)):
        try:
            gpu._validate((0,) * 220 + r[896:936], seed, level, exp, False)
            assert (
                r[111] == 0x4D570402
                and r[87] == i * (271 if gap else 1)
                and r[936] == i * (271 if gap else 1)
                and r[0] + r[1] == extra
            ), (r[111], r[87])
            if extra == 1:
                want = 8192 | (i % 64) | ((i % 128) << 6)
                assert r[1] == 1 and r[48] & 16383 == want and (r[112] >> 30) == 3, (
                    r[1],
                    r[48] & 16383,
                    want,
                    r[112] >> 30,
                )
        except (ValueError, AssertionError) as e:
            errors.append((i, str(e)))
    print(
        card,
        name,
        extra,
        len(frames),
        "errors",
        len(errors),
        errors[:2],
        "monster",
        frames[-1][:4],
        "median ms",
        statistics.median(r[-1] for r in frames[6:]),
        flush=True,
    )
    return errors


if __name__ == "__main__":
    harness()
    for card in range(2):
        for name in ("direct", "cached"):
            for n in (0, 1, 200, 512):
                if run(card, name, n):
                    raise RuntimeError("replay failed")

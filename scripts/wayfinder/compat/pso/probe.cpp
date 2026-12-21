// Offline only. Input consists of validated shader blobs and the D2R SHAD binding masks.
// No game process, resource upload, dispatch, graphics draw, or explicit PSO cache.
#define NOMINMAX
#include <windows.h>
#include <d3d12.h>
#include <dxgi1_4.h>
#include <wrl/client.h>
#include <fcntl.h>
#include <io.h>
#include <algorithm>
#include <array>
#include <bit>
#include <chrono>
#include <iomanip>
#include <iostream>
#include <stdexcept>
#include <vector>
#include <cstring>
#include <sstream>

using Microsoft::WRL::ComPtr;
using Clock = std::chrono::steady_clock;

void check(HRESULT hr) {
    if (FAILED(hr)) {
        std::ostringstream message;
        message << "HRESULT 0x" << std::hex << unsigned(hr);
        throw std::runtime_error(message.str());
    }
}

void read(void* dest, unsigned bytes) {
    if (!std::cin.read(static_cast<char*>(dest), bytes))
        throw std::runtime_error("truncated probe input");
}

UINT number() {
    UINT value;
    read(&value, 4);
    return value;
}

struct Shader {
    std::array<UINT, 10> binding;
    std::vector<unsigned char> code;
    Shader() {
        read(binding.data(), sizeof(binding));
        const UINT length = number();
        if (length < 32 || length > (1u << 26)) throw std::runtime_error("bad shader length");
        code.resize(length);
        read(code.data(), length);
    }
    D3D12_SHADER_BYTECODE view() const { return {code.data(), code.size()}; }

    UINT word(size_t offset) const {
        if (offset + 4 > code.size()) throw std::runtime_error("truncated signature");
        UINT out;
        memcpy(&out, code.data() + offset, 4);
        return out;
    }
    template<typename F> void signature(const char* tag, F process) const {
        for (size_t i = 0; i < word(28); ++i) {
            size_t chunk = word(32 + 4 * i);
            if (chunk + 8 > code.size()) throw std::runtime_error("invalid chunk");
            // ISG1/OSG1 add a stream index before and min precision after each record.
            if (memcmp(code.data() + chunk, tag, 3)) continue;
            const bool extended = code[chunk + 3] == '1';
            if (!extended && code[chunk + 3] != tag[3]) continue;
            const size_t stride = extended ? 32 : 24;
            size_t start = chunk + 8, end = start + word(chunk + 4);
            if (end > code.size() || start + 8 > end || word(start) > (end - start - 8) / stride)
                throw std::runtime_error("invalid signature");
            for (size_t j = 0; j < word(start); ++j) {
                size_t pos = start + 8 + j * stride + (extended ? 4 : 0), name = start + word(pos);
                if (name >= end || !memchr(code.data() + name, 0, end - name))
                    throw std::runtime_error("invalid semantic");
                process(reinterpret_cast<const char*>(code.data() + name), word(pos + 4),
                        word(pos + 8), word(pos + 12), std::bit_width(word(pos + 20) & 15));
            }
            return;
        }
        throw std::runtime_error("missing shader input or output signature");
    }
};

struct Device {
    ComPtr<ID3D12Device> device;
    explicit Device(IDXGIAdapter1* adapter) {
        check(D3D12CreateDevice(adapter, D3D_FEATURE_LEVEL_11_0, IID_PPV_ARGS(&device)));
    }
    void describe(IDXGIAdapter1* adapter, UINT index, const DXGI_ADAPTER_DESC1& desc) {
        LARGE_INTEGER ver{};
        HRESULT version = adapter->CheckInterfaceSupport(__uuidof(IDXGIDevice), &ver);
        char name[512]{};
        WideCharToMultiByte(CP_UTF8, 0, desc.Description, -1, name, sizeof(name), nullptr, nullptr);
        D3D12_FEATURE_DATA_D3D12_OPTIONS basic{};
        D3D12_FEATURE_DATA_D3D12_OPTIONS1 extended{};
        check(device->CheckFeatureSupport(D3D12_FEATURE_D3D12_OPTIONS, &basic, sizeof(basic)));
        HRESULT ext = device->CheckFeatureSupport(D3D12_FEATURE_D3D12_OPTIONS1, &extended, sizeof(extended));
        D3D12_FEATURE_DATA_SHADER_MODEL model{};
        for (UINT m = 0x68; m >= 0x60; --m) {
            model.HighestShaderModel = D3D_SHADER_MODEL(m);
            if (SUCCEEDED(device->CheckFeatureSupport(D3D12_FEATURE_SHADER_MODEL, &model, sizeof(model)))) break;
            model.HighestShaderModel = D3D_SHADER_MODEL(0);
        }
        std::cout << index << '\t' << name << '\t' << desc.VendorId << '\t' << desc.DeviceId << '\t';
        if (SUCCEEDED(version)) {
            std::cout << HIWORD(ver.HighPart) << '.' << LOWORD(ver.HighPart) << '.'
                      << HIWORD(ver.LowPart) << '.' << LOWORD(ver.LowPart);
        } else std::cout << "unknown";
        std::cout << '\t' << basic.DoublePrecisionFloatShaderOps << '\t'
                  << (SUCCEEDED(ext) ? int(extended.Int64ShaderOps) : -1) << '\t'
                  << std::hex << UINT(model.HighestShaderModel) << std::dec << '\n';
    }

    ComPtr<ID3D12RootSignature> root(const Shader& first, const Shader* ps = nullptr) {
        std::vector<std::vector<D3D12_DESCRIPTOR_RANGE>> tables;
        std::vector<D3D12_ROOT_PARAMETER> params;
        for (const Shader* stage : {&first, ps}) {
            if (!stage) continue;
            for (bool samplers : {false, true}) {
                std::vector<D3D12_DESCRIPTOR_RANGE> ranges;
                // SHAD header words at +44, +52, +68 and +76 are bitsets.
                auto add = [&](UINT base, UINT count, D3D12_DESCRIPTOR_RANGE_TYPE type) {
                    auto bit = [&](UINT i) { return (stage->binding[base + i/32] >> (i%32)) & 1; };
                    for (UINT i = 0; i < count; ) {
                        if (!bit(i)) { ++i; continue; }
                        UINT start = i;
                        while (i < count && bit(i)) ++i;
                        ranges.push_back({type, i-start, start, 0, D3D12_DESCRIPTOR_RANGE_OFFSET_APPEND});
                    }
                };
                if (samplers) add(6, 64, D3D12_DESCRIPTOR_RANGE_TYPE_SAMPLER);
                else {
                    add(0, 64, D3D12_DESCRIPTOR_RANGE_TYPE_UAV);
                    add(2, 128, D3D12_DESCRIPTOR_RANGE_TYPE_SRV);
                    add(8, 64, D3D12_DESCRIPTOR_RANGE_TYPE_CBV);
                }
                if (ranges.empty()) continue;
                tables.push_back(std::move(ranges));
                D3D12_ROOT_PARAMETER param{};
                param.ParameterType = D3D12_ROOT_PARAMETER_TYPE_DESCRIPTOR_TABLE;
                param.ShaderVisibility = !ps ? D3D12_SHADER_VISIBILITY_ALL :
                    stage == ps ? D3D12_SHADER_VISIBILITY_PIXEL : D3D12_SHADER_VISIBILITY_VERTEX;
                param.DescriptorTable = {UINT(tables.back().size()), tables.back().data()};
                params.push_back(param);
            }
        }
        D3D12_ROOT_SIGNATURE_DESC desc{UINT(params.size()), params.data(), 0, nullptr,
            ps ? D3D12_ROOT_SIGNATURE_FLAG_ALLOW_INPUT_ASSEMBLER_INPUT_LAYOUT : D3D12_ROOT_SIGNATURE_FLAG_NONE};
        ComPtr<ID3DBlob> blob, error;
        check(D3D12SerializeRootSignature(&desc, D3D_ROOT_SIGNATURE_VERSION_1, &blob, &error));
        ComPtr<ID3D12RootSignature> result;
        check(device->CreateRootSignature(0, blob->GetBufferPointer(), blob->GetBufferSize(), IID_PPV_ARGS(&result)));
        return result;
    }

    template<typename F> void measure(F create) {
        ComPtr<ID3D12PipelineState> state;
        auto start = Clock::now();
        HRESULT hr = create(state);
        double ms = std::chrono::duration<double, std::milli>(Clock::now() - start).count();
        std::cout << "0x" << std::hex << std::setw(8) << std::setfill('0') << unsigned(hr)
                  << std::dec << '\t' << std::fixed << std::setprecision(5) << ms << '\n';
    }
    void compute(const Shader& shader, UINT repeats) {
        auto sig = root(shader);
        D3D12_COMPUTE_PIPELINE_STATE_DESC desc{};
        desc.pRootSignature = sig.Get();
        desc.CS = shader.view();
        for (UINT i = 0; i < repeats; ++i)
            measure([&](auto& s) { return device->CreateComputePipelineState(&desc, IID_PPV_ARGS(&s)); });
    }

    void graphics(const Shader& vs, const Shader& ps) {
        auto sig = root(vs, &ps);
        D3D12_GRAPHICS_PIPELINE_STATE_DESC p{};
        p.pRootSignature = sig.Get();
        p.VS = vs.view();
        p.PS = ps.view();
        p.SampleDesc.Count = 1;
        p.SampleMask = UINT_MAX;
        p.PrimitiveTopologyType = D3D12_PRIMITIVE_TOPOLOGY_TYPE_TRIANGLE;
        p.RasterizerState.FillMode = D3D12_FILL_MODE_SOLID;
        p.RasterizerState.CullMode = D3D12_CULL_MODE_NONE;
        p.RasterizerState.DepthClipEnable = TRUE;
        auto& blend = p.BlendState.RenderTarget[0];
        blend.SrcBlend = blend.SrcBlendAlpha = D3D12_BLEND_ONE;
        blend.DestBlend = blend.DestBlendAlpha = D3D12_BLEND_ZERO;
        blend.BlendOp = blend.BlendOpAlpha = D3D12_BLEND_OP_ADD;
        blend.LogicOp = D3D12_LOGIC_OP_NOOP;
        blend.RenderTargetWriteMask = D3D12_COLOR_WRITE_ENABLE_ALL;
        p.DepthStencilState.DepthFunc = D3D12_COMPARISON_FUNC_ALWAYS;
        std::vector<D3D12_INPUT_ELEMENT_DESC> input;
        vs.signature("ISGN", [&](auto name, UINT index, UINT sys, UINT type, UINT width) {
            if (sys) return;
            constexpr DXGI_FORMAT formats[4][3] = {
                {DXGI_FORMAT_R32_UINT,DXGI_FORMAT_R32_SINT,DXGI_FORMAT_R32_FLOAT},
                {DXGI_FORMAT_R32G32_UINT,DXGI_FORMAT_R32G32_SINT,DXGI_FORMAT_R32G32_FLOAT},
                {DXGI_FORMAT_R32G32B32_UINT,DXGI_FORMAT_R32G32B32_SINT,DXGI_FORMAT_R32G32B32_FLOAT},
                {DXGI_FORMAT_R32G32B32A32_UINT,DXGI_FORMAT_R32G32B32A32_SINT,DXGI_FORMAT_R32G32B32A32_FLOAT}
            };
            if (width < 1 || width > 4 || type < 1 || type > 3) throw std::runtime_error("invalid VS input");
            input.push_back({name, index, formats[width-1][type-1], 0,
                             D3D12_APPEND_ALIGNED_ELEMENT, D3D12_INPUT_CLASSIFICATION_PER_VERTEX_DATA, 0});
        });
        p.InputLayout = {input.data(), UINT(input.size())};
        ps.signature("OSGN", [&](auto name, UINT index, UINT, UINT type, UINT) {
            if (!_stricmp(name, "SV_Target")) {
                if (index >= 8) throw std::runtime_error("invalid PS target");
                p.NumRenderTargets = std::max(p.NumRenderTargets, index+1);
                p.RTVFormats[index] = type == 1 ? DXGI_FORMAT_R32G32B32A32_UINT :
                    type == 2 ? DXGI_FORMAT_R32G32B32A32_SINT : DXGI_FORMAT_R16G16B16A16_FLOAT;
            } else if (!_strnicmp(name,"SV_Depth",8)) p.DSVFormat = DXGI_FORMAT_D32_FLOAT;
        });
        measure([&](auto& s) { return device->CreateGraphicsPipelineState(&p, IID_PPV_ARGS(&s)); });
    }
};

int main(int argc, char** argv) try {
    ComPtr<IDXGIFactory4> factory;
    check(CreateDXGIFactory1(IID_PPV_ARGS(&factory)));
    for (UINT index = 0; ; ++index) {
        ComPtr<IDXGIAdapter1> adapter;
        auto result = factory->EnumAdapters1(index, &adapter);
        if (result == DXGI_ERROR_NOT_FOUND) break;
        check(result);
        DXGI_ADAPTER_DESC1 desc{};
        check(adapter->GetDesc1(&desc));
        if (desc.Flags & DXGI_ADAPTER_FLAG_SOFTWARE) continue;
        if (argc == 1) {
            Device(adapter.Get()).describe(adapter.Get(), index, desc);
        } else if (index == std::stoul(argv[1])) {
            Device device(adapter.Get());
            _setmode(_fileno(stdin), _O_BINARY);
            const UINT count = number();
            for (UINT i = 0; i < count; ++i) {
                const UINT repeat = number();
                Shader first;
                if (repeat) device.compute(first, repeat);
                else device.graphics(first, Shader{});
                std::cout.flush();
            }
            return 0;
        }
    }
    return argc == 1 ? 0 : 2;
} catch (const std::exception& e) {
    std::cerr << e.what() << '\n';
    return 1;
}

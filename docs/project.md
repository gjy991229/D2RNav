# D2RNav 3.1.0 构建与验证

[玩家安装](../README.md) · [编辑器](../developer/README.md) · [整合构建依赖](../tools/grid/README.md)

正式版本号读取仓库根目录 VERSION。四个模式和三个语言的定义位于 tools/display/navwatch.py。Windows 构建环境需具备整合构建依赖及相应字体。

```powershell
python -m tools.grid
python -m tools.grid.bundle
python tools/display/build_exe.py
python -m tools.grid.release
python -m tools.grid.check_builder
python -m tools.grid.check_hud
```

构建脚本将 ZIP、编辑器、manifest.json 和 SHA256SUMS 写入 artifacts/release-3.1.0。每包解压后校验整个目录。独立 EXE 从临时路径逐一核对三种语言的 Map 包，另校验其余模式的默认配置、默认全屏基准及四种随机自定义配置，随机种子与哈希保存在 artifacts/grid/studio/validation.json。

核对后将当前版本的十二包、清单和仅含 ZIP 的校验值放入 packages，编辑器与其校验值放入 developer。发布目录内的 SHA256SUMS 同时覆盖编辑器和十二个 ZIP。各 ZIP 仅含 D2RNav 目录，游戏启动参数固定为 `-mod D2RNav -txt`。旧版 tools/release.py 用于历史构建。

## 历史记录 · 2.1.0 成品的目标、文字与小站

详见[自定义导航](../config/README.md)。默认全量构建和正式包使用[基础目标表](../config/targets.json)和[国服松岗](../config/locales/sgCN.json)。[生成器](../scripts/wayfinder/core/navigation.py)保留同名入口和空槽。固定坐标生成逐区域分支，随机目标按 ID 匹配槽位。自定义构建通过 `--targets` 选择可见目标，字 229 的低字节继续存位置余量，第二字节保存隐藏槽掩码。物理出口仍参与过门检测。通过 `--locale` 局部替换标签时，三套绘制着色器按同一份译名生成字形。

远距离小站由地图种子、房间预设和区域布局推算。冰冷之原只标记鲜血荒地入口相邻的内侧房间，置近似位。同幕小站信号落在当前区域范围内时，用实测坐标修正，普通缓存命中保留结果。[库拉斯特商场](waypoints.png)与库拉斯特上层可同时显示七个目标。

合并小站美化 MOD 时，请保留小站 JSON 中的 `wayfinder_act` 组件。直接用同名文件覆盖会影响跨幕识别。

下方连续场景回放的 `--full` 模式分别检查无站点信号的入场预测、带站点信号的落点与随后失去信号的短距离行走。80 个种子中，38 站按精确坐标校验，冰冷之原按房间和近似位校验。带信号时全部 39 站均按精确坐标校验。

AMD3 的 [QR 系数生成](../scripts/wayfinder/core/generate_tables.py) 保留八个朝向共 3,507 行数据。取种时 128 个线程分段复制本次所需的行，再同步读取，缓存命中时不加载。历史 AMD3 通过的 RX 6600 XT 测试仅适用于当时的测试包。

### 2.1.0 成品的本地验证结果

| 检查 | 结果 |
| --- | --- |
| 配置、三包和重复构建 | 4 项配置测试通过，三个 ZIP 各 129 个文件，重复构建 SHA-256 一致 |
| RTX 3070 与 UHD 770 | 每卡 8 条 D3D12 管线通过，每套计算内核分别通过 450 帧导航回放 |
| RTX 3070 连续路线 | Edge 和面板内核各 221,197 帧，零错误，公开目标和定位字段一致。扣除新增小站后，原目标编号、槽位、世界坐标和近似标记与 2.0.4 一致 |
| 80 张种子地图 × 39 站 | 3,040 个未见小站信号的预测精确到子格，冰冷之原 80 个均命中正确房间。收到信号后 3,120 个均匹配参考坐标 |
| 七目标绘制 | 库拉斯特商场和库拉斯特上层共 160 帧，三模式均显示全部目标。Edge 缓存与直接绘制对照中，1 帧的 5 个标签切角像素有超过 1/255 的通道差异 |
| AMD3 专项输入 | 两张本机显卡、两套内核各 804 帧，逐帧核对种子、幕、区域、状态及网格缓存签名，均与参考一致。gfx1032 离线编译保留完整的 56,112 字节 QR 数据，两套内核均未再出现原可疑跳转 |

三语九包的显示着色器均通过 RTX 3070、UHD 770 的 D3D12 管线创建检查。三套译名各 160 项，按字形实际宽度布局。边缘版的长名称在原有标记范围内分两行显示，英文优先按单词分行。640 × 480 下部分长名称的留白较小。

这些测试使用离线地图、模拟灯光及实际安装包中的着色器。2.1.0 尚未在游戏内或 Radeon 实卡上复测。

### 固定区域检查

[固定房间](../scripts/wayfinder/core/map/world.hlsli)按区域直接生成目标。保留间接抽取子房间随机数的 125 至 127 区规则，以及第 74 区抽取前的 62 步推进。塔拉夏古墓入口坐标仍共用 [tombDoor](../scripts/wayfinder/core/map/targets.hlsli)。

`python -B tools/test.py all --built --gpu` 临时编译 [D3D12 回放器](../tools/nav_replay.cpp)，读取候选包的真实 SHAD 绑定。[样本](../tools/nav_replay_cases.json)含两组营地地砖、已知目标以及按路径排列的区域和世界坐标。仅在小站起点提供幕号，步行和进门阶段保留分箱。每套计算内核执行 450 帧，包括 24 个固定区、遗忘之塔、塔窖一层以及 35、52、74 区双向切换。逐帧检查种子、幕号、区域和状态，有目标参考值的帧额外核对范围、槽位、坐标和边缘布局。全小站组合与五幕全域检查另见下方连续场景回放。

## 历史记录 · 2.x 修改入口与回归检查

三种模式均用 `NAV_DIRECT` 构建。Head 与 Feet 共用面板计算内核，Edge 还定义 `NAV_EDGE_CACHE`。种子、地图与 Edge 布局依次复用同一组共享存储，改动表长时应核对 [取种表生成器](../scripts/wayfinder/core/generate_tables.py)、[地图表](../scripts/wayfinder/core/map/banks.hlsli)及[边缘排布](../scripts/wayfinder/render/edge/layout.hlsli)的占用范围。即使地图命中缓存，发布位置后仍需更新 Edge 布局。

Edge 的标签增强仅在 [drawing.hlsli](../scripts/wayfinder/render/drawing.hlsli) 的 `NAV_STYLE == NAV_EDGE` 分支生效。修改这里时应确认 Head、Feet 的 Resolve 字节与上版一致，且 Edge 的直接绘制和缓存绘制使用同一套标签参数。

| 内容 | 维护位置 |
| --- | --- |
| 区域、种子、目标、角色定位 | [core](../scripts/wayfinder/core) 与 [计算编译](../tools/nav_compute.py) |
| 三种模式共享绘制与文字 | [Resolve](../scripts/wayfinder/render/resolve.hlsl)、[标签](../config/locales/sgCN.json)、[边缘断行](../tools/nav_edge_text.py)、[图形编译](../tools/nav_graphics.py) |
| Head、Feet | [共用面板](../scripts/wayfinder/render/panel.hlsli)，Feet 通过 NAV_PANEL_FEET 将面板下移四分之一视口 |
| Edge | [边缘布局](../scripts/wayfinder/render/edge)，由计算阶段预排标记，透明合成时读取布局，缓存无效时直接绘制 |
| 公共资源 | [common.zip](../scripts/wayfinder/assets/common.zip) 保存三包一致的 126 项资源，根目录为 data/。调整资源时统一更新此文件 |

### 连续场景回放

2.0.3 的 [现场信号](../scripts/wayfinder/core/seed/scan.hlsli) 独立于取种锚点。12 个小站物件定义和两份城镇预设提供五幕信号。先筛选角色附近的证据，再检查缓存。[区域连接](../scripts/wayfinder/core/map/sites.hlsli) 记录可通行关系，含法师峡谷七墓、红门和多入口。目标槽中的首领、宝箱等标签不能作为区域编号。

[定位与发布](../scripts/wayfinder/core/locate.hlsli) 每次只解析一个幕。位移触发重新定位，不能直接换幕。证据冲突、候选越界或无法解释的跳转发布 `WF_SEEDED`，清空公开目标，私有字 226 的两个空余字节保留出发区域与同幕回城前的区域编号。字 230 校验种子、幕、上一位置及字 226。只有通过校验的场景才能更新主记录、布局校准及三个备用分箱。主记录丢失时从相符的副本恢复种子，重新等待现场确认。

使用 VS 2022 x64 开发者 PowerShell 在仓库根目录执行。除构建缓存外还需要 `PMNav4/ref.json`、`PMPure/gold.json`、`PMWorld/all.json`、`WayfinderHD13/{town,holdout}.json`、`WayfinderW3/{stations,bindings}.json`。每个测试进程独占输出目录。

```powershell
New-Item -ItemType Directory -Force artifacts/routes
cl.exe /utf-8 /nologo /std:c++20 /O2 /EHsc scripts/wayfinder/core/tests/routes.cpp /Fo:artifacts/routes/routes.obj /Fe:artifacts/routes/routes.exe /link d3d12.lib dxgi.lib
python -B tools/test_routes.py --folder artifacts/build/all --full
```

[回放](../tools/test_routes.py) 默认读取本地正式包，分别执行面板与边缘计算着色器，比较公开结果及定位缓存。省略 `--full` 运行短序列。完整集使用 80 个种子遍历 39 站间全部有向组合，另用 128 个种子按通行关系遍历 136 区。门口专项测试仅给来源帧注入幕号，对照组使用地图样本中的站点位置。输入为模拟相机和灯光，记录每次调度后的分箱。不能据此推断游戏内灯光加载时间和实际帧率。

2.0.0 按 [迁移基线](../scripts/wayfinder/assets/baseline.json) 核对 MU6、PU3、PU4。每包 122 个文件，除模组名及路径外，121 个数据文件逐字节保持不变。后续修改功能先更新 VERSION，保留迁移基线供追溯。所有版本均检查公共资源、Head 与 Feet 共用计算着色器、Edge 独立计算着色器和三套不同的绘制着色器。

[verify.py](../tools/verify.py) 还会回放 136 个历史区域样本，检查目标和协议。2.0.0 在 RTX 3070 和 UHD 770 上核对了 4,968 组新旧绘制结果，1080p 使用已记录的分箱，720p 使用合成分箱。像素差异为零。这些离线结果不覆盖游戏时序、真实 UI 遮挡或所有地图种子。旧粒子和地图方案见 [v1.0.0](https://github.com/gjy991229/D2RNav/tree/v1.0.0)。

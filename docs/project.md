# D2RNav 4.3.0 · 构建与验证

[安装](../README.md) · [自定义工具](../developer/README.md) · [中文 Full 基线](../tools/bin_full/README.md) · [历史 Grid 回放](../tools/grid/README.md)

根目录 VERSION 决定包名和编辑器显示的版本号。生成 12 个本地 ZIP 和 Windows 编辑器不会创建标签、上传文件或安装模组。目标为 D2R 3.4.95039 高清模式。普通、噩梦和地狱共用一套推算，低难度的实机取种仍待验证。

## 本地复建

在 Windows x64 的仓库根目录执行。需要 Windows SDK 10.0.26100.0、系统 D3DCompiler、微软雅黑、Arial 和 Malgun Gothic。独立标准包使用 Python 3.12 及固定字形。编辑器使用 Python 3.10.10、Pillow 9.5.0 和 PyInstaller 5.11，复用标准包的原始字形。更换系统字库或 Pillow 版本可能改变自定义文本的渲染哈希。验证时保留 Python 断言。下例中 `python` 指向编辑器的 Python 3.10，`uv python find 3.12` 也可替换为本机 3.12 解释器路径。

准备五份原版 95039 着色器 `cs_light_bin_c.bin`、`cs_light_grid_c.bin`、`ps_global_attenuation_p.bin`、`vs_ui_v.bin` 和 `ps_ui_p.bin`，放在 `artifacts/vfx-stock-95039/native`。将已有的 `shader_tool.exe` 放在 `artifacts/grid/studio`，也可以在 bundle 命令中使用 `--native` 与 `--assembler` 指定来源。构建时检查来源哈希。

```powershell
& (uv python find 3.12) -B -m tools.grid.bundle
python -B -m unittest tools.bin_full.test_build tools.bin_full.compute.test_portable tools.bin_full.compute.test_destinations tools.bin_full.ui.test_units tools.pixel.test_release tools.pixel.test_affix_render
python -B -m unittest tools.grid.test_room_replay tools.grid.test_map_targets tools.grid.test_render_inputs tools.pixel.test_wave8_geometry tools.pixel.test_immunity
python -B -m unittest tools.display.test_editor_workflow tools.display.test_target_languages tools.display.test_preview_resolution tools.display.test_size_ranges tools.display.test_caption_fonts tools.pixel.test_editor_artwork
python -B -m unittest tools.display.test_monster_labels tools.display.test_advanced tools.display.test_file_plan tools.display.test_settings_canvas tools.display.test_desktop_targets tools.display.test_adaptive_atlas
& (uv python find 3.12) -B -m tools.pixel.release --jobs 3
& (uv python find 3.12) -B -m tools.pixel.verify
python -B tools/display/build_exe.py --output artifacts/v4.3.0/developer
python -B -m tools.grid.check_builder --exe artifacts/v4.3.0/developer/D2RNavBuilder.exe --packages artifacts/v4.3.0/pixel/packages --out artifacts/v4.3.0/developer/validation-4.3.0.json --seed 95039
```

1. [bundle](../tools/grid/bundle.py) 从固定输入生成 `artifacts/grid/studio/render.zip`。保留整合和纯导航两套 BIN、Grid、全局衰减以及 UI 模板。直接重建时无需提取旧发行包。
2. [Pixel1024](../tools/pixel/README.md) 独立生成三语言四模式 ZIP。`tools.pixel.verify` 核对每个文件、布局、计算和图形着色器，输出在 `artifacts/v4.3.0/pixel/packages`。编辑器只内置模板、资源和计算程序，导出时编译像素着色器。
3. [check_builder](../tools/grid/check_builder.py) 在隔离目录运行 EXE。标准预设逐项对照独立 ZIP，自定义配置与相同 JSON 的源码导出逐项对照，覆盖三语言自定义怪物名称、颜色、边框和词缀缩放。目录哈希使用排序后的相对路径、零字节和逐文件 SHA-256 原始摘要，忽略 ZIP 压缩参数及时间戳。
4. 正式发布时，校验通过后将候选目录下的 12 个 ZIP、manifest.json、SHA256SUMS 一起替换到 `packages`。将 EXE、它的独立 SHA256SUMS 和验证 JSON 放入 `developer`。同时将已验证的简中 Map 五个着色器指纹从 [verify.py](../tools/pixel/verify.py) 的 `REFERENCE` 同步至 [test_packages.py](../tools/bin_full/test_packages.py) 的 `COMMITTED_MAP`。调整 Map 内容时，同步核对该测试的文件清单、图集校验值及编辑器报告计数。运行 `python -B -m unittest tools.bin_full.test_packages` 复查仓库中的实际文件。此项只需要 Python 标准库。开发时单独更新候选基线，保持已发布包及其校验值不变。

## 当前生产路径

编辑器构建会核对 `render.zip` 中记录的输入指纹与本地源码、目标表、字库和着色器。发现旧模板时，先运行上面的 bundle 命令。打包后的编辑器不需要源码目录。导航目标和通道的复查方法见[地图回归](destinations.md)。

[Pixel1024](../tools/pixel/README.md) 通过原版玩家图标进行地图绘制。配套的顶点程序与像素程序必须同时使用。地图模式将字体压入着色器常量，其他模式使用 HUD 双密度字库。

- 三语言四模式标准包和编辑器标准预设共用 [NAMED_BOSSES](../scripts/wayfinder/core/captions.py)。仅隐藏血鸦、女伯爵、安达莉尔、母牛之王和墨菲斯托的导航箭头与标签。召唤者（154）、尼拉塞克（155）、罗达门特（157）、衣卒尔（163）和蓝·依森之书（169）归入任务目标，默认指路。区域入口、小站和实时怪物标记独立控制。红门区域 133–136 的基础导航表为空。
- 编辑器首次启动、重置和空 JSON 导出均使用简中 Full 标准预设。复现标准 ZIP 时，在对应语言和模式中加入 `"contentScale": 80, "statusDetails": false, "namedBosses": false`，等效的单项隐藏列表为 `[141, 142, 143, 145, 166]`。修改默认名单后须同步重建十二包和编辑器，复查标准预设的导出结果。

- 导航由 BIN 计算。低、中、高 VFX 通常走 Grid 怪物表，极高通常走 BIN。导航段与怪物段独立传输，UI 使用 T44 或 T48 中相应的有效结果。
- 三个 HUD 模式各有 158 项。键鼠、手柄使用独立 HUD 入口与同一个导航层。Map 有 155 项，省略三个 HUD 布局及两份全屏字体图集，另带原版 `units.sprite` 和 `units.lowend.sprite`，供合并时覆盖同名文件。四模式的怪物标记随原生地图开关。各模式按[落点距离与难度](destinations.md)选择布局，不覆盖楼梯预设。
- 关闭怪物时不生成怪物表和特效。专用 BIN 和全局衰减只发布导航，Grid 仅处理原生照明并过滤导航信号。所有导出都已移除八份角色定义。
- 只显示普通点时仍保留精英判定信号，用于排除普通灯半径的精英。仅保留首领标记或特殊名称时，通过 [position_data](../tools/bin_full/resources.py) 复原并核对原生 95039 主表和 base，移除所有模组技能后再应用外观映射和灯光编码。环境单位不获得怪物灯和技能。普通牛独占编码 174，牛王仍是 160。编码 0 继续供其他战斗目标使用。
- [牛场位置缓存](../tools/pixel/compute/monster/cow.hlsli)复用导航区域 39 和本次进入时间。牛王类中未确认精英品质的随从按普通牛更新位置。怪物和导航都须在各自的有效帧内，其他地图不显示历史坐标。原有词缀补偿只使用实时位置。
- [相机定位](../tools/bin_full/compute/README.md)在每条路径独立计算。BIN 共用[五幕取种](seed-recovery.md)逻辑，原有的两份布局模板都需要一起重建。
- 标准包和编辑器导出使用[同一份元数据](../scripts/wayfinder/mod_metadata.py)。保留模组名、`"savepath": "../"` 和 95039 构建标记。自定义安装若已占用属性 368 或 369，整合时须同步核对相关表和引用。
- [地图防抖](automap-stability.md)以当前坐标与地图几何原点确定位置。[词缀补偿](monster-affix-flicker.md)针对短暂缺测。允许有效免疫随战斗变化。单光环归属和多人交叉仍需实机核对。

## 离线验证边界

4.3.0 在 RTX 3070 和 UHD 770 上各通过 91 项 D3D12 管线创建检查，覆盖 12 个包的 84 个 UI 排列、三语言的 6 个 BIN/Grid 计算程序和 1 个全局衰减程序。复查时安装 VS 2022 Community 的 x64 C++ 工具，另备原版 `vs_fullscreen_v.bin`，运行 `python -B -m tools.pixel.verify --gpu`。这一步只创建管线。

简中 Map 包的 BIN 另在两张卡上各回放 2,094 帧。[地图目标和楼梯](../tools/grid/check_map_targets.py)及共用入口共 424 帧，高塔首帧偏移和入口重合分别为 1,245 帧与 425 帧。重合检查复用前一组 57 个种子中的 17 个。两张卡的导航目标、坐标和难度掩码一致。三语言四模式共核对 1,887 个文件，包含键鼠与手柄 HUD 布局。Map 使用原生地图绘制，不含 HUD 布局。

4.0.0 使用本地 D3D12 回放器加载简中成品 BIN，两张显卡各通过 788 帧。包括[读图与牛场往返、路线缓存](../tools/grid/check_seed_recovery.py) 560 和 72 帧，以及[小站落点、共用入口、缓存冲突](../tools/grid/check_destinations.py) 98、18 和 40 帧。校验内容是构造输入下的导航数据及缓存。另对照原版 HUD，12 个包均通过键鼠和手柄布局检查。

三语言四模式的 ZIP、EXE 一致性和着色器资源检查只能证明文件与离线样本表现。进入游戏后应再覆盖四档 VFX 冷启动和切换、中央及左右地图、键鼠与手柄、DLSS、传送与跨幕加载。旧 T48 单路径回放不能验证 T44 传输。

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

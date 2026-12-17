# D2RNav 双求解组构建与回放

基于 D2RNav 2.2.1（eb88d12）与 MonsterWatchPrism 7514ad1。编辑器统一导出 D2RNav，启动参数为 `-mod D2RNav -txt`，详见[编辑器说明](../../developer/README.md)。下列 NavWatch 名称仅供本地回放基准使用。

## 3.1.0 发行路径

发行版由 tools/display/navwatch.py 调用 hud_modes.py 生成。Full、Head 和 Feet 在 HUDPanelHD 的 ImageWidget 上绘制。Map 在玩家图标所在的 Units 第 0 帧读取同一份 T48，字体放在图标帧的透明区域。正文所述 Load 基准和成品包使用的绘制阶段有区别。

Map 的导航入口仅在原生 Units 第 0 帧执行。游戏关闭地图时不会绘制该帧。Map 包不附加 HUDPanelHD、全屏字体精灵或 ps_compose_p.bin，不向屏幕写入数据条。旧配置中的 followMap 和 hiddenPosition 字段在读取时丢弃。

Map 通过屏幕像素位置和 UV 导数还原玩家图标原点。在中央与左右角的默认位置附近，导航按稳定的屏幕参考点绘制，超出小范围后逐渐恢复原有坐标以跟随平移。目标偏移量保留亚像素精度。玩家和怪物标记仍使用原生图标坐标。

运行 `python -m tools.grid.check_hud` 可对发行 ZIP 执行双显卡回放。验证 Map 包不含额外绘制入口，回放中央与左右地图、标准与低配图集，固定导航输入后对三种位置注入 2 像素抖动和 24 像素平移，并与原版着色器比对非地图纹理输出。离线回放使用 1080p 模拟顶点，无法覆盖实际游戏的菜单、平移、UI 缩放和 DLSS。

## 3.0 开发期本地基准

输出位于 artifacts/grid/load/mods，按需复制对应模组文件夹到游戏 mods。后缀 .mpq 是游戏要求的目录名，所有资源均为松散文件。每次仅选择一行启动参数。此版本没有安装脚本。

| 启动参数 | 导航显示方式 |
|---|---|
| `-mod NavWatchFullLoad -txt` | 画面外目标使用限定范围的方向箭头。目标进入完整视口后切换为实际位置的菱形，默认范围为宽高的 80% |
| `-mod NavWatchMapLoad -txt` | 识别中央或角落的玩家图标。关图时默认继续使用中央布局 |
| `-mod NavWatchHeadLoad -txt` | 头顶面板 |
| `-mod NavWatchFeetLoad -txt` | 脚下面板 |

FullLoad 已改为 HUDPanelHD 内独立 ImageWidget，复用原生地图已验证的 UI 着色器变体和 T48，依赖键鼠 HD HUD 的布局、裁剪与绘制顺序。其余三版仍使用最终合成，保留相同的实机绑定风险。怪物点、王冠和词缀沿用原生地图玩家图标绘制，随地图关闭。当前地图导航使用图标附近的颜色和轮廓定位，未验证任意平移、缩放、多玩家、开面板和非标准视口。没有使用画面颜色传输求解数据。关图时按配置指定的位置回退，无法自动记忆先前的角落。

FullLoad 打开地图时，若玩家图标下出现短线，红色表示未取得有效种子或状态无效，橙色表示已有种子但尚未定位，蓝色表示已定位但尚无可绘制目标。导航状态正常时不画短线。

## 加载与底部避让

导航求解状态保存在三维网格的 40 个字中，并在 8064 至 8186 号体素备份状态及校验值。帧号不连续时保留通过校验的定位历史，绘制仍使用新鲜度检查。两处都失效时需要重新取种。副本位于同一资源，引擎重建整张纹理时不能恢复。跨局若旧资源仍存在，需确认新城镇观测能够更新种子。

全屏下方默认预留 240 个 1080p 设计像素，原来 80% 的范围下边界为 972，现为 840。画面内的菱形继续对准实际目标，只限制画外箭头和标签。头顶、脚下、小地图不应用这一预留值。

## 术士绑定恶魔

Source 不再加载自定义 warlockdemontorso 叠加光源，删除了绑定灯匹配、距离阈值和历史追踪。根据本机 monpet 和 superuniques 解析 171 条可绑定记录，对应 151 个基础怪物 ID 和 33 种定位编码。原生 monpet、Bind Demon 和绑定状态均保持原样。普通怪物的词缀灯与定位灯仍按 MonsterWatch 原逻辑关联，宝宝筛选不参加此过程。

在主表和 base 表中，目标单位原有两项自定义检测技能改用带条件的副本，并占用一个原本空闲的技能槽发出定位灯。三项客户端活动技能通过 cltcalc1 的 `2*(stat('alignment'.accr)<2)*(stat('hitpoints'.accr)>0)` 控制。只有相应怪物别名移除常驻定位粒子，共用模型的其他类型保留原路径。三种职业专属召唤物不添加检测技能。

阵营编号参考 [D2MOO Units.h](https://github.com/ThePhrozenKeep/D2MOO/blob/master/source/D2Common/include/Units/Units.h)。这不是当前游戏客户端执行结果。没有实测角色绑定后 stat 172 是否及时为 2，以及暂停更新、冻结、复活和拥挤场景下的定位灯连续性。旧定位粒子与新短周期客户端灯时序不同。错误状态、额外投射物和客户端随机序列变化都需实机检查。测试时对照绑定前后的同类普通怪和精英，检查移动、重叠、解除绑定和跨区。

`python -m tools.grid.pet_check` 校验已打包的技能、资源和未改动的怪物行，用主表构造敌方灯并注入旧位置干扰信号，核对 GPU 记录。该测试不执行游戏技能公式。

## 构建与复现

从 D2RNav 仓库根目录执行以下命令。可选参数直接影响生成的着色器。

```powershell
python -m tools.grid
python -m tools.grid --range-percent 75 --hidden-position left
python -m tools.grid --follow-map

# 构建 EXE 前用默认配置重建基准
python -m tools.grid
python -m tools.grid.bundle
python tools/display/build_exe.py
python -m tools.grid.check_builder
```

构建使用本机 Windows SDK 10.0.26100.0、MSVC、Python 和 NumPy、现有 D2RNav 字体依赖、相邻 D2rHub 的 WayfinderHD13 和 WayfinderDual2 缓存、相邻 MonsterWatchPrism 的指定 Git 对象和本机 baseline/MonsterWatchPrism.zip、D2RParticleStudio 的 Next CLI 和 d2r-audio-mod 的 CASC 导出器。按 MonsterWatch 的构建规则使用本机游戏资源。当前回放固定为本机适配器 0 和 1。

## 数据与验证

- Bin 只做光照分箱及信号过滤。Grid 的组 (0,0,0) 运行怪物识别，组 (1,0,0) 运行导航。每组 128 线程，不做跨组等待。调度顺序由 GPU 决定。
- U7 三维纹理的 W 通道使用三个 11 位分段保存一个 uint32。布局要求 32×8×32 的 RGBA16F 资源。字 0 至 895 为怪物记录，896 至 935 保存导航缓存，936 至 938 为帧号和投影数据。Edge 在 939 至 1184 存储全屏、中央和角落布局。UI 仅接收当前帧或上一帧。
- 导航保留 128.625 至 152.625、288.625 至 322.625 等原有光源编码。新怪物双槽使用 323.625 至 514.625，三个光环信号使用 515.625 至 517.625，保留旧归属资源 519.625。游戏是否原样传递新的半径仍需实测。
- 程序从原版过滤后光照的 DXIL 替换 lighting 函数，保留四个网格输出。W 通道复用对完整光照和跨帧缓存的实际影响需要游戏内检查。
- D3D12 回放对比 450 帧导航路线，叠加普通怪、主表和三行尾表双槽输入。离屏绘制用 D3D11 显式绑定 T48，将从 D3D12 回读的整数重编码为半浮点纹理。图形管线测试为 Compose 增加 T48 的测试根表范围。没有实际游戏命令列表的资源绑定证据。
- 计时覆盖计算与最终合成的独立阶段。七目标样本使用 1920×1080 纯色 UI 或合成图标。每个绘制场景预热 3 次，随后取 12 次的中位数。没有包含原生地图怪物 UI、全部游戏流程、显存峰值或 DLSS。
- FullLoad 的 HUD 额外用两张显卡加载最终 UI 字节码和标准、低配两种精灵，模拟 UI 顶点并回放七目标，检查过期帧透明。游戏内 HUD 是否被裁剪和实际资源的跨帧保留均未验证。
- 离线回放和构建产物分开。计时脚本中的 Full 合成版本仅为旧路径对照，FullLoad 实际交付不覆盖 ps_compose_p.bin。

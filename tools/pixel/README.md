# Pixel1024 四模式发布构建

目标游戏版本为 3.4.95039。构建沿用根目录 VERSION、标准目录 D2RNav/D2RNav.mpq、存档路径 ../ 和启动参数 `-mod D2RNav -txt`。这是独立的本地构建入口，不会修改编辑器、已有发行包或游戏安装。四种包使用同一模组名，安装时只选一份，切换时避免旧模式的 HUD 文件残留。

| 模式 | 导航位置 | 关闭地图时 | 文件数 |
|---|---|---|---:|
| Map | 中央或左、右小地图 | 同时隐藏怪物和导航 | 155 |
| Full | HUD 屏幕方向和边缘 | 保留导航 | 158 |
| Head | 角色上方，Y 为 0.347 | 保留导航 | 158 |
| Feet | 角色下方，Y 为 0.597 | 保留导航 | 158 |

四种模式均包含原版图标投影、实时怪物、免疫和词缀、1024 个共用位置槽及亮紫色历史圈。牛场仅缓存普通牛的位置。牛王和王冠怪只保留实时显示，离开后不生成历史圈。实时点优先，超容量时无法保证所有历史点都能保留。正常定位不显示状态码，异常保留红点。所有包都保留原版最终合成，不增加游戏绘制命令。

仅 Map 随包提供 95039 原版 `data/hd/global/ui/automap/units.sprite` 和 `units.lowend.sprite`。手动合并时让 Map 覆盖这两个同名文件，其他地图贴图保持不变。标准包与编辑器共用 [assets/automap](assets/automap) 中的两张原图，构建时校验 SHA-256。

## 免疫分色

当前 Pixel 的 BIN 和 Grid 统一写入怪物包版本 `0x4d570403`。实时普通点的低 23 位保存坐标，第 23–29 位传递类别索引，第 30 位标记实时普通牛。第 31 位表示牛场历史，历史点的存储格式不变。新版 UI 也能读取 `0x4d570402`，此时按第 24–29 位的地狱免疫掩码显示普通点。旧版 UI 无法读取新版怪物包，请成套更新 BIN、Grid 和 UI 着色器。

基础免疫分色优先保留地狱颜色。导航包第 18 字高 3 位记录已排除难度。只有导航包通过校验、已定位、与怪物包同帧且已排除地狱时，才切换到普通或噩梦颜色。仅剩普通和噩梦两档时，只显示两档共有的基础免疫。难度未明时，普通或噩梦可能暂时显示地狱才有的免疫。等距普通点沿用旧版较小地狱免疫掩码优先的规则。精英实时词缀和牛场历史圈仍沿用各自的信号。

## 本地复建

使用 Windows x64、Python 3.12、Windows SDK 10.0.26100.0 及系统 D3DCompiler。在仓库根目录运行以下命令。构建工具默认从 artifacts/grid/studio 读取已有的 shader_tool.exe 及配套 DLL，原版着色器来自 artifacts/vfx-stock-95039/native。可通过 `--assembler` 与 `--native` 改用本机其他目录。需要 95039 的 cs_light_bin_c.bin、cs_light_grid_c.bin、ps_global_attenuation_p.bin、vs_ui_v.bin 和 ps_ui_p.bin。这五份原版着色器和构建程序不包含在本目录内。

```powershell
python -B -m unittest tools.pixel.test_release tools.pixel.test_wave8_geometry
python -B -m tools.pixel.release --jobs 3
python -B -m tools.pixel.verify
```

默认输出到 `artifacts/v<版本号>/pixel`，编译和验收可使用相同的 `--out` 指向新的临时目录。shaders 内有各语言、各模式展开后的 ui.hlsl，packages 内有 zhCN、enUS、koKR 各 4 个 ZIP、manifest.json 和 SHA256SUMS。验收会核对输入、目录结构、压缩包内容、着色器签名和简中 Map 的固定基线。改动基线时应先复测，再更新 [verify.py](verify.py) 的指纹。

## 给编辑器适配者

- [profiles.py](profiles.py) 的 `source(language, mode)` 返回标准预设的像素源码和 b7 图形字节。自定义构建可使用 `assemble` 传入对应的导航字形、宽度和怪物图形。当前目录提供标准预设，不实现桌面配置界面。界面比例、样式和模式定义在 [settings.hlsli](ui/settings.hlsli) 中。
- 四模式共用 [geometry.hlsl](ui/geometry.hlsl) 和 [overlay.hlsl](ui/overlay.hlsl)，必须配套更新 VS、PS 和还原程序。Wave8 仅见一条竖边时先严格校验图集与投影高度。补偿仅在原生地图锚点附近启用，允许角落小地图的图标与 HUD 分别缩放。平移离开锚点后仍保留原严格校验。
- 投影矩阵提供比例时按实际投影检查边距。只有裁剪坐标时按锚点、上下端点、图标相对跨度和 UV 筛选。平坦插值的高度符号传递角落布局，−3、−4 标记让 PS 通过原始横坐标和 UV 恢复宽度。详见[单竖边与控件还原](../../docs/wave8-edge-rounding.md)。
- 7 个 PS 共用 [restore.hlsli](ui/restore.hlsli) 还原误扩展的普通 UI。1、2、4 号绘制导航。其余变体由 [link.py](link.py) 在原版指令前裁切，0 号保持纯色，3、5、6 号将还原后的 UV 传给原版坐标变换和采样。接入编辑器时需同时打包 restore.hlsli。Map 开启牛场缓存时也按原尺寸导出两张图。
- [transport.hlsli](ui/transport.hlsli) 校验 T44 和 T48，按帧选择 BIN 或 Grid。牛场混合状态 M82 的第 16 位同时决定两个来源各自的覆盖坐标，预筛选与精绘必须保持一致。[markers.hlsli](ui/markers.hlsli) 使用相同的空间索引，保留屏幕边缘的历史圈。
- T44 固定从 (32,12) 交错写入，保留完整牛场扩展。DLSS 下视口可能小于纹理，写入端按全屏 UV 步长检查视口，读取端按纹理尺寸检查容量。两端均要求至少 288×168，使用相同的固定坐标。修改时同步更新 [GA 写入端](attenuation.hlsl) 和 UI 读取端，并一起重建。
- [compute/build.py](compute/build.py) 生成按语言复用的两份计算程序。地图和取种直接使用 [Wayfinder](../../scripts/wayfinder/core) 源码，导航入口、通用怪物逻辑和照明链接器与 [BIN 基线](../bin_full/compute) 共用。Pixel1024 保留独立的布局、相机和牛场缓存实现。不要把旧的计算程序、旧帧格式或其他模式的宽度表混入成品。
- [release.py](release.py) 的 `files_for` 给出每个模式的文件集合。公共 147 项资源按 assets/common.json 校验，信号资源单独固定在 assets/signals.zip。Full、Head、Feet 额外使用两张 HUD 字体图集和三份布局。Head、Feet 采用半高面板。Map 使用内嵌字体，韩文按非透明范围压紧字形，保留原始基线与字符间距。
- [assets](assets) 内每种语言的 labels.bin 是起始表和每像素两位的导航字体，double.bin 是 HUD 的双倍字体数据，markers.bin 提供怪物图标和文字，layout.json 中记录表长和 21 个怪物标题的占位宽度。导航标签表、字体与计算端尺寸必须一起更新。

实机验收仍需确认中央、左上、右上地图，键鼠和手柄，开关地图及分辨率变化，普通菜单字体，普通牛远距离历史圈与返场清理，以及牛王和王冠怪实时显示与离开后消失。离线编译、管线创建和回放不等于上述实机验收。

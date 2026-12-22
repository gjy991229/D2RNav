# Pixel1024 四模式发布构建

目标游戏版本为 3.4.95039。构建沿用根目录 VERSION、标准目录 D2RNav/D2RNav.mpq、存档路径 ../ 和启动参数 `-mod D2RNav -txt`。这是独立的本地构建入口，不会修改编辑器、已有发行包或游戏安装。四种包使用同一模组名，安装时只选一份，切换时避免旧模式的 HUD 文件残留。

| 模式 | 导航位置 | 关闭地图时 | 文件数 |
|---|---|---|---:|
| Map | 中央或左、右小地图 | 同时隐藏怪物和导航 | 153 |
| Full | HUD 屏幕方向和边缘 | 保留导航 | 158 |
| Head | 角色上方，Y 为 0.347 | 保留导航 | 158 |
| Feet | 角色下方，Y 为 0.597 | 保留导航 | 158 |

四种模式均包含原版图标投影、实时怪物、免疫和词缀、1024 个共用位置槽及亮紫色历史圈。牛场仅缓存普通牛的位置。牛王和王冠怪只保留实时显示，离开后不生成历史圈。实时点优先，超容量时无法保证所有历史点都能保留。正常定位不显示状态码，异常保留红点。所有包都不覆盖 automap 图集和最终合成，不增加游戏绘制命令。

## 本地复建

使用 Windows x64、Python 3.12、Windows SDK 10.0.26100.0 及系统 D3DCompiler。在仓库根目录运行以下命令。构建工具默认从 artifacts/grid/studio 读取已有的 shader_tool.exe 及配套 DLL，原版着色器来自 artifacts/vfx-stock-95039/native。可通过 `--assembler` 与 `--native` 改用本机其他目录。需要 95039 的 cs_light_bin_c.bin、cs_light_grid_c.bin、ps_global_attenuation_p.bin、vs_ui_v.bin 和 ps_ui_p.bin。原版文件和构建程序不包含在本目录内。

```powershell
python -B -m unittest tools.pixel.test_release
python -B -m tools.pixel.release --jobs 3
python -B -m tools.pixel.verify
```

默认输出到 `artifacts/v<版本号>/pixel`，编译和验收可使用相同的 `--out` 指向新的临时目录。shaders 内有各语言、各模式展开后的 ui.hlsl，packages 内有 zhCN、enUS、koKR 各 4 个 ZIP、manifest.json 和 SHA256SUMS。验收会核对输入、目录结构、压缩包内容、着色器签名和简中 Map 的固定基线。改动基线时应先复测，再更新 [verify.py](verify.py) 的指纹。

## 给编辑器适配者

- [profiles.py](profiles.py) 的 `source(language, mode)` 返回标准预设的像素源码和 b7 图形字节。自定义构建可使用 `assemble` 传入对应的导航字形、宽度和怪物图形。当前目录提供标准预设，不实现桌面配置界面。界面比例、样式和模式定义在 [settings.hlsli](ui/settings.hlsli) 中。
- 四模式保留 4.0 的 [geometry.hlsl](ui/geometry.hlsl) 和 VS 二进制。7 个 PS 共用 [restore.hlsli](ui/restore.hlsli) 还原误扩展的普通 UI。1、2、4 号通过 [overlay.hlsl](ui/overlay.hlsl) 绘制导航。其余变体由 [link.py](link.py) 在原版指令前裁切，0 号保持纯色，3、5、6 号将还原后的 UV 传给原版坐标变换和采样。接入编辑器时需同时打包 restore.hlsli，无需替换 Units 图集。
- [transport.hlsli](ui/transport.hlsli) 校验 T44 和 T48，按帧选择 BIN 或 Grid。牛场混合状态 M82 的第 16 位同时决定两个来源各自的覆盖坐标，预筛选与精绘必须保持一致。[markers.hlsli](ui/markers.hlsli) 使用相同的空间索引，保留屏幕边缘的历史圈。
- T44 固定从 (32,12) 交错写入，保留完整牛场扩展。DLSS 下视口可能小于纹理，写入端按全屏 UV 步长检查视口，读取端按纹理尺寸检查容量。两端均要求至少 288×168，使用相同的固定坐标。修改时同步更新 [GA 写入端](attenuation.hlsl) 和 UI 读取端，并一起重建。
- [compute/build.py](compute/build.py) 生成按语言复用的两份计算程序。地图和取种直接使用 [Wayfinder](../../scripts/wayfinder/core) 源码，导航入口、通用怪物逻辑和照明链接器与 [BIN 基线](../bin_full/compute) 共用。Pixel1024 保留独立的布局、相机和牛场缓存实现。不要把旧的计算程序、旧帧格式或其他模式的宽度表混入成品。
- [release.py](release.py) 的 `files_for` 给出每个模式的文件集合。公共 147 项资源按 assets/common.json 校验，信号资源单独固定在 assets/signals.zip。Full、Head、Feet 额外使用两张 HUD 字体图集和三份布局。Head、Feet 采用半高面板。Map 使用内嵌字体，韩文按非透明范围压紧字形，保留原始基线与字符间距。
- [assets](assets) 内每种语言的 labels.bin 是起始表和每像素两位的导航字体，double.bin 是 HUD 的双倍字体数据，markers.bin 提供怪物图标和文字，layout.json 中记录表长和 21 个怪物标题的占位宽度。导航标签表、字体与计算端尺寸必须一起更新。

实机验收仍需确认中央、左上、右上地图，键鼠和手柄，开关地图及分辨率变化，普通菜单字体，普通牛远距离历史圈与返场清理，以及牛王和王冠怪实时显示与离开后消失。离线编译、管线创建和回放不等于上述实机验收。

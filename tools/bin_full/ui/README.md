# 四种导航界面与简中 Full 基线

[自定义工具](../../display/navwatch.py)和各语言包共用[模式生成器](modes.py)。Full 在 HUD 边缘绘制导航，Head 和 Feet 用同一面板分别绘制在头顶和脚下，Map 把导航文字放在 Units 图集内。四种模式均通过[同一个入口](full.hlsl)投影怪物地图，覆盖中央及左右角布局。

[传输](transport.hlsli)从 T44 读导航和 BIN 怪物，从 T48 读 Grid 怪物，每帧只选一份怪物数据。纯导航的成品着色器不需要 T48。[怪物绘制](markers.hlsli)用字形描述符的 zw 两个分量存放每个标题的首字形和长度，避免编译器生成错误的位段提取指令。[导航绘制](navigation.hlsli)使用与计算阶段相同的文字宽度表。

## 复建简中 Full 基线

从仓库根目录在 64 位 Windows 上运行。编译直接使用系统的 `d3dcompiler_47.dll`。

```powershell
python -B tools/bin_full/ui/build.py --out artifacts/bin_full/ui
```

- `--stock` 默认为 `artifacts/vfx-stock-95039/native/ps_ui_p.bin`。需要另备游戏 3.4.95039 原版文件，脚本校验其 SHA-256。
- 简中字符和图标直接读取 [glyphs.bin](../assets/glyphs.bin)。兼容旧命令的 `--base` 参数不会改变字形来源。
- 输出包括 `ps_ui_p.bin`、排列 1、2、4 的独立 CSO 和 `build.json`。脚本不会改动游戏目录。

三种排列共用绘制逻辑，分别接回原生着色器体。此命令复建迁移前验证过的简中 Full 基线，保留旧标题计算和无定位提示的画面，`ps_ui_p.bin` 的 SHA-256 为 `f9940950c72fa8ca537fc109864181c31634c4884a2c2ff5af9983bf072c24f7`。各语言包和自定义工具已启用标题修复，并支持可选的玩家图标下方定位提示，成品哈希会随设置变化。

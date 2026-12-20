# 中文 Full 界面

[入口和地图投影](full.hlsl)按图集选择 HUD 导航或怪物地图。[传输](transport.hlsli)从 T44 读导航和 BIN 怪物，从 T48 读 Grid 怪物，每帧只选一份怪物数据。[怪物绘制](markers.hlsli)与[导航绘制](navigation.hlsli)使用这两组独立结果。

从仓库根目录在 64 位 Windows 上运行。编译直接使用系统的 `d3dcompiler_47.dll`。

```powershell
python -B tools/bin_full/ui/build.py --out artifacts/bin_full/ui
```

- `--stock` 默认为 `artifacts/vfx-stock-95039/native/ps_ui_p.bin`。需要另备游戏 3.4.95039 原版文件，脚本校验其 SHA-256。
- `--base` 默认为仓库内的 `packages/D2RNav-3.1.0-zhCN-Full.zip`。只从该包读取简中字符和图标数据。切勿将新输出作为字形基准。
- 输出包括 `ps_ui_p.bin`、排列 1、2、4 的独立 CSO 和 `build.json`。脚本不会改动游戏目录。

三种排列共用绘制逻辑，分别接回原生着色器体。复核时，将输出与已验证的中文 Full 比较。该版本 `ps_ui_p.bin` 的 SHA-256 为 `f9940950c72fa8ca537fc109864181c31634c4884a2c2ff5af9983bf072c24f7`。

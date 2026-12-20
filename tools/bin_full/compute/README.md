# D2RNav 95039 计算着色器

## 独立构建

正常构建请使用[上层入口](../README.md)，它会读取 Git 中的光照过滤输入。单独复核时，在仓库根目录用 Windows x64 和 Python 3.11 或以上版本运行下列命令。默认使用 Windows SDK 10.0.26100.0，可用 `--sdk` 指定包含 `dxc.exe`、`dxcompiler.dll` 和 `dxil.dll` 的目录。

```powershell
python -m zipfile -e tools/bin_full/assets/lighting.zip artifacts/bin_full/filters
python -B tools/bin_full/compute/build.py `
  --native artifacts/vfx-stock-95039/native `
  --filters artifacts/bin_full/filters `
  --assembler artifacts/grid/studio/shader_tool.exe `
  --out artifacts/bin_full/shaders
```

下面三项均按字节校验，原版文件和组装器由本地构建环境提供。

- `--native` 提供游戏原始 `cs_light_bin_c.bin` 和 `cs_light_grid_c.bin` 的 SHAD 封装。
- `--filters` 提供 Clean 的 `filter.ll` 和 `f.ll`。前者含 BIN 照明循环，后者含 Grid 照明。这里的寄存器编号和筛选代码取决于指定基线。哈希见 [build.py](build.py)。
- `--assembler` 使用 [Wayfinder 已固定的组装器](../../../scripts/wayfinder/core/build.py)。

## 游戏内的两条路径

BIN 的[导航入口](nav/nav.hlsli)复用仓库的地图、种子表和目标配置。所有档位都由 BIN 从前表生成导航包 N。近距玩家灯是启动条件，纯导航也要保留玩家资源。若导航信号全部进入尾表，该组引导会缺失。

启用怪物时，BIN 和 Grid 共用[怪物求解](monster/monster.hlsli)和[跨帧匹配](monster/history.hlsli)。低、中、高档通常由 Grid 读取前表和尾表，极高档通常由 BIN 读取前表。UI 选用有效的当帧怪物包 M。M 与 N 各自携带视口参数。BIN 的两个工作组可复用同一块组共享内存。

[链接阶段](lighting.py) 保留原生照明，校验成品资源、单入口、线程组和共享内存。输出两份游戏用 `.bin`、验证用 `.cso` 和 `compute.json`。默认配置下 BIN 与 Grid 分别占用 30,516 和 28,828 字节组共享内存。此命令只写构建目录。

## 自定义导出与纯导航

[编辑器构建](studio.py)预编译两套计算程序。[导出时](portable.py)头顶、脚下模式和默认中文布局直接复用成品。全屏或小地图改动边距、下方预留高度或标签尺寸时，仅替换 BIN 布局常量并重组装。

关闭怪物后，`bin_navigation.bin` 只发送 N，组共享内存为 24,216 字节。`grid_navigation.bin` 使用原生 8×1×8 线程组，仅过滤尾表中的玩家灯和导航灯，不求解怪物或写入 M。两个文件按原游戏着色器文件名导出。运行 `python -B -m unittest tools.bin_full.compute.test_portable` 可检查模板和过滤规则，无需 SDK 或 GPU。

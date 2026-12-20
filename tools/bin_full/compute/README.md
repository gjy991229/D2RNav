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

BIN 的[导航入口](nav/nav.hlsli)复用仓库的地图、种子表和目标配置。所有档位都由 BIN 从前表生成导航包 N。实际求解与纯导航读取同帧相机，使用[五幕取种](../../../docs/seed-recovery.md)的共享实现。若导航信号全部进入尾表，该组引导会缺失。

启用怪物时，BIN 和 Grid 共用[怪物求解](monster/monster.hlsli)和[跨帧匹配](monster/history.hlsli)。低、中、高档通常由 Grid 读取前表和尾表，极高档通常由 BIN 读取前表。UI 选用有效的当帧怪物包 M。M 与 N 各自携带视口参数。BIN 的两个工作组可复用同一块组共享内存。

[链接阶段](lighting.py) 保留原生照明，校验成品资源、单入口、线程组和共享内存。输出两份游戏用 `.bin`、验证用 `.cso` 和 `compute.json`。默认配置下 BIN 与 Grid 分别占用 30,516 和 28,824 字节组共享内存。此命令只写构建目录。

## 相机与高台位置

[相机函数](camera.hlsli)在 BIN 和 Grid 中分别用同帧矩阵求视线与地面的交点。导航采用逻辑格并扣除半格偏移，怪物显示将其换回世界单位。无效相机不发布可绘制的结果。没有怪物时不回填旧位置，只有导航缓存时仍可连续定位。

原生单位灯还带有挂点高度。实测四行灯的高度差支持至少两种挂点，直接把灯高当作地形会改变投影。怪物信号配对、历史位置和距离判断统一保留世界 XZ。相机相对标定位置有明显升降时，利用现有扫描中的单位灯判断同层抬升。若挂点高度同时符合普通地面和抬升两种假设，保留地面解。该判断不额外遍历灯表。不同楼层只延续原有相对世界坐标，不能从单灯推断任意地形。

原 47.625 信号已停用。整合与纯导航的两条照明路径都保留这一半径的普通灯。编辑器渲染包、固定构建输入和成品均无职业 JSON。

## 自定义导出与纯导航

[编辑器构建](studio.py)预编译两套计算程序。[导出时](portable.py)头顶、脚下模式和默认中文布局直接复用成品。全屏或小地图改动边距、下方预留高度或标签尺寸时，仅替换 BIN 布局常量并重组装。

关闭怪物后，`bin_navigation.bin` 只发送 N，组共享内存为 24,220 字节。`grid_navigation.bin` 使用原生 8×1×8 线程组，仅过滤导航信号灯，不求解怪物或写入 M。两个文件按原游戏着色器文件名导出。运行 `python -B -m unittest tools.bin_full.compute.test_portable` 可检查模板和过滤规则，无需 SDK 或 GPU。

# D2RNav 中文 Full 独立构建

对应游戏 3.4.95039，保留键鼠和手柄 HUD 及中央、左上、右上地图。本入口使用相机定位和五幕取种，单独复建中文 Full 的计算与数据基线。三语言四模式及 EXE 请用[整合构建入口](../../docs/project.md)。它不会安装模组、操作存档或发布版本。

## 构建与验证

在仓库根目录运行。完整编译使用 Windows x64、Python 3.11 或更新版本、Windows SDK 10.0.26100.0、系统 D3DCompiler 和项目已有的 `shader_tool.exe`。组装器哈希沿用 [Wayfinder 构建脚本](../../scripts/wayfinder/core/build.py)。在本地准备原版 95039 的 `cs_light_bin_c.bin`、`cs_light_grid_c.bin`、`ps_global_attenuation_p.bin` 和 `ps_ui_p.bin`，放入同一目录。

```powershell
python -B -m unittest tools.bin_full.test_build
python -B tools/bin_full/build.py --native artifacts/vfx-stock-95039/native --assembler artifacts/grid/studio/shader_tool.exe --out artifacts/bin_full
```

已有本版四份成品着色器时，可用 `--shaders <目录>` 跳过编译。输入必须与[验收清单](assets/manifest.json)中对应文件完全相同。脚本只使用 Python 标准库重建其他文件。普通数据测试无需游戏及 GPU。

默认从[公共资源](../../scripts/wayfinder/assets/common.zip)读取 125 项，从 [baseline.zip](assets/baseline.zip) 读取 22 项原版 3.1.0 中文 Full 输入，另有 7 项固定覆盖。遇到多套可用布局时采用[最高匹配难度](../../docs/destinations.md)，不需要楼梯预设。字形来自 [glyphs.bin](assets/glyphs.bin)。使用 `--base` 可指定原始数据压缩包。脚本逐项核验 159 个文件，写入后重新打开压缩包检查路径与内容。修改生产逻辑后，应复核刻意改变的哈希及行为，再更新清单。

| 输出文件 | 使用方式 |
|---|---|
| `D2RNavFinal-95039-zhCN-Full.zip` | 独立目录，启动参数 `-mod D2RNavFinal -txt`，沿用 `savepath="../"` |
| `D2RNav-95039-zhCN-Full.zip` | 供标准目录整合，启动参数 `-mod D2RNav -txt`，保留 `savepath="../"` |

两份包装共享 174 个数据文件，选择其中一份即可。自定义模组若已占用属性编号 368、369，需要同步调整表项与引用。旧探测技能 429 至 441 已无怪物使用。保留原编号，将其专用投射物 742 至 762 映射到原生 `null`。21 份旧灯定义已从构建输入和成品中移除。第三方若主动使用旧版 `sr*` 技能或 `xm*` 投射物，需保留对应资源和映射。

编辑器导出时，光环名称与特殊名称都关闭的配置省略 3 份圣骑士光环覆盖。名称开启时保留完整信号以供文字避让。任何仍须区分普通和精英的配置都保留两路品质信号。只有绘制牛场历史的配置需要扩大单位图集。

## 实现与边界

- [计算着色器](compute/README.md)共用定位、配对和历史逻辑。导航使用 BIN 前表。低、中、高档怪物通常由 Grid 读取两表，极高档通常由 BIN 读取前表。若把全部导航信号只放进尾表，BIN 无法产生那组引导。
- [全局衰减传输](attenuation.hlsl)保留原生光照计算，独立发布导航与怪物两段。[界面](ui/README.md)从 T44 或 T48 选择有效怪物数据，去掉诊断层，保留 HUD 导航。
- [词缀逻辑](compute/monster/history.hlsli)在收到完整且一致的两路信号时更新免疫。已确认的单一光环名称优先保留，空名称可补入。信号缺失时按可信度补偿 56 或 120 毫秒。没有本帧位置时不补词缀。特效叠加和失去身份连续性仍可能影响名称归属。
- [牛场缓存](compute/monster/cow.hlsli)逐只记录步行、传送离开时消失的普通牛，离屏后保留位置。近身或重新观察后清除。牛王类单位还须有品质证据才使用首领图标，其余按普通牛显示。默认隐藏母牛之王的名称，保留首领图标和精英词缀。只有已确认连续位于场景 39 时，才在实时点之外画空心圈。编码 174 专供普通牛使用。环境小动物保留原版灯光、外观和技能。
- [资源转换](resources.py)按[技能和绑定规则](assets/affixes.json)与[灯色表](assets/lights.csv)调整主表和 base，移除旧定位项，保留 151 类可绑定怪物的提前品质判断。粒子仅变更指定半径，标准包和纯导航均不再覆盖八职业 JSON。
- `assets/fixed.zip` 保留两份属性表、三份 HUD 布局、翻译设置和绑定躯干的原始字节，包括混合换行。`assets/lighting.zip` 保存两份参与链接的 Clean 光照过滤 IR，保留各自校验要求的换行格式。这两个压缩包都是构建输入。

**简体中文** · [English](README.en.md)

# D2RNav

《暗黑破坏神 II：重制版》地狱难度导航 MOD。支持 **Windows · 游戏构建 95039 · 高清画面**。无需打开地图即可查看目标方向和小站位置。

**交流反馈 QQ 群 1070676143** · [版本记录](docs/CHANGELOG.md) · [GitHub 发布页](https://github.com/gjy991229/D2RNav/releases/tag/v3.1.0) · [Gitee 国内下载](https://gitee.com/garyi7e/D2RNav/releases/tag/v3.1.0)

## 仓库构建 · [3.1.0](VERSION) · BIN

本分支的十二个 ZIP 和自定义编辑器已采用相机定位、五幕取种和双路径怪物显示。无需覆盖八职业 JSON。沿用原版本号和文件名，未创建新发布。上方发布页保留原版，校验本分支请使用[本地包校验表](packages/SHA256SUMS)。

导航和怪物标记在游戏 UI 层绘制。怪物数据按可用的渲染路径读取，可在四档 VFX 光照间切换。短暂缺失的词缀会尝试补全。破免等实时变化仍可能更新显示。

按导航位置和文字语言**下载一个 ZIP** 即可，无需运行编辑器。简中包默认使用国服松岗译名。

| Mode | 简体中文 · zhCN | English · enUS | 한국어 · koKR |
|---|---|---|---|
| 全屏 | [zhCN · Full](packages/D2RNav-3.1.0-zhCN-Full.zip) | [enUS · Full](packages/D2RNav-3.1.0-enUS-Full.zip) | [koKR · Full](packages/D2RNav-3.1.0-koKR-Full.zip) |
| 小地图 | [zhCN · Map](packages/D2RNav-3.1.0-zhCN-Map.zip) | [enUS · Map](packages/D2RNav-3.1.0-enUS-Map.zip) | [koKR · Map](packages/D2RNav-3.1.0-koKR-Map.zip) |
| 头顶 | [zhCN · Head](packages/D2RNav-3.1.0-zhCN-Head.zip) | [enUS · Head](packages/D2RNav-3.1.0-enUS-Head.zip) | [koKR · Head](packages/D2RNav-3.1.0-koKR-Head.zip) |
| 脚下 | [zhCN · Feet](packages/D2RNav-3.1.0-zhCN-Feet.zip) | [enUS · Feet](packages/D2RNav-3.1.0-enUS-Feet.zip) | [koKR · Feet](packages/D2RNav-3.1.0-koKR-Feet.zip) |

## 安装与切换

1. 退出游戏。若已有 `mods/D2RNav`，先备份并移走旧目录，避免留下旧玩家灯。将所选 ZIP 解压到游戏根目录下的 `mods`。
2. 确认存在 `mods/D2RNav/D2RNav.mpq/modinfo.json`。其中 `.mpq` 是文件夹，保留松散文件。
3. 启动参数统一为 `-mod D2RNav -txt`。更换版本、模式或语言时整体替换目录，避免混用不同包的文件。卸载时移走该目录并移除启动参数。

新版 `modinfo.json` 仅指定模组名。此前用 `savepath` 共享角色的玩家可能看到不同的存档列表，请先备份存档。编辑器不会移动或转换存档。

## 游戏显示

- **全屏**在限定范围内指向画面外的目标，下方避开技能栏。目标进入视口后，菱形可越过指向边界对准目标。
- **小地图**跟随原生地图位置与范围。中央、左上、右上三种位置均对导航标签和标记做了防抖处理。关图时导航和怪物标记一起隐藏。
- **头顶、脚下**将方向与名称集中到人物附近。箭头指向目标，遇到墙壁仍需自行绕行。
- 四种模式的小地图怪物标记随地图显示，包括位置、王冠、首领和词缀。绑定恶魔交给游戏原生显示。

## 排查与反馈

- 加载后可能需要等待定位。开启定位提示后，玩家地图图标下的红色短线表示种子或状态无效，橙色表示尚未定位，蓝色表示当前没有可画目标。
- 反馈时请附包名、区域、分辨率和复现步骤。离线校验无法覆盖所有游戏场景和显卡组合。

[十二包校验值](packages/SHA256SUMS) · [下载编辑器](developer/D2RNavBuilder.exe) · [编辑器与翻译说明](developer/README.md) · [项目构建与验证](docs/project.md)


## 开源范围

Copyright (c) 2026 D2RHub contributors。原创代码与文档沿用 [MIT](LICENSE)。游戏资源、商标、字体及第三方内容的权利归各自权利人，安装包中的相关内容不适用本项目的 MIT 授权。项目与游戏官方无关联。安装需要自备对应游戏。

**简体中文** · [English](README.en.md)

# D2RNav

《暗黑破坏神 II：重制版》导航 MOD。支持 **Windows · 游戏构建 95039 · 高清画面**。无需打开地图即可查看目标方向和小站位置。

普通、噩梦和地狱共用一套推算。部分入口可能对应多个布局，导航会优先选择仍匹配的最高难度，普通和噩梦偶尔可能指错出口。[三难度离线验证](docs/destinations.md)

**交流反馈 QQ 群 1070676143** · [版本记录](docs/CHANGELOG.md) · [GitHub 发布页](https://github.com/gjy991229/D2RNav/releases/tag/v4.1.1) · [Gitee 国内下载](https://gitee.com/garyi7e/D2RNav/releases/tag/v4.1.1)

## [4.1.1](VERSION) · 三语言四模式

修复了部分 DLSS 档位下导航标签消失的问题。切换 DLSS 档位或手动调整渲染比例时无需更换模组。自定义包请用新版编辑器重新导出。

十二个标准包和自定义编辑器均采用相机定位和五幕取种，保留游戏原有的八职业 JSON。升级时请完整替换旧版模组目录。

导航和怪物标记在游戏 UI 层绘制。怪物数据按可用的渲染路径读取，可在四档 VFX 光照间切换。短暂缺失的词缀会尝试补全。破免等实时变化仍可能更新显示。

按导航位置和文字语言**下载一个 ZIP** 即可，无需运行编辑器。简中包默认使用国服松岗译名。

| Mode | 简体中文 · zhCN | English · enUS | 한국어 · koKR |
|---|---|---|---|
| 全屏 | [zhCN · Full](packages/D2RNav-4.1.1-zhCN-Full.zip) | [enUS · Full](packages/D2RNav-4.1.1-enUS-Full.zip) | [koKR · Full](packages/D2RNav-4.1.1-koKR-Full.zip) |
| 小地图 | [zhCN · Map](packages/D2RNav-4.1.1-zhCN-Map.zip) | [enUS · Map](packages/D2RNav-4.1.1-enUS-Map.zip) | [koKR · Map](packages/D2RNav-4.1.1-koKR-Map.zip) |
| 头顶 | [zhCN · Head](packages/D2RNav-4.1.1-zhCN-Head.zip) | [enUS · Head](packages/D2RNav-4.1.1-enUS-Head.zip) | [koKR · Head](packages/D2RNav-4.1.1-koKR-Head.zip) |
| 脚下 | [zhCN · Feet](packages/D2RNav-4.1.1-zhCN-Feet.zip) | [enUS · Feet](packages/D2RNav-4.1.1-enUS-Feet.zip) | [koKR · Feet](packages/D2RNav-4.1.1-koKR-Feet.zip) |

## 安装与切换

1. 退出游戏。若已有 `mods/D2RNav`，先备份并移走旧目录，避免留下旧玩家灯。将所选 ZIP 解压到游戏根目录下的 `mods`。
2. 确认存在 `mods/D2RNav/D2RNav.mpq/modinfo.json`。其中 `.mpq` 是文件夹，保留松散文件。
3. 启动参数统一为 `-mod D2RNav -txt`。更换版本、模式或语言时整体替换目录，避免混用不同包的文件。卸载时移走该目录并移除启动参数。

四种模式和编辑器导出的 `modinfo.json` 均保留 `"savepath": "../"`，与原版共享角色目录。更新前请备份存档。编辑器不会移动或转换存档。

## 游戏显示

- **全屏**在限定范围内指向画面外的目标，下方避开技能栏。目标进入视口后，菱形可越过指向边界对准目标。
- **小地图**跟随原生地图位置与范围。中央、左上、右上三种位置均对导航标签和标记做了防抖处理。关图时导航和怪物标记一起隐藏。
- **头顶、脚下**将方向与名称集中到人物附近。箭头指向目标，遇到墙壁仍需自行绕行。
- 四种标准包的导航标签、箭头和怪物标记均按编辑器原尺寸的 80% 绘制，怪物投影比例保持 100%。
- 标准包显示召唤者、尼拉塞克和罗达门特的指路。仅隐藏血鸦、女伯爵、安达莉尔、母牛之王和墨菲斯托的导航箭头与标签，保留区域入口与实时怪物标记。编辑器默认显示全部预设导航目标。红门六首领没有预设导航点。
- 四种模式的小地图怪物标记随地图显示，包括位置、王冠、首领和词缀。绑定恶魔交给游戏原生显示。词缀和免疫均为空时不显示“无｜无”及其底板，保留皇冠和有效的光环名称。
- 简中默认用单字标出 21 类特殊怪物。「冥」「鬼」「月」带红色缠绕框。[编辑器](developer/README.md)支持改名、调整显隐和配色，也可以关闭全部怪物显示，单独导出导航。
- 牛场默认隐藏“牛”字。确认品质的牛王显示金角红标和有效词缀，普通随从显示圆点。步行或传送离开时，浅紫色空心圈标出普通牛最后出现的位置。离开地图显示范围后仍保留记录，折返后由实时观察刷新，读图或换区后清空。空心圈无法确认牛是否仍在原处或存活。

## 排查与反馈

- 加载后可能需要等待定位。Pixel1024 标准包仅在异常时显示红点。编辑器启用详细状态后，还可用橙色表示尚未定位、蓝色表示暂无可画目标。四种模式均使用原版地图图标。
- 反馈时请附包名、区域、分辨率和复现步骤。离线校验无法覆盖所有游戏场景和显卡组合。

[十二包校验值](packages/SHA256SUMS) · [下载编辑器](developer/D2RNavBuilder.exe) · [编辑器与翻译说明](developer/README.md) · [项目构建与验证](docs/project.md)


## 开源范围

Copyright (c) 2026 D2RHub contributors。原创代码与文档沿用 [MIT](LICENSE)。游戏资源、商标、字体及第三方内容的权利归各自权利人，安装包中的相关内容不适用本项目的 MIT 授权。项目与游戏官方无关联。安装需要自备对应游戏。

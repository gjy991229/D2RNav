# D2RNav 样式生成器 · 仅供 MOD 作者使用

**玩家请前往[下载与安装](../README.md)选一个成品 ZIP。** 安装和运行 MOD 都无需启动生成器。

[**D2RNavBuilder.exe**](D2RNavBuilder.exe) 内置生成 D2RNav **2.2.1** 三种模式所需的资源，适配游戏构建 **95039**。把这一个文件交给其他 MOD 作者，就能离线预览和生成完整的自定义 MOD。[SHA256SUMS](SHA256SUMS) 只校验这个 EXE。第三方声明见 [NOTICE.txt](NOTICE.txt) 和窗口内的“关于”。

请从仓库的 `developer/` 目录单独下载 EXE，或用 Git 克隆仓库。玩家发行附件和通过 `git archive` 导出的源码包均不包含此程序。

## NavWatch 独立导出

在窗口左上方选择 **NavWatch**。此入口使用独立配置，保留原来的 D2RNav 编辑器。输出为松散目录，请选择游戏的 mods 文件夹或空目录作为父目录。已有同名目录时不会覆盖。全屏测试参数为 `-mod NavWatchFullLoad -txt`。

- 全屏可分别调节水平、垂直范围（10% 至 100%），底部预留（0 至 440，按 1080p 等比换算），开关目标文字和地图状态提示。
- 小地图可选跟随地图开关或指定关图后的显示位置。头顶、脚下可选七档垂直偏移。
- 范围图仅示意位置。可单独导入和保存 JSON 配置。命令行用法为 `D2RNavBuilder.exe --navwatch 配置.json 输出父目录`。
- 构建此版 EXE 前需先按 [NavWatch 构建说明](../tools/grid/README.md) 生成内置资源。完整输出与 SHA-256 校验方法见 [独立生成器对照](../tools/grid/check_builder.py)。

| 交给谁 | 需要的文件 |
| --- | --- |
| 制作新样式的 MOD 作者 | 单独的 `D2RNavBuilder.exe`。无需另下成品包、源码或翻译表 |
| 接手已有样式的作者 | 另附该样式的 `.display.json`。如使用自备字体，接手者还需准备相同字体 |
| 使用自定义样式的玩家 | 只发导出的 MOD ZIP，注明模式、语言和启动参数。生成器、配置、字体和预览图留在开发端 |

2.2.1 已纳入边缘版标签避让修复。请用当前 EXE 重新导出已有的边缘版配置。[查看导出验证记录](validation-2.2.1.json)

## 默认配置与正式包

“恢复默认”使用正式版的 21px 单行文字和 72% 黑色底板。边缘版沿用 M 的中央投影，1920 × 1080 时默认范围为 856 × 506 像素。三种模式均无需打开小地图。

导出的 ZIP 和[仓库成品](../packages/)使用相同的模式名、安装目录和启动参数。**同一模式一次只安装一种样式**，替换前备份并移走旧目录。需要恢复仓库成品时，重新安装对应的成品 ZIP。

在同一构建环境中，默认导出的 ZIP 与对应正式包的 SHA-256 一致。更换系统字体文件或编译器版本可能影响跨机器复现。发布自定义包时请为导出的文件单独计算校验值，保留配置以便日后修改。生成器不会从已编译的 ZIP 还原配置。

![边缘版选择国服松岗后的桌面预览](preview.png)

## 第一次使用

1. 在 Windows 10 / 11 x64 上双击 EXE。无需安装 Python、Visual Studio、Windows SDK 或游戏，也无需下载源码、运行浏览器或启动服务。启动时会在用户临时目录解包，正常退出时清理。
2. 选择 **边缘、头顶、脚下** 和预览分辨率。在“导航语言”中选择简中短名、简体中文、**国服松岗**、繁體中文、English 或 한국어。新建配置和恢复默认都使用国服松岗，已保存的配置保留原语言。
3. 在网格上拖动位置。红框表示游戏窗口，边缘版金色框表示导航范围，可拖动边角缩放。范围和地图开关互相独立。用“布局”和“外观”调节尺寸、文字、标记、透明度和底板，点击下方色块更改分类颜色。辅助框只在编辑时显示。
4. 打开 **目标管理**，搜索目标并修改名称、颜色或勾选隐藏。也可导入[游戏格式翻译 JSON](../tools/display/examples/game-translation.json)，核对匹配结果后采用。点击“应用并预览”返回。预览用六个目标展示样式。可编辑的 160 项里包含仅用于展示首领样式的迪亚波罗。
5. **保存配置** 将当前模式的布局和各语言改名写入 `.display.json`。三个模式分别保存。切换语言会保留原语言的编辑。建议把配置和导出的 ZIP 放在项目外的工作目录，按版本或语言分目录保存。
6. 等到预览显示“已更新”，点击 **导出 MOD**。生成器会用完整字库重绘、比对预览并检查包内文件。导出完成后按[安装说明](../README.md)使用。

| 模式 | 默认导出文件 | 对应启动参数 |
| --- | --- | --- |
| 边缘 | `D2RNavEdge.zip` | `-mod D2RNavEdge -txt` |
| 头顶 | `D2RNavHead.zip` | `-mod D2RNavHead -txt` |
| 脚下 | `D2RNavFeet.zip` | `-mod D2RNavFeet -txt` |

## 译名和生成范围

- **国服松岗**与默认成品共用 [sgCN 译名表](../config/locales/sgCN.json)，例如“萝格营地”“黑色荒地”“残破神殿”。[译名来源与映射](../tools/display/TRANSLATIONS.md)列有补译和共用游戏键的处理方式。
- 每份 MOD 只编译选中的一种导航语言。切换游戏语言不会改变已生成的标签。每个名称最多 40 个独立字符，当前字库最多 320 种字符，长名称自动启用宽度适配。缺字或超出安全范围时会提示调整。
- 导出只替换显示用的 Resolve 像素着色器。按编号隐藏会影响当前模式下所有区域的同编号目标。区域识别、目标坐标和导航计算沿用原包。需要按区域筛选或重排目标时，使用[源码构建配置](../config/README.md)。
- 生成器内置的基准版本不会随游戏、仓库或本地安装的 MOD 自动更新。升级导航核心后，请使用与新版本匹配的生成器，再导入原配置并核对预览。
- 预览使用本机 Direct3D 11 离屏渲染，显示着色器由 Windows 自带的 `d3dcompiler_47.dll` 编译。若显卡预览不可用，可在 PowerShell 里先执行 `$env:D2RNAV_DISPLAY_WARP = "1"`，再运行 `.\D2RNavBuilder.exe` 使用软件渲染。
- 默认字体为 Windows 微软雅黑，韩文自动锁定 Malgun Gothic。缺少字体时请安装对应 Windows 补充字体。自备字体可放入 EXE 同级的 `fonts\` 后重启。跨电脑复用配置时需要相同字体。EXE 不捆绑系统字体。

## 批量导出和自检

在此目录打开 PowerShell。下面的导出示例使用已保存的配置，输出目录须已存在。文件名可自行指定，包内模式由配置决定。

```powershell
$job = Start-Process .\D2RNavBuilder.exe -ArgumentList '--export ".\Edge.display.json" ".\D2RNavEdge.zip"' -WindowStyle Hidden -Wait -PassThru
$job.ExitCode

$test = Start-Process .\D2RNavBuilder.exe -ArgumentList '--self-test ".\report.json"' -WindowStyle Hidden -Wait -PassThru
$test.ExitCode
```

返回码 0 表示命令成功。自检逐一生成三种模式和六套名称，比较快速预览、完整字库和从 ZIP 回读的渲染结果，只写出 JSON 报告。若未安装 Malgun Gothic，报告会标明跳过韩文。检查结果时同时查看返回码和报告中的 `skipped` 字段。

## 仅维护生成器时需要的环境

源码在 [tools/display/](../tools/display/README.md)，桌面入口为 [desktop.py](../tools/display/desktop.py)。重打 EXE 时使用 Windows x64、带 Tcl/Tk 的 Python 3.10.10、Pillow 9.5.0、PyInstaller 5.11.0、pyinstaller-hooks-contrib 2023.3，以及用于预编译离屏预览程序的 MSVC 和 Windows SDK。在仓库根目录运行以下命令。

```powershell
python -B -X utf8 tools/display/build_exe.py --test
python -B -X utf8 tools/display/build_exe.py
python -B -X utf8 tools/display/verify_exe.py
```

第一条只核对基准包并准备构建输入。第二条还会构建单文件 EXE、审计内置资源、更新本目录的程序、声明和摘要。中间文件写入 `artifacts/developer-build/`。基准包更新后须重新核对着色器接口、版本和清单摘要，再构建、运行自检并复核[离线测试](../tools/display/VALIDATION.md)。

第三条命令在本机重编译两种计算内核，使用 Windows SDK FXC 构建参照包，调用独立 EXE 和源码生成器分别导出。对照组包括默认、改名、英文、韩文和综合修改。运行前需准备[原生构建环境](../docs/project.md)和两种系统字体。结果写入 `artifacts/builder-check-2.2.1/hashes.json`。

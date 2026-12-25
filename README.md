<p align="center">
  <img src="docs/images/sky-header.jpg" width="100%" alt="时地星图 · Shanghai · 2024-01-01 · 20:00 UTC+8">
</p>

<h1 align="center">时地星图</h1>

<p align="center">
  <strong>选一个值得记住的时刻，把那一晚的星空挂在墙上。</strong><br>
  输入时间和地点，在桌面应用或本机浏览器中计算星位、搭配颜色、写下寄语，导出可以装框的星图。
</p>

<p align="center">
  <a href="https://github.com/SkyBridgeM/time-place-star-map/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/SkyBridgeM/time-place-star-map/actions/workflows/ci.yml/badge.svg?branch=main"></a>
  <img alt="Python 3.12–3.14" src="https://img.shields.io/badge/Python-3.12%E2%80%933.14-19635a?labelColor=102c30">
  <a href="#print"><img alt="PDF · SVG · PNG" src="https://img.shields.io/badge/Export-PDF%20%C2%B7%20SVG%20%C2%B7%20PNG-19635a?labelColor=102c30"></a>
  <a href="LICENSE"><img alt="MIT License" src="https://img.shields.io/badge/License-MIT-c09952?labelColor=102c30"></a>
</p>

<p align="center">简体中文 &nbsp; / &nbsp; <a href="README.en.md">English</a></p>

<p align="center">
  <a href="https://github.com/SkyBridgeM/time-place-star-map/archive/refs/heads/main.zip"><strong>↓ 下载源码</strong></a> &nbsp; · &nbsp;
  <a href="#start">快速启动</a> &nbsp; · &nbsp;
  <a href="#skill">Agent Skill</a> &nbsp; · &nbsp;
  <a href="#studio">制作星图</a> &nbsp; · &nbsp;
  <a href="#print">打印指南</a> &nbsp; · &nbsp;
  <a href="CHANGELOG.md">版本记录</a>
</p>

---

## 下载 macOS 桌面版（Apple Silicon）

在 [GitHub Releases v1.9.0](https://github.com/SkyBridgeM/time-place-star-map/releases/tag/v1.9.0) 的 Assets 中下载 **StarMap Studio_1.9.0_aarch64.dmg**。打开镜像，将 **StarMap Studio.app** 拖到「应用程序」。无需另装 Python，首次出图需联网下载并校验天文数据。

> [!WARNING]
> **当前为未签名开源构建，未经 Apple Developer ID 签名或公证。** 请先确认下载来源，并核对发布说明中的 DMG SHA-256。若 macOS 阻止打开，且你信任已核验的副本，可在终端运行以下命令，清除该应用的隔离标记及其他扩展属性，再重新打开。

```sh
xattr -cr "/Applications/StarMap Studio.app"
```

**Windows** 安装包计划在后续版本补齐。目前仍支持[安装和启动脚本](#start)及 [Python 命令行](#skill)。

### 在本地构建 2.0.0 桌面版

本分支的 Apple Silicon 桌面版直接链接 Rust 核心，支持八版式和十二套配色。旧版浏览器与 Python 命令行仍保留。桌面端沿用 1.4 项目格式，已有四组色槽的项目会补上新版式原色。首次使用可点击「下载天文数据」，字体包在「文字与星空」中单独下载。只有点击「在线搜索」才会把输入的地名发给 OpenStreetMap。

安装 Xcode 命令行工具、Rust stable（含 rustfmt 和 Clippy）、Tauri CLI 2。没有 cargo-tauri 时脚本使用 npx 调用 CLI 2.13.1。Rust 测试需要已校验的天文数据与中文字体缓存。空缓存可先从仓库根目录执行以下命令，在本地应用中下载资源。

```sh
cd desktop
cargo run --release --locked
```

回到仓库根目录运行 `scripts/build_macos_v2.sh`。脚本检查两个 Cargo 工程，打包、临时签名并校验 DMG。产物在 `desktop/target/release/bundle/{macos,dmg}`。构建及应用运行均不依赖 Python。当前为本地测试版本，未做 Developer ID 签名或公证。

[桌面验收记录](docs/V20_M2_DESKTOP_REPORT.md)说明了如何用独立的外部脚本运行三轮 DMG 验收。正式构建关闭 Cargo 的 `acceptance` 功能。

## 同一片星空，四种版式

![上海星图的四款设计样张](docs/images/shanghai-designs.png)

<p align="center"><sub>SHANGHAI &nbsp; ✦ &nbsp; 31.23° N &nbsp; 121.47° E &nbsp; ✦ &nbsp; 2024.01.01 &nbsp; 20:00 UTC+8</sub></p>

从左到右，**Museum** 用星座版画衬托星空，**Editorial** 用大字标题和朱红色圆盘突出城市，**Celestial** 让银河穿过深蓝夜空，**Archive** 则保留了观测图的细密刻度。

<a id="start"></a>

## 01 &nbsp; 启动网页工作室

精简版 Debian/Ubuntu 环境需先安装 Skia 运行库和字体，可运行 `sudo apt-get install libegl1 libgl1 libfontconfig1 fonts-dejavu-core fonts-noto-cjk`。

安装 Python 3.12–3.14，解压源码后打开项目文件夹。首次安装和首次生成星图时请保持联网，程序需要下载依赖和天文数据。

| 系统 | 首次安装 | 每次启动 |
| --- | --- | --- |
| macOS | 双击 `Setup Star Map.command` | 双击 `Start Star Map.command` |
| Windows | 双击 `Setup Star Map.bat` | 双击 `Start Star Map.bat` |
| Linux | `bash setup-star-map.sh` | `bash start-star-map.sh` |

启动后保留终端窗口。如果浏览器没有自动打开，请访问终端显示的本机地址。若 macOS 提示脚本没有执行权限，在项目目录运行 `chmod +x "Setup Star Map.command" "Start Star Map.command"`。

**首次启动自动选源**　双击启动即可。星历、星表和星座数据分别测速，优先使用有效的本地缓存。缺少数据时，应用并发读取候选站的一小段文件，按首字节延迟和传输速度估算下载时间。北京 China-VO 使用 HTTP，速度接近时优先 HTTPS。所有数据均通过固定 SHA-256 校验后才写入缓存。

如需跳过测速并固定大陆优先顺序，可在项目目录运行 `TPSM_MIRROR=cn bash start-star-map.sh`（macOS / Linux）。Windows 命令提示符先运行 `set TPSM_MIRROR=cn`，再运行 `"Start Star Map.bat"`。[测速、回退和离线使用](references/astronomy.md#data-mirrors)

<a id="studio"></a>

## 02 &nbsp; 制作第一张星图

首页是可编辑的上海示例。想先看看效果，可以直接在「设计」中切换版式和配色。

![工作室四版对比，同一时刻的上海外滩](docs/images/studio-1.5.png)

1. 点击「新建」，在「时间与地点」填写观测地的当地日期和时间。点击年月日或时分秒可展开快选，也可以直接输入，或在选中的输入框上滚动微调。
2. 输入地名，默认优先离线检索内置常用城市（不联网），区分同名城市并自动带入经纬度与 IANA 时区；未命中时可手动输入坐标，或按需点击「联网查询 OpenStreetMap」。遇到夏令时结束时重复出现的时刻，按 UTC 偏移量选择。
3. 点击「生成星图」。在「文字与星空」修改标题、寄语或印刷地名，停笔后自动更新。修改观测时间、地点或星空细节后，再点「生成星图」。
4. 在「设计」调整成品尺寸和配色。点预览下方的「四版对比」，选择缩略图继续编辑。各版分别保留配色，共用文案和印刷设置。点击「保存项目」保存 `.starmap`，下次用「打开」继续编辑。生成预览不会自动保存项目。

**四种版式各有 12 套配色**，新增琥珀、黛紫、霜蓝、苔绿、落日和鎏金。可查阅[完整色板与配置名](references/design.md)。

**寄语最多 160 字、三行**。按回车手动换行，也可以让工作室自动平衡行长。保存项目及导出 PNG、PDF、SVG 时都会保留手动换行。标题、印刷地名或寄语在成品上小于 8 pt 时，请缩短对应文字或增大成品尺寸。白天的星图表示地平线以上的恒星位置，日光下通常肉眼不可见。

### 装框和印刷语言

点击预览下方的「装框」，在「设计」中换黑框、白框、胡桃木或原木，选择深浅墙面，调整单边卡纸宽度（0–100 mm）。外框宽高分别等于成品宽高加两倍的卡纸与框条宽度，框条按 18 mm 模拟。常用尺寸共用墙面比例，超大尺寸会缩放以容纳整框。点击「印刷稿」返回裁切预览。项目会记住装框设置，PNG、PDF 和 SVG 都不含框墙或卡纸。

![悉尼双语作品的胡桃木装框预览](docs/images/studio-1.7.png)

「文字与星空」可选择经典、中文、英文或中英双语。日期、方位、星名、图例及解读随版式和语言变化。自填地名、标题和寄语不翻译。经典模式保留原版文字风格及中文解读。英文星座名使用国际通用拉丁名。Studio 操作界面保持中文。

Museum 新项目默认启用「扩充版画」，旧项目保留原四幅图案。新增狮子、天琴、金牛、天蝎、船底、孔雀、凤凰、剑鱼和天鹰。扩充模式根据地平线上至少三颗参与连线的星定位，绘制时为图注留白，靠边或相撞时缩小、向内微调或省略。图案为装饰，恒星仍按实际投影绘制。可分别关闭版画或名称。

**中文排版**　Museum 用粗宋标题和常规宋体，Editorial 用特粗宋标题配黑体，Celestial 用楷体标题配细宋，Archive 用中黑标题配常规和细黑。拉丁字母沿用各版西文字体。程序按字符查找本机字体，优先使用宋体、楷体、苹方、微软雅黑或思源与 Noto CJK 系列。缺字时按提示换字或安装字体后重启。应用内置七款西文字体，可在「文字与星空」切换四种字体预设，或按需下载并校验七款中文字体。更新字体后会自动重排，校验失败时可重试。保存的项目文件不嵌入字体，跨设备打开可能重新排版。如需固定字形，请保留导出文件，并确认所用字体许可适合预期用途。

**缓存和兼容性**　桌面版保留当前观测的八版画面，浏览器版保留四版画面。浏览器服务进程内最多缓存 8 组星位，按 UTC 时刻、经纬度、时区、重复时刻和天文数据文件状态区分。切换版式仍需绘制各自的背景。更新本地数据后重新打开项目，退出服务可清空内存缓存。项目格式沿用 1.4，可打开 1.4.0–1.9.0 项目。

### 那一天的天空

点「解读」查看当地时刻的太阳、月相、地平线上方的水金火木土和最多三颗有名称的亮星。星盘北上东左，方位角从正北向东量。亮星按内置名称表中的星等选取。图例跟随版式和开关变化，隐藏日月符号仍可查询它们的位置。

![上弦月与工作室解读](docs/images/studio-1.6.png)

PDF 默认一页。勾选「PDF 附第二页解读与图例」或在配置的 `print` 下设置 `reading_page: true`，两页共用成品尺寸和出血。解读页使用固定浅底，跟随印刷语言。含中文的内容需要本机中文字体。PNG 和 SVG 只含纪念画。

- [Skyfield 月相](https://rhodesmill.org/skyfield/almanac.html#phases-of-the-moon)按地心月球与太阳的黄经差计算。本应用在 0°、90°、180°、270° 各自前后 6° 内标为新月、上弦、满月、下弦，其余分为蛾眉、盈凸、亏凸和残月。受照比例和朝向使用当地视位置。放大的月盘不模拟月食、地照或遮挡。
- 太阳和月球中心高度 ≥ 0° 才可绘入星盘。太阳中心高度 ≥ 0° 为白昼，依次以 −6°、−12°、−18° 为民用、航海、天文晨昏的下限，低于 −18° 为夜间。高纬按当地整日的太阳高度极值判定极昼、极夜，极夜仍可能有晨昏。采用[美国海军天文台的晨昏角度](https://aa.usno.navy.mil/faq/RST_defs)，不计折射和太阳半径，边界会与日出日落表有差异。

<a id="print"></a>

## 03 &nbsp; 从屏幕到相框

**先选相框，再定尺寸。** 在「设计」中选择 A4 至 A1、20 × 30 cm 至 60 × 90 cm 等常用规格，或按相框内尺寸自定义宽高。

| 用途 | 格式 | 交付前检查 |
| --- | --- | --- |
| 送印 | PDF | 确认成品尺寸。若印厂要求出血，勾选「四周预留裁切边 3 mm」 |
| 后期排版 | SVG | 文字已转为轮廓，版画和银河纹理含位图。可选 3 mm 裁切边 |
| 分享预览 | PNG | 长边 4000 像素，画面已裁切 |

工作室导出 RGB 文件。以 A2 为例，成品为 420 × 594 mm，四周各加 3 mm 后文件为 426 × 600 mm。预览始终显示裁切后的画面。

<a id="skill"></a>

## 04 &nbsp; Agent Skill

**一句话生成星图，无需启动网页或安装浏览器。** 将完整项目目录 `time-place-star-map` 放到智能体支持的技能目录，或在工作区中让它读取 [SKILL.md](SKILL.md)。宿主需要支持本地 Python 脚本和文件交付。

> 做一张 2024 年 1 月 1 日晚上 8 点上海的星图，用深蓝色银河版式，给我 A3 打印 PDF。

安装 Python 3.12–3.14，在项目根目录激活虚拟环境。首次使用时安装依赖，用[示例配置](examples/example-config.yaml)试做一张图。

```sh
python -m pip install -r requirements.txt
python scripts/generate.py --config examples/example-config.yaml --output output/Shanghai
```

默认只生成 `output/Shanghai.png`。送印时加 `--format pdf`，需要两份时用 `--format both`。也可以把 `--config` 指向工作室保存的 `.starmap` 文件。再次生成时换一个文件名，已有文件不会被覆盖。首次出图需联网下载天文数据。旧版工作室用户请重新运行安装脚本以更新依赖。

[版式与配色](references/design.md) · [地点与时间](references/astronomy.md) · [尺寸与裁切](references/print.md)

---

## 深入了解

[本地运行 Studio 回归与 CI 检查](docs/studio-qa.md)

<details>
<summary><strong>星位如何计算？哪些数据会联网？</strong></summary>

星位通过 Skyfield、JPL 星历和 Hipparcos 星表计算。白天的星图也会显示地平线以上的恒星。天气、地形遮挡、光污染和日光对肉眼观测的影响不在计算范围内。星座版画和银河纹理是装饰元素。

应用会在读取前校验 DE440s、Hipparcos 和 Stellarium 的 SHA-256。下载失败或内容不符时自动切换来源，只有通过校验的新文件才会替换旧缓存。三份文件齐备后，使用固定坐标和时区可离线生成常用年代的星图。

工作室默认离线查询。只有点「在线搜索」才会将当前查询文字发送给 Nominatim。命令行读取无坐标的普通配置时默认查本地库，显式传入 `--online` 才使用在线服务。Python 查询用 `mode="online"`，导出用 `online=True`。旧参数 `auto` 现在只查本地库。已保存的项目须有确认的坐标。2.0 桌面版通过进程内 IPC 工作。旧版浏览器服务默认监听 `127.0.0.1`，请勿直接暴露到公网。

</details>

代码采用 [MIT 许可](LICENSE)。第三方星表、星历和图像资源的来源及使用条件见[第三方资源说明](THIRD_PARTY_NOTICES.md)。

<p align="center"><a href="#start">↑ &nbsp; 返回快速启动</a></p>

<p align="center">
  <img src="docs/images/sky-header.jpg" width="100%" alt="时地星图 · Shanghai · 2024-01-01 · 20:00 UTC+8">
</p>

<h1 align="center">时地星图</h1>

<p align="center">
  <strong>选一个值得记住的时刻，把那一晚的星空挂在墙上。</strong><br>
  输入时间和地点，在纯 Rust 桌面应用中计算星位、切换八款版式与十二套配色、写下寄语，导出可以装框送印的星图。
</p>

<p align="center">
  <a href="https://github.com/SkyBridgeM/time-place-star-map/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/SkyBridgeM/time-place-star-map/actions/workflows/ci.yml/badge.svg?branch=main"></a>
  <img alt="Rust · Tauri 2" src="https://img.shields.io/badge/Desktop-Rust%20%C2%B7%20Tauri%202-19635a?labelColor=102c30">
  <a href="#print"><img alt="PDF · SVG · PNG" src="https://img.shields.io/badge/Export-PDF%20%C2%B7%20SVG%20%C2%B7%20PNG-19635a?labelColor=102c30"></a>
  <a href="LICENSE"><img alt="MIT License" src="https://img.shields.io/badge/License-MIT-c09952?labelColor=102c30"></a>
</p>

<p align="center">简体中文 &nbsp; / &nbsp; <a href="README.en.md">English</a></p>

<p align="center">
  <a href="https://github.com/SkyBridgeM/time-place-star-map/releases/tag/v2.0.0"><strong>↓ 下载 macOS 2.0.0</strong></a> &nbsp; · &nbsp;
  <a href="#editions">八款版式</a> &nbsp; · &nbsp;
  <a href="#studio">制作星图</a> &nbsp; · &nbsp;
  <a href="#print">打印指南</a> &nbsp; · &nbsp;
  <a href="#skill">CLI &amp; Skill</a> &nbsp; · &nbsp;
  <a href="CHANGELOG.md">版本记录</a>
</p>

---

## 下载 macOS 桌面版（Apple Silicon · v2.0.0）

在 [GitHub Releases v2.0.0](https://github.com/SkyBridgeM/time-place-star-map/releases/tag/v2.0.0) 的 Assets 中下载 **StarMap Studio_2.0.0_aarch64.dmg**（仅 **16.08 MiB**）。打开镜像，将 **StarMap Studio.app** 拖到「应用程序」即可使用。

- **纯 Rust 单进程架构**：v2.0.0 彻底移除了 Python 运行时、PyInstaller 与本地回环 HTTP 服务，桌面包从 62.2 MiB 瘦身至 **16.08 MiB**（单一 Mach-O 二进制），启动更快、空闲内存直接腰斩。
- **八款版式 × 十二套配色**：在既有四版基础上新增 **Folio 活版典籍**、**Oriental 东方素笺**、**Horizon 天际**、**Meridian 子午**四款纯矢量版式。
- **原生中英双语界面**：顶栏一键切换 `EN / 中文`，首次自动跟随系统语言，窗口标题与 macOS 顶部菜单栏同步切换。
- **完全兼容旧项目**：沿用 `schema_version: "1.4"`，可直接打开并编辑 1.4–1.9 保存的 `.starmap` 项目文件。

> [!WARNING]
> **当前为未签名开源构建，未经 Apple Developer ID 签名或公证。** 请先确认下载来源，并核对发布说明中的 DMG SHA-256。若 macOS 阻止打开，且你信任已核验的副本，可在终端运行以下命令，清除该应用的隔离标记及其他扩展属性，再重新打开。

```sh
xattr -cr "/Applications/StarMap Studio.app"
```

**Windows** 安装包计划在后续版本补齐（2.0.0 已完成纯 Rust 核心与跨平台内嵌时区库迁移）。目前 Windows / Linux 用户仍可使用[网页工作室脚本](#start)或 [命令行 / Agent Skill](#skill)。

### 在本地构建 2.0.0 桌面版

安装 Xcode 命令行工具、Rust stable（含 `rustfmt` 和 `clippy`）、Tauri CLI 2（未装 `cargo-tauri` 时脚本自动通过 `npx` 调用 `@tauri-apps/cli@2.13.1`）。Rust 测试需要已校验的天文数据与中文字体缓存；空缓存可先从仓库根目录运行 `cd desktop && cargo run --release --locked` 在应用内下载资源。

```sh
./scripts/build_macos_v2.sh
```

脚本会校验 `rust/` 与 `desktop/` 两个 Cargo 工程，构建单 Mach-O `.app`，临时签名并生成校验通过的 `.dmg`（产物位于 `desktop/target/release/bundle/{macos,dmg}`），构建与运行均零 Python 依赖。详细实测数据见 [2.0.0 桌面验收报告](docs/V20_M2_DESKTOP_REPORT.md) 与 [M1 核心报告](docs/V20_M1_REPORT.md)。

<a id="editions"></a>

## 同一片星空，八种版式

### 经典四版：Museum · Editorial · Celestial · Archive

![上海星图的四款经典版式](docs/images/shanghai-designs.png)

<p align="center"><sub>SHANGHAI &nbsp; ✦ &nbsp; 31.23° N &nbsp; 121.47° E &nbsp; ✦ &nbsp; 2024.01.01 &nbsp; 20:00 UTC+8</sub></p>

从左到右，**Museum** 用古典星座版画衬托星空，**Editorial** 用大字标题和朱红色圆盘突出城市，**Celestial** 让 5050² 银河穿过深蓝夜空，**Archive** 保留精密天文观测图的网格刻度与黄道线。

### 2.0 新增四版：Folio · Oriental · Horizon · Meridian

![2.0 新增四款纯矢量版式与配色示例](docs/images/v2-new-editions.jpg)

<p align="center"><sub>SYDNEY &nbsp; ✦ &nbsp; 33.86° S &nbsp; 151.21° E &nbsp; ✦ &nbsp; 2024.07.18 &nbsp; 21:00 UTC+10</sub></p>

- **Folio（活版典籍）**：首个白纸墨星版式，粗细三层活版墨环配朱砂/钴蓝黄道点睛、虚线天赤道与底部双栏出版牌记（含墨印月相章）。
- **Oriental（东方素笺）**：宣纸朱墨竖排中文大标题、朱砂方印与日期月相题跋；切换纯英文或长标题时自动回退为优雅横排。
- **Horizon（天际）**：深夜上屏与暖纸下屏的双色破界构图，巨大星盘带留白切边跨过地平线，12 套配色天然出撞色海报。
- **Meridian（子午）**：打破中轴对称的瑞士构成主义海报，右上星盘被朱红/鎏金子午线贯通全幅，底部左右分栏排布标题与观测日志。

<a id="studio"></a>

## 01 &nbsp; 使用桌面工作室

打开应用即可看到可编辑的示例星图。点右上角 **`EN / 中文`** 可随时切换界面语言与原生菜单栏。

![StarMap Studio 2.0.0 桌面端八版式界面](docs/images/studio-2.0.png)

1. 点击「新建」，在「时间与地点」填写观测地的当地日期和时间。点击年月日或时分秒可展开快选，也可以直接输入，或在选中的输入框上滚动微调。
2. 输入地名，默认优先离线检索内置常用城市（不联网），区分同名城市并自动带入经纬度与 IANA 时区；未命中时可手动输入坐标，或按需点击「在线搜索 · OpenStreetMap」。遇到夏令时结束时重复出现的时刻，按 UTC 偏移量选择。
3. 点击「生成星图」。在「文字与星空」修改标题、寄语或印刷地名，停笔后自动更新。修改观测时间、地点或星空细节后，再点「生成星图」。
4. 在「设计」调整成品尺寸、装框预览和 12 套配色。点预览下方的「八版对比」，在同一界面横览八款版式缩略图并点选继续编辑。点击「保存项目」保存 `.starmap`，下次用「打开」或直接双击文件恢复。

**八款版式各有 12 套配色**（原色、松烟、青花、陶红、葡萄酒、黑白、琥珀、黛紫、霜蓝、苔绿、落日、鎏金），共 96 组内置方案，并支持逐槽位自定义十六进制色值。可查阅[完整色板与配置名](references/design.md)。

**寄语最多 160 字、三行**。按回车手动换行，也可以让工作室自动平衡行长（优先在中文停顿标点处断行）。保存项目及导出 PNG、PDF、SVG 时都会保留手动换行。标题、印刷地名或寄语在成品上小于 8 pt 时会自动提示，防止印刷字号过小。

### 装框、印刷语言与中文字体

点击预览下方的「装框」，在「设计」中换黑框、白框、胡桃木或原木，选择深浅墙面，调整单边卡纸宽度（0–100 mm）。框、卡纸与墙面仅供预览，PNG、PDF 和 SVG 导出均为纯印刷稿。

![悉尼双语作品的胡桃木装框预览](docs/images/studio-1.7.png)

「文字与星空」支持切换**印刷语言**（经典、中文、English、中英双语）与**四种字体气质**（版式默认、古籍书刊、诗意手书、现代极简）。应用内置七款开源西文字体，并在「文字与星空」提供七款开源中文字体的三路并发下载与 SHA-256 校验，下载完成后自动热刷新排版，无需重启。所有导出文字均转为矢量轮廓路径，避免印厂缺字或跑版。

### 那一天的天空（可选第二页解读）

点「解读」查看当地时刻的太阳、月相、地平线上方的水金火木土和最多三颗亮星。星盘北上东左，方位角从正北向东量，图例随版式与开关动态更新。

![上弦月与工作室解读](docs/images/studio-1.6.png)

PDF 默认一页。勾选「PDF 附第二页解读与图例」或在配置中设置 `print.reading_page: true`，两页共用成品尺寸与出血，显式写入 `MediaBox`、`BleedBox`、`TrimBox` 与 `/PrintScaling /None`。

- 月相按地心月球与太阳的视黄经差计算，0°、90°、180°、270° 各自前后 6° 内标为新月、上弦、满月、下弦，其余分为蛾眉、盈凸、亏凸和残月；月盘受照比例与朝向角使用站心视位置。
- 太阳高度以 0°、−6°、−12°、−18° 分隔白昼、民用/航海/天文晨昏与夜间（不计大气折射与太阳视半径）；高纬按当地整日太阳高度极值判定极昼与极夜。

<a id="print"></a>

## 02 &nbsp; 从屏幕到相框

**先选相框，再定尺寸。** 在「设计」中选择 A4 至 A1、20 × 30 cm 至 60 × 90 cm 等常用规格，或按相框内尺寸自定义宽高（宽 180–800 mm，高 ≤ 1200 mm，宽高比 0.60–0.80）。

| 用途 | 格式 | 交付前检查 |
| --- | --- | --- |
| 送印 | PDF | 确认成品尺寸。若印厂要求出血，勾选「四周预留裁切边 3 mm」；支持附第二页解读 |
| 后期排版 | SVG | 文字已全部转为矢量路径（零 `<text>`），Celestial 内嵌 5050² 高清底图，可选 3 mm 出血 |
| 分享预览 | PNG | 长边 4000 像素，画面已裁切（无出血） |

工作室导出 RGB 文件。以 A2 为例，成品为 420 × 594 mm，四周各加 3 mm 出血后文件为 426 × 600 mm。预览始终显示裁切后的画面。

<a id="start"></a>

## 03 &nbsp; 旧版网页工作室（Windows / Linux / Python）

Windows 与 Linux 在原生安装包发布前，仍可通过 Python 3.12–3.14 运行旧版浏览器工作室（含经典四版式）：

| 系统 | 首次安装 | 每次启动 |
| --- | --- | --- |
| macOS | 双击 `Setup Star Map.command` | 双击 `Start Star Map.command` |
| Windows | 双击 `Setup Star Map.bat` | 双击 `Start Star Map.bat` |
| Linux | `bash setup-star-map.sh` | `bash start-star-map.sh` |

精简版 Debian/Ubuntu 需先安装 `libegl1 libgl1 libfontconfig1 fonts-dejavu-core fonts-noto-cjk`。如需固定大陆优先镜像，可设置环境变量 `TPSM_MIRROR=cn`。详见[测速、回退和离线使用](references/astronomy.md#data-mirrors)。

<a id="skill"></a>

## 04 &nbsp; 命令行与 Agent Skill

- **2.0 原生 Rust CLI（全八版式，零 Python）**：在仓库目录执行 `cargo build --release --manifest-path rust/Cargo.toml`，使用单文件 `starmap-cli` 直接导出 `.starmap` 项目为 SVG / PNG / PDF、检索离线城市或查看本地数据状态。
- **Agent Skill（Python）**：将项目目录放入智能体技能目录并读取 [SKILL.md](SKILL.md)，即可用自然语言直接生成星图。

```sh
python -m pip install -r requirements.txt
python scripts/generate.py --config examples/example-config.yaml --output output/Shanghai --format pdf
```

[版式与配色](references/design.md) · [地点与时间](references/astronomy.md) · [尺寸与裁切](references/print.md)

---

## 深入了解

[本地运行回归与 CI 检查](docs/studio-qa.md) · [v2.0 桌面验收报告](docs/V20_M2_DESKTOP_REPORT.md)

<details>
<summary><strong>星位如何计算？哪些数据会联网？</strong></summary>

v2.0.0 桌面端与 `starmap-core` 采用纯 Rust 天文与渲染管线：直接读取 NAIF DAF/SPK Type 2（JPL DE440s）星历与 ESA Hipparcos 星表，按 IAU 2006 岁差、IAU 2000B 77 项章动、相对论光行差与引力偏折计算无折射站心坐标（对拍 Skyfield / JPL Horizons 精度达 10⁻⁷°–10⁻⁵° 级），配合内嵌跨平台 IANA 时区表、纯 Rust 字体整形转路径（`rustybuzz` + `ttf-parser`）、`tiny-skia` 光栅化与 `pdf-writer` 印前 PDF 直出。

应用会在读取前校验 DE440s、Hipparcos 和 Stellarium 的 SHA-256。下载失败或内容不符时自动切换镜像，只有通过校验的新文件才会替换旧缓存。三份文件齐备后，使用坐标和时区即可完全离线生成星图。

隐私边界：默认全程离线。只有显式点击「在线搜索 · OpenStreetMap」（或 CLI 显式传 `--online`）才会发送当前地名查询；打开已保存的 `.starmap` 项目与离线城市检索绝不联网。v2.0 桌面端采用进程内 IPC，不再监听本地 TCP 端口。

</details>

代码采用 [MIT 许可](LICENSE)。第三方星表、星历、时区与字体资源的来源及使用条件见[第三方资源说明](THIRD_PARTY_NOTICES.md)。

<p align="center"><a href="#editions">↑ &nbsp; 返回顶部</a></p>

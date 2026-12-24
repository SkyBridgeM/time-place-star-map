# 时地星图 2.0 · M1 Rust 核心验收

2026-12-24 · 本地分支 `feat/v2.0-rust-core` · 基线 `f8fcab8`（v1.9.0）

**8 款版式、13 组样张、39 个 Rust 成品通过验收。** 38 项 release 测试通过，Clippy 全目标零警告。Quartz 成功绘制 Rust 的 26 页及 Python 对照的 10 页。旧版构图、星位、图例与排版对齐，仍有字体塑形、抗锯齿及 JPEG 编码造成的像素差异。四款新作的 SVG 和 PDF 全矢量。实测新作双页 PDF 冷导出 173–182 ms，同进程复导中位数 44–52 ms。规格预估的 90 ms 在复导时达到，冷导出高于预估。

## 直接检视

- [新版式总览，4500 × 3232](../build/m1-previews/new-editions/overview.png) 上排为原色，下排为青花、英文横排、落日和鎏金。另存一份到 [m1-preview](</Users/yudi/Documents/项目/小玩意/starmap-2.0/m1-preview/overview.png>)，两份经 cmp 逐字节核对相同。
- [新版高清单页](../build/m1-previews/new-editions/) 有 16 张 1534 × 2160 PNG。[既有版式对照](../build/m1-previews/legacy/) 有 10 张 3080 × 2204 拼图，左边为 v1.9.0，右边为 Rust。均由 Quartz 从成品 PDF 绘制，含出血。文件名中的 page1 是主图，page2 是解读页。
- [Rust 成品](../build/m1/rust/) 与 [Python 对照](../build/m1/python/) 按下表文件名分别加 .svg、.png、.pdf。预览、成品和运行日志仅保存在本机 build 目录，未纳入 Git。下方提供复现命令。

### 印前检查

[悉尼样本](../rust/qa/sydney.json) 采用当地 2024-07-18 21:00，UTC+10:00，纬度 −33.86°、经度 151.21°，A2，四边各 3 mm 出血。现场从时间和坐标计算出 4,462 颗恒星、盈凸月、受照 89.2%，五颗行星均在地平线下。东方素笺英文样本只替换印刷语言、地名、标题和寄语。

| 文件名 | SVG 字节 | PNG 字节 | 双页 PDF 字节 | Quartz 首图 |
|---|---:|---:|---:|---|
| museum | 1,426,662 | 1,994,561 | 1,025,025 | [博物馆](../build/m1-previews/legacy/museum-page1.png) |
| editorial | 456,322 | 747,925 | 576,521 | [Editorial](../build/m1-previews/legacy/editorial-page1.png) |
| celestial | 9,148,229 | 8,250,230 | 7,082,345 | [原色](../build/m1-previews/legacy/celestial-page1.png) |
| celestial-pine | 9,564,833 | 8,336,780 | 7,394,739 | [松烟](../build/m1-previews/legacy/celestial-pine-page1.png) |
| archive | 735,934 | 1,147,538 | 711,459 | [Archive](../build/m1-previews/legacy/archive-page1.png) |
| folio | 750,631 | 826,684 | 709,370 | [活版典籍](../build/m1-previews/new-editions/folio-page1.png) |
| folio-blue | 750,631 | 830,125 | 709,324 | [青花](../build/m1-previews/new-editions/folio-blue-page1.png) |
| oriental | 667,102 | 720,343 | 681,293 | [东方素笺](../build/m1-previews/new-editions/oriental-page1.png) |
| oriental-en | 681,909 | 694,534 | 757,927 | [纯英文](../build/m1-previews/new-editions/oriental-en-page1.png) |
| horizon | 550,724 | 769,667 | 623,772 | [天际](../build/m1-previews/new-editions/horizon-page1.png) |
| horizon-sunset | 550,724 | 752,474 | 623,705 | [落日](../build/m1-previews/new-editions/horizon-sunset-page1.png) |
| meridian | 567,066 | 840,781 | 628,600 | [子午](../build/m1-previews/new-editions/meridian-page1.png) |
| meridian-gold | 567,066 | 838,001 | 628,335 | [鎏金](../build/m1-previews/new-editions/meridian-gold-page1.png) |

[结构检查](../rust/qa/regression.py) 对 13 组逐项解析并核对。SVG 为 426 × 600 mm，无 text 元素。PNG 为 2828 × 4000 px，按裁切尺寸绘制。每份 PDF 均为两页，无字体资源，PrintScaling 为 None。两页的 MediaBox、BleedBox 均为 [0, 0, 426, 600] mm，TrimBox 为 [3, 3, 423, 597] mm，最大坐标误差 0.000048 mm，低于 0.02 mm。Celestial 两色各嵌入一张 5050²、4:4:4 JPEG，PDF 的 DCT 流与对应 SVG 内的 JPEG 完全相同。Museum 的五张版画均有独立灰度 SMask，其余版式没有图片对象。

### 旧版视觉回归

[对照脚本](../rust/qa/reference.py) 用仓库原有 Python 引擎从相同项目独立生成三种格式。Rust CLI 只读取项目与数据文件。下表以相同分辨率的 Quartz 对照图为准，去掉标题栏与拼缝，按 RGB 三通道 0–255 求平均绝对误差。圆点比较包含光晕及 Archive 底盘，忽略同星等的内部排序。

| 样本 | SVG 圆点数，双方相同 | 圆心与半径均精确相同 | 主图误差 | 解读页误差 |
|---|---:|---:|---:|---:|
| Museum | 4,463 | 4,462 | 0.922 | 0.625 |
| Editorial | 4,462 | 4,462 | 0.475 | 0.562 |
| Celestial 原色 | 4,467 | 4,466 | 0.525 | 0.542 |
| Celestial 松烟 | 4,467 | 4,466 | 0.613 | 0.542 |
| Archive | 4,463 | 4,462 | 0.784 | 0.646 |

各组未完全相同的点至多一个，差在一个坐标的末位 0.001 mm。实看五组主图，核对 Museum 五幅图及题注、Editorial 顶部大标题、Celestial 银河和光晕、Archive 标注及三栏底表，未见构图偏移或文字截断。v1.9 将单色散点集合与单项颜色列表配对，每层实际只输出一个光晕。Rust 保留该结果。同星等并列时 Rust 目录顺序与 NumPy 快排可能不同。解读页另核对了[英文样本](../build/m1-previews/new-editions/oriental-en-page2.png)及 [Archive 并排页](../build/m1-previews/legacy/archive-page2.png)。未进行实体打样。

### 新版视觉审阅

- 活版典籍采用 158 mm 星盘，三层墨环和 72 格刻度。虚线天赤道按投影弧长分段，实线黄道及北向用强调色。底栏分隔线位于 x = 254 mm，右侧月相章使用本次观测的受照率和亮边角。
- 东方素笺用左上偏置星盘、竖题、题跋和 15 mm 方印。短中文主标题最多八字，样本的中点分隔英文副题横排。超过八字、英文模式或不适合竖排的混合标题改在底栏左对齐。另支持 display_metadata.subtitle。纯英文样本未留下竖题或印章。
- 天际在 y = 404 mm 换色，盘下缘进入纸带 32 mm，外沿留 2.2 mm 切边。原色和落日都能辨认地平两侧坐标。底色延展至出血边界。
- 子午的盘心为 (236, 224) mm，穿过盘心的强调线贯通全幅，三条轨道向画外延展。左上索引按最终八版顺序取 08。原色及鎏金均保留下栏两侧的文字间距。

## 技术验证

环境为 Apple M5、16 GiB、macOS 27.2.1 arm64、rustc 1.96.1。cargo test --release --locked 通过 38 项，其中库单测 21、民用时间 4、整批投影 1、Studio 7、独立真值和天赤道 5。cargo fmt --check 及 cargo clippy --release --locked --all-targets -- -D warnings 通过。

| 验证 | 实测结果 |
|---|---|
| 天文真值 | 沿用 PoC-A 的 Horizons、AstroPixels 离线参考。日月高度和方位最大误差 0.000016750°、0.000030328°，受照率 0.004692144 个百分点，亮边角 0.000002346°，四主相位 0.003885296° |
| 17 场景 | 73,523 颗星匹配，无增删。七天体角度最大误差 1.542×10⁻⁷°，星位、连线、中心、黄道最大归一化误差分别为 2.989×10⁻⁹、2.977×10⁻⁹、2.862×10⁻⁹、2.055×10⁻⁸。银极沿用全星表最小二乘拟合，分量最大差 2×10⁻⁹ |
| 几何与时间 | WGS84 无折射，IAU 2006 + 2000B 77 项，SPK Type 2。天赤道按当日真赤道的本地时角投影，从东到西，极点为整圈。覆盖南北极昼夜、伦敦双 fold 和空洞、Lord Howe 半小时、1860 上海、2099 悉尼 |
| 内嵌数据 | jiff 禁用默认特性，从 jiff-tzdb 0.1.10 直接读 IANA 2026f TZif。无系统 zoneinfo 查找。边界表 gzip 后由 7,788,335 降至 6,553,166 字节，首次坐标查询才解压。157 条城市记录的时区均可解析 |
| 离线功能 | 687 个去重城市查询逐条与 Python 对照，结果字段和排序完全一致。SHA-256 校验 3/3 天文数据及 7/7 中文字体通过，状态字段与原版一致。按文件修订缓存摘要，覆盖等长替换、缺失和只读检查 |
| 纹理及色彩 | 悉尼与上海 5050² RGB 以及 Q97 JPEG 的 SHA-256 均与 07-grain 一致。缩略、预览、印刷分别用 640/Q86、1200/Q92、5050/Q97，成品 JPEG 用 Q98。三档 JPEG LRU 容量 12、8、3，另留一个原始场。12 色换色探针零差异，8 × 12 全部实际导出 SVG 并解析 |
| 文字和项目 | 7 个西文 TTF、7 个中文字体含 5 个 CFF、系统 TTC 多 face，验证三行手动和自动换行、8 pt 下限。四旧版 × 四语言的 reading、时区、星数、天体与版画键同 Python。42 份本机 schema 1.4 项目（v1.4.2 至 v1.9.0）原样渲染、导出 PDF 并核对源字节。另验 300 × 450 mm 无出血单页、A3 加 3 mm 双页覆盖参数 |

## 体积、依赖和耗时

Release CLI 为 **16,324,112 字节（15.57 MiB）**。otool -L 完整依赖如下。

```text
/usr/lib/libSystem.B.dylib (compatibility version 1.0.0, current version 1359.40.3)
/usr/lib/libiconv.2.dylib (compatibility version 7.0.0, current version 7.0.0)
```

[测量脚本](../rust/qa/bench.sh) 每个样本运行一次单次进程、一次连续四次的进程。冷导出取后者首次调用，含数据校验、星历和星表加载、投影、排版和编码，未清操作系统文件缓存。复导取同进程随后三次中位数。计时不含进程启动、项目读取及落盘。两列 RSS 是 /usr/bin/time -l 记录的各进程整体高水位，连续进程包含第一次，不能单独归给某次复导。六组首次与最后一次文件均经 cmp 验证字节相同。

| 双页 PDF | 冷导出 ms | 复导三次 ms | 复导中位 ms | 单次峰值 MiB | 连续峰值 MiB |
|---|---:|---|---:|---:|---:|
| Celestial 原色 | 958.7 | 44.6 / 44.4 / 44.7 | 44.6 | 309.94 | 330.39 |
| Celestial 松烟 | 963.8 | 44.4 / 44.5 / 46.3 | 44.5 | 310.81 | 332.19 |
| Folio | 181.7 | 52.4 / 52.2 / 52.0 | 52.2 | 75.03 | 75.05 |
| Oriental | 179.2 | 48.9 / 49.1 / 49.0 | 49.0 | 74.48 | 74.55 |
| Horizon | 173.2 | 43.8 / 43.6 / 43.4 | 43.6 | 74.48 | 74.59 |
| Meridian | 175.8 | 45.7 / 45.2 / 45.4 | 45.4 | 85.17 | 85.27 |

## M2 可直接调用的接口

[核心入口](../rust/starmap-core/src/lib.rs) 与 [StudioEngine](../rust/starmap-core/src/render.rs) 均不依赖 HTTP 或 UI。建议桌面端在阻塞工作线程中复用一个 StudioEngine，串行调用其可变方法，保留星表、最近一次投影、字体及纹理缓存。

| 用途 | Rust 接口及约定 |
|---|---|
| 设计表 | DESIGN、EDITIONS、PALETTES。使用核心的 [design.json](../rust/starmap-core/data/design.json) 和 paletteMode 数组。M1 保留原前端四版表供 v1.9 对拍，M2 切到核心表并将四行 inks 扩展到八行。新作按槽位着色，原色相同的标题和星盘仍可分别改色 |
| 打开与保存 | Project::parse(&[u8])、config()、config_mut()、serde_json::to_vec。支持封装项目和裸配置，保留 frame、example_fields 等额外字段 |
| 搜索及时区 | search(query, limit)、civil::timezone_at、resolve_timezone、parse_local_datetime。空洞返回错误，重复时刻未选择时 render 只返回 offsets，导出要求 fold 或匹配的 utc_offset |
| 数据和天文 | default_cache()、StudioEngine::new(root)、data_status()、Engine::open、compute。TPSM_CACHE_DIR 可指定本地根目录。默认使用各系统用户缓存目录下的 time-place-star-map |
| 预览 | StudioEngine::render(&Value) 接受扁平 job 或项目，返回 items、word_count、min_scale、reading、sky、plates、bodies 等，图像为内嵌 data URI。文字为 M/L/C/Z 路径。切色、缓存外置纹理和 UI 事件由 M2 接入 |
| 成品 | StudioEngine::export(&Project, fmt) 返回文件字节。仅 PDF 根据 reading_page 追加解读页。CLI 的显式 palette 覆盖优先于项目 inks |

**验证边界**　本轮在 macOS 验证。Windows 和 Linux 尚未实机运行。1849–2150 年按 UTC 年选 DE440s，范围外的 1550–2650 年需另备 skyfield/de440.bsp，本机没有长星历，未做长星历实盘验算。单文件 CLI 内嵌西文字体、城市库、时区、版画和天文表，大星历、星表、星座数据与中文字体仍从本地缓存读取。[数据来源与许可](../rust/starmap-core/licenses/README.md) 随库保留。本轮未改桌面壳、Studio、原 Python 实现或冻结 PoC，未接入下载、安装和打包流程。

## 复现

从仓库根目录执行。日常渲染只需要 Rust 二进制和本地数据。对拍、文件解析及 Quartz 图版生成分别使用原仓库虚拟环境和 macOS Swift。

```sh
cd rust
cargo build --release --locked
cargo test --release --locked
cargo clippy --release --locked --all-targets -- -D warnings
cargo fmt --check
cd ..
bin=rust/target/release/starmap-cli
mkdir -p build/m1-previews/legacy build/m1-previews/new-editions build/m1
"$bin" data-status
"$bin" search "Paris Texas"
"$bin" render rust/qa/sydney.json --out build/m1/scene.json
"$bin" export rust/qa/sydney.json --format pdf --edition folio --palette blue \
  --size A2 --bleed 3 --reading-page --out build/m1/folio-blue.pdf
PYTHONPATH=. .venv/bin/python rust/qa/reference.py
PYTHONPATH=. .venv/bin/python rust/qa/protocol.py
.venv/bin/python rust/qa/projects.py
.venv/bin/python rust/qa/regression.py export
swiftc rust/qa/quartz.swift -o build/m1/quartz
build/m1/quartz
.venv/bin/python rust/qa/regression.py check
sh rust/qa/bench.sh
```

projects.py 使用本机 qa-output 既有存档，未将其加入 Git。常规测试自带 schema 1.4 样本和天文对照集。验收日志位于 [build/m1](../build/m1/)，包括 tests.log、protocol.log、compat.log、metrics.log、quartz.log、quartz-errors.log 和 benchmark.log。

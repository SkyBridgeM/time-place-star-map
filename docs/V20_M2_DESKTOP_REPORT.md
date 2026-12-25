# StarMap Studio 2.0.0 · M2 桌面验收

2026-12-25 · Apple M5 · macOS 27.2.1 arm64 · Rust 1.96.1 · Tauri 2.13.1 · 本地分支 `feat/v2.0-rust-core`，基线 `7acaa20`

**三轮隔离文件流全部通过。** 每轮从镜像复制独立应用，启动时加载旧项目，完成另存、改寄语、覆盖、新建、重开和九组导出。共核验 81 个文件、54 张 Quartz 页面。正常关窗和 SIGKILL 各三次，主进程与归属 WebKit 进程均已回收。正式包只有一个 arm64 Mach-O。**自动操作使用单独的验收镜像**，正式镜像另做纯净度检查及三次原样启动、强杀和回收实测。下文的启动、导出和内存指标均取自验收包。

## 本机交付

- [StarMap Studio.app](<../desktop/target/release/bundle/macos/StarMap Studio.app>) · [StarMap Studio_2.0.0_aarch64.dmg](<../desktop/target/release/bundle/dmg/StarMap Studio_2.0.0_aarch64.dmg>)。本地 ad hoc 签名通过 `codesign --verify --strict`，未做 Developer ID 签名或公证。
- 正式 DMG 的 SHA-256 为 `49792f6b893dcc731a65c9e4f7e1df50d3cb5a1ca251fdaaf098b30e25be325c`。UDZO 镜像经 `hdiutil verify` 返回 VALID。主程序 SHA-256 为 `5777e62f61bac82c03a6d8844ce04865eecc3ca89bd5ae7b02aa10ec084a3e40`。
- [Studio 八版式实拍](../build/m2-aohg8xxk/round1/results-PNjbJK/Studio.png)来自应用 WKWebView 的原生快照，含画布与右侧 4×2 网格，不含系统标题栏。[活版典籍](../build/m2-aohg8xxk/round1/results-PNjbJK/folio-page1.png)寄语分为「愿你每次抬头，」和「都能找到回家的星光。」。[星穹原色主图](../build/m2-aohg8xxk/round1/results-PNjbJK/celestial-page1.png)与[解读页](../build/m2-aohg8xxk/round1/results-PNjbJK/celestial-page2.png)、[松烟主图](../build/m2-aohg8xxk/round1/results-PNjbJK/celestial-pine-page1.png)与[解读页](../build/m2-aohg8xxk/round1/results-PNjbJK/celestial-pine-page2.png)均由 Quartz 从桌面导出的 PDF 直接绘制。
- [首轮全部文件](../build/m2-aohg8xxk/round1/results-PNjbJK/) · [逐轮原始数据、文件哈希及依赖表](../build/m2-aohg8xxk/results.json) · [同步审阅目录](</Users/yudi/Documents/项目/小玩意/starmap-2.0/m2-preview/>)。同步的六张图和三份 PDF 均已逐文件比对 SHA-256。本地构建目录和图样未入库。

## 对比

| 指标 | 1.9.0 | 2.0.0 |
|---|---:|---:|
| 应用文件总计 | 119.08 MiB | 26,287,949 B / 25.07 MiB，减少 78.9% |
| DMG | 62.22 MiB | 16,856,792 B / 16.08 MiB，减少 74.2% |
| 版式 × 预设 | 4 × 12 | 8 × 12 |
| 桌面后端 | Python 子进程和回环 HTTP | Rust 直连，二进制 IPC |
| 窗口载入，首轮 / 后两轮 ms | 2004 / 719–804 | 1457 / 653–760 |
| 启动到悉尼可导出，首轮 / 后两轮 ms | 3244 / 1958–1986 | 1709 / 896–968 |
| 空闲总 RSS，MiB | 486–643 | 253.3–272.3 |
| 引擎峰值，MiB | 514–539 | 已并入主程序，主程序采样峰值 591.8–628.6 |
| 导出总峰值，MiB | 735–793 | 694.8–730.2 |
| 星穹原色双页 PDF，ms | 1093–1135 | 67.2–71.0 |

体积及峰值采用派活单给定的 v1.9.0 基线。旧版启动、空闲和 PDF 耗时来自本机历史记录 `build/StarMap-1.9.0-acceptance.json`，该历史构建与指定基线的压缩体积和峰值有差异。旧版主要在 PDF 阶段采样，本次覆盖每个格式。本次三轮总峰值均低于旧版区间下限，最高一轮仅低 4.8 MiB。两代的独立引擎内存不可直接相减，整机峰值也会受 WebKit、已加载字体和系统内存压力影响。

### 启动与回收

| 轮次 | 窗口 ms | 启动到可导出 ms | 窗口到可导出 ms | 空闲主程序 + WebKit = 总计 MiB | 导出总峰值 MiB | 峰值所在文件 | 关窗 / 强杀回收 ms |
|---|---:|---:|---:|---:|---:|---|---:|
| 1 | 1457 | 1709 | 252 | 168.8 + 91.5 = 260.3 | 713.5 | celestial-pine.png | 18 / 65 |
| 2 | 653 | 896 | 243 | 171.9 + 81.4 = 253.3 | 694.8 | editorial.png | <1 / 19 |
| 3 | 760 | 968 | 208 | 180.3 + 92.0 = 272.3 | 730.2 | celestial-pine.png | <1 / 62 |

每次只读挂载、复制后卸载，在新 HOME、TMPDIR 和独立缓存中启动。只带已校验的三份天文数据和七款字体。首轮为本批首次启动，后两轮复用系统文件缓存，未重启系统或清页缓存。计时从创建进程开始，窗口以 WebView 页面加载完成为准，可导出以项目预览解析、纹理解码完成且导出按钮可用为准。空闲值在可导出约 2.7 秒后取得。

验收脚本通过 macOS 记录的责任进程 PID 与启动前后的进程差集识别 WebContent、GPU、Networking 等进程。每次导出约每 5 ms 汇总主程序和归属 WebKit 的同时 RSS，不含外部测试器和后续 Quartz。RSS 可能重复计算共享页，也可能漏掉短峰。表中主程序峰值取各次总峰值时的主程序最大值。六次启动合计进行 133 次进程级 IPv4/IPv6 套接字抽查，均为空，未见应用子进程。关窗耗时从测试器读到 DONE 算起，低于 1 ms 表示此时已接近或完成退出。关窗退出码 0，正式包启动约 3 秒后强杀退出码 −9。所有记录 PID 消失，零残留。采样无法排除两次检查之间的瞬时连接。

### 导出与印前

每格为三轮耗时中位数（ms）和该格式最大总 RSS（MiB）。时间从同目录临时文件建好后起算，包括项目解析、核心出图、写盘、sync_all 和原子替换。按 SVG、PNG、PDF 顺序连续执行，PDF 可以命中前一格式产生的银河缓存。

| 悉尼样本 | SVG ms / MiB | PNG ms / MiB | PDF ms / MiB |
|---|---:|---:|---:|
| celestial | 778.2 / 511.0 | 1498.6 / 696.5 | 70.9 / 703.4 |
| celestial-pine | 753.1 / 719.7 | 1505.7 / 730.2 | 67.4 / 713.1 |
| folio | 8.1 / 666.9 | 114.4 / 667.1 | 83.3 / 670.6 |
| oriental | 6.1 / 672.2 | 104.6 / 672.3 | 76.2 / 673.5 |
| horizon | 6.0 / 675.5 | 114.9 / 675.5 | 69.6 / 675.8 |
| meridian | 6.9 / 676.2 | 123.1 / 676.2 | 66.6 / 675.8 |
| museum | 81.1 / 690.0 | 180.7 / 690.1 | 92.1 / 686.8 |
| editorial | 6.4 / 694.7 | 112.1 / 694.8 | 65.8 / 692.0 |
| archive | 10.3 / 695.7 | 137.4 / 695.7 | 86.8 / 695.8 |

星穹逐轮导出耗时如下，单位为 ms。

| 轮次 | 原色 SVG | 原色 PNG | 原色 PDF | 松烟 SVG | 松烟 PNG | 松烟 PDF |
|---|---:|---:|---:|---:|---:|---:|
| 1 | 762.7 | 1498.6 | 67.2 | 753.1 | 1518.6 | 66.2 |
| 2 | 791.0 | 1506.6 | 70.9 | 746.0 | 1500.1 | 67.4 |
| 3 | 778.2 | 1494.8 | 71.0 | 754.4 | 1505.7 | 68.6 |

样本取悉尼当地 2024-07-18 21:00，−33.86°、151.21°，标题 Southern Sky，双语，A2、四边 3 mm 出血、附解读页。输入为 1.9.0 写法的 schema 1.4 四组色槽。另存后修改寄语并覆盖，新建后检查清空，重开核对整个项目的字段与色槽，原文件哈希保持不变。同一成品在三轮中的 SHA-256 一致，27 组全部通过。

- SVG 均为 426 × 600 mm，无 `<text>` 元素。星穹两色各内嵌一张 5050 × 5050 的 4:4:4 JPEG，与 PDF 的 DCT 流字节一致。博物版有五幅带灰度 SMask 的版画。
- PNG 全部为 2828 × 4000 px。星穹两色与同一保存项目经 Rust CLI 显式关闭出血生成的 PNG 分别同哈希。
- 27 份 PDF 均为两页，`/PrintScaling /None`，无字体资源。MediaBox 和 BleedBox 为 [0, 0, 426, 600] mm，TrimBox 为 [3, 3, 423, 597] mm。最大坐标误差 0.000048 mm，低于 0.02 mm。Quartz 绘制全部 54 页为 1534 × 2160 PNG，标准错误为空。

## 桌面实现与边界

- 桌面静态资源由 Tauri 加载。构建脚本从核心的 design.json 生成桌面配色表。打开旧项目时将四组色槽补齐为八组，支持单组自定义颜色。`paletteMode` 决定明暗。星位、字形、颜色和印刷几何共用 Rust 代码。IPC 以长度前缀、场景 JSON 和连续图片字节传输。磁盘、网络、计算和导出走后台任务。文件面板、路径与待打开文档由宿主管理，读取和保存上限均为 1,000,000 字节。
- 每轮在实机 WebView 中点击 96 个组合，检查当前选项、场景签名与画布纸色，逐版操作缩放、三行寄语、语言、字体气质、月亮开关，核对对比窗八张图。核心另对 96 组 SVG 运行结构与背景色测试。未对全部像素做相等断言，预览银河使用 1200² JPEG，印刷使用 5050²，缩放及抗锯齿会有差异。
- 新增中文停顿奖励和回归测试，六种标点均覆盖。手动换行优先。
- 验收包通过默认关闭的 Cargo `acceptance` feature 加入脚本注入、自动指定文件路径、截屏和计时，文件操作走 Studio 的实际处理函数，收尾调用窗口的 `close()`。该私有 DMG 的 SHA-256 为 `e652228b4ae2a89bdf293ac51186566927443770ee1e1a77edcfb5b48d6f7788`。正式包与镜像副本逐文件哈希一致。按 followlinks=False 遍历全部四个文件，/usr/bin/file 只发现 Contents/MacOS/star-map-desktop 一个 Mach-O。otool -L 列出 15 个系统依赖。Python 文件、Python.framework、外置引擎、软链接均为零。nm 与专用字符串扫描未发现验收入口。

## 在线资源和隐私

下载和缓存测试单独运行，三轮文件流使用已校验缓存。三个天文文件从空目录开始实测，129.56 秒内下载并通过 SHA-256。七款字体从空字体目录开始，设置 `TPSM_MIRROR=cn` 后 69.50 秒完成，测得三组任务同时活跃。两款 Fandol 共用一次归档下载，逐个检查文件名、类型、长度和摘要，通过后才提交。测试在同一个 `StudioEngine` 中先后生成两次悉尼图，确认字体就绪后字形路径发生变化。前端收到完成状态会清除旧预览并重新排版。

实测发现旧 CTAN 路径和一个星表地址返回 404，已改用两个 TeX Live 2025 历史归档和可用星表源。自动模式并行读取有界前缀估算速度，cn 模式按指定顺序尝试。持续低于 128 KiB/s 且有备选时切换，其他源失败后给低速源最后一次机会。曾遇到正常大文件传输被整次请求期限中断，改为限制连接和阻塞读取等待时间后通过。中国星表镜像沿用 HTTP，信任依据为内置长度和 SHA-256，传输内容为公开星表。镜像列表固定，观测信息不参与下载请求。

启动、读项目、离线查城市仅使用本地文件与内嵌表。缺失时点击「下载天文数据」才开始下载。在线地名搜索只由「在线搜索」触发，使用标明产品和仓库的 User-Agent，串行限频，发送查询文字，在本地解析时区。离线检索与模拟 Nominatim 响应的坐标过滤和时区解析已经测试。未向 Nominatim 发送真实用户查询。

## 复现与待点验

外部验收使用已缓存三份数据和七款字体的 Apple Silicon Mac。仓库根目录执行下列命令。本机使用已有的 Tauri 2 CLI 和项目虚拟环境。外部验收需要 Swift、psutil、Pillow、pypdf 以及支持 hashlib.file_digest 的 Python，构建和运行应用均不需要 Python。

```sh
scripts/build_macos_v2.sh
.venv/bin/python scripts/check_macos_v2.py
(cd desktop && cargo test --release --locked live_cache -- --ignored --nocapture)
(cd desktop && TPSM_MIRROR=cn cargo test --release --locked live_fonts -- --ignored --nocapture)
```

- Rust 工作区和 desktop 分别执行 cargo fmt --check、cargo clippy --release --locked --all-targets -- -D warnings、cargo test --release --locked。常规测试共 41 项通过，联网两项默认忽略，上述命令已单独跑通。另对 acceptance 执行同等 Clippy 检查。旧版启动、Studio 接口、配色和导出相关 pytest 147 项通过，FastAPI 测试客户端有一条弃用警告。
- [构建日志](../build/m2/release.log) · [最终三轮验收日志](../build/m2/rounds-final.log) · [天文数据](../build/m2/net.log) · [字体](../build/m2/fonts-final.log)。开发期间一次覆盖窗口的整批检查超时，改为逐版记进度并由后台线程计时。另一次验收脚本未注入，恢复后重新跑完整批次。未完成的运行均未计入三轮成绩。
- 待人工点验 Finder 双击冷启动与运行中再次打开、系统文件面板取消和覆盖提示、菜单快捷键及输入法、窄屏与外接屏、空缓存下载时的界面进度和 Nominatim 实时结果。历史文件以已知结构和样本验证，未穷举个人项目。未做异机 Gatekeeper 分发、实体印刷和色彩打样。

<p align="center">
  <img src="docs/images/sky-header.jpg" width="100%" alt="时地星图 · Shanghai · 2024-01-01 · 20:00 UTC+8">
</p>

<h1 align="center">时地星图</h1>

<p align="center">
  <strong>选一个值得记住的时刻，把那一晚的星空挂在墙上。</strong><br>
  输入时间和地点，在本机浏览器中计算星位、搭配颜色、写下寄语，导出可以装框的星图。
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

<a id="studio"></a>

## 02 &nbsp; 制作第一张星图

首页是可编辑的上海示例。想先看看效果，可以直接在「设计」中切换版式和配色。

![工作室界面示例，左侧为星图预览，右侧可选版式、尺寸和配色](docs/images/studio-1.4.png)

1. 点击「新建」，在「时间与地点」填写观测地的当地日期和时间。点击年月日或时分秒可展开快选，也可以直接输入，或在选中的输入框上滚动微调。
2. 输入地名，搜索并选中匹配的结果，核对坐标和时区。也可以填写地名后手动输入经纬度和时区。遇到夏令时结束时重复出现的时刻，按 UTC 偏移量选择。
3. 在「文字与星空」编辑标题、寄语和星空细节，点击「生成星图」。修改时间、地点或文字后，请重新生成。
4. 在「设计」选择版式、成品尺寸和配色。点击「保存项目」下载 `.starmap`，下次用「打开」继续编辑。生成预览不会自动保存项目。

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

<details>
<summary><strong>星位如何计算？哪些数据会联网？</strong></summary>

星位通过 Skyfield、JPL 星历和 Hipparcos 星表计算。白天的星图也会显示地平线以上的恒星。天气、地形遮挡、光污染和日光对肉眼观测的影响不在计算范围内。星座版画和银河纹理是装饰元素。

天文数据下载后缓存在本机。搜索地名会将查询文字发送给 Nominatim 地理编码服务。手动填写坐标和 IANA 时区（如 `Asia/Shanghai`）即可跳过地名查询。工作室默认监听 `127.0.0.1`，请勿直接暴露到公网。

</details>

代码采用 [MIT 许可](LICENSE)。第三方星表、星历和图像资源的来源及使用条件见[第三方资源说明](THIRD_PARTY_NOTICES.md)。

<p align="center"><a href="#start">↑ &nbsp; 返回快速启动</a></p>

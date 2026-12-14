# 时地星图 · Time & Place Star Map

简体中文 · [English](README.en.md) · [下载源码](https://github.com/SkyBridgeM/time-place-star-map/archive/refs/heads/main.zip) · [版本记录](CHANGELOG.md)

输入一个地点和当地时间，看看那一刻有哪些星星在地平线以上。你可以为这片星空写下标题和寄语，在本机浏览器里排版，导出一张可以装框的纪念画。

![上海同一时刻的四款星图设计样张](docs/images/shanghai-designs.png)

上海，2024 年 1 月 1 日 20:00（UTC+8）。设计样张从左到右为 Museum、Editorial、Celestial、Archive。[查看工作室界面示例](docs/images/studio-1.4.png)

## 在本机启动

安装 Python 3.12–3.14，解压源码后打开项目文件夹。首次安装和首次生成星图时请保持联网，程序需要下载依赖和天文数据。

| 系统 | 首次安装 | 每次启动 |
| --- | --- | --- |
| macOS | 双击 `Setup Star Map.command` | 双击 `Start Star Map.command` |
| Windows | 双击 `Setup Star Map.bat` | 双击 `Start Star Map.bat` |
| Linux | `bash setup-star-map.sh` | `bash start-star-map.sh` |

启动后保留终端窗口。如果浏览器没有自动打开，请访问终端显示的本机地址。若 macOS 提示脚本没有执行权限，在项目目录运行 `chmod +x "Setup Star Map.command" "Start Star Map.command"`。

## 制作第一张星图

首页是可编辑的上海示例。想先看看效果，可以直接在「设计」中切换版式和配色。

1. 点击「新建」，在「时间与地点」填写观测地的当地日期和时间。点击年月日或时分秒可展开快选，也可以直接输入，或在选中的输入框上滚动微调。
2. 输入地名，搜索并选中匹配的结果，核对坐标和时区。也可以填写地名后手动输入经纬度和时区。遇到夏令时结束时重复出现的时刻，按 UTC 偏移量选择。
3. 在「文字与星空」编辑标题、寄语和星空细节，点击「生成星图」。修改时间、地点或文字后，请重新生成。
4. 在「设计」选择版式、成品尺寸和配色。点击「保存项目」下载 `.starmap`，下次用「打开」继续编辑。生成预览不会自动保存项目。

## 选择导出格式

| 用途 | 格式 | 交付前检查 |
| --- | --- | --- |
| 送印 | PDF | 确认成品尺寸。若印厂要求出血，勾选「四周预留裁切边 3 mm」 |
| 后期排版 | SVG | 文字已转为轮廓，版画和银河纹理含位图。可选 3 mm 裁切边 |
| 分享预览 | PNG | 长边 2400 像素，画面已裁切 |

工作室导出 RGB 文件。以 A2 为例，成品为 420 × 594 mm，四周各加 3 mm 后文件为 426 × 600 mm。预览始终显示裁切后的画面。

## 星位、数据与隐私

星位通过 Skyfield、JPL 星历和 Hipparcos 星表计算。白天的星图也会显示地平线以上的恒星。天气、地形遮挡、光污染和日光对肉眼观测的影响不在计算范围内。星座版画和银河纹理是装饰元素。

天文数据下载后缓存在本机。搜索地名会将查询文字发送给 Nominatim 地理编码服务。手动填写坐标和 IANA 时区（如 `Asia/Shanghai`）即可跳过地名查询。工作室默认监听 `127.0.0.1`，请勿直接暴露到公网。

## 命令行与 Codex

在项目根目录激活 Python 虚拟环境后，运行以下命令。先检查[示例配置](examples/example-config.yaml)中的输出路径，默认写入 `output/`。

```bash
python -m pip install -r requirements.txt
python scripts/preflight.py --config examples/example-config.yaml
python scripts/render_star_map.py --config examples/example-config.yaml
```

命令行和 Python API 使用独立的样式预设 `framed`、`minimal` 和 `archive`。使用 Codex 可查阅[运行指南](RUN_WITH_CODEX.md)和 [Skill 说明](SKILL.md)。

## 许可

代码采用 [MIT 许可](LICENSE)。第三方星表、星历和图像资源的来源及使用条件见[第三方资源说明](THIRD_PARTY_NOTICES.md)。

# Studio 回归检查 / Studio regression checks

在仓库根目录，激活 Python 3.12–3.14 虚拟环境，使用 Node.js 22。Ubuntu 先安装下列系统依赖。其他系统需有支持中文的字体。

Run from the repository root with an active Python 3.12–3.14 virtual environment and Node.js 22. Install the packages below on Ubuntu. Other platforms need Chinese font coverage.

```sh
sudo apt-get update
sudo apt-get install -y libegl1 libgl1 libfontconfig1 fonts-dejavu-core fonts-noto-cjk
```

```sh
python -m pip install -r requirements-dev.txt -r requirements-gui.txt
python -m scripts.prepare_studio_data
python -m pytest -q tests
npm ci
npx playwright install --only-shell chromium
npm run test:studio
```

Linux 上可用 `npx playwright install --with-deps --only-shell chromium` 同时安装浏览器系统依赖。已安装 Chrome 的 macOS 或 Linux 可用 `STUDIO_CHANNEL=chrome npm run test:studio`。测试启动独立的回环服务，使用真实 Studio 路由和每组独立的浏览器上下文。每次写入新目录 `qa-output/studio/run-*/`，包含装框、日期时间、基础编辑、实时编辑、解读和装框语言、银河分级与离线功能七组检查的截图或下载文件。运行失败返回非零退出码。

On Linux use `npx playwright install --with-deps --only-shell chromium` to include system libraries. To use installed Chrome on macOS or Linux run `STUDIO_CHANNEL=chrome npm run test:studio`. Each run starts a loopback server, uses the production Studio routes and opens a fresh browser context per suite. Screenshots and downloads go under a new `qa-output/studio/run-*/` directory. Failures return a nonzero exit code.

首次运行会下载约 86 MB 的天文数据。完整 Python 测试需在收集用例前完成数据准备。应用和测试脚本共用[自动选源规则](../references/astronomy.md#data-mirrors)，校验失败时仅用通过 SHA-256 校验的文件替换旧缓存。

The first run downloads about 86 MB. Prepare the data before pytest collection for full coverage. Studio and QA use the same [mirror selection rules](../references/astronomy.md#data-mirrors). Only verified files replace existing cache entries.

[CI](../.github/workflows/ci.yml) 在三版 Python 上检查安装后的 wheel 和完整测试，在 Python 3.12 上运行六组浏览器回归。CI runs installed wheel checks and Python tests on all three versions, with the six browser suites on 3.12.

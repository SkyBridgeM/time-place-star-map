#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $(uname -s) == Darwin ]] || { echo "Requires macOS" >&2; exit 1; }
export PATH="$PWD/.venv/bin:$PATH"
if command -v cargo-tauri >/dev/null; then
  tauri=(cargo tauri)
else
  tauri=(npx --yes @tauri-apps/cli@2.13.1)
fi
.venv/bin/python -m PyInstaller --clean --noconfirm StarMap.spec
(cd desktop && CI=true "${tauri[@]}" build --bundles app -- --locked)
app="desktop/target/release/bundle/macos/StarMap Studio.app"
if LC_ALL=C grep -aq TPSM_ACCEPTANCE "$app/Contents/MacOS/star-map-desktop"; then
  echo "Refusing to package an acceptance build" >&2
  exit 1
fi
.venv/bin/python scripts/fix_macos_bundle.py --app "$app"

#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/.."
[[ $(uname -sm) == "Darwin arm64" ]] || { echo "Requires Apple Silicon macOS" >&2; exit 1; }
for dir in rust desktop; do
  (
    cd "$dir"
    cargo fmt --check
    cargo clippy --release --locked --all-targets -- -D warnings
    cargo test --release --locked
  )
done
(cd desktop && cargo clippy --release --locked --all-targets --features acceptance -- -D warnings)
if command -v cargo-tauri >/dev/null; then
  cli=(cargo tauri)
else
  cli=(npx --yes @tauri-apps/cli@2.13.1)
fi
(cd desktop && CI=true "${cli[@]}" build --bundles app -- --locked)
bundle="$PWD/desktop/target/release/bundle"
app="$bundle/macos/StarMap Studio.app"
exe="$app/Contents/MacOS/star-map-desktop"
if LC_ALL=C grep -aEq 'TPSM_ACCEPTANCE|TPSM_TOKEN|Saved\.starmap|Studio\.tiff' "$exe"; then
  echo "Unexpected test or sidecar marker" >&2
  exit 1
fi
[[ $(find "$app" -type f -exec /usr/bin/file -b {} + | grep -c Mach-O) == 1 ]]
[[ -z $(find "$app" \( -iname '*python*' -o -iname '*.py*' -o -type l \) -print -quit) ]]
otool -L "$exe" | awk 'NR>1 && $1 !~ /^\/(System\/Library|usr\/lib)\// {exit 1}'
codesign --force --sign - "$app"
codesign --verify --strict "$app"
mkdir -p "$bundle/dmg"
dmg="$bundle/dmg/StarMap Studio_2.0.0_aarch64.dmg"
stage=$(mktemp -d "$PWD/build/dmg-stage.XXXXXX")
ditto "$app" "$stage/StarMap Studio.app"
ln -s /Applications "$stage/Applications"
hdiutil create -volname "StarMap Studio" -srcfolder "$stage" -ov -format UDZO "$dmg"
hdiutil verify "$dmg"
shasum -a 256 "$dmg"

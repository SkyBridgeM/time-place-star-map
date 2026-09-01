#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PYTHON_BIN="${PYTHON_BIN:-python3}"
VENV_DIR="${VENV_DIR:-.venv}"

"$PYTHON_BIN" -m venv "$VENV_DIR"

if [[ -f "$VENV_DIR/bin/activate" ]]; then
  # macOS / Linux
  source "$VENV_DIR/bin/activate"
elif [[ -f "$VENV_DIR/Scripts/activate" ]]; then
  # Git Bash / compatible Windows shell
  source "$VENV_DIR/Scripts/activate"
else
  echo "Could not locate venv activation script." >&2
  exit 1
fi

python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python scripts/preflight.py --config examples/example-config.yaml

echo
echo "Environment ready."
echo "Example render:"
echo "  python scripts/render_star_map.py --config examples/example-config.yaml"

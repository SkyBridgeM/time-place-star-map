#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

PYTHON_BIN="${PYTHON_BIN:-python3}"
if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
    echo "Python 3.12 or newer was not found. Install Python and run setup again." >&2
    exit 1
fi

if [[ ! -x ".venv/bin/python" ]]; then
    echo "Creating the local environment..."
    "$PYTHON_BIN" -m venv .venv
fi

echo "Installing GUI dependencies..."
".venv/bin/python" -m pip install -r requirements-gui.txt

echo
echo "Setup complete."
echo "Next time, run ./start-star-map.sh."


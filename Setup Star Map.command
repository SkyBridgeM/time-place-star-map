#!/bin/zsh
set -e

SCRIPT_DIR="$(cd -- "$(dirname -- "$0")" && pwd)"
cd "$SCRIPT_DIR"

if ! command -v python3 >/dev/null 2>&1; then
    echo "Python 3.12 or newer was not found. Install Python and run Setup again."
    read -r "?Press Return to close..."
    exit 1
fi

if [[ ! -x ".venv/bin/python" ]]; then
    echo "Creating the local environment..."
    python3 -m venv .venv
fi

echo "Installing GUI dependencies..."
".venv/bin/python" -m pip install -r requirements-gui.txt

echo
echo "Setup complete."
echo "Next time, double-click Start Star Map.command."
read -r "?Press Return to close..."


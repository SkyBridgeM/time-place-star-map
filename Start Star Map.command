#!/bin/zsh
set -e

SCRIPT_DIR="$(cd -- "$(dirname -- "$0")" && pwd)"
cd "$SCRIPT_DIR"

if [[ ! -x ".venv/bin/python" ]]; then
    echo "No local environment was found. Run Setup Star Map.command first."
    read -r "?Press Return to close..."
    exit 1
fi

exec ".venv/bin/python" launch.py "$@"


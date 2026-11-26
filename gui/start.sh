#!/bin/zsh
set -euo pipefail
ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
export PATH="/opt/homebrew/bin:$PATH"
export FILMFACTORY_ROOT="$ROOT_DIR"
cd "$ROOT_DIR"
exec "$ROOT_DIR/vendor/videoturko/.venv/bin/python" -m uvicorn gui.backend.app:app --host 127.0.0.1 --port 8742

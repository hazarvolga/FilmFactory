#!/usr/bin/env bash
# ComfyUI'yi FilmFactory içindeki venv ile başlatır (Apple Silicon / MPS).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
COMFY="$ROOT/vendor/ComfyUI"
VENV="$COMFY/.venv"

if [[ ! -x "$VENV/bin/python" ]]; then
  echo "HATA: ComfyUI venv bulunamadı. Önce: cd vendor/ComfyUI && python3.12 -m venv .venv && .venv/bin/pip install -r requirements.txt" >&2
  exit 1
fi

echo "ComfyUI başlatılıyor: http://127.0.0.1:8188"
echo "Wan 2.2 TI2V-5B modelleri: $COMFY/models/"
exec "$VENV/bin/python" "$COMFY/main.py" --listen 127.0.0.1 --port 8188 "$@"

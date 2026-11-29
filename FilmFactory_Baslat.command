#!/usr/bin/env bash
# FilmFactory Studio — macOS Tek Tikla Kurulum & Baslatma
# Ilk seferde sag tik -> Ac (Open) ile calistirmaniz yeterlidir.

set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

export PATH="/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$PATH"
export FILMFACTORY_ROOT="$ROOT"

echo "=================================================="
echo "  FilmFactory Studio · Kurulum ve Baslatma (macOS)"
echo "=================================================="

# 1. Python ortami
VENV_DIR="$ROOT/vendor/videoturko/.venv"
VENV_PY="$VENV_DIR/bin/python"

if [ ! -x "$VENV_PY" ]; then
  echo "[1/4] Python sanal ortami olusturuluyor..."
  mkdir -p "$ROOT/vendor/videoturko"
  if command -v uv >/dev/null 2>&1; then
    uv venv "$VENV_DIR" --python 3.12 || uv venv "$VENV_DIR"
  elif command -v python3 >/dev/null 2>&1; then
    python3 -m venv "$VENV_DIR"
  else
    echo "HATA: python3 bulunamadi. Once https://www.python.org veya 'brew install python' kurun."
    read -r -p "Kapatmak icin Enter'a basin..."
    exit 1
  fi
fi

# 2. Gerekli Python paketleri (eksikse kur)
if ! "$VENV_PY" -c "import fastapi, uvicorn, httpx, mcp" >/dev/null 2>&1; then
  echo "[2/4] Gerekli Python kutuphaneleri kuruluyor (fastapi, uvicorn, httpx, mcp, pillow, numpy)..."
  PKGS=(fastapi uvicorn httpx pydantic "mcp>=1.6.0" pillow numpy)
  if command -v uv >/dev/null 2>&1; then
    uv pip install --python "$VENV_PY" "${PKGS[@]}"
  else
    "$VENV_PY" -m pip install --upgrade pip >/dev/null 2>&1 || true
    "$VENV_PY" -m pip install "${PKGS[@]}"
  fi
else
  echo "[2/4] Python kutuphaneleri hazir."
fi

# 3. Frontend arayuzu (dist yoksa derle)
if [ ! -f "$ROOT/gui/frontend/dist/index.html" ]; then
  if command -v npm >/dev/null 2>&1; then
    echo "[3/4] Arayuz (React/Vite) ilk kez derleniyor..."
    (cd "$ROOT/gui/frontend" && npm install && npm run build)
  else
    echo "UYARI: Node.js (npm) bulunamadi; arayuz derlenemedi. https://nodejs.org adresinden Node.js kurun."
  fi
else
  echo "[3/4] Arayuz hazir."
fi

# 4. Ajan yeteneklerini (skills) senkronize et (varsa)
if [ -x "$ROOT/scripts/skills-sync.sh" ]; then
  bash "$ROOT/scripts/skills-sync.sh" >/dev/null 2>&1 || true
fi

URL="http://127.0.0.1:8742"
if curl -fsS "$URL/api/health" >/dev/null 2>&1; then
  echo "[4/4] FilmFactory zaten calisiyor — tarayicida aciliyor: $URL"
  open "$URL"
  exit 0
fi

echo "[4/4] FilmFactory Studio baslatiliyor: $URL"
echo "      (Bu pencere acik kaldigi surece uygulama calisir; kapatmak icin Ctrl+C)"
(sleep 2 && open "$URL") &

exec "$VENV_PY" -m uvicorn gui.backend.app:app --host 127.0.0.1 --port 8742

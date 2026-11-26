#!/usr/bin/env bash
set -euo pipefail

export PATH="/opt/homebrew/bin:$PATH"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FF_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
VT_ROOT="$FF_ROOT/vendor/videoturko"

case "${1:-}" in
  --size)
    if [[ ! -d "$VT_ROOT" ]]; then
      echo "vendor/videoturko kurulu degil (0 B)."
      exit 0
    fi
    echo "=== VideoTurko Disk Envanteri ($VT_ROOT) ==="
    du -sh "$VT_ROOT"
    du -sh "$VT_ROOT"/* 2>/dev/null || true
    if [[ -d "$VT_ROOT/model" ]]; then
      echo "--- Modeller ---"
      du -sh "$VT_ROOT/model"/* 2>/dev/null || true
    fi
    exit 0
    ;;
  --clean)
    if [[ ! -d "$VT_ROOT" ]]; then
      echo "vendor/videoturko zaten yok."
      exit 0
    fi
    SIZE="$(du -sh "$VT_ROOT" | awk '{print $1}')"
    rm -rf "$VT_ROOT"
    echo "TEMIZLENDI: $VT_ROOT silindi ($SIZE bosaltildi)."
    exit 0
    ;;
  --help|-h|"")
    echo "Kullanim:"
    echo "  $0 <istem.txt> [kare=56] [genislik=640] [yukseklik=384] [ilk_kare.png]"
    echo "  $0 --size    # Disk kullanimini gosterir"
    echo "  $0 --clean   # Tum VideoTurko motor + modellerini (~31.7 GB) siler"
    echo ""
    echo "Ortam degiskenleri:"
    echo "  TAM_METAL=1  (varsayilan: 1, 48 GB Mac tam Metal hiz modu; 0 ise guvenli CPU offload)"
    exit 0
    ;;
esac

if [[ ! -x "$VT_ROOT/scripts/mac_uret.sh" ]]; then
  echo "HATA: VideoTurko kurulu degil ($VT_ROOT/scripts/mac_uret.sh bulunamadi)." >&2
  exit 1
fi

echo "================================================================="
echo "LISANS UYARISI (MiniMax H3 Community License - Madde V.4):"
echo "Model ve uretilen video ciktilari AB, Birlesik Krallik, Guney Kore"
echo "ve ABD'de kullanilamaz, dagitilamaz veya gosterilemez."
echo "Yalnizca Turkiye kapsamli / kisitlama disi projelerde kullanin."
echo "================================================================="

export VT_ROOT
export TAM_METAL="${TAM_METAL:-1}"
exec "$VT_ROOT/scripts/mac_uret.sh" "$@"

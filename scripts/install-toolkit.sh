#!/usr/bin/env bash
# FilmFactory — seçici, idempotent araç kurulumu
# OTOMATİK ÇALIŞTIRILMAZ. Kullanım:
#   ./scripts/install-toolkit.sh              # güvenli varsayılan set
#   ./scripts/install-toolkit.sh --list       # listeyi göster
#   ./scripts/install-toolkit.sh <repo> ...   # belirtilen repo'ları indir
#
# Güvenlik kuralları:
#   - sudo YOK, global skill klasörüne yazma YOK
#   - hedef: ./vendor/ (bu proje içi)
#   - --depth 1, varlık kontrolü, tekrar çalıştırınca atlar
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENDOR="$ROOT/vendor"
mkdir -p "$VENDOR"

# repo|yaklaşık boyut|not
SAFE_LIST=(
  "alchaincyf/huashu-motion|43 MB|lansman filmi"
  "ANVEAI/motion-pack|küçük|deterministik parçalar"
  "Lob0Garou/opus-visual-motion-engine|küçük|render QA"
  "unclejobs-ai/motion-video-skill|küçük|7 kapılı promo hattı"
  "Sunwood-ai-labs/hyperframes-motion-reel-skill|küçük|120 BPM showreel"
  "ItsssssJack/claude-video-2|küçük|21 look"
  "Liamrjohnston/remotion-motion-graphics-skill|küçük|anti-slop Remotion"
  "heygen-com/hyperframes|554 MB|ana render motoru (opsiyonel, npm yeterli)"
)

OPTIONAL_LIST=(
  "storytold/effectcraft|küçük|AE benzeri GUI (gerçek repo)"
  "getopenscreen/openscreen|291 MB|ekran kaydı"
  "Comfy-Org/ComfyUI|109 MB|AI video motoru"
  "Wan-Video/Wan2.2|küçük|Apache-2.0 video modeli"
  "nexu-io/open-design|3.6 GB|DİKKAT — çok büyük"
  "pbakaus/impeccable|932 MB|DİKKAT — büyük"
)

RED_LIST=(
  "Vincentwei1021/anything2explainer|PolyForm NC — İNDİRME"
  "feitangyuan/onetake|PolyForm NC — İNDİRME"
  "effectcraft-app/effectcraft|gölge repo — İNDİRME"
  "lemomo-ai/lemo-opuscar|stil promptları CC BY-NC — İNDİRME"
)

if [[ "${1:-}" == "--list" ]]; then
  echo "GÜVENLİ (varsayılan):"; printf '  %s\n' "${SAFE_LIST[@]}"
  echo "OPSİYONEL:"; printf '  %s\n' "${OPTIONAL_LIST[@]}"
  echo "KIRMIZI (asla):"; printf '  %s\n' "${RED_LIST[@]}"
  exit 0
fi

if (( $# > 0 )) && [[ "$1" != --* ]]; then
  TARGETS=("$@")
else
  TARGETS=()
  for e in "${SAFE_LIST[@]}"; do TARGETS+=("${e%%|*}"); done
fi

for repo in "${TARGETS[@]}"; do
  # kırmızı listede mi?
  for bad in "${RED_LIST[@]}"; do
    [[ "${bad%%|*}" == "$repo" ]] && { echo "RED: $repo atlandı (${bad#*|})"; continue 2; }
  done
  dir="$VENDOR/${repo##*/}"
  if [[ -d "$dir/.git" ]]; then
    echo "SKIP: $repo (zaten var)"
  else
    echo "CLONE: $repo -> $dir"
    git clone --depth 1 --quiet "https://github.com/$repo.git" "$dir"
  fi
done

echo "Tamamlandı. Klasör: $VENDOR"
echo "Not: Hiçbir global ayar veya skill klasörü değiştirilmedi."

#!/usr/bin/env bash
# FilmFactory skill paketlerini tum ajan skill klasorlerine kopyalar (tek komut).
#   ./scripts/skills-sync.sh            # kopyala
#   ./scripts/skills-sync.sh --dry-run  # neyin nereye gidecegini goster
#   ./scripts/skills-sync.sh --kaldir   # paketi hedef klasorlerden sil (kaynak FilmFactory/skills'te kalir)
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FF_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
PAKETLER=("sinema-studyo")
HEDEFLER=(
  "$HOME/.claude/skills"
  "$HOME/.agents/skills"
  "$HOME/.codex/skills"
  "$HOME/.gemini/skills"
  "$HOME/.gemini/config/skills"
  "$HOME/.mlx-serve/skills"
  "$HOME/.config/opencode/skills"
)
MOD="${1:-}"

for paket in "${PAKETLER[@]}"; do
  KAYNAK="$FF_ROOT/skills/$paket"
  if [[ ! -f "$KAYNAK/SKILL.md" ]]; then
    echo "HATA: $KAYNAK/SKILL.md yok." >&2
    exit 1
  fi
  for hedef in "${HEDEFLER[@]}"; do
    if [[ ! -d "$hedef" ]]; then
      echo "atlandi (klasor yok): $hedef"
      continue
    fi
    case "$MOD" in
      --dry-run) echo "kopyalanacak: $KAYNAK -> $hedef/$paket" ;;
      --kaldir)  rm -rf "${hedef:?}/$paket"; echo "kaldirildi: $hedef/$paket" ;;
      *)
        rsync -a --delete --exclude "__pycache__" "$KAYNAK/" "$hedef/$paket/"
        echo "senkron: $hedef/$paket"
        ;;
    esac
  done
done

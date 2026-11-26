#!/usr/bin/env bash
# sinema-studyo kurulum betigi (macOS / Linux)
#
#   ./install.sh                       # bulunan ajan klasorlerine kopyalar (yoksa ~/.agents/skills)
#   ./install.sh --link                # kopya yerine sembolik bag (gelistirirken; tek kaynak)
#   ./install.sh --hedef claude,codex,opencode,antigravity   # klasor yoksa olusturarak kur
#   ./install.sh --dry-run             # neyin nereye gidecegini goster
#   ./install.sh --remove              # tum ajan klasorlerinden kaldir
#
# Ajan -> klasor:
#   claude       ~/.claude/skills                (Claude Code; OpenCode da okur)
#   codex        ~/.agents/skills                (Codex; OpenCode ve Antigravity workspace uyumlu)
#   opencode     ~/.config/opencode/skills
#   antigravity  ~/.gemini/config/skills         (Antigravity IDE/App global)
#                ~/.gemini/antigravity-cli/skills (Antigravity CLI)
#                ~/.gemini/antigravity/skills    (eski yol, varsa)
set -euo pipefail

SRC="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
NAME="sinema-studyo"
MOD="kopya"
HEDEF=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --link) MOD="link" ;;
    --dry-run) MOD="dry" ;;
    --remove) MOD="remove" ;;
    --hedef) HEDEF="$2"; shift ;;
    -h|--help) sed -n 2,16p "$0"; exit 0 ;;
    *) echo "bilinmeyen secenek: $1" >&2; exit 1 ;;
  esac
  shift
done

dirs_for() {
  case "$1" in
    claude) echo "$HOME/.claude/skills" ;;
    codex) echo "$HOME/.agents/skills" ;;
    opencode) echo "$HOME/.config/opencode/skills" ;;
    antigravity) echo "$HOME/.gemini/config/skills $HOME/.gemini/antigravity-cli/skills" ;;
    *) echo "bilinmeyen ajan: $1" >&2; exit 1 ;;
  esac
}

TUM=("$HOME/.claude/skills" "$HOME/.agents/skills" "$HOME/.config/opencode/skills" "$HOME/.gemini/config/skills"
     "$HOME/.gemini/antigravity-cli/skills" "$HOME/.gemini/antigravity/skills" "$HOME/.codex/skills" "$HOME/.mlx-serve/skills")

TARGETS=()
OLUSTUR=0
if [[ -n "$HEDEF" ]]; then
  OLUSTUR=1
  IFS=',' read -ra AJANLAR <<< "$HEDEF"
  for a in "${AJANLAR[@]}"; do
    for d in $(dirs_for "$a"); do TARGETS+=("$d"); done
  done
else
  for d in "${TUM[@]}"; do [[ -d "$d" ]] && TARGETS+=("$d"); done
  if [[ ${#TARGETS[@]} -eq 0 ]]; then TARGETS=("$HOME/.agents/skills"); OLUSTUR=1; fi
fi

for dir in "${TARGETS[@]}"; do
  hedef="$dir/$NAME"
  if [[ "$(cd "$dir" 2>/dev/null && pwd -P)/$NAME" == "$SRC" ]]; then
    echo "kaynak klasor, atlandi: $hedef"; continue
  fi
  case "$MOD" in
    dry) echo "kurulacak ($([[ $OLUSTUR -eq 1 ]] && echo 'klasor olusturularak' || echo 'mevcut klasor')): $hedef" ;;
    remove) rm -rf "${hedef:?}"; echo "kaldirildi: $hedef" ;;
    link)
      mkdir -p "$dir"; rm -rf "${hedef:?}"; ln -s "$SRC" "$hedef"; echo "baglandi: $hedef -> $SRC" ;;
    kopya)
      mkdir -p "$dir"
      if command -v rsync >/dev/null 2>&1; then
        rsync -a --delete --exclude "__pycache__" --exclude ".git" --exclude "__MACOSX" --exclude ".DS_Store" \
          --exclude "Filmler" "$SRC/" "$hedef/"
      else
        rm -rf "${hedef:?}"; mkdir -p "$hedef"
        (cd "$SRC" && tar --exclude "__pycache__" --exclude ".git" --exclude "__MACOSX" --exclude ".DS_Store" \
          --exclude "Filmler" -cf - .) | (cd "$hedef" && tar -xf -)
      fi
      echo "kuruldu: $hedef" ;;
  esac
done

if [[ "$MOD" == "kopya" || "$MOD" == "link" ]]; then
  KONF="$HOME/.config/sinema-studyo/config.json"
  if [[ ! -f "$KONF" ]]; then
    mkdir -p "$(dirname "$KONF")"; cp "$SRC/config.example.json" "$KONF"
    echo "ayar dosyasi olusturuldu: $KONF (yollari duzenle)"
  fi
  chmod +x "$SRC"/scripts/*.py 2>/dev/null || true
  echo
  echo "Kontrol: python3 \"$SRC/scripts/sinema.py\" doctor"
  echo "Not: OpenCode ~/.claude/skills ve ~/.agents/skills klasorlerini de okur; ayni ad bir kez gorunur."
fi

#!/usr/bin/env bash
# Ucuncu taraf repolari vendor/ altina, vendor.lock'ta sabitlenen commit ile indirir.
#   ./scripts/bootstrap.sh            # hepsini indir
#   ./scripts/bootstrap.sh --list     # neyin indirilecegini goster
# Not: vendor/videoturko (H3 uretim hatti) ve model agirliklari bu depoda YOKTUR; docs/KURULUM.md ve
# vendor/videoturko/docs/LISANS_UYARISI.md (kurulumdan sonra) yonergesini izleyin. Agirliklari kendi
# lisans onayinizla indirirsiniz.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
LOCK="$ROOT/vendor.lock"
[[ -f "$LOCK" ]] || { echo "HATA: $LOCK yok" >&2; exit 1; }
while read -r ad url sha; do
  [[ -z "${ad:-}" || "$ad" == \#* ]] && continue
  if [[ "${1:-}" == "--list" ]]; then echo "$ad  $url  ${sha:0:10}"; continue; fi
  hedef="$ROOT/vendor/$ad"
  if [[ -d "$hedef/.git" ]]; then echo "var: $ad"; continue; fi
  mkdir -p "$ROOT/vendor"
  git clone --quiet "$url" "$hedef"
  git -C "$hedef" checkout --quiet "$sha"
  echo "indirildi: $ad @ ${sha:0:10}"
done < "$LOCK"

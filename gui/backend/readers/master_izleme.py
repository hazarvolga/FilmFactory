"""Master izleme kaydı (salt okuma): `08_teslim/.izlenenler.json` (gizli dosya) içinde {rel_path: {boyut, mtime, zaman}}.

Kayıt yalnız dosyanın izlendiği andaki boyutu ve mtime'ı ile eşleşirse "izlendi" sayılır; master yeniden
yazılınca kayıt bayatlar.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

IZLEME_KAYDI_REL = "08_teslim/.izlenenler.json"  # gizli: .bak ve .lock da gizli adla yazilir


def izleme_kaydi_yolu(film_dir: Path) -> Path:
    return film_dir / IZLEME_KAYDI_REL


def izleme_kaydi_oku(film_dir: Path) -> dict[str, Any]:
    """Kaydı okur; yoksa ya da bozuksa boş sözlük."""
    try:
        veri = json.loads(izleme_kaydi_yolu(film_dir).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return veri if isinstance(veri, dict) else {}


def izlendi_mi(kayit: dict[str, Any], rel_path: str, boyut: int, mtime: float) -> bool:
    girdi = kayit.get(rel_path)
    if not isinstance(girdi, dict):
        return False
    return girdi.get("boyut") == boyut and girdi.get("mtime") == mtime

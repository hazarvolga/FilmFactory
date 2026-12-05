"""Master izleme kaydı yazımı: yalnız master listesindeki, proje içindeki bir dosya için."""

from __future__ import annotations

import datetime
import json
from typing import Any

from fastapi import HTTPException

from ..guards import get_project_dir, resolve_project_path
from ..readers import read_master
from ..readers.master_izleme import izleme_kaydi_oku, izleme_kaydi_yolu
from ._io import _file_lock, atomic_write_text_unlocked


def mark_master_watched(slug: str, rel_path: str) -> dict[str, Any]:
    """`rel_path` master listesindeyse boyut + mtime ile izlendi kaydı yazar (kilitli, atomik)."""
    hedef = resolve_project_path(slug, rel_path, must_exist=True)
    if not hedef.is_file():
        raise HTTPException(status_code=400, detail="Yalnız master dosyası izlendi olarak işaretlenebilir.")
    if rel_path not in {m["rel_path"] for m in read_master(slug)["masters"]}:
        raise HTTPException(status_code=400, detail=f"Master listesinde değil: {rel_path}")
    film_dir = get_project_dir(slug)
    st = hedef.stat()
    girdi = {
        "boyut": st.st_size,
        "mtime": st.st_mtime,
        "zaman": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
    }
    yol = izleme_kaydi_yolu(film_dir)
    with _file_lock(yol):
        yeni = {**izleme_kaydi_oku(film_dir), rel_path: girdi}
        atomic_write_text_unlocked(yol, json.dumps(yeni, ensure_ascii=False, indent=2) + "\n")
    return {"ok": True, "rel_path": rel_path, "izlendi": True}

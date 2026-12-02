"""Dinamik kod sablon manifest kayit defteri (tek dogruluk kaynagi)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")

YERLESIK_SABLONLAR: tuple[dict[str, Any], ...] = (
    {
        "id": "pafta",
        "ad": "Teknik Pafta",
        "kategori": "2d",
        "gpu": False,
        "kaynak": "yerlesik",
        "aciklama": "Izgarali teknik bilgi karti ve plan ozeti",
    },
    {
        "id": "baslik",
        "ad": "Baslik Karti",
        "kategori": "2d",
        "gpu": False,
        "kaynak": "yerlesik",
        "aciklama": "Bolum ve giris baslik karti",
    },
    {
        "id": "veri",
        "ad": "Veri Grafigi",
        "kategori": "2d",
        "gpu": False,
        "kaynak": "yerlesik",
        "aciklama": "JSON surumlu bar, cizgi, KPI ve zaman cizelgesi",
    },
    {
        "id": "jenerik",
        "ad": "Jenerik",
        "kategori": "2d",
        "gpu": False,
        "kaynak": "yerlesik",
        "aciklama": "Kayan kapanis jenerigi",
    },
    {
        "id": "mimari",
        "ad": "Mimari 3B",
        "kategori": "3d",
        "gpu": True,
        "kaynak": "yerlesik",
        "aciklama": "Three.js 2-nokta perspektif + 2x SSAA mimari sahne",
    },
    {
        "id": "sahne3d",
        "ad": "Sahne 3B (GLB)",
        "kategori": "3d",
        "gpu": True,
        "kaynak": "yerlesik",
        "aciklama": "Three.js GLB/Draco 3B sahne, kamera ve ortam gecisi",
    },
)


def _ozel_manifest_oku(yol: Path) -> dict[str, Any] | None:
    try:
        veri = json.loads(yol.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    if not isinstance(veri, dict):
        return None
    sid = str(veri.get("id") or "").strip().lower()
    ad = str(veri.get("ad") or "").strip()
    if not _ID_RE.fullmatch(sid) or not ad:
        return None
    kategori = str(veri.get("kategori") or "2d").strip().lower()
    if kategori not in ("2d", "3d"):
        kategori = "2d"
    return {
        "id": sid,
        "ad": ad[:60],
        "kategori": kategori,
        "gpu": bool(veri.get("gpu", kategori == "3d")),
        "kaynak": "proje",
        "aciklama": str(veri.get("aciklama") or "").strip()[:160],
    }


def sablonlari_listele(film_dir: Path | str | None = None) -> list[dict[str, Any]]:
    """Yerlesik 6 sablon + (varsa) film icindeki `03_previz/kod/templates/*/manifest.json` kayitlarini dondurur."""
    sonuc: dict[str, dict[str, Any]] = {s["id"]: dict(s) for s in YERLESIK_SABLONLAR}
    if film_dir:
        kok = Path(film_dir) / "03_previz" / "kod" / "templates"
        if kok.is_dir():
            for mf in sorted(kok.glob("*/manifest.json")):
                kayit = _ozel_manifest_oku(mf)
                if kayit and kayit["id"] not in sonuc:
                    sonuc[kayit["id"]] = kayit
    return list(sonuc.values())

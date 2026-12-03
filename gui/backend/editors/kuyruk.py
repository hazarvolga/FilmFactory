"""P3 plan gecisi alanlari: hareket kuyrugu (chain_tail_s, chain_tail_ref) ve ref_video dogrulamasi.

Cekim tarafindaki kurallarla ayni (cekim_kuyrugu.kuyruk_suresi / kuyruk_referansi / _ref_yolu): ekran
gecersiz degeri yazmaz, cekim de durmaz.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

from fastapi import HTTPException

KUYRUK_MIN_S, KUYRUK_MAX_S = 0.5, 1.0
REF_VIDEO_UZANTILARI = (".mp4", ".mov", ".m4v")
KUYRUK_ALANLARI = ("chain_tail_s", "chain_tail_ref")


def _ref_video_yolu(film_dir: Path, goreli: str) -> str:
    """Film klasoru icindeki bir video dosyasi ya da kare klasoru; degilse 422."""
    temiz = goreli.strip()
    if temiz.startswith("/") or "\x00" in temiz:
        raise HTTPException(status_code=422, detail="ref_video film klasorune gore goreli bir yol olmali.")
    kok = film_dir.resolve()
    yol = (kok / temiz).resolve()
    if not yol.is_relative_to(kok):
        raise HTTPException(status_code=422, detail="ref_video film klasorunun disina cikamaz.")
    if not yol.exists():
        raise HTTPException(status_code=422, detail=f"ref_video bulunamadi: {temiz}")
    if yol.is_file() and yol.suffix.lower() not in REF_VIDEO_UZANTILARI:
        raise HTTPException(
            status_code=422, detail=f"ref_video bir video ({', '.join(REF_VIDEO_UZANTILARI)}) ya da kare klasoru olmali."
        )
    return temiz


def kuyruk_alanlarini_uygula(
    target: dict[str, Any],
    film_dir: Path,
    *,
    chain_tail_s: float | None,
    chain_tail_ref: bool | None,
    ref_video: str | None,
) -> None:
    """Plan sozlugune P3 alanlarini yazar (yerinde; cagiran yeni shotlist'i atomik yazar). Gecersizde 422."""
    if chain_tail_s is not None:
        if float(chain_tail_s) == 0:
            for alan in KUYRUK_ALANLARI:
                target.pop(alan, None)
        else:
            if not target.get("chain_from"):
                raise HTTPException(status_code=422, detail="chain_tail_s yalniz chain_from'lu (zincirli) planda kullanilir.")
            if not KUYRUK_MIN_S <= float(chain_tail_s) <= KUYRUK_MAX_S:
                raise HTTPException(
                    status_code=422, detail=f"chain_tail_s {KUYRUK_MIN_S:g}-{KUYRUK_MAX_S:g} sn arasinda olmali (0 kaldirir)."
                )
            target["chain_tail_s"] = round(float(chain_tail_s), 3)

    if ref_video is not None:
        if ref_video.strip():
            target["ref_video"] = _ref_video_yolu(film_dir, ref_video)
        else:
            target.pop("ref_video", None)

    if chain_tail_ref is not None:
        if not chain_tail_ref:
            target.pop("chain_tail_ref", None)
        elif not target.get("chain_tail_s"):
            raise HTTPException(status_code=422, detail="chain_tail_ref icin once chain_tail_s (0.5-1 sn) yazilmali.")
        else:
            target["chain_tail_ref"] = True

    if target.get("chain_tail_ref") and target.get("ref_video"):
        raise HTTPException(status_code=422, detail="chain_tail_ref ile ref_video birlikte kullanilamaz (tek referans videosu).")


def kuyruk_bilgisi(target: dict[str, Any]) -> dict[str, Any]:
    """Meta yanitindaki P3 alanlari."""
    return {
        "chain_tail_s": target.get("chain_tail_s"),
        "chain_tail_ref": bool(target.get("chain_tail_ref")),
        "ref_video": target.get("ref_video") or "",
    }

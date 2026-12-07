"""Continuity suggestions from the brief and the shot list (local language model). Nothing is saved here.

The core lives in the skill (`_sureklilik.py`) so the autopilot (`sinema.py hikaye sureklilik --yaz`) and the GUI
propose the same characters, locations, objects and times. This wrapper only maps skill errors to HTTP errors.
"""

from __future__ import annotations  # noqa: I001  (skill import must follow brief_draft's sys.path setup)

from collections.abc import Callable
from pathlib import Path
from typing import Any

from fastapi import HTTPException

from .brief_draft import _yorumcu  # noqa: F401  (puts the skill scripts on sys.path)

import _bulut_kullanim  # skill module
import _kart_oner  # skill module
import _kilit_oneri  # skill module
import _kimlik  # skill module
import _kimlik_eslestir  # skill module
import _sureklilik  # skill module

GRUPLAR = _sureklilik.GRUPLAR
temiz_id = _sureklilik.temiz_id


def draft_continuity(brief_md: str, shots: list[dict[str, Any]],
                     gonder: Callable[[dict[str, Any]], dict[str, Any]] | None = None, anlatim: str = "",
                     kayitli: str = "", *, film: str | Path = "") -> dict[str, Any]:
    """Returns {oneri: {...}, uyarilar: [...]}; raises HTTPException with a plain reason on failure.
    `kayitli`: saved ids block (`_kimlik.kayitli_ozet`) so the model reuses them instead of inventing new ids."""
    try:
        with _bulut_kullanim.film_baglami(film):
            return _sureklilik.oner(brief_md, shots, gonder=gonder, anlatim=anlatim, kayitli=kayitli)
    except _sureklilik.OneriHatasi as exc:
        raise HTTPException(status_code=422 if exc.kod == 2 else exc.kod, detail=exc.mesaj) from exc


def saved_ids_summary(continuity: dict[str, Any]) -> str:
    """Saved continuity ids as the model sees them ('group: id = Turkish name')."""
    return _kimlik.kayitli_ozet(continuity or {})


def drop_registered(sonuc: dict[str, Any], continuity: dict[str, Any]) -> dict[str, Any]:
    """Removes proposals that repeat a saved identity under another spelling or TR/EN synonym.
    The exact same id stays (the screen never overwrites a saved card). Returns a new result; nothing is saved."""
    oneri, zaten_kayitli, uyarilar = _sureklilik.kayitlilari_ayikla_ayrintili(sonuc.get("oneri") or {}, continuity or {})
    out: dict[str, Any] = {
        **sonuc,
        "oneri": oneri,
        "uyarilar": [*(sonuc.get("uyarilar") or []), *uyarilar],
    }
    if "yeni_oneriler" in sonuc:
        kalan_yeni, zaten_yeni = _kimlik_eslestir.yeni_onerileri_suz(sonuc.get("yeni_oneriler") or [], continuity or {})
        out["yeni_oneriler"] = kalan_yeni
        zaten_kayitli = [*zaten_kayitli, *zaten_yeni]
    if zaten_kayitli:
        out["zaten_kayitli"] = zaten_kayitli
    return out


def apply_lock_suggestions(
    sonuc: dict[str, Any],
    brief_md: str,
    anlatim: str = "",
    continuity: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Applies brief-derived capture_lock/grade_lock suggestions when empty or template-default; never overwrites director locks."""
    return _kilit_oneri.taslaga_uygula(sonuc, brief_md, anlatim, mevcut_continuity=continuity)


def enrich_draft(film: Path, sonuc: dict[str, Any]) -> dict[str, Any]:
    """Enriches every proposed card with its own tab profile and the screenplay evidence (same core as "AI ile Oner").
    Nothing is saved; a card with no valid design keeps its short description and gets a warning."""
    with _bulut_kullanim.film_baglami(film):
        oneri, uyarilar = _kart_oner.toplu_zenginlestir(film, sonuc.get("oneri") or {})
    return {**sonuc, "oneri": oneri, "uyarilar": [*(sonuc.get("uyarilar") or []), *uyarilar]}


def fix_continuity(
    film: Path,
    kimlik: str,
    *,
    grup: str | None = None,
    onizle: bool = True,
    if_match: str | None = None,
    aday_token: str | None = None,
    gonder: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
) -> tuple[dict[str, Any], bool]:
    """SK-7a: Fixes an existing continuity identity description (preview caches candidate; apply requires aday_token).
    Returns (payload, llm_used); maps skill errors to HTTPException (404/409/422/502/503)."""
    try:
        with _bulut_kullanim.film_baglami(film):
            res = _sureklilik.kimlik_tarif_duzelt(
                film,
                kimlik,
                grup=grup,
                onizle=onizle,
                if_match=if_match,
                aday_token=aday_token,
                gonder=gonder,
            )
    except _sureklilik.OneriHatasi as exc:
        raise HTTPException(status_code=422 if exc.kod == 2 else exc.kod, detail=exc.mesaj) from exc
    llm_used = bool(res.pop("_llm_kullanildi", False))
    return res, llm_used

"""Director approval routes: gate status, storyboard approval (KILIT 1), theme approval, picture lock (KILIT 2).

Every write here is the director's own click with their own words: nothing in this module writes an approval by itself.
Picture lock is advisory (spec R14): no gate or command waits for it.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .. import models_scan  # noqa: F401  (puts the skill scripts on sys.path)
from ..approvals import approve, read_approvals, remove_record, revoke
from ..guards import get_project_dir, validate_slug

import _kapi  # skill module, on sys.path via models_scan  # isort: skip
import _uretim_durum  # skill module, on sys.path via models_scan  # isort: skip

logger = logging.getLogger(__name__)

router = APIRouter(tags=["approvals"])


class StoryboardApprovalRequest(BaseModel):
    note: str = ""


class ThemeApprovalRequest(BaseModel):
    tema: str = "A"
    note: str = ""


class PictureLockRequest(BaseModel):
    note: str = ""


KILIT_UYARISI = ("Onay kaydedildi ancak kilit geçmişi güncellenemedi; otomatik pilot bu filmde duraklatılmış kalabilir. "
                 "Sorun sürerse 00_brief/kilit_gecmisi.json dosyasını kontrol edin.")


async def _lock_history(slug: str, kilit: str, kaldirildi: bool) -> str:
    """Best effort (used AFTER the approval changed): a history failure never turns that into a 500.
    Returns a Turkish warning for the response, or "". Not used for KILIT 1 removal (see revoke_storyboard)."""
    try:
        await asyncio.to_thread(_uretim_durum.kilit_gecmisi_yaz, get_project_dir(slug), kilit, kaldirildi)
    except Exception:
        logger.warning("Kilit gecmisi yazilamadi (%s, %s)", slug, kilit, exc_info=True)
        return KILIT_UYARISI
    return ""


def _with_warning(result: dict[str, Any], uyari: str) -> dict[str, Any]:
    return {**result, "kilit_uyarisi": uyari} if uyari else result


@router.get("/projects/{slug}/approvals")
async def get_approvals(slug: str) -> dict[str, Any]:
    """Kapi durumu + kurgu kilidi (`picture_lock`: yok|ok|bayat). Kilit hesabi yalniz bu rotada ve GUI surecinde
    yapilir (kurgu imzasi `_miks_kaynak` surec ici onbellegini kullanir); kapi denetimi yapan diger `read_approvals`
    cagrilari bu maliyeti odemez. Hesap hata verirse alan yazilmaz (arayuz eski davranisa duser)."""
    validate_slug(slug)
    data = await read_approvals(slug)
    try:
        durum = await asyncio.to_thread(_kapi.picture_lock_durumu, get_project_dir(slug))
    except Exception:
        logger.warning("Kurgu kilidi durumu hesaplanamadi (%s)", slug, exc_info=True)
        return data
    return {**data, "picture_lock": durum}


@router.post("/projects/{slug}/approvals/storyboard")
async def approve_storyboard(slug: str, body: StoryboardApprovalRequest) -> dict[str, Any]:
    validate_slug(slug)
    result = await approve(slug, "storyboard", body.note)
    return _with_warning(result, await _lock_history(slug, "kilit_1", False))


@router.delete("/projects/{slug}/approvals/storyboard")
async def revoke_storyboard(slug: str) -> dict[str, Any]:
    """KILIT 1 removal is a safety input for the autopilot: the history record is written FIRST and must succeed,
    otherwise the approval stays and the pilot cannot silently re-approve. A failed revoke rolls the history back."""
    validate_slug(slug)
    film = get_project_dir(slug)
    try:
        onceki, yazilan = await asyncio.to_thread(_uretim_durum.kilit_kaldir, film, "kilit_1")
    except Exception as exc:
        logger.exception("KILIT 1 gecmisi yazilamadi, onay kaldirilmadi (%s)", slug)
        raise HTTPException(status_code=500, detail="Kilit geçmişi yazılamadı; storyboard onayı kaldırılmadı.") from exc
    try:
        await remove_record(slug, "storyboard")
    except Exception:
        # the record was NOT removed: undo our history write, but only if nobody changed it meanwhile
        try:
            await asyncio.to_thread(_uretim_durum.kilit_gecmisi_geri_yukle, film, "kilit_1", onceki, yazilan)
        except Exception:
            logger.warning("KILIT 1 gecmisi geri alinamadi (%s)", slug, exc_info=True)
        raise
    try:  # the record is gone from here on: the history stays whatever the re-read does
        return await read_approvals(slug)
    except Exception:
        logger.warning("Storyboard onayi kaldirildi ama onay durumu yeniden okunamadi (%s)", slug, exc_info=True)
        return {"geri_alindi": "storyboard"}


@router.post("/projects/{slug}/approvals/tema")
async def approve_theme(slug: str, body: ThemeApprovalRequest) -> dict[str, Any]:
    validate_slug(slug)
    return await approve(slug, "tema", body.note, tema=body.tema)


@router.post("/projects/{slug}/approvals/picture-lock")
async def approve_picture_lock(slug: str, body: PictureLockRequest) -> dict[str, Any]:
    validate_slug(slug)
    result = await approve(slug, "picture_lock", body.note)
    return _with_warning(result, await _lock_history(slug, "kilit_2", False))


@router.delete("/projects/{slug}/approvals/picture-lock")
async def revoke_picture_lock(slug: str) -> dict[str, Any]:
    validate_slug(slug)
    result = await revoke(slug, "picture_lock")
    return _with_warning(result, await _lock_history(slug, "kilit_2", True))

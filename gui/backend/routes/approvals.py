"""Director approval routes: gate status, storyboard approval (KILIT 1), theme approval, picture lock (KILIT 2).

Every write here is the director's own click with their own words: nothing in this module writes an approval by itself.
Picture lock is advisory (spec R14): no gate or command waits for it.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel

from .. import models_scan  # noqa: F401  (puts the skill scripts on sys.path)
from ..approvals import approve, read_approvals, revoke
from ..guards import get_project_dir, validate_slug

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


async def _lock_history(slug: str, kilit: str, kaldirildi: bool) -> None:
    """Best effort: the approval record already changed; a history write failure never turns that into a 500."""
    try:
        await asyncio.to_thread(_uretim_durum.kilit_gecmisi_yaz, get_project_dir(slug), kilit, kaldirildi)
    except Exception:
        logger.warning("Kilit gecmisi yazilamadi (%s, %s)", slug, kilit, exc_info=True)


@router.get("/projects/{slug}/approvals")
async def get_approvals(slug: str) -> dict[str, Any]:
    validate_slug(slug)
    return await read_approvals(slug)


@router.post("/projects/{slug}/approvals/storyboard")
async def approve_storyboard(slug: str, body: StoryboardApprovalRequest) -> dict[str, Any]:
    validate_slug(slug)
    result = await approve(slug, "storyboard", body.note)
    await _lock_history(slug, "kilit_1", False)
    return result


@router.delete("/projects/{slug}/approvals/storyboard")
async def revoke_storyboard(slug: str) -> dict[str, Any]:
    validate_slug(slug)
    result = await revoke(slug, "storyboard")
    await _lock_history(slug, "kilit_1", True)
    return result


@router.post("/projects/{slug}/approvals/tema")
async def approve_theme(slug: str, body: ThemeApprovalRequest) -> dict[str, Any]:
    validate_slug(slug)
    return await approve(slug, "tema", body.note, tema=body.tema)


@router.post("/projects/{slug}/approvals/picture-lock")
async def approve_picture_lock(slug: str, body: PictureLockRequest) -> dict[str, Any]:
    validate_slug(slug)
    result = await approve(slug, "picture_lock", body.note)
    await _lock_history(slug, "kilit_2", False)
    return result


@router.delete("/projects/{slug}/approvals/picture-lock")
async def revoke_picture_lock(slug: str) -> dict[str, Any]:
    validate_slug(slug)
    result = await revoke(slug, "picture_lock")
    await _lock_history(slug, "kilit_2", True)
    return result

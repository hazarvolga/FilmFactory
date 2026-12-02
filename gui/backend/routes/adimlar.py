"""Omurga: filmin tek adim kaydina gore durust durumu (gecti / kaldi / onay_bekliyor / tanimsiz ...). Salt okunur."""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter

from .. import models_scan  # noqa: F401  (puts the skill scripts on sys.path)
from ..guards import get_project_dir, validate_slug

import _adim_durumu  # skill module, on sys.path via models_scan  # isort: skip

router = APIRouter(tags=["adimlar"])


@router.get("/projects/{slug}/adimlar")
async def get_adimlar(slug: str) -> dict[str, Any]:
    validate_slug(slug)
    film = get_project_dir(slug)
    return await asyncio.to_thread(_adim_durumu.hesapla, film)

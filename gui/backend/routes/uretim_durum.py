"""Uretim durumu (read-only signals for the 13-step strip) and the director's music mode choice.

GET never writes. PUT /muzik-modu is the Brief toggle's click; it changes only front-end behaviour (spec R13).
"""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .. import models_scan  # noqa: F401  (puts the skill scripts on sys.path)
from ..guards import get_project_dir

import _uretim_durum  # skill module, on sys.path via models_scan  # isort: skip

router = APIRouter(tags=["uretim-durum"])


class MuzikModuRequest(BaseModel):
    mod: str  # checked by the skill so the 422 carries its Turkish message


@router.get("/projects/{slug}/uretim-durum")
async def get_uretim_durum(slug: str) -> dict[str, Any]:
    film = get_project_dir(slug)
    return await asyncio.to_thread(_uretim_durum.hesapla, film)


@router.put("/projects/{slug}/muzik-modu")
async def put_muzik_modu(slug: str, body: MuzikModuRequest) -> dict[str, Any]:
    film = get_project_dir(slug)
    try:
        await asyncio.to_thread(_uretim_durum.muzik_modu_yaz, film, body.mod)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return await asyncio.to_thread(_uretim_durum.hesapla, film)

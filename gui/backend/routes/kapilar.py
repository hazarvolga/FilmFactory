"""Four production gates report (script, look, production, editorial). Read-only; wraps `_uretim_kapilari`."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException

from .. import models_scan  # noqa: F401  (puts the skill scripts on sys.path)
from ..guards import get_project_dir

import _uretim_kapilari  # skill module, on sys.path via models_scan  # isort: skip

router = APIRouter(tags=["kapilar"])


@router.get("/projects/{slug}/kapilar")
async def gates_report(slug: str) -> dict[str, Any]:
    film = get_project_dir(slug)
    try:
        return _uretim_kapilari.dort_kapi_raporu(film)
    except SystemExit as exc:  # skill helpers exit on corrupt JSON
        raise HTTPException(status_code=422, detail="Kapi raporu icin bir proje dosyasi okunamadi (bozuk JSON).") from exc

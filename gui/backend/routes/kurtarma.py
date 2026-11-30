"""Recovery (kurtarma): minimal-diff retry plan for a failed shot. Read-only; wraps skill `_kurtarma`."""

from __future__ import annotations

import re
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from .. import models_scan  # noqa: F401  (puts the skill scripts on sys.path)
from ..guards import get_project_dir

import _kurtarma  # skill module, on sys.path via models_scan  # isort: skip
import _ortak  # skill module  # isort: skip

router = APIRouter(tags=["kurtarma"])

SHOT_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,80}$")
ERROR_CLASS_RE = re.compile(r"^[A-Za-z0-9_ -]{0,60}$")


class RecoveryRequest(BaseModel):
    shot_id: str
    hata_sinifi: str = "genel"
    deneme_no: int = Field(default=1, ge=1, le=99)


def _find_shot(film, shot_id: str) -> dict[str, Any]:
    try:
        shotlist = _ortak.json_oku(film / _kurtarma.SHOTLIST_REL, {"shots": []})
    except SystemExit as exc:
        raise HTTPException(status_code=422, detail="shotlist.json okunamadi (bozuk JSON).") from exc
    for shot in shotlist.get("shots", []) if isinstance(shotlist, dict) else []:
        if isinstance(shot, dict) and shot.get("id") == shot_id:
            return shot
    raise HTTPException(status_code=404, detail=f"Plan bulunamadi: {shot_id}")


@router.post("/projects/{slug}/kurtarma/plan")
async def recovery_plan(slug: str, req: RecoveryRequest) -> dict[str, Any]:
    film = get_project_dir(slug)
    if not SHOT_ID_RE.match(req.shot_id):
        raise HTTPException(status_code=400, detail=f"Gecersiz plan kimligi: '{req.shot_id}'.")
    if not ERROR_CLASS_RE.match(req.hata_sinifi):
        raise HTTPException(status_code=400, detail="Gecersiz hata sinifi.")
    shot = _find_shot(film, req.shot_id)
    try:
        plan = _kurtarma.minimal_diff_plan(shot, req.hata_sinifi, req.deneme_no)
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"shot_id": req.shot_id, "max_deneme": _kurtarma.MAX_DENEME, "plan": plan}

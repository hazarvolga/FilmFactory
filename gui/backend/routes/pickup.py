"""Pickup queue (05_kurgu/pickup_kuyrugu.json): list, add and update state. Wraps skill `_pickup`."""

from __future__ import annotations

import re
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .. import models_scan  # noqa: F401  (puts the skill scripts on sys.path)
from ..guards import get_project_dir

import _pickup  # skill module, on sys.path via models_scan  # isort: skip

router = APIRouter(tags=["pickup"])

PICKUP_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,100}$")


class PickupAddRequest(BaseModel):
    kaynak_shot: str
    coverage_turu: str
    gerekce: str
    oncelik: str = "onemli"
    hedef_sure_s: float = 3.0


class PickupStateRequest(BaseModel):
    durum: str


def _bad_request(exc: Exception) -> HTTPException:
    return HTTPException(status_code=422, detail=str(exc))


def _read_queue(film, durum: str | None = None) -> list[dict[str, Any]]:
    try:
        return _pickup.pickup_listele(film, durum)
    except ValueError as exc:
        raise _bad_request(exc) from exc
    except SystemExit as exc:
        raise HTTPException(status_code=422, detail="pickup_kuyrugu.json okunamadi (bozuk JSON).") from exc


@router.get("/projects/{slug}/pickup")
async def list_pickups(slug: str, durum: str | None = None) -> dict[str, Any]:
    film = get_project_dir(slug)
    return {
        "pickups": _read_queue(film, durum),
        "gecerli_durumlar": list(_pickup.GECERLI_DURUMLAR),
        "gecerli_coverage_turleri": list(_pickup.GECERLI_COVERAGE_TURLERI),
        "gecerli_oncelikler": list(_pickup.GECERLI_ONCELIKLER),
    }


@router.post("/projects/{slug}/pickup")
async def add_pickup(slug: str, req: PickupAddRequest) -> dict[str, Any]:
    film = get_project_dir(slug)
    try:
        return {"pickup": _pickup.pickup_ekle(
            film, req.kaynak_shot, req.coverage_turu, req.gerekce, req.oncelik, req.hedef_sure_s,
        )}
    except ValueError as exc:
        raise _bad_request(exc) from exc
    except SystemExit as exc:
        raise HTTPException(status_code=422, detail="pickup_kuyrugu.json okunamadi (bozuk JSON).") from exc


@router.put("/projects/{slug}/pickup/{pickup_id}")
async def update_pickup(slug: str, pickup_id: str, req: PickupStateRequest) -> dict[str, Any]:
    film = get_project_dir(slug)
    if not PICKUP_ID_RE.match(pickup_id):
        raise HTTPException(status_code=400, detail=f"Gecersiz pickup kimligi: '{pickup_id}'.")
    try:
        return {"pickup": _pickup.pickup_durum_guncelle(film, pickup_id, req.durum)}
    except ValueError as exc:
        message = str(exc)
        status = 404 if message.startswith("pickup bulunamadi") else 422
        raise HTTPException(status_code=status, detail=message) from exc
    except SystemExit as exc:
        raise HTTPException(status_code=422, detail="pickup_kuyrugu.json okunamadi (bozuk JSON).") from exc

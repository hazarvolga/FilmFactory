"""Models card: what is installed, what each role uses, and saving the user's choice (machine-level config)."""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from .. import models_scan

router = APIRouter(tags=["models"])


class ModelChoices(BaseModel):
    secimler: dict[str, str]


class CloudMode(BaseModel):
    kip: str | None = None
    dusunme: str | None = None


@router.get("/models")
async def get_models() -> JSONResponse:
    data = await asyncio.to_thread(models_scan.scan)
    return JSONResponse(content=data, headers={"Cache-Control": "no-store"})


@router.put("/settings/models")
async def put_models(body: ModelChoices) -> dict[str, Any]:
    return await asyncio.to_thread(models_scan.save, body.secimler)


@router.put("/settings/cloud-mode")
async def put_cloud_mode(body: CloudMode) -> dict[str, Any]:
    """Yalniz-bulut kilidi (`bulut_kip`) ve Google dusunme butcesi; yalniz verilen alanlar yazilir."""
    return await asyncio.to_thread(models_scan.save_cloud, body.kip, body.dusunme)

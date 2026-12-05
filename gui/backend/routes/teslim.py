"""Teslim paketi: oge listesi (`sinema.py teslim liste --json`) ve paket kurma is kuyrugu (`sinema.py teslim paket`)."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from .. import models_scan  # noqa: F401  (puts the skill scripts on sys.path)
from ..guards import film_arg, validate_slug
from ..runner import runner

import teslim as _teslim  # skill module (paket ogeleri), on sys.path via models_scan  # isort: skip

router = APIRouter(tags=["teslim"])


class PaketRequest(BaseModel):
    ogeler: list[str] = Field(default_factory=list, max_length=len(_teslim.OGELER))


async def _liste(slug: str) -> dict[str, Any]:
    code, out, err = await runner.run_capture("teslim", ["liste", film_arg(slug), "--json"], timeout=60.0)
    if code != 0:
        raise HTTPException(status_code=400, detail=err.strip() or out.strip() or "Teslim listesi okunamadi.")
    try:
        return json.loads(out)
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=502, detail="Teslim listesi beklenen bicimde degil.") from exc


@router.get("/projects/{slug}/teslim/paket")
async def get_paket(slug: str) -> dict[str, Any]:
    """Paket ogeleri (var/yok, zorunlu mu, dosyalar) ve engeller (eksik zorunlu oge, lisans kapisi)."""
    validate_slug(slug)
    return await _liste(slug)


@router.post("/projects/{slug}/teslim/paket")
async def post_paket(slug: str, body: PaketRequest) -> dict[str, Any]:
    """Secili ogelerle 08_teslim/paket-<tarih>/ + manifest.json kurar (kopya; kaynak tasinmaz). Zorunlu ogeler her pakete girer.
    Engel varsa (eksik zorunlu oge, lisans kapisi) is baslatilmaz: 409 ve Turkce nedenler."""
    validate_slug(slug)
    bilinmeyen = [o for o in body.ogeler if o not in _teslim.OGELER]
    if bilinmeyen:
        raise HTTPException(status_code=422, detail=f"Bilinmeyen teslim ogesi: {', '.join(bilinmeyen)}")
    durum = await _liste(slug)
    if durum.get("engeller"):
        raise HTTPException(status_code=409, detail={"mesaj": "Teslim paketi kurulamaz.", "engeller": durum["engeller"]})
    argv = ["paket", film_arg(slug)]
    for oge in dict.fromkeys(body.ogeler):
        argv.extend(["--oge", oge])
    job = await runner.start_job("teslim", argv, label=f"Teslim paketi: {slug}", slug=slug)
    return {"ok": True, "job_id": job.job_id, "stream_url": f"/api/jobs/{job.job_id}/stream"}

"""Story chain (anlatim -> sinopsis -> ...): state, generation, editing and the director's approval.
Every write goes through `sinema.py hikaye`; the model is unloaded by the skill after generation."""

from __future__ import annotations

import json
import tempfile
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ..approvals import skill_error
from ..guards import film_arg, get_project_dir, validate_slug
from ..runner import runner
from .intent import _image_job_running

router = APIRouter(tags=["story"])
MODEL_TIMEOUT_SN = 300.0
# skill exit codes -> HTTP status (2 bad request, 3 model offline, 4 unreadable model answer)
STATUS = {2: 422, 3: 503, 4: 502}


class SynopsisRequest(BaseModel):
    yeniden: bool = False


class SaveRequest(BaseModel):
    metin: str


class ApproveRequest(BaseModel):
    not_: str = ""


async def _hikaye(args: list[str], timeout: float = 30.0) -> dict[str, Any]:
    code, out, err = await runner.run_capture("hikaye", args, timeout=timeout)
    if code != 0:
        raise HTTPException(status_code=STATUS.get(code, 500), detail=skill_error(out, err))
    try:
        return json.loads(out.strip().splitlines()[-1])
    except (ValueError, IndexError) as exc:
        raise HTTPException(status_code=502, detail="Hikaye komutunun ciktisi okunamadi.") from exc


async def _state(slug: str) -> dict[str, Any]:
    d = await _hikaye(["durum", film_arg(slug), "--json"])
    p = get_project_dir(slug) / "02_senaryo" / "sinopsis.md"
    return {**d, "sinopsis_metin": p.read_text(encoding="utf-8") if p.exists() else ""}


@router.get("/projects/{slug}/story")
async def get_story(slug: str) -> dict[str, Any]:
    validate_slug(slug)
    return await _state(slug)


@router.post("/projects/{slug}/story/sinopsis")
async def post_synopsis(slug: str, body: SynopsisRequest) -> dict[str, Any]:
    """Draft a synopsis from the director's story text (local model). An existing one is replaced only with `yeniden`."""
    validate_slug(slug)
    if _image_job_running():
        raise HTTPException(status_code=409, detail="Bir cekim isi (sd-cli) calisiyor; bitince tekrar deneyin.")
    await _hikaye(["sinopsis", film_arg(slug), "--json", *(["--yeniden"] if body.yeniden else [])], timeout=MODEL_TIMEOUT_SN)
    return await _state(slug)


@router.put("/projects/{slug}/story/sinopsis")
async def put_synopsis(slug: str, body: SaveRequest) -> dict[str, Any]:
    validate_slug(slug)
    with tempfile.NamedTemporaryFile("w", suffix=".md", encoding="utf-8", delete=False) as f:  # long text: no argv limit
        f.write(body.metin)
        tmp = Path(f.name)
    try:
        await _hikaye(["kaydet", film_arg(slug), "sinopsis", "--dosya", str(tmp), "--json"])
    finally:
        tmp.unlink(missing_ok=True)
    return await _state(slug)


@router.post("/projects/{slug}/story/sinopsis/approve")
async def approve_synopsis(slug: str, body: ApproveRequest) -> dict[str, Any]:
    validate_slug(slug)
    await _hikaye(["onayla", film_arg(slug), "sinopsis", "--not", body.not_, "--json"])
    return await _state(slug)

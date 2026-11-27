"""Autopilot (`sinema.py oto`) routes: status, start (Durak 1/2/3), single-step approve+next, and clean stop."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ..approvals import skill_error
from ..guards import film_arg, get_project_dir, validate_slug
from ..runner import runner

router = APIRouter(tags=["oto"])


class OtoStartRequest(BaseModel):
    durak: int = 1
    dry_run: bool = False


class OtoStepRequest(BaseModel):
    onayla: bool = True
    not_: str = ""


def _parse_oto_json(out: str) -> dict[str, Any]:
    text = out.strip()
    if text.startswith("{"):
        try:
            obj = json.loads(text)
            if isinstance(obj, dict):
                return obj
        except ValueError:
            pass
    for line in reversed(text.splitlines()):
        s = line.strip()
        if s.startswith("{"):
            try:
                obj = json.loads(s)
                if isinstance(obj, dict):
                    return obj
            except ValueError:
                pass
    raise HTTPException(status_code=502, detail="Otomatik pilot JSON ciktisi okunamadi.")


@router.get("/projects/{slug}/oto")
async def get_oto_status(slug: str) -> dict[str, Any]:
    validate_slug(slug)
    get_project_dir(slug)
    code, out, err = await runner.run_capture("oto", ["durum", film_arg(slug), "--json"], timeout=30.0)
    if code != 0:
        raise HTTPException(status_code=422 if code == 2 else 500, detail=skill_error(out, err))
    return _parse_oto_json(out)


@router.post("/projects/{slug}/oto/start")
async def start_oto(slug: str, body: OtoStartRequest) -> dict[str, Any]:
    validate_slug(slug)
    get_project_dir(slug)
    if body.durak not in (1, 2, 3):
        raise HTTPException(status_code=422, detail="durak 1, 2 veya 3 olmalidir.")

    argv = ["baslat", film_arg(slug), "--durak", str(body.durak), "--json"]
    if body.dry_run:
        code, out, err = await runner.run_capture("oto", [*argv, "--dry-run"], timeout=30.0)
        if code != 0:
            raise HTTPException(status_code=422 if code == 2 else 500, detail=skill_error(out, err))
        return {"dry_run": True, **_parse_oto_json(out)}

    async def _on_done(_code: int) -> None:
        await runner.run_capture("durum", [film_arg(slug)], timeout=15.0)

    job = await runner.start_job(
        "oto",
        argv,
        label=f"Otomatik Pilot (Durak {body.durak}): {slug}",
        slug=slug,
        is_gpu=False,
        on_finish=_on_done,
    )
    return {"ok": True, "job_id": job.job_id, "stream_url": f"/api/jobs/{job.job_id}/stream"}


@router.post("/projects/{slug}/oto/step")
async def step_oto(slug: str, body: OtoStepRequest) -> dict[str, Any]:
    validate_slug(slug)
    get_project_dir(slug)
    argv = ["adim", film_arg(slug), "--json"]
    if body.onayla:
        argv.append("--onayla")
    if body.not_.strip():
        argv.extend(["--not", body.not_.strip()])

    async def _on_done(_code: int) -> None:
        await runner.run_capture("durum", [film_arg(slug)], timeout=15.0)

    job = await runner.start_job(
        "oto",
        argv,
        label=f"Otomatik Pilot Adim: {slug}",
        slug=slug,
        is_gpu=False,
        on_finish=_on_done,
    )
    return {"ok": True, "job_id": job.job_id, "stream_url": f"/api/jobs/{job.job_id}/stream"}


@router.post("/projects/{slug}/oto/stop")
async def stop_oto(slug: str) -> dict[str, Any]:
    validate_slug(slug)
    get_project_dir(slug)
    code, out, err = await runner.run_capture("oto", ["durdur", film_arg(slug), "--json"], timeout=15.0)
    if code != 0:
        raise HTTPException(status_code=422 if code == 2 else 500, detail=skill_error(out, err))
    return _parse_oto_json(out)

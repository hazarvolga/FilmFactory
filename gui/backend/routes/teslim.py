"""Teslim paketi: oge listesi (`sinema.py teslim liste --json`) ve paket kurma is kuyrugu (`sinema.py teslim paket`)."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from .. import models_scan  # noqa: F401  (puts the skill scripts on sys.path)
from ..guards import film_arg, get_project_dir, resolve_project_path, validate_slug
from ..runner import runner

import _teslim_master  # skill module (master secimi), on sys.path via models_scan  # isort: skip
import teslim as _teslim  # skill module (paket ogeleri), on sys.path via models_scan  # isort: skip

router = APIRouter(tags=["teslim"])


class PaketRequest(BaseModel):
    ogeler: list[str] = Field(default_factory=list, max_length=len(_teslim.OGELER))
    master: str | None = Field(default=None, max_length=512)


def _master_dogrula(slug: str, rel: str) -> str:
    """Acik master: proje icinde (403), var (404), 08_teslim/masters altinda bir video (422)."""
    yol = resolve_project_path(slug, rel, must_exist=True)
    kok = (get_project_dir(slug, must_exist=True) / _teslim_master.MASTERS_REL).resolve()
    if not yol.is_relative_to(kok) or not yol.is_file() or yol.suffix.lower() not in _teslim_master.VIDEO:
        raise HTTPException(status_code=422, detail=f"Master 08_teslim/masters altinda bir video olmali: {rel}")
    return yol.relative_to(get_project_dir(slug, must_exist=True).resolve()).as_posix()


async def _liste(slug: str, master: str | None = None) -> dict[str, Any]:
    argv = ["liste", film_arg(slug), "--json"]
    if master:
        argv.extend(["--master", master])
    code, out, err = await runner.run_capture("teslim", argv, timeout=60.0)
    if code != 0:
        raise HTTPException(status_code=400, detail=err.strip() or out.strip() or "Teslim listesi okunamadi.")
    try:
        return json.loads(out)
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=502, detail="Teslim listesi beklenen bicimde degil.") from exc


@router.get("/projects/{slug}/teslim/paket")
async def get_paket(slug: str, master: str | None = None) -> dict[str, Any]:
    """Paket ogeleri (var/yok, zorunlu mu, dosyalar), engeller (eksik zorunlu oge, lisans kapisi, gecersiz master),
    master adaylari (rel_path, renk/temiz, cozunurluk, boyut, onerilen) ve renk teslim tercihi."""
    validate_slug(slug)
    secilen = _master_dogrula(slug, master) if master else None
    return await _liste(slug, master=secilen)


@router.post("/projects/{slug}/teslim/paket")
async def post_paket(slug: str, body: PaketRequest) -> dict[str, Any]:
    """Secili ogelerle 08_teslim/paket-<tarih>/ + manifest.json kurar (kopya; kaynak tasinmaz). Zorunlu ogeler her pakete girer.
    `master` verilirse o dosya (08_teslim/masters altinda) pakete girer; yoksa renk tercihi + cozunurluk kurali.
    Engel varsa (eksik zorunlu oge, gecersiz master, lisans kapisi) is baslatilmaz: 409 ve Turkce nedenler."""
    validate_slug(slug)
    bilinmeyen = [o for o in body.ogeler if o not in _teslim.OGELER]
    if bilinmeyen:
        raise HTTPException(status_code=422, detail=f"Bilinmeyen teslim ogesi: {', '.join(bilinmeyen)}")
    master = _master_dogrula(slug, body.master) if body.master else None
    durum = await _liste(slug, master=master)
    if durum.get("engeller"):
        raise HTTPException(status_code=409, detail={"mesaj": "Teslim paketi kurulamaz.", "engeller": durum["engeller"]})
    argv = ["paket", film_arg(slug)]
    for oge in dict.fromkeys(body.ogeler):
        argv.extend(["--oge", oge])
    if master:
        argv.extend(["--master", master])
    job = await runner.start_job("teslim", argv, label=f"Teslim paketi: {slug}", slug=slug)
    return {"ok": True, "job_id": job.job_id, "stream_url": f"/api/jobs/{job.job_id}/stream"}

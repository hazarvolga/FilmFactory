"""GPU yogun ses uretimi: dudak senkronu (MuseTalk) ve efekt (SFX) uretimi. Is kuyrugu + GPU kilidi, is `sinema.py` alt komutudur."""

from __future__ import annotations

import re
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .. import models_scan  # noqa: F401  (puts the skill scripts on sys.path)
from ..guards import film_arg, get_project_dir, resolve_project_path, validate_slug
from ..runner import runner

import _ortak  # skill module (take log), on sys.path via models_scan  # isort: skip

router = APIRouter(tags=["audio"])

SHOT_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
TAKE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,120}$")
SES_UZANTI = (".wav", ".mp3", ".m4a", ".flac", ".aif", ".aiff")


class LipsyncRequest(BaseModel):
    shot: str
    ses_rel_path: str
    take: str | None = None  # bos: planin SECILDI take'i


def _kaynak_take(slug: str, shot: str, take: str | None) -> str:
    film = get_project_dir(slug)
    satirlar = [r for r in _ortak.take_log(film) if r.get("shot") == shot]
    if take:
        if not TAKE_ID_RE.fullmatch(take) or not any(r.get("take") == take for r in satirlar):
            raise HTTPException(status_code=404, detail=f"{shot} planinda boyle bir take yok: {take}")
        return take
    secili = _ortak.secili_take(satirlar, shot)
    if not secili:
        raise HTTPException(status_code=409, detail=f"{shot} planinda secili take yok; once Dailies'te bir take secin.")
    return secili


@router.post("/projects/{slug}/audio/lipsync")
async def start_lipsync(slug: str, body: LipsyncRequest) -> dict[str, Any]:
    """Dudak senkronu is kuyruguna: `sinema.py ses dudak <take> --ses <wav> --film <film> --shot <plan>`.
    Cikti yeni take surumudur (<take>_dudakN.mp4, take-log kapi=UYARI); kaynak take ezilmez, model/lisans rights.json'a yazilir."""
    validate_slug(slug)
    if not SHOT_ID_RE.fullmatch(body.shot):
        raise HTTPException(status_code=422, detail="Gecersiz plan kimligi.")
    ses = resolve_project_path(slug, body.ses_rel_path, must_exist=True)
    if not ses.is_file() or ses.suffix.lower() not in SES_UZANTI:
        raise HTTPException(status_code=422, detail=f"Ses dosyasi bekleniyor ({', '.join(SES_UZANTI)}): {body.ses_rel_path}")
    take = _kaynak_take(slug, body.shot, body.take)
    video = resolve_project_path(slug, f"04_cekim/takes/{take}.mp4", must_exist=True)
    argv = ["dudak", str(video), "--ses", str(ses), "--film", film_arg(slug), "--shot", body.shot]
    job = await runner.start_job("ses", argv, label=f"Dudak senkronu: {slug} {body.shot}", slug=slug,
                                 is_gpu=True, wait_timeout_s=15.0)
    return {"ok": True, "job_id": job.job_id, "stream_url": f"/api/jobs/{job.job_id}/stream",
            "kaynak_take": take, "model": {"name": "MuseTalk 1.5", "license": "MIT"}}

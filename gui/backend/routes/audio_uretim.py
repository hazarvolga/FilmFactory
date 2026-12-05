"""GPU yogun ses uretimi: dudak senkronu (MuseTalk) ve efekt (SFX) uretimi. Is kuyrugu + GPU kilidi, is `sinema.py` alt komutudur."""

from __future__ import annotations

import asyncio
import re
from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from .. import models_scan  # noqa: F401  (puts the skill scripts on sys.path)
from ..editors import add_sfx_layer
from ..guards import film_arg, get_project_dir, resolve_project_path, validate_slug
from ..readers import media_url, read_audio
from ..runner import runner

import _ortak  # skill module (take log), on sys.path via models_scan  # isort: skip
import _yorumcu  # skill module (language model unload), on sys.path via models_scan  # isort: skip

router = APIRouter(tags=["audio"])

SHOT_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
TAKE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,120}$")
SES_UZANTI = (".wav", ".mp3", ".m4a", ".flac", ".aif", ".aiff")
SFX_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
SFX_DIZIN = "06_ses/sfx"
SFX_ONERI_KOMUTU = {"not": "sfx-oner", "olay": "olay-sfx"}


class SfxUretRequest(BaseModel):
    id: str | None = None  # sound.json onerisi; verilmezse prompt zorunlu
    prompt: str | None = Field(default=None, max_length=500)
    sure_sn: float | None = Field(default=None, ge=0.5, le=30.0)
    seed: int = Field(default=42, ge=0, le=2**31 - 1)
    yeniden: bool = False


class SfxOneriRequest(BaseModel):
    kaynak: Literal["not", "olay"] = "not"


class SfxEkleRequest(BaseModel):
    at: float | None = Field(default=None, ge=0.0, le=36000.0)
    gain_db: float | None = Field(default=None, ge=-60.0, le=12.0)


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


async def _dil_modelini_bosalt() -> None:
    """GPU isi baslamadan MLX dil modelini bellekten indirir (48 GB: ses/dudak modeli bellege girer)."""
    await asyncio.to_thread(_yorumcu.bosalt)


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
                                 is_gpu=True, pre_start=_dil_modelini_bosalt, wait_timeout_s=15.0)
    return {"ok": True, "job_id": job.job_id, "stream_url": f"/api/jobs/{job.job_id}/stream",
            "kaynak_take": take, "model": {"name": "MuseTalk 1.5", "license": "MIT"}}


# ---------------------------------------------------------------- SFX
def _sfx_ogeleri(slug: str) -> list[dict[str, Any]]:
    audio = read_audio(slug)
    miksteki = {str(k.get("file") or "") for k in (audio["mix_plan"].get("katmanlar") or []) if isinstance(k, dict)}
    return [{**o, "uretildi": bool(o.get("rel_path")), "url": media_url(slug, o["rel_path"]) if o.get("rel_path") else None,
             "mikste": bool(o.get("rel_path")) and o["rel_path"] in miksteki} for o in audio["sfx_items"]]


def _sfx_bul(slug: str, sfx_id: str) -> dict[str, Any]:
    if not SFX_ID_RE.fullmatch(sfx_id):
        raise HTTPException(status_code=422, detail="Gecersiz efekt kimligi.")
    oge = next((o for o in _sfx_ogeleri(slug) if o.get("id") == sfx_id), None)
    if oge is None:
        raise HTTPException(status_code=404, detail=f"Efekt bulunamadi: {sfx_id}")
    return oge


def _yeni_sfx_id(slug: str) -> str:
    sfx = get_project_dir(slug) / SFX_DIZIN
    n = 1
    while (sfx / f"sfx_elle_{n:02d}.wav").exists():
        n += 1
    return f"sfx_elle_{n:02d}"


@router.get("/projects/{slug}/audio/sfx")
async def list_sfx(slug: str) -> dict[str, Any]:
    """Efekt/ortam onerileri (06_ses/sound.json) ve uretilmis dosyalar (06_ses/sfx); mikse eklenmis olanlar isaretli."""
    validate_slug(slug)
    return {"ogeler": _sfx_ogeleri(slug)}


@router.post("/projects/{slug}/audio/sfx/oner")
async def suggest_sfx(slug: str, body: SfxOneriRequest) -> dict[str, Any]:
    """Oneri uretimi is kuyruguna: `sinema.py hikaye sfx-oner|olay-sfx <film> --yaz` (yerel dil/goru modeli)."""
    validate_slug(slug)
    argv = [SFX_ONERI_KOMUTU[body.kaynak], film_arg(slug), "--yaz"]
    job = await runner.start_job("hikaye", argv, label=f"SFX onerisi ({body.kaynak}): {slug}", slug=slug,
                                 is_gpu=True, wait_timeout_s=15.0)
    return {"ok": True, "job_id": job.job_id, "stream_url": f"/api/jobs/{job.job_id}/stream"}


@router.post("/projects/{slug}/audio/sfx")
async def generate_sfx(slug: str, body: SfxUretRequest) -> dict[str, Any]:
    """Efekt uretimi is kuyruguna: `sinema.py medya efekt` (Stable Audio, MLX-Serve). Uretim oncesi dil modeli bellekten bosaltilir.
    Cikti mikse otomatik eklenmez; `POST audio/sfx/{id}/ekle` ile yonetmen ekler."""
    validate_slug(slug)
    if body.id:
        oge = _sfx_bul(slug, body.id)
        prompt = (body.prompt or oge.get("prompt") or "").strip()
        out_rel = oge.get("out") or f"{SFX_DIZIN}/{body.id}.wav"
        sure = body.sure_sn or float(oge.get("sure") or 3.0)
        sfx_id = body.id
    else:
        prompt = (body.prompt or "").strip()
        sfx_id = _yeni_sfx_id(slug)
        out_rel = f"{SFX_DIZIN}/{sfx_id}.wav"
        sure = body.sure_sn or 3.0
    if not prompt:
        raise HTTPException(status_code=422, detail="Efekt istemi bos; id'si olan bir oneri ya da prompt verin.")
    sure = min(30.0, max(0.5, sure))
    out = resolve_project_path(slug, out_rel, must_exist=False)
    if out.suffix.lower() != ".wav":
        raise HTTPException(status_code=422, detail=f"Efekt ciktisi .wav olmali: {out_rel}")
    if out.exists() and not body.yeniden:
        raise HTTPException(status_code=409, detail=f"{out_rel} zaten uretilmis; yeniden uretmek icin yeniden=true gonderin.")
    out.parent.mkdir(parents=True, exist_ok=True)
    argv = ["efekt", "--prompt", prompt, "--sure", f"{sure:g}", "--seed", str(body.seed), "--out", str(out),
            "--film", film_arg(slug)]
    if body.yeniden:
        argv.append("--yeniden")

    job = await runner.start_job("medya", argv, label=f"SFX uretim: {slug} {sfx_id}", slug=slug,
                                 is_gpu=True, pre_start=_dil_modelini_bosalt, wait_timeout_s=15.0)
    return {"ok": True, "job_id": job.job_id, "stream_url": f"/api/jobs/{job.job_id}/stream",
            "id": sfx_id, "rel_path": out_rel}


@router.post("/projects/{slug}/audio/sfx/{sfx_id}/ekle")
async def add_sfx_to_mix(slug: str, sfx_id: str, body: SfxEkleRequest) -> dict[str, Any]:
    """Uretilmis efekti miks planina (mix.json katmanlar) yonetmen istegiyle ekler; ayni dosya ayni anda ikinci kez eklenmez."""
    validate_slug(slug)
    oge = _sfx_bul(slug, sfx_id)
    if not oge.get("rel_path"):
        raise HTTPException(status_code=409, detail=f"{sfx_id} henuz uretilmedi; once efekti uretin.")
    yerlesim = oge.get("yerlesim") or []
    ilk_at = yerlesim[0].get("at") if yerlesim and isinstance(yerlesim[0], dict) else None
    at = body.at if body.at is not None else float(ilk_at or 0.0)
    gain = body.gain_db if body.gain_db is not None else float(oge.get("gain_db") or 0.0)
    bus = oge.get("rol") if oge.get("rol") in ("effects", "ambience", "foley") else "effects"
    katman = {"file": oge["rel_path"], "at": round(at, 3), "gain_db": round(gain, 2), "bus": bus,
              "kaynak": "sfx", "sfx_id": sfx_id}
    eklendi = add_sfx_layer(slug, katman)
    return {"ok": True, "eklendi": eklendi, "katman": katman, "audio": read_audio(slug)}

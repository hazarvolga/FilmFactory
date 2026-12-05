"""Voiceover (TTS / treatment) and -14 LUFS audio mixing routes."""

from __future__ import annotations

import asyncio
import json
import re
from typing import Any

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from .. import models_scan  # noqa: F401  (puts the skill scripts on sys.path)
from ..editors import (
    DINLEME_PROFILLERI,
    save_listen_profile,
    save_mix_bus_state,
    save_mix_ducking,
    save_mix_plan,
)
from ..editors.miks_ayar import update_mix_layer
from ..guards import film_arg, get_project_dir, resolve_project_path, validate_slug
from ..readers import compute_file_waveform, media_url, read_audio
from ..runner import runner

import _diyalog_kilidi  # skill module (dialogue lock + timing), on sys.path via models_scan  # isort: skip
import _ortak  # skill module (ffprobe duration), on sys.path via models_scan  # isort: skip
import _voxcpm2  # skill module (VoxCPM2 install check), on sys.path via models_scan  # isort: skip

router = APIRouter(tags=["audio"])


class TTSRequest(BaseModel):
    mode: str = "toplu"  # toplu | single
    metin: str = ""
    dil: str = "tr"
    saglayici: str = "chatterbox"
    out_rel_path: str = "06_ses/vo/vo_line.wav"


class TreatRequest(BaseModel):
    files: list[str]
    ortam: str = "kuru"
    lufs: float = -20.0
    out_dir_rel: str = "06_ses/vo-t"


class MixPlanUpdateRequest(BaseModel):
    mix_plan: dict[str, Any]


class MixLayerRequest(BaseModel):
    """`audio/mix-plan/katman`: `index` None ekler; `sil: true` siler; öbür durumda günceller."""
    index: int | None
    file: str = Field(min_length=1, max_length=500)
    at: float | None = Field(default=None, ge=0.0)
    gain_db: float | None = Field(default=None, ge=-60.0, le=12.0)
    bus: str | None = None
    trim: float | None = Field(default=None, ge=0.0, le=3600.0)
    sil: bool = False


MIX_LAYER_BUSES = ("dialogue", "effects", "foley", "ambience", "music")
MIX_LAYER_EXT = re.compile(r"\.(wav|flac|mp3|m4a|aac|ogg)$", re.IGNORECASE)


class MixBusUpdateRequest(BaseModel):
    gain_db: float | None = Field(default=None, ge=-60.0, le=12.0)
    mute: bool | None = None
    solo: bool | None = None


class MixDuckingRequest(BaseModel):
    acik: bool | None = None
    duck_db: float | None = Field(default=None, ge=1.0, le=30.0)
    attack_ms: float | None = Field(default=None, ge=1.0, le=1000.0)
    release_ms: float | None = Field(default=None, ge=10.0, le=5000.0)
    esik: float | None = Field(default=None, ge=0.001, le=1.0)


class ListenProfileRequest(BaseModel):
    profil: str


class PreviewRequest(BaseModel):
    profil: str | None = None  # bos: mix.json dinleme_profili (yoksa studyo)
    kaynak_rel_path: str | None = None  # bos: en yuksek surumlu 06_ses/mix/mix-vN.wav


class MasterAudioRequest(BaseModel):
    in_rel_path: str
    out_rel_path: str
    target: str = "youtube"


class MeasureAudioRequest(BaseModel):
    rel_path: str


class DialogueLockRequest(BaseModel):
    vo: list[str] = Field(min_length=1, max_length=200)


# Kilit, ekranda yonetmenin bastigi dugmeyle yazilir; kaynak bunu kaydeder.
DIALOGUE_LOCK_SOURCE = "studio-ekrani (yonetmen)"
VO_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")


@router.get("/projects/{slug}/audio")
async def get_audio(slug: str) -> dict[str, Any]:
    return read_audio(slug)


@router.post("/projects/{slug}/audio/tts")
async def generate_tts(slug: str, body: TTSRequest) -> dict[str, Any]:
    validate_slug(slug)
    if body.saglayici == "kokoro" and body.dil.lower() != "en":
        raise HTTPException(
            status_code=400,
            detail="Kokoro yalniz Ingilizce destekler. Turkce ve cok dilli seslendirme icin chatterbox veya google secin.",
        )
    if body.saglayici == "voxcpm2" and not _voxcpm2.kurulu():
        raise HTTPException(
            status_code=400,
            detail=f"VoxCPM2 kurulu degil ({_voxcpm2.kok()}). vendor/voxcpm2 kurulumunu tamamlayin ya da baska bir ses motoru secin.",
        )
    if body.mode == "toplu":
        argv = ["toplu", film_arg(slug)]
        label = f"Toplu TTS: {slug}"
    else:
        if not body.metin.strip():
            raise HTTPException(status_code=400, detail="Seslendirilecek metin bos olamaz.")
        out_path = resolve_project_path(slug, body.out_rel_path, must_exist=False)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        argv = [
            "tts",
            "--metin",
            body.metin.strip(),
            "--dil",
            body.dil,
            "--saglayici",
            body.saglayici,
            "--out",
            str(out_path),
        ]
        label = f"TTS uretim: {slug} ({body.saglayici})"

    # Yerel TTS motorlari (kokoro, chatterbox, voxcpm2) ve toplu mod MLX-Serve/Metal ile koordine edilir.
    is_gpu = body.mode == "toplu" or body.saglayici != "google"
    job = await runner.start_job("ses", argv, label=label, slug=slug, is_gpu=is_gpu, wait_timeout_s=15.0)
    return {"ok": True, "job_id": job.job_id, "stream_url": f"/api/jobs/{job.job_id}/stream"}


@router.get("/projects/{slug}/audio/dialogue")
async def dialogue_status(slug: str) -> dict[str, Any]:
    film = get_project_dir(slug)

    def oku() -> dict[str, Any]:  # sha256 + ffprobe: olay dongusunu bloklamasin
        return {"kilit": _diyalog_kilidi.kilit_durumu(film),
                "zamanlama": _diyalog_kilidi.zamanlama(film, sure_fn=_ortak.ffprobe_sure)}
    return await asyncio.to_thread(oku)


@router.post("/projects/{slug}/audio/dialogue/lock")
async def dialogue_lock(slug: str, body: DialogueLockRequest) -> dict[str, Any]:
    validate_slug(slug)
    bad = [v for v in body.vo if not VO_ID_RE.fullmatch(v)]
    if bad:
        raise HTTPException(status_code=400, detail=f"Gecersiz VO kimligi: {bad[0]!r}")
    argv = ["kilitle", film_arg(slug), "--kaynak", DIALOGUE_LOCK_SOURCE]
    for vo in body.vo:
        argv.extend(["--vo", vo])
    code, out, err = await runner.run_capture("ses", argv, timeout=60.0)
    if code != 0:
        raise HTTPException(status_code=400, detail=err.strip() or out.strip())
    return {"ok": True, "output": out.strip()}


@router.post("/projects/{slug}/audio/treat")
async def treat_voice(slug: str, body: TreatRequest) -> dict[str, Any]:
    validate_slug(slug)
    if not body.files:
        raise HTTPException(status_code=400, detail="Tedavi edilecek ses dosyasi secilmedi.")
    abs_files = [str(resolve_project_path(slug, rel, must_exist=True)) for rel in body.files]
    out_dir = resolve_project_path(slug, body.out_dir_rel, must_exist=False)
    out_dir.mkdir(parents=True, exist_ok=True)
    argv = [
        "tedavi",
        *abs_files,
        "--ortam",
        body.ortam,
        "--lufs",
        str(body.lufs),
        "--out-dir",
        str(out_dir),
    ]
    code, out, err = await runner.run_capture("ses", argv, timeout=60.0)
    if code != 0:
        raise HTTPException(status_code=400, detail=err.strip() or out.strip())
    return {"ok": True, "output": out.strip(), "audio": read_audio(slug)}


@router.put("/projects/{slug}/audio/mix-plan")
async def put_mix_plan(slug: str, body: MixPlanUpdateRequest) -> dict[str, Any]:
    save_mix_plan(slug, body.mix_plan)
    return {"ok": True, "audio": read_audio(slug)}


def _katman_istegi_denetle(slug: str, body: MixLayerRequest) -> None:
    if body.sil:
        if body.index is None or {"at", "gain_db", "bus", "trim"} & body.model_fields_set:
            raise HTTPException(status_code=422, detail="Katman silme isteği geçersiz.")
        return
    if body.at is None or body.bus not in MIX_LAYER_BUSES or (body.index is None and body.gain_db is None) \
            or ("trim" in body.model_fields_set and body.trim is None):
        raise HTTPException(status_code=422, detail="Zaman, seviye, kanal ya da kırpma geçersiz.")
    if body.index is None:
        if not body.file.startswith("06_ses/") or not MIX_LAYER_EXT.search(body.file):
            raise HTTPException(status_code=422, detail="Proje içindeki bir ses dosyasını seç.")
        try:
            resolve_project_path(slug, body.file, must_exist=True)
        except HTTPException as exc:
            raise HTTPException(status_code=422, detail="Ses dosyası bulunamadı.") from exc


@router.patch("/projects/{slug}/audio/mix-plan/katman")
async def patch_mix_layer(slug: str, body: MixLayerRequest) -> dict[str, Any]:
    """Tek miks katmanını sunucuda ekler, günceller ya da siler; bus, ducking ve öbür yazımlar korunur (oku-değiştir-yaz tek adım)."""
    validate_slug(slug)
    _katman_istegi_denetle(slug, body)
    update_mix_layer(slug, body.model_dump(), "trim" in body.model_fields_set)
    return {"ok": True, "audio": read_audio(slug)}


@router.patch("/projects/{slug}/audio/mix-plan/bus/{bus}")
async def patch_mix_bus(slug: str, bus: str, body: MixBusUpdateRequest) -> dict[str, Any]:
    """Kanal (bus) seviyesi, sessiz ve solo durumu; etkisi bir sonraki miks render'inda duyulur."""
    validate_slug(slug)
    save_mix_bus_state(slug, bus, body.model_dump(exclude_none=True))
    return {"ok": True, "audio": read_audio(slug)}


@router.patch("/projects/{slug}/audio/mix-plan/ducking")
async def patch_mix_ducking(slug: str, body: MixDuckingRequest) -> dict[str, Any]:
    """Miks plani ducking: muzik kanali diyalog kanalina gore sidechain ile bastirilir; bir sonraki miks render'inda duyulur."""
    validate_slug(slug)
    ducking = save_mix_ducking(slug, body.model_dump(exclude_none=True))
    return {"ok": True, "ducking": ducking, "audio": read_audio(slug)}


@router.patch("/projects/{slug}/audio/mix-plan/dinleme-profili")
async def patch_listen_profile(slug: str, body: ListenProfileRequest) -> dict[str, Any]:
    """Dinleme profili yalniz onizleme icindir; master ciktisi degismez."""
    validate_slug(slug)
    profil = save_listen_profile(slug, body.profil)
    return {"ok": True, "dinleme_profili": profil, "audio": read_audio(slug)}


@router.post("/projects/{slug}/audio/preview")
async def render_preview(slug: str, body: PreviewRequest) -> dict[str, Any]:
    """Secili dinleme profiliyle ayri onizleme dosyasi (06_ses/onizleme/<profil>.wav) uretir: `sinema.py miks onizle`."""
    validate_slug(slug)
    if body.profil is not None and body.profil not in DINLEME_PROFILLERI:
        raise HTTPException(status_code=422, detail=f"Bilinmeyen dinleme profili: {body.profil}")
    argv = ["onizle", film_arg(slug)]
    if body.profil:
        argv.extend(["--profil", body.profil])
    if body.kaynak_rel_path:
        argv.extend(["--kaynak", str(resolve_project_path(slug, body.kaynak_rel_path, must_exist=True))])
    code, out, err = await runner.run_capture("miks", argv, timeout=120.0)
    if code != 0:
        raise HTTPException(status_code=400, detail=err.strip() or out.strip())
    try:
        sonuc = json.loads(out)
    except (ValueError, TypeError):
        sonuc = {}
    profil = sonuc.get("profil") or body.profil
    rel = f"06_ses/onizleme/{profil}.wav" if profil else None
    return {"ok": True, "profil": profil, "rel_path": rel, "url": media_url(slug, rel) if rel else None,
            "output": out.strip(), "audio": read_audio(slug)}


@router.get("/projects/{slug}/audio/waveform")
async def get_audio_waveform(
    slug: str,
    rel_path: str = Query(...),
    points: int = Query(default=240, ge=60, le=600),
) -> dict[str, Any]:
    validate_slug(slug)
    return compute_file_waveform(slug, rel_path, points=points)


@router.get("/projects/{slug}/audio/levels")
async def get_audio_levels(
    slug: str,
    rel_path: str = Query(...),
    points: int = Query(default=240, ge=60, le=600),
) -> dict[str, Any]:
    """ebur128 momentary/short-term LUFS zaman serisi (seyrek nokta): `sinema.py miks seviye`."""
    validate_slug(slug)
    hedef = resolve_project_path(slug, rel_path, must_exist=True)
    if not hedef.is_file():
        raise HTTPException(status_code=404, detail=f"Dosya bulunamadi: {rel_path}")
    code, out, err = await runner.run_capture("miks", ["seviye", str(hedef), "--nokta", str(points)], timeout=60.0)
    if code != 0:
        raise HTTPException(status_code=422, detail=err.strip() or out.strip() or f"Seviye olculemedi: {rel_path}")
    try:
        sonuc = json.loads(out)
    except (ValueError, TypeError) as exc:
        raise HTTPException(status_code=422, detail=f"Seviye ciktisi okunamadi: {rel_path}") from exc
    return {"rel_path": rel_path, "sure": sonuc.get("sure"), "aralik_sn": sonuc.get("aralik_sn"),
            "birim": sonuc.get("birim", "LUFS"), "noktalar": sonuc.get("noktalar") or []}


@router.post("/projects/{slug}/audio/mix/render")
async def render_mix(slug: str) -> dict[str, Any]:
    validate_slug(slug)
    code, out, err = await runner.run_capture("miks", ["plan", film_arg(slug)], timeout=120.0)
    if code != 0:
        raise HTTPException(status_code=400, detail=err.strip() or out.strip())
    await runner.run_capture("durum", [film_arg(slug)], timeout=15.0)
    return {"ok": True, "output": out.strip(), "audio": read_audio(slug)}


@router.post("/projects/{slug}/audio/mix/master")
async def master_audio(slug: str, body: MasterAudioRequest) -> dict[str, Any]:
    validate_slug(slug)
    src = resolve_project_path(slug, body.in_rel_path, must_exist=True)
    dst = resolve_project_path(slug, body.out_rel_path, must_exist=False)
    dst.parent.mkdir(parents=True, exist_ok=True)
    code, out, err = await runner.run_capture(
        "miks",
        ["master", str(src), "-o", str(dst), "--target", body.target],
        timeout=120.0,
    )
    if code != 0:
        raise HTTPException(status_code=400, detail=err.strip() or out.strip())
    return {"ok": True, "output": out.strip(), "audio": read_audio(slug)}


@router.post("/projects/{slug}/audio/measure")
async def measure_audio(slug: str, body: MeasureAudioRequest) -> dict[str, Any]:
    validate_slug(slug)
    target = resolve_project_path(slug, body.rel_path, must_exist=True)
    code, out, err = await runner.run_capture("miks", ["measure", str(target)], timeout=30.0)
    if code != 0:
        raise HTTPException(status_code=400, detail=err.strip() or out.strip())
    parsed: dict[str, Any] | None = None
    try:
        parsed = json.loads(out)
    except (ValueError, TypeError):
        m = re.search(r"\{.*\}", out, re.DOTALL)
        if m:
            try:
                parsed = json.loads(m.group(0))
            except (ValueError, TypeError):
                parsed = None
    return {"ok": True, "measurement": parsed, "raw": out.strip()}

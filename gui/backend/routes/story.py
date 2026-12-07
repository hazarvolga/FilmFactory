"""Story chain (anlatim -> sinopsis -> ...): state, generation, editing and the director's approval.
Every write goes through `sinema.py hikaye`; the model is unloaded by the skill after generation."""

from __future__ import annotations

import asyncio
import json
import logging
import re
import tempfile
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ..approvals import ekran_notu, skill_error
from ..brief_draft import kaynak_hash, oneri_kaynak, unload_model
from ..guards import film_arg, get_project_dir, gpu_coordinator, validate_slug
from ..runner import runner

import _akis_sayfa  # skill module  # isort: skip
import _brief_temel  # skill module (sys.path set by brief_draft)  # isort: skip
import _hazirlik  # skill module  # isort: skip
import _prompt_saglayici  # skill module  # isort: skip
import _sahne_zengin  # skill module  # isort: skip
import _sosyal_profil  # skill module  # isort: skip
import _sureklilik  # skill module  # isort: skip
import _tarif_denetim  # skill module  # isort: skip
import _yorumcu  # skill module  # isort: skip

router = APIRouter(tags=["story"])
logger = logging.getLogger(__name__)
MODEL_TIMEOUT_SN = 300.0
SCENARIO_TIMEOUT_SN = 1200.0  # one model call per scene
# skill exit codes -> HTTP status (2 bad request, 3 model offline, 4 unreadable model answer)
STATUS = {2: 422, 3: 503, 4: 502, 5: 409}


class SynopsisRequest(BaseModel):
    yeniden: bool = False
    async_job: bool = False


class SaveRequest(BaseModel):
    metin: str


class ApproveRequest(BaseModel):
    not_: str = ""


class ScenesRequest(BaseModel):
    yeniden: bool = False
    async_job: bool = False


class ScenarioRequest(BaseModel):
    gecis: Literal[1, 2] | None = None
    sahne: int | None = None
    not_: str = ""
    yeniden: bool = False
    async_job: bool = False
    # Bos sureklilikte 2. gecis once kimlikleri otomatik onerip yazar; yonetmen bunu acikca kabul etmeli (B-02).
    sureklilik_oner: bool = False


class SaveScenesRequest(BaseModel):
    sahneler: list[dict[str, Any]]


class InputTypeRequest(BaseModel):
    tur: str


class PlanImportRequest(BaseModel):
    yaz: bool = False
    yeniden: bool = False


class ImportRequest(BaseModel):
    yaz: bool = False
    yeniden: bool = False


async def _kilit_temizle(slug: str) -> None:
    """Onay yazildiktan sonra yapilan adimlarin acik kilidini siler; en iyi gayret, onayi bozmaz."""
    try:
        await asyncio.to_thread(_akis_sayfa.kilit_temizle, get_project_dir(slug))
    except Exception:
        logger.warning("Akis kilit temizligi basarisiz (%s)", slug, exc_info=True)


async def _hikaye(
    args: list[str],
    timeout: float = 30.0,
    *,
    gpu_label: str | None = None,
    wait_timeout_s: float = 0.0,
) -> dict[str, Any]:
    kwargs: dict[str, Any] = {"timeout": timeout}
    if gpu_label is not None:
        kwargs["gpu_label"] = gpu_label
        kwargs["gpu_kind"] = "mlx"
        kwargs["wait_timeout_s"] = wait_timeout_s
    code, out, err = await runner.run_capture("hikaye", args, **kwargs)
    if code != 0:
        raise HTTPException(status_code=STATUS.get(code, 500), detail=skill_error(out, err))
    try:
        return json.loads(out.strip().splitlines()[-1])
    except (ValueError, IndexError) as exc:
        raise HTTPException(status_code=502, detail="Hikaye komutunun ciktisi okunamadi.") from exc


async def save_story_text(slug: str, metin: str) -> dict[str, Any]:
    """The director's story text, written by `sinema.py hikaye anlatim` (same rules for every interface)."""
    with tempfile.NamedTemporaryFile("w", suffix=".md", encoding="utf-8", delete=False) as f:
        f.write(metin)
        tmp = Path(f.name)
    try:
        return await _hikaye(["anlatim", film_arg(slug), "--dosya", str(tmp), "--json"])
    finally:
        tmp.unlink(missing_ok=True)


async def _state(slug: str) -> dict[str, Any]:
    d = await _hikaye(["durum", film_arg(slug), "--json"])
    p = get_project_dir(slug) / "02_senaryo" / "sinopsis.md"
    sp = get_project_dir(slug) / "02_senaryo" / "senaryo.json"
    sen = json.loads(sp.read_text(encoding="utf-8")) if sp.exists() else {}
    film_dir = get_project_dir(slug)
    return {**d, "sinopsis_metin": p.read_text(encoding="utf-8") if p.exists() else "",
            "sahneler": sen.get("sahneler") or [],
            "yeni_oneriler": _tarif_denetim.yeni_oneriler_birlestir(film_dir),
            "donem_uyarilari": _tarif_denetim.donem_uyarilari_hesapla(film_dir),
            "senaryo_hash": kaynak_hash(film_dir), "oneri_kaynak": oneri_kaynak(film_dir),
            **_brief_temel.temel_durum(film_dir)}


@router.get("/projects/{slug}/story")
async def get_story(slug: str) -> dict[str, Any]:
    validate_slug(slug)
    return await _state(slug)


@router.get("/sosyal/profiller")
async def get_social_profiles() -> dict[str, Any]:
    """Read-only table of social-media profiles (soft defaults; `dogrulandi` says whether the numbers were confirmed)."""
    return {"profiller": _sosyal_profil.tablo(), "dogrulama_tarihi": _sosyal_profil.DOGRULAMA_TARIHI}


INPUT_TYPES = ("fikir", "sinopsis", "plan_listesi", "tam_senaryo")


@router.post("/projects/{slug}/story/anlatim-tur")
async def post_input_type(slug: str, body: InputTypeRequest) -> dict[str, Any]:
    """The director fixes the input type of the story text (idea, synopsis, plan list, full screenplay)."""
    validate_slug(slug)
    if body.tur not in INPUT_TYPES:
        raise HTTPException(status_code=422, detail=f"Bilinmeyen anlatim turu: {body.tur!r} (gecerli: {', '.join(INPUT_TYPES)}).")
    res = await _hikaye(["anlatim-tur", film_arg(slug), "--tur", body.tur, "--json"])
    return {"anlatim_tur": res["anlatim_tur"]}


@router.post("/projects/{slug}/story/plan-ice-aktar")
async def post_plan_import(slug: str, body: PlanImportRequest) -> dict[str, Any]:
    """Builds plans and scenes straight from a structured plan list without a model; dry run unless `yaz`. Never approves anything."""
    validate_slug(slug)
    args = ["plan-ice-aktar", film_arg(slug), "--json", *(["--yaz"] if body.yaz else []), *(["--yeniden"] if body.yeniden else [])]
    res = await _hikaye(args)
    return {"yazildi": bool(res.get("yazildi")), "planlar": res.get("planlar") or [], "sahneler": int(res.get("sahneler") or 0),
            "atlanan": res.get("atlanan") or [], "yedek": str(res.get("yedek") or "")}


@router.post("/projects/{slug}/story/sinopsis")
async def post_synopsis(slug: str, body: SynopsisRequest) -> dict[str, Any]:
    """Draft a synopsis from the director's story text (local model). An existing one is replaced only with `yeniden`."""
    validate_slug(slug)
    args = ["sinopsis", film_arg(slug), "--json", *(["--yeniden"] if body.yeniden else [])]
    if body.async_job:
        job = await runner.start_job(
            "hikaye",
            args,
            label=f"Sinopsis: {slug}",
            slug=slug,
            is_gpu=True,
            wait_timeout_s=15.0,
        )
        return {"job_id": job.job_id, "status": job.status, "stream_url": f"/api/jobs/{job.job_id}/stream"}
    await _hikaye(args, timeout=MODEL_TIMEOUT_SN, gpu_label=f"Sinopsis: {slug}", wait_timeout_s=15.0)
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
    await _hikaye(["onayla", film_arg(slug), "sinopsis", "--not", ekran_notu(body.not_), "--json"])
    await _kilit_temizle(slug)
    return await _state(slug)


def _continuity_is_empty(slug: str) -> bool:
    p = get_project_dir(slug) / "continuity.json"
    if not p.exists():
        return True
    try:
        cont = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return True
    if not isinstance(cont, dict):
        return True
    return not any(cont.get(g) for g in ("characters", "locations", "objects", "time_of_day"))


async def _ensure_continuity(slug: str) -> bool:
    """Manuel GUI akisinda (sahneler/senaryo oncesi) continuity.json 0 varliktaysa otomatik sureklilik onerisini calistirir.
    Sureklilik komutu gercekten calistiysa True, erken donduyse False dondurur."""
    if not _continuity_is_empty(slug):
        return False
    film_dir = get_project_dir(slug)
    if not (film_dir / "00_brief" / "brief.md").exists():
        return False
    try:
        durum = await _hikaye(["durum", film_arg(slug), "--json"])
        sin_durum = str((durum.get("sinopsis") or {}).get("durum") or "")
        if sin_durum != "onayli" and not sin_durum.startswith("atlandi"):
            return False
        await _hikaye(
            ["sureklilik", film_arg(slug), "--yaz", "--kaynak", "otomatik", "--json"],
            timeout=MODEL_TIMEOUT_SN,
            gpu_label=f"Sureklilik onerisi: {slug}",
            wait_timeout_s=15.0,
        )
        return True
    except HTTPException:
        # Model kapali veya brief eksikse akisi kirma; asil sahneler/senaryo cagrisi kendi hatasini verir.
        return False


@router.post("/projects/{slug}/story/sahneler")
async def post_scenes(slug: str, body: ScenesRequest) -> dict[str, Any]:
    validate_slug(slug)
    await _ensure_continuity(slug)
    args = ["sahneler", film_arg(slug), "--json", *(["--yeniden"] if body.yeniden else [])]
    if body.async_job:
        job = await runner.start_job(
            "hikaye",
            args,
            label=f"Sahneler: {slug}",
            slug=slug,
            is_gpu=True,
            wait_timeout_s=15.0,
        )
        return {"job_id": job.job_id, "status": job.status, "stream_url": f"/api/jobs/{job.job_id}/stream"}
    await _hikaye(args, timeout=MODEL_TIMEOUT_SN, gpu_label=f"Sahneler: {slug}", wait_timeout_s=15.0)
    return await _state(slug)


@router.post("/projects/{slug}/story/senaryo")
async def post_scenario(slug: str, body: ScenarioRequest) -> dict[str, Any]:
    """Writes the details of the scenes that have none (or one scene with a Turkish note); ids stay within continuity."""
    validate_slug(slug)
    if body.gecis != 1:
        film_dir = get_project_dir(slug)
        bostu = _continuity_is_empty(slug)
        if (not body.sureklilik_oner and bostu
                and (film_dir / "00_brief" / "brief.md").exists()):
            raise HTTPException(
                status_code=409,
                detail="Süreklilik boş: 2. geçiş önce kimlikleri otomatik önerip continuity.json'a yazar. "
                       "Bunu onaylayarak yeniden dene ya da yalnız eksikleri 1. geçişle yaz.",
            )
        sureklilik_calisti = await _ensure_continuity(slug)
        bos_kadro_hata = _sureklilik.bos_kadro_uyarisi_film(film_dir)
        if bos_kadro_hata:
            if sureklilik_calisti:
                raise HTTPException(status_code=409, detail=bos_kadro_hata)
            if not _continuity_is_empty(slug):
                try:
                    durum = await _hikaye(["durum", film_arg(slug), "--json"])
                    sin_durum = str((durum.get("sinopsis") or {}).get("durum") or "")
                except HTTPException:
                    sin_durum = ""
                if sin_durum == "onayli" or sin_durum.startswith("atlandi"):
                    raise HTTPException(status_code=409, detail=bos_kadro_hata)
    args = ["senaryo", film_arg(slug), "--json"]
    if body.gecis is not None:
        args += ["--gecis", str(body.gecis)]
    if body.sahne is not None:
        args += ["--sahne", str(body.sahne)]
    if body.not_.strip():
        args += ["--not", body.not_.strip()]
    if body.yeniden:
        args.append("--yeniden")
    if body.async_job:
        job = await runner.start_job(
            "hikaye",
            args,
            label=f"Senaryo: {slug}",
            slug=slug,
            is_gpu=True,
            wait_timeout_s=15.0,
        )
        return {"job_id": job.job_id, "status": job.status, "stream_url": f"/api/jobs/{job.job_id}/stream"}
    await _hikaye(args, timeout=SCENARIO_TIMEOUT_SN, gpu_label=f"Senaryo: {slug}", wait_timeout_s=15.0)
    return await _state(slug)


@router.put("/projects/{slug}/story/senaryo")
async def put_scenario(slug: str, body: SaveScenesRequest) -> dict[str, Any]:
    validate_slug(slug)
    with tempfile.NamedTemporaryFile("w", suffix=".json", encoding="utf-8", delete=False) as f:
        json.dump({"sahneler": body.sahneler}, f, ensure_ascii=False)
        tmp = Path(f.name)
    try:
        await _hikaye(["kaydet", film_arg(slug), "senaryo", "--dosya", str(tmp), "--json"])
    finally:
        tmp.unlink(missing_ok=True)
    return await _state(slug)


@router.post("/projects/{slug}/story/senaryo/approve")
async def approve_scenario(slug: str, body: ApproveRequest) -> dict[str, Any]:
    validate_slug(slug)
    await _hikaye(["onayla", film_arg(slug), "senaryo", "--not", ekran_notu(body.not_), "--json"])
    await _kilit_temizle(slug)
    return await _state(slug)


@router.post("/projects/{slug}/story/senaryo/unapprove")
async def unapprove_scenario(slug: str, body: ApproveRequest | None = None) -> dict[str, Any]:
    """Removes the screenplay approval without modifying senaryo.json scenes and marks downstream rings stale."""
    validate_slug(slug)
    not_metni = (body.not_ if body is not None else "").strip()
    args = ["onay-geri-al", film_arg(slug), "senaryo", "--json"]
    if not_metni:
        args += ["--not", not_metni]
    await _hikaye(args)
    await _kilit_temizle(slug)
    story = await _state(slug)
    return {"ok": True, "durum": story["senaryo"]["durum"], "story": story}


class EnrichRequest(BaseModel):
    yaz: bool = False


@router.post("/projects/{slug}/story/sahne-zenginlestir")
async def post_scene_enrich(slug: str, body: EnrichRequest) -> dict[str, Any]:
    """Plan listesi sahnelerinin BOS alanlarini kayitli kimliklerle doldurur (mekan, saat, karakter, nesne, ses).
    yaz=false: yalniz onizleme. Dolu alana, yonetmenin cumlesine ve onayli senaryoya dokunmaz."""
    validate_slug(slug)
    film = get_project_dir(slug)
    try:
        _yorumcu.hikaye_uc()
    except _prompt_saglayici.SaglayiciHatasi as exc:
        raise HTTPException(status_code=422 if exc.kod == 2 else exc.kod, detail=exc.mesaj) from None
    async with gpu_coordinator.lease(f"Sahne ayrintilari: {slug}", kind="mlx", wait_timeout_s=15.0):
        try:
            oneri = await asyncio.to_thread(_sahne_zengin.oner, film)
        except _sahne_zengin.ZenginHatasi as exc:
            raise HTTPException(status_code=422 if exc.kod == 2 else exc.kod, detail=exc.mesaj) from exc
        finally:
            await asyncio.to_thread(unload_model)
    if not body.yaz:
        return {**oneri, "yazildi": False, "guncellenen": []}
    try:
        sonuc = await asyncio.to_thread(_sahne_zengin.uygula, film, oneri["sahneler"])
    except _sahne_zengin.ZenginHatasi as exc:
        raise HTTPException(status_code=exc.kod, detail=exc.mesaj) from exc
    return {**oneri, "yazildi": True, **sonuc}


@router.get("/projects/{slug}/story/hazirlik")
async def get_plan_hazirlik(slug: str) -> dict[str, Any]:
    """Plan basina hazirlik (kimlik, isik, kamera, sure, ses, niyet). Salt okunur; 'sahne ayrintili' sayisinin yerini alir."""
    validate_slug(slug)
    film = get_project_dir(slug)
    return await asyncio.to_thread(_hazirlik.hesapla, film)


@router.get("/projects/{slug}/story/baglanti")
async def get_links(slug: str) -> dict[str, Any]:
    validate_slug(slug)
    return await _hikaye(["baglanti", film_arg(slug), "--json"])


SEQ_ID_RE = re.compile(r"^SEQ-[A-Z0-9-]{1,40}$")


@router.get("/projects/{slug}/story/sequences")
async def get_sequences(slug: str) -> Any:
    """Perdeden tureyen kalici sekanslar (uzun metraj)."""
    validate_slug(slug)
    return await _hikaye(["sekanslar", film_arg(slug), "--json"])


class ScreenplayFixRequest(BaseModel):
    yaz: bool = False


@router.post("/projects/{slug}/story/sequences/suggest")
async def post_sequence_suggest(slug: str, body: ScreenplayFixRequest) -> dict[str, Any]:
    """Three-act sequence (perde) proposal for a screenplay without acts; never touches existing acts. `yaz` writes it."""
    validate_slug(slug)
    return await _hikaye(["sekans-oner", film_arg(slug), "--json", *(["--yaz"] if body.yaz else []), "--kaynak", "yonetmen"])


@router.post("/projects/{slug}/story/bind-characters")
async def post_bind_characters(slug: str, body: ScreenplayFixRequest) -> dict[str, Any]:
    """Binds saved characters named in a scene's text to that scene and binds shotlist plans across all 4 continuity groups (characters, location, time, props)."""
    validate_slug(slug)
    return await _hikaye(["karakter-bagla", film_arg(slug), "--json", *(["--yaz"] if body.yaz else []), "--kaynak", "yonetmen"])


@router.get("/projects/{slug}/story/sequences/{seq_id}/shard")
async def get_sequence_shard(slug: str, seq_id: str) -> dict[str, Any]:
    """Tek sekansin baglam paketi: sahneler, planlar, kimlikler, gecerli durumlar, onceki kapanis."""
    validate_slug(slug)
    if not SEQ_ID_RE.fullmatch(seq_id):
        raise HTTPException(status_code=400, detail=f"Gecersiz sekans kimligi: {seq_id!r}")
    return await _hikaye(["shard", film_arg(slug), seq_id, "--json"])


@router.get("/projects/{slug}/story/durumlar")
async def get_long_range_states(slug: str) -> dict[str, Any]:
    """Uzak sureklilik: continuity.json `durumlar` celiski ve uyarilari."""
    validate_slug(slug)
    return await _hikaye(["durumlar", film_arg(slug), "--json"])


@router.get("/projects/{slug}/story/completion")
async def get_completion(slug: str) -> dict[str, Any]:
    """Film tamamlanma denetimi (secili take, tekrar, bosluk, hedef sure)."""
    validate_slug(slug)
    return await _hikaye(["tamam", film_arg(slug), "--json"])


@router.post("/projects/{slug}/story/ice-aktar")
async def post_import(slug: str, body: ImportRequest) -> dict[str, Any]:
    """Builds scenes from the film's existing plans and the story text's peak lines; `yaz` writes them."""
    validate_slug(slug)
    args = ["ice-aktar", film_arg(slug), "--json", *(["--yaz"] if body.yaz else []), *(["--yeniden"] if body.yeniden else [])]
    res = await _hikaye(args)
    return res if not body.yaz else await _state(slug)


class PlanDraftRequest(BaseModel):
    yaz: bool = False


class SoundDraftRequest(BaseModel):
    yaz: bool = False
    cue_uygula: bool = False


class PromoteSuggestionsRequest(BaseModel):
    adlar: list[str] | None = None
    ids: list[str] | None = None
    tumu: bool = False


@router.post("/projects/{slug}/story/plan-taslagi")
async def post_plan_draft(slug: str, body: PlanDraftRequest) -> dict[str, Any]:
    """Plan skeletons for scenes that have none (ids, duration, sound); `yaz` appends them to shotlist.json (approved screenplay needed)."""
    validate_slug(slug)
    return await _hikaye(["plan-taslagi", film_arg(slug), "--json", *(["--yaz"] if body.yaz else [])])


@router.post("/projects/{slug}/story/ses-taslagi")
async def post_sound_draft(slug: str, body: SoundDraftRequest) -> dict[str, Any]:
    """Sound plan + music cue draft from the scene notes (06_ses/*_taslagi.json); never overwrites an existing cue_sheet."""
    validate_slug(slug)
    args = ["ses-taslagi", film_arg(slug), "--json", *(["--yaz"] if body.yaz else []), *(["--cue-olarak-uygula"] if body.cue_uygula else [])]
    return await _hikaye(args)


@router.post("/projects/{slug}/story/promote-suggestions")
async def post_promote_suggestions(slug: str, body: PromoteSuggestionsRequest) -> dict[str, Any]:
    """Promotes unregistered screenplay suggestions (`yeni_oneriler` / `serbest_beyan`) into `continuity.json` atomically."""
    validate_slug(slug)
    secili = [ad.strip() for ad in [*(body.adlar or []), *(body.ids or [])] if ad and ad.strip()]
    if not secili and not body.tumu:
        return {"eklenen": [], "atlanan": [], "yedek": "", "yazildi": False}
    args = ["oneri-terfi", film_arg(slug), "--yaz", "--json"]
    if secili and not body.tumu:
        args += ["--kaynak", "yonetmen"]
        for ad in secili:
            args += ["--id", ad]
    else:
        args.append("--tumu")
    return await _hikaye(args)


@router.get("/projects/{slug}/story/coverage-map")
async def get_coverage_map(slug: str) -> dict[str, Any]:
    """Computes Script Lining & Coverage Map (`_lining.lining_hesapla`); read-only, never writes."""
    validate_slug(slug)
    return await _hikaye(["lining", film_arg(slug), "--json"])


@router.post("/projects/{slug}/story/coverage-map")
async def post_coverage_map(slug: str) -> dict[str, Any]:
    """Computes the Coverage Map and persists it to `03_previz/coverage_map.json`."""
    validate_slug(slug)
    return await _hikaye(["lining", film_arg(slug), "--json", "--yaz"])

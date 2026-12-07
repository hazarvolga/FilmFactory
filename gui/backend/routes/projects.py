"""Projects, STATE.md, brief, continuity, and HTTP 206 sandboxed media streaming."""

from __future__ import annotations

import asyncio
import json
import mimetypes
import re
from pathlib import Path
from typing import Any, Literal
from urllib.parse import quote

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, Response, StreamingResponse
from pydantic import BaseModel, ConfigDict, Field, model_validator

from ..approvals import skill_error
from ..brief_draft import draft_brief, suggest_from_script, unload_model
from ..config import FILMLER_DIR
from ..continuity_draft import (
    apply_lock_suggestions,
    draft_continuity,
    drop_registered,
    enrich_draft,
    fix_continuity,
    saved_ids_summary,
)
from ..editors import link_shots, save_aspect, save_brief, save_continuity
from ..guards import (
    film_arg,
    get_project_dir,
    gpu_coordinator,
    resolve_project_path,
    validate_slug,
)
from ..readers import list_projects, read_brief, read_continuity, read_project_state
from ..runner import runner
from .story import save_story_text

import _bulut_kullanim  # skill module (on sys.path via brief_draft)  # isort: skip

router = APIRouter(tags=["projects"])

RANGE_RE = re.compile(r"bytes=(\d*)-(\d*)")
# Ayni kokenden satir ici gosterilebilecek turler (izin listesi). Gerisi indirme olarak verilir.
INLINE_SAFE_PREFIXES = ("image/", "audio/", "video/")
SVG_TYPE = "image/svg+xml"  # <img> icin turu korunur (kat plani), dogrudan acilinca indirilir


def _media_type_and_headers(path: Path) -> tuple[str, dict[str, str]]:
    """Medya tipi ve guvenlik basliklari: her yanitta nosniff + CSP sandbox; izin listesi disi tur indirme olur."""
    mime, _ = mimetypes.guess_type(str(path))
    media_type = mime or "application/octet-stream"
    headers = {"Accept-Ranges": "bytes", "X-Content-Type-Options": "nosniff", "Content-Security-Policy": "sandbox"}
    inline = media_type.startswith(INLINE_SAFE_PREFIXES) and media_type != SVG_TYPE
    if not inline:
        ascii_name = re.sub(r"[^A-Za-z0-9._-]", "_", path.name)
        headers["Content-Disposition"] = f"attachment; filename=\"{ascii_name}\"; filename*=utf-8''{quote(path.name)}"
        if media_type != SVG_TYPE:
            media_type = "application/octet-stream"
    return media_type, headers


class CreateProjectRequest(BaseModel):
    slug: str
    title: str


class BriefUpdateRequest(BaseModel):
    brief_md: str
    territory: list[str] = Field(default_factory=lambda: ["TR"])
    h3_lisans_kabul: bool = False
    remotion_lisans_kabul: bool | None = None   # yalniz yonetmen isaretler; None: kayitli deger korunur


class CardReferenceUpdate(BaseModel):
    group: str
    card: str
    path: str


class ContinuityUpdateRequest(BaseModel):
    continuity: dict[str, Any]
    references: list[CardReferenceUpdate] = Field(default_factory=list)


@router.get("/projects")
async def get_projects() -> dict[str, Any]:
    return {"projects": list_projects()}


@router.post("/projects")
async def create_project(body: CreateProjectRequest) -> dict[str, Any]:
    slug = validate_slug(body.slug.strip())
    target = FILMLER_DIR / slug
    if target.exists():
        raise HTTPException(status_code=409, detail=f"Bu kodla bir film zaten var: {slug}")
    code, out, err = await runner.run_capture(
        "baslat",
        [slug, "--baslik", body.title.strip() or slug.upper()],
        timeout=20.0,
    )
    if code != 0:
        raise HTTPException(status_code=400, detail=err.strip() or out.strip() or "Proje acilamadi.")
    return {"ok": True, "slug": slug, "output": out.strip()}


@router.get("/projects/{slug}/state")
async def get_project_state(slug: str) -> dict[str, Any]:
    return read_project_state(slug)


@router.post("/projects/{slug}/durum/refresh")
async def refresh_project_durum(slug: str) -> dict[str, Any]:
    validate_slug(slug)
    code, out, err = await runner.run_capture("durum", [film_arg(slug)], timeout=20.0)
    if code != 0:
        raise HTTPException(status_code=500, detail=err.strip() or out.strip() or "Durum guncellenemedi.")
    return {"ok": True, "state": read_project_state(slug)}


@router.get("/projects/{slug}/brief")
async def get_brief(slug: str) -> dict[str, Any]:
    return read_brief(slug)


class AnlatimRequest(BaseModel):
    metin: str


@router.put("/projects/{slug}/brief/anlatim")
async def put_anlatim(slug: str, body: AnlatimRequest) -> dict[str, Any]:
    """Keeps the director's story text (sentence to screenplay) next to the brief; later steps read it."""
    validate_slug(slug)
    if not body.metin.strip():
        raise HTTPException(status_code=422, detail="Anlatim bos olamaz.")
    return await save_story_text(slug, body.metin)


class BriefDraftRequest(BaseModel):
    cumle: str
    kaydet: bool = True


@router.post("/projects/{slug}/brief/draft")
async def post_brief_draft(slug: str, body: BriefDraftRequest) -> dict[str, Any]:
    """Draft brief fields from the director's story text (local language model).
    The brief itself is never saved here; the story text is kept in 00_brief/anlatim.md when `kaydet` is set."""
    validate_slug(slug)
    async with gpu_coordinator.lease(f"Brief taslagi: {slug}", kind="mlx", wait_timeout_s=15.0):
        try:
            fields = await asyncio.to_thread(draft_brief, body.cumle)
            if body.kaydet:
                await save_story_text(slug, body.cumle)
            return {"fields": fields}
        finally:
            await asyncio.to_thread(unload_model)


async def _senaryodan_brief_oner(slug: str, *, kaynak_yaz: bool) -> dict[str, Any]:
    validate_slug(slug)
    film_dir = get_project_dir(slug)
    async with gpu_coordinator.lease(f"Senaryodan brief onerisi: {slug}", kind="mlx", wait_timeout_s=15.0):
        try:
            if kaynak_yaz:
                # Keep the legacy suggestion source marker used by BriefForm.
                return await asyncio.to_thread(suggest_from_script, film_dir)
            return await asyncio.to_thread(suggest_from_script, film_dir, kaynak_yaz=False)
        finally:
            await asyncio.to_thread(unload_model)


@router.post("/projects/{slug}/brief/draft-from-script")
async def post_brief_draft_from_script(slug: str) -> dict[str, Any]:
    """Draft creative brief fields and record the source marker used by the legacy GUI."""
    return await _senaryodan_brief_oner(slug, kaynak_yaz=True)


@router.post("/projects/{slug}/brief/suggest")
async def post_brief_suggest(slug: str) -> dict[str, Any]:
    """Preview creative brief fields and their evidence without modifying any project file."""
    return await _senaryodan_brief_oner(slug, kaynak_yaz=False)


@router.put("/projects/{slug}/brief")
async def put_brief(slug: str, body: BriefUpdateRequest) -> dict[str, Any]:
    res = save_brief(slug, body.brief_md, body.territory, body.h3_lisans_kabul, body.remotion_lisans_kabul)
    await runner.run_capture("durum", [film_arg(slug)], timeout=15.0)
    return {**res, "brief": read_brief(slug), "state": read_project_state(slug)}


class AspectUpdateRequest(BaseModel):
    aspect: str


@router.put("/projects/{slug}/aspect")
async def put_aspect(slug: str, body: AspectUpdateRequest) -> dict[str, Any]:
    res = save_aspect(slug, body.aspect)
    await runner.run_capture("durum", [film_arg(slug)], timeout=15.0)
    return {**res, "state": read_project_state(slug)}


@router.get("/projects/{slug}/continuity")
async def get_continuity(slug: str) -> dict[str, Any]:
    return read_continuity(slug)


@router.put("/projects/{slug}/continuity")
async def put_continuity(slug: str, body: ContinuityUpdateRequest) -> dict[str, Any]:
    res = save_continuity(slug, body.continuity, reference_updates=[item.model_dump() for item in body.references])
    await runner.run_capture("durum", [film_arg(slug)], timeout=15.0)
    return {**res, "continuity": read_continuity(slug)["continuity"]}


@router.get("/media/{slug}/{rel_path:path}")
async def stream_media(slug: str, rel_path: str, request: Request) -> Response:
    path: Path = resolve_project_path(slug, rel_path, must_exist=True)
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Medya dosyasi bulunamadi.")

    media_type, base_headers = _media_type_and_headers(path)
    size = path.stat().st_size
    range_header = request.headers.get("range")

    if not range_header:
        return FileResponse(path, media_type=media_type, headers=base_headers)

    m = RANGE_RE.match(range_header.strip())
    if not m:
        return FileResponse(path, media_type=media_type, headers=base_headers)

    start_s, end_s = m.groups()
    if not start_s and not end_s:
        return FileResponse(path, media_type=media_type, headers=base_headers)
    if not start_s:
        # Son-bayt istegi (RFC 9110): `bytes=-500` son 500 bayt demektir.
        start = max(0, size - int(end_s))
        end = size - 1
    else:
        start = int(start_s)
        end = int(end_s) if end_s else size - 1
    end = min(end, size - 1)
    if start > end or start >= size:
        raise HTTPException(status_code=416, detail="Gecersiz byte araligi.")

    length = end - start + 1
    chunk_size = 256 * 1024

    def iter_file():
        with path.open("rb") as f:
            f.seek(start)
            remaining = length
            while remaining > 0:
                buf = f.read(min(chunk_size, remaining))
                if not buf:
                    break
                remaining -= len(buf)
                yield buf

    return StreamingResponse(
        iter_file(),
        status_code=206,
        media_type=media_type,
        headers={
            **base_headers,
            "Content-Range": f"bytes {start}-{end}/{size}",
            "Content-Length": str(length),
        },
    )


def _screenplay_summary(slug: str) -> str:
    """Scene lines of the screenplay (title, place, time, who): a better source for continuity suggestions than the raw story text."""
    p = resolve_project_path(slug, "02_senaryo/senaryo.json", must_exist=False)
    try:
        scenes = json.loads(p.read_text(encoding="utf-8")).get("sahneler", []) if p.exists() else []
    except (OSError, ValueError):
        return ""
    if not scenes:
        return ""
    lines = [f"{s.get('no')}. {s.get('baslik', '')} | yer: {s.get('mekan', '')} | zaman: {s.get('saat', '')} | "
             f"kisiler: {', '.join(s.get('karakterler') or [])} | nesneler: {', '.join(s.get('nesneler') or [])} | {s.get('olay', '')}"
             for s in scenes]
    return "\n\nSENARYO SAHNELERI:\n" + "\n".join(lines)


@router.post("/projects/{slug}/continuity/draft")
async def post_continuity_draft(slug: str) -> dict[str, Any]:
    """Continuity suggestions from brief + shot list (local language model), then every card is enriched with its own
    tab profile and the screenplay evidence (same core as "AI ile Oner"). Nothing is saved."""
    validate_slug(slug)
    brief_md = read_brief(slug).get("brief_md", "")
    sl_path = resolve_project_path(slug, "03_previz/shotlist.json", must_exist=False)
    shots = json.loads(sl_path.read_text(encoding="utf-8")).get("shots", []) if sl_path.exists() else []
    async with gpu_coordinator.lease(f"Sureklilik taslagi: {slug}", kind="mlx", wait_timeout_s=15.0):
        try:
            anlatim = read_brief(slug).get("anlatim", "") + _screenplay_summary(slug)
            kayitli_cont = read_continuity(slug).get("continuity") or {}
            with _bulut_kullanim.film_baglami(slug):
                taslak = await asyncio.to_thread(draft_continuity, brief_md, shots, anlatim=anlatim,
                                                 kayitli=saved_ids_summary(kayitli_cont))
                taslak = drop_registered(taslak, kayitli_cont)
                taslak = apply_lock_suggestions(taslak, brief_md, anlatim, continuity=kayitli_cont)
                return await asyncio.to_thread(enrich_draft, get_project_dir(slug), taslak)
        finally:
            await asyncio.to_thread(unload_model)


_ADAY_TOKEN_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9:_-]{0,127}$")


class ContinuityFixRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kimlik: str = Field(..., min_length=1, max_length=64, pattern=r"^[a-z0-9_]{1,64}$")
    grup: Literal["characters", "locations", "objects", "time_of_day"] | None = None
    onizle: bool = True
    if_match: str | None = Field(default=None, max_length=128)
    aday_token: str | None = Field(default=None, max_length=128)

    @model_validator(mode="after")
    def _validate_aday_token(self) -> ContinuityFixRequest:
        if not self.onizle:
            tok = (self.aday_token or "").strip()
            if not tok:
                raise ValueError("Uygulama icin onizlemeden gelen aday_token zorunludur.")
            if not _ADAY_TOKEN_RE.fullmatch(tok):
                raise ValueError("Gecersiz aday_token bicimi.")
            self.aday_token = tok
        elif self.aday_token is not None:
            tok = self.aday_token.strip()
            if tok and not _ADAY_TOKEN_RE.fullmatch(tok):
                raise ValueError("Gecersiz aday_token bicimi.")
            self.aday_token = tok or None
        return self


def _normalize_fix_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """SK-8 P2 sozlesmesi: no-op (degisti=False) yanitta bayatlik uyarisi ve etkilenen kare ASLA donmez."""
    out = dict(payload)
    out["otomatik_duzeltilemedi"] = bool(out.get("otomatik_duzeltilemedi", False))
    out["elle_duzenle_mesaji"] = str(out.get("elle_duzenle_mesaji") or "")
    if not out.get("degisti"):
        out["uyari"] = ""
        out["etkilenen_kare_sayisi"] = 0
        out["etkilenen_kareler"] = []
        out["karar_a_bayat"] = False
    return out


@router.post("/projects/{slug}/continuity/fix")
async def post_continuity_fix(slug: str, body: ContinuityFixRequest) -> dict[str, Any]:
    """SK-7a/SK-8: Fixes an existing continuity identity (preview caches candidate under MLX lease; apply writes cached candidate without LLM)."""
    validate_slug(slug)
    film_dir = get_project_dir(slug)
    if not body.onizle:
        with _bulut_kullanim.film_baglami(slug):
            payload, _ = await asyncio.to_thread(
                fix_continuity,
                film_dir,
                body.kimlik,
                grup=body.grup,
                onizle=False,
                if_match=body.if_match,
                aday_token=body.aday_token,
            )
        return _normalize_fix_payload(payload)
    llm_used = False
    async with gpu_coordinator.lease(f"Sureklilik tarif duzeltme: {slug}", kind="mlx", wait_timeout_s=15.0):
        try:
            with _bulut_kullanim.film_baglami(slug):
                payload, llm_used = await asyncio.to_thread(
                    fix_continuity,
                    film_dir,
                    body.kimlik,
                    grup=body.grup,
                    onizle=True,
                    if_match=body.if_match,
                    aday_token=body.aday_token,
                )
            return _normalize_fix_payload(payload)
        finally:
            if llm_used:
                await asyncio.to_thread(unload_model)


class ShotLinksRequest(BaseModel):
    links: list[dict[str, Any]]


@router.put("/projects/{slug}/shots/links")
async def put_shot_links(slug: str, body: ShotLinksRequest) -> dict[str, Any]:
    """Binds shots to saved continuity ids (location, time, characters)."""
    validate_slug(slug)
    return {"updated": link_shots(slug, body.links)}


class ProjectCleanupRequest(BaseModel):
    mode: Literal["ara_dosyalar", "tum_proje"]
    confirm_slug: str = ""
    permanent: bool = False


def _parse_arsiv_json(out: str) -> dict[str, Any]:
    text = out.strip()
    if text.startswith("{"):
        try:
            data = json.loads(text)
            if isinstance(data, dict):
                return data
        except ValueError:
            pass
    for line in reversed(text.splitlines()):
        s = line.strip()
        if s.startswith("{"):
            try:
                data = json.loads(s)
                if isinstance(data, dict):
                    return data
            except ValueError:
                pass
    raise HTTPException(status_code=502, detail="Arsiv komutunun JSON ciktisi okunamadi.")


def _slug_busy(slug: str) -> bool:
    if gpu_coordinator.current_status()["busy"]:
        return True
    return any(j.get("status") == "running" and j.get("slug") == slug for j in runner.list_jobs())


_PILOT_MESGUL = {"bekliyor", "calisiyor"}


def _pilot_engeli(film: Path) -> str | None:
    """Pilot karar bekliyor ya da calisiyorsa temizlik engeli; kayit okunamazsa engel yok (fail-open)."""
    try:
        import _pilot_kayit  # skill module (on sys.path via brief_draft)  # isort: skip

        durum = _pilot_kayit.oku(film).get("durum")
    except Exception:  # noqa: BLE001 - okuma hatasi temizligi engellemez; _slug_busy yine korur
        return None
    if durum in _PILOT_MESGUL:
        return "Pilot bu filmde yönetmen kararı bekliyor ya da çalışıyor; önce Pilot panelinden durdurun."
    return None


@router.get("/projects/{slug}/disk")
async def get_project_disk(slug: str) -> dict[str, Any]:
    """Reports total, cleanable intermediate, and preserved byte sizes via `sinema.py arsiv boyut --json`."""
    validate_slug(slug)
    get_project_dir(slug)
    code, out, err = await runner.run_capture("arsiv", ["boyut", film_arg(slug), "--json"], timeout=30.0)
    if code != 0:
        raise HTTPException(status_code=422 if code == 2 else 500, detail=skill_error(out, err))
    return _parse_arsiv_json(out)


@router.post("/projects/{slug}/cleanup")
async def post_project_cleanup(slug: str, body: ProjectCleanupRequest) -> dict[str, Any]:
    """Two-tier safe project cleanup (`ara_dosyalar`) or full delete (`tum_proje`) via `sinema.py arsiv`."""
    validate_slug(slug)
    film_dir = get_project_dir(slug)
    if _slug_busy(slug):
        raise HTTPException(
            status_code=409,
            detail="Bu proje icin aktif bir is veya cekim calisiyor; bitince tekrar deneyin.",
        )
    pilot_engeli = _pilot_engeli(film_dir)
    if pilot_engeli:
        raise HTTPException(status_code=409, detail=pilot_engeli)

    if body.mode == "ara_dosyalar":
        args = ["temizle", film_arg(slug), "--json", *(["--kalici"] if body.permanent else [])]
    else:
        if body.confirm_slug.strip() != slug:
            raise HTTPException(
                status_code=422,
                detail=f"Onay icin klasor adini tam olarak yazin: {slug}",
            )
        args = ["sil", film_arg(slug), "--onay", slug, "--json", *(["--kalici"] if body.permanent else [])]

    code, out, err = await runner.run_capture("arsiv", args, timeout=60.0)
    if code != 0:
        raise HTTPException(status_code=422 if code == 2 else 500, detail=skill_error(out, err))
    payload = _parse_arsiv_json(out)
    return {"ok": True, "mode": body.mode, "permanent": body.permanent, **payload}

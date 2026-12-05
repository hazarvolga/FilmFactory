"""Kunye (roller, isimler, AI arac beyani) ve jenerik render. Tek kaynak 08_teslim/kunye.json (`_kunye`), render `sinema.py bitir credits --film`."""

from __future__ import annotations

import asyncio
import json
import re
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from .. import models_scan  # noqa: F401  (puts the skill scripts on sys.path)
from ..guards import film_arg, get_project_dir, validate_slug
from ..readers import ASPECT_SPECS, _normalize_aspect, media_url
from ..runner import runner

import _kunye  # skill module (kunye tek kaynak), on sys.path via models_scan  # isort: skip

router = APIRouter(tags=["kunye"])

SIZE_RE = re.compile(r"^\d{3,4}x\d{3,4}$")
JENERIK_DIZIN = "08_teslim/jenerik"


class RolGirdi(BaseModel):
    rol: str
    isimler: list[str] = Field(default_factory=list)


class AracGirdi(BaseModel):
    arac: str
    kullanim: str = ""


class KunyeRequest(BaseModel):
    baslik: str = ""
    roller: list[RolGirdi] = Field(default_factory=list)
    ai_araclari: list[AracGirdi] = Field(default_factory=list)
    ai_etiketi: str | None = None  # sunucu sabiti; farkli gelirse 422


class KunyeRenderRequest(BaseModel):
    size: str | None = None  # bos: filmin en-boy oranina gore onizleme cozunurlugu
    saniye: float = Field(default=20.0, ge=5.0, le=180.0)


def _oneri_araclari(film: Path) -> list[dict[str, str]]:
    """08_teslim/rights.json other_models -> AI arac beyani onerisi (otomatik yazilmaz)."""
    try:
        haklar = json.loads((film / "08_teslim" / "rights.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    modeller = haklar.get("other_models") if isinstance(haklar, dict) else None
    return [{"arac": str(m["name"]), "kullanim": str(m.get("use") or m.get("kullanim") or "")}
            for m in modeller or [] if isinstance(m, dict) and m.get("name")]


def _jenerikler(slug: str, film: Path) -> list[dict[str, str]]:
    d = film / JENERIK_DIZIN
    return [{"ad": p.name, "rel_path": f"{JENERIK_DIZIN}/{p.name}", "url": media_url(slug, f"{JENERIK_DIZIN}/{p.name}")}
            for p in (sorted(d.glob("*.mp4")) if d.is_dir() else [])]


def _oku(film: Path) -> dict[str, Any]:
    """Bozuk/etiketi degistirilmis kunye.json: 409 ve Turkce neden (PUT ile yeniden kaydedilerek duzelir)."""
    try:
        return _kunye.oku(film)
    except _kunye.KunyeBozuk as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


def _durum(slug: str) -> dict[str, Any]:
    film = get_project_dir(slug)
    kunye = _oku(film)
    return {"kunye": kunye, "eksikler": _kunye.eksikler(kunye), "ai_etiketi_kilitli": True,
            "oneriler": {"ai_araclari": _oneri_araclari(film)}, "jenerikler": _jenerikler(slug, film)}


@router.get("/projects/{slug}/kunye")
async def get_kunye(slug: str) -> dict[str, Any]:
    validate_slug(slug)
    return await asyncio.to_thread(_durum, slug)


@router.put("/projects/{slug}/kunye")
async def put_kunye(slug: str, body: KunyeRequest) -> dict[str, Any]:
    """kunye.json yazar, kunye.txt'yi (afis kunye blogu) ondan turetir. AI etiketi satiri degistirilemez/silinemez."""
    validate_slug(slug)
    film = get_project_dir(slug)
    try:
        await asyncio.to_thread(_kunye.yaz, film, body.model_dump())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"ok": True, **await asyncio.to_thread(_durum, slug)}


def _sonraki_jenerik(film: Path) -> str:
    n = 1
    while (film / JENERIK_DIZIN / f"jenerik-v{n}.mp4").exists():
        n += 1
    return f"{JENERIK_DIZIN}/jenerik-v{n}.mp4"


@router.post("/projects/{slug}/kunye/render")
async def render_kunye(slug: str, body: KunyeRenderRequest) -> dict[str, Any]:
    """Kayan jenerik is kuyruguna: `sinema.py bitir credits --film <film> -o 08_teslim/jenerik/jenerik-vN.mp4`."""
    validate_slug(slug)
    film = get_project_dir(slug)
    if not (film / "08_teslim" / "kunye.json").is_file():
        raise HTTPException(status_code=409, detail="Kunye kaydedilmedi; once kunyeyi kaydedin.")
    eksikler = _kunye.eksikler(_oku(film))
    size = body.size
    if size is None:
        try:
            aspect = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8")).get("aspect")
        except (OSError, ValueError, AttributeError):
            aspect = None
        size = ASPECT_SPECS[_normalize_aspect(aspect)]["preview_res"]
    if not SIZE_RE.fullmatch(size):
        raise HTTPException(status_code=422, detail="Gecersiz cozunurluk (ornek 1920x1080).")
    rel = _sonraki_jenerik(film)
    (film / JENERIK_DIZIN).mkdir(parents=True, exist_ok=True)
    argv = ["credits", "--film", film_arg(slug), "-o", str(film / rel), "--size", size, "--seconds", f"{body.saniye:g}"]
    job = await runner.start_job("bitir", argv, label=f"Jenerik: {slug}", slug=slug)
    return {"ok": True, "job_id": job.job_id, "stream_url": f"/api/jobs/{job.job_id}/stream", "rel_path": rel,
            "url": media_url(slug, rel), "eksikler": eksikler}

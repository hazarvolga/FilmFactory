"""Subtitles: word-synced .srt and karaoke .ass sidecars through `sinema.py dublaj` (no separate pipeline)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..guards import film_arg, get_project_dir, validate_slug
from ..runner import runner

router = APIRouter(tags=["subtitles"])

SUBTITLE_DIR_REL = "08_teslim/altyazi"
SUBTITLE_SUFFIXES = (".srt", ".ass")
PREPARE_TIMEOUT_S = 60.0
SRT_TIMEOUT_S = 600.0          # word timestamps transcribe every dialogue line once


class SubtitleRequest(BaseModel):
    dil: str = Field(pattern=r"^[a-z]{2,3}$")
    kelime: bool = True


def _dublaj_path(film_dir: Path) -> Path:
    return film_dir / "06_ses" / "dublaj.json"


def _read_dublaj(film_dir: Path) -> dict[str, Any] | None:
    path = _dublaj_path(film_dir)
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=500, detail=f"dublaj.json okunamadi: {exc}") from exc


def _files(film_dir: Path) -> list[dict[str, Any]]:
    folder = film_dir / SUBTITLE_DIR_REL
    if not folder.exists():
        return []
    found = [f for f in folder.iterdir() if f.is_file() and f.suffix.lower() in SUBTITLE_SUFFIXES]
    return [{"name": f.name, "rel_path": f"{SUBTITLE_DIR_REL}/{f.name}", "mtime": int(f.stat().st_mtime)}
            for f in sorted(found, key=lambda p: (-p.stat().st_mtime, p.name))]


def _state(film_dir: Path) -> dict[str, Any]:
    db = _read_dublaj(film_dir)
    if db is None:
        return {"hazir": False, "kaynak_dil": None, "diller": [], "satir_sayisi": 0, "dosyalar": _files(film_dir)}
    source = db.get("kaynak_dil") or "tr"
    languages = [source, *[d for d in db.get("diller") or [] if d != source]]
    with_text = [s for s in db.get("satirlar") or [] if (s.get("metin") or "").strip()]
    return {"hazir": True, "kaynak_dil": source, "diller": languages, "satir_sayisi": len(with_text),
            "dosyalar": _files(film_dir)}


@router.get("/projects/{slug}/subtitles")
async def get_subtitles(slug: str) -> dict[str, Any]:
    validate_slug(slug)
    return _state(get_project_dir(slug))


async def _prepare(slug: str, film_dir: Path, dil: str) -> dict[str, Any]:
    """Builds 06_ses/dublaj.json from the edit's dialogue strips; an empty result is removed so a later edit retries."""
    code, out, err = await runner.run_capture("dublaj", ["hazirla", film_arg(slug), "--kaynak-dil", dil],
                                              timeout=PREPARE_TIMEOUT_S)
    if code != 0:
        raise HTTPException(status_code=400, detail=(err.strip() or out.strip() or "Altyazi hazirligi basarisiz."))
    db = _read_dublaj(film_dir) or {}
    if not db.get("satirlar"):
        _dublaj_path(film_dir).unlink(missing_ok=True)
        raise HTTPException(
            status_code=422,
            detail="Kurguda diyalog seridi yok. Once Ses ve Miks ekraninda seslendirmeyi kurguya yerlestirin.",
        )
    return db


@router.post("/projects/{slug}/subtitles")
async def create_subtitles(slug: str, body: SubtitleRequest) -> dict[str, Any]:
    validate_slug(slug)
    film_dir = get_project_dir(slug)
    if _read_dublaj(film_dir) is None:
        await _prepare(slug, film_dir, body.dil)
    args = ["srt", film_arg(slug), "--dil", body.dil, *(["--kelime"] if body.kelime else [])]
    code, out, err = await runner.run_capture(
        "dublaj",
        args,
        timeout=SRT_TIMEOUT_S,
        gpu_label=f"Altyazi ({body.dil}): {slug}",
        gpu_kind="mlx",
        wait_timeout_s=15.0,
    )
    if code != 0:
        raise HTTPException(status_code=400, detail=(err.strip() or out.strip() or "Altyazi uretilemedi."))
    lines = [line.strip() for line in out.splitlines() if line.strip()]
    return {
        "ok": True,
        "output": out.strip(),
        "uyarilar": [line for line in lines if line.startswith("UYARI")],
        **_state(film_dir),
    }

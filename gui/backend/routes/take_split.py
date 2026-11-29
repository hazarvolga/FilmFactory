"""Dailies scene split: cut an uploaded external clip at its scene cuts, then let the director assign segments to shots.

Segments wait in 04_cekim/harici_bolme/<batch>/ until assigned; nothing is added to take-log.csv automatically.
Cutting runs through `sinema.py kare split` (PySceneDetect + ffmpeg).
"""

from __future__ import annotations

import asyncio
import datetime
import json
import re
import shutil
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from ..editors import _trash_root
from ..guards import film_arg, get_project_dir, validate_slug
from ..readers import read_dailies
from ..runner import runner
from .shoot import _MAX_TAKE_UPLOAD, _SHOT_ID_RE, _SOURCE_RE, log_external_take

router = APIRouter(tags=["take-split"])

STAGING_REL = "04_cekim/harici_bolme"
SOURCE_NAME = "kaynak.mp4"
SUMMARY_NAME = "parcalar.json"
BATCH_RE = re.compile(r"^\d{8}_\d{6}$")
SEGMENT_RE = re.compile(r"^parca_\d{2,3}\.mp4$")
SPLIT_TIMEOUT_S = 900.0
MIN_UPLOAD_BYTES = 128
ASSIGNED_DECISION = "YEDEK"        # the director promotes a segment to SECILDI in Dailies


class Assignment(BaseModel):
    dosya: str
    shot_id: str


class AssignRequest(BaseModel):
    atamalar: list[Assignment] = Field(min_length=1, max_length=200)


def _staging(film_dir: Path) -> Path:
    return film_dir / STAGING_REL


def _batch_dir(film_dir: Path, parti: str) -> Path:
    if not BATCH_RE.fullmatch(parti):
        raise HTTPException(status_code=422, detail="Gecersiz parti kimligi.")
    folder = _staging(film_dir) / parti
    if not folder.is_dir():
        raise HTTPException(status_code=404, detail=f"Bolme partisi bulunamadi: {parti}")
    return folder


def _read_batch(folder: Path) -> dict[str, Any] | None:
    """One waiting batch; segments already assigned (file moved away) are left out."""
    try:
        summary = json.loads((folder / SUMMARY_NAME).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    waiting = [{**p, "rel_path": f"{STAGING_REL}/{folder.name}/{p['dosya']}"}
               for p in summary.get("parcalar") or []
               if SEGMENT_RE.fullmatch(str(p.get("dosya", ""))) and (folder / p["dosya"]).is_file()]
    return {"parti": folder.name, "source": summary.get("source") or "harici",
            "toplam": len(summary.get("parcalar") or []), "parcalar": waiting}


def _batches(film_dir: Path) -> list[dict[str, Any]]:
    root = _staging(film_dir)
    if not root.is_dir():
        return []
    found = [_read_batch(d) for d in sorted(root.iterdir(), reverse=True) if d.is_dir() and BATCH_RE.fullmatch(d.name)]
    return [b for b in found if b and b["parcalar"]]


def _clean_source(source: str | None) -> str:
    src = re.sub(r"[^a-z0-9_-]", "", (source or "harici").lower()) or "harici"
    return src if _SOURCE_RE.match(src) else "harici"


@router.get("/projects/{slug}/dailies/split-batches")
async def get_split_batches(slug: str) -> dict[str, Any]:
    validate_slug(slug)
    return {"partiler": _batches(get_project_dir(slug))}


@router.post("/projects/{slug}/dailies/split-take")
async def post_split_take(slug: str, request: Request, source: str = "higgsfield") -> dict[str, Any]:
    """Saves the uploaded clip to a staging batch and cuts it at its scene cuts. Adds no take."""
    validate_slug(slug)
    data = await request.body()
    if not data or len(data) < MIN_UPLOAD_BYTES:
        raise HTTPException(status_code=422, detail="Bos veya gecersiz video dosyasi.")
    if len(data) > _MAX_TAKE_UPLOAD:
        raise HTTPException(status_code=413, detail="Video dosyasi en fazla 250 MB olabilir.")
    film_dir = get_project_dir(slug)
    folder = _staging(film_dir) / datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    folder.mkdir(parents=True, exist_ok=False)
    try:
        (folder / SOURCE_NAME).write_bytes(data)
        code, out, err = await runner.run_capture("kare", ["split", str(folder / SOURCE_NAME), "-o", str(folder)],
                                                  timeout=SPLIT_TIMEOUT_S)
        if code != 0:
            raise HTTPException(status_code=400, detail=(err.strip() or out.strip() or "Klip bolunemedi."))
        summary_path = folder / SUMMARY_NAME
        summary = json.loads(summary_path.read_text(encoding="utf-8"))
        summary_path.write_text(json.dumps({**summary, "source": _clean_source(source)}, ensure_ascii=False, indent=1),
                                encoding="utf-8")
    except HTTPException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    except (OSError, json.JSONDecodeError) as exc:
        shutil.rmtree(folder, ignore_errors=True)
        raise HTTPException(status_code=500, detail=f"Bolme sonucu okunamadi: {exc}") from exc
    batch = _read_batch(folder)
    if not batch or not batch["parcalar"]:
        shutil.rmtree(folder, ignore_errors=True)
        raise HTTPException(status_code=400, detail="Klipten hicbir parca cikmadi.")
    return {"ok": True, "parti": batch, "partiler": _batches(film_dir)}


def _validate_assignments(folder: Path, atamalar: list[Assignment]) -> None:
    names = [a.dosya for a in atamalar]
    if len(set(names)) != len(names):
        raise HTTPException(status_code=422, detail="Ayni parca birden fazla plana atanamaz.")
    for a in atamalar:
        if not SEGMENT_RE.fullmatch(a.dosya):
            raise HTTPException(status_code=422, detail=f"Gecersiz parca adi: {a.dosya!r}")
        if not _SHOT_ID_RE.match(a.shot_id):
            raise HTTPException(status_code=422, detail=f"Gecersiz plan kimligi: {a.shot_id!r}")
        if not (folder / a.dosya).is_file():
            raise HTTPException(status_code=404, detail=f"Parca bulunamadi (zaten atanmis olabilir): {a.dosya}")


def _move_segments(film_dir: Path, folder: Path, source: str, atamalar: list[Assignment]) -> list[str]:
    takes_dir = film_dir / "04_cekim" / "takes"
    takes_dir.mkdir(parents=True, exist_ok=True)
    stamp = folder.name.split("_")[1]
    added = []
    for a in atamalar:
        number = a.dosya.removeprefix("parca_").removesuffix(".mp4")
        take_id = f"{a.shot_id}__harici_{source}__{stamp}p{number}"
        dest = takes_dir / f"{take_id}.mp4"
        if dest.exists():
            raise HTTPException(status_code=409, detail=f"Bu take zaten var: {take_id}")
        shutil.move(str(folder / a.dosya), str(dest))
        log_external_take(film_dir, dest, a.shot_id, source, take_id, karar=ASSIGNED_DECISION,
                          note=f"Harici klipten bolundu ({source}, parca {number})")
        added.append(take_id)
    return added


@router.post("/projects/{slug}/dailies/split-batches/{parti}/assign")
async def post_assign_segments(slug: str, parti: str, body: AssignRequest) -> dict[str, Any]:
    """Moves the chosen segments into takes as YEDEK. All assignments are validated first: all or nothing."""
    validate_slug(slug)
    film_dir = get_project_dir(slug)
    folder = _batch_dir(film_dir, parti)
    batch = _read_batch(folder)
    if batch is None:
        raise HTTPException(status_code=404, detail=f"Parti ozeti okunamadi: {parti}")
    _validate_assignments(folder, body.atamalar)
    added = await asyncio.to_thread(_move_segments, film_dir, folder, batch["source"], body.atamalar)
    remaining = _read_batch(folder)
    if not remaining or not remaining["parcalar"]:
        shutil.rmtree(folder, ignore_errors=True)       # only the uploaded copy and the summary are left
    await runner.run_capture("durum", [film_arg(slug)], timeout=15.0)
    return {"ok": True, "eklenen": added, "partiler": _batches(film_dir), "dailies": read_dailies(slug)}


@router.delete("/projects/{slug}/dailies/split-batches/{parti}")
async def delete_split_batch(slug: str, parti: str) -> dict[str, Any]:
    """Moves a waiting batch (unassigned segments and the uploaded copy) to the Trash; nothing is erased."""
    validate_slug(slug)
    film_dir = get_project_dir(slug)
    folder = _batch_dir(film_dir, parti)
    trash = _trash_root()
    trash.mkdir(parents=True, exist_ok=True)
    dest = trash / f"{slug}_bolme_{parti}_{datetime.datetime.now().strftime('%H%M%S')}"
    await asyncio.to_thread(shutil.move, str(folder), str(dest))
    return {"ok": True, "trash_dir": str(dest), "partiler": _batches(film_dir)}

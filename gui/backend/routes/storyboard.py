"""Storyboard, 3-point keyframe gate, Fotokopi Yasagi regional edit, and animatic routes."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from ..approvals import apply_to_storyboard, read_approvals, set_keyframe_gate
from ..editors import (
    archive_keyframe_version,
    order_state,
    reorder_shots,
    undo_reorder,
    update_shot_gate,
    update_shot_meta,
)
from ..guards import dry_run_store, get_project_dir, resolve_project_path, validate_slug, film_arg
from ..readers import read_storyboard
from ..runner import runner

router = APIRouter(tags=["storyboard"])


class GatePatchRequest(BaseModel):
    gates: dict[str, bool] | None = None
    keyframe: str | None = None


class ShotMetaPatchRequest(BaseModel):
    engine: Literal["h3", "kod"] | None = None
    kod_sablon: Literal["pafta", "baslik", "veri", "jenerik", "mimari"] | None = None
    mimari: dict[str, Any] | None = None
    location: str | None = None
    props: list[str] | None = None
    size: str | None = Field(default=None, max_length=80)
    angle: str | None = Field(default=None, max_length=80)
    move: str | None = Field(default=None, max_length=120)


class KeyframeGenerateRequest(BaseModel):
    shot_id: str
    katman: str = "taslak"
    seed: int = 101
    dry_run: bool = True
    confirm_token: str | None = None


class BoxModel(BaseModel):
    x: int
    y: int
    w: int
    h: int


class RegionalEditRequest(BaseModel):
    shot_id: str
    source_rel_path: str
    mode: str = "duzelt"  # duzelt | detay
    box: BoxModel
    instruction_en: str
    feather_px: int = 12
    dry_run: bool = False
    confirm_token: str | None = None


class AnimaticRequest(BaseModel):
    muzik_rel_path: str | None = None
    zoom: float = 1.06


async def _storyboard(slug: str) -> dict[str, Any]:
    data = apply_to_storyboard(slug, read_storyboard(slug), await read_approvals(slug))
    return {**data, **order_state(slug)}


@router.get("/projects/{slug}/storyboard")
async def get_storyboard(slug: str) -> dict[str, Any]:
    return await _storyboard(slug)


class OrderRequest(BaseModel):
    order: list[str]


@router.put("/projects/{slug}/shots/order")
async def put_shot_order(slug: str, body: OrderRequest) -> dict[str, Any]:
    """Drag-and-drop: new shot order, backed up first; ids never change."""
    validate_slug(slug)
    reorder_shots(slug, body.order)
    return await _storyboard(slug)


@router.post("/projects/{slug}/shots/order/undo")
async def undo_shot_order(slug: str) -> dict[str, Any]:
    validate_slug(slug)
    undo_reorder(slug)
    return await _storyboard(slug)


@router.patch("/projects/{slug}/shots/{shot_id}/gate")
async def patch_shot_gate(slug: str, shot_id: str, body: GatePatchRequest) -> dict[str, Any]:
    res = {"ok": True, "shot_id": shot_id}
    if body.keyframe is not None:
        res = update_shot_gate(slug, shot_id, keyframe_rel_path=body.keyframe)
    if body.gates is not None:
        await set_keyframe_gate(slug, shot_id, body.gates)
    return {**res, "storyboard": apply_to_storyboard(slug, read_storyboard(slug), await read_approvals(slug))}


@router.patch("/projects/{slug}/shots/{shot_id}/meta")
async def patch_shot_meta(slug: str, shot_id: str, body: ShotMetaPatchRequest) -> dict[str, Any]:
    """Updates a shot's engine (h3|kod), kod_sablon, and/or continuity links (location, props) in shotlist.json."""
    validate_slug(slug)
    res = update_shot_meta(
        slug,
        shot_id,
        engine=body.engine,
        kod_sablon=body.kod_sablon,
        mimari=body.mimari,
        location=body.location,
        props=body.props,
        kamera={k: v for k, v in (("size", body.size), ("angle", body.angle), ("move", body.move)) if v is not None},
    )
    return {**res, "storyboard": await _storyboard(slug)}


def _shot_has_locked_refs(slug: str, shot_id: str) -> bool:
    """True when the shot references at least one character, location, or object with an existing locked ref image."""
    film_dir = get_project_dir(slug)
    sl_path = film_dir / "03_previz" / "shotlist.json"
    cont_path = film_dir / "continuity.json"
    if not sl_path.exists() or not cont_path.exists():
        return False
    try:
        sl = json.loads(sl_path.read_text(encoding="utf-8"))
        cont = json.loads(cont_path.read_text(encoding="utf-8"))
    except ValueError:
        return False
    shot = next((s for s in sl.get("shots", []) if s.get("id") == shot_id), None)
    if not shot:
        return False
    checks = [
        ("locations", [shot.get("location")] if shot.get("location") else []),
        ("characters", list(shot.get("characters") or [])),
        ("objects", list(shot.get("props") or [])),
        ("time_of_day", [shot.get("time")] if shot.get("time") else []),
    ]
    for group, ids in checks:
        table = cont.get(group) or {}
        for eid in ids:
            entry = table.get(eid)
            ref = entry.get("ref") if isinstance(entry, dict) else None
            if ref and (film_dir / ref).is_file():
                return True
    return False


@router.post("/projects/{slug}/keyframes/generate")
async def generate_keyframe(slug: str, body: KeyframeGenerateRequest) -> dict[str, Any]:
    validate_slug(slug)
    if body.katman not in ("taslak", "orta", "kilit"):
        raise HTTPException(status_code=400, detail="katman taslak, orta veya kilit olmalidir.")

    if _shot_has_locked_refs(slug, body.shot_id):
        subcmd = "gorsel"
        argv = [
            "kare",
            film_arg(slug),
            "--shot",
            body.shot_id,
            "--hangi",
            "baslangic",
            "--aday",
            "1",
            "--seed",
            str(body.seed),
        ]
    else:
        subcmd = "medya"
        argv = [
            "gorsel",
            "--film",
            film_arg(slug),
            "--shot",
            body.shot_id,
            "--katman",
            body.katman,
            "--seed",
            str(body.seed),
        ]

    if body.dry_run:
        code, out, err = await runner.run_capture(subcmd, [*argv, "--dry-run"], timeout=30.0)
        token = dry_run_store.issue([subcmd, *argv])
        return {
            "dry_run": True,
            "ok": code == 0,
            "stdout": out,
            "stderr": err,
            "confirm_token": token,
        }

    dry_run_store.verify_and_consume(body.confirm_token, [subcmd, *argv])
    job = await runner.start_job(
        subcmd,
        argv,
        label=f"Keyframe uretimi: {slug} / {body.shot_id}",
        slug=slug,
        is_gpu=True,
    )
    return {"ok": True, "job_id": job.job_id, "stream_url": f"/api/jobs/{job.job_id}/stream"}


@router.post("/projects/{slug}/keyframes/regional-edit")
async def regional_edit_keyframe(slug: str, body: RegionalEditRequest) -> dict[str, Any]:
    """Enforces Fotokopi Yasagi: edits strictly within user bounding box and archives prior PNG."""
    validate_slug(slug)
    src = resolve_project_path(slug, body.source_rel_path, must_exist=True)
    if body.box.w <= 4 or body.box.h <= 4:
        raise HTTPException(status_code=400, detail="Secili duzeltme bolgesi cok kucuk.")
    if not body.instruction_en.strip():
        raise HTTPException(status_code=400, detail="Ingilizce duzeltme talimati bos olamaz.")

    sub = "detay" if body.mode == "detay" else "duzelt"
    bolge = f"{max(0, body.box.x)},{max(0, body.box.y)},{body.box.w},{body.box.h}"
    # Preserve canonical output path; archive original into _eski_vN before executing
    stem = src.stem
    out_path = src.with_name(f"{stem}_edit.png")
    out_rel = str(out_path.relative_to(resolve_project_path(slug, ".", must_exist=False))) if False else (
        str(Path(body.source_rel_path).parent / f"{stem}_edit.png")
    )

    if sub == "detay":
        argv = [
            "detay",
            str(src),
            "--bolge",
            bolge,
            "--talimat",
            body.instruction_en.strip(),
            "-o",
            str(src.parent / f"{stem}_edit.png"),
        ]
    else:
        argv = [
            "duzelt",
            str(src),
            "--bolge",
            bolge,
            "--talimat",
            body.instruction_en.strip(),
            "--yumusak",
            str(max(0, min(64, body.feather_px))),
            "-o",
            str(src.parent / f"{stem}_edit.png"),
        ]

    if body.dry_run:
        token = dry_run_store.issue(["gorsel", *argv])
        return {
            "dry_run": True,
            "bolge": bolge,
            "out_rel": out_rel,
            "confirm_token": token,
        }

    dry_run_store.verify_and_consume(body.confirm_token, ["gorsel", *argv])
    archived_rel = archive_keyframe_version(slug, body.source_rel_path)

    async def _on_done(exit_code: int) -> None:
        if exit_code == 0 and (src.parent / f"{stem}_edit.png").exists():
            update_shot_gate(slug, body.shot_id, keyframe_rel_path=out_rel)
            await runner.run_capture("durum", [film_arg(slug)], timeout=15.0)

    job = await runner.start_job(
        "gorsel",
        argv,
        label=f"Bolgesel duzeltme: {body.shot_id} ({bolge})",
        slug=slug,
        is_gpu=True,
        on_finish=_on_done,
    )
    return {
        "ok": True,
        "archived_rel": archived_rel,
        "out_rel": out_rel,
        "job_id": job.job_id,
        "stream_url": f"/api/jobs/{job.job_id}/stream",
    }


@router.post("/projects/{slug}/storyboard/board")
async def build_storyboard_board(slug: str) -> dict[str, Any]:
    validate_slug(slug)
    job = await runner.start_job(
        "storyboard",
        ["tahta", film_arg(slug), "--sutun", "3", "--sayfa", "9"],
        label=f"Storyboard paftasi: {slug}",
        slug=slug,
        is_gpu=False,
    )
    return {"ok": True, "job_id": job.job_id, "stream_url": f"/api/jobs/{job.job_id}/stream"}


@router.post("/projects/{slug}/storyboard/animatic")
async def build_storyboard_animatic(slug: str, body: AnimaticRequest) -> dict[str, Any]:
    validate_slug(slug)
    argv = ["animatic", film_arg(slug), "--zoom", str(body.zoom)]
    if body.muzik_rel_path:
        wav = resolve_project_path(slug, body.muzik_rel_path, must_exist=True)
        argv.extend(["--muzik", str(wav)])
    job = await runner.start_job(
        "storyboard",
        argv,
        label=f"Animatik olusturma: {slug}",
        slug=slug,
        is_gpu=False,
    )
    return {"ok": True, "job_id": job.job_id, "stream_url": f"/api/jobs/{job.job_id}/stream"}

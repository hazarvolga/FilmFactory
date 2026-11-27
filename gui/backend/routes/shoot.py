"""MiniMax H3 shooting (dry-run + 48GB RAM gate + GPU lock + DUR) & Dailies take voting."""

from __future__ import annotations

import asyncio
import json
import re
import urllib.error
import urllib.request
from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ..config import MLX_SERVE_URL
from ..editors import delete_take, purge_rejected_takes, recommend_dailies_takes, vote_take
from ..approvals import SHOOT_GATES, closed_for, read_approvals
from ..guards import (
    film_arg,
    check_ram_preflight,
    dry_run_store,
    get_project_dir,
    validate_slug,
)
from ..readers import read_dailies, read_project_state
from ..runner import runner
from ..telemetry import collect_telemetry

router = APIRouter(tags=["shoot"])

LAYER_SPECS = {
    "taslak": {"res": "640x384", "steps": 6, "per_shot_min": 1.7},
    "orta": {"res": "960x544", "steps": 6, "per_shot_min": 6.0},
    "kilit": {"res": "1344x768", "steps": 6, "per_shot_min": 14.0},
}


STEP_CHOICES = (4, 6, 8)   # sd-cli sigma presets hyperflow-h3-flash-4|6|8; only 6 is measured
DEFAULT_STEPS = 6
PRIORITIES = ("HERO", "ESSENTIAL", "SUPPORT", "RECOVERY", "OPTIONAL")


class ShootRequest(BaseModel):
    katman: str = "taslak"
    adim: int = DEFAULT_STEPS
    sadece: str | None = None
    oncelik: str | None = None
    seed: str | None = None
    secilenler: bool = False
    zorla: bool = False
    confirm_token: str | None = None


class VoteRequest(BaseModel):
    karar: str
    not_: str | None = None


KOD_SABLONLAR = ("pafta", "baslik", "veri", "jenerik", "mimari")
# kod render kalite seviyesi -> (yatay, dikey) boyut; film oranindan secilir (mimari three.js master boyutunda render)
KOD_SEVIYE = {"1080p": ("1920x1080", "1080x1920"), "1440p": ("2560x1440", "1440x2560"), "4k": ("3840x2160", "2160x3840")}
PLAN_LIST_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.,-]{0,200}$")
SIZE_RE = re.compile(r"^\d{3,4}x\d{3,4}$")


class KodRenderRequest(BaseModel):
    plan: str | None = None
    sablon: Literal["pafta", "baslik", "veri", "jenerik", "mimari"] | None = None
    size: str | None = None
    seviye: Literal["1080p", "1440p", "4k"] | None = None
    fps: int | None = None
    dry_run: bool = False


def _seviye_boyut(slug: str, seviye: str) -> str:
    """Kalite seviyesini filmin kendi oranina (9:16 dikey ya da yatay) gore piksel boyutuna cevirir."""
    sl_path = get_project_dir(slug) / "03_previz" / "shotlist.json"
    sl = json.loads(sl_path.read_text(encoding="utf-8")) if sl_path.exists() else {}
    dikey = str(sl.get("aspect") or sl.get("aspect_ratio") or "16:9").strip() == "9:16"
    yatay, dik = KOD_SEVIYE[seviye]
    return dik if dikey else yatay


def _build_kod_argv(slug: str, body: KodRenderRequest) -> list[str]:
    argv = [film_arg(slug)]
    if body.plan and body.plan.strip():
        plan_clean = body.plan.strip()
        if not PLAN_LIST_RE.fullmatch(plan_clean):
            raise HTTPException(status_code=400, detail=f"Gecersiz plan kimligi: {plan_clean!r}")
        argv.extend(["--plan", plan_clean])
    if body.sablon:
        argv.extend(["--sablon", body.sablon])
    if body.size and body.size.strip():
        size_clean = body.size.strip()
        if not SIZE_RE.fullmatch(size_clean):
            raise HTTPException(status_code=422, detail=f"Gecersiz boyut (orn. 1920x1080): {size_clean!r}")
        argv.extend(["--size", size_clean])
    elif body.seviye:
        argv.extend(["--size", _seviye_boyut(slug, body.seviye)])
    if body.fps is not None:
        if not (12 <= body.fps <= 60):
            raise HTTPException(status_code=422, detail="FPS 12 ile 60 arasinda olmalidir.")
        argv.extend(["--fps", str(body.fps)])
    return argv


def _layer_resolution(katman: str, specs: dict[str, str], fallback: str) -> str:
    """Shooting layer size of the film's own aspect (21:9 is not 640x384)."""
    key = {"taslak": "keyframe_taslak_res", "orta": "keyframe_orta_res", "kilit": "keyframe_res"}.get(katman)
    return specs.get(key or "", fallback) or fallback


def _estimate_measured(katman: str, adim: int) -> bool:
    """Time estimates were measured for 6 steps on the draft and final layers only."""
    return adim == DEFAULT_STEPS and katman != "orta"


def _clean_priorities(oncelik: str | None) -> str:
    items = [x.strip().upper() for x in (oncelik or "").split(",") if x.strip()]
    unknown = [x for x in items if x not in PRIORITIES]
    if unknown:
        raise HTTPException(status_code=400, detail=f"Bilinmeyen öncelik: {', '.join(unknown)}.")
    return ",".join(items)


def _build_shoot_argv(slug: str, body: ShootRequest) -> list[str]:
    if body.katman not in LAYER_SPECS:
        raise HTTPException(status_code=400, detail="katman taslak, orta veya kilit olmalidir.")
    if body.adim not in STEP_CHOICES:
        raise HTTPException(status_code=400, detail="Adım sayısı 4, 6 veya 8 olmalıdır.")
    if body.adim < DEFAULT_STEPS and body.katman != "taslak":
        raise HTTPException(status_code=400, detail="4 adım yalnız taslak katmanda kullanılır.")
    oncelik = _clean_priorities(body.oncelik)
    argv = [film_arg(slug), "--katman", body.katman]
    if body.adim != DEFAULT_STEPS:
        argv.extend(["--adim", str(body.adim)])
    if body.sadece and body.sadece.strip():
        argv.extend(["--sadece", body.sadece.strip()])
    if oncelik:
        argv.extend(["--oncelik", oncelik])
    if body.seed and body.seed.strip():
        argv.extend(["--seed", body.seed.strip()])
    if body.secilenler:
        argv.append("--secilenler")
    if body.zorla:
        argv.append("--zorla")
    return argv


@router.post("/projects/{slug}/shoot/dry-run")
async def shoot_dry_run(slug: str, body: ShootRequest) -> dict[str, Any]:
    validate_slug(slug)
    state = read_project_state(slug)
    argv = _build_shoot_argv(slug, body)
    code, out, err = await runner.run_capture("cekim", [*argv, "--dry-run"], timeout=30.0)
    telemetry = await collect_telemetry()

    takes_planned: list[dict[str, str]] = []
    skipped_count = 0
    for line in out.splitlines():
        s = line.strip()
        low = s.lower()
        m_plan = re.search(r"(sc\d+_sh\d+__[^\s]+)", s)
        if m_plan and any(tok in low for tok in ("atlandi", "atlanacak", "mevcut", "var (")):
            skipped_count += 1
        elif m_plan:
            takes_planned.append({"take": m_plan.group(1), "line": s})

    m_est = re.search(r"tahmini.*?([\d.]+)\s*(dk|saat)", out, re.IGNORECASE)
    layer_info = LAYER_SPECS[body.katman]
    est_min = round(len(takes_planned) * layer_info["per_shot_min"], 1)
    if m_est:
        val = float(m_est.group(1))
        est_min = round(val * 60.0 if m_est.group(2).lower() == "saat" else val, 1)

    approvals = await read_approvals(slug)
    closed_gates = closed_for(approvals, SHOOT_GATES)
    gates_ok = (code != 3) and not state["brief_gate_error"] and not state["h3_gate_error"] and not closed_gates
    confirm_token = dry_run_store.issue(["cekim", *argv]) if gates_ok else None

    return {
        "ok": code == 0,
        "exit_code": code,
        "gates_ok": gates_ok,
        "brief_gate_error": state["brief_gate_error"],
        "h3_gate_error": state["h3_gate_error"],
        "closed_gates": closed_gates,
        "gate_warnings": approvals["warnings"],
        "grammar_warnings": approvals.get("gramer", []),
        "layer": body.katman,
        "layer_resolution": _layer_resolution(body.katman, state["aspect_specs"], layer_info["res"]),
        "layer_steps": body.adim,
        "estimate_measured": _estimate_measured(body.katman, body.adim),
        "project_aspect": state["aspect"],
        "master_resolution": state["aspect_specs"]["master_res"],
        "planned_count": len(takes_planned),
        "existing_skipped_count": skipped_count,
        "takes_planned": takes_planned,
        "estimated_minutes": est_min,
        "ram_preflight": telemetry["ram"],
        "gpu_status": telemetry["gpu"],
        "confirm_token": confirm_token,
        "stdout": out,
        "stderr": err,
    }


def _unload_loaded_mlx_models() -> int:
    """Best-effort unload of loaded MLX-Serve models to free 48 GB Unified Memory before sd-cli H3."""
    unloaded = 0
    try:
        with urllib.request.urlopen(f"{MLX_SERVE_URL}/v1/models", timeout=2.5) as resp:
            payload = json.loads(resp.read().decode("utf-8", errors="replace"))
    except (urllib.error.URLError, OSError, ValueError):
        return 0
    for item in payload.get("data") or []:
        mid = item.get("id") if isinstance(item, dict) else None
        state = str(item.get("state") or "").lower() if isinstance(item, dict) else ""
        if not mid or (state and state not in ("loaded", "ready", "active")):
            continue
        req = urllib.request.Request(
            f"{MLX_SERVE_URL}/v1/unload-model",
            data=json.dumps({"model": mid}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=3.0):
                unloaded += 1
        except (urllib.error.URLError, OSError):
            continue
    return unloaded


@router.post("/projects/{slug}/shoot/start")
async def shoot_start(slug: str, body: ShootRequest) -> dict[str, Any]:
    validate_slug(slug)
    argv = _build_shoot_argv(slug, body)

    # 1) Mandatory confirm_token from Phase 1 dry-run
    dry_run_store.verify_and_consume(body.confirm_token, ["cekim", *argv])

    # 2) Check Brief + Territory + H3 gates
    state = read_project_state(slug)
    if state["brief_gate_error"] or state["h3_gate_error"]:
        raise HTTPException(
            status_code=403,
            detail=state["brief_gate_error"] or state["h3_gate_error"],
        )

    # 3) Auto-unload loaded MLX-Serve models before 48 GB Unified Memory pre-flight
    await asyncio.to_thread(_unload_loaded_mlx_models)
    telemetry = await collect_telemetry()
    check_ram_preflight(telemetry)

    # 4) Clear stale DUR sentinel if user intentionally starts a new shoot
    film_dir = get_project_dir(slug)
    dur_path = film_dir / "04_cekim" / "DUR"
    if dur_path.exists():
        dur_path.unlink(missing_ok=True)

    async def _on_done(_code: int) -> None:
        await runner.run_capture("durum", [film_arg(slug)], timeout=15.0)

    job = await runner.start_job(
        "cekim",
        argv,
        label=f"MiniMax H3 Cekim: {slug} ({body.katman})",
        slug=slug,
        is_gpu=True,
        on_finish=_on_done,
    )
    return {
        "ok": True,
        "job_id": job.job_id,
        "stream_url": f"/api/jobs/{job.job_id}/stream",
    }


@router.post("/projects/{slug}/shoot/stop")
async def shoot_stop(slug: str) -> dict[str, Any]:
    film_dir = get_project_dir(slug)
    dur_dir = film_dir / "04_cekim"
    dur_dir.mkdir(parents=True, exist_ok=True)
    dur_file = dur_dir / "DUR"
    dur_file.write_text("GUI temiz durdurma istegi\n", encoding="utf-8")
    return {"ok": True, "dur_path": str(dur_file)}


@router.get("/projects/{slug}/dailies")
async def get_dailies(slug: str) -> dict[str, Any]:
    return read_dailies(slug)


@router.patch("/projects/{slug}/dailies/{take_id}/vote")
async def patch_take_vote(slug: str, take_id: str, body: VoteRequest) -> dict[str, Any]:
    res = vote_take(slug, take_id, body.karar, note=body.not_)
    await runner.run_capture("durum", [film_arg(slug)], timeout=15.0)
    return {**res, "dailies": read_dailies(slug)}


@router.delete("/projects/{slug}/dailies/{take_id}")
async def delete_dailies_take(slug: str, take_id: str) -> dict[str, Any]:
    """Moves a take's media files to Trash and removes its take-log.csv entry."""
    validate_slug(slug)
    res = delete_take(slug, take_id)
    await runner.run_capture("durum", [film_arg(slug)], timeout=15.0)
    return {**res, "dailies": read_dailies(slug)}


@router.post("/projects/{slug}/dailies/purge-rejected")
async def post_purge_rejected_takes(slug: str) -> dict[str, Any]:
    """Moves all RED takes' media files to Trash and removes their rows from take-log.csv."""
    validate_slug(slug)
    res = purge_rejected_takes(slug)
    if res["purged_count"] > 0:
        await runner.run_capture("durum", [film_arg(slug)], timeout=15.0)
    return {**res, "dailies": read_dailies(slug)}


class RecommendDailiesRequest(BaseModel):
    force: bool = False


@router.post("/projects/{slug}/dailies/recommend")
async def post_recommend_dailies(slug: str, body: RecommendDailiesRequest | None = None) -> dict[str, Any]:
    """Auto-selects highest-scoring take per shot in take-log.csv."""
    validate_slug(slug)
    force = bool(body.force) if body else False
    res = recommend_dailies_takes(slug, force=force)
    if res["selected_count"] > 0:
        await runner.run_capture("durum", [film_arg(slug)], timeout=15.0)
    return {**res, "dailies": read_dailies(slug)}


@router.post("/projects/{slug}/kod/render")
async def kod_render(slug: str, body: KodRenderRequest) -> dict[str, Any]:
    """Renders programmatic HTML Canvas 2D shots (`sinema.py kod`, CPU only, no GPU lock)."""
    validate_slug(slug)
    argv = _build_kod_argv(slug, body)

    if body.dry_run:
        code, out, err = await runner.run_capture("kod", [*argv, "--dry-run", "--json"], timeout=30.0)
        parsed: dict[str, Any] | None = None
        stripped = out.strip()
        if stripped.startswith("{"):
            try:
                obj = json.loads(stripped)
                if isinstance(obj, dict):
                    parsed = obj
            except ValueError:
                pass
        if parsed is None:
            for line in reversed(stripped.splitlines()):
                s = line.strip()
                if s.startswith("{"):
                    try:
                        parsed = json.loads(s)
                        break
                    except ValueError:
                        pass
        return {
            "dry_run": True,
            "ok": code == 0,
            "exit_code": code,
            "plan": body.plan,
            "estimate": "CPU / HTML Canvas · GPU kullanmaz · 1080p",
            "data": parsed,
            "stdout": out,
            "stderr": err,
        }

    async def _on_done(_code: int) -> None:
        await runner.run_capture("durum", [film_arg(slug)], timeout=15.0)

    label = f"Kodla uret: {slug}" + (f" / {body.plan.strip()}" if body.plan and body.plan.strip() else "")
    job = await runner.start_job(
        "kod",
        argv,
        label=label,
        slug=slug,
        is_gpu=False,
        on_finish=_on_done,
    )
    return {
        "ok": True,
        "job_id": job.job_id,
        "stream_url": f"/api/jobs/{job.job_id}/stream",
    }

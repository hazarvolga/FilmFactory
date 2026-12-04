"""Headless Blender rendering routes (status, dry-run estimate + token, RAM/GPU-gated start)."""

from __future__ import annotations

import asyncio
import json
import re
import sys
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ..config import SINEMA_PY
from ..guards import (
    check_ram_preflight,
    dry_run_store,
    film_arg,
    get_project_dir,
    unload_mlx_and_wait,
    validate_slug,
)
from ..runner import runner
from ..telemetry import collect_telemetry

if str(SINEMA_PY.parent) not in sys.path:
    sys.path.insert(0, str(SINEMA_PY.parent))
import _blender_paket  # skill module  # isort: skip

router = APIRouter(tags=["blender"])

BLENDER_ENGINES = ("eevee", "cycles")
BLENDER_CODECS = ("h264", "hevc10", "prores")
POLYHAVEN_TYPES = ("hdri", "texture", "model")
POLYHAVEN_IMPORT_TIMEOUT_S = 600.0  # 8k HDRI indirmeleri buyuk; ag yeniden denemeleri dahil
SHOT_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
LOCATION_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,95}$")
ASSET_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
POLYHAVEN_RES_RE = re.compile(r"^[0-9]{1,2}[kK]$")
_ESTIMATE_RE = re.compile(r"tahmini\s+sure\s*~?([\d.]+)\s*(dk|saat)", re.IGNORECASE)
_FRAMES_RE = re.compile(r"\((\d+)\s*kare", re.IGNORECASE)
_RES_RE = re.compile(r"\b(\d{3,4}x\d{3,4})\b")


class BlenderShootRequest(BaseModel):
    plan: str | None = None
    motor: str = "eevee"
    codec: str = "h264"
    kare: int | None = None
    ornek: int | None = None
    genislik: int | None = None
    yukseklik: int | None = None
    fps: int | None = None
    confirm_token: str | None = None


def _parse_json_output(raw: str) -> dict[str, Any] | None:
    stripped = (raw or "").strip()
    if not stripped:
        return None
    if stripped.startswith("{"):
        try:
            obj = json.loads(stripped)
            if isinstance(obj, dict):
                return obj
        except ValueError:
            pass
    for line in reversed(stripped.splitlines()):
        s = line.strip()
        if s.startswith("{"):
            try:
                obj = json.loads(s)
                if isinstance(obj, dict):
                    return obj
            except ValueError:
                continue
    return None


def _default_shot_id(slug: str) -> str | None:
    sl_path = get_project_dir(slug) / "03_previz" / "shotlist.json"
    if not sl_path.is_file():
        return None
    try:
        data = json.loads(sl_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    shots = data.get("shots") if isinstance(data, dict) else None
    if not isinstance(shots, list):
        return None
    for shot in shots:
        if isinstance(shot, dict):
            sid = str(shot.get("id") or "").strip()
            if sid and SHOT_ID_RE.fullmatch(sid):
                return sid
    return None


def _build_blender_argv(slug: str, body: BlenderShootRequest) -> tuple[list[str], str]:
    if body.motor not in BLENDER_ENGINES:
        raise HTTPException(
            status_code=400,
            detail=f"Gecersiz Blender motoru: {body.motor!r}. Beklenen: {', '.join(BLENDER_ENGINES)}.",
        )
    if body.codec not in BLENDER_CODECS:
        raise HTTPException(
            status_code=400,
            detail=f"Gecersiz codec: {body.codec!r}. Beklenen: {', '.join(BLENDER_CODECS)}.",
        )
    if body.kare is not None and body.kare <= 0:
        raise HTTPException(
            status_code=422,
            detail="Kare sayisi pozitif tam sayi olmalidir.",
        )
    if body.ornek is not None and not (1 <= body.ornek <= 4096):
        raise HTTPException(
            status_code=422,
            detail="Ornek sayisi 1 ile 4096 arasinda olmalidir.",
        )
    if body.fps is not None and not (12 <= body.fps <= 60):
        raise HTTPException(
            status_code=422,
            detail="FPS 12 ile 60 arasinda olmalidir.",
        )
    if body.genislik is not None and not (64 <= body.genislik <= 7680):
        raise HTTPException(
            status_code=422,
            detail="Genislik 64 ile 7680 piksel arasinda olmalidir.",
        )
    if body.yukseklik is not None and not (64 <= body.yukseklik <= 4320):
        raise HTTPException(
            status_code=422,
            detail="Yukseklik 64 ile 4320 piksel arasinda olmalidir.",
        )

    shot_id: str | None = None
    if body.plan is not None and body.plan.strip():
        plan_clean = body.plan.strip()
        if ".." in plan_clean or not SHOT_ID_RE.fullmatch(plan_clean):
            raise HTTPException(
                status_code=400,
                detail=f"Gecersiz plan kimligi: {plan_clean!r}",
            )
        shot_id = plan_clean
    else:
        shot_id = _default_shot_id(slug)
        if not shot_id:
            raise HTTPException(
                status_code=400,
                detail="Plan kimligi (plan) belirtilmeli veya shotlist.json icinde en az bir plan bulunmalidir.",
            )

    argv = ["cekim", film_arg(slug), "--shot", shot_id, "--motor", body.motor, "--codec", body.codec]
    if body.kare is not None:
        argv.extend(["--kare", str(body.kare)])
    if body.ornek is not None:
        argv.extend(["--ornek", str(body.ornek)])
    if body.genislik is not None:
        argv.extend(["--genislik", str(body.genislik)])
    if body.yukseklik is not None:
        argv.extend(["--yukseklik", str(body.yukseklik)])
    if body.fps is not None:
        argv.extend(["--fps", str(body.fps)])
    return argv, shot_id


@router.get("/projects/{slug}/blender/status")
async def blender_status(slug: str) -> dict[str, Any]:
    """Checks local Blender installation, version, render script, and supported engines."""
    validate_slug(slug)
    code, out, err = await runner.run_capture("blender", ["durum", "--json"], timeout=30.0)
    parsed = _parse_json_output(out)
    if code == 0 and parsed is not None:
        available = bool(parsed.get("ok"))
        version = parsed.get("surum")
        return {
            "ok": available,
            "available": available,
            "blender_path": parsed.get("blender_path"),
            "version": version,
            "surum": version,
            "surum_uygun": _blender_paket.surum_uygun(version),
            "surumler": parsed.get("surumler") or [],
            "render_script_mevcut": bool(parsed.get("render_script_mevcut", False)),
            "engines": list(BLENDER_ENGINES),
            "codecs": list(BLENDER_CODECS),
            "exit_code": code,
            "stderr": err,
        }
    return {
        "ok": False,
        "available": False,
        "blender_path": None,
        "version": None,
        "surum": None,
        "surum_uygun": False,
        "surumler": [],
        "render_script_mevcut": False,
        "engines": list(BLENDER_ENGINES),
        "codecs": list(BLENDER_CODECS),
        "exit_code": code,
        "stderr": (err or out).strip(),
    }


@router.post("/projects/{slug}/shoot/blender/dry-run")
async def blender_shoot_dry_run(slug: str, body: BlenderShootRequest) -> dict[str, Any]:
    """Runs `sinema.py blender cekim` without `--onay` to get time estimate and issue confirm_token."""
    validate_slug(slug)
    argv, shot_id = _build_blender_argv(slug, body)
    code, out, err = await runner.run_capture("blender", argv, timeout=30.0)
    telemetry = await collect_telemetry()

    combined = f"{out}\n{err}".strip()
    low = combined.lower()
    is_estimate_gate = code == 0 or "onay gerekli" in low or "tahmini sure" in low

    est_min: float | None = None
    m_est = _ESTIMATE_RE.search(combined)
    if m_est:
        val = float(m_est.group(1))
        est_min = round(val * 60.0 if m_est.group(2).lower() == "saat" else val, 1)

    m_frames = _FRAMES_RE.search(combined)
    frame_count = int(m_frames.group(1)) if m_frames else body.kare
    m_res = _RES_RE.search(combined)
    resolution = m_res.group(1) if m_res else None

    confirm_token = dry_run_store.issue(["blender", *argv]) if is_estimate_gate else None

    return {
        "ok": is_estimate_gate,
        "exit_code": code,
        "plan": shot_id,
        "motor": body.motor,
        "codec": body.codec,
        "kare": frame_count,
        "resolution": resolution,
        "estimated_minutes": est_min,
        "ram_preflight": telemetry["ram"],
        "gpu_status": telemetry["gpu"],
        "confirm_token": confirm_token,
        "stdout": out,
        "stderr": err,
    }


@router.post("/projects/{slug}/shoot/blender/start")
async def blender_shoot_start(slug: str, body: BlenderShootRequest) -> dict[str, Any]:
    """Verifies dry-run token, unloads MLX + checks 48 GB RAM, and starts GPU-locked Blender render."""
    validate_slug(slug)
    argv, shot_id = _build_blender_argv(slug, body)

    # 1) Mandatory confirm_token from dry-run preview
    dry_run_store.verify(body.confirm_token, ["blender", *argv])

    # 2) Free MLX-Serve memory and verify 48 GB RAM preflight INSIDE GPU lock
    async def _pre_start() -> None:
        await asyncio.to_thread(unload_mlx_and_wait)
        telemetry = await collect_telemetry()
        check_ram_preflight(telemetry)

    async def _on_done(_code: int) -> None:
        await runner.run_capture("durum", [film_arg(slug)], timeout=15.0)

    job = await runner.start_job(
        "blender",
        [*argv, "--onay", "--json"],
        label=f"Blender Cekim: {slug} / {shot_id} ({body.motor})",
        slug=slug,
        is_gpu=True,
        on_finish=_on_done,
        pre_start=_pre_start,
        wait_timeout_s=20.0,
    )
    dry_run_store.consume(body.confirm_token)  # yalniz is baslayinca harcanir
    return {
        "ok": True,
        "job_id": job.job_id,
        "stream_url": f"/api/jobs/{job.job_id}/stream",
    }


class BlenderKeyframesRequest(BaseModel):
    seed: int = 42
    talimat: str = ""
    boyut: str | None = None
    dry_run: bool = False
    confirm_token: str | None = None


KEYFRAMES_TAHMIN = "Blender EEVEE ile 2 kare ve FLUX boyama · GPU işi · süre ölçülmedi"


@router.post("/projects/{slug}/shots/{shot_id}/blender-keyframes")
async def blender_shot_keyframes(slug: str, shot_id: str, body: BlenderKeyframesRequest) -> dict[str, Any]:
    """Renders first+last frames of the shot from its 3D .glb in Blender and paints them photorealistically via FLUX.
    GPU isi: once `dry_run` belirtec ve tahmin verir; gercek is yalniz o belirtecle (yonetmenin ikinci tiki) baslar."""
    validate_slug(slug)
    sid = shot_id.strip()
    if ".." in sid or not SHOT_ID_RE.fullmatch(sid):
        raise HTTPException(status_code=400, detail=f"Gecersiz plan kimligi: {shot_id!r}")
    if not (0 <= body.seed <= 2**31 - 1):
        raise HTTPException(status_code=422, detail="Tohum (seed) 0 ile 2147483647 arasinda olmalidir.")

    argv = ["kareler", film_arg(slug), "--shot", sid, "--seed", str(body.seed), "--json"]
    if body.boyut and body.boyut.strip():
        if not _RES_RE.fullmatch(body.boyut.strip()):
            raise HTTPException(status_code=422, detail="Boyut WxH biciminde olmalidir (orn. 1344x768).")
        argv.extend(["--boyut", body.boyut.strip()])
    if body.talimat and body.talimat.strip():
        argv.extend(["--talimat", body.talimat.strip()[:1200]])

    if body.dry_run:
        return {
            "dry_run": True,
            "ok": True,
            "shot_id": sid,
            "seed": body.seed,
            "tahmin": KEYFRAMES_TAHMIN,
            "confirm_token": dry_run_store.issue(["blender", *argv]),
        }

    dry_run_store.verify(body.confirm_token, ["blender", *argv])
    job = await runner.start_job(
        "blender",
        argv,
        label=f"3B İlk+Son Kare: {slug} / {sid}",
        slug=slug,
        is_gpu=True,
        wait_timeout_s=20.0,
    )
    dry_run_store.consume(body.confirm_token)  # yalniz is baslayinca harcanir
    return {
        "ok": True,
        "job_id": job.job_id,
        "stream_url": f"/api/jobs/{job.job_id}/stream",
    }


class FloorplanRequest(BaseModel):
    svg: bool = True
    blend: bool = False


class PolyHavenImportRequest(BaseModel):
    asset_id: str
    tur: str = "hdri"
    cozunurluk: str = "2k"


@router.post("/projects/{slug}/scenes/{scene_id}/floorplan")
async def blender_scene_floorplan(
    slug: str,
    scene_id: str,
    body: FloorplanRequest | None = None,
) -> dict[str, Any]:
    """Generates a 2D SVG (and optional Blender .blend/.png) floor plan for a scene."""
    validate_slug(slug)
    sid = scene_id.strip()
    if ".." in sid or not SHOT_ID_RE.fullmatch(sid):
        raise HTTPException(status_code=400, detail=f"Gecersiz sahne kimligi: {scene_id!r}")
    req = body or FloorplanRequest()
    argv = ["floorplan", film_arg(slug), "--sahne", sid, "--json"]
    if req.svg:
        argv.append("--svg")
    if req.blend:
        argv.append("--blend")

    gpu_kwargs: dict[str, Any] = (
        {"gpu_label": f"Blender kat plani: {slug} / {sid}", "gpu_kind": "gpu", "wait_timeout_s": 5.0}
        if req.blend
        else {}
    )
    code, out, err = await runner.run_capture(
        "blender", argv, timeout=120.0 if req.blend else 30.0, **gpu_kwargs
    )
    parsed = _parse_json_output(out)
    if code != 0 or parsed is None:
        raise HTTPException(
            status_code=400 if code != 0 else 500,
            detail=(err or out).strip() or "Floor plan uretilemedi.",
        )
    return parsed


@router.get("/polyhaven/search")
async def polyhaven_search(
    tur: str = "hdri",
    sorgu: str = "",
    kategori: str = "",
    limit: int = 20,
) -> dict[str, Any]:
    """Searches Poly Haven CC0 assets (HDRI, PBR texture, 3D model) via sinema.py."""
    if tur not in POLYHAVEN_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Gecersiz Poly Haven turu: {tur!r}. Beklenen: {', '.join(POLYHAVEN_TYPES)}.",
        )
    if not (1 <= limit <= 100):
        raise HTTPException(status_code=422, detail="limit 1 ile 100 arasinda olmalidir.")

    argv = [
        "kaynak",
        "polyhaven",
        "--tur",
        tur,
        "--ara",
        sorgu.strip()[:200],
        "--kategori",
        kategori.strip()[:100],
        "--limit",
        str(limit),
        "--json",
    ]
    code, out, err = await runner.run_capture("blender", argv, timeout=30.0)
    parsed = _parse_json_output(out)
    if code != 0 or parsed is None:
        raise HTTPException(
            status_code=502,
            detail=(err or out).strip() or "Poly Haven aramasi basarisiz.",
        )
    return parsed


@router.post("/projects/{slug}/polyhaven/import")
async def polyhaven_import(slug: str, body: PolyHavenImportRequest) -> dict[str, Any]:
    """Downloads a Poly Haven CC0 asset into the project and registers it in rights.json."""
    validate_slug(slug)
    if body.tur not in POLYHAVEN_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Gecersiz Poly Haven turu: {body.tur!r}. Beklenen: {', '.join(POLYHAVEN_TYPES)}.",
        )
    aid = body.asset_id.strip()
    if ".." in aid or "/" in aid or "\\" in aid or not ASSET_ID_RE.fullmatch(aid):
        raise HTTPException(status_code=400, detail=f"Gecersiz Poly Haven varlik kimligi: {body.asset_id!r}")
    res_clean = body.cozunurluk.strip().lower()
    if not POLYHAVEN_RES_RE.fullmatch(res_clean):
        raise HTTPException(status_code=422, detail="Cozunurluk bicimi gecersiz (orn. 1k, 2k, 4k).")

    argv = [
        "kaynak",
        "polyhaven",
        film_arg(slug),
        "--tur",
        body.tur,
        "--indir",
        aid,
        "--cozunurluk",
        res_clean,
        "--json",
    ]
    code, out, err = await runner.run_capture("blender", argv, timeout=POLYHAVEN_IMPORT_TIMEOUT_S)
    parsed = _parse_json_output(out)
    if code != 0 or parsed is None:
        raise HTTPException(
            status_code=502,
            detail=(err or out).strip() or "Poly Haven indirme basarisiz.",
        )
    return parsed


@router.post("/projects/{slug}/locations/{location_id}/blender-set")
async def blender_location_master_set(slug: str, location_id: str) -> dict[str, Any]:
    """Builds a Tier 1 Master 3D Set `.blend` for a location from continuity + Look DNA + HDRI."""
    validate_slug(slug)
    lid = location_id.strip()
    if (
        not lid
        or lid != location_id
        or lid in (".", "..")
        or ".." in lid
        or "/" in lid
        or "\\" in lid
        or "\x00" in lid
        or not LOCATION_ID_RE.fullmatch(lid)
    ):
        raise HTTPException(status_code=400, detail=f"Gecersiz mekan kimligi: {location_id!r}")

    argv = ["set-kur", film_arg(slug), "--mekan", lid, "--json"]
    code, out, err = await runner.run_capture(
        "blender",
        argv,
        timeout=180.0,
        gpu_label=f"Blender Master Set: {slug} / {lid}",
        gpu_kind="gpu",
        wait_timeout_s=5.0,
    )
    parsed = _parse_json_output(out)
    if code != 0 or parsed is None:
        raise HTTPException(
            status_code=400 if code != 0 else 500,
            detail=(err or out).strip() or "Master 3D Set kurulamadi.",
        )
    return parsed


class SceneBuildRequest(BaseModel):
    yenile: bool = False


@router.post("/projects/{slug}/shots/{shot_id}/blender-scene")
async def blender_shot_scene_build(slug: str, shot_id: str, body: SceneBuildRequest | None = None) -> dict[str, Any]:
    """Builds a Tier 2 per-shot 3D `.blend` scene inheriting the location's Master Set."""
    validate_slug(slug)
    sid = shot_id.strip()
    if (
        not sid
        or sid != shot_id
        or sid in (".", "..")
        or ".." in sid
        or "/" in sid
        or "\\" in sid
        or "\x00" in sid
        or not SHOT_ID_RE.fullmatch(sid)
    ):
        raise HTTPException(status_code=400, detail=f"Gecersiz plan kimligi: {shot_id!r}")

    argv = ["sahne-kur", film_arg(slug), "--plan", sid, "--json"]
    if body and body.yenile:
        film = get_project_dir(slug)
        if not (film / "03_previz" / "blender" / f"{sid}__scene_job.json").is_file():
            raise HTTPException(status_code=409, detail="El yapımı sahne korunuyor.")
        argv.append("--uzerine-yaz")
    code, out, err = await runner.run_capture(
        "blender",
        argv,
        timeout=180.0,
        gpu_label=f"Blender Plan Sahnesi: {slug} / {sid}",
        gpu_kind="gpu",
        wait_timeout_s=5.0,
    )
    parsed = _parse_json_output(out)
    if code != 0 or parsed is None:
        raise HTTPException(
            status_code=400 if code != 0 else 500,
            detail=(err or out).strip() or "Plan 3D sahnesi kurulamadi.",
        )
    return parsed

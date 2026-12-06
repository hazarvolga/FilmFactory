"""MiniMax H3 shooting (dry-run + 48GB RAM gate + GPU lock + DUR) & Dailies take voting."""

from __future__ import annotations

import asyncio
import csv
import datetime
import json
import logging
import os
import re
import secrets
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from .. import kod_sablon
from ..approvals import SHOOT_GATES, closed_for, read_approvals
from ..config import SINEMA_PY
from ..editors import (
    _file_lock,
    _write_take_log_unlocked,
    delete_take,
    mark_take_watched,
    purge_rejected_takes,
    recommend_dailies_takes,
    vote_take,
)
from ..guards import (
    check_ram_preflight,
    dry_run_store,
    film_arg,
    get_project_dir,
    unload_mlx_and_wait,
    validate_slug,
)
from ..readers import read_dailies, read_project_state
from ..runner import runner
from ..telemetry import collect_telemetry
from .system import get_cloud_api_key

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
    onizleme: bool = False
    confirm_token: str | None = None
    auto_manage_mlx: bool = False
    bellek_devri: bool = False
    guvenli_mod: bool = False


class VoteRequest(BaseModel):
    karar: str
    not_: str | None = None


KOD_SABLONLAR = ("pafta", "baslik", "veri", "jenerik", "mimari", "sahne3d")
KOD_GPU_SABLONLAR = kod_sablon._kod._GPU_SABLONLAR  # tek kaynak: kod.py (sahne3d, mimari, tarif)
# kod render kalite seviyesi -> oran bazli piksel boyutlari (21:9/2.39:1 dahil, LOOK=0 master uyumlu)
KOD_SEVIYE = {"1080p": ("1920x1080", "1080x1920"), "1440p": ("2560x1440", "1440x2560"), "4k": ("3840x2160", "2160x3840")}
KOD_SEVIYE_ORAN = {
    "21:9":   {"1080p": "1920x804",  "1440p": "2560x1072", "4k": "3840x1608"},
    "2.39:1": {"1080p": "1920x804",  "1440p": "2560x1072", "4k": "3840x1608"},
    "1:1":    {"1080p": "1080x1080", "1440p": "1440x1440", "4k": "2160x2160"},
    "4:5":    {"1080p": "1080x1350", "1440p": "1440x1800", "4k": "2160x2700"},
    "1.85:1": {"1080p": "1920x1038", "1440p": "2560x1384", "4k": "3840x2076"},
    "4:3":    {"1080p": "1440x1080", "1440p": "1920x1440", "4k": "2880x2160"},
}
PLAN_LIST_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.,-]{0,200}$")
SEED_LIST_RE = re.compile(r"^\d+(?:,\d+){0,15}$")
SIZE_RE = re.compile(r"^\d{3,4}x\d{3,4}$")


class KodRenderRequest(BaseModel):
    plan: str | None = None
    sablon: Literal["pafta", "baslik", "veri", "jenerik", "mimari", "sahne3d", "tarif"] | None = None
    size: str | None = None
    seviye: Literal["1080p", "1440p", "4k"] | None = None
    fps: int | None = None
    codec: Literal["h264", "hevc10", "prores4444"] | None = None
    dry_run: bool = False
    yazi: bool = False      # yalniz `yazi` alani olan planlarin kinetik yazi bindirmesini uretir (`kod --yazi`)
    overlay: bool = False   # saydam RGBA bindirme katmani (`kod --overlay`): 03_previz/kod/overlays/<plan>/; tarif ve serbest dahil
    motor: Literal["cinecode", "hyperframes", "remotion"] | None = None   # yoksa plan/proje kod_motoru, sonra cinecode
    confirm_token: str | None = None   # dry-run belirteci; CPU sablonu dahil her render ister


def _seviye_boyut(slug: str, seviye: str) -> str:
    """Kalite seviyesini filmin kendi oranina (16:9, 9:16, 21:9, 2.39:1, 1:1, 4:5...) gore piksel boyutuna cevirir."""
    sl_path = get_project_dir(slug) / "03_previz" / "shotlist.json"
    sl = json.loads(sl_path.read_text(encoding="utf-8")) if sl_path.exists() else {}
    oran = str(sl.get("aspect") or sl.get("aspect_ratio") or "16:9").strip()
    if oran in KOD_SEVIYE_ORAN:
        return KOD_SEVIYE_ORAN[oran][seviye]
    yatay, dik = KOD_SEVIYE[seviye]
    return dik if oran == "9:16" else yatay


def _build_kod_argv(slug: str, body: KodRenderRequest) -> list[str]:
    argv = [film_arg(slug)]
    if body.plan and body.plan.strip():
        plan_clean = body.plan.strip()
        if not PLAN_LIST_RE.fullmatch(plan_clean):
            raise HTTPException(status_code=400, detail=f"Gecersiz plan kimligi: {plan_clean!r}")
        argv.extend(["--plan", plan_clean])
    if body.yazi:
        argv.append("--yazi")   # --yazi bindirmeyi de acar; ayrica --overlay gerekmez
    elif body.overlay:
        argv.append("--overlay")
    if not body.yazi and body.sablon:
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
    if body.codec:
        argv.extend(["--codec", body.codec])
    if body.motor:
        argv.extend(["--motor", body.motor])
    return argv


def _layer_resolution(katman: str, specs: dict[str, str], fallback: str) -> str:
    """Shooting layer size of the film's own aspect (21:9 is not 640x384)."""
    key = {"taslak": "keyframe_taslak_res", "orta": "keyframe_orta_res", "kilit": "keyframe_res"}.get(katman)
    return specs.get(key or "", fallback) or fallback


def _import_cekim_kuyrugu() -> Any:
    scripts_dir = str(SINEMA_PY.parent)
    if scripts_dir not in sys.path:
        sys.path.insert(0, scripts_dir)
    import cekim_kuyrugu  # type: ignore[import-not-found]
    return cekim_kuyrugu


def _estimate_measured(katman: str, adim: int, *, guvenli_mod: bool = False) -> bool:
    """Time estimates are measured when step count is 6 and layer evidence is 'olculdu'."""
    if adim != DEFAULT_STEPS:
        return False
    ck = _import_cekim_kuyrugu()
    tablo = ck.katman_tablosu(api_bicimi=True, guvenli_mod=guvenli_mod)
    return tablo.get(katman, {}).get("kanit") == "olculdu"


def _shoot_parca_bilgisi(slug: str, body: ShootRequest) -> tuple[list[dict[str, Any]], str, str, float]:
    """Kapsamdaki her H3 plani icin parcalama/sure ozeti, katman kaniti, olcum modu ve toplam sure tahmini (sn)."""
    ck = _import_cekim_kuyrugu()
    film_dir = get_project_dir(slug)
    sl_path = film_dir / "03_previz" / "shotlist.json"
    try:
        sl = json.loads(sl_path.read_text(encoding="utf-8")) if sl_path.is_file() else {}
    except (OSError, ValueError):
        sl = {}
    kt = ck.katman_coz(body.katman, sl.get("aspect") or sl.get("aspect_ratio"), guvenli_mod=body.guvenli_mod)
    katman_kanit = ck.kanit_norm(kt.get("kanit"))
    olcum_modu = ck.olcum_modu_norm(kt.get("olcum_modu"), varsayilan=("guvenli" if body.guvenli_mod else "standart"))
    log = ck.take_log_oku(film_dir)
    raw_shots = list(sl.get("shots") or []) if isinstance(sl, dict) else []
    try:
        raw_shots = [*raw_shots, *ck.pickup_planlari(film_dir, raw_shots)]
    except Exception:  # noqa: BLE001
        pass
    shots = [s for s in raw_shots if isinstance(s, dict) and str(s.get("engine") or "h3").lower() == "h3"]
    if body.sadece and body.sadece.strip():
        ids = {x.strip() for x in body.sadece.split(",") if x.strip()}
        shots = [s for s in shots if s.get("id") in ids]
    if body.oncelik and body.oncelik.strip():
        op = {x.strip().upper() for x in body.oncelik.split(",") if x.strip()}
        shots = [s for s in shots if str(s.get("priority", "")).upper() in op]
    if body.secilenler:
        shots = [s for s in shots if ck.secili_take(log, s.get("id"), "taslak")]

    bilgiler: list[dict[str, Any]] = []
    toplam_sn = 0.0
    seed_carpan = len([x for x in body.seed.split(",") if x.strip()]) if (body.seed and body.seed.strip()) else 0
    for s in shots:
        init_var = bool(s.get("chain_from") or s.get("keyframe"))
        try:
            pp = ck.parca_plani(s, kt, init=init_var, zorla=body.zorla, katman=body.katman)
        except SystemExit:
            continue
        haric = sorted(ck.yasakli_tohumlar(log, pp["shot_id"]))
        if body.seed and body.seed.strip():
            secilen_tohumlar = [int(x.strip()) for x in body.seed.split(",") if x.strip().isdigit()]
        else:
            secilen_tohumlar = ck.otomatik_tohumlar_sec(s, log)
        bilgiler.append({
            "shot_id": pp["shot_id"],
            "duration_s": pp["duration_s"],
            "gercek_sure_sn": pp["gercek_sure_sn"],
            "gercek_kare": pp["gercek_kare"],
            "tavan_kare": pp["tavan_kare"],
            "parca_sayisi": pp["parca_sayisi"],
            "parca_sure_sn": pp["parca_sure_sn"],
            "kirpildi": pp["kirpildi"],
            "parcalandi": pp["parcalandi"],
            "kanit": pp["kanit"],
            "olcum_modu": pp.get("olcum_modu", olcum_modu),
            "secilen_tohumlar": secilen_tohumlar,
            "haric_tohumlar": haric,
        })
        n_seed = seed_carpan or max(1, len(secilen_tohumlar))
        toplam_sn += ck.parca_sure_tahmini(body.katman, pp["parca_kareleri"], ilk_init=init_var, guvenli_mod=body.guvenli_mod) * n_seed
    return bilgiler, katman_kanit, olcum_modu, toplam_sn


def _clean_priorities(oncelik: str | None) -> str:
    items = [x.strip().upper() for x in (oncelik or "").split(",") if x.strip()]
    unknown = [x for x in items if x not in PRIORITIES]
    if unknown:
        raise HTTPException(status_code=400, detail=f"Bilinmeyen öncelik: {', '.join(unknown)}.")
    return ",".join(items)


def _is_single_shot_preview(body: ShootRequest) -> bool:
    """True when director explicitly requests a fast single-shot draft preview (no full-film board gate)."""
    if not body.onizleme:
        return False
    sadece_clean = (body.sadece or "").strip()
    if body.katman != "taslak" or not sadece_clean or "," in sadece_clean:
        raise HTTPException(
            status_code=400,
            detail="Tek plan taslak önizleme modu yalnız katman='taslak' ve tek bir plan (sadece) ile kullanılır.",
        )
    return True


def _build_shoot_argv(slug: str, body: ShootRequest) -> list[str]:
    if body.katman not in LAYER_SPECS:
        raise HTTPException(status_code=400, detail="katman taslak, orta veya kilit olmalidir.")
    if body.adim not in STEP_CHOICES:
        raise HTTPException(status_code=400, detail="Adım sayısı 4, 6 veya 8 olmalıdır.")
    if body.adim < DEFAULT_STEPS and body.katman != "taslak":
        raise HTTPException(status_code=400, detail="4 adım yalnız taslak katmanda kullanılır.")
    _is_single_shot_preview(body)  # tek plan onizleme kurallarini dogrular (400)
    oncelik = _clean_priorities(body.oncelik)
    argv = [film_arg(slug), "--katman", body.katman]
    if body.adim != DEFAULT_STEPS:
        argv.extend(["--adim", str(body.adim)])
    if body.sadece and body.sadece.strip():
        sadece_clean = body.sadece.strip()
        if ".." in sadece_clean or not PLAN_LIST_RE.fullmatch(sadece_clean):
            raise HTTPException(status_code=400, detail=f"Gecersiz plan listesi (sadece): {sadece_clean!r}")
        argv.extend(["--sadece", sadece_clean])
    if oncelik:
        argv.extend(["--oncelik", oncelik])
    if body.seed and body.seed.strip():
        seed_clean = body.seed.strip()
        if not SEED_LIST_RE.fullmatch(seed_clean):
            raise HTTPException(status_code=400, detail=f"Gecersiz seed degeri (yalniz virgulle ayrilmis tam sayilar): {seed_clean!r}")
        argv.extend(["--seed", seed_clean])
    if body.secilenler:
        argv.append("--secilenler")
    if body.zorla:
        argv.append("--zorla")
    if body.bellek_devri:
        argv.append("--bellek-devri")
    if body.guvenli_mod:
        argv.append("--guvenli-mod")
    return argv


def _preview_blockers(slug: str, body: ShootRequest, h3_gate_error: str) -> list[dict[str, str]]:
    """Tek plan onizlemesinin atlanamaz sert kapilari, yalniz secili plan icin (film geneli isaret engellemez).
    KILIT KEYFRAME kapisi yalniz kilit katmanda calisir; onizleme taslak katmanla sinirli oldugu icin burada dogmaz."""
    plan = (body.sadece or "").strip()
    blockers: list[dict[str, str]] = []
    if h3_gate_error:
        blockers.append({"ad": "bolge", "kademe": "sert", "sorun": str(h3_gate_error)})
    sl_path = get_project_dir(slug) / "03_previz" / "shotlist.json"
    try:
        shots = json.loads(sl_path.read_text(encoding="utf-8")).get("shots") or []
    except (OSError, ValueError):
        shots = []
    shot = next((s for s in shots if isinstance(s, dict) and s.get("id") == plan), {})
    if shot.get("keyframe_kontrol") == "gerekli":
        blockers.append({
            "ad": "keyframe kontrol",
            "kademe": "sert",
            "sorun": f"{plan}: otomatik keyframe denetimi kontrol gerekli dedi; kareyi yeniden secin ya da duzeltin",
        })
    return blockers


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
    parca_bilgisi, katman_kanit, olcum_modu, parca_toplam_sn = _shoot_parca_bilgisi(slug, body)
    ck = _import_cekim_kuyrugu()
    if m_est:
        val = float(m_est.group(1))
        est_min = round(val * 60.0 if m_est.group(2).lower() == "saat" else val, 1)
    elif parca_bilgisi and len(takes_planned) > 0:
        est_min = round(parca_toplam_sn / 60.0, 1)
    else:
        carpan = ck.GUVENLI_MOD_SURE_CARPANI if body.guvenli_mod else 1.0
        est_min = round(len(takes_planned) * layer_info["per_shot_min"] * carpan, 1)
    est_max = round(est_min * (1.0 + ck.RED_YENIDEN_CEKIM_ORANI), 1)
    toplam_parca_sayisi = sum(int(p["parca_sayisi"]) for p in parca_bilgisi)

    approvals = await read_approvals(slug)
    is_preview = _is_single_shot_preview(body)
    preview_blockers = _preview_blockers(slug, body, state["h3_gate_error"]) if is_preview else []
    closed_gates = preview_blockers if is_preview else closed_for(approvals, SHOOT_GATES)
    gates_ok = (code != 3) and not state["h3_gate_error"] and not closed_gates
    confirm_token = dry_run_store.issue(["cekim", *argv]) if (code == 0 and gates_ok) else None

    return {
        "ok": code == 0,
        "exit_code": code,
        "gates_ok": gates_ok,
        "brief_gate_error": state["brief_gate_error"],
        "h3_gate_error": state["h3_gate_error"],
        "closed_gates": closed_gates,
        "preview_blockers": preview_blockers,
        "gate_warnings": approvals["warnings"],
        "grammar_warnings": approvals.get("gramer", []),
        "layer": body.katman,
        "layer_resolution": _layer_resolution(body.katman, state["aspect_specs"], layer_info["res"]),
        "layer_steps": body.adim,
        "guvenli_mod": bool(body.guvenli_mod),
        "olcum_modu": olcum_modu,
        "estimate_measured": _estimate_measured(body.katman, body.adim, guvenli_mod=body.guvenli_mod),
        "katman_kanit": katman_kanit,
        "parca_bilgisi": parca_bilgisi,
        "toplam_parca_sayisi": toplam_parca_sayisi,
        "project_aspect": state["aspect"],
        "master_resolution": state["aspect_specs"]["master_res"],
        "planned_count": len(takes_planned),
        "existing_skipped_count": skipped_count,
        "takes_planned": takes_planned,
        "estimated_minutes": est_min,
        "estimated_minutes_with_retakes": est_max,
        "estimated_range_minutes": {"min_dk": est_min, "max_dk": est_max},
        "ram_preflight": telemetry["ram"],
        "gpu_status": telemetry["gpu"],
        "confirm_token": confirm_token,
        "stdout": out,
        "stderr": err,
    }


def _preflight_after_handoff(telemetry: dict[str, Any]) -> dict[str, Any]:
    """Bellek devrinde MLX bellegi cekimden hemen once bosaltilir: on kontrol onu bos sayar."""
    ram = telemetry.get("ram", {})
    if ram.get("available_measured") is False:   # olcum yoksa MLX eklenerek esik gecilmez (Paket1 fix 3)
        return telemetry
    mlx = float(ram.get("mlx_serve_rss_gb", 0.0))
    return {**telemetry, "ram": {**ram, "available_gb": float(ram.get("available_gb", 0.0)) + mlx, "mlx_serve_rss_gb": 0.0}}


def _unload_loaded_mlx_models() -> int:
    """Best-effort unload of loaded MLX-Serve models to free 48 GB Unified Memory before sd-cli H3."""
    return int(unload_mlx_and_wait().get("count", 0))


@router.post("/projects/{slug}/shoot/start")
async def shoot_start(slug: str, body: ShootRequest) -> dict[str, Any]:
    validate_slug(slug)
    argv = _build_shoot_argv(slug, body)

    # 1) Mandatory confirm_token from Phase 1 dry-run
    dry_run_store.verify(body.confirm_token, ["cekim", *argv])

    # 2) Check Brief + Territory + H3 gates + Approval gates
    state = read_project_state(slug)
    if state["h3_gate_error"]:
        raise HTTPException(status_code=403, detail=state["h3_gate_error"])
    approvals = await read_approvals(slug)
    is_preview = _is_single_shot_preview(body)
    if is_preview:
        preview_blockers = _preview_blockers(slug, body, state["h3_gate_error"])
        if preview_blockers:
            raise HTTPException(
                status_code=409,
                detail="Taslak onizleme sert kapida durdu: " + "; ".join(b["sorun"] for b in preview_blockers) + ".",
            )
    closed_gates = [] if is_preview else closed_for(approvals, SHOOT_GATES)
    if closed_gates:
        raise HTTPException(
            status_code=403,
            detail=f"Cekim oncesi onay kapilari kapali: {', '.join(str(g.get('ad', g)) for g in closed_gates)}.",
        )

    # 3) Auto-unload loaded MLX-Serve models (and optionally quit MLX-Serve.app) + 48 GB RAM pre-flight INSIDE GPU lock
    async def _pre_start() -> None:
        # Bellek devrinde bosaltma ve geri yukleme cekim komutunun icinde yapilir (yuklu modeller kaydedilir).
        if not body.bellek_devri:
            await asyncio.to_thread(_unload_loaded_mlx_models)
        if body.auto_manage_mlx and not body.bellek_devri:
            try:
                await asyncio.to_thread(
                    subprocess.run,
                    ["osascript", "-e", 'tell application "MLX-Serve" to quit'],
                    capture_output=True,
                    text=True,
                    timeout=8.0,
                )
            except (OSError, subprocess.SubprocessError):
                pass
            await asyncio.sleep(2.0)
        telemetry = await collect_telemetry()
        check_ram_preflight(_preflight_after_handoff(telemetry) if body.bellek_devri else telemetry)
        # Clear stale DUR sentinel if user intentionally starts a new shoot
        film_dir = get_project_dir(slug)
        dur_path = film_dir / "04_cekim" / "DUR"
        if dur_path.exists():
            dur_path.unlink(missing_ok=True)

    async def _on_done(_code: int) -> None:
        try:
            await runner.run_capture("durum", [film_arg(slug)], timeout=15.0)
        finally:
            if body.auto_manage_mlx and not body.bellek_devri:
                try:
                    await asyncio.to_thread(
                        subprocess.run,
                        ["open", "-a", "MLX-Serve"],
                        capture_output=True,
                        text=True,
                        timeout=8.0,
                    )
                except (OSError, subprocess.SubprocessError):
                    pass

    job = await runner.start_job(
        "cekim",
        argv,
        label=f"MiniMax H3 Cekim: {slug} ({body.katman})",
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


@router.post("/projects/{slug}/takes/{take}/watched")
async def post_take_watched(slug: str, take: str) -> dict[str, Any]:
    """Marks a take as watched (`izlendi=evet`) in 04_cekim/take-log.csv."""
    validate_slug(slug)
    res = await asyncio.to_thread(mark_take_watched, slug, take)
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


_TAKE_LOG_COLS = [
    "zaman", "shot", "katman", "genislik", "yukseklik", "kare", "seed", "prompt_hash",
    "baslangic_karesi", "sure_sn", "kapi", "gurultu", "orta_akis", "take", "karar",
    "not", "hata_sinifi", "izlendi",
]
_SHOT_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{1,64}$")
_SOURCE_RE = re.compile(r"^[a-z0-9_-]{1,24}$")
_MAX_TAKE_UPLOAD = 250 * 1024 * 1024


def _probe_video_meta(mp4_path: Any) -> tuple[int, int, int, float]:
    """ffprobe ile (genislik, yukseklik, kare, sure_sn) okur; basarisizsa varsayilan doner."""
    try:
        proc = subprocess.run(
            [
                "ffprobe", "-v", "error", "-select_streams", "v:0",
                "-show_entries", "stream=width,height,nb_frames,duration",
                "-of", "json", str(mp4_path),
            ],
            capture_output=True, text=True, timeout=10, check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            s = (json.loads(proc.stdout).get("streams") or [{}])[0]
            w = int(s.get("width") or 1920)
            h = int(s.get("height") or 1080)
            dur = float(s.get("duration") or 6.0)
            nb = int(s.get("nb_frames") or round(dur * 24))
            return w, h, max(1, nb), round(dur, 2)
    except (OSError, subprocess.SubprocessError, ValueError, TypeError, IndexError) as exc:
        logging.getLogger(__name__).debug("ffprobe meta failed for %s: %s", mp4_path, exc)
    return 1920, 1080, 144, 6.0


def log_external_take(film_dir: Any, dest: Any, shot_id: str, src: str, take_id: str,
                      karar: str = "SECILDI", note: str | None = None) -> None:
    """Appends one external take row to 04_cekim/take-log.csv atomically under a per-file lock."""
    w, h, kare, dur = _probe_video_meta(dest)
    csv_path = film_dir / "04_cekim" / "take-log.csv"
    decision = (karar or "").strip().upper()
    row = {
        "zaman": datetime.datetime.now().isoformat(timespec="seconds"),
        "shot": shot_id,
        "katman": "harici",
        "genislik": str(w),
        "yukseklik": str(h),
        "kare": str(kare),
        "seed": "0",
        "prompt_hash": src,
        "baslangic_karesi": "",
        "sure_sn": str(dur),
        "kapi": "GECTI",
        "gurultu": "0",
        "orta_akis": "0",
        "take": take_id,
        "karar": decision,
        "not": note or f"Harici take ({src})",
        "hata_sinifi": "",
        "izlendi": "1",
    }
    with _file_lock(csv_path):
        rows: list[dict[str, str]] = []
        columns: list[str] = list(_TAKE_LOG_COLS)
        if csv_path.exists():
            with csv_path.open("r", encoding="utf-8", newline="") as f:
                reader = csv.DictReader(f)
                if reader.fieldnames:
                    columns = list(reader.fieldnames)
                rows = list(reader)
        if decision == "SECILDI":
            for existing in rows:
                if (existing.get("shot") or "").strip() == shot_id and (existing.get("karar") or "").strip().upper() == "SECILDI":
                    existing["karar"] = "YEDEK"
        rows.append(row)
        _write_take_log_unlocked(csv_path, columns, rows)


def _existing_log_columns(csv_path: Any) -> list[str]:
    """Header of an existing take-log.csv: a row is written in the file's own column order, never a fixed one
    (older films and the shooting queue use a different column set; a fixed order would shift every value)."""
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        return next(csv.reader(f), [])


async def stream_request_to_file(
    request: Request,
    dest: Path,
    *,
    min_bytes: int = 128,
    max_bytes: int = _MAX_TAKE_UPLOAD,
) -> int:
    """Streams request body to a temp file in `dest.parent`, enforcing size limits mid-stream, then atomically replaces `dest`."""
    content_length = request.headers.get("content-length")
    if content_length is not None:
        try:
            if int(content_length) > max_bytes:
                raise HTTPException(status_code=413, detail="Video dosyasi en fazla 250 MB olabilir.")
        except ValueError:
            pass

    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp_path: Path | None = None
    total = 0
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb",
            dir=dest.parent,
            prefix=f".{dest.name}.",
            suffix=".tmp",
            delete=False,
        ) as tmp:
            tmp_path = Path(tmp.name)
            async for chunk in request.stream():
                if not chunk:
                    continue
                total += len(chunk)
                if total > max_bytes:
                    raise HTTPException(status_code=413, detail="Video dosyasi en fazla 250 MB olabilir.")
                await asyncio.to_thread(tmp.write, chunk)
            if total < min_bytes:
                raise HTTPException(status_code=422, detail="Bos veya gecersiz video dosyasi.")
            await asyncio.to_thread(tmp.flush)
            await asyncio.to_thread(os.fsync, tmp.fileno())
        os.replace(tmp_path, dest)
        tmp_path = None
        return total
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)


# ISO-BMFF ana markasi gorsel (HEIF/AVIF) ya da yalniz ses (M4A/M4B/M4P/F4A/F4B) olan dosyalar take olamaz.
# Ret listesi: isom/mp42/avc1/qt/M4V gibi video markalari gecmeye devam eder.
_VIDEO_DISI_MARKALAR = frozenset({
    b"heic", b"heix", b"heim", b"heis", b"hevc", b"hevx", b"mif1", b"msf1", b"avif", b"avis",
    b"M4A ", b"M4B ", b"M4P ", b"F4A ", b"F4B ",
})


def _read_head(path: Path, n: int) -> bytes:
    with path.open("rb") as f:
        return f.read(n)


@router.post("/projects/{slug}/dailies/upload-take")
async def post_upload_external_take(
    slug: str,
    shot_id: str,
    request: Request,
    source: str = "higgsfield",
) -> dict[str, Any]:
    """Higgsfield / Google Flow / Kling / harici .mp4 klibini dogrudan projeye take olarak ekler."""
    validate_slug(slug)
    if not _SHOT_ID_RE.match(shot_id):
        raise HTTPException(status_code=422, detail="Gecersiz plan kimligi (shot_id).")
    src = re.sub(r"[^a-z0-9_-]", "", (source or "harici").lower()) or "harici"
    if not _SOURCE_RE.match(src):
        src = "harici"

    film_dir = get_project_dir(slug)
    takes_dir = film_dir / "04_cekim" / "takes"
    takes_dir.mkdir(parents=True, exist_ok=True)
    ts = f"{datetime.datetime.now().strftime('%Y%m%d_%H%M%S')}_{secrets.token_hex(2)}"
    take_id = f"{shot_id}__harici_{src}__{ts}"
    dest = takes_dir / f"{take_id}.mp4"
    await stream_request_to_file(request, dest, min_bytes=128, max_bytes=_MAX_TAKE_UPLOAD)
    head = await asyncio.to_thread(_read_head, dest, 12)
    if head[4:8] != b"ftyp" or head[8:12] in _VIDEO_DISI_MARKALAR:
        dest.unlink(missing_ok=True)
        raise HTTPException(status_code=422, detail="MP4 video dosyası değil.")

    await asyncio.to_thread(log_external_take, film_dir, dest, shot_id, src, take_id)

    await runner.run_capture("durum", [film_arg(slug)], timeout=15.0)
    return {
        "ok": True,
        "take_id": take_id,
        "rel_path": str(dest.relative_to(film_dir)),
        "dailies": read_dailies(slug),
    }


def _kod_serbest_plan_var(slug: str, body: KodRenderRequest) -> bool:
    """Hedef planlardan biri serbest sahne mi (`kod.py:serbest_plani_mi` tek kaynagi)?"""
    kod_mod = kod_sablon._kod
    try:
        film_dir = get_project_dir(slug)
        sl = json.loads((film_dir / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
        shots = kod_mod.planlari_sec(sl if isinstance(sl, dict) else {}, body.plan)
    except (OSError, ValueError, AttributeError, HTTPException):
        return False
    kod_dir = film_dir / "03_previz" / "kod"
    for s in shots:
        if not isinstance(s, dict):
            continue
        sid = str(s.get("id") or "")
        if not sid or ".." in sid or not PLAN_LIST_RE.fullmatch(sid):
            continue
        if kod_mod.serbest_plani_mi(kod_dir, s):
            return True
    return False


def _kod_render_needs_gpu(slug: str, body: KodRenderRequest) -> bool:
    """sahne3d, mimari, tarif ve serbest sahneler (Three.js) — acik, otomatik veya toplu modda — GPU kilidi gerektirir.

    Plan secimi ve sablon karari `kod.py` ile aynidir (`planlari_sec`, `sablon_sec`): sablonsuz plan, planli
    varligin .glb'si varsa `sahne3d`e duser; karar burada kopyalanmaz.
    """
    if _kod_serbest_plan_var(slug, body):  # yazi bindirmesi de serbest modulden (Three.js) kurulur
        return True
    if body.yazi:
        return False
    kod_mod = kod_sablon._kod
    if body.sablon and body.sablon in kod_mod.SABLONLAR:
        return body.sablon in KOD_GPU_SABLONLAR
    try:
        film_dir = get_project_dir(slug)
        sl = json.loads((film_dir / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
        shots = kod_mod.planlari_sec(sl if isinstance(sl, dict) else {}, body.plan)
    except (OSError, ValueError, AttributeError, HTTPException):
        return False
    return any(
        kod_mod.sablon_sec(s, film_dir, body.sablon) in KOD_GPU_SABLONLAR
        for s in shots if isinstance(s, dict)
    )


@router.get("/kod/sablonlar")
def list_kod_templates(slug: str | None = None) -> dict[str, Any]:
    """Yerlesik + (slug verilirse) proje ozel kod sablon manifest listesini dondurur."""
    film_dir: Path | None = None
    if slug and slug.strip():
        validate_slug(slug.strip())
        film_dir = get_project_dir(slug.strip())
    return {"sablonlar": kod_sablon.sablon_katalogu(film_dir)}


@router.get("/projects/{slug}/kod/motorlar")
def get_kod_motors(slug: str) -> dict[str, Any]:
    """Salt okunur: secilebilir kod motorlari (cinecode ana; HyperFrames, Remotion secmeli), hazir/neden/lisans."""
    validate_slug(slug)
    return {"motorlar": kod_sablon.motor_listesi(get_project_dir(slug))}


@router.get("/projects/{slug}/kod/oneriler")
def get_kod_suggestions(slug: str) -> dict[str, Any]:
    """Salt-okunur Story-to-Motion onerileri: shotlist.json'dan uygun planlar icin `kod` sablonu onerir."""
    validate_slug(slug)
    sl_path = get_project_dir(slug) / "03_previz" / "shotlist.json"
    if not sl_path.is_file():
        return {"oneriler": []}
    try:
        sl = json.loads(sl_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=f"shotlist.json okunamadi: {exc}") from exc
    return {"oneriler": kod_sablon.kod_onerileri(sl if isinstance(sl, dict) else {})}


@router.get("/projects/{slug}/shots/{shot_id}/kod-onizleme", response_class=HTMLResponse)
def get_kod_preview_html(slug: str, shot_id: str, fps: int = 24) -> HTMLResponse:
    """Planin `kod.py` deterministik HTML sahnesini canli iframe onizleme icin dondurur."""
    validate_slug(slug)
    sid = shot_id.strip()
    if not PLAN_LIST_RE.fullmatch(sid):
        raise HTTPException(status_code=400, detail=f"Gecersiz plan kimligi: {sid!r}")
    film_dir = get_project_dir(slug)
    sl_path = film_dir / "03_previz" / "shotlist.json"
    if not sl_path.is_file():
        raise HTTPException(status_code=404, detail="shotlist.json bulunamadi")
    try:
        sl = json.loads(sl_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=422, detail=f"shotlist.json okunamadi: {exc}") from exc
    shots = sl.get("shots") if isinstance(sl, dict) else []
    shot = next((s for s in shots if isinstance(s, dict) and str(s.get("id") or "") == sid), None)
    if shot is None:
        raise HTTPException(status_code=404, detail=f"Plan bulunamadi: {sid}")
    ozel_html = film_dir / "03_previz" / "kod" / f"{sid}.html"
    if ozel_html.is_file():
        return HTMLResponse(ozel_html.read_text(encoding="utf-8"))
    cont_path = film_dir / "continuity.json"
    cont = json.loads(cont_path.read_text(encoding="utf-8")) if cont_path.is_file() else {}
    sablon = kod_sablon._kod.sablon_sec(shot, film_dir, None)
    oran = str(sl.get("aspect") or sl.get("aspect_ratio") or "16:9").strip()
    w, h = (720, 1280) if oran == "9:16" else (1280, 720)
    fps_safe = max(12, min(60, int(fps)))
    html = kod_sablon._kod.html_uret(shot, film_dir.name, sablon, w, h, fps_safe, cont=cont, film_dir=film_dir)
    return HTMLResponse(html)


@router.post("/projects/{slug}/kod/render")
async def kod_render(slug: str, body: KodRenderRequest) -> dict[str, Any]:
    """Renders programmatic HTML Canvas 2D or Three.js WebGL2 (`sahne3d`, `mimari`) shots (`sinema.py kod`)."""
    validate_slug(slug)
    argv = _build_kod_argv(slug, body)
    is_3d = _kod_render_needs_gpu(slug, body)
    res_label = (body.seviye or body.size or "1080p").strip()
    estimate_text = (
        f"WebGL2 / Three.js 3B · GPU kullanır · {res_label}"
        if is_3d
        else f"CPU / HTML Canvas · GPU kullanmaz · {res_label}"
    )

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
            "confirm_token": dry_run_store.issue(["kod", *argv]) if code == 0 else None,   # Paket1 fix 4
            "plan": body.plan,
            "estimate": estimate_text,
            "data": parsed,
            "stdout": out,
            "stderr": err,
        }

    async def _on_done(_code: int) -> None:
        await runner.run_capture("durum", [film_arg(slug)], timeout=15.0)

    dry_run_store.verify(body.confirm_token, ["kod", *argv])
    label = f"Kodla uret: {slug}" + (f" / {body.plan.strip()}" if body.plan and body.plan.strip() else "")
    job = await runner.start_job(
        "kod",
        argv,
        label=label,
        slug=slug,
        is_gpu=is_3d,
        on_finish=_on_done,
    )
    dry_run_store.consume(body.confirm_token)  # yalniz is baslayinca harcanir
    return {
        "ok": True,
        "job_id": job.job_id,
        "stream_url": f"/api/jobs/{job.job_id}/stream",
    }


class CloudShootRequest(BaseModel):
    provider: Literal["google_ai", "minimax_h3", "fal_ai", "higgsfield"]
    shot_id: str | None = None
    dry_run: bool = True   # ucretli is: varsayilan yalniz onizleme, gercek is belirtecle ikinci istekte
    confirm_token: str | None = None


CLOUD_COST_WARNING = "Bu iş bulut sağlayıcısında ücretlendirilir."


def _cloud_plan_count(slug: str, shot_id: str | None) -> int:
    """`bulut_motor.py cekim` hedef sayisi: tek plan ya da shotlist'teki kimlikli tum planlar (dis komut calistirmaz).
    Tek plan shotlist'te yoksa 0 (Paket1 fix 4: hedefsiz onizlemeye belirtec verilmez)."""
    sl_path = get_project_dir(slug) / "03_previz" / "shotlist.json"
    try:
        sl = json.loads(sl_path.read_text(encoding="utf-8")) if sl_path.is_file() else {}
    except (OSError, ValueError):
        sl = {}
    shots = sl.get("shots") if isinstance(sl, dict) else None
    ids = [s.get("id") for s in shots or [] if isinstance(s, dict) and s.get("id")]
    if shot_id:
        return 1 if shot_id in ids else 0
    return len(ids)


@router.post("/projects/{slug}/shoot/cloud")
async def shoot_cloud(slug: str, body: CloudShootRequest) -> dict[str, Any]:
    """Starts a cloud video shooting job via `sinema.py bulut cekim` (does not acquire local GPU lock)."""
    validate_slug(slug)
    if not get_cloud_api_key(body.provider):
        raise HTTPException(
            status_code=400,
            detail=f"{body.provider} için kayıtlı API anahtarı yok. Kurulum → Bulut API'ler bölümünden ekleyin.",
        )

    shot_clean: str | None = None
    if body.shot_id and body.shot_id.strip():
        shot_clean = body.shot_id.strip()
        if not PLAN_LIST_RE.fullmatch(shot_clean):
            raise HTTPException(status_code=400, detail=f"Gecersiz plan kimligi: {shot_clean!r}")

    argv = ["cekim", film_arg(slug), "--motor", body.provider]
    if shot_clean:
        argv.extend(["--shot", shot_clean])

    if body.dry_run:
        plan_sayisi = _cloud_plan_count(slug, shot_clean)
        ok = plan_sayisi > 0   # belirtec yalniz cekilecek plan varken verilir
        return {
            "dry_run": True,
            "ok": ok,
            "provider": body.provider,
            "shot_id": shot_clean,
            "plan_sayisi": plan_sayisi,
            "ucretli": True,
            "uyari": CLOUD_COST_WARNING,
            "hata": None if ok else "Çekilecek plan bulunamadı; shotlist'i denetleyin.",
            "confirm_token": dry_run_store.issue(["bulut", *argv]) if ok else None,
        }

    dry_run_store.verify(body.confirm_token, ["bulut", *argv])

    async def _on_done(_code: int) -> None:
        await runner.run_capture("durum", [film_arg(slug)], timeout=15.0)

    job = await runner.start_job(
        "bulut",
        argv,
        label=f"Bulut Cekim ({body.provider}): {slug}",
        slug=slug,
        is_gpu=False,
        on_finish=_on_done,
    )
    dry_run_store.consume(body.confirm_token)  # yalniz is baslayinca harcanir
    return {
        "ok": True,
        "provider": body.provider,
        "shot_id": shot_clean,
        "job_id": job.job_id,
        "stream_url": f"/api/jobs/{job.job_id}/stream",
    }

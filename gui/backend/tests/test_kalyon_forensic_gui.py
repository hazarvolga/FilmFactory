"""Regression tests for Hat C (Kalyon live forensic fixes) in GUI backend routes & guards."""
import asyncio
import json
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from gui.backend import guards
from gui.backend.app import app
from gui.backend.routes import intent as intent_route
from gui.backend.routes import queue as queue_route
from gui.backend.routes import storyboard as sb_route
from gui.backend.routes import system as system_route
from gui.backend.runner import JobRecord
from gui.backend.tests.film_root import ORDER_FILM, ROOT

client = TestClient(app)
BASE = f"/api/projects/{ORDER_FILM}"
FILM_DIR = ROOT / ORDER_FILM


def test_approve_all_intents_batch_approves_unapproved_complete_shots(monkeypatch):
    overview_before = {
        "zorunlu": True,
        "shots": [
            {"id": "sc01_sh01", "card": {"soz": "a"}, "question": "", "state": "onaysiz"},
            {"id": "sc01_sh02", "card": {"soz": "b"}, "question": "", "state": "ok"},
            {"id": "sc01_sh03", "card": {"soz": "c"}, "question": "Ne oluyor?", "state": "eksik"},
            {"id": "sc01_sh04", "card": {"soz": "d"}, "question": "", "state": "onaysiz"},
        ],
        "niyet_gate": None,
    }
    overview_after = {
        **overview_before,
        "shots": [{**s, "state": "ok" if s["id"] in ("sc01_sh01", "sc01_sh04") else s["state"]} for s in overview_before["shots"]],
    }
    calls = iter([overview_before, overview_after])
    monkeypatch.setattr(intent_route, "intent_overview", AsyncMock(side_effect=lambda _slug: next(calls)))
    mock_cap = AsyncMock(return_value=(0, "ok", ""))
    monkeypatch.setattr(intent_route.runner, "run_capture", mock_cap)

    r = client.post(f"{BASE}/approvals/niyet/all", json={"note": "Toplu onay"})
    assert r.status_code == 200
    body = r.json()
    assert body["approved"] == ["sc01_sh01", "sc01_sh04"]
    assert mock_cap.call_count == 2


def test_generate_keyframe_on_finish_persists_new_png_to_shotlist(monkeypatch):
    sl_path = FILM_DIR / "03_previz" / "shotlist.json"
    kf_dir = FILM_DIR / "03_previz" / "keyframes"
    kf_dir.mkdir(parents=True, exist_ok=True)
    orig_sl = sl_path.read_text(encoding="utf-8") if sl_path.exists() else None
    new_png = None

    try:
        sl = json.loads(orig_sl) if orig_sl else {"film": ORDER_FILM, "shots": []}
        sid = sl["shots"][0]["id"]
        sl["shots"][0].pop("keyframe", None)
        sl["shots"][0]["keyframe_kontrol"] = "gerekli"
        sl_path.write_text(json.dumps(sl), encoding="utf-8")

        monkeypatch.setattr(sb_route.runner, "run_capture", AsyncMock(return_value=(0, "dry ok", "")))
        r_dry = client.post(f"{BASE}/keyframes/generate", json={"shot_id": sid, "katman": "taslak", "dry_run": True})
        assert r_dry.status_code == 200
        token = r_dry.json()["confirm_token"]

        captured = {}

        async def fake_start_job(subcmd, argv, **kwargs):
            captured["on_finish"] = kwargs.get("on_finish")
            return JobRecord(job_id="kf_bind", subcommand=subcmd, command_label="kf", argv=argv, is_gpu=True, slug=ORDER_FILM)

        monkeypatch.setattr(sb_route.runner, "start_job", fake_start_job)
        r_run = client.post(
            f"{BASE}/keyframes/generate",
            json={"shot_id": sid, "katman": "taslak", "dry_run": False, "confirm_token": token},
        )
        assert r_run.status_code == 200
        assert callable(captured["on_finish"])

        new_png = kf_dir / f"{sid}__taslak__s999999.png"
        new_png.write_bytes(b"\x89PNG\r\n\x1a\n")
        asyncio.run(captured["on_finish"](0))

        sl_after = json.loads(sl_path.read_text(encoding="utf-8"))
        s_after = next(s for s in sl_after["shots"] if s["id"] == sid)
        assert s_after["keyframe"] == f"03_previz/keyframes/{new_png.name}"
        assert s_after["keyframe_kaynak"] == "yonetmen"
        assert "keyframe_kontrol" not in s_after
    finally:
        if new_png is not None:
            new_png.unlink(missing_ok=True)
        if orig_sl is None:
            sl_path.unlink(missing_ok=True)
        else:
            sl_path.write_text(orig_sl, encoding="utf-8")


def test_queue_start_unloads_mlx_and_preflight_respects_config_limit(monkeypatch):
    # 1) check_ram_preflight uses mlx_rss_limit_gb() instead of hardcoded 4.0
    monkeypatch.setattr(guards, "mlx_rss_limit_gb", lambda: 6.0)
    guards.check_ram_preflight({"ram": {"available_gb": 28.0, "mlx_serve_rss_gb": 5.5}})
    with pytest.raises(HTTPException) as exc:
        guards.check_ram_preflight({"ram": {"available_gb": 28.0, "mlx_serve_rss_gb": 6.5}})
    assert exc.value.status_code == 412

    # 2) POST /api/queue/start calls unload_mlx_and_wait() before check_ram_preflight
    unload_calls = []
    monkeypatch.setattr(queue_route, "unload_mlx_and_wait", lambda: unload_calls.append(1) or {"unloaded": ["m1"], "count": 1})
    monkeypatch.setattr(queue_route, "collect_telemetry", AsyncMock(return_value={"ram": {"available_gb": 30.0, "mlx_serve_rss_gb": 1.0}}))
    monkeypatch.setattr(queue_route.runner, "run_capture", AsyncMock(return_value=(0, "dry ok", "")))
    fake_job = JobRecord(job_id="q1", subcommand="kuyruk", command_label="q", argv=["kuyruk"], is_gpu=True)

    async def _fake_start(*_args, pre_start=None, **_kwargs):
        if pre_start is not None:
            await pre_start()
        return fake_job

    monkeypatch.setattr(queue_route.runner, "start_job", AsyncMock(side_effect=_fake_start))

    r_dry = client.post("/api/queue/start", json={"dry_run": True})
    assert r_dry.status_code == 200
    token = r_dry.json()["confirm_token"]

    r_start = client.post("/api/queue/start", json={"dry_run": False, "confirm_token": token})
    assert r_start.status_code == 200
    assert unload_calls == [1]

    # 3) POST /api/system/mlx/unload returns refreshed telemetry
    monkeypatch.setattr(system_route, "unload_mlx_and_wait", lambda: {"unloaded": ["gemma"], "count": 1})
    monkeypatch.setattr(system_route, "collect_telemetry", AsyncMock(return_value={"ram": {"h3_preflight_ok": True}}))
    r_unload = client.post("/api/system/mlx/unload")
    assert r_unload.status_code == 200
    assert r_unload.json()["count"] == 1
    assert r_unload.json()["telemetry"]["ram"]["h3_preflight_ok"] is True

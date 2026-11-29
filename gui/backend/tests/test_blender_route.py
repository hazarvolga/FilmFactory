"""Unit tests for headless Blender shooting routes (mounted standalone without app.py)."""

from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from gui.backend.routes import blender as blender_route
from gui.backend.tests.film_root import NEW_FILM

_test_app = FastAPI()
_test_app.include_router(blender_route.router, prefix="/api")
client = TestClient(_test_app)

_FAKE_TELEMETRY = {
    "ram": {"available_gb": 36.0, "mlx_serve_rss_gb": 0.0, "total_gb": 48.0},
    "gpu": {"busy": False, "active_job_id": None},
}


def _patch_telemetry(monkeypatch):
    monkeypatch.setattr(blender_route, "collect_telemetry", AsyncMock(return_value=_FAKE_TELEMETRY))


def test_blender_status_available(monkeypatch):
    payload = {
        "ok": True,
        "blender_path": "/Applications/Blender.app/Contents/MacOS/Blender",
        "surum": "Blender 4.3.2",
        "surumler": ["/Applications/Blender.app/Contents/MacOS/Blender"],
        "render_script": "/tmp/_blender_render.py",
        "render_script_mevcut": True,
    }
    mock_cap = AsyncMock(return_value=(0, json.dumps(payload), ""))
    monkeypatch.setattr(blender_route.runner, "run_capture", mock_cap)

    resp = client.get(f"/api/projects/{NEW_FILM}/blender/status")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["ok"] is True
    assert data["available"] is True
    assert data["version"] == "Blender 4.3.2"
    assert data["engines"] == ["eevee", "cycles"]
    assert data["codecs"] == ["h264", "hevc10", "prores"]
    assert mock_cap.call_args.args[:2] == ("blender", ["durum", "--json"])


def test_blender_status_unavailable_and_invalid_slug(monkeypatch):
    mock_cap = AsyncMock(return_value=(1, "", "HATA: Blender bulunamadi"))
    monkeypatch.setattr(blender_route.runner, "run_capture", mock_cap)

    resp = client.get(f"/api/projects/{NEW_FILM}/blender/status")
    assert resp.status_code == 200
    data = resp.json()
    assert data["ok"] is False
    assert data["available"] is False
    assert "Blender" in data["stderr"]

    bad = client.get("/api/projects/INVALID_SLUG!/blender/status")
    assert bad.status_code == 400


def test_blender_dry_run_issues_token_and_parses_estimate(monkeypatch):
    _patch_telemetry(monkeypatch)
    stderr_msg = (
        "HATA: Agir GPU isi: onay gerekli. Tahmini sure ~3 dk "
        "(96 kare, cycles, 1920x1080). Onaylarsaniz --onay ile tekrar calistirin.\n"
    )
    mock_cap = AsyncMock(return_value=(1, "", stderr_msg))
    monkeypatch.setattr(blender_route.runner, "run_capture", mock_cap)

    resp = client.post(
        f"/api/projects/{NEW_FILM}/shoot/blender/dry-run",
        json={"plan": "sc01_sh01", "motor": "cycles", "codec": "hevc10", "kare": 96},
    )
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["ok"] is True
    assert data["plan"] == "sc01_sh01"
    assert data["motor"] == "cycles"
    assert data["codec"] == "hevc10"
    assert data["kare"] == 96
    assert data["resolution"] == "1920x1080"
    assert data["estimated_minutes"] == 3.0
    assert isinstance(data["confirm_token"], str) and len(data["confirm_token"]) >= 16

    subcmd, argv = mock_cap.call_args.args[:2]
    assert subcmd == "blender"
    assert argv[0] == "cekim"
    assert "--onay" not in argv
    assert "--shot" in argv and argv[argv.index("--shot") + 1] == "sc01_sh01"
    assert "--motor" in argv and argv[argv.index("--motor") + 1] == "cycles"
    assert "--codec" in argv and argv[argv.index("--codec") + 1] == "hevc10"
    assert "--kare" in argv and argv[argv.index("--kare") + 1] == "96"


def test_blender_dry_run_error_does_not_issue_token(monkeypatch):
    _patch_telemetry(monkeypatch)
    mock_cap = AsyncMock(return_value=(1, "", "HATA: Plan bulunamadi: sc99_sh99\n"))
    monkeypatch.setattr(blender_route.runner, "run_capture", mock_cap)

    resp = client.post(
        f"/api/projects/{NEW_FILM}/shoot/blender/dry-run",
        json={"plan": "sc99_sh99", "motor": "eevee", "codec": "h264"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["ok"] is False
    assert data["confirm_token"] is None


def test_blender_start_verifies_token_unloads_mlx_checks_ram_and_starts_gpu_job(monkeypatch):
    _patch_telemetry(monkeypatch)
    stderr_msg = (
        "HATA: Agir GPU isi: onay gerekli. Tahmini sure ~2 dk "
        "(48 kare, eevee, 1920x1080). Onaylarsaniz --onay ile tekrar calistirin.\n"
    )
    monkeypatch.setattr(blender_route.runner, "run_capture", AsyncMock(return_value=(1, "", stderr_msg)))

    # 1) Missing token is rejected with 428
    missing = client.post(
        f"/api/projects/{NEW_FILM}/shoot/blender/start",
        json={"plan": "sc01_sh01", "motor": "eevee", "codec": "h264", "kare": 48},
    )
    assert missing.status_code == 428

    # 2) Dry-run issues token
    dry = client.post(
        f"/api/projects/{NEW_FILM}/shoot/blender/dry-run",
        json={"plan": "sc01_sh01", "motor": "eevee", "codec": "h264", "kare": 48},
    )
    token = dry.json()["confirm_token"]
    assert token

    # 3) Mismatched motor rejects token (and leaves it unconsumed for mismatch check)
    mismatch = client.post(
        f"/api/projects/{NEW_FILM}/shoot/blender/start",
        json={"plan": "sc01_sh01", "motor": "cycles", "codec": "h264", "kare": 48, "confirm_token": token},
    )
    assert mismatch.status_code == 428

    # 4) Matching start runs unload_mlx_and_wait, check_ram_preflight, and runner.start_job(..., is_gpu=True)
    calls: list[str] = []

    def _fake_unload():
        calls.append("unload_mlx")
        return {"unloaded": ["qwen"], "count": 1}

    def _fake_ram(telemetry):
        calls.append("check_ram")
        assert telemetry is _FAKE_TELEMETRY

    async def _fake_start(*_args, pre_start=None, **_kwargs):
        if pre_start is not None:
            await pre_start()
        return SimpleNamespace(job_id="bld123456789")

    mock_start = AsyncMock(side_effect=_fake_start)
    monkeypatch.setattr(blender_route, "unload_mlx_and_wait", _fake_unload)
    monkeypatch.setattr(blender_route, "check_ram_preflight", _fake_ram)
    monkeypatch.setattr(blender_route.runner, "start_job", mock_start)

    started = client.post(
        f"/api/projects/{NEW_FILM}/shoot/blender/start",
        json={"plan": "sc01_sh01", "motor": "eevee", "codec": "h264", "kare": 48, "confirm_token": token},
    )
    assert started.status_code == 200, started.text
    assert started.json() == {"ok": True, "job_id": "bld123456789", "stream_url": "/api/jobs/bld123456789/stream"}
    assert calls == ["unload_mlx", "check_ram"]

    subcmd, argv = mock_start.call_args.args[:2]
    assert subcmd == "blender"
    assert argv[0] == "cekim"
    assert "--onay" in argv
    assert mock_start.call_args.kwargs["is_gpu"] is True
    assert mock_start.call_args.kwargs["slug"] == NEW_FILM

    # 5) Replaying consumed token fails with 428
    replay = client.post(
        f"/api/projects/{NEW_FILM}/shoot/blender/start",
        json={"plan": "sc01_sh01", "motor": "eevee", "codec": "h264", "kare": 48, "confirm_token": token},
    )
    assert replay.status_code == 428


def test_blender_start_blocks_when_ram_preflight_fails(monkeypatch):
    _patch_telemetry(monkeypatch)
    monkeypatch.setattr(
        blender_route.runner,
        "run_capture",
        AsyncMock(return_value=(1, "", "HATA: Agir GPU isi: onay gerekli. Tahmini sure ~1 dk (24 kare, eevee, 1920x1080).")),
    )
    dry = client.post(
        f"/api/projects/{NEW_FILM}/shoot/blender/dry-run",
        json={"plan": "sc01_sh01", "motor": "eevee", "codec": "h264"},
    )
    token = dry.json()["confirm_token"]

    monkeypatch.setattr(blender_route, "unload_mlx_and_wait", lambda: {"unloaded": [], "count": 0})

    def _fail_ram(_telemetry):
        raise HTTPException(status_code=412, detail="48 GB Bellek On Kontrolu basarisiz")

    started_jobs: list[str] = []

    async def _fake_start(*_args, pre_start=None, **_kwargs):
        if pre_start is not None:
            await pre_start()
        started_jobs.append("started")
        return SimpleNamespace(job_id="bld-should-not-run")

    mock_start = AsyncMock(side_effect=_fake_start)
    monkeypatch.setattr(blender_route, "check_ram_preflight", _fail_ram)
    monkeypatch.setattr(blender_route.runner, "start_job", mock_start)

    resp = client.post(
        f"/api/projects/{NEW_FILM}/shoot/blender/start",
        json={"plan": "sc01_sh01", "motor": "eevee", "codec": "h264", "confirm_token": token},
    )
    assert resp.status_code == 412
    assert started_jobs == []


def test_blender_rejects_invalid_shot_id_motor_codec_and_kare():
    for bad_plan in ("../etc/passwd", "sc01;rm -rf /", "sc01 sh01", "-bad"):
        r = client.post(
            f"/api/projects/{NEW_FILM}/shoot/blender/dry-run",
            json={"plan": bad_plan, "motor": "eevee", "codec": "h264"},
        )
        assert r.status_code == 400, f"Expected 400 for {bad_plan!r}, got {r.status_code}"

    r_motor = client.post(
        f"/api/projects/{NEW_FILM}/shoot/blender/dry-run",
        json={"plan": "sc01_sh01", "motor": "workbench", "codec": "h264"},
    )
    assert r_motor.status_code == 400

    r_codec = client.post(
        f"/api/projects/{NEW_FILM}/shoot/blender/dry-run",
        json={"plan": "sc01_sh01", "motor": "eevee", "codec": "avi"},
    )
    assert r_codec.status_code == 400

    for bad_kare in (0, -10):
        r_kare = client.post(
            f"/api/projects/{NEW_FILM}/shoot/blender/dry-run",
            json={"plan": "sc01_sh01", "motor": "eevee", "codec": "h264", "kare": bad_kare},
        )
        assert r_kare.status_code == 422

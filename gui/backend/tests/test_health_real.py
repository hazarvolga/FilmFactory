"""Tests verifying GET /api/health reports real doctor and ffmpeg state."""

from __future__ import annotations

import json
from types import SimpleNamespace

from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.routes import system as system_route

client = TestClient(app)


def _mock_doctor(monkeypatch, code: int, out: str = "[]", err: str = "") -> None:
    async def _fake_run_capture(subcommand: str, args: list[str], timeout: float = 10.0):
        assert subcommand == "doctor"
        assert args == ["--json"]
        return code, out, err

    monkeypatch.setattr(system_route.runner, "run_capture", _fake_run_capture)


def test_health_ok_when_doctor_and_ffmpeg_healthy(monkeypatch) -> None:
    doctor_payload = json.dumps([
        {"seviye": "ZORUNLU", "ad": "python >= 3.10", "ok": True, "detay": "3.12.16"},
        {"seviye": "ZORUNLU", "ad": "ffmpeg", "ok": True, "detay": "/usr/bin/ffmpeg"},
    ])
    _mock_doctor(monkeypatch, 0, doctor_payload)
    monkeypatch.setattr(system_route, "_find_ffmpeg_binary", lambda: "/usr/bin/ffmpeg")
    monkeypatch.setattr(
        system_route.subprocess,
        "run",
        lambda *_a, **_k: SimpleNamespace(
            returncode=0,
            stdout="ffmpeg version 7.1.1 Copyright (c) 2000-2025 the FFmpeg developers\n",
            stderr="",
        ),
    )

    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert data["doctor_ok"] is True
    assert data["doctor_exit_code"] == 0
    assert data["ffmpeg_ok"] is True
    assert data["ffmpeg"] == "7.1.1"
    assert data["issues"] == []
    assert "sinema_version" in data
    assert "python" in data
    assert "sinema_py" in data
    assert "film_root" in data
    assert "workspace" in data


def test_health_not_ok_when_doctor_exits_nonzero_with_structured_output(monkeypatch) -> None:
    doctor_payload = json.dumps([
        {"seviye": "ZORUNLU", "ad": "metin katmani", "ok": False, "detay": "eksik"},
    ])
    _mock_doctor(monkeypatch, 1, doctor_payload, "")
    monkeypatch.setattr(system_route, "_find_ffmpeg_binary", lambda: "/usr/bin/ffmpeg")
    monkeypatch.setattr(
        system_route.subprocess,
        "run",
        lambda *_a, **_k: SimpleNamespace(
            returncode=0,
            stdout="ffmpeg version 7.1.1 Copyright (c) FFmpeg\n",
            stderr="",
        ),
    )

    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] in ("degraded", "error")
    assert data["status"] != "ok"
    assert resp.status_code == (503 if data["status"] == "error" else 200)
    assert data["doctor_ok"] is False
    assert data["doctor_exit_code"] == 1
    assert data["issues"]


def test_health_error_when_doctor_crashes_without_json(monkeypatch) -> None:
    _mock_doctor(monkeypatch, 2, "", "Traceback: broken environment")
    monkeypatch.setattr(system_route, "_find_ffmpeg_binary", lambda: "/usr/bin/ffmpeg")
    monkeypatch.setattr(
        system_route.subprocess,
        "run",
        lambda *_a, **_k: SimpleNamespace(
            returncode=0,
            stdout="ffmpeg version 7.1.1 Copyright (c) FFmpeg\n",
            stderr="",
        ),
    )

    resp = client.get("/api/health")
    assert resp.status_code == 503
    data = resp.json()
    assert data["status"] == "error"
    assert data["doctor_ok"] is False
    assert data["doctor_exit_code"] == 2
    assert any("doctor failed" in issue for issue in data["issues"])


def test_health_ffmpeg_missing_never_returns_fake_version(monkeypatch) -> None:
    _mock_doctor(monkeypatch, 0, "[]")
    monkeypatch.setattr(system_route, "_find_ffmpeg_binary", lambda: None)

    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["ffmpeg"] != "9.0.2"
    assert data["ffmpeg"] is None
    assert data["ffmpeg_ok"] is False
    assert data["status"] == "degraded"
    assert "ffmpeg unavailable" in data["issues"]


def test_health_ffmpeg_subprocess_error_never_returns_fake_version(monkeypatch) -> None:
    _mock_doctor(monkeypatch, 1, "[]", "ffmpeg missing")
    monkeypatch.setattr(system_route, "_find_ffmpeg_binary", lambda: "/nonexistent/ffmpeg")

    def _raise_missing(*_a, **_k):
        raise FileNotFoundError("No such file or directory: '/nonexistent/ffmpeg'")

    monkeypatch.setattr(system_route.subprocess, "run", _raise_missing)

    resp = client.get("/api/health")
    assert resp.status_code == 503
    data = resp.json()
    assert data["ffmpeg"] != "9.0.2"
    assert data["ffmpeg"] is None
    assert data["ffmpeg_ok"] is False
    assert data["status"] == "error"


def test_health_degraded_when_required_doctor_check_fails_even_if_exit_zero(monkeypatch) -> None:
    doctor_payload = json.dumps([
        {"seviye": "ZORUNLU", "ad": "ffprobe", "ok": False, "detay": "yok"},
    ])
    _mock_doctor(monkeypatch, 0, doctor_payload)
    monkeypatch.setattr(system_route, "_find_ffmpeg_binary", lambda: "/usr/bin/ffmpeg")
    monkeypatch.setattr(
        system_route.subprocess,
        "run",
        lambda *_a, **_k: SimpleNamespace(
            returncode=0,
            stdout="ffmpeg version 8.0 Copyright (c) FFmpeg\n",
            stderr="",
        ),
    )

    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "degraded"
    assert data["doctor_ok"] is False
    assert any("ffprobe" in issue for issue in data["issues"])

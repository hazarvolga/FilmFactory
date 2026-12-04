from __future__ import annotations

import json
import types
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from gui.backend import guards
from gui.backend.app import app
from gui.backend.routes import master as master_routes
from gui.backend.routes import shoot as shoot_routes
from gui.backend.routes import system as sys_routes


@dataclass
class _FakeJob:
    job_id: str = "job-cloud-1"


def test_cloud_api_test_delegates_to_bulut_motor(tmp_path, monkeypatch):
    monkeypatch.setattr(sys_routes, "_USER_CFG_DIR", tmp_path)
    monkeypatch.setattr(sys_routes, "_CLOUD_APIS_PATH", tmp_path / "cloud_apis.json")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    calls: list[str] = []
    fake_mod = types.SimpleNamespace(
        test_baglanti=lambda provider: (calls.append(provider) or {"ok": True, "message": f"{provider} HTTP 200 OK"})
    )
    monkeypatch.setattr(sys_routes, "_import_bulut_motor", lambda: fake_mod)

    client = TestClient(app)

    # All 7 providers present (including higgsfield)
    r_list = client.get("/api/system/cloud-apis")
    assert r_list.status_code == 200
    ids = {p["id"] for p in r_list.json()["providers"]}
    assert {"minimax_h3", "google_ai", "colab_a100", "meshy_3d", "elevenlabs", "fal_ai", "higgsfield"} <= ids

    # Missing key -> ok: False without calling bulut_motor
    r_missing = client.post("/api/system/cloud-apis/google_ai/test")
    assert r_missing.status_code == 200
    assert r_missing.json()["ok"] is False
    assert r_missing.json()["provider"] == "google_ai"
    assert calls == []

    # Save key -> delegates to bulut_motor.test_baglanti
    secret = "AIzaSyTestCloudKey_123456"
    assert client.put("/api/system/cloud-apis/google_ai", json={"api_key": secret}).status_code == 200
    r_ok = client.post("/api/system/cloud-apis/google_ai/test")
    assert r_ok.status_code == 200
    data = r_ok.json()
    assert data == {"ok": True, "provider": "google_ai", "message": "google_ai HTTP 200 OK"}
    assert calls == ["google_ai"]
    assert secret not in r_ok.text

    # Unknown provider -> 404
    assert client.post("/api/system/cloud-apis/bilinmeyen/test").status_code == 404


def test_shoot_cloud_requires_key_and_starts_non_gpu_job(tmp_path, monkeypatch):
    monkeypatch.setattr(sys_routes, "_USER_CFG_DIR", tmp_path)
    monkeypatch.setattr(sys_routes, "_CLOUD_APIS_PATH", tmp_path / "cloud_apis.json")
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("HIGGSFIELD_API_KEY", raising=False)
    filmler = tmp_path / "Filmler"
    (filmler / "demo-film" / "03_previz").mkdir(parents=True)
    # Paket1 fix 4: bulut onizlemesi yalniz shotlist'te olan plana belirtec verir
    (filmler / "demo-film" / "03_previz" / "shotlist.json").write_text(
        json.dumps({"shots": [{"id": "sc01_sh02"}]}), encoding="utf-8"
    )
    monkeypatch.setattr(guards, "FILMLER_DIR", filmler)

    captured: list[dict[str, Any]] = []

    async def _fake_start_job(subcmd: str, argv: list[str], **kwargs: Any) -> _FakeJob:
        captured.append({"subcmd": subcmd, "argv": argv, **kwargs})
        return _FakeJob()

    monkeypatch.setattr(shoot_routes.runner, "start_job", _fake_start_job)

    client = TestClient(app)

    # Without API key -> 400
    r_no_key = client.post("/api/projects/demo-film/shoot/cloud", json={"provider": "google_ai"})
    assert r_no_key.status_code == 400
    assert captured == []

    # Invalid provider -> 422
    r_bad_prov = client.post("/api/projects/demo-film/shoot/cloud", json={"provider": "unknown"})
    assert r_bad_prov.status_code == 422

    # Save key and launch with shot_id
    assert client.put("/api/system/cloud-apis/google_ai", json={"api_key": "AIzaSyTestCloudKey_999999"}).status_code == 200
    # Paket1 G3: ucretli is once dry-run belirteci alir
    token = client.post(
        "/api/projects/demo-film/shoot/cloud",
        json={"provider": "google_ai", "shot_id": "sc01_sh02", "dry_run": True},
    ).json()["confirm_token"]
    assert captured == []
    r_ok = client.post(
        "/api/projects/demo-film/shoot/cloud",
        json={"provider": "google_ai", "shot_id": "sc01_sh02", "dry_run": False, "confirm_token": token},
    )
    assert r_ok.status_code == 200
    body = r_ok.json()
    assert body["ok"] is True
    assert body["provider"] == "google_ai"
    assert body["shot_id"] == "sc01_sh02"
    assert body["job_id"] == "job-cloud-1"
    assert body["stream_url"] == "/api/jobs/job-cloud-1/stream"

    assert len(captured) == 1
    call = captured[0]
    assert call["subcmd"] == "bulut"
    assert call["is_gpu"] is False
    assert call["slug"] == "demo-film"
    assert "--motor" in call["argv"] and "google_ai" in call["argv"]
    assert "--shot" in call["argv"] and "sc01_sh02" in call["argv"]

    # Invalid shot_id -> 400
    r_bad_shot = client.post(
        "/api/projects/demo-film/shoot/cloud",
        json={"provider": "google_ai", "shot_id": "../bad shot"},
    )
    assert r_bad_shot.status_code == 400


def test_master_colab_notebook_and_reveal(tmp_path, monkeypatch):
    monkeypatch.setattr(master_routes, "FILMFACTORY_ROOT", tmp_path)
    client = TestClient(app)

    # Missing notebook -> exists: False, reveal -> 404
    r_missing = client.get("/api/projects/demo-film/master/colab-notebook")
    assert r_missing.status_code == 200
    assert r_missing.json()["exists"] is False
    assert r_missing.json()["colab_url"] == "https://colab.research.google.com/"
    assert client.post("/api/projects/demo-film/master/colab-reveal").status_code == 404

    # Create notebook -> exists: True, reveal runs `open -R`
    nb = tmp_path / "colab" / "seedvr2_4k_upscale.ipynb"
    nb.parent.mkdir(parents=True, exist_ok=True)
    nb.write_text('{"cells": [], "metadata": {}, "nbformat": 4, "nbformat_minor": 5}\n', encoding="utf-8")

    r_exists = client.get("/api/projects/demo-film/master/colab-notebook")
    assert r_exists.status_code == 200
    assert r_exists.json()["exists"] is True
    assert Path(r_exists.json()["path"]) == nb

    opened: list[list[str]] = []

    def _fake_run(cmd: list[str], **_kwargs: Any):
        opened.append(cmd)
        return types.SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(master_routes.subprocess, "run", _fake_run)
    r_rev = client.post("/api/projects/demo-film/master/colab-reveal")
    assert r_rev.status_code == 200
    assert r_rev.json()["ok"] is True
    assert opened == [["open", "-R", str(nb)]]

"""Paket3 G1: muzik uretim dry-run belirteci yalniz komut basarili ve tema kapisi acikken verilir."""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.routes import music
from gui.backend.tests.film_root import NEW_FILM

client = TestClient(app)
URL = f"/api/projects/{NEW_FILM}/music/cues/1M1/generate"
GOVDE = {"mod": "metin", "aday": 1, "dry_run": True}


@pytest.fixture(autouse=True)
def sahte_runner(monkeypatch):
    """Gercek besteci ya da ACE-Step isi asla calismaz."""
    monkeypatch.setattr(music, "is_fsq_available", lambda: True)
    monkeypatch.setattr(music, "_theme_gate_error", AsyncMock(return_value=""))
    monkeypatch.setattr(music.runner, "run_capture", AsyncMock(return_value=(0, "DRY-RUN", "")))
    start = AsyncMock(return_value=SimpleNamespace(job_id="j-gen"))
    monkeypatch.setattr(music.runner, "start_job", start)
    return start


def test_dry_run_temizse_belirtec_dolu(sahte_runner):
    data = client.post(URL, json=GOVDE).json()
    assert data["ok"] is True and data["confirm_token"]
    sahte_runner.assert_not_called()


def test_dry_run_komutu_basarisizsa_belirtec_yok(monkeypatch, sahte_runner):
    monkeypatch.setattr(music.runner, "run_capture", AsyncMock(return_value=(1, "", "cue yok")))
    data = client.post(URL, json=GOVDE).json()
    assert data["ok"] is False and data["confirm_token"] is None
    assert client.post(URL, json={**GOVDE, "dry_run": False}).status_code == 428
    sahte_runner.assert_not_called()


def test_tema_kapisi_kapaliysa_belirtec_yok(monkeypatch, sahte_runner):
    monkeypatch.setattr(music, "_theme_gate_error", AsyncMock(return_value="tema A onaysiz"))
    data = client.post(URL, json=GOVDE).json()
    assert data["gate_error"] and data["confirm_token"] is None
    sahte_runner.assert_not_called()

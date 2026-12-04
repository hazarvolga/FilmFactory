"""Paket1 G2: ACE-Step repaint yalniz dry-run belirteci ve ikinci istekle baslar (generate deseni)."""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.routes import music
from gui.backend.tests.film_root import NEW_FILM

client = TestClient(app)
URL = f"/api/projects/{NEW_FILM}/music/cues/1M1/repaint"
GOVDE = {"dosya": "06_ses/muzik/cues/1M1/aday_s403.wav", "bas": 10.0, "son": 15.0}


@pytest.fixture(autouse=True)
def sahte_runner(monkeypatch):
    """Gercek besteci ya da ACE-Step isi asla calismaz; fsq var sayilir."""
    monkeypatch.setattr(music, "is_fsq_available", lambda: True)
    monkeypatch.setattr(music.runner, "run_capture", AsyncMock(return_value=(0, "DRY-RUN repaint", "")))
    start = AsyncMock(return_value=SimpleNamespace(job_id="j-rep"))
    monkeypatch.setattr(music.runner, "start_job", start)
    return start


def test_belirtecsiz_repaint_baslamaz(sahte_runner):
    r = client.post(URL, json={**GOVDE, "dry_run": False})
    assert r.status_code == 428
    sahte_runner.assert_not_called()


def test_varsayilan_istek_yalniz_onizlemedir(sahte_runner):
    r = client.post(URL, json=GOVDE)
    assert r.status_code == 200 and r.json()["dry_run"] is True
    sahte_runner.assert_not_called()


def test_dry_run_belirtec_ve_tahmin_doner(sahte_runner):
    data = client.post(URL, json={**GOVDE, "dry_run": True}).json()
    assert data["confirm_token"] and data["tahmin"]
    sahte_runner.assert_not_called()


def test_belirtecle_is_baslar_ve_belirtec_harcanir(sahte_runner):
    token = client.post(URL, json={**GOVDE, "dry_run": True}).json()["confirm_token"]
    r = client.post(URL, json={**GOVDE, "dry_run": False, "confirm_token": token})
    assert r.status_code == 200 and r.json()["job_id"] == "j-rep"
    assert sahte_runner.call_args.args[0] == "besteci" and sahte_runner.call_args.args[1][0] == "duzelt"
    assert client.post(URL, json={**GOVDE, "dry_run": False, "confirm_token": token}).status_code == 428
    assert sahte_runner.call_count == 1


def test_baska_araligin_belirteci_gecmez(sahte_runner):
    token = client.post(URL, json={**GOVDE, "dry_run": True}).json()["confirm_token"]
    r = client.post(URL, json={**GOVDE, "son": 18.0, "dry_run": False, "confirm_token": token})
    assert r.status_code == 428
    sahte_runner.assert_not_called()


# --- Paket1 fix 4: dry-run basarisizsa belirtec verilmez ------------------------

def test_dry_run_basarisizsa_belirtec_yok(monkeypatch, sahte_runner):
    monkeypatch.setattr(music.runner, "run_capture", AsyncMock(return_value=(1, "", "cue yok")))
    data = client.post(URL, json={**GOVDE, "dry_run": True}).json()
    assert data["ok"] is False and data["confirm_token"] is None
    assert client.post(URL, json={**GOVDE, "dry_run": False}).status_code == 428
    sahte_runner.assert_not_called()

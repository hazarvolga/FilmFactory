"""Paket1 G3: bulut cekimi ucretli; yalniz dry-run belirteci ve maliyet uyarisi gorulduktan sonra ikinci istekle baslar."""
from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from gui.backend import guards
from gui.backend.app import app
from gui.backend.routes import shoot

client = TestClient(app)
URL = "/api/projects/bulut-film/shoot/cloud"
GOVDE = {"provider": "google_ai", "shot_id": "sc01_sh02"}


@pytest.fixture(autouse=True)
def sahte_ortam(tmp_path, monkeypatch):
    """Anahtar sahte, film gecici; bulut isi ya da sinema.py asla calismaz."""
    film = tmp_path / "Filmler" / "bulut-film"
    (film / "03_previz").mkdir(parents=True)
    (film / "03_previz" / "shotlist.json").write_text(
        json.dumps({"shots": [{"id": "sc01_sh01"}, {"id": "sc01_sh02"}, {"id": "sc01_sh03"}]}), encoding="utf-8"
    )
    monkeypatch.setattr(guards, "FILMLER_DIR", tmp_path / "Filmler")
    monkeypatch.setattr(shoot, "get_cloud_api_key", lambda _p: "sahte-anahtar")
    capture = AsyncMock(side_effect=AssertionError("bulut dry-run dis komut calistirmamali"))
    monkeypatch.setattr(shoot.runner, "run_capture", capture)
    start = AsyncMock(return_value=SimpleNamespace(job_id="j-bulut"))
    monkeypatch.setattr(shoot.runner, "start_job", start)
    return start


def test_belirtecsiz_bulut_cekimi_baslamaz(sahte_ortam):
    r = client.post(URL, json={**GOVDE, "dry_run": False})
    assert r.status_code == 428
    sahte_ortam.assert_not_called()


def test_varsayilan_istek_yalniz_onizlemedir(sahte_ortam):
    r = client.post(URL, json=GOVDE)
    assert r.status_code == 200 and r.json()["dry_run"] is True
    sahte_ortam.assert_not_called()


def test_dry_run_maliyet_uyarisi_ve_plan_sayisi(sahte_ortam):
    data = client.post(URL, json={**GOVDE, "dry_run": True}).json()
    assert data["confirm_token"] and data["provider"] == "google_ai" and data["shot_id"] == "sc01_sh02"
    assert data["plan_sayisi"] == 1 and data["ucretli"] is True
    assert "ücretlendirilir" in data["uyari"]
    toplu = client.post(URL, json={"provider": "google_ai", "dry_run": True}).json()
    assert toplu["plan_sayisi"] == 3 and toplu["shot_id"] is None
    sahte_ortam.assert_not_called()


def test_belirtecle_is_baslar_ve_belirtec_harcanir(sahte_ortam):
    token = client.post(URL, json={**GOVDE, "dry_run": True}).json()["confirm_token"]
    r = client.post(URL, json={**GOVDE, "dry_run": False, "confirm_token": token})
    assert r.status_code == 200 and r.json()["job_id"] == "j-bulut"
    assert sahte_ortam.call_args.args[0] == "bulut" and sahte_ortam.call_args.kwargs["is_gpu"] is False
    assert client.post(URL, json={**GOVDE, "dry_run": False, "confirm_token": token}).status_code == 428
    assert sahte_ortam.call_count == 1


def test_baska_saglayicinin_belirteci_gecmez(sahte_ortam):
    token = client.post(URL, json={**GOVDE, "dry_run": True}).json()["confirm_token"]
    r = client.post(URL, json={**GOVDE, "provider": "fal_ai", "dry_run": False, "confirm_token": token})
    assert r.status_code == 428
    sahte_ortam.assert_not_called()


# --- Paket1 fix 4: cekilecek plan yoksa belirtec verilmez -----------------------

def test_olmayan_plan_icin_belirtec_yok(sahte_ortam):
    data = client.post(URL, json={"provider": "google_ai", "shot_id": "sc09_sh09", "dry_run": True}).json()
    assert data["ok"] is False and data["plan_sayisi"] == 0
    assert data["confirm_token"] is None
    sahte_ortam.assert_not_called()


def test_shotlist_bossa_toplu_belirtec_yok(sahte_ortam, tmp_path):
    (tmp_path / "Filmler" / "bulut-film" / "03_previz" / "shotlist.json").write_text('{"shots": []}', encoding="utf-8")
    data = client.post(URL, json={"provider": "google_ai", "dry_run": True}).json()
    assert data["ok"] is False and data["plan_sayisi"] == 0 and data["confirm_token"] is None
    sahte_ortam.assert_not_called()

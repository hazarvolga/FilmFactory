"""Paket1 G1: `kod/render` yalniz dry-run belirteci ve ikinci istekle baslar (CPU sablonu dahil, tek kural)."""
from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.routes import shoot
from gui.backend.tests.film_root import ORDER_FILM

client = TestClient(app)
URL = f"/api/projects/{ORDER_FILM}/kod/render"
GOVDE = {"plan": "sc01_sh01", "sablon": "pafta"}


@pytest.fixture(autouse=True)
def sahte_runner(monkeypatch):
    """Gercek sinema.py ya da arka plan isi asla calismaz."""
    capture = AsyncMock(return_value=(0, json.dumps({"durum": "dry-run", "planlar": []}), ""))
    start = AsyncMock(return_value=SimpleNamespace(job_id="j-kod"))
    monkeypatch.setattr(shoot.runner, "run_capture", capture)
    monkeypatch.setattr(shoot.runner, "start_job", start)
    return start


def _belirtec(govde=GOVDE) -> str:
    r = client.post(URL, json={**govde, "dry_run": True})
    assert r.status_code == 200, r.text
    return r.json()["confirm_token"]


def test_belirtecsiz_gercek_render_baslamaz(sahte_runner):
    r = client.post(URL, json={**GOVDE, "dry_run": False})
    assert r.status_code == 428
    sahte_runner.assert_not_called()


def test_dry_run_belirtec_doner_is_baslatmaz(sahte_runner):
    r = client.post(URL, json={**GOVDE, "dry_run": True})
    assert r.status_code == 200
    assert r.json()["confirm_token"]
    sahte_runner.assert_not_called()


def test_belirtecle_is_baslar_ve_belirtec_harcanir(sahte_runner):
    token = _belirtec()
    r = client.post(URL, json={**GOVDE, "confirm_token": token})
    assert r.status_code == 200 and r.json()["job_id"] == "j-kod"
    assert sahte_runner.call_count == 1 and sahte_runner.call_args.args[0] == "kod"
    assert client.post(URL, json={**GOVDE, "confirm_token": token}).status_code == 428
    assert sahte_runner.call_count == 1


def test_baska_planin_belirteci_gecmez(sahte_runner):
    token = _belirtec()
    r = client.post(URL, json={"plan": "sc01_sh02", "sablon": "pafta", "confirm_token": token})
    assert r.status_code == 428
    sahte_runner.assert_not_called()


# --- Paket1 fix 4: dry-run basarisizsa belirtec verilmez ------------------------

def test_dry_run_basarisizsa_belirtec_yok(monkeypatch, sahte_runner):
    monkeypatch.setattr(shoot.runner, "run_capture", AsyncMock(return_value=(2, "", "sablon hatasi")))
    data = client.post(URL, json={**GOVDE, "dry_run": True}).json()
    assert data["ok"] is False and data["exit_code"] == 2
    assert data["confirm_token"] is None
    assert client.post(URL, json={**GOVDE, "confirm_token": None}).status_code == 428
    sahte_runner.assert_not_called()


# --- Serbest motion Faz 5.4: tarif sablonu ---------------------------------------

def test_tarif_sablonu_kabul(sahte_runner):
    govde = {"plan": "sc01_sh01", "sablon": "tarif"}
    r = client.post(URL, json={**govde, "dry_run": True})
    assert r.status_code == 200, r.text
    r = client.post(URL, json={**govde, "confirm_token": r.json()["confirm_token"]})
    assert r.status_code == 200
    argv = sahte_runner.call_args.args[1]
    assert argv[argv.index("--sablon") + 1] == "tarif"


# --- GPU kilidi: tarif ve serbest planlar Three.js isidir -----------------------

GPU_FILM = "kod-gpu-film"


@pytest.fixture(scope="module")
def gpu_filmi():
    from gui.backend.tests.film_root import ROOT
    film = ROOT / GPU_FILM
    (film / "03_previz" / "kod" / "serbest").mkdir(parents=True, exist_ok=True)
    shots = [{"id": "p_serbest", "engine": "kod", "kod_mod": "serbest"},
             {"id": "p_kayitli", "engine": "kod"},
             {"id": "p_duz", "engine": "kod", "kod_sablon": "baslik"}]
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": shots}), encoding="utf-8")
    (film / "03_previz" / "kod" / "p_kayitli.html").write_text("<html></html>", encoding="utf-8")
    (film / "03_previz" / "kod" / "serbest" / "p_kayitli.json").write_text("{}", encoding="utf-8")
    return film


def _gpu_render(govde: dict) -> bool:
    url = f"/api/projects/{GPU_FILM}/kod/render"
    r = client.post(url, json={**govde, "dry_run": True})
    assert r.status_code == 200, r.text
    r = client.post(url, json={**govde, "confirm_token": r.json()["confirm_token"]})
    assert r.status_code == 200, r.text
    return shoot.runner.start_job.call_args.kwargs["is_gpu"]


def test_tarif_render_gpu_isi(gpu_filmi, sahte_runner):
    assert _gpu_render({"plan": "p_duz", "sablon": "tarif"}) is True


@pytest.mark.parametrize("plan", ["p_serbest", "p_kayitli"])
def test_serbest_plan_render_gpu_isi(gpu_filmi, sahte_runner, plan):
    assert _gpu_render({"plan": plan}) is True


def test_baslik_render_gpu_isi_degil(gpu_filmi, sahte_runner):
    assert _gpu_render({"plan": "p_duz", "sablon": "baslik"}) is False
    assert _gpu_render({"plan": "p_duz"}) is False


# --- Bindirme: tarif ve serbest planlar videonun ustune saydam katman (kod --overlay) ----

def test_overlay_argvye_gecer(sahte_runner):
    govde = {"plan": "sc01_sh01", "sablon": "tarif", "overlay": True}
    r = client.post(URL, json={**govde, "dry_run": True})
    assert r.status_code == 200, r.text
    dry_argv = shoot.runner.run_capture.call_args.args[1]
    assert "--overlay" in dry_argv
    r = client.post(URL, json={**govde, "confirm_token": r.json()["confirm_token"]})
    assert r.status_code == 200, r.text
    argv = sahte_runner.call_args.args[1]
    assert "--overlay" in argv and argv[argv.index("--sablon") + 1] == "tarif"


def test_overlay_varsayilan_kapali(sahte_runner):
    _belirtec()
    assert "--overlay" not in shoot.runner.run_capture.call_args.args[1]


def test_bindirmesiz_belirtec_bindirmeye_gecmez(sahte_runner):
    token = _belirtec()
    r = client.post(URL, json={**GOVDE, "overlay": True, "confirm_token": token})
    assert r.status_code == 428
    sahte_runner.assert_not_called()


def test_yazi_ile_overlay_tek_bayrak(sahte_runner):
    client.post(URL, json={"plan": "sc01_sh01", "yazi": True, "overlay": True, "dry_run": True})
    argv = shoot.runner.run_capture.call_args.args[1]
    assert "--yazi" in argv and "--overlay" not in argv


def test_serbest_plan_bindirmesi_gpu_isi(gpu_filmi, sahte_runner):
    assert _gpu_render({"plan": "p_serbest", "overlay": True}) is True

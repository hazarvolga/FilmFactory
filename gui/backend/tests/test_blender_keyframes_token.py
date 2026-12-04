"""I2: Blender ilk+son kare GPU isi yalniz dry-run belirteci ve ikinci tikla baslar (regional-edit deseni)."""
from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock

from fastapi import FastAPI
from fastapi.testclient import TestClient

from gui.backend.routes import blender as blender_route
from gui.backend.tests.film_root import NEW_FILM

_app = FastAPI()
_app.include_router(blender_route.router, prefix="/api")
client = TestClient(_app)
URL = f"/api/projects/{NEW_FILM}/shots/sc01_sh01/blender-keyframes"


def _sahte_is(monkeypatch):
    start = AsyncMock(return_value=SimpleNamespace(job_id="j-kf"))
    monkeypatch.setattr(blender_route.runner, "start_job", start)
    return start


def test_belirtecsiz_gercek_is_baslamaz(monkeypatch):
    start = _sahte_is(monkeypatch)
    r = client.post(URL, json={"seed": 7})
    assert r.status_code == 428
    start.assert_not_called()


def test_dry_run_belirtec_ve_tahmin_doner_is_baslatmaz(monkeypatch):
    start = _sahte_is(monkeypatch)
    r = client.post(URL, json={"seed": 7, "dry_run": True})
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["dry_run"] is True and data["confirm_token"] and data["tahmin"] and data["seed"] == 7
    start.assert_not_called()


def test_belirtecle_is_baslar_ve_belirtec_harcanir(monkeypatch):
    start = _sahte_is(monkeypatch)
    token = client.post(URL, json={"seed": 7, "dry_run": True}).json()["confirm_token"]
    r = client.post(URL, json={"seed": 7, "confirm_token": token})
    assert r.status_code == 200 and r.json()["job_id"] == "j-kf"
    assert start.call_args.args[0] == "blender" and "--seed" in start.call_args.args[1]
    assert client.post(URL, json={"seed": 7, "confirm_token": token}).status_code == 428


def test_baska_govdenin_belirteci_gecmez(monkeypatch):
    start = _sahte_is(monkeypatch)
    token = client.post(URL, json={"seed": 7, "dry_run": True}).json()["confirm_token"]
    assert client.post(URL, json={"seed": 8, "confirm_token": token}).status_code == 428
    start.assert_not_called()

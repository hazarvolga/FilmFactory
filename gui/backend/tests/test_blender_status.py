"""Faz E6: blender/status ucu `surum_uygun` alanini dondurur (asgari surum 5.2, _blender_paket.surum_uygun)."""
from __future__ import annotations

import json
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from gui.backend.routes import blender as blender_route
from gui.backend.tests.film_root import NEW_FILM

_app = FastAPI()
_app.include_router(blender_route.router, prefix="/api")
client = TestClient(_app)
URL = f"/api/projects/{NEW_FILM}/blender/status"


def _durum(monkeypatch, surum: str) -> dict:
    payload = {"ok": True, "blender_path": "/Applications/Blender.app/Contents/MacOS/Blender", "surum": surum,
               "surumler": [], "render_script_mevcut": True}
    monkeypatch.setattr(blender_route.runner, "run_capture", AsyncMock(return_value=(0, json.dumps(payload), "")))
    r = client.get(URL)
    assert r.status_code == 200, r.text
    return r.json()


@pytest.mark.parametrize("surum", ["Blender 5.2.0", "Blender 5.3.1", "Blender 6.0"])
def test_status_surum_uygun_52_ve_ustu_true(monkeypatch, surum):
    assert _durum(monkeypatch, surum)["surum_uygun"] is True


@pytest.mark.parametrize("surum", ["Blender 4.3.2", "Blender 5.1.9", ""])
def test_status_surum_eski_false(monkeypatch, surum):
    assert _durum(monkeypatch, surum)["surum_uygun"] is False


def test_status_blender_yok_false(monkeypatch):
    monkeypatch.setattr(blender_route.runner, "run_capture", AsyncMock(return_value=(1, "", "HATA: Blender bulunamadi")))
    data = client.get(URL).json()
    assert data["available"] is False
    assert data["surum_uygun"] is False

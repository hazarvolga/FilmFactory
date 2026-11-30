"""Phase 3 backend route tests: scene floorplan + Poly Haven CC0 search/import (mocked)."""

from __future__ import annotations

import json
from unittest.mock import AsyncMock

from fastapi import FastAPI
from fastapi.testclient import TestClient

from gui.backend.routes import blender as blender_route
from gui.backend.tests.film_root import NEW_FILM

_test_app = FastAPI()
_test_app.include_router(blender_route.router, prefix="/api")
client = TestClient(_test_app)


def test_scene_floorplan_svg_and_blend_flags(monkeypatch):
    payload = {
        "ok": True,
        "sahne": "sc01",
        "location_id": "liman",
        "svg_path": "03_previz/floorplans/sc01_floorplan.svg",
        "blend_path": None,
        "png_path": None,
    }
    mock_cap = AsyncMock(return_value=(0, json.dumps(payload), ""))
    monkeypatch.setattr(blender_route.runner, "run_capture", mock_cap)

    resp = client.post(f"/api/projects/{NEW_FILM}/scenes/sc01/floorplan", json={"svg": True, "blend": False})
    assert resp.status_code == 200, resp.text
    assert resp.json()["svg_path"] == "03_previz/floorplans/sc01_floorplan.svg"
    subcmd, argv = mock_cap.call_args.args[:2]
    assert subcmd == "blender"
    assert argv[0] == "floorplan"
    assert "--sahne" in argv and argv[argv.index("--sahne") + 1] == "sc01"
    assert "--svg" in argv
    assert "--blend" not in argv

    # With blend=True
    payload_blend = {**payload, "blend_path": "03_previz/floorplans/sc01_floorplan.blend"}
    mock_cap_b = AsyncMock(return_value=(0, json.dumps(payload_blend), ""))
    monkeypatch.setattr(blender_route.runner, "run_capture", mock_cap_b)
    resp_b = client.post(f"/api/projects/{NEW_FILM}/scenes/sc01/floorplan", json={"svg": True, "blend": True})
    assert resp_b.status_code == 200
    assert "--blend" in mock_cap_b.call_args.args[1]


def test_scene_floorplan_rejects_invalid_scene_id_and_handles_cli_error(monkeypatch):
    bad = client.post(f"/api/projects/{NEW_FILM}/scenes/..%2Fetc/floorplan")
    assert bad.status_code in (400, 404)

    bad2 = client.post(f"/api/projects/{NEW_FILM}/scenes/bad;id/floorplan")
    assert bad2.status_code == 400

    monkeypatch.setattr(
        blender_route.runner,
        "run_capture",
        AsyncMock(return_value=(1, "", "HATA: Gecersiz sahne")),
    )
    err_resp = client.post(f"/api/projects/{NEW_FILM}/scenes/sc01/floorplan")
    assert err_resp.status_code == 400


def test_polyhaven_search_success_and_validation(monkeypatch):
    payload = {
        "ok": True,
        "islem": "ara",
        "tur": "hdri",
        "sorgu": "sunset",
        "toplam": 1,
        "sonuclar": [{"id": "sunset_01", "ad": "Sunset 01", "tur": "hdri", "indirme_sayisi": 1200}],
    }
    mock_cap = AsyncMock(return_value=(0, json.dumps(payload), ""))
    monkeypatch.setattr(blender_route.runner, "run_capture", mock_cap)

    resp = client.get("/api/polyhaven/search", params={"tur": "hdri", "sorgu": "sunset", "kategori": "skies", "limit": 10})
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["ok"] is True
    assert data["sonuclar"][0]["id"] == "sunset_01"
    subcmd, argv = mock_cap.call_args.args[:2]
    assert subcmd == "blender"
    assert argv[:4] == ["kaynak", "polyhaven", "--tur", "hdri"]
    assert "--ara" in argv and argv[argv.index("--ara") + 1] == "sunset"
    assert "--kategori" in argv and argv[argv.index("--kategori") + 1] == "skies"
    assert "--limit" in argv and argv[argv.index("--limit") + 1] == "10"

    assert client.get("/api/polyhaven/search", params={"tur": "invalid"}).status_code == 400
    assert client.get("/api/polyhaven/search", params={"tur": "hdri", "limit": 0}).status_code == 422
    assert client.get("/api/polyhaven/search", params={"tur": "hdri", "limit": 500}).status_code == 422


def test_polyhaven_import_success_and_security_guards(monkeypatch):
    payload = {
        "ok": True,
        "islem": "indir",
        "id": "sunset_01",
        "tur": "hdri",
        "cozunurluk": "2k",
        "local_path": "01_bible/referans/polyhaven/hdri/sunset_01/sunset_01_2k.exr",
        "license": "CC0 1.0",
        "commercial_ok": True,
    }
    mock_cap = AsyncMock(return_value=(0, json.dumps(payload), ""))
    monkeypatch.setattr(blender_route.runner, "run_capture", mock_cap)

    resp = client.post(
        f"/api/projects/{NEW_FILM}/polyhaven/import",
        json={"asset_id": "sunset_01", "tur": "hdri", "cozunurluk": "2k"},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["license"] == "CC0 1.0"
    subcmd, argv = mock_cap.call_args.args[:2]
    assert subcmd == "blender"
    assert argv[:2] == ["kaynak", "polyhaven"]
    assert "--indir" in argv and argv[argv.index("--indir") + 1] == "sunset_01"
    assert "--cozunurluk" in argv and argv[argv.index("--cozunurluk") + 1] == "2k"

    # Path traversal & validation guards
    for bad_id in ("../secret", "a/b", "a\\b", "bad;id", ""):
        r = client.post(
            f"/api/projects/{NEW_FILM}/polyhaven/import",
            json={"asset_id": bad_id, "tur": "hdri", "cozunurluk": "2k"},
        )
        assert r.status_code == 400, f"Expected 400 for {bad_id!r}, got {r.status_code}"

    assert (
        client.post(
            f"/api/projects/{NEW_FILM}/polyhaven/import",
            json={"asset_id": "sunset_01", "tur": "audio", "cozunurluk": "2k"},
        ).status_code
        == 400
    )
    assert (
        client.post(
            f"/api/projects/{NEW_FILM}/polyhaven/import",
            json={"asset_id": "sunset_01", "tur": "hdri", "cozunurluk": "ultra"},
        ).status_code
        == 422
    )

    monkeypatch.setattr(
        blender_route.runner,
        "run_capture",
        AsyncMock(return_value=(1, "", "HATA: Poly Haven baglanti hatasi")),
    )
    assert (
        client.post(
            f"/api/projects/{NEW_FILM}/polyhaven/import",
            json={"asset_id": "sunset_01", "tur": "hdri", "cozunurluk": "2k"},
        ).status_code
        == 502
    )

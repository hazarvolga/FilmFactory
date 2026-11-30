"""Autonomous Blender 3D Scene Builder route & CLI wiring tests (mocked subprocess/Blender)."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from gui.backend.routes import blender as blender_route
from gui.backend.tests.film_root import NEW_FILM

SCRIPTS_DIR = Path(__file__).resolve().parents[3] / "skills" / "sinema-studyo" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import blender_kopru  # noqa: E402

_test_app = FastAPI()
_test_app.include_router(blender_route.router, prefix="/api")
client = TestClient(_test_app)


def test_location_blender_set_success(monkeypatch):
    payload = {
        "ok": True,
        "tier": "master_set",
        "location_id": "galata_rihtim",
        "arketip": "liman_rihtim",
        "blend_path": "01_bible/referans/mekan/galata_rihtim.blend",
        "hdri_path": None,
        "landmark_sayisi": 2,
        "isik_sayisi": 3,
    }
    mock_cap = AsyncMock(return_value=(0, json.dumps(payload), ""))
    monkeypatch.setattr(blender_route.runner, "run_capture", mock_cap)

    resp = client.post(f"/api/projects/{NEW_FILM}/locations/galata_rihtim/blender-set")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["ok"] is True
    assert data["location_id"] == "galata_rihtim"
    assert data["blend_path"] == "01_bible/referans/mekan/galata_rihtim.blend"

    subcmd, argv = mock_cap.call_args.args[:2]
    assert subcmd == "blender"
    assert argv[0] == "set-kur"
    assert "--mekan" in argv and argv[argv.index("--mekan") + 1] == "galata_rihtim"
    assert "--json" in argv


def test_location_blender_set_validation_and_errors(monkeypatch):
    mock_cap = AsyncMock(return_value=(0, "{}", ""))
    monkeypatch.setattr(blender_route.runner, "run_capture", mock_cap)

    # Path-traversal and unsafe location_id values
    for bad_loc in ("..%2Fetc", "bad;id", "loc..evil", "a%5Cb", "-leading"):
        r = client.post(f"/api/projects/{NEW_FILM}/locations/{bad_loc}/blender-set")
        assert r.status_code in (400, 404), f"Expected 400/404 for location_id={bad_loc!r}, got {r.status_code}"

    # Invalid slug
    r_slug = client.post("/api/projects/bad;slug/locations/galata_rihtim/blender-set")
    assert r_slug.status_code == 400
    assert mock_cap.call_count == 0

    # CLI failure -> 400
    monkeypatch.setattr(
        blender_route.runner,
        "run_capture",
        AsyncMock(return_value=(1, "", "HATA: Blender bulunamadi")),
    )
    r_err = client.post(f"/api/projects/{NEW_FILM}/locations/galata_rihtim/blender-set")
    assert r_err.status_code == 400
    assert "Blender" in r_err.json()["detail"]

    # Non-JSON stdout with exit 0 -> 500
    monkeypatch.setattr(
        blender_route.runner,
        "run_capture",
        AsyncMock(return_value=(0, "not-json-output", "")),
    )
    r_bad_json = client.post(f"/api/projects/{NEW_FILM}/locations/galata_rihtim/blender-set")
    assert r_bad_json.status_code == 500


def test_shot_blender_scene_success(monkeypatch):
    payload = {
        "ok": True,
        "tier": "plan_sahnesi",
        "shot_id": "sh01",
        "location_id": "galata_rihtim",
        "arketip": "liman_rihtim",
        "master_miras": True,
        "master_olusturuldu": True,
        "master_blend_path": "01_bible/referans/mekan/galata_rihtim.blend",
        "blend_path": "03_previz/blender/sh01.blend",
        "karakter_sayisi": 1,
        "prop_sayisi": 1,
    }
    mock_cap = AsyncMock(return_value=(0, json.dumps(payload), ""))
    monkeypatch.setattr(blender_route.runner, "run_capture", mock_cap)

    resp = client.post(f"/api/projects/{NEW_FILM}/shots/sh01/blender-scene")
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["ok"] is True
    assert data["shot_id"] == "sh01"
    assert data["blend_path"] == "03_previz/blender/sh01.blend"

    subcmd, argv = mock_cap.call_args.args[:2]
    assert subcmd == "blender"
    assert argv[0] == "sahne-kur"
    assert "--plan" in argv and argv[argv.index("--plan") + 1] == "sh01"
    assert "--json" in argv


def test_shot_blender_scene_validation_and_errors(monkeypatch):
    mock_cap = AsyncMock(return_value=(0, "{}", ""))
    monkeypatch.setattr(blender_route.runner, "run_capture", mock_cap)

    # Path-traversal and unsafe shot_id values
    for bad_shot in ("..%2Fetc", "bad;id", "sh..01", "a%5Cb", "sh.01", "-sh01"):
        r = client.post(f"/api/projects/{NEW_FILM}/shots/{bad_shot}/blender-scene")
        assert r.status_code in (400, 404), f"Expected 400/404 for shot_id={bad_shot!r}, got {r.status_code}"

    # Invalid slug
    r_slug = client.post("/api/projects/..%2Fsecret/shots/sh01/blender-scene")
    assert r_slug.status_code in (400, 404)
    assert mock_cap.call_count == 0

    # CLI failure -> 400
    monkeypatch.setattr(
        blender_route.runner,
        "run_capture",
        AsyncMock(return_value=(1, "", "HATA: Plan bulunamadi: sh99")),
    )
    r_err = client.post(f"/api/projects/{NEW_FILM}/shots/sh99/blender-scene")
    assert r_err.status_code == 400
    assert "sh99" in r_err.json()["detail"]

    # Non-JSON stdout with exit 0 -> 500
    monkeypatch.setattr(
        blender_route.runner,
        "run_capture",
        AsyncMock(return_value=(0, "invalid", "")),
    )
    r_bad_json = client.post(f"/api/projects/{NEW_FILM}/shots/sh01/blender-scene")
    assert r_bad_json.status_code == 500


def _seed_mini_film(tmp_path: Path) -> Path:
    film = tmp_path / "mini_film"
    (film / "03_previz").mkdir(parents=True)
    (film / "continuity.json").write_text(
        json.dumps(
            {
                "donem": "17. yuzyil Osmanli",
                "locations": {
                    "galata_rihtim": {"description": "Stone harbor quay at night with warm lanterns."}
                },
                "characters": {"kaptan": {"description": "Ottoman captain in dark coat", "tur": "insan"}},
                "objects": {},
            }
        ),
        encoding="utf-8",
    )
    (film / "03_previz" / "shotlist.json").write_text(
        json.dumps(
            {
                "fps": 24,
                "shots": [
                    {
                        "id": "sh01",
                        "location": "galata_rihtim",
                        "size": "WS",
                        "angle": "eye-level",
                        "move": "dolly-in",
                        "characters": ["kaptan"],
                    },
                    {
                        "id": "sh02",
                        "location": "galata_rihtim",
                        "size": "MCU",
                        "angle": "low-angle",
                        "move": "static-shot",
                        "characters": ["kaptan"],
                    },
                ],
            }
        ),
        encoding="utf-8",
    )
    return film


def test_blender_kopru_set_kur_and_sahne_kur_cli(tmp_path: Path, monkeypatch, capsys):
    film = _seed_mini_film(tmp_path)
    calls: list[tuple[str, str]] = []

    def fake_run(cmd, spec):
        calls.append((spec["tier"], spec.get("location_id") or spec.get("shot_id") or ""))
        blend_p = Path(spec["blend_path"])
        blend_p.parent.mkdir(parents=True, exist_ok=True)
        blend_p.write_bytes(b"BLENDER-FAKE")
        return 0, "ok", ""

    # 1) Direct wrapper calls: set_kur + sahne_kur (--plan and --tumu)
    res_set = blender_kopru.set_kur(film, "galata_rihtim", calistir=fake_run)
    assert res_set["ok"] is True
    assert res_set["blend_path"] == "01_bible/referans/mekan/galata_rihtim.blend"

    res_one = blender_kopru.sahne_kur(film, plan="sh01", calistir=fake_run)
    assert res_one["ok"] is True
    assert res_one["shot_id"] == "sh01"
    assert res_one["master_miras"] is True

    res_all = blender_kopru.sahne_kur(film, tumu=True, calistir=fake_run)
    assert res_all["ok"] is True
    assert res_all["tumu"] is True
    assert res_all["toplam"] == 2
    assert [s["shot_id"] for s in res_all["sahneler"]] == ["sh01", "sh02"]

    with pytest.raises(ValueError):
        blender_kopru.sahne_kur(film, plan=None, tumu=False, calistir=fake_run)

    # 2) CLI subcommand dispatch via main()
    monkeypatch.setattr(blender_kopru, "set_kur", lambda f, m: {"ok": True, "cli": "set-kur", "mekan": m})
    monkeypatch.setattr(
        blender_kopru,
        "sahne_kur",
        lambda f, plan=None, tumu=False: {"ok": True, "cli": "sahne-kur", "plan": plan, "tumu": tumu},
    )

    blender_kopru.main(["set-kur", str(film), "--mekan", "galata_rihtim", "--json"])
    out1 = json.loads(capsys.readouterr().out)
    assert out1 == {"ok": True, "cli": "set-kur", "mekan": "galata_rihtim"}

    blender_kopru.main(["sahne-kur", str(film), "--plan", "sh01", "--json"])
    out2 = json.loads(capsys.readouterr().out)
    assert out2 == {"ok": True, "cli": "sahne-kur", "plan": "sh01", "tumu": False}

    blender_kopru.main(["sahne-kur", str(film), "--tumu", "--json"])
    out3 = json.loads(capsys.readouterr().out)
    assert out3 == {"ok": True, "cli": "sahne-kur", "plan": None, "tumu": True}

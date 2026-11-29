"""read_brief h3_gerekli alani: H3 planlari, yalniz kod planlari ve plansiz film durumlari."""

import json

import pytest
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.readers import read_brief
from gui.backend.tests.film_root import ORDER_FILM, ROOT

client = TestClient(app)
SHOTLIST = ROOT / ORDER_FILM / "03_previz" / "shotlist.json"


@pytest.fixture
def restore_shotlist():
    yedek = SHOTLIST.read_text(encoding="utf-8")
    yield
    SHOTLIST.write_text(yedek, encoding="utf-8")


def _set_shots(shots: list[dict]) -> None:
    sl = json.loads(SHOTLIST.read_text(encoding="utf-8"))
    sl["shots"] = shots
    SHOTLIST.write_text(json.dumps(sl), encoding="utf-8")


def test_read_brief_h3_gerekli_when_h3_shots(restore_shotlist):
    _set_shots([
        {"id": "sc01_sh01", "engine": "h3"},
        {"id": "sc01_sh02", "engine": "kod"},
    ])
    brief = read_brief(ORDER_FILM)
    assert brief["h3_gerekli"] is True
    resp = client.get(f"/api/projects/{ORDER_FILM}/brief")
    assert resp.status_code == 200
    assert resp.json()["h3_gerekli"] is True


def test_read_brief_h3_gerekli_false_when_only_kod_shots(restore_shotlist):
    _set_shots([
        {"id": "sc01_sh01", "engine": "kod"},
        {"id": "sc01_sh02", "engine": "kod"},
    ])
    brief = read_brief(ORDER_FILM)
    assert brief["h3_gerekli"] is False
    resp = client.get(f"/api/projects/{ORDER_FILM}/brief")
    assert resp.status_code == 200
    assert resp.json()["h3_gerekli"] is False


def test_read_brief_h3_gerekli_true_when_no_shots(restore_shotlist):
    _set_shots([])
    brief = read_brief(ORDER_FILM)
    assert brief["h3_gerekli"] is True

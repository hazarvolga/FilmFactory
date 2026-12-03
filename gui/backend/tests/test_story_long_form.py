"""Uzun metraj rotalari: sekanslar, sekans paketi, uzak sureklilik, tamamlanma (hikaye.py --json)."""
import pytest
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.routes import story
from gui.backend.tests.film_root import LEGACY_FILM

client = TestClient(app)
BASE = f"/api/projects/{LEGACY_FILM}/story"


@pytest.fixture
def capture(monkeypatch):
    cagrilar = []

    async def run_capture(script, argv, **kw):
        cagrilar.append((script, argv))
        return 0, '{"ok": true}', ""
    monkeypatch.setattr(story.runner, "run_capture", run_capture)
    return cagrilar


@pytest.mark.parametrize("yol,komut", [("/sequences", "sekanslar"), ("/sequences/SEQ-IIA/shard", "shard"),
                                       ("/durumlar", "durumlar"), ("/completion", "tamam")])
def test_long_form_routes_call_hikaye_json(capture, yol, komut):
    r = client.get(BASE + yol)
    assert r.status_code == 200 and r.json() == {"ok": True}
    script, argv = capture[0]
    assert script == "hikaye" and argv[0] == komut and argv[-1] == "--json"
    if komut == "shard":
        assert argv[2] == "SEQ-IIA"


def test_shard_rejects_bad_sequence_id(capture):
    r = client.get(BASE + "/sequences/..%2Fx/shard")
    assert r.status_code in (400, 404) and capture == []

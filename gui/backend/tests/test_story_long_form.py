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


def test_sequence_suggest_and_character_binding_routes_call_the_skill_as_director(monkeypatch):
    """arka-sokak (05.12.2026): Hikaye ekrani sekans onerisini ve karakter baglamayi tek hattan (sinema.py hikaye) cagirir;
    ekrandan gelen istek yonetmen kaynaklidir, onizleme varsayilandir."""
    cagri = []

    async def run_capture(komut, argv, **kw):
        cagri.append((komut, argv))
        return 0, '{"oneri": {}, "yazildi": false}', ""
    monkeypatch.setattr(story.runner, "run_capture", run_capture)
    slug = LEGACY_FILM
    assert client.post(f"/api/projects/{slug}/story/sequences/suggest", json={}).status_code == 200
    assert client.post(f"/api/projects/{slug}/story/bind-characters", json={"yaz": True}).status_code == 200
    (k1, a1), (k2, a2) = cagri
    assert k1 == k2 == "hikaye"
    assert a1[0] == "sekans-oner" and "--yaz" not in a1 and a1[-2:] == ["--kaynak", "yonetmen"]
    assert a2[0] == "karakter-bagla" and "--yaz" in a2 and a2[-2:] == ["--kaynak", "yonetmen"]

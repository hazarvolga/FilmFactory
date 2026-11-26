"""Hikaye rotalari: durum, uretim, duzenleme, onay. Model taklit edilir (hikaye.uret)."""
import pytest
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.routes import story
from gui.backend.tests.film_root import LEGACY_FILM, ROOT

client = TestClient(app)
BASE = f"/api/projects/{LEGACY_FILM}/story"
FILM = ROOT / LEGACY_FILM


@pytest.fixture(autouse=True)
def temiz(monkeypatch):
    monkeypatch.setattr(story, "_image_job_running", lambda: False)
    (FILM / "00_brief").mkdir(parents=True, exist_ok=True)
    (FILM / "00_brief" / "anlatim.md").write_text("Yagmurlu bir sabah.", encoding="utf-8")
    for n in ("sinopsis.md", "sinopsis.md.bak", "hikaye.json"):
        (FILM / "02_senaryo" / n).unlink(missing_ok=True)
    yield


def test_state_without_synopsis():
    d = client.get(BASE).json()
    assert d["anlatim"]["var"] is True and d["sinopsis"]["durum"] == "yok" and d["sinopsis_metin"] == ""


def test_save_edit_approve_flow_through_the_skill():
    r = client.put(f"{BASE}/sinopsis", json={"metin": "Bir sabah yagmur yagar.\n\nKahve soguyar."})
    assert r.status_code == 200 and r.json()["sinopsis"]["durum"] == "taslak" and "Kahve soguyar" in r.json()["sinopsis_metin"]
    assert client.post(f"{BASE}/sinopsis/approve", json={"not_": ""}).status_code == 422
    ok = client.post(f"{BASE}/sinopsis/approve", json={"not_": "dogru"})
    assert ok.status_code == 200 and ok.json()["sinopsis"]["durum"] == "onayli"
    (FILM / "00_brief" / "anlatim.md").write_text("Baska hikaye.", encoding="utf-8")
    assert client.get(BASE).json()["sinopsis"]["durum"] == "bayat"
    assert client.post(f"{BASE}/sinopsis/approve", json={"not_": "yine"}).status_code == 422


def test_generation_refuses_existing_without_yeniden_and_while_gpu_busy(monkeypatch):
    client.put(f"{BASE}/sinopsis", json={"metin": "mevcut"})
    assert client.post(f"{BASE}/sinopsis", json={}).status_code == 422
    monkeypatch.setattr(story, "_image_job_running", lambda: True)
    assert client.post(f"{BASE}/sinopsis", json={"yeniden": True}).status_code == 409


def test_generation_without_story_text_is_422():
    (FILM / "00_brief" / "anlatim.md").unlink()
    assert client.post(f"{BASE}/sinopsis", json={}).status_code == 422


def test_anlatim_can_be_saved_alone_and_changes_the_chain():
    client.put(f"{BASE}/sinopsis", json={"metin": "ozet"})
    assert client.put(f"/api/projects/{LEGACY_FILM}/brief/anlatim", json={"metin": "yeni anlatim"}).status_code == 200
    assert (FILM / "00_brief" / "anlatim.md").read_text(encoding="utf-8").strip() == "yeni anlatim"
    assert client.get(BASE).json()["sinopsis"]["durum"] == "bayat"
    assert client.put(f"/api/projects/{LEGACY_FILM}/brief/anlatim", json={"metin": "  "}).status_code == 422

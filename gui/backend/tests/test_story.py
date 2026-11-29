"""Hikaye rotalari: durum, uretim, duzenleme, onay. Model taklit edilir (hikaye.uret)."""
import pytest
from fastapi.testclient import TestClient

from gui.backend import guards
from gui.backend.app import app
from gui.backend.routes import story
from gui.backend.tests.film_root import LEGACY_FILM, ROOT

client = TestClient(app)
BASE = f"/api/projects/{LEGACY_FILM}/story"
FILM = ROOT / LEGACY_FILM


@pytest.fixture(autouse=True)
def temiz(monkeypatch):
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)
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
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: "sd-cli (PID 123)")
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


# --- senaryo ---
def _approved_synopsis():
    client.put(f"{BASE}/sinopsis", json={"metin": "Kaptan gemiye biner."})
    assert client.post(f"{BASE}/sinopsis/approve", json={"not_": "tamam"}).status_code == 200


def test_scenes_need_an_approved_synopsis():
    r = client.post(f"{BASE}/sahneler", json={})
    assert r.status_code == 422 and "onaylay" in r.json()["detail"]


def test_import_dry_run_then_write_and_links():
    sl = FILM / "03_previz" / "shotlist.json"
    onceki = sl.read_text(encoding="utf-8")
    try:
        import json as _j
        d = _j.loads(onceki)
        (FILM / "00_brief" / "anlatim.md").write_text("1. `sc01_sh01` · Acilis: Kamera yavasca yaklasir.", encoding="utf-8")
        dry = client.post(f"{BASE}/ice-aktar", json={}).json()
        assert dry["yazildi"] is False and dry["sahne"] == len(d["shots"])
        assert not (FILM / "02_senaryo" / "senaryo.json").exists()
        w = client.post(f"{BASE}/ice-aktar", json={"yaz": True}).json()
        assert len(w["sahneler"]) == len(d["shots"]) and w["senaryo"]["kaynak"] == "shotlist" and w["senaryo"]["durum"] == "taslak"
        assert client.post(f"{BASE}/ice-aktar", json={"yaz": True}).status_code == 422
        links = client.get(f"{BASE}/baglanti").json()
        assert links["sayilar"]["sahne"] == len(d["shots"]) and links["planlar_sahnesiz"] == []
        edited = [{**s, "baslik": "Duzenlendi"} for s in w["sahneler"]]
        put = client.put(f"{BASE}/senaryo", json={"sahneler": edited}).json()
        assert put["sahneler"][0]["baslik"] == "Duzenlendi" and put["senaryo"]["durum"] == "taslak"
        ok = client.post(f"{BASE}/senaryo/approve", json={"not_": "dogru"})
        assert ok.status_code == 200 and ok.json()["senaryo"]["durum"] == "onayli"
    finally:
        sl.write_text(onceki, encoding="utf-8")
        for n in ("senaryo.json", "senaryo.json.bak", "hikaye.json", "sinopsis.md", "sinopsis.md.bak"):
            (FILM / "02_senaryo" / n).unlink(missing_ok=True)


def test_plan_and_sound_drafts_need_an_approved_screenplay_to_write():
    client.post(f"{BASE}/ice-aktar", json={"yaz": True})
    try:
        dry = client.post(f"{BASE}/plan-taslagi", json={}).json()
        assert dry["yazildi"] is False
        assert client.post(f"{BASE}/plan-taslagi", json={"yaz": True}).status_code in (200, 422)
        assert client.post(f"{BASE}/ses-taslagi", json={"yaz": True}).status_code == 422  # screenplay not approved
        assert client.post(f"{BASE}/ses-taslagi", json={}).json()["yazildi"] is False
    finally:
        for n in ("senaryo.json", "senaryo.json.bak", "hikaye.json"):
            (FILM / "02_senaryo" / n).unlink(missing_ok=True)


def test_continuity_draft_gets_the_screenplay_scenes(monkeypatch):
    from gui.backend.routes import projects
    client.post(f"{BASE}/ice-aktar", json={"yaz": True})
    try:
        yakala = {}
        monkeypatch.setattr(projects, "draft_continuity", lambda b, s, anlatim="": yakala.update(anlatim=anlatim) or {"oneri": {}, "uyarilar": []})
        monkeypatch.setattr(projects, "unload_model", lambda: None)
        monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)
        (FILM / "00_brief" / "brief.md").write_text("# Brief\n- Amac: test\n", encoding="utf-8")
        assert client.post(f"/api/projects/{LEGACY_FILM}/continuity/draft").status_code == 200
        assert "SENARYO SAHNELERI" in yakala["anlatim"]
    finally:
        for n in ("senaryo.json", "senaryo.json.bak", "hikaye.json"):
            (FILM / "02_senaryo" / n).unlink(missing_ok=True)

"""Hikaye rotalari: durum, uretim, duzenleme, onay. Model taklit edilir (hikaye.uret)."""
import pytest
from fastapi.testclient import TestClient

from gui.backend import guards
from gui.backend.app import app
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
    ok = client.post(f"{BASE}/sinopsis/approve", json={"not_": ""})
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
        monkeypatch.setattr(projects, "draft_continuity", lambda b, s, anlatim="", kayitli="": yakala.update(anlatim=anlatim) or {"oneri": {}, "uyarilar": []})
        monkeypatch.setattr(projects, "unload_model", lambda: None)
        monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)
        (FILM / "00_brief" / "brief.md").write_text("# Brief\n- Amac: test\n", encoding="utf-8")
        assert client.post(f"/api/projects/{LEGACY_FILM}/continuity/draft").status_code == 200
        assert "SENARYO SAHNELERI" in yakala["anlatim"]
    finally:
        for n in ("senaryo.json", "senaryo.json.bak", "hikaye.json"):
            (FILM / "02_senaryo" / n).unlink(missing_ok=True)


def test_hikaye_byok_gecersiz_url_ve_sureklilik_cikis_kodu_eslemesi(tmp_path, monkeypatch):
    import asyncio
    import json
    from fastapi import HTTPException
    from gui.backend.routes import story

    cfg = tmp_path / "config.json"
    cfg.write_text(json.dumps({"niyet_modeli": "m/gemma-4b", "hikaye_modeli": "openai_uyumlu"}), encoding="utf-8")
    monkeypatch.setenv("SINEMA_CONFIG", str(cfg))
    monkeypatch.setenv("FF_PROMPT_BASE_URL", "ftp://ornek.invalid/v1")
    monkeypatch.setenv("FF_PROMPT_API_KEY", "sahte-anahtar-gizli")
    monkeypatch.setenv("FF_PROMPT_MODEL", "ornek/buyuk")

    brief_p = FILM / "00_brief" / "brief.md"
    onceki_brief = brief_p.read_text(encoding="utf-8") if brief_p.exists() else None
    try:
        brief_p.write_text("# Brief\n- Amac: test\n", encoding="utf-8")
        # sinopsis: gecersiz BYOK URL -> HTTP 422 (500 veya 2 degil)
        r_sin = client.post(f"{BASE}/sinopsis", json={})
        assert r_sin.status_code == 422 and "http" in r_sin.json()["detail"]

        # hikaye sureklilik: gecersiz BYOK URL -> HTTP 422 (500 degil)
        with pytest.raises(HTTPException) as e_url:
            asyncio.run(story._hikaye(["sureklilik", str(FILM), "--json"]))
        assert e_url.value.status_code == 422 and "http" in e_url.value.detail

        # hikaye sureklilik: bos brief (OneriHatasi 422) -> HTTP 422 (500 degil)
        brief_p.write_text("   ", encoding="utf-8")
        with pytest.raises(HTTPException) as e_bos:
            asyncio.run(story._hikaye(["sureklilik", str(FILM), "--json"]))
        assert e_bos.value.status_code == 422

        # _hikaye cikis kodu eslemesi: 2->422, 3->503, 4->502
        for cli_kod, beklenen_http in ((2, 422), (3, 503), (4, 502)):
            async def _sahte_capture(_sub, _args, _kod=cli_kod, **_kw):
                return _kod, "", f"HATA: test {_kod}"

            monkeypatch.setattr(story.runner, "run_capture", _sahte_capture)
            with pytest.raises(HTTPException) as e_map:
                asyncio.run(story._hikaye(["sureklilik", str(FILM), "--json"]))
            assert e_map.value.status_code == beklenen_http
    finally:
        if onceki_brief is None:
            brief_p.unlink(missing_ok=True)
        else:
            brief_p.write_text(onceki_brief, encoding="utf-8")

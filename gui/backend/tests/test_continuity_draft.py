"""Continuity suggestions and shot linking. No real model call (gonder injected or route function patched)."""
import json

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from gui.backend import continuity_draft, guards
from gui.backend.app import app
from gui.backend.routes import projects
from gui.backend.tests.film_root import ORDER_FILM, ROOT

client = TestClient(app)
SHOTS = [{"id": "sc01_sh01", "purpose": "a cup"}, {"id": "sc01_sh02", "purpose": "rain"}]
HAM = {
    "characters": [],
    "locations": [{"id": "Rainy Kitchen", "tarif": "a small kitchen by a rain-streaked window"},
                  {"id": "mutfak", "tarif": "küçük bir mutfak"}],
    "time_of_day": [{"id": "early_morning_rain", "tarif": "grey early morning with steady rain"}],
    "capture_lock": "35mm lens feel, natural light", "grade_lock": "neutral colour, soft contrast",
    "plan_baglari": [{"shot": "sc01_sh01", "location": "rainy_kitchen", "time": "early_morning_rain", "characters": []},
                     {"shot": "uydurma", "location": "x", "time": "", "characters": []}],
}


def _sahte(icerik):
    return lambda govde: {"choices": [{"message": {"content": json.dumps(icerik)}}]}


def test_ids_cleaned_turkish_descriptions_dropped_links_filtered():
    sonuc = continuity_draft.draft_continuity("# Brief\n- Amac: test", SHOTS, gonder=_sahte(HAM))
    oneri = sonuc["oneri"]
    assert oneri["locations"] == {"rainy_kitchen": "a small kitchen by a rain-streaked window"}
    assert any("mutfak" in u for u in sonuc["uyarilar"])
    assert oneri["plan_baglari"] == [{"shot": "sc01_sh01", "location": "rainy_kitchen",
                                      "time": "early_morning_rain", "characters": []}]
    assert oneri["capture_lock"].startswith("35mm")


def test_empty_brief_is_refused():
    with pytest.raises(HTTPException) as e:
        continuity_draft.draft_continuity("  ", SHOTS, gonder=_sahte(HAM))
    assert e.value.status_code == 422


def test_route_unloads_and_links_require_saved_ids(monkeypatch):
    bosalt = []
    monkeypatch.setattr(projects, "draft_continuity", lambda b, s, anlatim="": {"oneri": {}, "uyarilar": []})
    monkeypatch.setattr(projects, "unload_model", lambda: bosalt.append(1))
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)
    assert client.post(f"/api/projects/{ORDER_FILM}/continuity/draft").status_code == 200 and bosalt == [1]

    base = f"/api/projects/{ORDER_FILM}"
    link = {"links": [{"shot": "sc01_sh01", "location": "rainy_kitchen", "time": "", "characters": []}]}
    assert client.put(f"{base}/shots/links", json=link).status_code == 422
    cont = client.get(f"{base}/continuity").json()["continuity"]
    client.put(f"{base}/continuity", json={"continuity": {**cont, "locations": {"rainy_kitchen": "a kitchen"}}})
    r = client.put(f"{base}/shots/links", json=link)
    assert r.status_code == 200 and r.json()["updated"] == ["sc01_sh01"]
    sl = json.loads((ROOT / ORDER_FILM / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    shot = next(s for s in sl["shots"] if s["id"] == "sc01_sh01")
    assert shot["location"] == "rainy_kitchen" and shot["characters"] == []
    assert client.put(f"{base}/shots/links", json={"links": [{"shot": "yok"}]}).status_code == 404


def test_story_text_reaches_the_model_when_present():
    yakala = {}

    def gonder(govde):
        yakala.update(govde)
        return _sahte(HAM)(govde)

    continuity_draft.draft_continuity("# Brief\n- Amac: test", SHOTS, gonder=gonder, anlatim="Yasli balikci denize bakar.")
    kullanici = yakala["messages"][1]["content"]
    assert "STORY" in kullanici and "Yasli balikci" in kullanici
    continuity_draft.draft_continuity("# Brief\n- Amac: test", SHOTS, gonder=gonder)
    assert "STORY" not in yakala["messages"][1]["content"]


def test_route_enriches_each_card_with_its_tab_profile_and_keeps_short_text_on_failure(monkeypatch):
    """"Brief'ten oner" kartlari cikardiktan sonra her birini kendi sekme profiliyle zenginlestirir; hicbir sey kaydetmez."""
    import _kart_oner

    oneri = {"characters": {}, "locations": {"quay": "A stone quay"}, "objects": {}, "time_of_day": {"night": "Night"}, "plan_baglari": []}
    monkeypatch.setattr(projects, "draft_continuity", lambda b, s, anlatim="": {"oneri": oneri, "uyarilar": ["eski uyari"]})
    monkeypatch.setattr(projects, "unload_model", lambda: None)
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)

    def llm(sistem, kullanici, sicaklik, sema):
        if sema != _kart_oner.profil.sema("locations"):
            return []
        en = {a: f"{a} detail" for a, _ in _kart_oner.profil.profil("locations").alanlar}
        return [{"title_tr": "Rıhtım", **en, **{f"{a}_tr": f"tr {v}" for a, v in en.items()}}]
    monkeypatch.setattr(_kart_oner, "yerel_llm", llm)
    onceki = client.get(f"/api/projects/{ORDER_FILM}/continuity").json()["continuity"]
    yanit = client.post(f"/api/projects/{ORDER_FILM}/continuity/draft").json()
    assert "mimari detail" in yanit["oneri"]["locations"]["quay"] and yanit["oneri"]["time_of_day"]["night"] == "Night"
    assert yanit["uyarilar"][0] == "eski uyari" and any(u.startswith("night:") for u in yanit["uyarilar"])
    assert client.get(f"/api/projects/{ORDER_FILM}/continuity").json()["continuity"] == onceki


def test_links_fill_empty_scene_cards_from_screenplay(tmp_path):
    """F23: plan listesi girdisinde sahne kartlari bos; plana baglanan kimlik sahnenin bos alanina da yazilir."""
    base = f"/api/projects/{ORDER_FILM}"
    cont = client.get(f"{base}/continuity").json()["continuity"]
    client.put(f"{base}/continuity", json={"continuity": {**cont, "locations": {"galata": "wet stone street"}}})
    sen = ROOT / ORDER_FILM / "02_senaryo"
    sen.mkdir(parents=True, exist_ok=True)
    (sen / "senaryo.json").write_text(json.dumps({"sahneler": [
        {"id": "s01", "mekan": "", "saat": "", "karakterler": [], "planlar": ["sc01_sh01"]}]}), encoding="utf-8")
    r = client.put(f"{base}/shots/links", json={"links": [{"shot": "sc01_sh01", "location": "galata", "time": "", "characters": []}]})
    assert r.status_code == 200
    sahne = json.loads((sen / "senaryo.json").read_text(encoding="utf-8"))["sahneler"][0]
    assert sahne["mekan"] == "galata"

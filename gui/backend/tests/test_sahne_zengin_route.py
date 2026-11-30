"""POST /story/sahne-zenginlestir: onizleme (yaz=false) hicbir sey yazmaz, yaz=true yalniz bos alanlari doldurur; model sahte."""
from __future__ import annotations

import json
import subprocess
import sys

import pytest
from fastapi.testclient import TestClient

from gui.backend import guards
from gui.backend.app import app
from gui.backend.routes import story
from gui.backend.tests.film_root import ROOT, SCRIPTS

client = TestClient(app)


@pytest.fixture()
def slug(request, monkeypatch):
    ad = "zengin-" + request.node.name.replace("_", "-")[:28]
    subprocess.run([sys.executable, str(SCRIPTS / "film_baslat.py"), ad, "--kok", str(ROOT)], check=True, capture_output=True)
    film = ROOT / ad
    (film / "02_senaryo").mkdir(exist_ok=True)
    (film / "02_senaryo" / "senaryo.json").write_text(json.dumps({"sahneler": [
        {"id": "s01", "no": 1, "baslik": "Galata", "olay": "Marangoz yürür.", "mekan": "", "saat": "", "karakterler": [], "nesneler": [],
         "ses": {"ortam": "", "muzik": "", "efekt": ""}, "detay": True, "zenginlestirildi": False, "planlar": ["p1"]}]}), encoding="utf-8")
    (film / "continuity.json").write_text(json.dumps({"characters": {"marangoz": {"description": "a carpenter", "tr": "Marangoz"}},
                                                      "locations": {"sokak": {"description": "alley", "tr": "Sokak"}}, "time_of_day": {}, "objects": {}}), encoding="utf-8")
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)
    monkeypatch.setattr(story, "unload_model", lambda: None)

    def sahte(film_yolu, gonder=None):
        return {"sahneler": {"s01": {"mekan": "sokak", "saat": "", "karakterler": ["marangoz"], "nesneler": [], "ses": {"ortam": "adım sesleri", "muzik": "", "efekt": ""}}},
                "uyarilar": []}
    monkeypatch.setattr(story._sahne_zengin, "oner", sahte)
    return ad


def _senaryo(slug):
    return json.loads((ROOT / slug / "02_senaryo" / "senaryo.json").read_text(encoding="utf-8"))["sahneler"][0]


def test_onizleme_hicbir_sey_yazmaz(slug):
    r = client.post(f"/api/projects/{slug}/story/sahne-zenginlestir", json={"yaz": False})
    assert r.status_code == 200
    assert r.json()["sahneler"]["s01"]["mekan"] == "sokak" and r.json()["yazildi"] is False
    assert _senaryo(slug)["mekan"] == "" and _senaryo(slug)["zenginlestirildi"] is False


def test_yazma_bos_alanlari_doldurur_ve_isaretler(slug):
    r = client.post(f"/api/projects/{slug}/story/sahne-zenginlestir", json={"yaz": True})
    assert r.status_code == 200 and r.json()["yazildi"] is True and r.json()["guncellenen"] == ["s01"]
    s = _senaryo(slug)
    assert (s["mekan"], s["karakterler"], s["ses"]["ortam"], s["zenginlestirildi"]) == ("sokak", ["marangoz"], "adım sesleri", True)
    assert s["olay"] == "Marangoz yürür."


def test_kimlik_yoksa_422_ve_olmayan_film_404(slug, monkeypatch):
    monkeypatch.undo()
    (ROOT / slug / "continuity.json").write_text(json.dumps({"characters": {}, "locations": {}, "time_of_day": {}, "objects": {}}), encoding="utf-8")
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)
    monkeypatch.setattr(story, "unload_model", lambda: None)
    assert client.post(f"/api/projects/{slug}/story/sahne-zenginlestir", json={"yaz": False}).status_code == 422
    assert client.post("/api/projects/yok-boyle-film/story/sahne-zenginlestir", json={}).status_code == 404

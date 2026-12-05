"""E-02: katman güncelleme ve silme sunucuda tek oku-değiştir-yaz adımıdır; aradaki bus, ducking yazımları kaybolmaz."""
from __future__ import annotations

import json
import subprocess
import sys

import pytest
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.tests.film_root import ROOT, SCRIPTS

client = TestClient(app)
SLUG = "mix-katman-ucu"
LAYERS = [
    {"file": "06_ses/vo/a.wav", "at": 1, "gain_db": -3, "bus": "dialogue", "fade_in": 0.5},
    {"file": "06_ses/sfx/b.wav", "at": 4, "gain_db": -6, "bus": "effects", "trim": 2},
]


@pytest.fixture()
def plan():
    film = ROOT / SLUG
    if not film.exists():
        subprocess.run([sys.executable, str(SCRIPTS / "film_baslat.py"), SLUG, "--kok", str(ROOT)], check=True, capture_output=True)
    for rel in ("06_ses/vo/a.wav", "06_ses/sfx/b.wav", "06_ses/sfx/c.wav"):
        (film / rel).parent.mkdir(parents=True, exist_ok=True)
        (film / rel).write_bytes(b"RIFF")
    path = film / "06_ses" / "mix" / "mix.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"sure": 30, "katmanlar": LAYERS}), encoding="utf-8")
    return path


def _plan(path):
    return json.loads(path.read_text(encoding="utf-8"))


def _katman(body):
    return client.patch(f"/api/projects/{SLUG}/audio/mix-plan/katman", json=body)


def test_katman_yazimi_bus_yazimini_korur(plan):
    # Proxy'nin eski yolu: önce planı okur, arada kanal yazımı olur, sonra eski planla katmanı yazar.
    assert client.patch(f"/api/projects/{SLUG}/audio/mix-plan/bus/music", json={"gain_db": -4}).status_code == 200
    r = _katman({"index": 0, "file": "06_ses/vo/a.wav", "at": 2, "bus": "dialogue"})
    assert r.status_code == 200, r.text
    sonuc = _plan(plan)
    assert sonuc["bus_durum"]["music"]["gain_db"] == -4
    assert sonuc["katmanlar"][0] == {**LAYERS[0], "at": 2}
    assert r.json()["audio"]["mix_plan"]["katmanlar"][0]["at"] == 2


def test_silme_ducking_korunur(plan):
    assert client.patch(f"/api/projects/{SLUG}/audio/mix-plan/ducking", json={"acik": True}).status_code == 200
    r = _katman({"index": 0, "file": "06_ses/vo/a.wav", "sil": True})
    assert r.status_code == 200, r.text
    sonuc = _plan(plan)
    assert sonuc["katmanlar"] == [LAYERS[1]]
    assert sonuc["ducking"]["acik"] is True


def test_ekleme_ve_trim(plan):
    r = _katman({"index": None, "file": "06_ses/sfx/c.wav", "at": 3, "gain_db": -2, "bus": "effects", "trim": 1.5})
    assert r.status_code == 200, r.text
    assert _plan(plan)["katmanlar"][2] == {"file": "06_ses/sfx/c.wav", "at": 3, "gain_db": -2, "bus": "effects", "trim": 1.5}
    _katman({"index": 1, "file": "06_ses/sfx/b.wav", "at": 4, "bus": "effects", "trim": 0})
    assert "trim" not in _plan(plan)["katmanlar"][1]
    _katman({"index": 0, "file": "06_ses/vo/a.wav", "at": 5, "bus": "dialogue"})
    assert _plan(plan)["katmanlar"][0]["fade_in"] == 0.5


@pytest.mark.parametrize("body,durum", [
    ({"index": 0, "file": "06_ses/sfx/b.wav", "sil": True}, 409),
    ({"index": 7, "file": "06_ses/vo/a.wav", "at": 1, "bus": "dialogue"}, 409),
    ({"index": None, "file": "06_ses/sfx/yok.wav", "at": 1, "gain_db": 0, "bus": "effects"}, 422),
    ({"index": None, "file": "01_senaryo/x.wav", "at": 1, "gain_db": 0, "bus": "effects"}, 422),
    ({"index": None, "file": "06_ses/sfx/c.wav", "at": 1, "bus": "effects"}, 422),
    ({"index": 0, "file": "06_ses/vo/a.wav", "at": 1, "bus": "master"}, 422),
])
def test_gecersiz_ve_bayat_istek_yazmaz(plan, body, durum):
    once = plan.read_text(encoding="utf-8")
    assert _katman(body).status_code == durum
    assert plan.read_text(encoding="utf-8") == once

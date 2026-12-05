"""Faz 4 miks plani uclari: ducking, ana cikis kanali (master), dinleme profili, stem URL ve seviye serisi."""
import json

import pytest
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.tests.film_root import LEGACY_FILM, ROOT

client = TestClient(app)
FILM = ROOT / LEGACY_FILM
MIX = FILM / "06_ses" / "mix" / "mix.json"
API = f"/api/projects/{LEGACY_FILM}/audio"
KATMAN = {"file": "06_ses/sfx/a.wav", "at": 0.0, "bus": "music"}


@pytest.fixture(autouse=True)
def temiz():
    onceki = MIX.read_text(encoding="utf-8") if MIX.exists() else None
    MIX.parent.mkdir(parents=True, exist_ok=True)
    MIX.write_text(json.dumps({"sure": None, "katmanlar": [KATMAN]}), encoding="utf-8")
    yield
    if onceki is None:
        MIX.unlink(missing_ok=True)
    else:
        MIX.write_text(onceki, encoding="utf-8")


def _plan():
    return json.loads(MIX.read_text(encoding="utf-8"))


# ---------------------------------------------------------------- ducking
def test_ducking_yazilir_varsayilanlar_dolar_katmanlar_korunur():
    r = client.patch(f"{API}/mix-plan/ducking", json={"acik": True, "duck_db": 12})
    assert r.status_code == 200, r.text
    assert r.json()["ducking"] == {"acik": True, "duck_db": 12.0, "attack_ms": 20.0, "release_ms": 400.0, "esik": 0.03}
    plan = _plan()
    assert plan["katmanlar"] == [KATMAN]
    assert r.json()["audio"]["mix_plan"]["ducking"]["acik"] is True


def test_ducking_kismi_guncelleme_onceki_alanlari_korur():
    client.patch(f"{API}/mix-plan/ducking", json={"acik": True, "release_ms": 800})
    r = client.patch(f"{API}/mix-plan/ducking", json={"acik": False})
    assert r.json()["ducking"]["release_ms"] == 800.0 and r.json()["ducking"]["acik"] is False


@pytest.mark.parametrize("govde", [{"duck_db": 0.5}, {"duck_db": 31}, {"attack_ms": 0}, {"release_ms": 6000}, {"esik": 2}])
def test_ducking_sinir_disi_422_ve_dosya_degismez(govde):
    assert client.patch(f"{API}/mix-plan/ducking", json=govde).status_code == 422
    assert "ducking" not in _plan()


# ---------------------------------------------------------------- ana cikis kanali (master)
def test_master_kanal_seviye_ve_sessiz_yazilir_solo_alani_yok():
    r = client.patch(f"{API}/mix-plan/bus/master", json={"gain_db": -2.5})
    assert r.status_code == 200, r.text
    assert _plan()["bus_durum"]["master"] == {"gain_db": -2.5, "mute": False}
    client.patch(f"{API}/mix-plan/bus/master", json={"mute": True})
    assert _plan()["bus_durum"]["master"] == {"gain_db": -2.5, "mute": True}
    assert _plan()["katmanlar"] == [KATMAN]


def test_master_kanalda_solo_422():
    assert client.patch(f"{API}/mix-plan/bus/master", json={"solo": True}).status_code == 422
    assert "bus_durum" not in _plan()


def test_master_kanal_sinir_disi_422():
    assert client.patch(f"{API}/mix-plan/bus/master", json={"gain_db": 13}).status_code == 422

"""Skor ve ses HUB ekrani: dosya bazli dalga formu ve kanal (bus) seviye / sessiz / solo durumu."""
import json
import math
import struct
import wave

import pytest
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.tests.film_root import LEGACY_FILM, ROOT

client = TestClient(app)
FILM = ROOT / LEGACY_FILM
MIX = FILM / "06_ses" / "mix" / "mix.json"
WAV_REL = "06_ses/sfx/dalga_test.wav"
API = f"/api/projects/{LEGACY_FILM}/audio"


def _sinus_yaz(yol, sure_s=0.5, hz=440, sr=22050):
    yol.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(yol), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(b"".join(struct.pack("<h", int(12000 * math.sin(2 * math.pi * hz * i / sr))) for i in range(int(sr * sure_s))))


@pytest.fixture(autouse=True)
def temiz():
    onceki = MIX.read_text(encoding="utf-8") if MIX.exists() else None
    MIX.parent.mkdir(parents=True, exist_ok=True)
    MIX.write_text(json.dumps({"sure": None, "katmanlar": [{"file": WAV_REL, "at": 1.0, "gain_db": -3, "bus": "music"}]}), encoding="utf-8")
    _sinus_yaz(FILM / WAV_REL)
    yield
    (FILM / WAV_REL).unlink(missing_ok=True)
    if onceki is None:
        MIX.unlink(missing_ok=True)
    else:
        MIX.write_text(onceki, encoding="utf-8")


def test_dosya_bazli_dalga_formu_zarf_ve_sure_doner():
    r = client.get(f"{API}/waveform", params={"rel_path": WAV_REL, "points": 60})
    assert r.status_code == 200
    d = r.json()
    assert d["rel_path"] == WAV_REL
    assert len(d["energy_curve"]) == 60 and max(d["energy_curve"]) == 1.0
    assert d["duration_s"] == pytest.approx(0.5, abs=0.02)


def test_dalga_formu_proje_disi_yolu_reddeder_ve_olmayan_dosyada_404_verir():
    assert client.get(f"{API}/waveform", params={"rel_path": "../yeni-film/STATE.md"}).status_code == 403
    assert client.get(f"{API}/waveform", params={"rel_path": "06_ses/sfx/yok.wav"}).status_code == 404


def test_kanal_durumu_yazilir_okunur_ve_katmanlar_korunur():
    r = client.patch(f"{API}/mix-plan/bus/music", json={"gain_db": -6, "mute": True})
    assert r.status_code == 200
    plan = client.get(API).json()["mix_plan"]
    assert plan["bus_durum"]["music"] == {"gain_db": -6.0, "mute": True, "solo": False}
    assert plan["katmanlar"] == [{"file": WAV_REL, "at": 1.0, "gain_db": -3, "bus": "music"}]


def test_kanal_durumu_kismi_guncelleme_diger_alanlari_korur():
    client.patch(f"{API}/mix-plan/bus/music", json={"gain_db": -6})
    client.patch(f"{API}/mix-plan/bus/dialogue", json={"solo": True})
    r = client.patch(f"{API}/mix-plan/bus/music", json={"mute": True})
    durum = r.json()["audio"]["mix_plan"]["bus_durum"]
    assert durum["music"] == {"gain_db": -6.0, "mute": True, "solo": False}
    assert durum["dialogue"] == {"gain_db": 0.0, "mute": False, "solo": True}


@pytest.mark.parametrize("gain", [-60.1, 12.5])
def test_kanal_seviyesi_sinir_disinda_422(gain):
    assert client.patch(f"{API}/mix-plan/bus/music", json={"gain_db": gain}).status_code == 422
    assert "bus_durum" not in json.loads(MIX.read_text(encoding="utf-8"))


def test_bilinmeyen_kanal_404():
    assert client.patch(f"{API}/mix-plan/bus/davul", json={"mute": True}).status_code == 404

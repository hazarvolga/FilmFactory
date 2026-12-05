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


# ---------------------------------------------------------------- dinleme profili (yalniz onizleme)
def _sahte_capture(monkeypatch, cikti: str = "", kod: int = 0):
    from gui.backend.routes import audio as audio_route
    cagrilar: list[tuple[str, list[str]]] = []

    async def run_capture(komut, argv, timeout=None):
        cagrilar.append((komut, list(argv)))
        return kod, cikti, "" if kod == 0 else "hata"
    monkeypatch.setattr(audio_route.runner, "run_capture", run_capture)
    return cagrilar


def test_dinleme_profili_yazilir_ve_bilinmeyen_422():
    r = client.patch(f"{API}/mix-plan/dinleme-profili", json={"profil": "telefon"})
    assert r.status_code == 200 and r.json()["dinleme_profili"] == "telefon"
    assert _plan()["dinleme_profili"] == "telefon" and _plan()["katmanlar"] == [KATMAN]
    assert client.patch(f"{API}/mix-plan/dinleme-profili", json={"profil": "arac"}).status_code == 422
    assert _plan()["dinleme_profili"] == "telefon"


def test_onizleme_sinema_miks_onizle_cagirir(monkeypatch):
    cagrilar = _sahte_capture(monkeypatch, cikti=json.dumps({"profil": "tv"}))
    r = client.post(f"{API}/preview", json={"profil": "tv"})
    assert r.status_code == 200, r.text
    assert cagrilar == [("miks", ["onizle", str(FILM.resolve()), "--profil", "tv"])]
    d = r.json()
    assert d["rel_path"] == "06_ses/onizleme/tv.wav"
    assert d["url"] == f"/api/media/{LEGACY_FILM}/06_ses/onizleme/tv.wav"


def test_onizleme_profilsiz_plan_profilini_kullanir(monkeypatch):
    cagrilar = _sahte_capture(monkeypatch, cikti=json.dumps({"profil": "kulaklik"}))
    r = client.post(f"{API}/preview", json={})
    assert cagrilar[0][1] == ["onizle", str(FILM.resolve())]
    assert r.json()["profil"] == "kulaklik"


def test_onizleme_gecersiz_profil_ve_proje_disi_kaynak(monkeypatch):
    cagrilar = _sahte_capture(monkeypatch)
    assert client.post(f"{API}/preview", json={"profil": "arac"}).status_code == 422
    assert client.post(f"{API}/preview", json={"kaynak_rel_path": "../yeni-film/x.wav"}).status_code == 403
    assert cagrilar == []


def test_onizleme_skill_hatasi_400(monkeypatch):
    _sahte_capture(monkeypatch, kod=1)
    assert client.post(f"{API}/preview", json={"profil": "tv"}).status_code == 400


def test_audio_onizleme_dosyalarini_listeler():
    d = FILM / "06_ses" / "onizleme"
    d.mkdir(parents=True, exist_ok=True)
    (d / "telefon.wav").write_bytes(b"RIFF")
    try:
        liste = client.get(API).json()["onizlemeler"]
        assert {"profil": "telefon", "rel_path": "06_ses/onizleme/telefon.wav",
                "url": f"/api/media/{LEGACY_FILM}/06_ses/onizleme/telefon.wav"} in liste
    finally:
        (d / "telefon.wav").unlink()


# ---------------------------------------------------------------- canli VU: stem URL ve seviye serisi
def test_stemler_oynatilabilir_url_ve_kanal_verir():
    d = FILM / "06_ses" / "stems"
    d.mkdir(parents=True, exist_ok=True)
    (d / "DX.wav").write_bytes(b"RIFF")
    try:
        stem = next(s for s in client.get(API).json()["stems"] if s["name"] == "DX.wav")
        assert stem == {"name": "DX.wav", "rel_path": "06_ses/stems/DX.wav",
                        "url": f"/api/media/{LEGACY_FILM}/06_ses/stems/DX.wav", "bus": "dialogue"}
        assert client.get(stem["url"]).status_code == 200
    finally:
        (d / "DX.wav").unlink()


def test_seviye_serisi_sinema_miks_seviye_ile(monkeypatch):
    d = FILM / "06_ses" / "stems"
    d.mkdir(parents=True, exist_ok=True)
    (d / "MX.wav").write_bytes(b"RIFF")
    nokta = [{"t": 0.1, "m": -20.0, "s": None}]
    cagrilar = _sahte_capture(monkeypatch, cikti=json.dumps({"sure": 0.1, "aralik_sn": 0.1, "birim": "LUFS", "noktalar": nokta}))
    try:
        r = client.get(f"{API}/levels", params={"rel_path": "06_ses/stems/MX.wav", "points": 120})
        assert r.status_code == 200, r.text
        assert r.json() == {"rel_path": "06_ses/stems/MX.wav", "sure": 0.1, "aralik_sn": 0.1, "birim": "LUFS", "noktalar": nokta}
        assert cagrilar == [("miks", ["seviye", str((d / "MX.wav").resolve()), "--nokta", "120"])]
    finally:
        (d / "MX.wav").unlink()


def test_seviye_sorgu_dogrulayicilari(monkeypatch):
    cagrilar = _sahte_capture(monkeypatch)
    assert client.get(f"{API}/levels", params={"rel_path": "../yeni-film/STATE.md"}).status_code == 403
    assert client.get(f"{API}/levels", params={"rel_path": "06_ses/stems/yok.wav"}).status_code == 404
    assert client.get(f"{API}/levels", params={"rel_path": "06_ses/stems/yok.wav", "points": 10}).status_code == 422
    assert client.get(f"{API}/levels").status_code == 422
    assert cagrilar == []

"""Pilot: karakter baglama ve sekans adimi basarisizsa uyari yazip devam eder; baglanti uyarilari pilotu durdurmaz."""
import json
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import oto  # noqa: E402


def _film(tmp_path):
    film = tmp_path / "arka"
    (film / "02_senaryo").mkdir(parents=True)
    (film / "02_senaryo" / "senaryo.json").write_text(json.dumps({"son_gecis": 2, "sahneler": [{"id": "s01", "detay": True}]}),
                                                      encoding="utf-8")
    return film


def test_sekans_ve_karakter_bagla_hatasi_pilotu_durdurmaz(tmp_path, monkeypatch):
    film = _film(tmp_path)
    _senaryo(film, 6)       # pilot sekans-oner'i yalniz 6+ sahnede calistirir
    monkeypatch.setattr(oto, "_dogrudan_yol", lambda f: (False, ""))
    cagri = []

    def runner(komut, args):
        cagri.append(args[0])
        if args[0] in ("karakter-bagla", "sekans-oner"):
            return 1, "", "bozuk senaryo"
        return 0, "{}", ""
    uyarilar = []
    hata = oto._durak1_adim_yurut(film, "senaryo", "hazir", runner, [], uyarilar)
    assert hata is None
    assert cagri[-1] == "onayla"
    assert sum("bozuk senaryo" in u for u in uyarilar) == 2


def test_baglanti_uyarilari_pilotu_durdurmaz_ve_listelenir(tmp_path):
    film = _film(tmp_path)
    _senaryo(film, 6)       # sekans_yok uyarisi yalniz pilotun perde yazdigi uzunlukta
    cikti = {"eksik_kayit": [], "sayilar": {"plan": 0},
             "olasi_kopyalar": {"ciftler": [{"grup": "time_of_day", "kimlikler": ["aksam", "evening"], "neden": "ayni saat dilimi"}],
                                "plan_kimligi": [{"grup": "objects", "kimlik": "sc01_sh01"}]},
             "baglanmamis_karakter": {"s01": ["husnu_usta"]}, "sekans_yok": True}

    def runner(komut, args):
        return 0, json.dumps(cikti) if args[0] == "baglanti" else "", ""
    uyarilar = []
    assert oto._baglanti_yurut(film, runner, [], uyarilar) is None
    metin = " ".join(uyarilar)
    assert "aksam" in metin and "evening" in metin and "sc01_sh01" in metin
    assert "husnu_usta" in metin and "karakter-bagla" in metin
    assert "sekans" in metin.lower()
    assert oto._oto_oku(film)["baglanti_tamam"] is True


def _senaryo(film, n):
    (film / "02_senaryo" / "senaryo.json").write_text(
        json.dumps({"son_gecis": 2, "sahneler": [{"id": f"s{i:02d}", "detay": True} for i in range(1, n + 1)]}), encoding="utf-8")


def _kos(film, monkeypatch):
    monkeypatch.setattr(oto, "_dogrudan_yol", lambda f: (False, ""))
    cagri, uyarilar = [], []

    def runner(komut, args):
        cagri.append(args[0])
        return 0, "{}", ""
    assert oto._durak1_adim_yurut(film, "senaryo", "hazir", runner, [], uyarilar) is None
    return cagri, uyarilar


def test_pilot_alti_sahneden_azsa_sekans_yazmaz_tek_uyari(tmp_path, monkeypatch):
    film = _film(tmp_path)
    _senaryo(film, 5)
    cagri, uyarilar = _kos(film, monkeypatch)
    assert "sekans-oner" not in cagri and "karakter-bagla" in cagri and cagri[-1] == "onayla"
    assert sum("sekans" in u.lower() for u in uyarilar) == 1


def test_pilot_alti_sahne_ve_ustunde_sekans_yazar(tmp_path, monkeypatch):
    film = _film(tmp_path)
    _senaryo(film, 6)
    cagri, uyarilar = _kos(film, monkeypatch)
    assert "sekans-oner" in cagri and not uyarilar


def test_kisa_filmde_sekans_yok_uyarisi_tekrarlanmaz(tmp_path):
    film = _film(tmp_path)
    _senaryo(film, 4)
    cikti = json.dumps({"sekans_yok": True})
    assert oto._baglanti_uyarilari(cikti, film) == []
    _senaryo(film, 6)
    assert len(oto._baglanti_uyarilari(cikti, film)) == 1

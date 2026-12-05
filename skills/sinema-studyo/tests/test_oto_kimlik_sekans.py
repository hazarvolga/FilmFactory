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

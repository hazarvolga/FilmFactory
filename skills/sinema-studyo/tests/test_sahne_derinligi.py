"""B14: bos sahne derinligi (deger_degisimi/mizansen/blocking/chion_ses) baglanti ve gramerde uyari verir; dolu sahne vermez."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _gramer  # noqa: E402
import _senaryo  # noqa: E402


def _dolu():
    return {"giris": "umut", "cikis": "korku", "kutuplasma": "+/-", "alan_derinligi": "derin", "isik_kontrasti": "yuksek",
            "kompozisyon_notu": "diyagonal", "ozne_hareketi": "ilerler", "kamera_iliskisi": "takip", "eksen_180": "sol",
            "diegetik": "dalga", "non_diegetik": "org", "akuzmatik": "ses", "synchresis_ani": "carpma", "eklenen_deger": "gerilim"}


def _sahne(no, dolu):
    d = _dolu() if dolu else {}
    return {"id": f"sc{no}", "no": no, "baslik": "s", "detay": True,
            "deger_degisimi": {k: d.get(k, "") for k in ("giris", "cikis", "kutuplasma")},
            "mizansen": {k: d.get(k, "") for k in ("alan_derinligi", "isik_kontrasti", "kompozisyon_notu")},
            "blocking": {k: d.get(k, "") for k in ("ozne_hareketi", "kamera_iliskisi", "eksen_180")},
            "chion_ses": {k: d.get(k, "") for k in ("diegetik", "non_diegetik", "akuzmatik", "synchresis_ani", "eklenen_deger")},
            "ses": {"ortam": "x"}}


def _film(tmp_path, sahneler):
    film = tmp_path / "f"
    (film / "02_senaryo").mkdir(parents=True)
    (film / "03_previz").mkdir()
    (film / "02_senaryo" / "senaryo.json").write_text(json.dumps({"sahneler": sahneler}), encoding="utf-8")
    return film


def test_bos_derinlik_baglantida_uyari(tmp_path):
    film = _film(tmp_path, [_sahne(1, False), _sahne(2, True)])
    b = _senaryo.baglanti(film)
    assert "sc1" in b["derinlik_eksik"] and "sc2" not in b["derinlik_eksik"]
    assert "deger_degisimi.giris" in b["derinlik_eksik"]["sc1"]
    assert len(b["derinlik_uyarilari"]) == 1 and "SAHNE_DERINLIGI_BOS" in b["derinlik_uyarilari"][0]


def test_dolu_sahne_uyari_vermez(tmp_path):
    film = _film(tmp_path, [_sahne(1, True)])
    assert _senaryo.baglanti(film)["derinlik_eksik"] == {}
    assert _gramer.sahne_derinligi_uyarilari(film) == []


def test_denetle_v3_kodu(tmp_path):
    film = _film(tmp_path, [_sahne(1, False)])
    kodlar = [b["kod"] for b in _gramer.denetle_v3(film, stres=False)]
    assert "sahne_derinligi" in kodlar


def test_detaysiz_sahne_denetlenmez():
    assert _gramer.sahne_derinlik_eksikleri({"id": "sc1"}) == []


def test_detay_uretiminde_bos_ise_yeniden_istenir():
    ids = {"karakterler": [], "mekan": [], "saat": [], "nesneler": []}
    cagri = []

    def gonder(g):
        cagri.append(g)
        ic = {"olay": "x", "sure_sn": 3}
        if len(cagri) > 1:
            ic.update({k: {a: "dolu" for a in al} for k, al in _gramer.DERINLIK_ALANLARI.items()})
        return {"choices": [{"message": {"content": json.dumps(ic)}}]}

    s, _ = _senaryo.sahne_detay_uret({"no": 1, "baslik": "b", "ozet": "o"}, [{"no": 1, "baslik": "b"}], "sin", "", ids, "", gonder=gonder)
    assert len(cagri) == 2 and not _gramer.sahne_derinlik_eksikleri({**s, "detay": True})

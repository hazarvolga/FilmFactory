"""Faz 1.5a: H3 lisans kapisi pilot basinda degil, ilk H3 cekiminden hemen once durdurur.

Lisans yoksa on-hazirlik, hikaye ve storyboard ilerler; cekim adiminda pilot `bekliyor` olur, neden
"H3 lisansı kabul edilmedi". Lisans asla otomatik gecmez: kod lisansi yazmaz, yalniz bekler."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import _adim_durumu  # noqa: E402
import _uretim_kapilari  # noqa: E402
import pilot  # noqa: E402
from test_pilot import SIRA, SahteHat, film  # noqa: E402,F401


def test_lisans_yoksa_pilot_basta_durmaz_on_hazirlik_ilerler(monkeypatch, film):  # noqa: F811
    hat = SahteHat(lisans=True).bagla(monkeypatch)
    r = pilot.yurut(film)
    assert r["pilot"]["durum"] != "hata"
    assert hat.cagrilar and "cekim" not in hat.cagrilar


def test_lisans_yoksa_cekim_adiminda_bekler_hata_degil(monkeypatch, film):  # noqa: F811
    onceki = {a: "gecti" for a in SIRA[:SIRA.index("cekim")]}
    hat = SahteHat(baslangic=onceki, lisans=True).bagla(monkeypatch)
    r = pilot.yurut(film)
    p = r["pilot"]
    assert p["durum"] == "bekliyor" and p["son_hata"] is None
    assert p["adim"] == "cekim"
    assert "H3 lisansı kabul edilmedi" in p["bekleme_nedeni"]
    assert hat.cagrilar == ["cekim"]                 # inceleme I1: H3 disi kalemler kosar, H3 cekimi lisans bekler
    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    assert sl["h3_lisans_kabul"] is True             # fikstur; kod lisansi degistirmedi


def _sl(film, **ek):  # noqa: F811
    yol = film / "03_previz" / "shotlist.json"
    sl = json.loads(yol.read_text(encoding="utf-8"))
    yol.write_text(json.dumps({**sl, **ek}), encoding="utf-8")


def _h3_maddesi(film):  # noqa: F811
    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    return next(m for m in _uretim_kapilari._production_gate(film, sl)["maddeler"] if m["id"] == "h3_lisans")


def test_yalniz_lisans_eksikse_kapi_maddesi_ertelenebilir(film):  # noqa: F811
    _sl(film, h3_lisans_kabul=False)
    m = _h3_maddesi(film)
    assert m["durum"] == "blok" and m.get("ertelenebilir") is True
    _sl(film, h3_lisans_kabul=False, territory="")
    assert not _h3_maddesi(film).get("ertelenebilir")          # bolge eksigi ertelenmez


def test_ertelenebilir_kapi_adimi_onay_bekler_kaldi_degil():
    assert _adim_durumu._ham_kapi({"durum": "blok", "detay": "x", "ertelenebilir": True})[0] == "onay_bekliyor"
    assert _adim_durumu._ham_kapi({"durum": "blok", "detay": "x"})[0] == "kaldi"


def test_pilot_bolge_lisans_adimini_lisans_eksikse_gecer(film):  # noqa: F811
    _sl(film, h3_lisans_kabul=False)
    assert "bolge_lisans" in pilot._gecilmis_film(film, {})
    omurga = _adim_durumu.hesapla(film, gecilmis=pilot._gecilmis_film(film, {}))
    bl = next(a for a in omurga["adimlar"] if a["id"] == "bolge_lisans")
    assert bl["durum"] == "onay_bekliyor" and omurga["siradaki"] != "bolge_lisans"
    _sl(film, h3_lisans_kabul=True)
    assert "bolge_lisans" not in pilot._gecilmis_film(film, {})

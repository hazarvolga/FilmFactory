"""Zengin tarif (Kalyon 'AMAT'ta neden iyiydi' olcumu, 28.11): ayni yerel model AMAT'in ~120 kelimelik istemiyle inandirici kalyon cizdi,
bizim 9 kelimelik tarifle maket cizdi. Kok neden: sureklilik istemi 'short, max 25 words' diyordu.
Kritik nesne (tasit, yapi, silah, donem_esya) icin 30-60 kelimelik gorsel sartname; yapi karti yalniz YAPI; mevcut tarifi zenginlestirme.
"""
import json
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _sureklilik as su  # noqa: E402
import _yapi  # noqa: E402

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32
ZENGIN = ("colossal pitch-black three-masted 17th-century Ottoman war galleon with 58 gun ports, tall straight wooden masts, "
          "clean symmetrical square rigging, billowed dark reefed sails, a high carved stern castle with warm glowing lanterns, "
          "dark oak hull with a long bowsprit")


def _kelime(m):
    return len(m.split())


def test_istem_kritik_nesne_icin_zengin_sartname_ister_digerleri_kisa():
    assert "30 to 60 words" in su.SISTEM and "tasit, yapi, silah or donem_esya" in su.SISTEM
    for kelime in ("counts", "colours", "materials", "silhouette"):
        assert kelime in su.SISTEM
    assert "max 25 words" in su.SISTEM                              # sicradan nesne, karakter, mekan kisa kalir


def test_oner_yeterli_token_butcesi_ister():
    gorulen = {}

    def gonder(govde):
        gorulen.update(govde)
        return {"choices": [{"message": {"content": json.dumps({
            "characters": [], "locations": [], "objects": [{"id": "galyon", "tarif": ZENGIN, "tur": "tasit"}], "time_of_day": [],
            "capture_lock": "", "grade_lock": "", "plan_baglari": []})}}]}

    r = su.oner("# Brief\n- Amac: kalyon", [], gonder=gonder)
    assert gorulen["max_tokens"] >= 2200
    assert r["oneri"]["objects"]["galyon"] == ZENGIN and _kelime(ZENGIN) >= 30       # uzun tarif kesilmez


def _gonder_tarif(metin):
    return lambda g: {"choices": [{"message": {"content": json.dumps({"tarif": metin})}}]}


def test_zenginlestir_ingilizce_30_60_kelime_ve_baglam():
    gorulen = {}

    def gonder(govde):
        gorulen.update(govde)
        return _gonder_tarif(ZENGIN)(govde)

    m = su.zenginlestir("galyon", "Three-masted, square-rigged 17th-century Ottoman galleon", tur="tasit",
                        yapi=[{"ad": "masts", "deger": "three masts"}], gonder=gonder)
    assert m == ZENGIN and 30 <= _kelime(m) <= 90
    istem = json.dumps(gorulen["messages"], ensure_ascii=False)
    assert "Three-masted, square-rigged" in istem and "masts: three masts" in istem        # mevcut tarif ve yapi karti baglam
    assert gorulen["max_tokens"] >= 400


def test_zenginlestir_turkce_ya_da_cok_kisa_yaniti_reddeder():
    with pytest.raises(su.OneriHatasi) as e:
        su.zenginlestir("g", "ship", gonder=_gonder_tarif("üç direkli büyük kalyon " * 8))
    assert e.value.kod == 502
    with pytest.raises(su.OneriHatasi):
        su.zenginlestir("g", "ship", gonder=_gonder_tarif("a big ship"))                   # < 15 kelime
    with pytest.raises(su.OneriHatasi) as e:
        su.zenginlestir("g", "ship", gonder=lambda g: (_ for _ in ()).throw(OSError("kapali")))
    assert e.value.kod == 503


def test_kelime_sayisi():
    assert su.tarif_kelime("a b c") == 3 and su.tarif_kelime("") == 0 and su.tarif_kelime({"description": "x y"}) == 2


# ------------------------------------------------------------------ yapi karti: yalniz yapi
def test_kart_uret_istemi_yalniz_yapi_ister(tmp_path):
    gorulen = {}

    def gonder(govde):
        gorulen.update(govde)
        return {"choices": [{"message": {"content": json.dumps({"ogeler": [{"ad": "masts", "deger": "three masts"}]})}}]}

    p = tmp_path / "g.png"
    p.write_bytes(PNG)
    _yapi.kart_uret("g", "galleon", {}, p, gonder=gonder)
    metin = json.dumps(gorulen["messages"], ensure_ascii=False).lower()
    assert "only structure" in metin and "never" in metin
    for sahne in ("smoke", "weather", "flag", "lighting"):
        assert sahne in metin                                                                  # yasak liste istemde acik


def test_kart_uret_sahne_maddelerini_eler(tmp_path):
    p = tmp_path / "g.png"
    p.write_bytes(PNG)
    ham = [{"ad": "masts", "deger": "three tall masts"}, {"ad": "battle_scene", "deger": "surrounded by sea spray and smoke"},
           {"ad": "crowning_flag", "deger": "red flag flying from the mainmast"}, {"ad": "hull", "deger": "high dark wooden hull"},
           {"ad": "sky", "deger": "stormy clouds above"}, {"ad": "gunports", "deger": "visible gun ports along the side"}]
    kart = _yapi.kart_uret("g", "galleon", {}, p, gonder=lambda g: {"choices": [{"message": {"content": json.dumps({"ogeler": ham})}}]})
    assert [o["ad"] for o in kart] == ["masts", "hull", "gunports"]


def test_kart_uret_hepsi_sahneyse_hata(tmp_path):
    p = tmp_path / "g.png"
    p.write_bytes(PNG)
    ham = [{"ad": "weather", "deger": "heavy rain"}, {"ad": "lighting", "deger": "lightning flashes"}]
    with pytest.raises(ValueError):
        _yapi.kart_uret("g", "galleon", {}, p, gonder=lambda g: {"choices": [{"message": {"content": json.dumps({"ogeler": ham})}}]})


def test_yonetmen_karti_sahne_sozcugu_icerse_elenmez():
    # yonetmenin elle yazdigi madde sessizce atilmaz (suzgec yalniz model ciktisina uygulanir)
    assert _yapi.kart_dogrula([{"ad": "flag", "deger": "red flag on the mainmast"}]) == [{"ad": "flag", "deger": "red flag on the mainmast"}]

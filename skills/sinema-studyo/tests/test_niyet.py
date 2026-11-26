"""sinema-studyo niyet karti modeli testleri (_niyet.py)."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _niyet  # noqa: E402
from yardimci import GECERLI, _film, _kart  # noqa: E402


def test_gecerli_kart_sorunsuz():
    assert _niyet.kart_sorunu(_kart(plan_turu="darbe")) == ""


@pytest.mark.parametrize("alan, deger", [("plan_turu", "patlama"), ("kesilemez", "evet"), ("soz", "  ")])
def test_sema_disi_kart_reddedilir(alan, deger):
    assert alan in _niyet.kart_sorunu({**_kart(), alan: deger})


def test_kart_yaz_yalniz_o_planin_niyetini_degistirir(tmp_path):
    film = _film(tmp_path, shots=["a", "b"])
    yol = film / "03_previz/shotlist.json"
    once = json.loads(yol.read_text())
    _niyet.kart_yaz(film, "a", _kart())
    sonra = json.loads(yol.read_text())
    assert sonra["shots"][1] == once["shots"][1]
    assert sonra["shots"][0]["niyet"]["soz"] == _kart()["soz"]


def test_olmayan_plana_kart_yazilmaz(tmp_path):
    with pytest.raises(SystemExit):
        _niyet.kart_yaz(_film(tmp_path, shots=["a"]), "yok", _kart())


def test_niyeti_olmayan_plan_none_doner(tmp_path):
    assert _niyet.kart_oku(_film(tmp_path, shots=["a"]), "a") is None


def test_ozet_kaynak_ve_duzeltmeden_etkilenmez():
    k = _kart()
    assert _niyet.icerik_ozeti(k) == _niyet.icerik_ozeti(
        {**k, "kaynak": {}, "duzeltmeler": ["x"], "an": {"sn": 1}})


def test_ozet_icerik_degisince_degisir():
    assert _niyet.icerik_ozeti(_kart()) != _niyet.icerik_ozeti(_kart(asil_an="baska"))


def test_duzeltme_sozu_korur_ve_girdiyi_degistirmez():
    k = _kart()
    y = _niyet.duzeltme_ekle(k, "çekiç daha yukarıdan", {"baslangic": "çekiç tepede"}, "yonetmen")
    assert y["soz"] == k["soz"] and k["duzeltmeler"] == [] and y["kaynak"]["baslangic"] == "yonetmen"


def test_yeni_kart_kaynagi_alanlara_isler():
    k = _niyet.yeni_kart("Kapı çarpar.", GECERLI, "model")
    assert k["soz"] == "Kapı çarpar." and k["en"] == GECERLI["en"] and k["duzeltmeler"] == []
    assert set(k["kaynak"]) == set(_niyet.KART_ALANLARI)
    assert set(k["kaynak"].values()) == {"model"}
    assert _niyet.kart_sorunu(k) == ""


def test_duzeltme_soz_kaynak_duzeltmeleri_ezemez():
    k = _kart()
    y = _niyet.duzeltme_ekle(k, "düzelt", {"soz": "x", "kaynak": {}, "duzeltmeler": ["z"], "bitis": "yeni"}, "model")
    assert y["soz"] == k["soz"] and y["bitis"] == "yeni"
    assert y["kaynak"]["bitis"] == "model" and y["kaynak"]["asil_an"] == "yonetmen"
    assert len(y["duzeltmeler"]) == 1 and "soz" not in y["duzeltmeler"][0]["degisen"]

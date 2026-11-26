"""sinema-studyo yorumlayici testleri (_yorumcu.py). Gercek model cagrisi yok: gonder enjekte edilir."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _yorumcu  # noqa: E402
from yardimci import GECERLI  # noqa: E402


def _sahte(yanit, en=None):
    """gonder yerine gecer: kart cagrisina `yanit`, ceviri cagrisina `en` (varsayilan yanit['en']) doner."""
    def gonder(govde):
        ceviri = govde["response_format"]["json_schema"]["name"] == _yorumcu.EN_SEMA_ADI
        icerik = (en if en is not None else yanit.get("en", {})) if ceviri else yanit
        return {"choices": [{"message": {"content": json.dumps(icerik)}}]}
    return gonder


def test_gecerli_yanit_alan_sozlugu_doner():
    alanlar = _yorumcu.yorumla("çekiç çiviye iner", gonder=_sahte(GECERLI))
    assert alanlar["plan_turu"] == "darbe"


def test_istek_sicaklik_sifir_ve_sema_tasir():
    yakala = {}

    def gonder(govde):
        yakala.update(govde)
        return _sahte(GECERLI)(govde)

    _yorumcu.yorumla("x", gonder=gonder)
    assert yakala["temperature"] == 0
    assert yakala["response_format"]["type"] == "json_schema"


def test_bozuk_json_yorum_hatasi_verir():
    bozuk = {"choices": [{"message": {"content": '{"plan_turu": "dar'}}]}
    with pytest.raises(_yorumcu.YorumHatasi):
        _yorumcu.yorumla("x", gonder=lambda govde: bozuk)


def test_sema_disi_tur_yorum_hatasi_verir():
    with pytest.raises(_yorumcu.YorumHatasi):
        _yorumcu.yorumla("x", gonder=_sahte({**GECERLI, "plan_turu": "patlama"}))


def test_sunucu_kapaliyken_hata_kart_yolunu_hatirlatir(monkeypatch):
    monkeypatch.setenv("MLX_SERVE_URL", "http://127.0.0.1:9")
    with pytest.raises(_yorumcu.YorumHatasi, match="--kart"):
        _yorumcu.yorumla("x")


def test_bos_soz_modele_gitmeden_reddedilir():
    def gonder(govde):
        pytest.fail("model cagrildi")

    with pytest.raises(_yorumcu.YorumHatasi):
        _yorumcu.yorumla("   ", gonder=gonder)


def test_duzeltmede_mevcut_kart_istege_eklenir():
    yakala = {}

    def gonder(govde):
        yakala.update(govde)
        return _sahte(GECERLI)(govde)

    _yorumcu.yorumla("daha yukarıdan", mevcut=GECERLI, gonder=gonder)
    assert "darbe" in json.dumps(yakala["messages"], ensure_ascii=False)


def test_ingilizce_alanlar_ayri_ceviri_cagrisindan_gelir():
    turkce_en = {**GECERLI, "en": {"ozne": "Kahve", "hedef": "", "eylem": "Yükseliyor",
                                   "baslangic": "Fincan", "bitis": "Fincan", "ses": ""}}
    ceviri = {"ozne": "a coffee cup", "hedef": "", "eylem": "steams quietly",
              "baslangic": "a cup on a wooden table", "bitis": "a cup on a wooden table", "ses": ""}
    kart = _yorumcu.yorumla("masada kahve", gonder=_sahte(turkce_en, en=ceviri))
    assert kart["en"] == ceviri and kart["plan_turu"] == "darbe"


def test_ceviri_isteginde_turkce_kart_ve_ingilizce_sema_var():
    istekler = []

    def gonder(govde):
        istekler.append(govde)
        return _sahte(GECERLI)(govde)

    _yorumcu.yorumla("kapı çarpar", gonder=gonder)
    ceviri = istekler[-1]
    assert len(istekler) == 2 and ceviri["response_format"]["json_schema"]["name"] == _yorumcu.EN_SEMA_ADI
    assert "kapı çarpar" in ceviri["messages"][1]["content"] and ceviri["temperature"] == 0


def test_ceviride_turkce_harf_kalirsa_kart_reddedilir():
    kotu = {"ozne": "the door", "hedef": "", "eylem": "çarpar", "baslangic": "", "bitis": "", "ses": ""}
    with pytest.raises(_yorumcu.YorumHatasi, match="eylem"):
        _yorumcu.yorumla("kapı çarpar", gonder=_sahte(GECERLI, en=kotu))


def test_ceviri_eksik_anahtar_reddedilir():
    with pytest.raises(_yorumcu.YorumHatasi):
        _yorumcu.yorumla("kapı çarpar", gonder=_sahte(GECERLI, en={"ozne": "the door"}))


def test_cumlede_buyuk_harfle_gecen_ozel_ad_ceviride_kalabilir():
    en = {"ozne": "Süleyman Reis", "hedef": "", "eylem": "boards the ship", "baslangic": "", "bitis": "", "ses": ""}
    kart = _yorumcu.yorumla("Süleyman Reis'in gemiye binişi", gonder=_sahte(GECERLI, en=en))
    assert kart["en"]["ozne"] == "Süleyman Reis"


def test_ozel_ad_olmayan_turkce_sozcuk_yine_reddedilir():
    en = {"ozne": "Süleyman", "hedef": "", "eylem": "yürüyor", "baslangic": "", "bitis": "", "ses": ""}
    with pytest.raises(_yorumcu.YorumHatasi, match="yürüyor"):
        _yorumcu.yorumla("Süleyman yürüyor", gonder=_sahte(GECERLI, en=en))

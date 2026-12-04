"""Look onerisi tek hatta (A6 kabul): `sinema.py dna oner --yaz` pilotun look adimidir. Yalniz bos alanlari doldurur,
yonetmenin yazdigina ve kilitli DNA'ya dokunmaz; model/kaynak yoksa acik hata verir."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _dogrulayici  # noqa: E402
import _look_dna  # noqa: E402
import _look_oneri  # noqa: E402

YANIT = {
    "referans_etiket": "barok_chiaroscuro", "kamera_mizaci": "agir, nefes alan el kamerasi",
    "kurgu_ritmi": "yavas, uzun planlar", "alan_derinligi": "sig alan", "en_boy_orani": "16:9",
    "kamera_hareket_siniri": "yavas kaydirma", "renk_notrlugu": "notr, LUT yok", "ana_yon": "soldan yan isik",
    "kontrast_duzeyi": "yuksek kontrast", "sicaklik_tanim": "soguk golge, sicak vurgu", "golge_sertligi": "sert golge",
}


def _gonder(yanit=None):
    def f(govde):
        f.govde = govde
        return {"choices": [{"message": {"content": json.dumps(yanit or YANIT)}}]}
    return f


@pytest.fixture()
def film(tmp_path):
    f = tmp_path / "film"
    (f / "00_brief").mkdir(parents=True)
    (f / "01_bible").mkdir()
    (f / "00_brief" / "anlatim.md").write_text("Fırtınada bir kalyon.", encoding="utf-8")
    return f


def test_oner_diske_yazmaz_ve_alanlari_doldurur(film):
    dna = _look_oneri.oner(film, gonder=_gonder())
    assert dna["isik_profili"]["ana_yon"] == "soldan yan isik"
    assert dna["yonetmen_dili"]["referans_etiket"] == "barok_chiaroscuro"
    assert not (film / "01_bible" / "look_dna.json").exists()


def test_yaz_yalniz_bos_alanlari_doldurur_yonetmenin_yazdigini_korur(film):
    mevcut = _look_dna.sablon()
    mevcut["isik_profili"]["ana_yon"] = "tepeden sert isik"
    _look_dna.kaydet(film, mevcut)
    dna = _look_oneri.bos_alanlara_yaz(film, gonder=_gonder())
    assert dna["isik_profili"]["ana_yon"] == "tepeden sert isik"
    assert _look_dna.yukle(film)["isik_profili"]["kontrast_duzeyi"] == "yuksek kontrast"
    assert _dogrulayici.look_belirli(film)["durum"] == "gecti"


def test_kilitli_dna_ya_dokunmaz(film):
    _look_dna.kaydet(film, {**_look_dna.sablon(), "kilitli": True})
    once = (film / "01_bible" / "look_dna.json").read_text()
    with pytest.raises(_look_oneri.LookOneriHatasi) as e:
        _look_oneri.bos_alanlara_yaz(film, gonder=_gonder())
    assert e.value.kod == "kilitli"
    assert (film / "01_bible" / "look_dna.json").read_text() == once


def test_kaynak_yoksa_acik_hata(tmp_path):
    with pytest.raises(_look_oneri.LookOneriHatasi) as e:
        _look_oneri.oner(tmp_path, gonder=_gonder())
    assert e.value.kod == "kaynak_yok"


def test_bozuk_model_yaniti_acik_hata(film):
    with pytest.raises(_look_oneri.LookOneriHatasi) as e:
        _look_oneri.oner(film, gonder=lambda g: {"choices": [{"message": {"content": "json degil"}}]})
    assert e.value.kod == "yanit_bozuk"


def test_cli_dna_oner_yaz(film, monkeypatch, capsys):
    monkeypatch.setattr(_look_oneri, "_varsayilan_gonder", lambda: _gonder())
    _look_dna.k_dna(["oner", str(film), "--yaz", "--json"])
    cikti = json.loads(capsys.readouterr().out)
    assert cikti["yazildi"] is True and cikti["look_dna"]["isik_profili"]["golge_sertligi"] == "sert golge"
    assert _dogrulayici.look_belirli(film)["durum"] == "gecti"

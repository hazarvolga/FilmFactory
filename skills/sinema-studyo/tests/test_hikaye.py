"""hikaye: anlatim -> sinopsis zinciri, onay, bayatlik. Model taklit edilir."""
import argparse
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import hikaye  # noqa: E402


def _film(tmp_path, monkeypatch, anlatim="Yagmurlu bir sabah. Bir kahve, bir pencere."):
    film = tmp_path / "film"
    (film / "00_brief").mkdir(parents=True)
    if anlatim is not None:
        (film / "00_brief" / "anlatim.md").write_text(anlatim, encoding="utf-8")
    monkeypatch.setattr(hikaye._ortak, "film_yolu", lambda f: film)
    monkeypatch.setattr(hikaye._yorumcu, "_model", lambda m=None: "test/model")
    return film


def _gonder(metin="Bir sabah yagmur yagar. Kahve soguyar."):
    yakala = {}

    def g(govde):
        yakala.update(govde)
        return {"choices": [{"message": {"content": metin}}]}
    g.yakala = yakala
    return g


def _a(**kw):
    d = dict(film="f", yeniden=False, json=False, dosya=None, metin=None, not_="", halka="sinopsis")
    d.update(kw)
    return argparse.Namespace(**d)


def test_sinopsis_yazar_taslak_olarak_ve_anlatimi_modele_verir(tmp_path, monkeypatch):
    film = _film(tmp_path, monkeypatch)
    g = _gonder()
    hikaye.k_sinopsis(_a(), gonder=g)
    assert (film / "02_senaryo" / "sinopsis.md").read_text(encoding="utf-8").startswith("Bir sabah yagmur yagar")
    assert hikaye.durum_hesapla(film)["sinopsis"]["durum"] == "taslak"
    assert g.yakala["messages"][1]["content"].startswith("Yagmurlu bir sabah") and "uydurma" in g.yakala["messages"][0]["content"]


def test_var_olan_sinopsis_yalniz_yeniden_ile_ezilir_ve_yedeklenir(tmp_path, monkeypatch):
    film = _film(tmp_path, monkeypatch)
    hikaye.k_sinopsis(_a(), gonder=_gonder("ilk"))
    with pytest.raises(SystemExit):
        hikaye.k_sinopsis(_a(), gonder=_gonder("ikinci"))
    hikaye.k_sinopsis(_a(yeniden=True), gonder=_gonder("ikinci"))
    assert (film / "02_senaryo" / "sinopsis.md.bak").read_text(encoding="utf-8").strip() == "ilk"


def test_onay_not_ister_ve_duzenleme_onayi_dusurur(tmp_path, monkeypatch):
    film = _film(tmp_path, monkeypatch)
    hikaye.k_sinopsis(_a(), gonder=_gonder())
    with pytest.raises(SystemExit):
        hikaye.k_onayla(_a(not_="  "))
    hikaye.k_onayla(_a(not_="dogru"))
    d = hikaye.durum_hesapla(film)["sinopsis"]
    assert d["durum"] == "onayli" and d["onay"]["not"] == "dogru"
    hikaye.k_kaydet(_a(metin="Elle degistirdim."))
    assert hikaye.durum_hesapla(film)["sinopsis"]["durum"] == "taslak"


def test_anlatim_degisince_sinopsis_bayat_olur_ve_onaylanamaz(tmp_path, monkeypatch):
    film = _film(tmp_path, monkeypatch)
    hikaye.k_sinopsis(_a(), gonder=_gonder())
    hikaye.k_onayla(_a(not_="tamam"))
    (film / "00_brief" / "anlatim.md").write_text("Tamamen baska bir hikaye.", encoding="utf-8")
    assert hikaye.durum_hesapla(film)["sinopsis"]["durum"] == "bayat"
    with pytest.raises(SystemExit):
        hikaye.k_onayla(_a(not_="tamam"))


def test_bos_anlatim_ve_model_hatalari_dosyaya_dokunmaz(tmp_path, monkeypatch):
    film = _film(tmp_path, monkeypatch, anlatim=None)
    with pytest.raises(SystemExit) as e:
        hikaye.k_sinopsis(_a(), gonder=_gonder())
    assert e.value.code == 2
    (film / "00_brief" / "anlatim.md").write_text("bir hikaye", encoding="utf-8")

    def kapali(_g):
        raise OSError("kapali")
    with pytest.raises(SystemExit) as e2:
        hikaye.k_sinopsis(_a(), gonder=kapali)
    assert e2.value.code == 3 and not (film / "02_senaryo" / "sinopsis.md").exists()


def test_durum_json_ciktisi(tmp_path, monkeypatch, capsys):
    _film(tmp_path, monkeypatch)
    hikaye.k_durum(_a(json=True))
    d = json.loads(capsys.readouterr().out)
    assert d["anlatim"]["var"] is True and d["sinopsis"]["durum"] == "yok"


def test_bilinen_ogeler_modele_verilir_ve_cikti_temizlenir(tmp_path, monkeypatch):
    film = _film(tmp_path, monkeypatch)
    (film / "continuity.json").write_text(json.dumps({
        "objects": {"fransiz_kalyonu": {"tr": "Fransiz kalyonu: dusman savas gemisi, aslan pruvali", "description": "x"},
                    "amat_kalyonu": {"tr": "AMAT kalyonu: 58 toplu kara kalyon"}},
        "characters": {"deli": {"description": "a mad carpenter"}}}), encoding="utf-8")
    g = _gonder("**Baslik: Kara Yolculuk**\n\nBir sabah yagmur yagar. Gemi kalkar.")
    hikaye.k_sinopsis(_a(), gonder=g)
    kullanici = g.yakala["messages"][1]["content"]
    assert "Fransiz kalyonu (dusman savas gemisi" in kullanici and "AMAT kalyonu (58 toplu" in kullanici and "Karakterler: deli" in kullanici
    kayit = (film / "02_senaryo" / "sinopsis.md").read_text(encoding="utf-8")
    assert "**" not in kayit and not kayit.startswith("Baslik") and kayit.startswith("Bir sabah yagmur yagar")


def test_temizle_uzun_ilk_cumleyi_baslik_sanmaz():
    metin = "Bir sabah yagmur yagar ve kahve soguyar, kimse uyanmaz\n\nIkinci paragraf."
    assert hikaye.temizle(metin).startswith("Bir sabah")

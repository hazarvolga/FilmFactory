"""Kural tabanli nesne iskeleti (yelkenli gemi): parametre cozme/dogrulama, sahne yapilandirmasi, HTML uretimi, deterministik render.
Boyama (FLUX) ve denetim ayri testlerde; burada model calismaz."""
import hashlib
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _iskelet as isk  # noqa: E402

GEMI = "gemi_yelkenli"


def test_aile_yalniz_uretici_olan_alt_tur_icin_var():
    assert isk.aile_icin(GEMI)["ad"] == "sailing ship"
    for yok in ("kara_arac", "genel_tekne", "genel_yapi", "bilinmeyen", None, ""):
        assert isk.aile_icin(yok) is None


def test_varsayilan_parametreler_sinirlar_icinde():
    p = isk.varsayilan(isk.aile_icin(GEMI))
    assert p["direk_sayisi"] == 3 and p["top_sirasi"] == 2 and p["kic_fener"] == 3 and p["yelken_durumu"] == "toplanmis"
    assert isk.dogrula(isk.aile_icin(GEMI), p) == p


def test_dogrula_sinira_kirpar_bozuk_degeri_varsayilana_doner():
    aile = isk.aile_icin(GEMI)
    p = isk.dogrula(aile, {"direk_sayisi": 99, "kic_fener": "cok", "top_sirasi": -4, "yelken_durumu": "acik", "bilinmeyen": 1})
    assert p["direk_sayisi"] == 4 and p["kic_fener"] == 3 and p["top_sirasi"] == 1
    assert p["yelken_durumu"] == "toplanmis" and "bilinmeyen" not in p


def test_parametre_coz_kart_ve_tariften_sayilari_okur():
    aile = isk.aile_icin(GEMI)
    kart = [{"ad": "masts", "deger": "three masts, square-rigged"}, {"ad": "lanterns", "deger": "four glowing stern lanterns"},
            {"ad": "gunports", "deger": "two rows of gun ports"}]
    p = isk.parametre_coz(aile, kart, "a galleon")
    assert p["direk_sayisi"] == 3 and p["kic_fener"] == 4 and p["top_sirasi"] == 2
    p2 = isk.parametre_coz(aile, [], "a four-masted galleon with 2 stern lanterns and three rows of gun ports")
    assert (p2["direk_sayisi"], p2["kic_fener"], p2["top_sirasi"]) == (4, 2, 3)
    p3 = isk.parametre_coz(aile, [], "a galleon")                     # hicbir sayi yok: varsayilan
    assert p3 == isk.varsayilan(aile)


def test_parametre_coz_kartin_sayisi_tariften_once_gelir():
    aile = isk.aile_icin(GEMI)
    p = isk.parametre_coz(aile, [{"ad": "masts", "deger": "two masts"}], "a three-masted galleon")
    assert p["direk_sayisi"] == 2


def test_sahne_yapilandirmasi_parametrelere_uyar():
    aile = isk.aile_icin(GEMI)
    for n in (2, 3, 4):
        p = isk.varsayilan(aile) | {"direk_sayisi": n, "top_sirasi": 3, "kic_fener": 5}
        g = isk.cfg_uret(aile, p, 1664, 928)["gemi"]
        assert len(g["direkler"]) == n and len(g["top_delik"]) == 3 and g["fener"] == 5
        assert sum(1 for d in g["direkler"] for s in d["serenler"] if s["tip"] == "lateen") == (2 if n == 4 else 1)
        assert all(d["serenler"] for d in g["direkler"])
    g = isk.cfg_uret(aile, isk.varsayilan(aile) | {"seren_sayisi": 3}, 1664, 928)["gemi"]
    assert len([s for s in g["direkler"][1]["serenler"] if s["tip"] == "kare"]) == 3


@pytest.mark.three_gerekli
def test_html_yerel_three_ve_cfg_gomer_ag_adresi_yok():
    aile = isk.aile_icin(GEMI)
    html = isk.html_uret(aile, isk.varsayilan(aile), 640, 360)
    assert "file://" in html and "three.module.js" in html and '"direkler"' in html
    assert "http://" not in html and "https://" not in html and "__CFG__" not in html and "__IMPORTMAP__" not in html


@pytest.mark.iskelet_gercek
def test_hazir_eksik_bilesende_neden_soyler(monkeypatch):
    monkeypatch.setattr(isk, "_three_yolu", lambda: None)
    ok, neden = isk.hazir()
    assert ok is False and "three.js" in neden


@pytest.mark.iskelet_gercek
@pytest.mark.skipif(not (isk.hazir()[0]), reason="three.js, node, capture.mjs ya da Chrome yok")
def test_render_deterministik_uc_kamera(tmp_path):
    aile = isk.aile_icin(GEMI)
    p = isk.varsayilan(aile)
    a = isk.render(aile, p, tmp_path / "a", 320, 180)
    b = isk.render(aile, p, tmp_path / "b", 320, 180)
    assert sorted(a) == [0, 1, 2] and all(x.is_file() and x.stat().st_size > 2000 for x in a.values())
    ozet = lambda y: hashlib.sha256(y.read_bytes()).hexdigest()  # noqa: E731
    assert [ozet(a[i]) for i in a] == [ozet(b[i]) for i in b]
    assert len({ozet(x) for x in a.values()}) == 3                   # uc ayri aci

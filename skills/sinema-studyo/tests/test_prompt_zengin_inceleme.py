"""Bütün dal incelemesinin Important bulguları (I2-I6, I8, I9) için regresyon testleri. Model ve runner sahtedir."""
import json
import sys
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _look_dna  # noqa: E402
import _prompt_zengin as pz  # noqa: E402
from test_prompt_zengin import BOLUMLER, _film, _plan, _yanit  # noqa: E402


def _bol(k):
    return k["bolumler"]


# ---------------------------------------------------------------- I8 grain yalniz goruntu baglaminda

def test_i8_ahsap_ve_kum_grain_ifadeleri_korunur():
    for masum in ("Light rakes across the grain of the oak planks.", "Sand grain glints on the deck.",
                  "Rice grains spill from a sack.", "The wood grain catches the light."):
        assert pz.renk_temizle(masum) == (masum, []), masum


def test_i8_goruntu_grain_ifadeleri_silinir():
    for kirli in ("Add subtle grain to the image.", "A grainy texture over the frame.", "Heavy film grain throughout."):
        metin, silinen = pz.renk_temizle(kirli + " Deep black.")
        assert silinen and metin == "Deep black.", kirli


# ---------------------------------------------------------------- I9 renk tonu, Kelvin, yasakli terimler, DP adlari

def test_i9_renk_tonu_ifadeleri_silinir_isik_rengi_kalir():
    for kirli in ("A warm amber tint covers the hold.", "Desaturated palette throughout.", "Muted teal tones everywhere.",
                  "A green color cast over the faces."):
        metin, silinen = pz.renk_temizle(kirli + " Warm amber lamplight grazes the wood.")
        assert silinen and metin == "Warm amber lamplight grazes the wood.", kirli
    assert pz.renk_temizle("Warm amber lamplight grazes the wood.")[1] == []


def test_i9_kelvin_gozlenebilir_karsiliga_cevrilir(tmp_path):
    film = _film(tmp_path)
    k = pz.uret(film, "sc01_sh01", gonder=lambda g: _yanit())
    isik = _bol(k)["lighting_atmosphere"]
    assert "2000K" not in k["metin"] and "candlelight" in isik
    assert any("2000K" in u for u in k["uyarilar"])


def test_i9_dp_adi_ekipman_ve_film_yasakli_terimleri_temizlenir(tmp_path):
    film = _film(tmp_path)
    yol = film / _look_dna.DNA_REL
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(json.dumps({"yasakli_terimler": ["neon"]}), encoding="utf-8")
    isik = "Roger Deakins style low-key light. A neon glow from the hatch, 4:1 contrast ratio, deep blacks."
    k = pz.uret(film, "sc01_sh01", gonder=lambda g: _yanit({**BOLUMLER, "lighting_atmosphere": isik}))
    assert "Deakins" not in k["metin"] and "neon" not in k["metin"].lower() and "4:1" not in k["metin"]
    assert any("Deakins" in u for u in k["uyarilar"])


def test_i9_avoid_bolumu_cevrilmez(tmp_path):
    film = _film(tmp_path)
    k = pz.uret(film, "sc01_sh01", gonder=lambda g: _yanit({**BOLUMLER, "avoid": "no 5600K daylight, no film grain"}))
    assert "no 5600K daylight" in _bol(k)["avoid"]


def test_i9_istem_kelvin_istemez_gozlenebilir_isik_ister():
    assert "Kelvin" not in pz.ALANLAR.split("Hard rules:")[0]
    assert "observable" in pz.ALANLAR and "Kelvin" in pz.ALANLAR.split("Hard rules:")[1]   # yalniz yasak olarak


def test_i9_yasakli_terim_listesi_imzaya_girer(tmp_path):
    film = _film(tmp_path)
    plan = _plan(film)
    once = pz.girdi_imzasi(pz.girdi_kur(film, plan))
    yol = film / _look_dna.DNA_REL
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(json.dumps({"yasakli_terimler": ["neon"]}), encoding="utf-8")
    assert pz.girdi_imzasi(pz.girdi_kur(film, plan)) != once

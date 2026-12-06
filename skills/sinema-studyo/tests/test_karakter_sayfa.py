"""Karakter sayfasi saf kurallari (Faz C1): panel tablosu, istemler, prop, yerlesim, ad kurali, sayfa.json dogrulama, 3B yol secimi.
Gercek model ya da Blender calismaz."""
import copy
import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _karakter_sayfa as ks  # noqa: E402


def test_panel_kumesi_ve_sira():
    assert len(ks.PANELLER) == 10 and len(set(ks.PANELLER)) == 10
    assert ks.UST == ("on", "uc_ceyrek", "profil", "arka")
    assert ks.BIRINCIL == ("on", "uc_ceyrek", "yuz_on")
    assert ks.PANELLER[4:] == ("yuz_on", "goz", "yuz_profil", "eller", "prop", "ayakkabi")


def test_istemler_pozitif_kamera_dili():
    tarif = "a woman in her 30s, dark hair in a bun, olive field jacket"
    profil = ks.panel_istemi("profil", tarif, "insan")
    arka = ks.panel_istemi("arka", tarif, "insan")
    assert "exact side profile" in profil and "only one eye" in profil
    assert "seen from behind" in arka
    for p in ks.PANELLER:
        istem = ks.panel_istemi(p, tarif, "insan", prop="a leather satchel")
        assert ks.ORTAK in istem
        if p == "on":
            assert "image 1" not in istem and tarif in istem
        else:
            assert "image 1" in istem and "same face" in istem
    assert "Period: 1940s." in ks.panel_istemi("on", tarif, "insan", donem="1940s")
    assert "a leather satchel" in ks.panel_istemi("prop", tarif, "insan", prop="a leather satchel")


def test_hayvan_yaratik_ekleri():
    for p in ks.PANELLER:
        assert "clothing" not in ks.panel_istemi(p, "a grey tabby cat", "hayvan").lower()
        assert "exactly two arms" in ks.panel_istemi(p, "a werewolf", "yaratik")
    for tur in ("hayvan", "yaratik"):
        assert "paws" in ks.panel_istemi("eller", "x", tur)
        assert "paws" in ks.panel_istemi("ayakkabi", "x", tur)
    assert "paws" not in ks.panel_istemi("eller", "x", "insan")


def test_3b_istemi_yapi_referansi():
    on = ks.panel_istemi("on", "a man", "insan", yapi=True)
    prof = ks.panel_istemi("profil", "a man", "insan", yapi=True)
    assert "image 1" in on and "image 2" not in on
    assert "image 2" in prof and "same face" in prof and "exact side profile" in prof


def test_bilinmeyen_panel_ve_tur():
    with pytest.raises(ValueError):
        ks.panel_istemi("bacak", "x", "insan")
    with pytest.raises(ValueError):
        ks.panel_istemi("on", "x", "robot")


def test_prop_sec_sirasi():
    tarif = "a woman in her 30s wearing a field jacket, carrying a leather satchel, boots."
    assert ks.prop_sec(tarif, "a brass compass") == ("a brass compass", "arg")
    assert ks.prop_sec(tarif, "", alanlar={"tasinan": "waxed canvas map tube"}) == ("waxed canvas map tube", "alanlar")
    assert ks.prop_sec(tarif, "a brass compass", alanlar={"tasinan": "waxed canvas map tube"}) == ("a brass compass", "arg")
    assert ks.prop_sec(tarif, "", alanlar={"tasinan": "none"}) == ("a leather satchel", "tarif")
    metin, kaynak = ks.prop_sec(tarif)
    assert kaynak == "tarif" and metin == "a leather satchel"
    assert ks.prop_sec("an old man holding a wooden cane") == ("a wooden cane", "tarif")
    assert ks.prop_sec("a tall man in a grey suit") == (ks.PROP_KOSTUM, "kostum")


def test_panel_istemi_alan_bazli_odak_ve_geriye_uyum():
    tarif = "woman in her thirties, olive jacket, scuffed leather boots, carrying a lantern"
    alanlar = {
        "yuz": "oval weathered face, defined cheekbones",
        "goz": "deep amber irises, fine dark lashes",
        "sac": "dark brown messy high bun",
        "ten": "warm olive skin, fine natural pores",
        "eller": "worn fingerless brown leather gloves",
        "ayakkabi": "scuffed mid-calf lace-up leather boots",
        "tasinan": "distressed leather crossbody satchel",
    }
    assert "deep amber irises" in ks.panel_istemi("goz", tarif, "insan", alanlar=alanlar)
    assert "olive jacket" not in ks.panel_istemi("goz", tarif, "insan", alanlar=alanlar)
    assert "worn fingerless brown leather gloves" in ks.panel_istemi("eller", tarif, "insan", alanlar=alanlar)
    assert "scuffed mid-calf lace-up leather boots" in ks.panel_istemi("ayakkabi", tarif, "insan", alanlar=alanlar)
    assert "distressed leather crossbody satchel" in ks.panel_istemi("prop", tarif, "insan", alanlar=alanlar)
    assert "a brass compass" in ks.panel_istemi("prop", tarif, "insan", prop="a brass compass", alanlar=alanlar)
    assert ks.PROP_KOSTUM in ks.panel_istemi("prop", tarif, "insan", alanlar={**alanlar, "tasinan": "none"})
    for yuz_p in ("yuz_on", "yuz_profil"):
        y_istem = ks.panel_istemi(yuz_p, tarif, "insan", alanlar=alanlar)
        assert "oval weathered face" in y_istem and "dark brown messy high bun" in y_istem and "warm olive skin" in y_istem
        assert "scuffed leather boots" not in y_istem
    for tam_p in ks.UST:
        assert tarif in ks.panel_istemi(tam_p, tarif, "insan", alanlar=alanlar)
    # Alan eksikse veya verilmezse bugunku davranis korunur
    assert ks.panel_istemi("goz", tarif, "insan", alanlar={}) == ks.panel_istemi("goz", tarif, "insan")


def _kesisir(a, b):
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    return ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah


def test_yerlesim_sinirlar_ve_cakisma():
    y = ks.yerlesim()
    assert (y["w"], y["h"]) == (2048, 1488) and y["surum"] == 1
    h = y["hucreler"]
    assert list(h) == list(ks.PANELLER)
    for x, yy, w, hh in h.values():
        assert x >= ks.KENAR and yy >= ks.KENAR and x + w <= y["w"] - ks.KENAR and yy + hh <= y["h"] - ks.KENAR
    kutular = list(h.values())
    assert not any(_kesisir(kutular[i], kutular[j]) for i in range(10) for j in range(i + 1, 10))
    ust = [h[p] for p in ks.UST]
    assert len({(w, hh) for _, _, w, hh in ust}) == 1 and ust[0][2:] == (484, 968)
    for a, b in zip(ust, ust[1:]):
        assert b[0] - (a[0] + a[2]) == ks.ARA
    alt = [h[p] for p in ks.PANELLER[4:]]
    for a, b in zip(alt, alt[1:]):
        assert b[0] - (a[0] + a[2]) == ks.ARA
    assert alt[0][1] - (ust[0][1] + ust[0][3]) == ks.ARA
    assert alt[-1][0] + alt[-1][2] == y["w"] - ks.KENAR and ust[-1][0] + ust[-1][2] == y["w"] - ks.KENAR
    assert max(w for _, _, w, _ in alt) - min(w for _, _, w, _ in alt) <= 1
    with pytest.raises(ValueError):
        ks.yerlesim(2)


def test_sayfa_adi_deseni(tmp_path):
    assert ks.sayfa_adi("ayse", 42) == "ayse__sayfa__s42"
    assert ks.sayfa_adi("ayse", 42, 2) == "ayse__sayfa__s42_r2"
    for kotu in ("../x", "Ayse", "a" * 41):
        with pytest.raises(ValueError):
            ks.sayfa_adi(kotu, 42)
    assert ks.sayfa_adi_gecerli("ayse__sayfa__s42_r2", "ayse")
    assert not ks.sayfa_adi_gecerli("bob__sayfa__s42", "ayse")
    assert not ks.sayfa_adi_gecerli("../ayse__sayfa__s42", "ayse")
    assert ks.taban_ad("ayse__sayfa__s42_r3") == "ayse__sayfa__s42"
    assert ks.sonraki_rev(tmp_path, "ayse__sayfa__s42") == 1
    (tmp_path / "ayse__sayfa__s42_r1").mkdir()
    (tmp_path / "ayse__sayfa__s42_r2.yarim").mkdir()
    assert ks.sonraki_rev(tmp_path, "ayse__sayfa__s42_r1") == 3


def test_sonraki_tohum(tmp_path):
    assert ks.sonraki_tohum(tmp_path, "ayse") == 42
    (tmp_path / "ayse__sayfa__s42").mkdir()
    (tmp_path / "ayse__sayfa__s42_r1").mkdir()
    (tmp_path / "bob__sayfa__s42").mkdir()
    assert ks.sonraki_tohum(tmp_path, "ayse") == 52
    (tmp_path / "ayse__sayfa__s52.yarim").mkdir()
    assert ks.sonraki_tohum(tmp_path, "ayse") == 62


def _sayfa(film, ad="ayse", ad_klasor=None, **degis):
    kl = film / "01_bible" / "referans" / "karakter" / (ad_klasor or f"{ad}__sayfa__s42")
    kl.mkdir(parents=True)
    paneller = {}
    for i, p in enumerate(ks.PANELLER):
        (kl / f"{p}.png").write_bytes(b"png")
        paneller[p] = {"dosya": f"{p}.png", "kaynak": "t2i" if p == "on" else "edit", "seed": 42 + i, "girdiler": []}
    veri = ks.sayfa_json_kur(kimlik=ad, tur="insan", seed=42, yol="flux", yol_neden="test", tarif="a woman",
                             paneller=paneller, prop_kaynak="kostum")
    veri.update(degis)
    (kl / "sayfa.json").write_text(json.dumps(veri), encoding="utf-8")
    return kl, veri


def test_sayfa_dogrula_gecerli(tmp_path):
    kl, veri = _sayfa(tmp_path)
    assert ks.sayfa_dogrula(tmp_path, kl, "ayse")["kimlik"] == "ayse"
    assert ks.sayfa_dogrula(tmp_path, kl.with_name(kl.name + ".png"), "ayse")["seed"] == 42


def test_sayfa_dogrula_klasor_disi_reddedilir(tmp_path):
    kl, veri = _sayfa(tmp_path)
    disari = tmp_path / "dis.png"
    disari.write_bytes(b"x")
    bozuklar = [
        {**veri, "paneller": {**veri["paneller"], "on": {**veri["paneller"]["on"], "dosya": "../on.png"}}},
        {**veri, "paneller": {**veri["paneller"], "on": {**veri["paneller"]["on"], "dosya": str(disari)}}},
        {**veri, "paneller": {k: v for k, v in veri["paneller"].items() if k != "goz"}},
        {**veri, "kimlik": "bob"},
    ]
    for b in bozuklar:
        (kl / "sayfa.json").write_text(json.dumps(b), encoding="utf-8")
        with pytest.raises(ValueError):
            ks.sayfa_dogrula(tmp_path, kl, "ayse")
    (kl / "sayfa.json").write_text(json.dumps(veri), encoding="utf-8")
    (kl / "on.png").unlink()
    os.symlink(disari, kl / "on.png")
    with pytest.raises(ValueError):
        ks.sayfa_dogrula(tmp_path, kl, "ayse")


def test_sayfa_dogrula_yer_ve_ad(tmp_path):
    kl, _ = _sayfa(tmp_path)
    with pytest.raises(ValueError):
        ks.sayfa_dogrula(tmp_path, kl, "bob")
    baska = tmp_path / "baska" / "ayse__sayfa__s42"
    baska.parent.mkdir()
    os.symlink(kl, baska)
    with pytest.raises(ValueError):
        ks.sayfa_dogrula(tmp_path, baska, "ayse")
    bag = tmp_path / "01_bible" / "referans" / "karakter" / "ayse__sayfa__s99"
    os.symlink(baska.parent, bag)
    with pytest.raises(ValueError):
        ks.sayfa_dogrula(tmp_path, bag, "ayse")
    with pytest.raises(ValueError):
        ks.sayfa_dogrula(tmp_path, kl.with_name("ayse__sayfa__s42.yarim"), "ayse")


def test_sayfa_json_girdiyi_degistirmez():
    paneller = {p: {"dosya": f"{p}.png", "kaynak": "edit", "seed": 1, "girdiler": ["on.png"]} for p in ks.PANELLER}
    kopya = copy.deepcopy(paneller)
    veri = ks.sayfa_json_kur(kimlik="ayse", tur="insan", seed=42, yol="flux", yol_neden="n", tarif="t",
                             paneller=paneller, prop_kaynak="arg", kaynak_sayfa="ayse__sayfa__s42")
    assert paneller == kopya
    veri["paneller"]["on"]["girdiler"].append("x")
    assert paneller == kopya
    assert veri["surum"] == 1 and veri["birincil"] == list(ks.BIRINCIL)
    assert veri["tarif_sha"] == ks.tarif_sha("t") and veri["kaynak_sayfa"] == "ayse__sayfa__s42"
    assert veri["yerlesim"] == {"surum": 1, "w": 2048, "h": 1488}
    assert ks.tarif_sha(" t ") == ks.tarif_sha("t") != ks.tarif_sha("u")


def _turntable(tmp_path, adlar=ks.UST, glb_yeni=False):
    kl = tmp_path / "tt"
    kl.mkdir()
    glb = tmp_path / "ayse.glb"
    glb.write_bytes(b"glb")
    for ad in adlar:
        (kl / f"{ad}.png").write_bytes(b"p")
    if glb_yeni:
        os.utime(glb, (os.path.getmtime(kl / f"{adlar[0]}.png") + 10,) * 2)
    else:
        os.utime(glb, (os.path.getmtime(kl / f"{adlar[0]}.png") - 10,) * 2)

    def planla():
        return {"job_veri": {"girdi": str(glb), "render": {"klasor": str(kl), "adlar": list(ks.UST)}}}
    return planla, kl


def test_yol_sec_otomatik(tmp_path):
    planla, kl = _turntable(tmp_path)
    s = ks.yol_sec(tmp_path, "ayse", "otomatik", planla=planla)
    assert s["yol"] == "3b" and set(s["kareler"]) == set(ks.UST) and s["kareler"]["profil"] == kl / "profil.png"
    assert ks.turntable_kareleri(tmp_path, "ayse", planla=planla)["arka"] == kl / "arka.png"

    (tmp_path / "b").mkdir()
    planla3, _ = _turntable(tmp_path / "b", adlar=ks.UST[:3])
    s = ks.yol_sec(tmp_path, "ayse", "otomatik", planla=planla3)
    assert s["yol"] == "flux" and s["kareler"] is None and "arka" in s["neden"]

    def bozuk():
        raise ValueError("ayse kartinin .glb dosyasi yok")
    s = ks.yol_sec(tmp_path, "ayse", "otomatik", planla=bozuk)
    assert s["yol"] == "flux" and ".glb" in s["neden"]

    assert ks.yol_sec(tmp_path, "ayse", "flux", planla=planla)["yol"] == "flux"
    assert ks.yol_sec(tmp_path, "ayse", "3b", planla=planla)["yol"] == "3b"
    with pytest.raises(ValueError):
        ks.yol_sec(tmp_path, "ayse", "3b", planla=bozuk)
    with pytest.raises(ValueError):
        ks.yol_sec(tmp_path, "ayse", "baska", planla=planla)


def test_yol_sec_bayat_turntable_flux(tmp_path):
    planla, _ = _turntable(tmp_path, glb_yeni=True)
    s = ks.yol_sec(tmp_path, "ayse", "otomatik", planla=planla)
    assert s["yol"] == "flux" and "eski" in s["neden"]


def test_varsayilan_planla_gercek_plan_kur_yazmaz(tmp_path):
    """M9: gercek _blender_paket.plan_kur(sadece_plan=True) duman testi; kare yoksa flux, hic dosya yazilmaz."""
    glb = tmp_path / "01_bible" / "referans" / "karakter" / "ayse.glb"
    glb.parent.mkdir(parents=True)
    glb.write_bytes(b"glb")
    (tmp_path / "continuity.json").write_text(json.dumps(
        {"characters": {"ayse": {"description": "a woman", "glb": "01_bible/referans/karakter/ayse.glb"}}}), encoding="utf-8")
    once = sorted(p for p in tmp_path.rglob("*"))
    assert ks.turntable_kareleri(tmp_path, "ayse") is None
    s = ks.yol_sec(tmp_path, "ayse", "otomatik")
    assert s["yol"] == "flux" and "turntable karesi eksik" in s["neden"]
    assert sorted(p for p in tmp_path.rglob("*")) == once


def test_kilit_denetle(tmp_path):
    kl, _ = _sayfa(tmp_path)
    ks.kilit_denetle(tmp_path, "characters", "ayse", kl.with_name(kl.name + ".png"))
    ks.kilit_denetle(tmp_path, "locations", "oda", tmp_path / "oda__plaka__s1.png")   # sayfa degil: dokunmaz
    with pytest.raises(ValueError):
        ks.kilit_denetle(tmp_path, "locations", "ayse", kl.with_name(kl.name + ".png"))
    with pytest.raises(ValueError):
        ks.kilit_denetle(tmp_path, "characters", "bob", kl.with_name(kl.name + ".png"))

"""Teknik kart secici (_teknik_kart): plan alanlarindan kod ile kart secimi, butce ve imza guvenligi.
Model cagrisi yok; yalniz references/teknik-dosyalari.json ve plan-sozlugu.json okunur."""
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _teknik_kart as tk  # noqa: E402

GERCEK_PLAN = {"size": "CU to ECU", "angle": "eye-level, straight-on", "move": "slow push-in",
               "lighting": "deep low-key nocturnal chiaroscuro, faint warm lantern sliver, cold rim light on the wood"}


def test_kartlar_yuklenir_ve_kimlikler_benzersiz():
    kartlar = tk.kartlari_yukle()
    idler = [k["id"] for k in kartlar]
    assert len(idler) == len(set(idler))
    assert len(kartlar) >= 150  # 136 teknik + 16 olcek + 15 aci
    assert all(k["istem_parcasi"] or k["kategori"] in ("renk", "kurgu") for k in kartlar)


def test_mod_oku_ortam_degerleri():
    assert tk.mod_oku(None) == (0, False)
    assert tk.mod_oku("") == (0, False)
    assert tk.mod_oku("0") == (0, False)
    assert tk.mod_oku("2") == (2, False)
    assert tk.mod_oku("5") == (5, False)
    assert tk.mod_oku("5f") == (5, True)
    assert tk.mod_oku("saçma") == (0, False)
    assert tk.mod_oku("99") == (0, False)


def test_sec_sifir_yuva_bos():
    assert tk.sec(GERCEK_PLAN, None, 0) == []


def test_sec_gercek_plan_kamera_once_gelir():
    idler = tk.sec(GERCEK_PLAN, None, 5)
    assert idler[0] == "kamera-dolly-yaklasma"  # slow push-in -> dolly in
    assert len(idler) == 5 and len(idler) == len(set(idler))
    assert "isik-dusuk-anahtar" in idler or "isik-chiaroscuro" in idler


def test_sec_kisaltmalar_ve_aci_olcek():
    idler = tk.sec({"size": "CU to ECU", "angle": "low angle, dramatic"}, None, 5)
    assert "olcek-close-up" in idler or "olcek-extreme-close-up" in idler
    assert "aci-low-angle" in idler


def test_sec_sabit_plan():
    idler = tk.sec({"move": "Locked-off static frame"}, None, 2)
    assert idler == ["kamera-sabit-plan"]


def test_sec_yuva_siniri_ve_iki_kamera_yok():
    plan = {"move": "tracking shot with a slow zoom in", "size": "Medium shot", "angle": "Eye level",
            "lighting": "backlight and rim light, volumetric haze, candlelight"}
    idler = tk.sec(plan, None, 3)
    assert len(idler) == 3
    assert sum(i.startswith("kamera-") for i in idler) == 1


def test_sec_lens_kilidi_lens_kartini_getirir():
    idler = tk.sec({"size": "Close-up"}, 85, 5)
    assert "lens-portre-85" in idler


def test_sec_eslesme_yoksa_bos():
    assert tk.sec({"move": "zzz qqq", "size": "xxx", "lighting": "yyy"}, None, 5) == []
    assert tk.sec({}, None, 5) == []


def test_sec_belirlenimci():
    assert tk.sec(GERCEK_PLAN, None, 5) == tk.sec(dict(GERCEK_PLAN), None, 5)


def test_notlar_mod_ve_butce():
    idler = tk.sec(GERCEK_PLAN, None, 5)
    sade = tk.notlar(idler, fark=False)
    fark = tk.notlar(idler, fark=True)
    assert len(sade) == len(fark) == len(idler)
    assert all("technique" in n and "fragment" in n and "pitfall" in n and "check" in n for n in sade)
    assert all("differs_from" not in n for n in sade)
    assert all("differs_from" in n for n in fark)
    assert len(json.dumps(fark, ensure_ascii=False)) <= tk.NOT_BUTCESI_KARAKTER


def test_notlar_istem_parcasi_mm_ve_oran_tasimaz():
    for k in tk.kartlari_yukle():
        for n in tk.notlar([k["id"]], fark=True):
            assert not re.search(r"\b\d+\s*-?\s*mm\b", n["fragment"], re.IGNORECASE)
            assert not re.search(r"\d\s*:\s*\d", n["fragment"])


def test_notlar_bilinmeyen_kimlik_yok_sayilir():
    assert tk.notlar(["yok-boyle-kart"], fark=False) == []


def test_ayar_notlari_kapali_ise_none(monkeypatch):
    monkeypatch.delenv("FF_TEKNIK_KART", raising=False)
    assert tk.ayar_notlari(GERCEK_PLAN, None, None) is None
    assert tk.ayar_notlari(GERCEK_PLAN, None, "0") is None


def test_ayar_notlari_acikken_liste():
    notlar = tk.ayar_notlari(GERCEK_PLAN, None, "5f")
    assert isinstance(notlar, list) and 1 <= len(notlar) <= 5
    assert all("differs_from" in n for n in notlar)


def test_sec_vinc_inis_yukari_vinc_kartina_gitmez():
    assert tk.sec({"move": "steady downward crane descent"}, None, 5) == []
    assert tk.sec({"move": "slow crane up over the square"}, None, 5) == ["kamera-vinc-yukari"]


def test_sec_hizli_zoom_ani_zoom_karti():
    assert tk.sec({"move": "quick tense zoom-in"}, None, 5) == ["kamera-ani-zoom"]
    assert tk.sec({"move": "sudden snap-zoom into her eyes"}, None, 5) == ["kamera-ani-zoom"]
    assert tk.sec({"move": "slow zoom in on the face"}, None, 5) == ["kamera-yavas-zoom"]

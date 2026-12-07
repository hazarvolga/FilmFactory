"""Damitilmis teknik dosyalari (references/teknik-dosyalari.json, references/plan-sozlugu.json) butunluk testleri.

Veri kendi cumlelerimizle yazilir; ham kaynak metni repoya girmez. Bu testler sema, butce, yasakli ifade
(LOOK=0, lens/en-boy kilidi) ve kaynak metinle ortusme denetimini yapar.
"""
import json
import re
import sqlite3
import sys
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL / "scripts"))

import _kamera  # noqa: E402

REF = SKILL / "references"
TEKNIK = REF / "teknik-dosyalari.json"
PLAN = REF / "plan-sozlugu.json"
KAMERA = REF / "kamera-hareketleri.json"
CREDITS = SKILL / "CREDITS.md"

KATEGORILER = {"kamera", "lens", "isik", "tur", "kompozisyon", "kurgu", "zaman", "atmosfer", "renk"}
ISTEM_BOS_OLABILIR = {"renk", "kurgu"}
H3_UYUM = {"denenmedi", "guclu", "riskli"}
ZORUNLU_METIN = ("ne_zaman", "nasil_calisir", "benzerlerden_fark", "tuzaklar")
TR_ALANLAR = ("ad_tr", "ne_zaman", "nasil_calisir", "benzerlerden_fark", "tuzaklar", "renk_notu")
KLISE = ("adeta", "büyüleyici")
# LOOK=0: kaynak goruntu temiz kalir, renk ayri katmandadir; istem parcasina gomulmez.
RENK_YASAK = re.compile(
    r"teal|orange|bleach|sepia|desaturat|saturat|color grad|colour grad|\bgrade\b|\blut\b|cross.?process|"
    r"monochrome|black and white|black-and-white|vintage|film grain|\bgrain\b|faded|tinted|split.?ton",
    re.I)
# Lens ve en-boy kilidi plandan gelir; istem parcasi odak uzakligi ya da oran tasimaz.
KILIT_YASAK = re.compile(r"\b\d+\s*-?\s*mm\b|\b\d+(\.\d+)?\s*:\s*\d+(\.\d+)?\b|aspect ratio|\bf/\s*\d", re.I)
BUTCE_MIN, BUTCE_MAX = 700, 3600

MELIES_DB = Path("/Users/hazarvolgaekiz/dev/lab/scrapling/exports/melies_cinematic_techniques/melies_knowledge.db")
VVSVS_DB = Path("/Users/hazarvolgaekiz/dev/lab/scrapling/exports/vvsvs_cinematique/vvsvs_knowledge.db")


def _yukle(yol):
    return json.loads(yol.read_text(encoding="utf-8"))


def _teknikler():
    return _yukle(TEKNIK)["teknikler"]


def _plan_ogeleri():
    plan = _yukle(PLAN)
    return [*plan["olcekler"], *plan["acilar"]]


def _tum_ogeler():
    return [*_teknikler(), *_plan_ogeleri()]


def _tr_metinler(oge):
    return " ".join(str(oge.get(a, "")) for a in TR_ALANLAR)


# ---- sema ----
def test_dosyalar_var_ve_gecerli_json():
    assert TEKNIK.is_file() and PLAN.is_file()
    assert _yukle(TEKNIK)["teknikler"] and _yukle(PLAN)["olcekler"] and _yukle(PLAN)["acilar"]


def test_teknik_idleri_benzersiz_ve_kategoriler_gecerli():
    t = _teknikler()
    idler = [x["id"] for x in t]
    assert len(idler) == len(set(idler))
    assert all(re.fullmatch(r"[a-z0-9]+(-[a-z0-9]+)*", i) for i in idler)
    assert {x["kategori"] for x in t} <= KATEGORILER
    # her kategori en az birkac dosya tasir
    for k in KATEGORILER:
        assert sum(1 for x in t if x["kategori"] == k) >= 5, k
    assert len(t) >= 100


def test_zorunlu_alanlar_dolu_ve_h3_uyum_denenmedi():
    for oge in _tum_ogeler():
        for a in ZORUNLU_METIN:
            assert isinstance(oge.get(a), str) and len(oge[a].strip()) >= 30, (oge.get("id") or oge.get("en"), a)
        assert isinstance(oge.get("ad_tr"), str) and oge["ad_tr"].strip()
        assert isinstance(oge.get("istem_parcasi"), str)
        k = oge.get("kontrol")
        assert isinstance(k, list) and 1 <= len(k) <= 4 and all(isinstance(s, str) and s.strip() for s in k)
        # Kanit (h3-cekim.md / ogrenilenler.md) olmadan guclu/riskli yazilmaz.
        assert oge.get("h3_uyum") == "denenmedi"


def test_butce_dosya_basina_uygun():
    for oge in _tum_ogeler():
        boyut = len(json.dumps(oge, ensure_ascii=False))
        assert BUTCE_MIN <= boyut <= BUTCE_MAX, (oge.get("id") or oge.get("en"), boyut)


# ---- yazim kurallari ----
def test_turkce_alanlarda_uzun_tire_ve_klise_yok():
    for oge in _tum_ogeler():
        metin = _tr_metinler(oge)
        assert "—" not in metin, oge.get("id") or oge.get("en")
        assert not any(k in metin.lower() for k in KLISE), oge.get("id") or oge.get("en")


# ---- istem parcasi kurallari (LOOK=0, kilitler, tek aksiyon) ----
def test_istem_parcasi_temiz_ve_kilitsiz():
    for oge in _tum_ogeler():
        p = oge["istem_parcasi"]
        ad = oge.get("id") or oge.get("en")
        assert "\n" not in p and len(p) <= 320, ad
        assert "—" not in p, ad
        assert not RENK_YASAK.search(p), (ad, p)
        assert not KILIT_YASAK.search(p), (ad, p)
        if oge.get("kategori") in ISTEM_BOS_OLABILIR:
            continue
        assert len(p.split()) >= 6, (ad, p)


def test_renk_dosyalari_istem_tasimaz_renk_notu_tasir():
    renk = [x for x in _teknikler() if x["kategori"] == "renk"]
    assert len(renk) >= 5
    for x in renk:
        assert x["istem_parcasi"] == ""
        assert len(x.get("renk_notu", "").strip()) >= 30, x["id"]


# ---- mevcut katalogla bag ----
def test_kamera_dosyalari_mevcut_hareket_idlerine_bagli():
    ids = {h["id"] for h in _yukle(KAMERA)["hareketler"]}
    kam = [x for x in _teknikler() if x["kategori"] == "kamera"]
    assert len(kam) >= 15
    for x in kam:
        assert x.get("kamera_id") in ids, x["id"]
    assert len({x["kamera_id"] for x in kam}) == len(kam)


def test_kamera_katalogu_degismedi():
    assert len(_yukle(KAMERA)["hareketler"]) == 92


def test_plan_sozlugu_mevcut_olcek_ve_acilari_kapsar():
    plan = _yukle(PLAN)
    assert {o["en"] for o in plan["olcekler"]} >= {o["en"] for o in _kamera.OLCEKLER}
    assert {a["en"] for a in plan["acilar"]} >= {a["en"] for a in _kamera.ACILAR}
    for liste in (plan["olcekler"], plan["acilar"]):
        adlar = [o["en"] for o in liste]
        assert len(adlar) == len(set(adlar))
    # mevcut Turkce adlar korunur (GUI secim kutulari ayni etiketi gosterir)
    tr = {o["en"]: o["tr"] for o in (*_kamera.OLCEKLER, *_kamera.ACILAR)}
    for o in (*plan["olcekler"], *plan["acilar"]):
        if o["en"] in tr:
            assert o["ad_tr"] == tr[o["en"]]
    ekler = [o["en"] for o in plan["olcekler"] if o["en"] not in {x["en"] for x in _kamera.OLCEKLER}]
    assert len(ekler) >= 4


# ---- kaynak metinle ortusme (yerel veri tabani varsa) ----
def _beste_kayan(metin, n=7):
    s = re.findall(r"[a-z0-9']+", metin.lower())
    return {" ".join(s[i:i + n]) for i in range(len(s) - n + 1)}


@pytest.mark.skipif(not (MELIES_DB.is_file() and VVSVS_DB.is_file()), reason="yerel kaynak veri tabanlari yok")
def test_istem_parcasi_kaynak_metinden_kopya_degil():
    kaynak = set()
    for db in (MELIES_DB, VVSVS_DB):
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
        for (metin,) in con.execute("select content from documents"):
            kaynak |= _beste_kayan(metin)
        con.close()
    for oge in _tum_ogeler():
        ortak = _beste_kayan(oge["istem_parcasi"]) & kaynak
        assert not ortak, (oge.get("id") or oge.get("en"), sorted(ortak)[:2])


def test_credits_iki_kaynagi_anar():
    t = CREDITS.read_text(encoding="utf-8")
    assert "Melies" in t and "VVSVS" in t

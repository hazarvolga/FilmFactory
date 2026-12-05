"""Faz 1.3 (Gece Limani): tum takeler RED (gurultu 1,58-2,01), pilot her plani 3 kez yeniden cekti.

RED nedeni siniflanir: donuk (orta akis <= 0,05), kare (kare sayisi uyusmuyor), gurultu (gurultu > 1,5, akis iyi).
donuk ve kare icin yeniden deneme surer; gurultu icin en fazla 1 yeniden deneme yapilir, ikinci de yalniz gurultuden
RED olursa en dusuk gurultulu take YEDEK isaretlenir. SECILDI yonetmenindir; kod asla SECILDI yazmaz."""
import csv
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))

import _ortak  # noqa: E402
import cekim_kuyrugu as ck  # noqa: E402


def test_red_nedeni_siniflanir():
    assert ck.red_sinifi(56, 56, 1.8, 0.15) == "gurultu"
    assert ck.red_sinifi(56, 56, 1.8, 0.03) == "donuk"          # akis kotuyse gurultu degil donuk
    assert ck.red_sinifi(56, 56, 1.0, 0.05) == "donuk"
    assert ck.red_sinifi(41, 56, 1.0, 0.2) == "kare"
    assert ck.red_sinifi(56, 56, 1.2, 0.2) == ""                # gecti


def _sahte_cek(sonuclar):
    """sonuclar: [(kapi, sinif, gurultu)] -> cek(guncel, n) -> olcum sozlugu."""
    cagri = []

    def cek(guncel, n):
        kapi, sinif, gur = sonuclar[n - 1]
        cagri.append(n)
        return {"kapi": kapi, "sinif": sinif, "gurultu": gur, "take": f"t{n}"}
    return cek, cagri


def test_gurultu_icin_en_fazla_bir_deneme_ve_yedek():
    cek, cagri = _sahte_cek([("RED", "gurultu", 1.62), ("RED", "gurultu", 1.9), ("GECTI", "", 1.0)])
    sonuc = ck.akilli_yeniden_dene({"id": "a", "seed": 42}, {"kapi": "RED", "sinif": "gurultu", "gurultu": 1.7,
                                                              "take": "t0"}, cek, 3)
    assert cagri == [1]
    assert not sonuc["basarili"]
    assert sonuc["yedek"] == "t1"                               # 1.62 < 1.7
    assert "dailies" in sonuc["uyari"] and "gürültü" in sonuc["uyari"]


def test_ilk_take_en_dusuk_gurultuluyse_yedek_odur():
    cek, _ = _sahte_cek([("RED", "gurultu", 1.95)])
    sonuc = ck.akilli_yeniden_dene({"id": "a"}, {"kapi": "RED", "sinif": "gurultu", "gurultu": 1.58, "take": "t0"}, cek, 3)
    assert sonuc["yedek"] == "t0"


def test_donuk_ve_kare_icin_tum_denemeler_surer():
    for sinif in ("donuk", "kare"):
        cek, cagri = _sahte_cek([("RED", sinif, 1.0)] * 3)
        sonuc = ck.akilli_yeniden_dene({"id": "a"}, {"kapi": "RED", "sinif": sinif, "gurultu": 1.0, "take": "t0"}, cek, 3)
        assert cagri == [1, 2, 3] and not sonuc["basarili"] and sonuc["yedek"] == ""


def test_basarili_denemede_durur():
    cek, cagri = _sahte_cek([("RED", "donuk", 1.0), ("GECTI", "", 1.0), ("GECTI", "", 1.0)])
    sonuc = ck.akilli_yeniden_dene({"id": "a"}, {"kapi": "RED", "sinif": "donuk", "gurultu": 1.0, "take": "t0"}, cek, 3)
    assert cagri == [1, 2] and sonuc["basarili"]


def test_donuktan_gurultuye_donerse_bir_gurultu_denemesinden_sonra_durur():
    cek, cagri = _sahte_cek([("RED", "gurultu", 1.6), ("RED", "gurultu", 1.7), ("RED", "gurultu", 1.8)])
    sonuc = ck.akilli_yeniden_dene({"id": "a"}, {"kapi": "RED", "sinif": "donuk", "gurultu": 1.0, "take": "t0"}, cek, 3)
    assert cagri == [1, 2]
    assert sonuc["yedek"] == "t1"                               # donuk ilk take yedek adayi degil


def test_yeniden_deneme_kapaliysa_cekilmez():
    cek, cagri = _sahte_cek([])
    sonuc = ck.akilli_yeniden_dene({"id": "a"}, {"kapi": "RED", "sinif": "gurultu", "gurultu": 1.7, "take": "t0"}, cek, 0)
    assert cagri == [] and sonuc["yedek"] == ""


def _log_yaz(film, satirlar):
    for s in satirlar:
        _ortak.take_log_yaz(film, s)


def _log(film):
    with open(film / "04_cekim" / "take-log.csv", newline="", encoding="utf-8") as f:
        return {r["take"]: r for r in csv.DictReader(f)}


def test_yedek_isareti_take_loga_yazilir_secildi_ezilmez(tmp_path):
    _log_yaz(tmp_path, [{"take": "t0", "shot": "a", "kapi": "RED", "hata_sinifi": "gurultu"},
                        {"take": "t1", "shot": "a", "kapi": "RED", "karar": "SECILDI"}])
    assert ck.yedek_isaretle(tmp_path, "t0", "gürültü sınırın üstünde")
    assert not ck.yedek_isaretle(tmp_path, "t1", "x")           # yonetmenin karari korunur
    log = _log(tmp_path)
    assert log["t0"]["karar"] == "YEDEK" and "gürültü" in log["t0"]["not"]
    assert log["t1"]["karar"] == "SECILDI"
    assert log["t0"]["hata_sinifi"] == "gurultu"

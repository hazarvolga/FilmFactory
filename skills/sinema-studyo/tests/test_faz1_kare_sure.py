"""Faz 1.2 (Gece Limani): plan 6 sn, orta katman 56 kare (2,33 sn) cekti; kimse uyarilmadi.

Kare sayisi plan suresinden 17k+5 izgarasinin en yakin degerine yuvarlanir, katman tavaniyla kirpilir ve kirpma acik
Turkce uyariyla (take-log `not` alanina da) yazilir. Kurgu, plan suresinin cok altinda kalan klibi uyarir."""
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))

import cekim_kuyrugu as ck  # noqa: E402
import kurgu_cikar  # noqa: E402


def test_sure_izgaranin_en_yakin_degerine_yuvarlanir():
    assert ck.kare_sec({"id": "a", "duration_s": 6}, 1000)[0] == 141          # 144 -> 141 (158 degil)
    assert ck.kare_sec({"id": "a", "duration_s": 2.33}, 1000)[0] == 56
    assert ck.kare_sec({"id": "a", "duration_s": 3}, 1000)[0] == 73           # 72 -> 73
    assert ck.kare_sec({"id": "a", "duration_s": 0.1}, 1000)[0] == 5
    for s in (1, 2.5, 4, 6, 8.7):
        assert ck.kare_izgarasi(ck.kare_sec({"id": "a", "duration_s": s}, 1000)[0])


def test_katman_tavani_kirpilir_ve_acik_uyari_yazilir():
    kare, uyari = ck.kare_sec({"id": "sc01_sh01", "duration_s": 6}, 56, katman="orta")
    assert kare == 56
    assert "plan 6 sn" in uyari and "orta" in uyari and "en fazla 2,3 sn" in uyari


def test_uzun_katman_varsa_oneri_yazilir():
    _, uyari = ck.kare_sec({"id": "a", "duration_s": 6}, 56, katman="orta", init=True)
    assert "taslak" in uyari and "8 sn" in uyari
    _, uyari_kilit = ck.kare_sec({"id": "a", "duration_s": 12}, 56, katman="kilit", init=True)
    assert "taslak" in uyari_kilit
    _, uyari_taslak = ck.kare_sec({"id": "a", "duration_s": 12}, 192, katman="taslak", init=True)
    assert "katman taslak en fazla 8 sn" in uyari_taslak and "öneri" not in uyari_taslak


def test_sigan_plan_uyarisiz():
    assert ck.kare_sec({"id": "a", "duration_s": 2}, 56, katman="orta") == (56, "")


def test_kurgu_kisa_klip_uyarisi():
    m = kurgu_cikar.kisa_klip_uyarisi("sc01_sh01", 6.0, 56, 24)
    assert "%39" in m and "klip plandan kısa" in m and "sc01_sh01" in m
    assert "donmuş" not in m and "dondur" not in m          # inceleme minor: olmayan dondurmadan soz edilmez
    assert "2,3 sn" in m                                   # oneri: plan suresini klip suresine indir
    assert kurgu_cikar.kisa_klip_uyarisi("a", 6.0, 141, 24) == ""          # oran 1,02
    assert kurgu_cikar.kisa_klip_uyarisi("a", 3.0, 56, 24) == ""           # oran 1,29 <= 1,5
    assert kurgu_cikar.kisa_klip_uyarisi("a", 0, 56, 24) == ""             # plan suresi yok


def test_kurgu_uyarilari_shotlist_suresine_bakar(tmp_path):
    import json
    film = tmp_path / "f"
    (film / "03_previz").mkdir(parents=True)
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": [
        {"id": "a", "duration_s": 6}, {"id": "b", "duration_s": 2}]}), encoding="utf-8")
    olaylar = [{"shot": "a", "giris": 0, "cikis": 56}, {"shot": "b", "giris": 0, "cikis": 56}]
    uyarilar = kurgu_cikar.kisa_klip_uyarilari(film, olaylar, 24)
    assert len(uyarilar) == 1 and "a:" in uyarilar[0]

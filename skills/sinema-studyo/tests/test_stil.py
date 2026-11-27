"""Faz C: brief'teki kurgu/yonetmen tarzi alani okunur, 'otomatik' ton ve sureden stil onerir."""
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _stil  # noqa: E402
import dinamik  # noqa: E402


def _film(tmp_path, satirlar):
    (tmp_path / "00_brief").mkdir()
    (tmp_path / "00_brief" / "brief.md").write_text("# Brief\n\n" + "\n".join(satirlar) + "\n", encoding="utf-8")
    return tmp_path


def test_stil_adlari_dinamik_ile_ayni():
    assert set(_stil.STIL_ADLARI) == set(dinamik.STIL)


def test_alan_yoksa_veya_ipucu_ise_stil_yok(tmp_path):
    assert _stil.brief_stil(_film(tmp_path, ["- Ton / duygu: sakin"])) is None
    f2 = tmp_path / "b"
    f2.mkdir()
    assert _stil.brief_stil(_film(f2, ["- Kurgu / yönetmen tarzı (otomatik | murch | kahn):"])) is None
    f3 = tmp_path / "c"
    f3.mkdir()
    assert _stil.brief_stil(_film(f3, ["- Kurgu / yönetmen tarzı: (otomatik | murch)"])) is None


def test_adli_stil_okunur_ve_gecersiz_ad_yok_sayilir(tmp_path):
    assert _stil.brief_stil(_film(tmp_path, ["- Kurgu / yönetmen tarzı: Murch"])) == "murch"
    f2 = tmp_path / "b"
    f2.mkdir()
    assert _stil.brief_stil(_film(f2, ["- Kurgu / yönetmen tarzı: spielberg"])) is None


def test_otomatik_tondan_stil_onerir(tmp_path):
    f = _film(tmp_path, ["- Süre hedefi: 3 dk", "- Ton / duygu: gerilimli, tekinsiz", "- Kurgu / yönetmen tarzı: otomatik"])
    assert _stil.brief_stil(f) == "lee-smith"
    f2 = tmp_path / "b"
    f2.mkdir()
    assert _stil.brief_stil(_film(f2, ["- Süre hedefi: 30 sn", "- Ton / duygu:", "- Kurgu / yönetmen tarzı: otomatik"])) == "fragman-evi"
    f3 = tmp_path / "c"
    f3.mkdir()
    assert _stil.brief_stil(_film(f3, ["- Süre hedefi: 10 dk", "- Ton / duygu: kurumsal, güvenilir", "- Kurgu / yönetmen tarzı: otomatik"])) == "kahn"


def test_hareket_yonu_hizli_stil_artı_yavas_stil_eksi():
    assert _stil.hareket_yonu("sixel") == 1
    assert _stil.hareket_yonu("tarkovsky") == -1
    assert _stil.hareket_yonu("murch") == -1
    assert _stil.hareket_yonu("fragman-evi") == 0
    assert _stil.hareket_yonu(None) == 0


def test_kesme_carpani_dinamik_ile_ayni():
    assert {k: v["carpan"] for k, v in dinamik.STIL.items()} == _stil.KESME_CARPANI


def test_take_puani_stile_gore_hareketi_tercih_eder():
    import oto
    hareketli = {"katman": "taslak", "kapi": "GECTI", "gurultu": "0", "orta_akis": "0.5"}
    sakin = {"katman": "taslak", "kapi": "GECTI", "gurultu": "0", "orta_akis": "0.02"}
    assert oto._take_puanla(hareketli, "sixel") > oto._take_puanla(sakin, "sixel")
    assert oto._take_puanla(sakin, "tarkovsky") > oto._take_puanla(hareketli, "tarkovsky")
    assert oto._take_puanla(hareketli) == oto._take_puanla(sakin)  # stil yok: eski puanlama
    assert oto._take_puanla({"katman": "taslak"}, "sixel") == oto._take_puanla({"katman": "taslak"})  # akis bos: etkisiz


def test_dailies_oto_sec_brief_stilini_kullanir(tmp_path):
    import csv
    import oto
    film = _film(tmp_path, ["- Kurgu / yönetmen tarzı: sixel"])
    (film / "04_cekim").mkdir()
    with (film / "04_cekim" / "take-log.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["shot", "katman", "kapi", "gurultu", "orta_akis", "take", "karar", "not"])
        w.writeheader()
        w.writerow({"shot": "s1", "katman": "taslak", "kapi": "GECTI", "gurultu": "0", "orta_akis": "0.5", "take": "hareketli", "karar": ""})
        w.writerow({"shot": "s1", "katman": "taslak", "kapi": "GECTI", "gurultu": "0", "orta_akis": "0.02", "take": "sakin", "karar": ""})
    assert oto._dailies_oto_sec(film) == 1
    satirlar = list(csv.DictReader((film / "04_cekim" / "take-log.csv").open(encoding="utf-8")))
    assert [r["take"] for r in satirlar if r["karar"] == "SECILDI"] == ["hareketli"]


def test_ritim_penceresi_klip_araligindan_tasmaz():
    assert dinamik.kare_penceresi(0.08, 2.3, 24, 0, 56) == (1, 56)  # 2+55 -> 57 > 56: sona dayanir, bas kayar
    assert dinamik.kare_penceresi(0.0, 1.0, 24, 0, 56) == (0, 24)
    assert dinamik.kare_penceresi(1.0, 5.0, 24, 0, 56) == (0, 56)       # klipten uzun istek: tum klip
    assert dinamik.kare_penceresi(0.5, 1.0, 24, 10, 56) == (12, 36)

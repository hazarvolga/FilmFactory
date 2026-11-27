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


def test_ses_yerlesimi_ritim_suresine_esler_muzik_dokunulmaz():
    eski = [5.0, 5.0, 5.0]          # duz kurgu: 0-5, 5-10, 10-15
    yeni = [2.0, 4.0, 1.0]          # ritim: 0-2, 2-6, 6-7
    ses = [
        {"rol": "music", "dosya": "m.wav", "at": 0},
        {"rol": "effects", "dosya": "e1.wav", "at": 0.0, "sure": 3.0},    # 1. klibin basi -> 0.0
        {"rol": "effects", "dosya": "e2.wav", "at": 7.5, "sure": 1.0},    # 2. klibin ortasi (yari) -> 2 + 0.5*4 = 4.0
        {"rol": "effects", "dosya": "e3.wav", "at": 14.0, "sure": 3.0},   # 3. klip, 0.8 -> 6.8, sure 0.2'ye kirpilir
        {"rol": "ambience", "dosya": "a.wav", "at": 0.0, "sure": 10.0},   # sure toplam 7 sn'ye kirpilir
        {"rol": "effects", "dosya": "e4.wav", "at": 20.0, "sure": 1.0},   # eski toplamin disinda -> dusurulur
    ]
    sonuc = dinamik.ses_yeniden_yerlestir(ses, eski, yeni)
    ad = {s["dosya"]: s for s in sonuc}
    assert ad["m.wav"] == ses[0]
    assert ad["e1.wav"]["at"] == 0.0 and ad["e1.wav"]["sure"] == 3.0
    assert ad["e2.wav"]["at"] == 4.0
    assert abs(ad["e3.wav"]["at"] - 6.8) < 1e-6 and abs(ad["e3.wav"]["sure"] - 0.2) < 1e-6
    assert ad["a.wav"]["sure"] == 7.0
    assert "e4.wav" not in ad
    assert ses[1]["at"] == 0.0 and ses[2]["at"] == 7.5  # girdi degismez


def test_sfx_yerlesimi_plan_suresinden_gercek_take_suresine_tasinir(tmp_path, monkeypatch):
    import json
    import oto
    (tmp_path / "06_ses").mkdir()
    (tmp_path / "06_ses" / "ses_taslagi.json").write_text(json.dumps({"sahneler": [
        {"sahne": 1, "giris": 0.0, "cikis": 5.0}, {"sahne": 2, "giris": 5.0, "cikis": 10.0}]}), encoding="utf-8")
    ed = {"klipler": [{"shot": "a", "take": "a.mp4"}, {"shot": "b", "take": "b.mp4"}]}
    sfx = [{"rol": "effects", "dosya": "x", "at": 6.0, "sure": 1.0}, {"rol": "effects", "dosya": "y", "at": 0.5, "sure": 1.0}]
    monkeypatch.setattr(oto._ortak, "ffprobe_sure", lambda p: 2.0 if str(p).endswith("a.mp4") else 3.0)
    sonuc = {s["dosya"]: s["at"] for s in oto._sfx_gercek_sureye_esle(tmp_path, ed, sfx)}
    assert sonuc == {"x": 2.6, "y": 0.2}   # 2. klip: 2 + (1/5)*3 ; 1. klip: 0.5/5*2
    # sureler okunamazsa (take dosyasi yok -> 0) yerlesim aynen kalir
    monkeypatch.setattr(oto._ortak, "ffprobe_sure", lambda p: 0.0)
    assert oto._sfx_gercek_sureye_esle(tmp_path, ed, sfx) == sfx
    # klip sayisi plandan farkliysa dokunulmaz
    assert oto._sfx_gercek_sureye_esle(tmp_path, {"klipler": [{"shot": "a", "take": "a.mp4"}]}, sfx) == sfx


def test_vurus_izgarasi_basa_dogru_uzatilir():
    izgara = dinamik.vurus_izgarasi([3.6, 4.1, 4.6], 0.5, 6.0)
    assert izgara[0] < 0.5 and abs(izgara[0] - 0.1) < 1e-6   # 3.6 - 7*0.5
    assert all(abs((b - a) - 0.5) < 1e-6 for a, b in zip(izgara, izgara[1:]))
    assert izgara[-1] >= 6.0


def test_kesme_hedefi_klip_icinde_kalir_ve_vurusa_oturur():
    izgara = [round(0.1 + 0.5 * i, 3) for i in range(20)]   # 0.1, 0.6, 1.1 ...
    # t=0, klip 2.33 sn, istenen 2.5 sn: klibe sigan en yakin vurus 2.1 (ya da 2.6 sigmaz)
    assert dinamik.kesme_hedefi(0.0, 2.33, 2.5, izgara) == 2.1
    # klip uzunsa istenene en yakin vurus
    assert dinamik.kesme_hedefi(2.1, 5.0, 2.0, izgara) == 4.1
    # klibe hic vurus sigmiyorsa klibin sonu
    assert dinamik.kesme_hedefi(0.0, 0.3, 1.0, izgara) == 0.3


def test_hareket_tepesi_klibin_tutulan_araligindaki_en_hareketli_ani_verir():
    from _ses_zaman import hareket_tepesi
    egri = [0.1, 0.1, 0.9, 0.2, 0.1, 0.1, 0.1, 0.8]          # 12 fps: tepe idx 2 (0.167 sn), ikinci tepe idx 7 (0.583 sn)
    assert abs(hareket_tepesi(egri, 12, 0.0, 1.0) - 2 / 12) < 1e-6
    assert abs(hareket_tepesi(egri, 12, 0.3, 1.0) - (7 / 12 - 0.3)) < 1e-6   # aralik disindaki tepe sayilmaz, goreli sure
    assert hareket_tepesi([0.0, 0.0, 0.0], 12, 0.0, 1.0) is None            # duz egri: tepe yok
    assert hareket_tepesi([], 12, 0.0, 1.0) is None


def test_efekt_hareket_tepesine_oturur_ortam_oransal_kalir():
    eski, yeni = [5.0, 5.0], [4.0, 3.0]
    ses = [{"rol": "effects", "dosya": "e", "at": 5.3, "sure": 1.0},          # 2. klip, tek efekt -> tepe 1.2 sn
           {"rol": "ambience", "dosya": "a", "at": 5.0, "sure": 2.0}]
    sonuc = {s["dosya"]: s for s in dinamik.ses_yeniden_yerlestir(ses, eski, yeni, tepeler=[None, 1.2])}
    assert abs(sonuc["e"]["at"] - (4.0 + 1.2 - 0.15)) < 1e-6   # tepeden 0.15 sn once baslar
    assert sonuc["a"]["at"] == 4.0                              # ortam klip basinda
    # iki efekt ayni klipteyse tepe kullanilmaz (oransal)
    ses2 = [{"rol": "effects", "dosya": "e1", "at": 5.0, "sure": 0.5}, {"rol": "effects", "dosya": "e2", "at": 7.5, "sure": 0.5}]
    s2 = {s["dosya"]: s["at"] for s in dinamik.ses_yeniden_yerlestir(ses2, eski, yeni, tepeler=[None, 1.2])}
    assert s2 == {"e1": 4.0, "e2": 5.5}

"""sinema-studyo birim testleri (GPU, model ve ag gerektirmez). Calistirma: pytest

Kapsam: bolge/lisans kapisi, brief kapisi, durum etiketleri, zaman kodu, kare boyutu, haklar kaydi,
SRT okuma, metin katmani renk donusumu ve PNG uretimi. Uctan uca hat: tests/smoke.py.
"""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))

import _metin  # noqa: E402
import _ortak  # noqa: E402
import durum  # noqa: E402


@pytest.fixture(autouse=True)
def bos_ayar(tmp_path, monkeypatch):
    """Kullanici config.json'u testleri etkilemesin."""
    monkeypatch.setenv("SINEMA_CONFIG", str(tmp_path / "yok.json"))


# ---------------------------------------------------------------- bolge / H3 lisans kapisi
@pytest.mark.parametrize("girdi, beklenen", [
    (["tr"], ["TR"]),
    ("TR, DE", ["TR", "DE"]),
    ("tr;fr / az", ["TR", "FR", "AZ"]),
    ("TR", ["TR"]),
    (None, []),
    ([], []),
])
def test_bolge_listesi_metin_ve_liste_okur(girdi, beklenen):
    assert _ortak.bolge_listesi(girdi) == beklenen


@pytest.mark.parametrize("territory", ["TR, DE", ["TR", "US"], "Global", ["EU"], ["GB"], ["KR"], ["EL"]])
def test_h3_kapisi_yasakli_bolgeyi_reddeder(territory):
    assert "lisans disi" in _ortak.h3_bolge_sorunu({"territory": territory, "h3_lisans_kabul": True})


def test_h3_kapisi_bos_bolgeyi_reddeder():
    assert "bos" in _ortak.h3_bolge_sorunu({"territory": [], "h3_lisans_kabul": True})


def test_h3_kapisi_lisans_kabulu_ister():
    assert "h3_lisans_kabul" in _ortak.h3_bolge_sorunu({"territory": ["TR"]})
    assert "h3_lisans_kabul" in _ortak.h3_bolge_sorunu({"territory": ["TR"], "h3_lisans_kabul": "true"})


def test_h3_kapisi_tr_ve_kabulle_gecer():
    assert _ortak.h3_bolge_sorunu({"territory": ["TR", "AZ"], "h3_lisans_kabul": True}) == ""


# ---------------------------------------------------------------- brief kapisi
def _brief(film, metin):
    p = film / "00_brief" / "brief.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(metin, encoding="utf-8")


def test_bos_sablon_brief_reddedilir(tmp_path):
    sablon = (SCRIPTS.parent / "templates" / "brief.md").read_text(encoding="utf-8")
    _brief(tmp_path, sablon)
    assert _ortak.brief_dolu_satir(tmp_path / "00_brief" / "brief.md") == 0
    assert "brief doldurulmamis" in _ortak.brief_sorunu(tmp_path)


def test_dolu_brief_gecer(tmp_path):
    _brief(tmp_path, "# Brief\n\n- Amac: fragman\n- Sure: 60 sn\n- Platform: YouTube\n"
                     "- **Gosterim bolgesi:** TR\n- Ton: karanlik\n- Muzik: ACE-Step\n")
    assert _ortak.brief_sorunu(tmp_path) == ""


def test_parantez_aciklamasi_alan_sayilmaz(tmp_path):
    _brief(tmp_path, "- Bolge: (ayni kodu shotlist'e yaz)\n- Amac:\n- Ton:\n")
    assert _ortak.brief_dolu_satir(tmp_path / "00_brief" / "brief.md") == 0


def test_brief_yoksa_reddedilir(tmp_path):
    assert _ortak.brief_sorunu(tmp_path)


# ---------------------------------------------------------------- durum etiketleri
def _asama(*durumlar):
    return [(f"{i} A", ok, "") for i, ok in enumerate(durumlar)]


def test_durum_sonraki_tamamsa_eksik_asama_atlandi():
    assert durum.durum_etiketleri(_asama(False, True, False, True, False)) == [
        "ATLANDI", "tamam", "ATLANDI", "tamam", "SIRADAKI"]


def test_durum_bastan_ilk_eksik_siradaki():
    assert durum.durum_etiketleri(_asama(True, False, False)) == ["tamam", "SIRADAKI", "bekliyor"]


def test_durum_hic_baslanmamis():
    assert durum.durum_etiketleri(_asama(False, False)) == ["SIRADAKI", "bekliyor"]


# ---------------------------------------------------------------- zaman kodu, kare boyutu, haklar
@pytest.mark.parametrize("tc, sn", [("00:00:01:12", 1.5), ("62.5", 62.5),
                                    ("01:00", 1.0),  # kisa TC sagdan hizalanir: SS:FF (SMPTE)
                                    ("00:00:02;00", 2.0)])
def test_tc_sn(tc, sn):
    assert _ortak.tc_sn(tc, 24) == pytest.approx(sn)


def test_sn_tc_geri_donus():
    assert _ortak.sn_tc(_ortak.tc_sn("00:01:02:12", 24), 24) == "00:01:02:12"


@pytest.mark.parametrize("oran, boyut", [("16:9", (1344, 768)), ("9:16", (768, 1344)), ("21:9", (1344, 576)),
                                         ("2.39:1", (1344, 576)), (None, (1344, 768))])
def test_kare_boyutu(oran, boyut):
    assert _ortak.kare_boyutu(oran) == boyut
    assert all(x % 16 == 0 for x in boyut)


def test_kare_boyutu_bilinmeyen_oran_hata():
    with pytest.raises(SystemExit):
        _ortak.kare_boyutu("7:3")


def test_haklar_ekle_ayni_dosyayi_tekrarlamaz(tmp_path):
    _ortak.haklar_ekle(tmp_path, "music", {"file": "MX.wav", "license": "MIT"})
    _ortak.haklar_ekle(tmp_path, "music", {"file": "MX.wav", "license": "MIT"})
    _ortak.haklar_ekle(tmp_path, "people", {"name": "Anlatici", "consent": "yazili"})
    _ortak.haklar_ekle(tmp_path, "people", {"name": "Ikinci", "consent": "yazili"})
    r = json.loads((tmp_path / "08_teslim" / "rights.json").read_text(encoding="utf-8"))
    assert len(r["music"]) == 1
    assert [x["name"] for x in r["people"]] == ["Anlatici", "Ikinci"]


# ---------------------------------------------------------------- metin katmani
def test_srt_oku(tmp_path):
    srt = tmp_path / "a.srt"
    srt.write_text("﻿1\r\n00:00:00,500 --> 00:00:02,000\r\n<i>Şimdi</i> ışık\r\n\r\n"
                   "2\r\n00:00:02.200 --> 00:00:03,800\r\nİki\r\nsatır\r\n", encoding="utf-8")
    assert _metin.srt_oku(srt) == [(0.5, 2.0, "Şimdi ışık"), (2.2, 3.8, "İki\nsatır")]


@pytest.mark.parametrize("ffmpeg_renk, css", [
    ("white", "white"), ("0x888888", "#888888"), ("0x000000@0.35", "rgba(0,0,0,0.35)"),
    ("#ffffff@0.85", "rgba(255,255,255,0.85)")])
def test_renk_css(ffmpeg_renk, css):
    assert _metin._renk_css(ffmpeg_renk) == css


def _boyut_ve_alfa(png):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height,pix_fmt", "-of", "json", str(png)],
                       capture_output=True, text=True, check=True)
    s = json.loads(r.stdout)["streams"][0]
    return s["width"], s["height"], s["pix_fmt"]


@pytest.mark.skipif(not shutil.which("ffprobe"), reason="ffprobe yok")
def test_metin_png_opencv_yedegi_seffaf_ve_tam_boyut(tmp_path, monkeypatch):
    pytest.importorskip("cv2")
    monkeypatch.setattr(_metin, "chrome_yolu", lambda: None)
    out = _metin.png("Şık başlık", tmp_path / "t.png", 320, 48, boy=20, hiza="center", dikey="center")
    assert _boyut_ve_alfa(out) == (320, 48, "rgba")


@pytest.mark.skipif(not _metin.chrome_yolu() or not shutil.which("ffprobe"), reason="Chrome/ffprobe yok")
def test_metin_png_chrome_seffaf_ve_tam_boyut(tmp_path):
    out = _metin.png("Gece çöktü\nİkinci satır", tmp_path / "c.png", 400, 120, boy=24, kutu="0x000000@0.4")
    assert _boyut_ve_alfa(out) == (400, 120, "rgba")


def test_metin_png_hic_motor_yoksa_hata(tmp_path, monkeypatch):
    monkeypatch.setattr(_metin, "chrome_yolu", lambda: None)
    monkeypatch.setitem(sys.modules, "cv2", None)  # import cv2 -> ImportError
    with pytest.raises(SystemExit):
        _metin.png("x", tmp_path / "x.png", 10, 10)


def test_sinema_surum_tutarli():
    r = subprocess.run([sys.executable, str(SCRIPTS / "sinema.py"), "surum"], capture_output=True, text=True,
                       env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
    assert r.stdout.strip() == f"sinema-studyo {_ortak.SURUM}"
    assert _ortak.SURUM in (SCRIPTS.parent / "CHANGELOG.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("katman, oran, beklenen", [
    ("taslak", None, (640, 384)),
    ("taslak", "16:9", (640, 384)),
    ("kilit", "16:9", (1344, 768)),
    ("taslak", "21:9", (768, 320)),
    ("orta", "21:9", (1152, 480)),
    ("kilit", "2.39:1", (1344, 576)),
    ("taslak", "9:16", (384, 640)),
    ("kilit", "9:16", (768, 1344)),
])
def test_cekim_katman_coz_oranlar(katman, oran, beklenen):
    import cekim_kuyrugu
    kt = cekim_kuyrugu.katman_coz(katman, oran)
    assert (kt["w"], kt["h"]) == beklenen
    assert kt["w"] % 16 == 0 and kt["h"] % 16 == 0


# ---------------------------------------------------------------- Faz 2 gorsel/renk/kurgu testleri
def test_prompt_kur_gorsel_kurallar_ve_asset_state():
    import cekim_kuyrugu
    cont = {
        "capture_lock": "2.39:1 anamorphic",
        "grade_lock": "neutral Rec.709",
        "characters": {"kaptan": "weathered Ottoman captain"},
        "locations": {"kamara": "dark oak cabin"},
        "time_of_day": {"gece": "midnight"},
        "asset_states": {"storm_wet": "soaked wool coat dripping rainwater"},
        "gorsel_kurallar": {
            "bakis_yonu": "never looking at camera",
            "anatomi": "five natural fingers",
            "fizik": "no floating props",
        },
        "audio_default": "creaking timber",
    }
    shot = {
        "id": "sc01_sh01",
        "size": "Medium shot",
        "characters": ["kaptan"],
        "location": "kamara",
        "time": "gece",
        "action": "traces map",
        "asset_state": "storm_wet",
    }
    p = cekim_kuyrugu.prompt_kur(shot, cont)
    pl = p.lower()
    assert "soaked wool coat dripping rainwater" in pl
    assert "never looking at camera." in pl
    assert "five natural fingers." in pl
    assert "no floating props." in pl


def test_kilit_keyframe_kontrol_dusuk_cozunurlugu_reddeder(monkeypatch):
    import cekim_kuyrugu
    monkeypatch.setattr(cekim_kuyrugu, "goruntu_genislik", lambda _: 640)
    with pytest.raises(SystemExit) as exc:
        cekim_kuyrugu.kilit_keyframe_kontrol("kilit", ("keyframe", "taslak.png"), zorla=False)
    assert exc.value.code == 3
    # --zorla veya taslak katmani veya >=1000px gecer
    cekim_kuyrugu.kilit_keyframe_kontrol("kilit", ("keyframe", "taslak.png"), zorla=True)
    cekim_kuyrugu.kilit_keyframe_kontrol("taslak", ("keyframe", "taslak.png"), zorla=False)
    monkeypatch.setattr(cekim_kuyrugu, "goruntu_genislik", lambda _: 1344)
    cekim_kuyrugu.kilit_keyframe_kontrol("kilit", ("keyframe", "kilit.png"), zorla=False)


def test_gorsel_lineer_harman_koyu_haleyi_onler():
    np = pytest.importorskip("numpy")
    import gorsel
    bg = np.zeros((2, 2, 3), dtype=np.float64)
    fg = np.full((2, 2, 3), 255.0, dtype=np.float64)
    alfa = np.full((2, 2, 1), 0.5, dtype=np.float64)
    lin = gorsel.lineer_harman(bg, fg, alfa)
    # Gamma 2.2 lineer orta nokta (~186) > gamma uint8 orta nokta (127.5)
    assert float(lin.mean()) > 180.0
    assert float(gorsel.lineer_harman(bg, fg, np.zeros_like(alfa)).max()) == pytest.approx(0.0)
    assert float(gorsel.lineer_harman(bg, fg, np.ones_like(alfa)).min()) == pytest.approx(255.0)
    # Tum 0..255 degerlerinde alfa==0 iken sifir piksel kaymasi (gorsel duzelt bolge disi garantisi)
    tum = np.arange(256, dtype=np.uint8).reshape(16, 16, 1).repeat(3, axis=2)
    z = np.zeros((16, 16, 1), dtype=np.float64)
    o = np.ones((16, 16, 1), dtype=np.float64)
    assert np.array_equal(gorsel.lineer_harman(tum, 255 - tum, z).astype(np.uint8), tum)
    assert np.array_equal(gorsel.lineer_harman(tum, 255 - tum, o).astype(np.uint8), 255 - tum)


def test_color_subtractive_yogunluk():
    import color
    base = {"contrast": 1.0, "saturation": 1.3, "temp": 0.0, "tint": 0.0, "lift": 0.0, "gamma": 1.0, "gain": 1.0,
            "shadows_tint": (0, 0, 0), "highlights_tint": (0, 0, 0), "fade": 0.0}
    add_rgb = color.transform(0.8, 0.2, 0.2, {**base, "subtractive": False})
    sub_rgb = color.transform(0.8, 0.2, 0.2, {**base, "subtractive": True})
    assert sum(sub_rgb) < sum(add_rgb)
    # Notr gri degismez
    assert color.transform(0.5, 0.5, 0.5, {**base, "subtractive": True}) == pytest.approx([0.5, 0.5, 0.5])


def test_dinamik_yeni_yonetmen_stilleri():
    import dinamik
    for stil in ("godard", "tarkovsky", "kurosawa"):
        assert stil in dinamik.STIL
        assert {"carpan", "efekt", "oran", "duygu", "hikaye", "montaj_hedef", "darbe"} <= set(dinamik.STIL[stil])

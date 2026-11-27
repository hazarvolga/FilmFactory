"""kod --sablon mimari: three.js ile duz cizgili (dalgalanmasiz) mimari plan (ogrenilenler.md 19)."""
import json
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _kod_mimari as km  # noqa: E402
import kod  # noqa: E402


def _cfg(html):
    bas = html.index("const CFG = ") + len("const CFG = ")
    return json.loads(html[bas:html.index(";\n", bas)])


def test_mimari_coz_varsayilanlar():
    m = km.mimari_coz({})
    assert m == km.VARSAYILAN


def test_mimari_coz_sinirlar_ve_gecersiz_secimler():
    shot = {"mimari": {"kat": 500, "modul": 0.1, "hareket": "ucan", "plan": "yamuk", "kat_yuksekligi": 9}}
    m = km.mimari_coz(shot)
    assert m["kat"] == km.SINIR["kat"][1]
    assert m["modul"] == km.SINIR["modul"][0]
    assert m["kat_yuksekligi"] == km.SINIR["kat_yuksekligi"][1]
    assert m["hareket"] == km.VARSAYILAN["hareket"]
    assert m["plan"] == km.VARSAYILAN["plan"]


def test_mimari_coz_girdiyi_degistirmez():
    shot = {"mimari": {"kat": 999}}
    km.mimari_coz(shot)
    assert shot == {"mimari": {"kat": 999}}


@pytest.mark.parametrize("w,h,beklenen", [(1920, 1080, 2), (1080, 1920, 2), (3840, 2160, 2), (8000, 4000, 1)])
def test_ssaa_coz_doku_sinirinda_kalir(w, h, beklenen):
    assert km.ssaa_coz(w, h) == beklenen
    assert max(w, h) * km.ssaa_coz(w, h) <= km.MAKS_DOKU or km.ssaa_coz(w, h) == 1


def test_html_yerel_three_internetsiz_ve_kare_sozlesmesi(tmp_path, monkeypatch):
    three = tmp_path / "node_modules" / "three"
    (three / "build").mkdir(parents=True)
    (three / "build" / "three.module.js").write_text("// three", encoding="utf-8")
    monkeypatch.setattr(km, "THREE_KOK", three)
    renk = {"bg": "#0b0f14", "accent": "#d4a24c", "fg": "#e8eef5", "muted": "#5b6b7a"}
    html = km.html_uret({"id": "sc01_sh01", "duration_s": 2.0, "mimari": {"kat": 30}}, 1080, 1920, 24, renk)
    assert (three / "build" / "three.module.js").resolve().as_uri() in html
    assert "three/addons/" in html
    assert "https://" not in html and "http://" not in html
    assert "window.READY" in html and "window.captureFrame" in html
    cfg = _cfg(html)
    assert cfg["frames"] == 48 and cfg["width"] == 1080 and cfg["height"] == 1920
    assert cfg["ssaa"] == 2 and cfg["mimari"]["kat"] == 30
    assert cfg["colors"]["accent"] == "#d4a24c"


def test_html_three_yoksa_acik_hata(tmp_path, monkeypatch):
    monkeypatch.setattr(km, "THREE_KOK", tmp_path / "yok")
    with pytest.raises(FileNotFoundError, match="three"):
        km.html_uret({"id": "x"}, 1920, 1080, 24, {"bg": "#000000", "accent": "#ffffff", "fg": "#ffffff", "muted": "#888888"})


def test_kod_mimari_sablonu_kayitli_ve_yonlendirir(monkeypatch):
    assert "mimari" in kod.SABLONLAR
    gorulen = {}

    def sahte(shot, w, h, fps, renk, overlay=False):
        gorulen.update(shot=shot["id"], w=w, h=h, overlay=overlay, renk=set(renk))
        return "<html>mimari</html>"

    monkeypatch.setattr(km, "html_uret", sahte)
    out = kod.html_uret({"id": "sc01_sh01", "duration_s": 2}, "film", "mimari", 2560, 1440, 24)
    assert out == "<html>mimari</html>"
    assert gorulen["w"] == 2560 and gorulen["h"] == 1440
    assert {"bg", "accent", "fg", "muted"} <= gorulen["renk"]

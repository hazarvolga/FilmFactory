"""Medya yaniti: HTML/SVG/XML ayni kokenden belge olarak acilmaz, her yanitta nosniff."""
import pytest
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.tests.film_root import NEW_FILM, ROOT

client = TestClient(app)
BASE = f"/api/media/{NEW_FILM}"


@pytest.fixture
def dosyalar():
    klasor = ROOT / NEW_FILM / "medya_test"
    klasor.mkdir(exist_ok=True)
    (klasor / "x.html").write_text("<script>alert(1)</script>", encoding="utf-8")
    (klasor / "x.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>', encoding="utf-8")
    (klasor / "x.xml").write_text("<a/>", encoding="utf-8")
    (klasor / "x.rss").write_text("<rss/>", encoding="utf-8")
    (klasor / "x.md").write_text("# rapor", encoding="utf-8")
    (klasor / "x.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"\0" * 32)
    return "medya_test"


@pytest.mark.parametrize("ad", ["x.html", "x.xml", "x.rss", "x.md"])
def test_izin_listesi_disi_tip_indirme_olarak_gelir(dosyalar, ad):
    r = client.get(f"{BASE}/{dosyalar}/{ad}")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/octet-stream")
    assert r.headers["content-disposition"].startswith("attachment")
    assert ad in r.headers["content-disposition"]
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["content-security-policy"] == "sandbox"


def test_svg_img_icin_turunu_korur_ama_dogrudan_acilmaz(dosyalar):
    for range_basligi in ({}, {"Range": "bytes=0-3"}):
        r = client.get(f"{BASE}/{dosyalar}/x.svg", headers=range_basligi)
        assert r.headers["content-type"].startswith("image/svg+xml")  # <img> kat plani icin gerekli
        assert r.headers["content-disposition"].startswith("attachment")
        assert r.headers["content-security-policy"] == "sandbox"
        assert r.headers["x-content-type-options"] == "nosniff"


def test_html_range_yanitinda_da_indirme(dosyalar):
    r = client.get(f"{BASE}/{dosyalar}/x.html", headers={"Range": "bytes=0-3"})
    assert r.status_code == 206
    assert r.headers["content-type"].startswith("application/octet-stream")
    assert r.headers["content-disposition"].startswith("attachment")


def test_gorsel_tipi_korunur_ve_nosniff(dosyalar):
    for range_basligi in ({}, {"Range": "bytes=0-3"}):
        r = client.get(f"{BASE}/{dosyalar}/x.png", headers=range_basligi)
        assert r.headers["content-type"] == "image/png"
        assert "content-disposition" not in r.headers
        assert r.headers["x-content-type-options"] == "nosniff"
        assert r.headers["content-security-policy"] == "sandbox"

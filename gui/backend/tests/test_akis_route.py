"""GET /api/projects/{slug}/akis: yonlendirici akis; salt okunur, 404 ve gecersiz slug."""
from __future__ import annotations

import subprocess
import sys

import pytest
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.tests.film_root import ROOT, SCRIPTS

client = TestClient(app)


@pytest.fixture()
def slug(request):
    ad = "akis-" + request.node.name.replace("_", "-")[:30]
    subprocess.run([sys.executable, str(SCRIPTS / "film_baslat.py"), ad, "--kok", str(ROOT)], check=True, capture_output=True)
    return ad


def test_yeni_film_akisi_sekiz_adimli_ve_temelden_baslar(slug):
    r = client.get(f"/api/projects/{slug}/akis")
    assert r.status_code == 200
    j = r.json()
    assert len(j["adimlar"]) == 8 and j["ilerleme"]["toplam"] == 8
    assert j["simdi"] in {"temel", "anlatim"} and j["bitti"] is False
    assert {a["durum"] for a in j["adimlar"]} <= {"yapildi", "simdi", "kilitli"}
    assert sum(1 for a in j["adimlar"] if a["durum"] == "simdi") == 1


def test_akis_dosya_yazmaz(slug):
    film = ROOT / slug
    once = {p: p.stat().st_mtime_ns for p in film.rglob("*") if p.is_file()}
    client.get(f"/api/projects/{slug}/akis")
    assert {p: p.stat().st_mtime_ns for p in film.rglob("*") if p.is_file()} == once


def test_olmayan_film_404():
    assert client.get("/api/projects/yok-boyle-film/akis").status_code == 404


def test_gecersiz_slug_reddedilir():
    assert client.get("/api/projects/..%2Fetc/akis").status_code in (400, 404, 422)


def test_hazirlik_ucu_plan_basina_durum_dondurur(slug):
    r = client.get(f"/api/projects/{slug}/story/hazirlik")
    assert r.status_code == 200
    j = r.json()
    assert set(j) >= {"planlar", "ozet", "olcek", "film_kilitleri_sablon"}
    assert j["ozet"]["toplam"] == len(j["planlar"])
    for alan in ("mekan", "saat", "kisi", "isik", "ses", "niyet", "kamera_taslak", "sure_varsayilan"):
        assert alan in j["ozet"]


def test_hazirlik_dosya_yazmaz_ve_olmayan_film_404(slug):
    film = ROOT / slug
    once = {p: p.stat().st_mtime_ns for p in film.rglob("*") if p.is_file()}
    client.get(f"/api/projects/{slug}/story/hazirlik")
    assert {p: p.stat().st_mtime_ns for p in film.rglob("*") if p.is_file()} == once
    assert client.get("/api/projects/yok-boyle-film/story/hazirlik").status_code == 404


def test_onay_ucu_yalniz_onay_isteyen_adima_verilir_ve_akis_guncellenir(slug):
    r = client.post(f"/api/projects/{slug}/akis/onay", json={"adim": "gorsel_kurallar", "not_": "tamam"})
    assert r.status_code == 200
    j = r.json()
    assert j["onay"]["gorsel_kurallar"]["not"] == "tamam" and "adimlar" in j["akis"]
    assert client.post(f"/api/projects/{slug}/akis/onay", json={"adim": "sahneler"}).status_code == 422
    assert client.post("/api/projects/yok-boyle-film/akis/onay", json={"adim": "gorsel_kurallar"}).status_code == 404


def test_onay_geri_alinabilir(slug):
    client.post(f"/api/projects/{slug}/akis/onay", json={"adim": "gorsel_kurallar"})
    r = client.delete(f"/api/projects/{slug}/akis/onay/gorsel_kurallar")
    assert r.status_code == 200
    adim = next(a for a in r.json()["adimlar"] if a["id"] == "gorsel_kurallar")
    assert adim["durum"] != "yapildi"


def test_onay_geri_alma_bilinmeyen_slug_404_onaysiz_adim_zararsiz_200(slug):
    assert client.delete("/api/projects/yok-boyle-film/akis/onay/gorsel_kurallar").status_code == 404
    r = client.delete(f"/api/projects/{slug}/akis/onay/gorsel_kurallar")  # hic onaylanmamis: zararsiz
    assert r.status_code == 200 and "adimlar" in r.json()
    client.post(f"/api/projects/{slug}/akis/onay", json={"adim": "gorsel_kurallar"})
    client.delete(f"/api/projects/{slug}/akis/onay/gorsel_kurallar")
    ikinci = client.delete(f"/api/projects/{slug}/akis/onay/gorsel_kurallar")  # ikinci kez de 200
    assert ikinci.status_code == 200
    adim = next(a for a in ikinci.json()["adimlar"] if a["id"] == "gorsel_kurallar")
    assert adim["durum"] != "yapildi"

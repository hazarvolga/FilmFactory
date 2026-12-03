"""GET /api/projects/{slug}/adimlar: omurga durum modeli; salt okunur, durust (yeni film bitmis gorunmez), 404 ve gecersiz slug."""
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
    ad = "adimlar-" + request.node.name.replace("_", "-")[:28]
    subprocess.run([sys.executable, str(SCRIPTS / "film_baslat.py"), ad, "--kok", str(ROOT)], check=True, capture_output=True)
    return ad


def test_yeni_film_omurgasi_temelden_baslar_ve_bitmemis(slug):
    r = client.get(f"/api/projects/{slug}/adimlar")
    assert r.status_code == 200
    j = r.json()
    assert [k["id"] for k in j["kararlar"]] == ["karar_a", "k1", "k2", "k3"]
    assert j["siradaki"] in {"temel", "bolge_lisans", "anlatim"}
    assert j["bitti"] is False
    assert j["kosu"]["hedef_karar"] == "karar_a"
    assert not any(a["durum"] in {"gecti", "onayli"} for a in j["adimlar"] if a["no"] and a["no"] >= 5)
    assert j["hatalar"] == []


def test_adimlar_dosya_yazmaz(slug):
    film = ROOT / slug
    once = {p: p.stat().st_mtime_ns for p in film.rglob("*") if p.is_file()}
    client.get(f"/api/projects/{slug}/adimlar")
    assert {p: p.stat().st_mtime_ns for p in film.rglob("*") if p.is_file()} == once


def test_olmayan_film_404():
    assert client.get("/api/projects/yok-boyle-film/adimlar").status_code == 404


def test_gecersiz_slug_reddedilir():
    assert client.get("/api/projects/..%2Fetc/adimlar").status_code in (400, 404, 422)


# ---------------------------------------------------------------- A5: Karar A ve kayitsiz oneri uclari

def _dna_doldur(film):
    import json
    (film / "01_bible" / "look_dna.json").write_text(json.dumps({"palet": "cold teal", "isik": "storm light"}),
                                                     encoding="utf-8")


def test_karar_a_sozsuz_ekran_notuyla_kaydedilir(slug):
    import json
    _dna_doldur(ROOT / slug)
    r = client.post(f"/api/projects/{slug}/kararlar/karar_a", json={"note": "  "})
    assert r.status_code == 200, r.text
    kayit = json.loads((ROOT / slug / "onaylar.json").read_text())["onaylar"]["karar_a"]
    assert kayit["not"] == "Ekrandan onaylandı" and kayit["kaynak"] == "yonetmen"


def test_karar_a_yonetmen_sozuyle_kaydedilir_ve_omurgada_gorunur(slug):
    import json
    _dna_doldur(ROOT / slug)
    r = client.post(f"/api/projects/{slug}/kararlar/karar_a", json={"note": "Hikâye ve look tamam."})
    assert r.status_code == 200, r.text
    kayit = json.loads((ROOT / slug / "onaylar.json").read_text())["onaylar"]["karar_a"]
    assert kayit["kaynak"] == "yonetmen" and kayit["not"] == "Hikâye ve look tamam."
    karar = next(a for a in client.get(f"/api/projects/{slug}/adimlar").json()["adimlar"] if a["id"] == "karar_a")
    assert "Hikâye ve look tamam." in karar["neden"] or karar["durum"] == "bekliyor"


def test_bilinmeyen_karar_404(slug):
    assert client.post(f"/api/projects/{slug}/kararlar/k9", json={"note": "x"}).status_code == 404


def test_kayitsiz_oneriler_ve_yok_say(slug):
    import json
    film = ROOT / slug
    sen = {"sahneler": [{"id": "s1", "no": 1, "olay": "x", "detay": True, "planlar": [],
                         "yeni_oneriler": [{"tur": "mekan", "ad": "Fırtına", "neden": "olay"}]}]}
    (film / "02_senaryo" / "senaryo.json").write_text(json.dumps(sen), encoding="utf-8")
    r = client.get(f"/api/projects/{slug}/kayitsiz-oneriler")
    assert r.status_code == 200 and [o["ad"] for o in r.json()["oneriler"]] == ["Fırtına"]
    r = client.post(f"/api/projects/{slug}/kayitsiz-oneriler/yok-say", json={"ad": "Fırtına", "tur": "mekan"})
    assert r.status_code == 200, r.text
    assert client.get(f"/api/projects/{slug}/kayitsiz-oneriler").json()["oneriler"] == []


def test_yok_say_bos_ad_422(slug):
    assert client.post(f"/api/projects/{slug}/kayitsiz-oneriler/yok-say", json={"ad": " "}).status_code == 422


def test_bozuk_continuity_sunucuyu_dusurmez_409(slug):
    yol = ROOT / slug / "continuity.json"
    saglam = yol.read_text(encoding="utf-8")
    yol.write_text("{bozuk", encoding="utf-8")
    try:
        assert client.get(f"/api/projects/{slug}/kayitsiz-oneriler").status_code == 409
        assert client.get(f"/api/projects/{slug}/adimlar").status_code == 200
    finally:  # ortak test kokunde bozuk dosya birakma: film listesi ucu onu okurken takilir
        yol.write_text(saglam, encoding="utf-8")


def test_tire_ile_baslayan_ad_ve_soz_kaydedilir(slug):
    import json
    film = ROOT / slug
    _dna_doldur(film)
    r = client.post(f"/api/projects/{slug}/kayitsiz-oneriler/yok-say", json={"ad": "-dalga", "tur": "nesne"})
    assert r.status_code == 200, r.text
    r = client.post(f"/api/projects/{slug}/kararlar/karar_a", json={"note": "-iyi, devam"})
    assert r.status_code == 200, r.text
    assert json.loads((film / "onaylar.json").read_text())["onaylar"]["karar_a"]["not"] == "-iyi, devam"


def test_kip_omurgada_gorunur_ve_degistirilir(slug):
    import json
    assert client.get(f"/api/projects/{slug}/adimlar").json()["kip"] == "otomatik"
    r = client.post(f"/api/projects/{slug}/kip", json={"kip": "yonetmen"})
    assert r.status_code == 200, r.text
    assert r.json()["kip"] == "yonetmen"
    veri = json.loads((ROOT / slug / "onaylar.json").read_text())
    assert veri["kip"] == "yonetmen" and veri["omurga_kapi"] == "engelle"


def test_bilinmeyen_kip_422(slug):
    assert client.post(f"/api/projects/{slug}/kip", json={"kip": "hizli"}).status_code == 422

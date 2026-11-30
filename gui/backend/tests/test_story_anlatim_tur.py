"""Story API: anlatim_tur (GET /story, POST anlatim-tur) ve POST plan-ice-aktar. Gecici film kokunde calisir (film_root)."""
from __future__ import annotations

import json
import subprocess
import sys

import pytest
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.tests.film_root import BRIEF, ROOT, SCRIPTS

sys.path.insert(0, str(SCRIPTS.parent / "tests"))
from _ornek_anlatim import ORNEK_ANLATIM

client = TestClient(app)
KANIT = {"kelime", "pik_satir", "kimlikli", "slugline"}


@pytest.fixture()
def slug(request):
    ad = "tur-" + request.node.name.replace("_", "-")[:30]
    subprocess.run([sys.executable, str(SCRIPTS / "film_baslat.py"), ad, "--kok", str(ROOT)], check=True, capture_output=True)
    (ROOT / ad / "00_brief" / "brief.md").write_text(BRIEF, encoding="utf-8")
    return ad


def _yaz_anlatim(slug, metin=ORNEK_ANLATIM):
    subprocess.run([sys.executable, str(SCRIPTS / "sinema.py"), "hikaye", "anlatim", str(ROOT / slug), "--metin", metin, "--json"],
                   check=True, capture_output=True)


def test_get_story_anlik_algi_yazmaz(slug):
    (ROOT / slug / "00_brief" / "anlatim.md").write_text(ORNEK_ANLATIM, encoding="utf-8")
    r = client.get(f"/api/projects/{slug}/story")
    assert r.status_code == 200
    t = r.json()["anlatim_tur"]
    assert t["tur"] == "plan_listesi" and t["otomatik"] is True and set(t["kanit"]) == KANIT
    assert t["kanit"]["pik_satir"] == 17
    assert not (ROOT / slug / "02_senaryo" / "hikaye.json").exists()      # GET hicbir sey yazmaz


def test_anlatim_kaydi_turu_saklar_ve_get_doner(slug):
    _yaz_anlatim(slug)
    t = client.get(f"/api/projects/{slug}/story").json()["anlatim_tur"]
    assert t["tur"] == "plan_listesi" and t["otomatik"] is True
    h = json.loads((ROOT / slug / "02_senaryo" / "hikaye.json").read_text(encoding="utf-8"))
    assert h["anlatim_tur"]["tur"] == "plan_listesi" and h["anlatim_tur"]["zaman"]


def test_post_anlatim_tur_yonetmen_secimi(slug):
    _yaz_anlatim(slug)
    r = client.post(f"/api/projects/{slug}/story/anlatim-tur", json={"tur": "fikir"})
    assert r.status_code == 200
    t = r.json()["anlatim_tur"]
    assert t["tur"] == "fikir" and t["otomatik"] is False and set(t["kanit"]) == KANIT
    assert client.get(f"/api/projects/{slug}/story").json()["anlatim_tur"]["otomatik"] is False


def test_post_anlatim_tur_bilinmeyen_ve_anlatimsiz(slug):
    r = client.post(f"/api/projects/{slug}/story/anlatim-tur", json={"tur": "roman"})
    assert r.status_code == 422 and "Bilinmeyen" in r.json()["detail"]
    r = client.post(f"/api/projects/{slug}/story/anlatim-tur", json={"tur": "fikir"})
    assert r.status_code == 422 and "anlatim yok" in r.json()["detail"].lower()


def test_plan_ice_aktar_dry_run_ve_yaz(slug):
    _yaz_anlatim(slug)
    sl = ROOT / slug / "03_previz" / "shotlist.json"
    once = sl.read_bytes()
    r = client.post(f"/api/projects/{slug}/story/plan-ice-aktar", json={"yaz": False})
    assert r.status_code == 200
    d = r.json()
    assert d["yazildi"] is False and len(d["planlar"]) == 17 and d["sahneler"] == 17 and d["yedek"] == ""
    assert sl.read_bytes() == once
    r = client.post(f"/api/projects/{slug}/story/plan-ice-aktar", json={"yaz": True})
    d = r.json()
    assert d["yazildi"] is True and len(d["planlar"]) == 17 and d["sahneler"] == 17 and d["yedek"]
    assert set(d) == {"yazildi", "planlar", "sahneler", "atlanan", "yedek"}
    assert len(json.loads(sl.read_text(encoding="utf-8"))["shots"]) == 17
    again = client.post(f"/api/projects/{slug}/story/plan-ice-aktar", json={"yaz": True}).json()
    assert again["yazildi"] is False and again["planlar"] == [] and len(again["atlanan"]) == 17
    st = client.get(f"/api/projects/{slug}/story").json()
    assert st["senaryo"]["durum"] == "taslak" and st["sinopsis"]["durum"] == "atlandi (plan_listesi)"


def test_plan_ice_aktar_hatalari(slug):
    r = client.post(f"/api/projects/{slug}/story/plan-ice-aktar", json={"yaz": False})
    assert r.status_code == 422 and "anlatim yok" in r.json()["detail"].lower()
    _yaz_anlatim(slug, "Bir film fikri.")
    r = client.post(f"/api/projects/{slug}/story/plan-ice-aktar", json={"yaz": True})
    assert r.status_code == 422 and "plan satiri yok" in r.json()["detail"]
    _yaz_anlatim(slug)
    sen = ROOT / slug / "02_senaryo" / "senaryo.json"
    sen.write_text(json.dumps({"sahneler": [{"id": "s01", "no": 1, "baslik": "x"}]}), encoding="utf-8")
    r = client.post(f"/api/projects/{slug}/story/plan-ice-aktar", json={"yaz": True})
    assert r.status_code == 409 and "--yeniden" in r.json()["detail"]


def test_get_story_temel_alanlari(slug):
    r = client.get(f"/api/projects/{slug}/story").json()
    assert isinstance(r["temel_hash"], str) and r["temel_hash"]
    assert r["temel_kaynak"] is None
    assert r["dramaturji_paket_onerisi"] == "film-3-perde"
    assert set(r["olcek"]) == {"sure_hedef_sn", "plan_sayisi", "toplam_sn", "ortalama_sn", "sapma_yuzde", "uyari"}
    assert r["olcek"]["sure_hedef_sn"] == 10.0
    brief = ROOT / slug / "00_brief" / "brief.md"
    brief.write_text(brief.read_text(encoding="utf-8") + "- Tür: Sosyal medya\n- Yayın hedefi: TikTok\n", encoding="utf-8")
    r2 = client.get(f"/api/projects/{slug}/story").json()
    assert r2["dramaturji_paket_onerisi"] == "dikey-9-16"
    assert r2["temel_hash"] != r["temel_hash"]
    assert not (ROOT / slug / "02_senaryo" / "hikaye.json").exists() or "temel_kaynak" not in json.loads(
        (ROOT / slug / "02_senaryo" / "hikaye.json").read_text(encoding="utf-8"))

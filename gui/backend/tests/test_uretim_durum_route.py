"""GET /uretim-durum, PUT /muzik-modu, POST/DELETE /approvals/picture-lock, DELETE /approvals/storyboard."""
from __future__ import annotations

import json
import subprocess
import sys

import pytest
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.tests.film_root import ROOT, SCRIPTS

client = TestClient(app)
ANAHTARLAR = {"muzik_modu", "muzik_modu_kayitli", "kilit_1", "kilit_2", "look_dna", "niyet_bayat", "tahta_sayisi",
              "animatik_sayisi", "maketli_cue_sayisi", "take_sayisi", "klip_sayisi", "tema_bayat", "miks", "lisans",
              "hatalar"}


@pytest.fixture()
def slug(request):
    ad = "uretim-" + request.node.name.replace("_", "-")[:30]
    subprocess.run([sys.executable, str(SCRIPTS / "film_baslat.py"), ad, "--kok", str(ROOT)], check=True, capture_output=True)
    return ad


def _durum(slug):
    r = client.get(f"/api/projects/{slug}/uretim-durum")
    assert r.status_code == 200
    return r.json()


def _kurgu(slug):
    film = ROOT / slug
    (film / "04_cekim" / "takes").mkdir(parents=True, exist_ok=True)
    (film / "04_cekim" / "takes" / "t1.mp4").write_bytes(b"take")
    (film / "05_kurgu").mkdir(exist_ok=True)
    (film / "05_kurgu" / "edit.json").write_text(
        json.dumps({"fps": 24, "klipler": [{"take": "04_cekim/takes/t1.mp4"}]}), encoding="utf-8")


def test_get_sema(slug):
    d = _durum(slug)
    assert ANAHTARLAR <= set(d)
    assert d["kilit_1"]["durum"] == "yok" and d["kilit_2"]["durum"] == "yok"


def test_bilinmeyen_film_404():
    assert client.get("/api/projects/yok-boyle-film/uretim-durum").status_code == 404


def test_muzik_modu_yazilir(slug):
    r = client.put(f"/api/projects/{slug}/muzik-modu", json={"mod": "picture_first"})
    assert r.status_code == 200
    assert r.json()["muzik_modu"] == "picture_first"
    kayit = json.loads((ROOT / slug / "00_brief" / "muzik_modu.json").read_text(encoding="utf-8"))
    assert kayit["mod"] == "picture_first" and kayit["kaynak"] == "yonetmen"


def test_muzik_modu_gecersiz_422(slug):
    assert client.put(f"/api/projects/{slug}/muzik-modu", json={"mod": "x"}).status_code == 422
    assert not (ROOT / slug / "00_brief" / "muzik_modu.json").exists()


def test_picture_lock_bos_not_422(slug):
    _kurgu(slug)
    assert client.post(f"/api/projects/{slug}/approvals/picture-lock", json={"note": " "}).status_code == 422


def test_picture_lock_klipsiz_409(slug):
    assert client.post(f"/api/projects/{slug}/approvals/picture-lock", json={"note": "kilit"}).status_code == 409


def test_picture_lock_ver_ve_kaldir(slug):
    _kurgu(slug)
    r = client.post(f"/api/projects/{slug}/approvals/picture-lock", json={"note": "kurgu kilitli"})
    assert r.status_code == 200
    d = _durum(slug)
    assert d["kilit_2"]["durum"] == "ok" and d["kilit_2"]["not"] == "kurgu kilitli"
    assert client.delete(f"/api/projects/{slug}/approvals/picture-lock").status_code == 200
    assert _durum(slug)["kilit_2"]["durum"] == "kaldirildi"
    assert client.post(f"/api/projects/{slug}/approvals/picture-lock", json={"note": "yeniden"}).status_code == 200
    assert _durum(slug)["kilit_2"]["durum"] == "ok"


def test_picture_lock_kayitsiz_kaldirma_409(slug):
    assert client.delete(f"/api/projects/{slug}/approvals/picture-lock").status_code == 409
    assert _durum(slug)["kilit_2"]["durum"] == "yok"


def test_storyboard_onayi_geri_alinir(slug):
    film = ROOT / slug
    yol = film / "onaylar.json"
    veri = json.loads(yol.read_text(encoding="utf-8"))
    veri["onaylar"]["storyboard"] = {"ozet": "x", "sayfa": 1, "not": "tamam", "kaynak": "yonetmen", "zaman": "t"}
    yol.write_text(json.dumps(veri), encoding="utf-8")
    assert client.delete(f"/api/projects/{slug}/approvals/storyboard").status_code == 200
    assert "storyboard" not in json.loads(yol.read_text(encoding="utf-8"))["onaylar"]
    assert _durum(slug)["kilit_1"]["durum"] == "kaldirildi"

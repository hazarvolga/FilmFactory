"""POST /master/watched: master izleme kaydı (08_teslim/.izlenenler.json, gizli) ve GET master `izlendi` alanı."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys

import pytest
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.tests.film_root import ROOT, SCRIPTS

client = TestClient(app)
MASTER = "08_teslim/masters/film_master.mp4"
KAYIT = ".izlenenler.json"


@pytest.fixture()
def slug(request):
    ad = "izleme-" + re.sub(r"[^a-z0-9]+", "-", request.node.name.lower())[:30].strip("-")
    subprocess.run([sys.executable, str(SCRIPTS / "film_baslat.py"), ad, "--kok", str(ROOT)], check=True, capture_output=True)
    hedef = ROOT / ad / MASTER
    hedef.parent.mkdir(parents=True, exist_ok=True)
    hedef.write_bytes(b"master-v1")
    return ad


def _izlendi(slug, rel=MASTER):
    r = client.get(f"/api/projects/{slug}/master")
    assert r.status_code == 200
    return next(m["izlendi"] for m in r.json()["masters"] if m["rel_path"] == rel)


def _izle(slug, rel=MASTER):
    return client.post(f"/api/projects/{slug}/master/watched", json={"rel_path": rel})


def test_izlenmemis_master_false(slug):
    assert _izlendi(slug) is False


def test_izleme_kaydi_yazilir_ve_eslesir(slug):
    r = _izle(slug)
    assert r.status_code == 200
    assert r.json()["izlendi"] is True
    kayit = json.loads((ROOT / slug / "08_teslim" / KAYIT).read_text(encoding="utf-8"))
    st = (ROOT / slug / MASTER).stat()
    assert kayit[MASTER]["boyut"] == st.st_size
    assert kayit[MASTER]["mtime"] == st.st_mtime
    assert kayit[MASTER]["zaman"]
    assert _izlendi(slug) is True
    assert next(m for m in r.json()["master"]["masters"] if m["rel_path"] == MASTER)["izlendi"] is True


def test_dosya_degisince_izlendi_false(slug):
    assert _izle(slug).status_code == 200
    hedef = ROOT / slug / MASTER
    hedef.write_bytes(b"master-v2-daha-uzun")
    st = hedef.stat()
    os.utime(hedef, (st.st_atime, st.st_mtime + 5))
    assert _izlendi(slug) is False


def test_ikinci_master_kaydi_ilkini_korur(slug):
    ikinci = "05_kurgu/kurgu.mp4"
    (ROOT / slug / ikinci).write_bytes(b"kurgu")
    assert _izle(slug).status_code == 200
    assert _izle(slug, ikinci).status_code == 200
    assert _izlendi(slug) is True and _izlendi(slug, ikinci) is True


@pytest.mark.parametrize("rel, kod", [
    ("../disari.mp4", 403),
    ("/etc/passwd", 403),
    ("08_teslim/masters/yok.mp4", 404),
])
def test_gecersiz_yol_reddedilir(slug, rel, kod):
    assert _izle(slug, rel).status_code == kod
    assert not (ROOT / slug / "08_teslim" / KAYIT).exists()


def test_master_listesinde_olmayan_dosya_reddedilir(slug):
    take = ROOT / slug / "04_cekim" / "takes" / "t1.mp4"
    take.parent.mkdir(parents=True, exist_ok=True)
    take.write_bytes(b"take")
    assert _izle(slug, "04_cekim/takes/t1.mp4").status_code == 400
    assert not (ROOT / slug / "08_teslim" / KAYIT).exists()


def test_govdede_fazla_alan_reddedilir(slug):
    r = client.post(f"/api/projects/{slug}/master/watched", json={"rel_path": MASTER, "boyut": 1})
    assert r.status_code == 422


def test_kayit_ve_yan_dosyalari_gizli_ve_teslim_taramalari_saymaz(slug):
    import teslim

    teslim_dir = ROOT / slug / "08_teslim"
    once = teslim.liste(ROOT / slug)
    assert _izle(slug).status_code == 200
    assert _izle(slug).status_code == 200  # ikinci yazim .bak uretir
    yeni = sorted(p.name for p in teslim_dir.iterdir() if "izlenenler" in p.name)
    assert yeni and all(ad.startswith(".") for ad in yeni)
    assert ".izlenenler.json.bak" in yeni and ".izlenenler.json.lock" in yeni
    sonra = teslim.liste(ROOT / slug)
    assert [o["dosyalar"] for o in sonra["ogeler"]] == [o["dosyalar"] for o in once["ogeler"]]
    r = client.get(f"/api/projects/{slug}/master").json()
    tum = [m["rel_path"] for m in r["masters"] + r["clips_4k"] + r["rough_cuts"]]
    assert not any("izlenenler" in yol for yol in tum)

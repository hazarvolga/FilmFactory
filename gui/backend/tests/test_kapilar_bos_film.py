"""L-06: boş filmde kapılar raporu Lisans paneliyle aynı şeyi söyler.

İskelet `rights.json` (film_baslat şablonu) ve `LICENSE_REPORT.md` yokken lisans maddesi "ok" olmaz;
sahnesi ya da SECILDI take'i olmayan filmde tamamlanma denetimi "ok" demez.
"""
from __future__ import annotations

import subprocess
import sys

from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.tests.film_root import ROOT, SCRIPTS

client = TestClient(app)
SLUG = "kapilar-bos-film"


def _madde(rapor, mid):
    return next(m for m in rapor["editorial_gate"]["maddeler"] if m["id"] == mid)


def _rapor():
    if not (ROOT / SLUG).exists():
        subprocess.run([sys.executable, str(SCRIPTS / "film_baslat.py"), SLUG, "--kok", str(ROOT)], check=True, capture_output=True)
    r = client.get(f"/api/projects/{SLUG}/kapilar")
    assert r.status_code == 200, r.text
    return r.json()


def test_iskelet_rights_json_lisans_raporu_sayilmaz():
    rapor = _rapor()
    assert (ROOT / SLUG / "08_teslim" / "rights.json").exists()
    madde = _madde(rapor, "lisans_raporu")
    assert madde["durum"] != "ok", madde


def test_bos_filmde_tamamlanma_tamam_demez():
    madde = _madde(_rapor(), "tamamlanma")
    assert madde["durum"] != "ok", madde

"""I3: goz denetimi kaydi olmayan kare 'gecti' sayilmaz; gates_kayitli alani ayirir."""
import json

from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.readers import read_storyboard
from gui.backend.tests.film_root import LEGACY_FILM, NEW_FILM, ROOT

client = TestClient(app)
KAPALI = {"bakis_yonu": False, "anatomi": False, "fizik": False}


def _gates_dosyasi(slug):
    return ROOT / slug / "03_previz" / ".gui_gates.json"


def _sakla(slug):
    yol = _gates_dosyasi(slug)
    return yol.read_text(encoding="utf-8") if yol.exists() else None


def _geri_koy(slug, eski):
    yol = _gates_dosyasi(slug)
    if eski is None:
        yol.unlink(missing_ok=True)
    else:
        yol.write_text(eski, encoding="utf-8")


def test_kayitsiz_kare_gecti_sayilmaz_okuyucu():
    eski = _sakla(LEGACY_FILM)
    _gates_dosyasi(LEGACY_FILM).unlink(missing_ok=True)
    try:
        shot = read_storyboard(LEGACY_FILM)["shots"][0]
    finally:
        _geri_koy(LEGACY_FILM, eski)
    assert shot["gates"] == KAPALI
    assert shot["gates_kayitli"] is False


def test_kayitli_kare_kendi_degerini_tasir():
    eski = _sakla(LEGACY_FILM)
    _gates_dosyasi(LEGACY_FILM).write_text(json.dumps({"sc01_sh01": {"anatomi": True}}), encoding="utf-8")
    try:
        shot = next(s for s in read_storyboard(LEGACY_FILM)["shots"] if s["id"] == "sc01_sh01")
    finally:
        _geri_koy(LEGACY_FILM, eski)
    assert shot["gates"] == {**KAPALI, "anatomi": True}
    assert shot["gates_kayitli"] is True


def test_api_storyboard_gates_kayitli_alanini_doner():
    eski = _sakla(NEW_FILM)
    _gates_dosyasi(NEW_FILM).unlink(missing_ok=True)
    try:
        shots = client.get(f"/api/projects/{NEW_FILM}/storyboard").json()["shots"]
    finally:
        _geri_koy(NEW_FILM, eski)
    assert all("gates_kayitli" in s for s in shots)
    assert all(s["gates_kayitli"] is (s["approval_status"] in ("ok", "bayat")) for s in shots)

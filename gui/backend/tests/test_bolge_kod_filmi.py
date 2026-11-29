"""Gosterim bolgesi: H3 lisansinin yasakladigi bolgeler (GLOBAL, AB, ABD...) yalniz H3 kullanan filmde reddedilir.
Hic H3 plani olmayan (yalniz kod ile uretilen) film dunya geneline gosterilebilir; yasakli bolgede plan H3'e cevrilemez."""
import json

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.editors import save_brief, update_shot_meta
from gui.backend.tests.film_root import ORDER_FILM, ROOT

client = TestClient(app)
SHOTLIST = ROOT / ORDER_FILM / "03_previz" / "shotlist.json"
BRIEF = "# Brief\n- Amac: deneme\n- Sure: 10 sn\n- Platform: YouTube\n- Gosterim bolgesi: GLOBAL\n- GPU butcesi: 1 saat\n"


def _motorlar(motor):
    sl = json.loads(SHOTLIST.read_text(encoding="utf-8"))
    yedek = json.dumps(sl)
    for s in sl["shots"]:
        s["engine"] = motor
    SHOTLIST.write_text(json.dumps(sl), encoding="utf-8")
    return yedek


@pytest.fixture
def kod_filmi():
    yedek = _motorlar("kod")
    yield
    SHOTLIST.write_text(yedek, encoding="utf-8")


@pytest.fixture
def h3_filmi():
    yedek = _motorlar("h3")
    yield
    SHOTLIST.write_text(yedek, encoding="utf-8")


def test_kod_filminde_global_bolge_kaydedilir(kod_filmi):
    res = save_brief(ORDER_FILM, BRIEF, ["Global"], False)
    assert res["territory"] == ["GLOBAL"]
    assert json.loads(SHOTLIST.read_text(encoding="utf-8"))["territory"] == ["GLOBAL"]


def test_h3_filminde_global_bolge_reddedilir(h3_filmi):
    with pytest.raises(HTTPException) as e:
        save_brief(ORDER_FILM, BRIEF, ["GLOBAL"], False)
    assert e.value.status_code == 400 and "H3" in e.value.detail


def test_yasakli_bolgede_plan_h3e_cevrilemez(kod_filmi):
    save_brief(ORDER_FILM, BRIEF, ["GLOBAL"], False)
    with pytest.raises(HTTPException) as e:
        update_shot_meta(ORDER_FILM, "sc01_sh01", engine="h3")
    assert e.value.status_code == 400 and "GLOBAL" in e.value.detail
    assert update_shot_meta(ORDER_FILM, "sc01_sh01", engine="kod")["engine"] == "kod"

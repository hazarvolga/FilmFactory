"""Faz 1.5b inceleme I2: GUI'den motor degisince plan `engine_kaynak: yonetmen` alir; pilotun H3 siniri onu ezmez."""
import json

import pytest

from gui.backend.editors import update_shot_meta
from gui.backend.tests.film_root import ORDER_FILM, ROOT

SHOTLIST = ROOT / ORDER_FILM / "03_previz" / "shotlist.json"


@pytest.fixture
def kod_filmi():
    yedek = SHOTLIST.read_text(encoding="utf-8")
    sl = json.loads(yedek)
    sl["shots"] = [{**s, "engine": "kod"} for s in sl["shots"]]
    sl.pop("territory", None)
    SHOTLIST.write_text(json.dumps(sl), encoding="utf-8")
    yield
    SHOTLIST.write_text(yedek, encoding="utf-8")


def test_gui_motor_degisimi_yonetmen_kaynagi_yazar(kod_filmi):
    sonuc = update_shot_meta(ORDER_FILM, "sc01_sh01", engine="h3")
    assert sonuc["engine"] == "h3" and sonuc["engine_kaynak"] == "yonetmen"
    plan = next(s for s in json.loads(SHOTLIST.read_text(encoding="utf-8"))["shots"] if s["id"] == "sc01_sh01")
    assert plan["engine_kaynak"] == "yonetmen"


def test_motor_verilmezse_kaynak_yazilmaz(kod_filmi):
    sonuc = update_shot_meta(ORDER_FILM, "sc01_sh01", duration_s=4.0)
    assert "engine_kaynak" not in sonuc

"""Sureklilik onerisi: donem/kiyafet zorunlu, 'hayalet gemi' karakter degil (amat-v2, 29.11.2026). Model calismaz."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _sureklilik as sk  # noqa: E402

HIKAYE_GEMI = "Perde 3: Sis Duvarindan Cikan Hayalet Kalyon. Hayalet gemi dalgalarin arasindan belirir."


def test_hayalet_gemi_ve_kalyon_karakter_sayilmaz():
    assert sk.eksik_yaratiklar({"characters": {}}, HIKAYE_GEMI) == []
    assert sk.eksik_yaratiklar({"characters": {}}, "Hayalet kasaba ve hayalet ev sessizdi.") == []
    assert sk.eksik_yaratiklar({"characters": {}}, "the ghost ship and the phantom ship") == []


def test_gercek_hayalet_hala_yakalanir():
    assert sk.eksik_yaratiklar({"characters": {}}, "Odada beyaz bir hayalet belirir.") == ["ghost"]
    assert sk.eksik_yaratiklar({"characters": {}}, "Hayalet gemi ve kaptanin hayaleti gorunur.") == ["ghost"]


def test_talimat_donem_kiyafet_ve_gemi_kuralini_ister():
    s = sk.SISTEM
    assert "donem" in s and "clothing" in s
    assert "ghost ship" in s and "never a character" in s
    assert "donem" in sk.KILITLER


def test_donem_kilidi_semada_zorunlu_ve_temizlenir():
    assert "donem" in sk.SEMA["required"]
    ham = {"characters": [], "locations": [], "objects": [], "time_of_day": [], "capture_lock": "", "grade_lock": "",
           "kacinilacaklar": "", "kacinilacaklar_en": "", "donem": "1670 Ottoman Istanbul, period-accurate costumes",
           "gorsel_kurallar": {}, "kurallar_tr": {}, "plan_baglari": []}
    sonuc = sk.temizle(ham, "brief", set())
    assert sonuc["oneri"]["donem"] == "1670 Ottoman Istanbul, period-accurate costumes"


def test_yaz_donemi_bos_filmde_yazar_dolu_donemi_ezmez(tmp_path):
    film = tmp_path / "film"
    film.mkdir()
    sk.yaz(film, {"donem": "1670 Ottoman Istanbul"})
    assert json.loads((film / "continuity.json").read_text(encoding="utf-8"))["donem"] == "1670 Ottoman Istanbul"
    (film / "continuity.json").write_text(json.dumps({"donem": "yonetmenin donemi"}), encoding="utf-8")
    sk.yaz(film, {"donem": "model onerisi"})
    assert json.loads((film / "continuity.json").read_text(encoding="utf-8"))["donem"] == "yonetmenin donemi"

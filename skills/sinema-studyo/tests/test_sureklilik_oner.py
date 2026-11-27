"""hikaye sureklilik: brief/anlatim/senaryodan sureklilik onerisi (eski GUI continuity_draft cekirdegi)."""
import json
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _sureklilik as su  # noqa: E402
import gorsel  # noqa: E402

HAM = {
    "characters": [{"id": "Genç Mimar", "tarif": "young female architect in a white hard hat"}],
    "locations": [{"id": "santiye", "tarif": "concrete column grid of a construction site"}],
    "objects": [{"id": "tablet", "tarif": "rugged grey tablet with a metraj table on screen"},
                {"id": "kotu", "tarif": "beton kolonların önündeki şık tablet"}],
    "time_of_day": [{"id": "sabah", "tarif": "early morning soft sun"}],
    "capture_lock": "35mm lens, eye level", "grade_lock": "neutral colour",
    "plan_baglari": [],
}


def _gonder(_govde):
    return {"choices": [{"message": {"content": json.dumps(HAM)}}]}


def test_oner_temizler_ve_ingilizce_olmayan_tarifi_eler():
    r = su.oner("Amac: tanitim", [], anlatim="Mimar tabletle kolonlari tarar.", gonder=_gonder)
    assert r["oneri"]["characters"] == {"genc_mimar": "young female architect in a white hard hat"}
    assert "kotu" not in r["oneri"]["objects"]
    assert any("kotu" in u for u in r["uyarilar"])


def test_oner_bos_brief_hata():
    with pytest.raises(su.OneriHatasi):
        su.oner("  ", [], gonder=_gonder)


def test_yaz_mevcudu_korur_ve_kaynak_isaretler(tmp_path):
    (tmp_path / "continuity.json").write_text(json.dumps(
        {"characters": {"genc_mimar": {"description": "yonetmen tarifi", "ref": "x.png"}}, "capture_lock": "elle"}), encoding="utf-8")
    oneri = su.oner("Amac: tanitim", [], gonder=_gonder)["oneri"]
    eklenen = su.yaz(tmp_path, oneri, kaynak="otomatik")
    c = json.loads((tmp_path / "continuity.json").read_text(encoding="utf-8"))
    assert c["characters"]["genc_mimar"] == {"description": "yonetmen tarifi", "ref": "x.png"}
    assert c["objects"]["tablet"] == {"description": "rugged grey tablet with a metraj table on screen", "kaynak": "otomatik"}
    assert c["capture_lock"] == "elle" and c["grade_lock"] == "neutral colour"
    assert ("objects", "tablet") in eklenen and ("characters", "genc_mimar") not in eklenen


def test_gorsel_onayla_kaynak_kaydeder(tmp_path):
    (tmp_path / "continuity.json").write_text(json.dumps({"objects": {"tablet": {"description": "t"}}}), encoding="utf-8")
    png = tmp_path / "a.png"
    png.write_bytes(b"png")
    ns = type("A", (), {"film": str(tmp_path), "dosya": str(png), "karakter": None, "mekan": None, "nesne": "tablet",
                        "saat": None, "stres": [], "kaynak": "otomatik"})()
    gorsel.k_onayla(ns)
    c = json.loads((tmp_path / "continuity.json").read_text(encoding="utf-8"))
    assert c["objects"]["tablet"]["ref"] == "a.png" and c["objects"]["tablet"]["kaynak"] == "otomatik"

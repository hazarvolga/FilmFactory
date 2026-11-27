"""Ses sekmesi: otomatik ses efekti ve ortam ogeleri (sound.json) dinlenebilir liste olarak gelir."""
import json

import pytest
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.tests.film_root import LEGACY_FILM, ROOT

client = TestClient(app)
FILM = ROOT / LEGACY_FILM
SOUND = FILM / "06_ses" / "sound.json"


@pytest.fixture(autouse=True)
def temiz():
    onceki = SOUND.read_text(encoding="utf-8") if SOUND.exists() else None
    sfx = FILM / "06_ses" / "sfx"
    yield
    if onceki is None:
        SOUND.unlink(missing_ok=True)
    else:
        SOUND.write_text(onceki, encoding="utf-8")
    for p in sfx.glob("*.wav") if sfx.exists() else []:
        p.unlink()


def _item(i, **kw):
    d = {"id": f"sfx{i:02d}", "tur": "efekt", "prompt": "a soft tablet beep. TrackType: SFX", "sure": 0.8, "out": f"06_ses/sfx/sfx{i:02d}.wav",
         "rol": "effects", "yerlesim": [{"at": 1.0, "sure": 0.8}, {"at": 4.0, "sure": 0.8}], "gain_db": -6, "not_tr": "Tablet bip sesi", "kaynak": "otomatik"}
    d.update(kw)
    return d


def test_sfx_items_report_generated_files_and_missing_ones():
    SOUND.parent.mkdir(parents=True, exist_ok=True)
    (FILM / "06_ses" / "sfx").mkdir(exist_ok=True)
    (FILM / "06_ses" / "sfx" / "sfx01.wav").write_bytes(b"RIFF")
    SOUND.write_text(json.dumps({"items": [_item(1), _item(2, rol="ambience", not_tr="Santiye uguldusu", gain_db=-18)]}), encoding="utf-8")
    d = client.get(f"/api/projects/{LEGACY_FILM}/audio").json()
    sfx = {x["id"]: x for x in d["sfx_items"]}
    assert sfx["sfx01"]["rel_path"] == "06_ses/sfx/sfx01.wav" and sfx["sfx01"]["not_tr"] == "Tablet bip sesi"
    assert sfx["sfx01"]["yerlesim"] == [{"at": 1.0, "sure": 0.8}, {"at": 4.0, "sure": 0.8}] and sfx["sfx01"]["gain_db"] == -6
    assert sfx["sfx02"]["rel_path"] is None and sfx["sfx02"]["rol"] == "ambience"  # planned, not produced yet


def test_sfx_files_without_a_plan_entry_are_still_listed():
    SOUND.write_text(json.dumps({"items": []}), encoding="utf-8")
    (FILM / "06_ses" / "sfx").mkdir(parents=True, exist_ok=True)
    (FILM / "06_ses" / "sfx" / "elle.wav").write_bytes(b"RIFF")
    d = client.get(f"/api/projects/{LEGACY_FILM}/audio").json()
    assert [(x["id"], x["kaynak"], x["rel_path"]) for x in d["sfx_items"]] == [("elle", "dosya", "06_ses/sfx/elle.wav")]


EDIT = FILM / "05_kurgu" / "edit.json"


def test_timeline_lists_edit_sound_track_with_music_effects_and_ambience():
    onceki = EDIT.read_text(encoding="utf-8") if EDIT.exists() else None
    try:
        EDIT.parent.mkdir(parents=True, exist_ok=True)
        (FILM / "06_ses" / "sfx").mkdir(parents=True, exist_ok=True)
        (FILM / "06_ses" / "sfx" / "sfx01.wav").write_bytes(b"RIFF")
        EDIT.write_text(json.dumps({"klipler": [], "ses": [
            {"dosya": "06_ses/muzik/cues/1M1/aday.wav", "at": 0.0, "rol": "music", "gain_db": -2},
            {"dosya": "06_ses/sfx/sfx01.wav", "at": 1.0, "sure": 3.0, "rol": "effects", "gain_db": -6, "ad": "sfx01", "kaynak": "otomatik"},
            {"dosya": "06_ses/sfx/yok.wav", "at": 5.0, "sure": 2.0, "rol": "ambience", "gain_db": -18, "ad": "sfx09"}]}), encoding="utf-8")
        d = client.get(f"/api/projects/{LEGACY_FILM}/audio").json()
        t = d["timeline"]
        assert [x["rol"] for x in t["katmanlar"]] == ["music", "effects", "ambience"]
        assert t["katmanlar"][1]["ad"] == "sfx01" and t["katmanlar"][1]["var"] is True and t["katmanlar"][2]["var"] is False
        assert t["katmanlar"][0]["rel_path"] == "06_ses/muzik/cues/1M1/aday.wav" or t["katmanlar"][0]["var"] is False
        assert t["toplam_sn"] >= 7.0
    finally:
        if onceki is None:
            EDIT.unlink(missing_ok=True)
        else:
            EDIT.write_text(onceki, encoding="utf-8")


def test_timeline_is_empty_without_edit_sound_track():
    onceki = EDIT.read_text(encoding="utf-8") if EDIT.exists() else None
    try:
        EDIT.parent.mkdir(parents=True, exist_ok=True)
        EDIT.write_text(json.dumps({"klipler": []}), encoding="utf-8")
        assert client.get(f"/api/projects/{LEGACY_FILM}/audio").json()["timeline"]["katmanlar"] == []
    finally:
        if onceki is None:
            EDIT.unlink(missing_ok=True)
        else:
            EDIT.write_text(onceki, encoding="utf-8")

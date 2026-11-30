"""Dalga A2: Look DNA temizligi shot.action/slices anlatimini bozmaz; yalniz isik alanlarini temizler."""
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))

import _look_dna  # noqa: E402
import cekim_kuyrugu  # noqa: E402


def _cont():
    return {
        "characters": {"anderson": {"description": "tall dockworker named Anderson"}},
        "locations": {"liman": {"description": "stone harbor quay at night"}},
        "time_of_day": {"gece": {"description": "late night mist over dark water"}},
        "capture_lock": "35mm film grain, ARRI Alexa 8:1 contrast ratio",
        "grade_lock": "neutral filmic tones",
    }


def _shot(**ek):
    shot = {
        "id": "s1", "size": "Medium shot", "angle": "eye-level", "move": "static",
        "characters": ["anderson"], "location": "liman", "time": "gece",
        "start_state": "Anderson stands on the quay",
        "action": "Anderson in a silk dress-coat studies the fresnel lens of a lighthouse, 2:1 aspect ratio widescreen, 4:1 odds",
        "lighting": "warm lantern light", "duration_s": 4.0,
    }
    shot.update(ek)
    return shot


def _film(tmp_path):
    film = tmp_path / "f"
    dna = _look_dna.sablon()
    dna["isik_profili"] = {"ana_yon": "side_45", "kontrast_duzeyi": "yuksek"}
    _look_dna.kaydet(film, dna)
    return film


def test_action_dna_ile_bozulmaz_isik_alani_temizlenir(tmp_path):
    prompt = cekim_kuyrugu.prompt_kur(_shot(), _cont(), film=_film(tmp_path))
    assert "silk dress-coat" in prompt
    assert "fresnel lens of a lighthouse" in prompt
    assert "2:1 aspect ratio widescreen" in prompt
    assert "4:1 odds" in prompt
    assert "Anderson" in prompt
    assert "ARRI" not in prompt and "8:1" not in prompt


def test_slices_dna_ile_bozulmaz(tmp_path):
    shot = _shot(slices=["0-2s: man in a silk dress, 4:1 odds", "2-4s: grid cloth texture"])
    prompt = cekim_kuyrugu.prompt_kur(shot, _cont(), film=_film(tmp_path))
    assert "silk dress" in prompt and "4:1 odds" in prompt and "grid cloth texture" in prompt

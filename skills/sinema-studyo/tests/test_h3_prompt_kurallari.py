import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import cekim_kuyrugu as ck


def _temel_cont(tur="insan"):
    return {
        "characters": {
            "detective": {"desc": "middle-aged detective in a dark trench coat", "tur": tur},
        },
        "locations": {
            "alley": {"desc": "wet cobblestone alley under neon reflections"},
        },
        "time_of_day": {
            "night": {"desc": "rainy midnight"},
        },
    }


def test_i2va_3field_base_format_and_orbit_rule():
    shot = {
        "id": "sc01_sh01",
        "size": "Wide shot",
        "angle": "eye level",
        "move": "slow orbiting camera left around the windmill",
        "action": "Windmill sails spin in the storm.",
        "characters": [],
        "location": "alley",
        "time": "night",
        "keyframe": "03_previz/keyframes/sc01_sh01.png",
    }
    p = ck.prompt_kur(shot, _temel_cont())
    assert "For the target video, at 0.00 seconds into the target video, <Picture 1> (from [Shot 1]) is fully referenced." in p
    assert "integrated_multimodal_description: [Shot 1]" in p
    assert "truck left + pan right with medium amplitude at slow speed, one continuous take" in p
    assert "overall_soundscape:" in p
    assert "non_diegetic_music: N/A" in p
    assert "No subtitles, watermarks, or logos." in p
    assert "matte skin" not in p.lower()


def test_fl2va_adds_picture_1_and_picture_2():
    shot = {
        "id": "sc01_sh01",
        "size": "Wide shot",
        "angle": "eye level",
        "move": "slow dolly forward",
        "action": "Ship climbs a wave.",
        "characters": [],
        "location": "alley",
        "time": "night",
        "keyframe": "03_previz/keyframes/sc01_sh01.png",
        "end_keyframe": "03_previz/keyframes/sc01_sh01_end.png",
    }
    p = ck.prompt_kur(shot, _temel_cont())
    assert "<Picture 1> (from [Shot 1]) is fully referenced." in p
    assert "At the end of the target video, <Picture 2> (from [Shot 1]) is fully referenced." in p


def test_t2va_omits_picture_header():
    shot = {
        "id": "sc01_sh01",
        "size": "Wide shot",
        "action": "Rain hits wet cobblestones.",
        "characters": [],
        "location": "alley",
        "time": "night",
    }
    p = ck.prompt_kur(shot, _temel_cont())
    assert "<Picture 1>" not in p
    assert p.startswith("integrated_multimodal_description: [Shot 1]")


def test_orbit_right_maps_to_truck_right_pan_left():
    out = ck._h3_kamera_hareketi_duzenle("smooth orbital arc right")
    assert out.startswith("truck right + pan left with medium amplitude")


def test_human_wide_shot_adds_matte_skin_and_back_view_rule():
    shot = {
        "id": "sc01_sh02",
        "size": "Wide shot",
        "angle": "eye level",
        "move": "slow dolly forward",
        "action": "Detective walks through the wet alley.",
        "characters": ["detective"],
        "location": "alley",
        "time": "night",
    }
    p = ck.prompt_kur(shot, _temel_cont(tur="insan"))
    assert "Realistic matte skin, natural pores, subtle skin texture" in p
    assert "show the character from behind or rear three-quarter view" in p


def test_human_closeup_adds_matte_skin_without_back_view_rule():
    shot = {
        "id": "sc01_sh03",
        "size": "Close-up",
        "angle": "eye level",
        "move": "subtle handheld",
        "action": "Detective narrows his eyes in the rain.",
        "characters": ["detective"],
        "location": "alley",
        "time": "night",
    }
    p = ck.prompt_kur(shot, _temel_cont(tur="insan"))
    assert "Realistic matte skin, natural pores, subtle skin texture" in p
    assert "rear three-quarter view" not in p


def test_non_human_character_does_not_get_human_skin_rule():
    shot = {
        "id": "sc01_sh04",
        "size": "Wide shot",
        "angle": "eye level",
        "move": "locked-off",
        "action": "Stray cat dashes across the alley.",
        "characters": ["detective"],
        "location": "alley",
        "time": "night",
    }
    p = ck.prompt_kur(shot, _temel_cont(tur="hayvan"))
    assert "matte skin" not in p.lower()


def test_music_audio_populates_non_diegetic_music():
    shot = {
        "id": "sc01_sh05",
        "size": "Medium shot",
        "angle": "eye level",
        "move": "static",
        "action": "Rain hits the cobblestones.",
        "characters": [],
        "location": "alley",
        "time": "night",
        "audio": "slow noir jazz piano and rain ambience",
    }
    p = ck.prompt_kur(shot, _temel_cont())
    assert "non_diegetic_music: slow noir jazz piano and rain ambience" in p

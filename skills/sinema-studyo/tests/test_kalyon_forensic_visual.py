"""Kalyon live forensic fixes (Hat B):
1. Stop humanoid/template rule leakage into unmanned shots (_karakter.anatomi_kurali + gorsel._gorsel_kurallar_metni)
2. Film-level locked-ref fallback in gorsel.k_kare() when shot location/time/props are empty.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _karakter as kr  # noqa: E402
import gorsel  # noqa: E402


TEMPLATE_RULES = {
    "bakis_yonu": "Characters always face their physical task or subject (use positive camera angles like 'seen from behind' or 'side-profile'), never posing at the camera unless explicitly scripted as POV reaction.",
    "anatomi": "Lock character and creature posture explicitly (e.g. strictly upright bipedal two-legged humanoid, never four-legged or quadruped; zero limb or arm distortion).",
    "fizik": "All doors, wheels, vehicles and props must be physically grounded with zero floating mechanisms or unintended welding sparks.",
}


def test_anatomi_kurali_returns_empty_for_unmanned_shot():
    cont = {"characters": {"woman": {"description": "a woman", "tur": "insan"}}}
    film_rule = "strictly upright bipedal two-legged humanoid"
    assert kr.anatomi_kurali(cont, [], film_rule) == ""
    assert kr.anatomi_kurali(cont, None, film_rule) == ""
    assert kr.anatomi_kurali(cont, ["woman"], film_rule) == film_rule


def test_gorsel_kurallar_metni_blocks_template_placeholders_and_unmanned_rules():
    cont = {"characters": {"woman": {"description": "a woman", "tur": "insan"}}, "gorsel_kurallar": TEMPLATE_RULES}
    # Unmanned shot: must return empty string (zero humanoid/doors/welding sparks leakage)
    assert gorsel._gorsel_kurallar_metni(cont, [], insansiz=False) == ""
    assert gorsel._gorsel_kurallar_metni(cont, [], insansiz=True) == ""
    # Even with a human character, untouched template placeholders must not leak
    assert gorsel._gorsel_kurallar_metni(cont, ["woman"], insansiz=False) == ""

    # Custom director rules ARE preserved when appropriate
    custom_cont = {
        "characters": {"woman": {"description": "a woman", "tur": "insan"}},
        "gorsel_kurallar": {
            "bakis_yonu": "keep gaze directed off-frame toward the harbor",
            "anatomi": "natural realistic posture",
            "fizik": "wet wooden deck reflects storm lightning",
        },
    }
    unmanned = gorsel._gorsel_kurallar_metni(custom_cont, [], insansiz=False)
    assert "wet wooden deck reflects storm lightning" in unmanned
    assert "gaze" not in unmanned and "posture" not in unmanned
    with_human = gorsel._gorsel_kurallar_metni(custom_cont, ["woman"], insansiz=False)
    assert "gaze directed off-frame" in with_human and "natural realistic posture" in with_human


def test_k_kare_falls_back_to_film_level_locked_refs_on_entityless_shot(tmp_path, monkeypatch):
    film = tmp_path / "kalyon_test"
    (film / "03_previz").mkdir(parents=True)
    (film / "00_brief").mkdir(parents=True)
    (film / "00_brief" / "brief.md").write_text("- Yasaklar: insan yok\n", encoding="utf-8")
    for rel in (
        "01_bible/referans/mekan/stormy_sea__plaka__s42.png",
        "01_bible/referans/isik/stormy_night__isik__s42.png",
        "01_bible/referans/nesne/ottoman_galleon__iskelet__s42.png",
    ):
        p = film / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"x")
    cont = {
        "locations": {"stormy_sea": {"description": "turbulent dark ocean swells", "ref": "01_bible/referans/mekan/stormy_sea__plaka__s42.png"}},
        "time_of_day": {"stormy_night": {"description": "severe thunderstorm night", "ref": "01_bible/referans/isik/stormy_night__isik__s42.png"}},
        "objects": {"ottoman_galleon": {"description": "17th-century Ottoman galleon", "ref": "01_bible/referans/nesne/ottoman_galleon__iskelet__s42.png"}},
        "characters": {},
        "gorsel_kurallar": TEMPLATE_RULES,
    }
    # Shot has empty location, time, props, characters (exact Filmler/kalyon bug scenario)
    shot = {"id": "sc01_sh02", "size": "Wide shot", "angle": "low angle", "characters": [], "location": "", "time": "", "props": [],
            "start_state": "17th-century Ottoman galleon climbs a giant storm wave"}
    (film / "continuity.json").write_text(json.dumps(cont), encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": [shot]}), encoding="utf-8")
    monkeypatch.setattr(gorsel._ortak, "film_yolu", lambda f: film)
    monkeypatch.setattr(gorsel._referans, "tek_gorunum", lambda p: p)
    calls = []
    monkeypatch.setattr(gorsel, "calistir_motor", lambda islem, prompt, cikti, w, h, seed, gorseller, dry, negatif="":
                        calls.append({"islem": islem, "prompt": prompt, "gorseller": [Path(g).name for g in gorseller]}))

    gorsel.k_kare(argparse.Namespace(film=str(film), shot="sc01_sh02", aday=1, seed=42, mod="foto", dry_run=True, hangi="baslangic"))
    c = calls[0]
    assert c["islem"] == "edit"
    # Bagsiz planda nesne yedegi (objects) EKLENMEZ; yalniz tekil kilitli mekan/isik kullanilir.
    assert "ottoman_galleon__iskelet__s42.png" not in c["gorseller"]
    assert c["gorseller"] == [
        "stormy_night__isik__s42.png",
        "stormy_sea__plaka__s42.png",
    ]
    assert "bipedal" not in c["prompt"].lower()
    assert "welding sparks" not in c["prompt"].lower()
    assert "Lock character" not in c["prompt"]
    assert "turbulent dark ocean swells" in c["prompt"]


def test_k_kare_explicit_shot_refs_take_priority_over_fallback(tmp_path, monkeypatch):
    film = tmp_path / "f"
    (film / "03_previz").mkdir(parents=True)
    (film / "00_brief").mkdir(parents=True)
    for n in ("loc_a.png", "loc_b.png", "obj_a.png"):
        (film / n).write_bytes(b"x")
    cont = {
        "locations": {
            "a": {"description": "harbor", "ref": "loc_a.png"},
            "b": {"description": "open sea", "ref": "loc_b.png"},
        },
        "objects": {"ship": {"description": "galleon", "ref": "obj_a.png"}},
        "characters": {"captain": {"description": "veteran captain", "tur": "insan"}},
        "time_of_day": {},
    }
    # Multiple locked locations -> no ambiguous fallback; explicit character -> no blind prop fallback
    shot = {"id": "sh1", "size": "Medium shot", "location": "b", "characters": ["captain"], "props": [], "start_state": "captain watches"}
    (film / "continuity.json").write_text(json.dumps(cont), encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": [shot]}), encoding="utf-8")
    monkeypatch.setattr(gorsel._ortak, "film_yolu", lambda f: film)
    monkeypatch.setattr(gorsel._referans, "tek_gorunum", lambda p: p)
    calls = []
    monkeypatch.setattr(gorsel, "calistir_motor", lambda islem, prompt, cikti, w, h, seed, gorseller, dry, negatif="":
                        calls.append({"gorseller": [Path(g).name for g in gorseller]}))
    gorsel.k_kare(argparse.Namespace(film=str(film), shot="sh1", aday=1, seed=42, mod="foto", dry_run=True, hangi="baslangic"))
    assert calls[0]["gorseller"] == ["loc_b.png"]

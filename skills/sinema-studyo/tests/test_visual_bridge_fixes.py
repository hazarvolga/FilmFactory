"""Visual bridge regression tests (Phase 1 P0 + H8/M2):
- C1: Framing-aware edit plate conditioning (CU/ECU/MCU omits wide mekan plate; no duplicate mekan+mekan-derived isik;
      no hardcoded 'room textures'; real MIME in mlx_medya.istek_form)
- C2: Prompt assembly & dead ref_roles fix (loc_id lookup, action alongside start_state, baglam without start_state,
      English char/prop descriptions, gorsel_kurallar, capture_lock/grade_lock near front, start_characters/end_characters,
      relative_scale)
- H1/H2: Boilerplate contradiction fixes (no ref_cumlesi on __tek.png, no ZEMIN_CUMLESI on CU/chase, no 'person' boilerplate
         on non-human/empty shots, k_revize respects animal/creature tur)
- H8/M2: _referans.tek_gorunum max-width guard, _referans.goru_json WebP/JPEG MIME, grafik_niyet_mi negation hygiene.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _karakter as kr  # noqa: E402
import _referans as ref  # noqa: E402
import gorsel  # noqa: E402
import mlx_medya  # noqa: E402


def _setup_film(tmp_path, cont, shots, brief="# Brief\n- Yasaklar: logo\n", extra_files=()):
    film = tmp_path / "film"
    (film / "03_previz").mkdir(parents=True, exist_ok=True)
    (film / "00_brief").mkdir(parents=True, exist_ok=True)
    (film / "00_brief" / "brief.md").write_text(brief, encoding="utf-8")
    (film / "continuity.json").write_text(json.dumps(cont), encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": shots}), encoding="utf-8")
    for rel, data in extra_files:
        p = film / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))
    return film


def _run_kare(film, monkeypatch, shot_id="sh1", hangi="baslangic", patch_tek=True):
    monkeypatch.setattr(gorsel._ortak, "film_yolu", lambda f: film)
    if patch_tek:
        monkeypatch.setattr(gorsel._referans, "tek_gorunum", lambda p: p)
    calls = []

    def fake_motor(islem, prompt, cikti, w, h, seed, gorseller, dry, negatif=""):
        calls.append({"islem": islem, "prompt": prompt, "gorseller": [Path(g) for g in gorseller], "out": Path(cikti)})
        return cikti

    monkeypatch.setattr(gorsel, "calistir_motor", fake_motor)
    gorsel.k_kare(argparse.Namespace(film=str(film), shot=shot_id, aday=1, seed=42, mod="foto", dry_run=True, hangi=hangi))
    return calls


# ------------------------------------------------------------------ C1: Framing-aware plate conditioning & MIME
def test_c1_closeup_omits_wide_mekan_and_mekan_derived_isik(tmp_path, monkeypatch):
    cont = {
        "characters": {"cat": {"description": "small sleek black housecat", "tur": "hayvan", "ref": "cat__kart__s42__tek.png"}},
        "locations": {"forest": {"description": "misty pine forest floor", "ref": "forest__plaka__s42.png"}},
        "time_of_day": {"dusk": {"description": "blue twilight fog", "ref": "dusk__isik__s42.png"}},
        "objects": {},
    }
    shot = {"id": "sh1", "size": "CU", "angle": "eye-level", "location": "forest", "time": "dusk",
            "characters": ["cat"], "start_state": "tight frame on the cat's dilated eyes"}
    film = _setup_film(tmp_path, cont, [shot], extra_files=[
        ("cat__kart__s42__tek.png", b"x"),
        ("forest__plaka__s42.png", b"x"),
        ("dusk__isik__s42.png", b"x"),
        ("dusk__isik__s42.png.json", json.dumps({"islem": "edit", "girdiler": [str(tmp_path / "film" / "forest__plaka__s42.png")]})),
    ])
    c = _run_kare(film, monkeypatch)[0]
    assert [g.name for g in c["gorseller"]] == ["cat__kart__s42__tek.png"]
    assert "room textures" not in c["prompt"]
    assert "misty pine forest floor" in c["prompt"]


def test_c1_wide_shot_deduplicates_mekan_and_mekan_derived_isik(tmp_path, monkeypatch):
    cont = {
        "characters": {"cat": {"description": "small black cat", "tur": "hayvan", "ref": "cat__kart__s42__tek.png"}},
        "locations": {"forest": {"description": "misty pine forest", "ref": "forest__plaka__s42.png"}},
        "time_of_day": {"dusk": {"description": "blue twilight fog", "ref": "dusk__isik__s42.png"}},
        "objects": {},
    }
    shot = {"id": "sh1", "size": "Wide shot", "location": "forest", "time": "dusk",
            "characters": ["cat"], "start_state": "cat sits on mossy path"}
    film = _setup_film(tmp_path, cont, [shot], extra_files=[
        ("cat__kart__s42__tek.png", b"x"),
        ("forest__plaka__s42.png", b"x"),
        ("dusk__isik__s42.png", b"x"),
        ("dusk__isik__s42.png.json", json.dumps({"islem": "edit", "girdiler": [str(tmp_path / "film" / "forest__plaka__s42.png")]})),
    ])
    c = _run_kare(film, monkeypatch)[0]
    # Must NOT pass both forest__plaka and dusk__isik together
    assert [g.name for g in c["gorseller"]] == ["cat__kart__s42__tek.png", "dusk__isik__s42.png"]
    assert "environment textures" in c["prompt"] and "room textures" not in c["prompt"]


def test_c1_mlx_medya_istek_form_detects_real_mime(tmp_path, monkeypatch):
    jpg = tmp_path / "a.jpg"
    webp = tmp_path / "b.webp"
    png = tmp_path / "c.png"
    jpg.write_bytes(b"\xff\xd8\xff\xe0jpegdata")
    webp.write_bytes(b"RIFF\x00\x00\x00\x00WEBPdata")
    png.write_bytes(b"\x89PNG\r\n\x1a\npngdata")
    captured = {}

    class _Resp:
        headers = {"content-type": "application/json"}
        def read(self):
            return b'{"ok":true}'
        def __enter__(self):
            return self
        def __exit__(self, *a):
            return False

    def fake_urlopen(req, timeout=0):
        captured["body"] = req.data
        return _Resp()

    monkeypatch.setattr(mlx_medya.urllib.request, "urlopen", fake_urlopen)
    mlx_medya.istek_form("/v1/images/edits", {"prompt": "hi"}, [("image[]", jpg), ("image[]", webp), ("image[]", png)])
    body = captured["body"]
    assert b"Content-Type: image/jpeg" in body
    assert b"Content-Type: image/webp" in body
    assert b"Content-Type: image/png" in body


# ------------------------------------------------------------------ C2: Prompt assembly & dead ref_roles fix
def test_c2_ref_roles_matches_loc_id_and_descriptions_preserved(tmp_path, monkeypatch):
    cont = {
        "characters": {
            "kara_kedi": {"description": "small sleek black housecat", "tur": "hayvan", "ref": "kedi__kart__s42__tek.png"},
            "tarla_faresi": {"description": "tiny brown field mouse", "tur": "hayvan"},  # no ref!
        },
        "locations": {"orman_yolu": {"description": "dark mossy forest trail", "ref": "orman__plaka__s42.png"}},
        "objects": {"fener": {"description": "rusted brass oil lantern"}},  # no ref!
        "time_of_day": {"gece": {"description": "cold moonlit night"}},
        "capture_lock": "35mm anamorphic cinema lens",
        "grade_lock": "neutral filmic contrast",
        "gorsel_kurallar": {
            "anatomi": "strictly upright bipedal humanoid, never four-legged",
            "stil": "no cartoon outlines",
        },
    }
    shot = {
        "id": "sh1", "size": "Wide shot", "angle": "low-angle", "location": "orman_yolu", "time": "gece",
        "characters": ["kara_kedi", "tarla_faresi"], "props": ["fener"],
        "ref_roles": {"orman_yolu": "background foliage and ground palette only"},
        "start_state": "cat stares down at the mouse",
        "action": "cat crouches low behind a fallen pine log",
        "relative_scale": "mouse is one-tenth the size of the cat",
    }
    film = _setup_film(tmp_path, cont, [shot], extra_files=[
        ("kedi__kart__s42__tek.png", b"x"),
        ("orman__plaka__s42.png", b"x"),
    ])
    p = _run_kare(film, monkeypatch)[0]["prompt"]
    assert "background foliage and ground palette only" in p
    assert "small sleek black housecat" in p
    assert "tiny brown field mouse" in p
    assert "rusted brass oil lantern" in p
    assert "cat crouches low behind a fallen pine log" in p
    assert "Relative scale: mouse is one-tenth the size of the cat" in p
    assert "no cartoon outlines" in p
    assert "bipedal" not in p  # animal shot must not get humanoid rule
    # capture_lock / grade_lock near front (before "Compose a single film frame")
    assert p.index("35mm anamorphic cinema lens") < p.index("Compose a single film frame")


def test_c2_start_and_end_characters_for_transformation_shot(tmp_path, monkeypatch):
    cont = {
        "characters": {
            "kitten": {"description": "small black kitten", "tur": "hayvan", "ref": "k__tek.png"},
            "werewolf": {"description": "towering grey werewolf", "tur": "yaratik", "ref": "w__tek.png"},
        },
        "locations": {"clearing": {"description": "moonlit clearing", "ref": "c.png"}},
        "objects": {}, "time_of_day": {},
    }
    shot = {
        "id": "sh1", "size": "Medium shot", "location": "clearing",
        "characters": ["kitten", "werewolf"],
        "start_characters": ["kitten"],
        "end_characters": ["werewolf"],
        "start_state": "kitten arches its back under full moon",
        "end_prompt": "werewolf howls under full moon",
    }
    film = _setup_film(tmp_path, cont, [shot], extra_files=[("k__tek.png", b"x"), ("w__tek.png", b"x"), ("c.png", b"x")])
    calls = _run_kare(film, monkeypatch, hangi="ikisi")
    assert len(calls) == 2
    assert [g.name for g in calls[0]["gorseller"]] == ["k__tek.png", "c.png"]
    assert [g.name for g in calls[1]["gorseller"]] == ["w__tek.png", "c.png"]
    assert "werewolf" not in calls[0]["prompt"].lower()
    assert "kitten" not in calls[1]["prompt"].lower()


def test_c2_kare_sahnesi_preserves_baglam_without_start_state():
    cont = {"locations": {"dock": {"description": "foggy wooden pier"}}, "time_of_day": {"dawn": {"description": "pale pink dawn"}}}
    s = {"size": "Wide shot", "angle": "eye-level", "action": "ship approaches slowly",
         "location": "dock", "time": "dawn", "lighting": "soft mist", "mood": "tense"}
    sahne = gorsel.kare_sahnesi(s, "baslangic", cont)
    assert "foggy wooden pier" in sahne and "pale pink dawn" in sahne and "tense" in sahne


# ------------------------------------------------------------------ H1 & H2: Boilerplate & k_revize
def test_h1_no_ref_cumlesi_on_tek_crop_and_no_zemin_on_cu_or_chase(tmp_path, monkeypatch):
    cont = {
        "characters": {"cat": {"description": "black cat", "tur": "hayvan", "ref": "cat__kart__s42__tek.png"}},
        "locations": {"forest": {"description": "pine forest", "ref": "forest.png"}},
        "objects": {}, "time_of_day": {},
    }
    chase_shot = {"id": "sh1", "size": "Wide shot", "location": "forest", "characters": ["cat"],
                  "start_state": "cat leaping mid-air chasing a mouse"}
    film = _setup_film(tmp_path, cont, [chase_shot], extra_files=[("cat__kart__s42__tek.png", b"x"), ("forest.png", b"x")])
    p = _run_kare(film, monkeypatch)[0]["prompt"]
    assert "from several angles" not in p
    assert "no plate, platform, pedestal" not in p
    assert "standing directly on the ground" not in p


def test_h1_no_person_boilerplate_on_empty_or_object_only_shot(tmp_path, monkeypatch):
    cont = {
        "characters": {},
        "locations": {"sea": {"description": "stormy ocean", "ref": "sea.png"}},
        "objects": {"ship": {"description": "three-masted galleon", "ref": "ship.png"}},
        "time_of_day": {},
    }
    shot = {"id": "sh1", "size": "Wide shot", "location": "sea", "props": ["ship"], "characters": [],
            "start_state": "the ship cuts through tall waves"}
    film = _setup_film(tmp_path, cont, [shot], brief="# Brief\n- Yasaklar: logo\n",
                       extra_files=[("sea.png", b"x"), ("ship.png", b"x")])
    p = _run_kare(film, monkeypatch)[0]["prompt"]
    assert "each person's face" not in p
    assert "Correct human anatomy" not in p
    assert kr.koru_ifadesi(set()) == ""


def test_h2_k_revize_respects_animal_and_creature_tur(tmp_path, monkeypatch):
    cont = {
        "characters": {
            "cat": {"description": "black kitten", "tur": "hayvan"},
            "wolf": {"description": "grey werewolf", "tur": "yaratik"},
        }
    }
    film = _setup_film(tmp_path, cont, [], extra_files=[
        ("01_bible/referans/karakter/cat__kart__s42.png", b"png"),
        ("01_bible/referans/karakter/wolf__kart__s42.png", b"png"),
    ])
    monkeypatch.setattr(gorsel._ortak, "film_yolu", lambda f: film)
    prompts = []
    monkeypatch.setattr(gorsel, "calistir_motor", lambda islem, prompt, cikti, *a, **kw: (prompts.append(prompt), Path(cikti).write_bytes(b"x"))[0])
    gorsel.k_revize(argparse.Namespace(film=str(film), karakter="cat", mekan=None, nesne=None, saat=None,
                                       dosya="01_bible/referans/karakter/cat__kart__s42.png",
                                       talimat="make eyes greener", seed=1, dry_run=False, foto=False))
    gorsel.k_revize(argparse.Namespace(film=str(film), karakter="wolf", mekan=None, nesne=None, saat=None,
                                       dosya="01_bible/referans/karakter/wolf__kart__s42.png",
                                       talimat="make claws sharper", seed=1, dry_run=False, foto=False))
    assert "the same animal" in prompts[0] and "the same person" not in prompts[0]
    assert "the same creature" in prompts[1] and "the same person" not in prompts[1]


# ------------------------------------------------------------------ H8 & M2: _referans & grafik_niyet_mi
def test_h8_tek_gorunum_max_width_guard_on_merged_shadows():
    # 900x300 light grey sheet with a continuous dark floor shadow connecting all 3 views
    img = np.full((300, 900, 3), 210, dtype=np.uint8)
    img[240:270, 50:850] = 100  # continuous shadow band spanning >55% width
    x0, x1 = ref._ilk_figur(img)
    assert (x0, x1) == (0, 300)


def test_h8_goru_json_detects_webp_and_jpeg_mime(tmp_path):
    webp = tmp_path / "x.webp"
    webp.write_bytes(b"RIFF\x10\x00\x00\x00WEBPVP8 ")
    jpg = tmp_path / "y.jpg"
    jpg.write_bytes(b"\xff\xd8\xff\xe0jpg")
    seen = []

    def gonder(govde):
        seen.append(govde["messages"][0]["content"][1]["image_url"]["url"])
        return {"choices": [{"message": {"content": '{"kisiler": []}'}}]}

    ref.goru_json(webp, "q", ref.KISI_SEMA, "t", gonder=gonder)
    ref.goru_json(jpg, "q", ref.KISI_SEMA, "t", gonder=gonder)
    assert seen[0].startswith("data:image/webp;base64,")
    assert seen[1].startswith("data:image/jpeg;base64,")


def test_m2_grafik_niyet_mi_ignores_negated_phrases_and_kacinilacaklar():
    assert gorsel.grafik_niyet_mi(
        {"id": "s1", "action": "cat walks in dark forest"},
        {"capture_lock": "35mm cinema camera, no motion graphics", "kacinilacaklar": "infografik, wireframe, flat graphic"},
        brief_metin="# Brief\n- Ton: Sinematik\n- Yasaklar: motion graphics olmasın, grafik tasarım yok, yazısız\n",
    ) is False
    # Positive graphic intent still detected
    assert gorsel.grafik_niyet_mi(
        {"id": "s2", "action": "clean isometric wireframe diagram"},
        {"capture_lock": "35mm"},
        brief_metin="",
    ) is True

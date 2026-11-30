"""Local-First Consistency Upgrade (Track 2) regression tests:
1. 3D Automobile/Police Car skeleton (_iskelet.py, _iskelet_arac.html, nesne_muhendisligi.json, _referans_yolu.py)
2. Dual-input close-up face crop (_referans.yuz_kirp) + placeholder start_state 3-block fallback + deterministic plan_tohumu
3. JSON-structured surgical revise (cerrahi_zarf_istem, cerrahi_json_istem, k_revize --cerrahi)
4. MiniMax H3 ref_mod phrasing hook (cekim_kuyrugu.prompt_kur / ref_mod_ozeti).
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _iskelet as isk  # noqa: E402
import _muhendislik as muh  # noqa: E402
import _referans as ref  # noqa: E402
import _referans_yolu as ry  # noqa: E402
import cekim_kuyrugu as ck  # noqa: E402
import gorsel  # noqa: E402


# ------------------------------------------------------------------ 1. 3D Automobile & Police Car Skeleton
def test_nesne_muhendisligi_has_otomobil_and_polis_araci_sayilabilir():
    t = muh.yukle()
    polis = muh.alt_tur(t, "tasit", "police_car", "white and blue police patrol car with roof lightbar")
    assert polis["id"] == "polis_araci"
    sayilabilir_p = {a["id"] for a in muh.denetim_alanlari(polis)}
    assert {"wheels", "headlights", "windshield", "doors", "lightbar"} <= sayilabilir_p

    araba = muh.alt_tur(t, "tasit", "stolen_car", "matte black getaway sedan")
    assert araba["id"] == "otomobil"
    sayilabilir_a = {a["id"] for a in muh.denetim_alanlari(araba)}
    assert {"wheels", "headlights", "windshield", "doors"} <= sayilabilir_a


@pytest.mark.three_gerekli
def test_iskelet_otomobil_and_polis_araci_params_cfg_and_offline_html():
    for alt_id, beklenen_lamba in (("otomobil", 0), ("polis_araci", 1)):
        aile = isk.aile_icin(alt_id)
        assert aile is not None and aile["sablon"] == "_iskelet_arac.html"
        p = isk.varsayilan(aile)
        assert p["teker_sayisi"] == 4 and p["tepe_lambasi"] == beklenen_lamba
        cfg = isk.cfg_uret(aile, p, 1664, 928)
        assert cfg["arac"]["tepe_lambasi"] == beklenen_lamba and len(cfg["kameralar"]) == 3
        ogeler = aile["param_ogeleri"](p)
        assert "wheels" in ogeler and "headlights" in ogeler and "windshield" in ogeler and "doors" in ogeler
        assert ("lightbar" in ogeler) is (beklenen_lamba == 1)

    # Police detection on generic otomobil family enables tepe_lambasi=1
    aile_oto = isk.aile_icin("otomobil")
    p_pol = isk.parametre_coz(aile_oto, [], "Turkish police patrol cruiser with flashing siren lightbar")
    assert p_pol["tepe_lambasi"] == 1
    p_coupe = isk.parametre_coz(aile_oto, [], "dark red two-door sports coupe")
    assert p_coupe["kapi_sayisi"] == 2 and p_coupe["govde_tipi"] == "coupe"

    html = isk.html_uret(isk.aile_icin("polis_araci"), isk.varsayilan(isk.aile_icin("polis_araci")), 640, 360)
    assert "file://" in html and "three.module.js" in html and '"tepe_lambasi": 1' in html
    assert "iskelet-arac" in html and "http://" not in html and "https://" not in html
    assert "__CFG__" not in html and "__IMPORTMAP__" not in html


def test_referans_yolu_routes_cars_to_iskelet(monkeypatch):
    monkeypatch.setattr(isk, "hazir", lambda: (True, ""))
    k1 = ry.yol_sec("police_car", "modern police sedan with blue-red roof lightbar", "tasit", [], "otomatik")
    assert k1["yol"] == "iskelet" and k1["alt_tur"] == "polis_araci"
    k2 = ry.yol_sec("stolen_car", "black getaway car speeding on highway", "tasit", [], "otomatik")
    assert k2["yol"] == "iskelet" and k2["alt_tur"] == "otomobil"


# ------------------------------------------------------------------ 2. Dual-Input Face Crop, Placeholder Guard & Seed
def _char_sheet(path, w=900, h=400):
    """3-view synthetic character sheet: light grey bg with 3 dark standing figures."""
    filtre = ",".join(f"drawbox=x={x}:y=40:w=90:h=320:color=0x252525:t=fill" for x in (110, 410, 710))
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=0xd4d4d4:s={w}x{h}",
         "-vf", filtre, "-frames:v", "1", str(path)],
        check=True,
    )
    return path


def test_yuz_kirp_creates_upper_face_crop_and_falls_back_safely(tmp_path):
    sheet = _char_sheet(tmp_path / "detektif__kart__s42.png")
    yuz = ref.yuz_kirp(sheet)
    assert yuz.name.endswith("__yuz.png") and yuz.exists()
    img = gorsel.oku(yuz)
    h, w = img.shape[:2]
    assert 64 <= h < 220 and 64 <= w < 300
    assert (img[:, :, 0] < 80).any()

    # Unreadable tiny file safely falls back without crashing
    bad = tmp_path / "broken.png"
    bad.write_bytes(b"not-a-png")
    assert ref.yuz_kirp(bad) == bad


def test_k_kare_cu_prefers_yuz_kirp_for_human_and_uses_deterministic_seed(tmp_path, monkeypatch):
    film = tmp_path / "den_police"
    (film / "03_previz").mkdir(parents=True)
    (film / "00_brief").mkdir(parents=True)
    sheet = _char_sheet(film / "polis__kart__s42.png")
    (film / "cadde.png").write_bytes(b"x")
    cont = {
        "characters": {"polis": {"description": "veteran police detective in dark jacket", "tur": "insan", "ref": sheet.name}},
        "locations": {"cadde": {"description": "wide four-lane city boulevard at night", "ref": "cadde.png"}},
        "objects": {}, "time_of_day": {},
    }
    shot = {
        "id": "sc02_sh01", "size": "CU", "angle": "eye-level", "location": "cadde",
        "characters": ["polis"], "start_state": "establish the place and the scale",
        "purpose": "Detective locks eyes on the getaway car",
    }
    (film / "continuity.json").write_text(json.dumps(cont), encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": [shot]}), encoding="utf-8")
    monkeypatch.setattr(gorsel._ortak, "film_yolu", lambda f: film)
    calls = []
    monkeypatch.setattr(gorsel, "calistir_motor", lambda islem, prompt, cikti, w, h, seed, gorseller, dry, negatif="":
                        calls.append({"prompt": prompt, "seed": seed, "gorseller": [Path(g) for g in gorseller]}))
    gorsel.k_kare(argparse.Namespace(film=str(film), shot="sc02_sh01", aday=1, seed=None, mod="foto", dry_run=True, hangi="baslangic"))
    c = calls[0]
    assert [g.name for g in c["gorseller"]] == ["polis__kart__s42__tek__yuz.png"]
    assert "close-up face identity reference" in c["prompt"]
    assert "establish the place and the scale" not in c["prompt"].lower()
    assert "Detective locks eyes on the getaway car" in c["prompt"]
    assert c["seed"] == gorsel.plan_tohumu(film.name, "sc02_sh01")
    assert gorsel.plan_tohumu("film_a", "sc01_sh01") != gorsel.plan_tohumu("film_b", "sc01_sh01")
    assert gorsel.plan_tohumu("film_a", "sc01_sh01") != gorsel.plan_tohumu("film_a", "sc01_sh02")


# ------------------------------------------------------------------ 3. JSON-Structured Surgical Revise
def test_cerrahi_revize_envelope_and_json_mode(tmp_path, monkeypatch):
    film = tmp_path / "f"
    ref_dir = film / "01_bible" / "referans" / "karakter"
    ref_dir.mkdir(parents=True)
    img = ref_dir / "hero__kart__s42.png"
    img.write_bytes(b"\x89PNG\r\n\x1a\nfake")
    (film / "continuity.json").write_text(json.dumps({"characters": {"hero": {"description": "detective", "tur": "insan"}}}), encoding="utf-8")
    monkeypatch.setattr(gorsel._ortak, "film_yolu", lambda f: film)
    prompts = []
    monkeypatch.setattr(gorsel, "calistir_motor", lambda islem, prompt, cikti, *a, **kw:
                        (prompts.append(prompt), Path(cikti).write_bytes(b"ok"))[0])

    # Default envelope path
    gorsel.k_revize(argparse.Namespace(film=str(film), karakter="hero", mekan=None, nesne=None, saat=None,
                                       dosya=str(img), talimat="change jacket to dark navy", seed=5, dry_run=False, foto=False, cerrahi=False))
    assert "MODIFY ONLY: change jacket to dark navy" in prompts[0]
    assert "PRESERVE UNCHANGED:" in prompts[0] and "Keep everything else identical to image 1" in prompts[0]

    # VLM JSON surgical path
    def fake_vlm(yol, istem, sema, ad, gonder=None, max_tokens=400):
        return {"subject": "male detective 40s", "clothing": "brown leather jacket", "environment": "grey studio",
                "lighting": "soft even", "composition": "three views"}

    monkeypatch.setattr(ref, "goru_json", fake_vlm)
    gorsel.k_revize(argparse.Namespace(film=str(film), karakter="hero", mekan=None, nesne=None, saat=None,
                                       dosya=str(img), talimat="change jacket to dark navy", seed=6, dry_run=False, foto=False, cerrahi=True))
    assert "JSON_EDIT_SPEC:" in prompts[1] and "brown leather jacket" in prompts[1] and "MODIFY ONLY: change jacket to dark navy" in prompts[1]


# ------------------------------------------------------------------ 4. MiniMax H3 Reference Phrasing Hook
def test_cekim_kuyrugu_ref_mod_phrasing_opt_in():
    base_cont = {
        "characters": {"detektif": {"description": "veteran detective"}},
        "objects": {"polis_araci": {"description": "white patrol sedan"}},
        "locations": {"bulvar": {"description": "wide four-lane boulevard"}},
        "time_of_day": {"gece": {"description": "rainy night"}},
    }
    shot = {"id": "sc01_sh01", "size": "Wide shot", "characters": ["detektif"], "props": ["polis_araci"],
            "location": "bulvar", "time": "gece", "action": "patrol sedan accelerates down the boulevard"}
    p_plain = ck.prompt_kur(shot, base_cont)
    assert "seen in picture" not in p_plain

    ref_cont = {
        **base_cont,
        "characters": {"detektif": {"description": "veteran detective", "ref_mod": "01_bible/referans/karakter/detektif__tek.png"}},
        "objects": {"polis_araci": {"description": "white patrol sedan", "ref_mod": "01_bible/referans/nesne/polis_araci__iskelet__s42.png"}},
    }
    rm = ck.ref_mod_ozeti(shot, ref_cont)
    assert len(rm) == 2 and rm[0]["id"] == "detektif" and rm[1]["id"] == "polis_araci"
    p_ref = ck.prompt_kur(shot, ref_cont)
    assert "detektif (veteran detective) as seen in picture 1" in p_ref
    assert "polis_araci (white patrol sedan) as seen in picture 2" in p_ref

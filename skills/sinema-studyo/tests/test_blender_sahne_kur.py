"""TDD tests for _blender_sahne_kur.py (2-tier autonomous Blender 3D Scene Builder)."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

import _blender_sahne_kur as bsk


def _proje_kur(
    tmp_path: Path,
    cont: dict | None = None,
    shots: list[dict] | None = None,
    look_dna: dict | None = None,
    hdri_rel: str | None = None,
) -> Path:
    film = tmp_path / "test_film"
    (film / "01_bible").mkdir(parents=True, exist_ok=True)
    (film / "03_previz").mkdir(parents=True, exist_ok=True)

    (film / "continuity.json").write_text(
        json.dumps(cont or {}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (film / "03_previz" / "shotlist.json").write_text(
        json.dumps({"fps": 24, "shots": shots or []}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    if look_dna is not None:
        (film / "01_bible" / "look_dna.json").write_text(
            json.dumps(look_dna, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    if hdri_rel:
        hdri_p = film / "01_bible" / "referans" / "polyhaven" / hdri_rel
        hdri_p.parent.mkdir(parents=True, exist_ok=True)
        hdri_p.write_bytes(b"#?RADIANCE\nFORMAT=32-bit_rle_rgbe\n\n-Y 1 +X 1\n\x00\x00\x00\x00")
    return film


def _blend_gecerli_mi(yol: Path) -> bool:
    """Blender dosya imzasi kontrolu (duz BLENDER veya zstd/gzip sikistirilmis)."""
    if not yol.is_file() or yol.stat().st_size < 64:
        return False
    bas = yol.read_bytes()[:12]
    return bas.startswith(b"BLENDER") or bas.startswith(b"\x28\xb5\x2f\xfd") or bas.startswith(b"\x1f\x8b")


# ------------------------------------------------------------------ 1. Arketip siniflandirma


@pytest.mark.parametrize(
    ("loc_id", "loc_data", "beklenen"),
    [
        ("firtinali_deniz", {"description": "Stormy open sea waves at night"}, "acik_deniz"),
        ("kalyon_guverte", {"description": "Wooden ship deck of an Ottoman galleon"}, "acik_deniz"),
        ("galata_rihtim", {"description": "Stone harbor quay with mooring bollards"}, "liman_rihtim"),
        ("tersane_iskele", {"description": "Old boatyard pier and dock"}, "liman_rihtim"),
        ("tas_sokak", {"description": "Narrow cobblestone alley with high stone facades"}, "dar_sokak"),
        ("kaptan_kamara", {"description": "Dimly lit wooden cabin interior room"}, "kapali_oda"),
        ("kuzey_yaylasi", {"description": "Wide open mountain valley landscape"}, "genis_arazi"),
    ],
)
def test_archetype_detection(loc_id, loc_data, beklenen):
    assert bsk.set_arketipi_bul(loc_id, loc_data) == beklenen


# ------------------------------------------------------------------ 2. Master Set spec + Poly Haven HDRI


def test_master_set_spec_picks_up_polyhaven_hdri_and_landmarks(tmp_path):
    cont = {
        "donem": "17th century Ottoman maritime era",
        "locations": {
            "galata_rihtim": {
                "description": "Foggy stone harbor quay at midnight under moonlight",
            }
        },
        "spatial_layouts": {
            "galata_rihtim": {
                "en_m": 32.0,
                "boy_m": 28.0,
                "ogeler": [
                    {"id": "galata_kulesi", "x": 0.0, "y": 14.0, "z": 0.0, "yon_deg": 0},
                    {"id": "fener_diregi", "x": -4.0, "y": 2.0, "z": 0.0, "yon_deg": 45},
                ],
            }
        },
    }
    look_dna = {
        "dp_lens_kilidi": {"odak_araligi_mm": [24, 35, 50, 85], "en_boy_orani": "2.39:1"},
        "isik_profili": {"sicaklik_tanim": "cold moonlight + warm lantern", "pratik_kaynaklar": ["oil lantern"]},
    }
    film = _proje_kur(tmp_path, cont=cont, look_dna=look_dna, hdri_rel="hdri/moonless_golf/moonless_golf_2k.exr")

    spec = bsk.master_set_spec_kur(film, "galata_rihtim")
    assert spec["tier"] == "master_set"
    assert spec["location_id"] == "galata_rihtim"
    assert spec["arketip"] == "liman_rihtim"
    assert spec["gece"] is True
    assert spec["blend_rel"] == "01_bible/referans/mekan/galata_rihtim.blend"
    assert spec["hdri_path"] is not None
    assert spec["hdri_path"].endswith("moonless_golf_2k.exr")
    assert spec["world"]["hdri_path"] == spec["hdri_path"]
    assert len(spec["landmarks"]) == 2
    assert spec["landmarks"][0]["id"] == "galata_kulesi"
    assert spec["render"]["engine"] == "BLENDER_EEVEE"
    assert spec["render"]["view_transform"] == "Standard"
    assert spec["render"]["look"] == "None"
    assert spec["render"]["width"] == 1344
    assert spec["render"]["height"] == 576
    assert len(spec["lights"]) >= 2


def test_master_set_kur_runs_headless_blender_command(tmp_path):
    film = _proje_kur(
        tmp_path,
        cont={"locations": {"dar_gecit": {"description": "Narrow stone street"}}},
    )
    cagrilar = []

    def sahte_calistir(cmd, spec):
        cagrilar.append((cmd, spec))
        return 0, "ok", ""

    res = bsk.master_set_kur(film, "dar_gecit", blender="/fake/Blender", calistir=sahte_calistir)
    assert res["ok"] is True
    assert res["arketip"] == "dar_sokak"
    assert res["blend_path"] == "01_bible/referans/mekan/dar_gecit.blend"
    assert len(cagrilar) == 1
    cmd, _ = cagrilar[0]
    assert cmd[0] == "/fake/Blender"
    assert "--background" in cmd
    assert "--python-exit-code" in cmd
    assert "1" in cmd


# ------------------------------------------------------------------ 3. Plan Sahnesi spec + Master Set mirasi


def test_plan_sahnesi_spec_inherits_existing_master_set_and_props(tmp_path):
    cont = {
        "locations": {"galata_rihtim": {"description": "Stone harbor quay at night"}},
        "characters": {
            "suleyman": {"tur": "insan", "description": "Ottoman captain in dark kaftan"},
        },
        "objects": {
            "kara_kalyon": {"glb": "01_bible/referans/nesne/kara_kalyon.glb"},
        },
    }
    shots = [
        {
            "id": "sc01_sh01",
            "location": "galata_rihtim",
            "size": "WS",
            "angle": "low-angle",
            "move": "crane-up",
            "characters": ["suleyman"],
            "props": ["kara_kalyon"],
        }
    ]
    look_dna = {"dp_lens_kilidi": {"odak_araligi_mm": [24, 40, 75], "en_boy_orani": "2.39:1"}}
    film = _proje_kur(tmp_path, cont=cont, shots=shots, look_dna=look_dna)

    # Master set ve prop GLB dosyalarini olustur
    master_blend = film / "01_bible" / "referans" / "mekan" / "galata_rihtim.blend"
    master_blend.parent.mkdir(parents=True, exist_ok=True)
    master_blend.write_bytes(b"BLENDER-dummy-master")

    prop_glb = film / "01_bible" / "referans" / "nesne" / "kara_kalyon.glb"
    prop_glb.parent.mkdir(parents=True, exist_ok=True)
    prop_glb.write_bytes(b"glTF-dummy")

    spec = bsk.plan_sahnesi_spec_kur(film, "sc01_sh01")
    assert spec["tier"] == "plan_sahnesi"
    assert spec["master_miras"] is True
    assert spec["master_blend_path"] == str(master_blend.resolve())
    assert spec["blend_rel"] == "03_previz/blender/sc01_sh01.blend"
    assert spec["camera"]["frame_start"] == 1
    assert spec["camera"]["frame_end"] == 56
    assert spec["camera"]["fps"] == 24
    assert spec["camera"]["lens_mm"] in (24.0, 40.0)
    assert spec["camera"]["sea_swell"]["enabled"] is True
    assert spec["camera"]["sea_swell"]["roll_deg"] > 0
    assert spec["camera"]["sea_swell"]["heave_m"] > 0
    assert len(spec["props"]) == 1
    assert spec["props"][0]["glb_path"] == str(prop_glb.resolve())


def test_plan_sahnesi_kur_auto_creates_master_set_when_missing(tmp_path):
    film = _proje_kur(
        tmp_path,
        cont={"locations": {"acik_deniz_01": {"description": "Open sea storm"}}},
        shots=[{"id": "sc02_sh01", "location": "acik_deniz_01", "size": "MS", "move": "dolly-in"}],
    )
    tiers = []

    def sahte_calistir(cmd, spec):
        tiers.append(spec["tier"])
        return 0, "ok", ""

    res = bsk.plan_sahnesi_kur(film, "sc02_sh01", master_olustur=True, blender="/fake/Blender", calistir=sahte_calistir)
    assert res["ok"] is True
    assert res["master_olusturuldu"] is True
    assert res["master_miras"] is True
    assert tiers == ["master_set", "plan_sahnesi"]


# ------------------------------------------------------------------ 4. Kamera hareket esleme


@pytest.mark.parametrize("move", ["crane-up", "dolly-in", "arc-right", "static-shot"])
def test_camera_move_mapping(tmp_path, move):
    film = _proje_kur(
        tmp_path,
        cont={"locations": {"oda_01": {"description": "Quiet wooden room interior"}}},
        shots=[{"id": "sc01_sh01", "location": "oda_01", "size": "MS", "angle": "eye-level", "move": move}],
        look_dna={"dp_lens_kilidi": {"odak_araligi_mm": [28, 50, 85]}},
    )
    spec = bsk.plan_sahnesi_spec_kur(film, "sc01_sh01")
    cam = spec["camera"]
    assert cam["move_type"] == move
    assert cam["sea_swell"]["enabled"] is False

    s_loc = cam["start_location"]
    e_loc = cam["end_location"]
    if move == "crane-up":
        assert e_loc[2] > s_loc[2] + 1.5
    elif move == "dolly-in":
        assert cam["dist_end"] < cam["dist_start"]
    elif move == "arc-right":
        assert cam["az_end_deg"] > cam["az_start_deg"]
        assert e_loc != s_loc
    elif move == "static-shot":
        assert e_loc == s_loc
        assert cam["dist_end"] == cam["dist_start"]
        assert cam["az_end_deg"] == cam["az_start_deg"]


# ------------------------------------------------------------------ 5. Insan silueti (duz silindir yasak, §45)


def test_human_silhouette_spec_never_cylinder(tmp_path):
    film = _proje_kur(
        tmp_path,
        cont={
            "locations": {"sokak": {"description": "Cobblestone street"}},
            "characters": {
                "kaptan": {"tur": "insan", "description": "Tall captain in cloak"},
                "tayfa": {"tur": "insan", "description": "Sailor holding lantern"},
            },
        },
        shots=[{"id": "sc01_sh02", "location": "sokak", "size": "FS", "move": "push-in", "characters": ["kaptan", "tayfa"]}],
    )
    spec = bsk.plan_sahnesi_spec_kur(film, "sc01_sh02")
    assert len(spec["characters"]) == 2
    for ch in spec["characters"]:
        assert ch["tur"] == "insan"
        assert ch["silhouette_type"] == "human_articulated"
        assert "cylinder" not in ch["silhouette_type"].lower()
        assert set(ch["parts"]) == {
            "head_sphere",
            "torso_cloak_cone",
            "arm_left",
            "arm_right",
            "leg_left_stride",
            "leg_right_stride",
        }


# ------------------------------------------------------------------ 6. Path traversal reddi


@pytest.mark.parametrize("kotu_id", ["../etc/passwd", "a/b", "a\\b", "..", "", "  ", "bad\x00id"])
def test_path_traversal_rejected(tmp_path, kotu_id):
    film = _proje_kur(tmp_path)
    with pytest.raises(ValueError):
        bsk.master_set_spec_kur(film, kotu_id)
    with pytest.raises(ValueError):
        bsk.plan_sahnesi_spec_kur(film, kotu_id)


def test_prop_glb_path_traversal_ignored(tmp_path):
    dis_dosya = tmp_path / "disari.glb"
    dis_dosya.write_bytes(b"glTF")
    film = _proje_kur(
        tmp_path,
        cont={"objects": {"kacak": {"glb": "../disari.glb"}}},
        shots=[{"id": "sc01_sh01", "props": ["kacak"]}],
    )
    spec = bsk.plan_sahnesi_spec_kur(film, "sc01_sh01")
    assert spec["props"][0]["glb_path"] is None


# ------------------------------------------------------------------ 7. Gercek Headless Blender entegrasyon testi


def test_real_headless_blender_builds_master_and_shot_blends(tmp_path):
    blender_bin = bsk.blender_bul()
    if not blender_bin:
        pytest.skip("Blender binary bulunamadi; headless entegrasyon testi atlandi.")

    cont = {
        "donem": "17th century Ottoman maritime era",
        "locations": {
            "galata_rihtim": {"description": "Stone harbor quay at night under cold moonlight"},
        },
        "spatial_layouts": {
            "galata_rihtim": {
                "en_m": 28.0,
                "boy_m": 24.0,
                "ogeler": [
                    {"id": "galata_kulesi", "x": 0.0, "y": 10.0, "z": 0.0, "yon_deg": 0},
                ],
            }
        },
        "characters": {
            "suleyman": {"tur": "insan", "description": "Ottoman captain in heavy cloak"},
        },
    }
    shots = [
        {
            "id": "sc01_sh01",
            "location": "galata_rihtim",
            "size": "WS",
            "angle": "low-angle",
            "move": "crane-up",
            "characters": ["suleyman"],
            "props": ["sandik"],
        }
    ]
    look_dna = {"dp_lens_kilidi": {"odak_araligi_mm": [24, 35, 50], "en_boy_orani": "2.39:1"}}
    film = _proje_kur(tmp_path, cont=cont, shots=shots, look_dna=look_dna)

    # 1. Master Set .blend uret
    m_res = bsk.master_set_kur(film, "galata_rihtim", blender=blender_bin)
    master_yol = film / m_res["blend_path"]
    assert m_res["ok"] is True
    assert _blend_gecerli_mi(master_yol), f"Gecersiz master .blend: {master_yol}"

    # 2. Master Set'i miras alan Plan Sahnesi .blend uret
    s_res = bsk.plan_sahnesi_kur(film, "sc01_sh01", master_olustur=True, blender=blender_bin)
    shot_yol = film / s_res["blend_path"]
    assert s_res["ok"] is True
    assert s_res["master_miras"] is True
    assert s_res["master_olusturuldu"] is False  # zaten vardi, miras aldi
    assert _blend_gecerli_mi(shot_yol), f"Gecersiz plan .blend: {shot_yol}"

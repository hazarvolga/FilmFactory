"""sinema-studyo _renk_mirasi.py (3-Katmanli Renk Mirasi, ACES 2.0, LOOK=0) birim testleri."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _look_dna  # noqa: E402
import _renk_mirasi  # noqa: E402


def _bos_film(tmp_path: Path) -> Path:
    film = tmp_path / "renk-film"
    (film / "01_bible").mkdir(parents=True)
    (film / "03_previz").mkdir(parents=True)
    return film


def test_sablon_ve_varsayilan_degismezler():
    s1 = _renk_mirasi.sablon()
    s2 = _renk_mirasi.sablon()
    assert s1["aces_version"] == "2.0"
    assert s1["master_look_zero"] is True
    assert s1["hdr_direction"] == "HDR_TO_SDR_TRIM_ONLY"
    s1["project"]["exposure_ev"] = 1.5
    assert s2["project"]["exposure_ev"] == 0.0


def test_dosyalar_yokken_guvenli_varsayilan_cozum(tmp_path):
    film = _bos_film(tmp_path)
    res = _renk_mirasi.renk_coz(film, "sc01_sh01")

    assert res["shot_id"] == "sc01_sh01"
    assert res["aces_version"] == "2.0"
    assert res["working_space"] == "ACEScct"
    assert res["master_look_zero"] is True
    assert res["hdr_direction"] == "HDR_TO_SDR_TRIM_ONLY"
    assert res["lut"] is None
    assert res["uygulanan_katmanlar"] == []
    assert res["uyarilar"] == []


def test_uc_katmanli_miras_project_scene_shot_ve_inline(tmp_path):
    film = _bos_film(tmp_path)

    # Look DNA tabani
    dna = _look_dna.sablon()
    dna["dp_lens_kilidi"]["renk_notrlugu"] = "neutral filmic tones, no baked LUT (LOOK=0)"
    _look_dna.kaydet(film, dna)

    # 3 katmanli renk_mirasi.json
    miras = {
        "schema_version": "1.0",
        "project": {
            "working_space": "ACEScct",
            "odt": "Rec.709 (100 nits)",
            "lut": "07_renk/luts/show_neutral.cube",
            "lut_strength": 0.6,
            "cdl": {"slope": [1.02, 1.0, 0.98], "saturation": 0.95},
            "temp_shift": 0.02,
        },
        "scenes": {
            "2": {
                "lut": "07_renk/luts/sc02_night.cube",
                "temp_shift": -0.06,
                "cdl": {"offset": [0.0, 0.0, 0.02]},
            }
        },
        "shots": {
            "sc02_sh03": {
                "exposure_ev": 0.35,
                "lut_strength": 0.8,
            }
        },
    }
    (film / "01_bible" / "renk_mirasi.json").write_text(json.dumps(miras), encoding="utf-8")

    # Shotlist + inline color_override
    shotlist = {
        "shots": [
            {"id": "sc01_sh01", "scene": 1},
            {"id": "sc02_sh02", "scene": 2},
            {"id": "sc02_sh03", "scene": 2, "color_override": {"tint_shift": -0.02}},
        ]
    }
    (film / "03_previz" / "shotlist.json").write_text(json.dumps(shotlist), encoding="utf-8")

    # Plan 1: yalnizca look_dna + project
    p1 = _renk_mirasi.renk_coz(film, "sc01_sh01")
    assert p1["lut"] == "07_renk/luts/show_neutral.cube"
    assert p1["temp_shift"] == 0.02
    assert p1["kaynak_haritasi"]["lut"] == "project"
    assert p1["uygulanan_katmanlar"] == ["look_dna", "project"]

    # Plan 2: project + scene
    p2 = _renk_mirasi.renk_coz(film, "sc02_sh02")
    assert p2["lut"] == "07_renk/luts/sc02_night.cube"
    assert p2["lut_strength"] == 0.6  # project'ten miras
    assert p2["temp_shift"] == -0.06  # scene override
    assert p2["cdl"]["slope"] == [1.02, 1.0, 0.98]  # project'ten miras
    assert p2["cdl"]["offset"] == [0.0, 0.0, 0.02]  # scene override
    assert p2["kaynak_haritasi"]["lut"] == "scene"
    assert p2["kaynak_haritasi"]["lut_strength"] == "project"

    # Plan 3: project + scene + shot + inline
    p3 = _renk_mirasi.renk_coz(film, "sc02_sh03")
    assert p3["lut"] == "07_renk/luts/sc02_night.cube"  # scene
    assert p3["lut_strength"] == 0.8  # shot
    assert p3["exposure_ev"] == 0.35  # shot
    assert p3["tint_shift"] == -0.02  # shotlist inline color_override
    assert p3["master_look_zero"] is True
    assert p3["hdr_direction"] == "HDR_TO_SDR_TRIM_ONLY"
    assert p3["uygulanan_katmanlar"] == ["look_dna", "project", "scene", "shot"]


def test_look_zero_ve_hdr_yonu_ihlal_edilemez(tmp_path):
    film = _bos_film(tmp_path)
    kotu = {
        "master_look_zero": False,
        "hdr_direction": "SDR_TO_HDR",
        "project": {"master_look_zero": False},
        "shots": {"sc01_sh01": {"hdr_direction": "SDR_TO_HDR_UPCONVERT"}},
    }
    (film / "01_bible" / "renk_mirasi.json").write_text(json.dumps(kotu), encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(
        json.dumps({"shots": [{"id": "sc01_sh01", "scene": 1}]}),
        encoding="utf-8",
    )

    res = _renk_mirasi.renk_coz(film, "sc01_sh01")
    assert res["master_look_zero"] is True
    assert res["hdr_direction"] == "HDR_TO_SDR_TRIM_ONLY"
    assert len(res["uyarilar"]) >= 2
    assert any("LOOK=0" in u for u in res["uyarilar"])
    assert any("HDR_TO_SDR_TRIM_ONLY" in u for u in res["uyarilar"])


def test_resolve_renk_raporu_ve_cli(tmp_path, capsys):
    film = _bos_film(tmp_path)
    (film / "01_bible" / "renk_mirasi.json").write_text(
        json.dumps({
            "project": {"lut": "07_renk/luts/main.cube", "lut_strength": 0.5},
            "scenes": {"1": {"temp_shift": 0.03}},
            "shots": {"sc01_sh02": {"exposure_ev": -0.25}},
        }),
        encoding="utf-8",
    )
    (film / "03_previz" / "shotlist.json").write_text(
        json.dumps({"shots": [{"id": "sc01_sh01", "scene": 1}, {"id": "sc01_sh02", "scene": 1}]}),
        encoding="utf-8",
    )

    rapor = _renk_mirasi.resolve_renk_raporu(film)
    assert rapor["plan_sayisi"] == 2
    assert rapor["sahne_override_sayisi"] == 2
    assert rapor["shot_override_sayisi"] == 1
    assert rapor["master_look_zero"] is True
    assert rapor["hdr_direction"] == "HDR_TO_SDR_TRIM_ONLY"

    _renk_mirasi.k_renk_mirasi(["rapor", str(film), "--json"])
    cikti = json.loads(capsys.readouterr().out)
    assert cikti["plan_sayisi"] == 2
    assert cikti["master_look_zero"] is True

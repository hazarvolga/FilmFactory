"""TDD tests for _blender_floorplan.py (2D SVG floorplan + optional headless Blender job)."""
from __future__ import annotations

import json
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

import _blender_floorplan as fp


def _proje_kur(tmp_path: Path, cont: dict, shots: list[dict]) -> Path:
    film = tmp_path / "test_film"
    (film / "03_previz").mkdir(parents=True, exist_ok=True)
    (film / "continuity.json").write_text(json.dumps(cont, ensure_ascii=False, indent=2), encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(
        json.dumps({"fps": 24, "shots": shots}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return film


def test_floorplan_svg_from_spatial_layout_and_shotlist(tmp_path):
    cont = {
        "spatial_layouts": {
            "liman_iskele": {
                "en_m": 24.0,
                "boy_m": 32.0,
                "eksen_180_deg": 15.0,
                "tarif_en": "Quay wall on north, ship bow pointing south-east",
                "ogeler": [
                    {"id": "pruva", "x": 0.0, "y": 8.0, "z": 0.0, "yon_deg": 180},
                    {"id": "fener_diregi", "x": -5.0, "y": 4.0, "z": 0.0, "yon_deg": 0},
                ],
                "kamera_noktalari": [
                    {"id": "cam_A", "x": -6.0, "y": -4.0, "z": 1.6, "hedef": "pruva"},
                    {"id": "cam_B", "x": 4.0, "y": -5.0, "z": 1.6, "hedef": "fener_diregi"},
                ],
            }
        }
    }
    shots = [
        {"id": "sc01_sh01", "scene": 1, "location": "liman_iskele", "size": "WS", "floorplan_cam_id": "cam_A"},
        {"id": "sc01_sh02", "scene": 1, "location": "liman_iskele", "size": "CU", "floorplan_cam_id": "cam_B"},
        {"id": "sc02_sh01", "scene": 2, "location": "baska_yer", "size": "MS"},
    ]
    film = _proje_kur(tmp_path, cont, shots)

    res = fp.floorplan_uret(film, "sc01", svg=True, blend=False)
    assert res["ok"] is True
    assert res["sahne"] == "sc01"
    assert res["location_id"] == "liman_iskele"
    assert res["oge_sayisi"] == 2
    assert res["kamera_sayisi"] == 2
    assert res["svg_path"] == "03_previz/floorplans/sc01_floorplan.svg"
    assert res["blend_path"] is None

    svg_file = film / res["svg_path"]
    assert svg_file.is_file()
    svg_text = svg_file.read_text(encoding="utf-8")
    root = ET.fromstring(svg_text)
    assert root.tag.endswith("svg")
    assert "pruva" in svg_text
    assert "fener_diregi" in svg_text
    assert "cam_A (WS)" in svg_text
    assert "cam_B (CU)" in svg_text
    assert 'data-role="axis-180"' in svg_text
    assert "180° AKS" in svg_text


def test_floorplan_accepts_scene_number_and_synthesizes_cameras_when_layout_absent(tmp_path):
    film = _proje_kur(
        tmp_path,
        cont={},
        shots=[
            {"id": "sc03_sh01", "scene": 3, "location": "mahzen", "size": "EWS", "characters": ["kaptan"], "props": ["harita"]},
            {"id": "sc03_sh02", "scene": 3, "location": "mahzen", "size": "MCU", "characters": ["kaptan"]},
        ],
    )
    res = fp.floorplan_uret(film, 3, svg=True, blend=False)
    assert res["sahne"] == "sc03"
    assert res["kamera_sayisi"] == 2
    assert res["oge_sayisi"] == 2
    svg_text = (film / res["svg_path"]).read_text(encoding="utf-8")
    ET.fromstring(svg_text)
    assert "sc03_sh01 (EWS)" in svg_text
    assert "kaptan" in svg_text
    assert "harita" in svg_text


def test_frustum_poligon_fov_scales_cone_width():
    wide_cam = {"x": 0.0, "y": -6.0, "hedef_x": 0.0, "hedef_y": 0.0, "aim_deg": 90.0, "fov_deg": 70.0}
    tight_cam = {"x": 0.0, "y": -6.0, "hedef_x": 0.0, "hedef_y": 0.0, "aim_deg": 90.0, "fov_deg": 20.0}
    p_wide = fp.frustum_poligon(wide_cam, uzunluk=4.0)
    p_tight = fp.frustum_poligon(tight_cam, uzunluk=4.0)
    assert len(p_wide) == 3
    # Wider FOV must produce wider base between left and right rays
    wide_span = abs(p_wide[2][0] - p_wide[1][0])
    tight_span = abs(p_tight[2][0] - p_tight[1][0])
    assert wide_span > tight_span * 2.5


def test_blender_job_kur_and_mock_blend_export(tmp_path):
    cont = {
        "spatial_layouts": {
            "salon": {
                "en_m": 16.0,
                "boy_m": 12.0,
                "eksen_180_deg": 0.0,
                "ogeler": [{"id": "masa", "x": 0.0, "y": 1.0, "z": 0.0}],
                "kamera_noktalari": [{"id": "cam_1", "x": -3.0, "y": -4.0, "z": 1.6, "hedef": "masa"}],
            }
        }
    }
    shots = [{"id": "sc01_sh01", "scene": 1, "location": "salon", "size": "MS", "floorplan_cam_id": "cam_1"}]
    film = _proje_kur(tmp_path, cont, shots)

    job = fp.blender_job_kur(film, "sc01")
    assert job["bounds"] == {"en_m": 16.0, "boy_m": 12.0}
    assert job["ortho_camera"]["ortho_scale"] == 20.0
    assert job["blend_path"].endswith("03_previz/floorplans/sc01_floorplan.blend")
    assert job["png_path"].endswith("03_previz/floorplans/sc01_floorplan.png")

    seen_cmds = []

    def _fake_blender(cmd, job_data):
        seen_cmds.append(cmd)
        Path(job_data["blend_path"]).write_bytes(b"BLENDER_MOCK")
        Path(job_data["png_path"]).write_bytes(b"\x89PNG\r\n\x1a\nMOCK")
        return 0, "OK", ""

    res = fp.floorplan_uret(film, "sc01", svg=True, blend=True, blender="/fake/Blender", calistir=_fake_blender)
    assert res["ok"] is True
    assert res["svg_path"] == "03_previz/floorplans/sc01_floorplan.svg"
    assert res["blend_path"] == "03_previz/floorplans/sc01_floorplan.blend"
    assert res["png_path"] == "03_previz/floorplans/sc01_floorplan.png"
    assert res["job_path"] == "03_previz/floorplans/sc01_floorplan_job.json"
    assert len(seen_cmds) == 1
    assert "--background" in seen_cmds[0]


def test_sahne_kimlik_rejects_path_traversal():
    for bad in ("../etc", "sc01/foo", "", "a\\b", "bad id!"):
        with pytest.raises(ValueError):
            fp.sahne_kimlik_norm(bad)


def test_blender_kopru_cli_floorplan_and_kaynak_polyhaven(tmp_path, capsys, monkeypatch):
    import blender_kopru

    film = _proje_kur(
        tmp_path,
        cont={"spatial_layouts": {"deck": {"en_m": 18.0, "boy_m": 26.0, "eksen_180_deg": 0.0}}},
        shots=[{"id": "sc01_sh01", "scene": 1, "location": "deck", "size": "WS"}],
    )
    blender_kopru.main(["floorplan", str(film), "--sahne", "sc01", "--svg", "--json"])
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] is True
    assert out["svg_path"] == "03_previz/floorplans/sc01_floorplan.svg"
    assert (film / out["svg_path"]).is_file()

    # Mock Poly Haven search + download through blender_kopru.kaynak_polyhaven
    fake_assets = {
        "kloofendal_48d_partly_cloudy": {
            "name": "Kloofendal Partly Cloudy",
            "categories": ["skies", "outdoor"],
            "tags": ["sunset", "clouds"],
            "download_count": 50000,
        }
    }
    fake_files = {
        "hdri": {
            "2k": {
                "exr": {"url": "https://dl.polyhaven.org/file/ph-assets/HDRIs/exr/2k/kloof.exr", "size": 12, "md5": "abc"}
            }
        }
    }

    def _fake_fetch(url: str):
        if "/assets?" in url:
            return fake_assets
        return fake_files

    res_ara = blender_kopru.kaynak_polyhaven(tur="hdri", ara="cloudy", limit=5, fetch=_fake_fetch)
    assert res_ara["ok"] is True
    assert res_ara["islem"] == "ara"
    assert res_ara["toplam"] == 1
    assert res_ara["sonuclar"][0]["id"] == "kloofendal_48d_partly_cloudy"

    res_indir = blender_kopru.kaynak_polyhaven(
        film=film,
        tur="hdri",
        indir="kloofendal_48d_partly_cloudy",
        cozunurluk="2k",
        fetch=_fake_fetch,
        indirici=lambda _url: b"FAKE_EXR_BYTES",
    )
    assert res_indir["ok"] is True
    assert res_indir["islem"] == "indir"
    assert res_indir["license"] == "CC0 1.0"
    assert (film / res_indir["local_path"]).is_file()
    rights = json.loads((film / "08_teslim" / "rights.json").read_text(encoding="utf-8"))
    assert any(a["id"] == "kloofendal_48d_partly_cloudy" for a in rights.get("stock", []))


def test_svg_olustur_bos_ogeler_ve_kameralarda_hata_vermez():
    import _blender_floorplan
    svg = _blender_floorplan.svg_olustur({
        "sahne_id": "s01",
        "bounds": {"en_m": 16.0, "boy_m": 12.0},
        "ogeler": [],
        "kameralar": [],
        "eksen_180_deg": 0.0,
    })
    assert svg.startswith("<svg ") and "</svg>" in svg



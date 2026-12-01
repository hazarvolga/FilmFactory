import json

from gui.backend.readers.storyboard import _blender_plan


def test_scene_status_tracks_shot_dependencies(tmp_path):
    from _blender_sahne_kur import plan_sahnesi_spec_kur

    shot = {"id": "p1", "props": ["kutu"], "move": "dolly in"}
    cont = {"objects": {"kutu": {"glb": "kutu.glb"}}}
    folder = tmp_path / "03_previz" / "blender"
    folder.mkdir(parents=True)
    shots = folder.parent / "shotlist.json"
    shots.write_text(json.dumps({"shots": [shot]}))
    (tmp_path / "continuity.json").write_text(json.dumps(cont))
    assert not _blender_plan(tmp_path, shot, cont)["kare_uygun"]
    (tmp_path / "kutu.glb").touch()
    assert _blender_plan(tmp_path, shot, cont)["kare_uygun"]
    (folder / "p1.blend").touch()
    assert _blender_plan(tmp_path, shot, cont)["durum"] == "harici"
    spec = plan_sahnesi_spec_kur(tmp_path, "p1")
    (folder / "p1__scene_job.json").write_text(json.dumps(spec))
    assert _blender_plan(tmp_path, shot, cont)["durum"] == "hazır"
    shot["move"] = "arc right"
    shots.write_text(json.dumps({"shots": [shot]}))
    result = _blender_plan(tmp_path, shot, cont)
    assert result["durum"] == "eskimiş" and not result["kare_uygun"]

"""Unity 3B koprusu (unity_kopru.py) birim testleri."""
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import sinema  # noqa: E402
import unity_kopru as uk  # noqa: E402


def _film(tmp_path):
    film = tmp_path / "unity-film"
    (film / "03_previz").mkdir(parents=True)
    (film / "continuity.json").write_text(json.dumps({
        "objects": {"fener": {"description": "stone lighthouse"}},
        "characters": {},
        "locations": {},
    }), encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({
        "fps": 24,
        "shots": [{
            "id": "sc01_sh01",
            "size": "Wide shot",
            "angle": "low angle",
            "move": "slow push-in",
            "duration_s": 3.5,
            "action": "Lighthouse beam rotates over dark sea",
        }],
    }), encoding="utf-8")
    return film


def test_sinema_unity_komutu_ve_dosyalar_mevcut():
    assert sinema.KOMUT["unity"] == "unity_kopru.py"
    assert uk.BRIDGE_CS.is_file()
    assert (uk.REPO_ROOT / "unity" / "README.md").is_file()
    cs = uk.BRIDGE_CS.read_text(encoding="utf-8")
    assert "FilmFactoryBridge" in cs and "RenderShot" in cs and "Export Selected as GLB" in cs


def test_unity_durum_env_yolu_ile_algilar(tmp_path, monkeypatch):
    sahte_unity = tmp_path / "Unity"
    sahte_unity.write_text("#!/bin/sh\n", encoding="utf-8")
    sahte_unity.chmod(0o755)
    monkeypatch.setenv("UNITY_EDITOR_PATH", str(sahte_unity))
    d = uk.durum(hub_glob=str(tmp_path / "none/*"))
    assert d["ok"] is True
    assert d["unity_path"] == str(sahte_unity)
    assert d["bridge_mevcut"] is True


def test_shot_job_hazirla_ve_cekim_mp4_take_log_yazar(tmp_path):
    film = _film(tmp_path)
    proje = tmp_path / "UnityProj"
    proje.mkdir()

    job_yol, job = uk.shot_job_hazirla(film, "sc01_sh01", sahne="Assets/Scenes/Main.unity")
    assert job_yol.is_file()
    assert job["shot_id"] == "sc01_sh01" and job["duration_s"] == 3.5 and job["camera_angle"] == "low angle"

    yakala = {}

    def sahte_unity(cmd, j):
        yakala["cmd"] = cmd
        Path(j["output_mp4"]).write_bytes(b"\x00\x00\x00\x18ftypmp42")
        return 0, "ok", ""

    res = uk.cekim(film, proje, "sc01_sh01", sahne="Assets/Scenes/Main.unity", calistir=sahte_unity)
    assert res["ok"] is True
    assert "-batchmode" in yakala["cmd"] and "FilmFactoryBridge.RenderShot" in yakala["cmd"]
    assert (film / res["rel_path"]).is_file()
    with (film / "04_cekim" / "take-log.csv").open("r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 1 and rows[0]["katman"] == "unity" and rows[0]["karar"] == "" and rows[0]["izlendi"] == ""


def test_glb_al_referansa_kopyalar_ve_continuity_gunceller(tmp_path):
    film = _film(tmp_path)
    src = tmp_path / "lighthouse_export.glb"
    src.write_bytes(b"glTF\x02\x00\x00\x00dummy")

    res = uk.glb_al(film, src, grup="nesne", ad="fener")
    assert res["ok"] is True and res["glb"] == "01_bible/referans/nesne/fener.glb"
    assert (film / res["glb"]).is_file()
    cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    assert cont["objects"]["fener"]["glb"] == "01_bible/referans/nesne/fener.glb"
    assert cont["objects"]["fener"]["kaynak_glb"] == "unity"

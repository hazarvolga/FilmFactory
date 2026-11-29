import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import _kod_sahne3d as s3d
import kod


def test_sahne3d_in_kod_sablonlar():
    assert "sahne3d" in kod.SABLONLAR


def test_glb_discovery_prioritizes_shot_linked_assets(tmp_path):
    nesne = tmp_path / "01_bible" / "referans" / "nesne" / "_glb"
    kar = tmp_path / "01_bible" / "referans" / "karakter" / "_glb"
    nesne.mkdir(parents=True)
    kar.mkdir(parents=True)
    (nesne / "other_box.glb").write_bytes(b"glTF-other")
    (nesne / "white_sahin.glb").write_bytes(b"glTF-sahin")
    (kar / "zombie.glb").write_bytes(b"glTF-zombie")

    shot = {"id": "sc01_sh01", "props": ["white_sahin"], "characters": ["zombie"]}
    found = s3d.glb_varliklari_bul(tmp_path, shot)
    names = [x["ad"] for x in found]
    assert names[:2] == ["white_sahin", "zombie"]
    assert "other_box" in names


def test_html_uret_embeds_glb_and_animation_mixer(tmp_path):
    glb_dir = tmp_path / "01_bible" / "referans" / "nesne" / "_glb"
    glb_dir.mkdir(parents=True)
    (glb_dir / "sahin.glb").write_bytes(b"glTF-demo-bytes")

    shot = {
        "id": "sc01_sh02",
        "purpose": "Sahin Orbit",
        "duration_s": 3.0,
        "props": ["sahin"],
        "move": "slow orbit around car",
    }
    html = kod.html_uret(shot, "demo", "sahne3d", 1920, 1080, 24, film_dir=tmp_path)
    assert "GLTFLoader" in html
    assert "AnimationMixer" in html
    assert "three-sahne3d-glb" in html
    assert '"ad": "sahin"' in html

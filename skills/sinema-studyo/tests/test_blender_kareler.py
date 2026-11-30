"""blender_kopru.kareler() birim testleri: Blender 2 kare + FLUX boyama -> shotlist keyframe & end_keyframe."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import blender_kopru  # noqa: E402


def _film_hazirla(tmp_path, aspect="21:9", glb_ekle=True):
    (tmp_path / "03_previz").mkdir(parents=True)
    (tmp_path / "01_bible" / "referans" / "nesne").mkdir(parents=True)
    cont = {
        "donem": "17th century Ottoman naval world",
        "locations": {"halic": {"description": "stormy sea at night under full moon"}},
        "objects": {"gemi": {"description": "pitch-black three-masted Ottoman galleon"}},
    }
    if glb_ekle:
        glb = tmp_path / "01_bible" / "referans" / "nesne" / "gemi.glb"
        glb.write_bytes(b"glTF\x02\x00\x00\x00")
        cont["objects"]["gemi"]["glb"] = "01_bible/referans/nesne/gemi.glb"
    (tmp_path / "continuity.json").write_text(json.dumps(cont), encoding="utf-8")
    sl = {
        "film": "t",
        "aspect": aspect,
        "shots": [
            {
                "id": "sc01_sh01",
                "size": "Medium shot",
                "angle": "low angle",
                "move": "slow orbit",
                "location": "halic",
                "props": ["gemi"],
                "action": "Galleon turns into storm waves",
            }
        ],
    }
    (tmp_path / "03_previz" / "shotlist.json").write_text(json.dumps(sl), encoding="utf-8")
    return tmp_path


def test_kareler_glb_yoksa_hata_verir(tmp_path):
    film = _film_hazirla(tmp_path, glb_ekle=False)
    with pytest.raises(ValueError, match=r"\.glb"):
        blender_kopru.kareler(film, "sc01_sh01", calistir=lambda c, j: (0, "", ""), boya=lambda *a: None)


def test_kareler_iki_kare_cizer_boyar_ve_shotliste_baglar(tmp_path):
    film = _film_hazirla(tmp_path, aspect="21:9", glb_ekle=True)
    boya_cagrilari = []

    def fake_blender(_cmd, job):
        assert job["frame_count"] == 2
        assert (job["width"], job["height"]) == (1344, 576)
        d = Path(job["frames_dir"])
        (d / "frame_00001.png").write_bytes(b"PNG1")
        (d / "frame_00002.png").write_bytes(b"PNG2")
        return 0, "", ""

    def fake_boya(ham, hedef, w, h, talimat, seed):
        boya_cagrilari.append((ham.name, hedef.name, w, h, seed, talimat))
        hedef.write_bytes(b"PAINTED")

    res = blender_kopru.kareler(film, "sc01_sh01", seed=77, calistir=fake_blender, boya=fake_boya)
    assert res["ok"] is True
    assert res["keyframe"] == "03_previz/keyframes/sc01_sh01__b3d_ilk__s77.png"
    assert res["end_keyframe"] == "03_previz/keyframes/sc01_sh01__b3d_son__s77.png"
    assert len(boya_cagrilari) == 2
    assert "Ottoman galleon" in boya_cagrilari[0][5]
    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    assert sl["shots"][0]["keyframe"] == res["keyframe"]
    assert sl["shots"][0]["end_keyframe"] == res["end_keyframe"]


def test_sureklilik_refleri_tam_sahne_ve_mekan_plakasini_dislar(tmp_path):
    film = tmp_path / "f"
    (film / "01_bible" / "referans" / "karakter").mkdir(parents=True)
    (film / "01_bible" / "referans" / "nesne").mkdir(parents=True)
    (film / "01_bible" / "referans" / "mekan").mkdir(parents=True)
    (film / "03_previz" / "keyframes").mkdir(parents=True)
    k_ok = film / "01_bible" / "referans" / "karakter" / "kahraman.png"
    k_kf = film / "03_previz" / "keyframes" / "sc01_sh02.png"
    o_ok = film / "01_bible" / "referans" / "nesne" / "gemi.png"
    m_plaka = film / "01_bible" / "referans" / "mekan" / "sokak.png"
    for p in (k_ok, k_kf, o_ok, m_plaka):
        p.write_bytes(b"PNG")
    cont = {
        "characters": {
            "kahraman": {"ref": "01_bible/referans/karakter/kahraman.png"},
            "sahne_kopyasi": {"ref": "03_previz/keyframes/sc01_sh02.png"},
        },
        "objects": {"gemi": {"ref": "01_bible/referans/nesne/gemi.png"}},
        "locations": {"sokak": {"ref": "01_bible/referans/mekan/sokak.png"}},
    }
    shot = {"characters": ["kahraman", "sahne_kopyasi"], "props": ["gemi"], "location": "sokak"}
    refs = blender_kopru._sureklilik_refleri(film, shot, cont)
    rels = [r.relative_to(film.resolve()).as_posix() for r in refs]
    assert rels == ["01_bible/referans/karakter/kahraman.png", "01_bible/referans/nesne/gemi.png"]

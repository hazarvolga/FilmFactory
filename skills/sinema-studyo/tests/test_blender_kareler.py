"""blender_kopru.kareler() birim testleri: Blender 2 kare + FLUX boyama -> shotlist keyframe & end_keyframe."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import blender_kopru  # noqa: E402


def test_dolly_in_son_kare_boyanmis_genis_baglamdan_kirpilir(tmp_path, monkeypatch):
    cv2 = pytest.importorskip("cv2")
    import numpy as np

    film = _film_hazirla(tmp_path)
    sl = film / "03_previz/shotlist.json"
    veri = json.loads(sl.read_text())
    veri["shots"][0]["move"] = "dolly in"
    sl.write_text(json.dumps(veri))
    def render(cmd, job):
        assert job["closing_context"]
        for ad in ("frame_00001.png", "frame_00002.png", "closing_context.png"):
            (Path(job["frames_dir"]) / ad).touch()
        return 0, "", ""

    def boya(kaynak, hedef, w, h, *args, **kwargs):
        img = np.zeros((h, w, 3), np.uint8)
        if kaynak.name == "closing_context.png":
            img[h//4:3*h//4, w//4:3*w//4] = 173
        assert cv2.imwrite(str(hedef), img)

    monkeypatch.setattr(blender_kopru, "_flux_boya", boya)
    sonuc = blender_kopru.kareler(film, "sc01_sh01", sahne="test.blend", calistir=render)
    assert np.all(cv2.imread(str(film / sonuc["end_keyframe"])) == 173)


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


def test_kareler_boya_none_flux_yolu_son_kare_ilk_kareyi_ref_alir(tmp_path, monkeypatch):
    """P2-8: boya enjekte edilmediginde gercek `_flux_boya` yolu: ilk kare refs ile, son kare ilk boyali kareyi ilk ref alir."""
    film = _film_hazirla(tmp_path, glb_ekle=True)
    cagrilar = []

    def sahte_flux(ham, hedef, w, h, istem, seed, refs=None):
        cagrilar.append((ham.name, hedef, istem, refs))
        hedef.write_bytes(b"PAINTED")

    monkeypatch.setattr(blender_kopru, "_flux_boya", sahte_flux)

    def fake_blender(_cmd, job):
        d = Path(job["frames_dir"])
        (d / "frame_00001.png").write_bytes(b"PNG1")
        (d / "frame_00002.png").write_bytes(b"PNG2")
        return 0, "", ""

    blender_kopru.kareler(film, "sc01_sh01", seed=5, calistir=fake_blender)

    assert len(cagrilar) == 2
    (_, hedef_ilk, istem_ilk, refs_ilk), (_, _, istem_son, refs_son) = cagrilar
    assert refs_son[0] == hedef_ilk                       # son kare: ilk boyali kare birinci ref
    assert len(refs_son) <= 3
    assert "strictly preserve" in istem_son and "strictly preserve" not in istem_ilk
    assert refs_ilk is not None
    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    assert sl["shots"][0]["keyframe"].endswith("__b3d_ilk__s5.png")
    assert sl["shots"][0]["end_keyframe"].endswith("__b3d_son__s5.png")

"""Evrensel 3D GLB kamera aci cozumleme ve gorsel.py GLB kilidi testleri."""
import argparse
import json

import _glb_kamera
import gorsel


def test_kamera_acisi_coz_farkli_planlarda_farkli_aci_verir():
    c1 = _glb_kamera.kamera_acisi_coz("Wide shot", "high angle establishing view", sira=0)
    c2 = _glb_kamera.kamera_acisi_coz("Medium shot", "low angle three-quarter side view", sira=1)
    c3 = _glb_kamera.kamera_acisi_coz("Close-up detail shot", "dramatic low angle on front headlight", sira=2)
    c4 = _glb_kamera.kamera_acisi_coz("Extreme wide shot", "rear three-quarter high angle", sira=3)

    assert c1["el"] > 20 and c1["dist"] > 2.5
    assert c2["el"] < 10 and 40 <= c2["az"] <= 60
    assert c3["dist"] < 1.7 and c3["az"] < 30
    assert c4["az"] > 130 and c4["dist"] > 3.0


def test_gorsel_kare_glb_varsa_plan_acisindan_3d_render_kullanir(tmp_path, monkeypatch):
    film = tmp_path / "tren"
    (film / "00_brief").mkdir(parents=True)
    (film / "01_bible" / "referans" / "nesne").mkdir(parents=True)
    (film / "03_previz" / "keyframes").mkdir(parents=True)
    (film / "00_brief" / "brief.md").write_text("Yasaklar: insan yok\n", encoding="utf-8")
    glb = film / "01_bible" / "referans" / "nesne" / "loco.glb"
    glb.write_bytes(b"glTF-dummy")
    rendered_png = film / "03_previz" / "keyframes" / "_glb" / "sc01_sh02__loco" / "kareler" / "000000.png"
    rendered_png.parent.mkdir(parents=True)
    rendered_png.write_bytes(b"png-3d")

    (film / "continuity.json").write_text(json.dumps({
        "objects": {"loco": {"description": "steam locomotive", "glb": "01_bible/referans/nesne/loco.glb"}},
        "locations": {"bridge": {"description": "stone viaduct"}},
    }), encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({
        "shots": [{
            "id": "sc01_sh02",
            "location": "bridge",
            "props": ["loco"],
            "size": "Close-up detail shot",
            "angle": "dramatic low angle front",
            "action": "locomotive headlight cuts through fog",
        }],
    }), encoding="utf-8")

    monkeypatch.setattr(_glb_kamera, "glb_acilar_render", lambda g, kams, d, width=1664, height=928: {0: rendered_png})
    yakalanan = {}

    def sahte_kare_uret(a, out, sahne, seed, ref, cerceve, **kwargs):
        yakalanan["refler"] = list(ref[0])
        yakalanan["adlar"] = list(ref[1])
        yakalanan["yeni_kadraj"] = kwargs.get("yeni_kadraj")

    monkeypatch.setattr(gorsel, "_kare_uret", sahte_kare_uret)
    args = argparse.Namespace(
        film=str(film), shot="sc01_sh02", mod="foto", hangi="baslangic",
        aday=1, seed=42, dry_run=False,
    )
    gorsel.k_kare(args)

    assert yakalanan["refler"][0] == rendered_png
    assert "3D geometry and camera-angle reference" in yakalanan["adlar"][0]
    assert yakalanan["yeni_kadraj"] is False


def test_gorsel_kare_glb_ve_2d_renk_cift_kilidi_birlikte_eklenir(tmp_path, monkeypatch):
    film = tmp_path / "tren_cift"
    (film / "00_brief").mkdir(parents=True)
    (film / "01_bible" / "referans" / "nesne").mkdir(parents=True)
    (film / "03_previz" / "keyframes").mkdir(parents=True)
    (film / "00_brief" / "brief.md").write_text("Yasaklar: insan yok\n", encoding="utf-8")
    glb = film / "01_bible" / "referans" / "nesne" / "loco.glb"
    glb.write_bytes(b"glTF-dummy")
    ref2d = film / "01_bible" / "referans" / "nesne" / "loco__sahne__s42.png"
    ref2d.write_bytes(b"png-2d-color")
    rendered_png = film / "03_previz" / "keyframes" / "_glb" / "sc01_sh02__loco" / "kareler" / "000000.png"
    rendered_png.parent.mkdir(parents=True)
    rendered_png.write_bytes(b"png-3d")

    (film / "continuity.json").write_text(json.dumps({
        "objects": {
            "loco": {
                "description": "black steam locomotive with red wheels",
                "ref": "01_bible/referans/nesne/loco__sahne__s42.png",
                "glb": "01_bible/referans/nesne/loco.glb",
            },
        },
        "locations": {"bridge": {"description": "stone viaduct"}},
    }), encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({
        "shots": [{
            "id": "sc01_sh02",
            "location": "bridge",
            "props": ["loco"],
            "size": "Medium shot",
            "angle": "low angle three-quarter side view",
            "action": "locomotive crosses the stone viaduct",
        }],
    }), encoding="utf-8")

    monkeypatch.setattr(_glb_kamera, "glb_acilar_render", lambda g, kams, d, width=1664, height=928: {0: rendered_png})
    monkeypatch.setattr(gorsel._referans, "tek_gorunum", lambda p: p)
    yakalanan = {}

    def sahte_kare_uret(a, out, sahne, seed, ref, cerceve, **kwargs):
        yakalanan["refler"] = list(ref[0])
        yakalanan["adlar"] = list(ref[1])

    monkeypatch.setattr(gorsel, "_kare_uret", sahte_kare_uret)
    args = argparse.Namespace(
        film=str(film), shot="sc01_sh02", mod="foto", hangi="baslangic",
        aday=1, seed=42, dry_run=False,
    )
    gorsel.k_kare(args)

    assert yakalanan["refler"][:2] == [rendered_png, ref2d]
    assert "3D geometry and camera-angle reference" in yakalanan["adlar"][0]
    assert "exact color, surface material, headlight/bumper placement" in yakalanan["adlar"][1]
    assert "apply exact colors and details from image 2 onto the exact 3D silhouette and camera angle of image 1" in yakalanan["adlar"][1]


def test_iskelet_glb_html_includes_offline_draco_loader(tmp_path):
    import struct
    payload = json.dumps({"asset": {"version": "2.0"}, "extensionsUsed": ["KHR_draco_mesh_compression"]}).encode("utf-8")
    pad = (4 - len(payload) % 4) % 4
    payload += b" " * pad
    total = 12 + 8 + len(payload)
    glb_bytes = struct.pack("<4sII", b"glTF", 2, total) + struct.pack("<I4s", len(payload), b"JSON") + payload
    glb = tmp_path / "draco_test.glb"
    glb.write_bytes(glb_bytes)

    html = _glb_kamera.glb_html_olustur(glb, [{"az": 0, "el": 15, "dist": 2.5}])
    assert "DRACOLoader" in html
    assert "setDRACOLoader" in html
    assert '"draco":' in html and '"js_b64":' in html and '"wasm_b64":' in html

"""Kalici duzeltme 2 + 5 testleri:
- Fotogercekci master upscale'da realesrgan-x4plus secimi (yoksa veya grafikse animevideov3 fallback)
- Master uretiminde taslak (640x384 / __a4) take uyarisi
- Keyframe nesne/GLB isteminde tekillik kilidi (ikinci kule/bina/kopya yasagi).
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _glb_kamera  # noqa: E402
import gorsel  # noqa: E402
import kurgu_cikar as kc  # noqa: E402


def test_ai_model_coz_fotogercekci_x4plus_grafik_animevideov3(tmp_path):
    modeller = tmp_path / "models"
    modeller.mkdir()
    (modeller / "realesrgan-x4plus.bin").write_bytes(b"bin")
    assert kc.ai_model_coz(grafik=False, modeller_dir=modeller) == "realesrgan-x4plus"
    assert kc.ai_model_coz(grafik=True, modeller_dir=modeller) == "realesr-animevideov3"


def test_taslak_uyarisi_taslak_ve_a4_take_icin_uyarir():
    u1 = kc.taslak_uyarisi([{"take": "sc01_sh01__taslak__s42__p1234__a4", "meta": {"w": 640, "h": 384}}])
    assert "taslak (640x384 / 4 adim)" in u1 and "kilit" in u1
    u2 = kc.taslak_uyarisi([{"take": "sc01_sh01__kilit__s42__p1234", "meta": {"w": 1344, "h": 768}}])
    assert u2 == ""


def test_gorsel_kare_nesne_ve_glb_tekillik_kilidi_ekler(tmp_path, monkeypatch):
    film = tmp_path / "fener"
    (film / "00_brief").mkdir(parents=True)
    (film / "01_bible" / "referans" / "nesne").mkdir(parents=True)
    (film / "03_previz" / "keyframes").mkdir(parents=True)
    (film / "00_brief" / "brief.md").write_text("Yasaklar: insan yok\n", encoding="utf-8")
    glb = film / "01_bible" / "referans" / "nesne" / "lighthouse.glb"
    glb.write_bytes(b"glb")
    ref2d = film / "01_bible" / "referans" / "nesne" / "lighthouse__sahne__s42.png"
    ref2d.write_bytes(b"png")
    rendered = film / "03_previz" / "keyframes" / "_glb" / "sc01_sh01__lighthouse" / "kareler" / "000000.png"
    rendered.parent.mkdir(parents=True)
    rendered.write_bytes(b"png3d")

    (film / "continuity.json").write_text(json.dumps({
        "objects": {
            "lighthouse": {
                "description": "tall stone lighthouse with rotating yellow beam",
                "ref": "01_bible/referans/nesne/lighthouse__sahne__s42.png",
                "glb": "01_bible/referans/nesne/lighthouse.glb",
            },
        },
        "locations": {"sea": {"description": "dark foggy rocky coast"}},
    }), encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({
        "shots": [{
            "id": "sc01_sh01",
            "location": "sea",
            "props": ["lighthouse"],
            "size": "Wide shot",
            "angle": "low angle",
            "start_state": "stone lighthouse beam sweeps across dark stormy waves",
        }],
    }), encoding="utf-8")

    monkeypatch.setattr(gorsel._ortak, "film_yolu", lambda f: film)
    monkeypatch.setattr(_glb_kamera, "glb_acilar_render", lambda g, kams, d, width=1664, height=928: {0: rendered})
    monkeypatch.setattr(gorsel._referans, "tek_gorunum", lambda p: p)
    prompts = []
    monkeypatch.setattr(gorsel, "calistir_motor", lambda islem, prompt, *a, **kw: prompts.append(prompt))

    gorsel.k_kare(argparse.Namespace(film=str(film), shot="sc01_sh01", mod="foto", hangi="baslangic", aday=1, seed=42, dry_run=True))
    assert "Exactly ONE single lighthouse in the entire frame" in prompts[0]
    assert "NEVER duplicate lighthouse or add any second tower, building, or extra copy nearby" in prompts[0]

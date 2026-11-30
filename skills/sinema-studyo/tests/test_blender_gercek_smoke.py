"""Gercek headless Blender dumanli testi (render YOK): `_bpy_*` yolundan .blend uretir, icerigi dogrular.
Yalniz `FF_BLENDER_TESTS=1` ve Blender ikilisi varsa kosar (conftest)."""
from __future__ import annotations

import json
import struct
import subprocess
from pathlib import Path

import pytest

import _blender_sahne_kur as bsk
from test_blender_sahne_kur import _blend_gecerli_mi, _proje_kur


def _minimal_glb(yol: Path) -> None:
    """Tek ucgenli, gecerli en kucuk GLB (glTF 2.0)."""
    pos = struct.pack("<9f", 0, 0, 0, 1, 0, 0, 0, 1, 0)
    gltf = {
        "asset": {"version": "2.0"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": "GlbUcgen"}],
        "meshes": [{"primitives": [{"attributes": {"POSITION": 0}}]}],
        "accessors": [{"bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3",
                       "min": [0, 0, 0], "max": [1, 1, 0]}],
        "bufferViews": [{"buffer": 0, "byteLength": len(pos)}],
        "buffers": [{"byteLength": len(pos)}],
    }
    js = json.dumps(gltf).encode()
    js += b" " * (-len(js) % 4)
    toplam = 12 + 8 + len(js) + 8 + len(pos)
    yol.write_bytes(
        b"glTF" + struct.pack("<II", 2, toplam)
        + struct.pack("<I", len(js)) + b"JSON" + js
        + struct.pack("<I", len(pos)) + b"BIN\x00" + pos
    )


def _blend_nesneleri(blender: str, blend: Path) -> list[str]:
    cikti = subprocess.run(
        [blender, "--background", "--factory-startup", str(blend), "--python-expr",
         "import bpy; print('OBJS=' + '|'.join(o.name for o in bpy.data.objects))"],
        capture_output=True, text=True, timeout=180, check=True,
    ).stdout
    satir = next(s for s in cikti.splitlines() if s.startswith("OBJS="))
    return satir[5:].split("|")


@pytest.mark.blender
def test_gercek_blender_yaratik_glb_iceri_alinir_render_yok(tmp_path):
    blender = bsk.blender_bul()
    film = _proje_kur(
        tmp_path,
        cont={
            "locations": {"rihtim": {"description": "Stone harbor quay"}},
            "characters": {"canavar": {"tur": "yaratik", "description": "sea beast", "glb": "01_bible/canavar.glb"},
                           "kapitan": {"tur": "insan", "description": "captain"}},
        },
        shots=[{"id": "sc01_sh01", "location": "rihtim", "size": "WS", "move": "static",
                "characters": ["canavar", "kapitan"]}],
    )
    _minimal_glb(film / "01_bible" / "canavar.glb")

    res = bsk.plan_sahnesi_kur(film, "sc01_sh01", master_olustur=True, blender=blender)
    blend = film / res["blend_path"]
    assert res["ok"] is True
    assert _blend_gecerli_mi(blend)
    # render cikti uretilmemeli (yalniz .blend kaydedilir)
    assert not list(film.rglob("*.png")) and not list(film.rglob("*.mp4"))

    adlar = _blend_nesneleri(blender, blend)
    assert "GlbUcgen" in adlar, adlar          # yaratik GLB'den geldi
    assert "Char_canavar" not in adlar          # kure yer tutucu degil
    assert any(a.startswith("Char_kapitan") for a in adlar)  # insan silueti

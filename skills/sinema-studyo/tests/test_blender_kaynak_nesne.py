"""Mekan <-> Nesne (kaynak_nesne + bolge) baglantisi: Master Set bagli nesnenin .glb'sini kullanir."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _blender_sahne_kur as bsk  # noqa: E402


def test_master_set_kaynak_nesne_glbsini_cozer(tmp_path):
    film = tmp_path / "f"
    glb = film / "01_bible" / "referans" / "nesne" / "amat_kalyonu.glb"
    glb.parent.mkdir(parents=True, exist_ok=True)
    glb.write_bytes(b"glTF" + b"\x00" * 16)
    (film / "continuity.json").write_text(json.dumps({
        "objects": {
            "amat_kalyonu": {"description": "17th-century Ottoman galleon", "glb": "01_bible/referans/nesne/amat_kalyonu.glb"},
        },
        "locations": {
            "guverte_firtina": {"description": "main deck of galleon", "kaynak_nesne": "amat_kalyonu", "bolge": "guverte"},
        },
    }), encoding="utf-8")

    job = bsk.master_set_spec_kur(film, "guverte_firtina")
    assert job["location_glb"] == str(glb.resolve())
    assert job["location_glb_kaynak"] == "amat_kalyonu"
    assert job["location_glb_bolge"] == "guverte"

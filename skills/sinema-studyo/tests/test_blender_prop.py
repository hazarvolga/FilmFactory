"""Parametrik Blender prop plani (bpy olmadan) ve kopru testleri."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _blender_prop_plan as bp  # noqa: E402
import blender_kopru as bk  # noqa: E402


def test_prop_plani_kum_saati_adli_parcalar_cam_ve_olcu():
    kayit = {
        "description": "17th-century brass-and-glass hourglass, 28 cm tall tabletop hourglass with golden sand",
    }
    p = bp.prop_plani("kum_saati", kayit)
    assert p["tip"] == "kum_saati"
    assert p["birim"] == "m" and p["yukseklik_m"] == 0.28
    assert p["pivot"] == "taban_ortasi"
    adlar = {x["ad"] for x in p["parcalar"]}
    assert {"alt_tabla", "ust_tabla", "cam_hazne", "kum_alt", "kum_ust", "sutun_1", "sutun_4"} <= adlar
    assert p["malzemeler"]["cam"]["transmission"] >= 0.9


def test_prop_plani_surahi_ve_namlu_yonu():
    s = bp.prop_plani("beyaz_surahi", {"description": "30 cm white porcelain pitcher with handle"})
    assert s["tip"] == "surahi" and s["yukseklik_m"] == 0.30
    assert "seramik_beyaz" in s["malzemeler"]
    assert {"govde", "kulp"} <= {x["ad"] for x in s["parcalar"]}

    n = bp.prop_plani("deniz_topu", {"description": "2.4 m cast-bronze naval cannon barrel"})
    assert n["tip"] == "namlu" and n["yukseklik_m"] == 2.40
    assert "+Y" in n["on_yon"]
    assert {"namlu", "kulak_sol", "kulak_sag"} <= {x["ad"] for x in n["parcalar"]}


def test_prop_kur_karti_degistirmez_cikisa_yazar(tmp_path):
    film = tmp_path / "f"
    film.mkdir()
    (film / "continuity.json").write_text(json.dumps({
        "objects": {"kum_saati": {"description": "28 cm brass hourglass"}},
    }), encoding="utf-8")

    def sahte(cmd, job_yol):
        job = json.loads(Path(job_yol).read_text(encoding="utf-8"))
        Path(job["export_yolu"]).parent.mkdir(parents=True, exist_ok=True)
        Path(job["export_yolu"]).write_bytes(b"glTF" + b"\x00" * 32)
        return 0, "PROP_KUR kum_saati parcalar=10 yukseklik_m=0.28 z_min=0.0 mats=3", ""

    res = bk.prop_kur(film, "kum_saati", calistir=sahte, onizleme=False)
    assert res["ok"] is True and res["tip"] == "kum_saati"
    assert res["export_yolu"].endswith("_blender_cikis/kum_saati.glb")
    assert "glb" not in json.loads((film / "continuity.json").read_text(encoding="utf-8"))["objects"]["kum_saati"]

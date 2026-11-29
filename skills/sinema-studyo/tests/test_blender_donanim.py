"""Gemi donanimi (blender donanim): direk bulma ve yelken yerlesimi saf Python/numpy olarak olculur; gercek Blender kosusu da var.
Neden: Hunyuan3D kalyonunun govdesi iyi ama yelkenleri/serenleri yok denecek kadar az (amat-v2, 29.11.2026)."""
import json
import struct
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _blender_donanim_plan as plan  # noqa: E402
import blender_kopru as bko  # noqa: E402


def _gemi_noktalari():
    """Sentetik gemi: uzunluk Y, yukseklik Z; govde z<-0.2, uc ince direk (y -0.5, 0.0, 0.45)."""
    rng = np.random.default_rng(0)
    govde = np.c_[rng.uniform(-0.3, 0.3, 4000), rng.uniform(-0.95, 0.95, 4000), rng.uniform(-0.6, -0.25, 4000)]
    direkler = []
    for y, tepe in ((-0.5, 0.45), (0.0, 0.6), (0.45, 0.3)):
        z = np.linspace(-0.25, tepe, 120)
        direkler.append(np.c_[np.full_like(z, 0.005), np.full_like(z, y), z])
    seren = np.c_[np.linspace(-0.3, 0.3, 80), np.full(80, 0.0), np.full(80, 0.2)]           # ana direkte bir seren
    return np.vstack([govde, *direkler, seren]).astype(np.float32)


def test_direk_bul_uc_direki_yerinden_ve_boyundan_bulur():
    d = plan.direk_bul(_gemi_noktalari(), 3)
    assert np.allclose([x["y"] for x in d], [-0.5, 0.0, 0.45], atol=0.03)
    assert np.allclose([x["tepe_z"] for x in d], [0.45, 0.6, 0.3], atol=0.03)
    assert all(x["taban_z"] < -0.2 for x in d)


def test_direk_bul_eksik_direkte_hata_vermez_bulunani_doner():
    az = _gemi_noktalari()[:4000 + 120]                # yalniz ilk direk var
    assert len(plan.direk_bul(az, 3)) == 1


def test_kesim_yuksekligi_govdenin_ustunde_direk_diplerinin_altindadir():
    nk = _gemi_noktalari()
    z = plan.kesim_yuksekligi(nk)
    assert -0.25 < z < 0.0


def test_yelken_plani_her_direke_kat_ve_serenleri_yerlestirir():
    d = plan.direk_bul(_gemi_noktalari(), 3)
    p = plan.donanim_plani(d, {"seren_sayisi": 2}, genislik=0.7, guverte_z=-0.3)
    assert [len(m["yelkenler"]) for m in p["direkler"]] == [2, 3, 2]            # en uzun (orta) direkte bir kat fazla
    for m in p["direkler"]:
        ust = [y["z_ust"] for y in m["yelkenler"]]
        assert ust == sorted(ust, reverse=True)                                    # asagidan yukari ayni sirada, ust uste binmez
        for y in m["yelkenler"]:
            assert 0 < y["genislik"] <= 0.7 and y["z_alt"] < y["z_ust"] <= m["tepe_z"] and y["z_alt"] > -0.3
            assert 0 < y["kabarma"] < 0.15
        for alt, ust_ in zip(m["yelkenler"][1:], m["yelkenler"][:-1]):
            assert alt["z_ust"] <= ust_["z_alt"] + 1e-6                            # kat kati ust uste bindirmez


def test_yelken_plani_baslik_yelkenleri_ve_kic_yelkeni_icerir():
    d = plan.direk_bul(_gemi_noktalari(), 3)
    p = plan.donanim_plani(d, {}, genislik=0.7, guverte_z=-0.3)
    assert len(p["bas_yelkenleri"]) == 2 and p["kic_yelkeni"]["direk"] == 2
    assert p["civadra"]["uzunluk"] > 0


def test_pruva_yonu_kic_kasarasinin_buyuk_kutlesinden_bulunur():
    """Kic kasarasi alt-orta bantta cok koseli buyuk bir kutle: o uc kic, ters uc pruvadir (kalyonda +Y kic, pruva -Y)."""
    nk = _gemi_noktalari()
    rng = np.random.default_rng(1)
    kic = np.c_[rng.choice([-0.3, 0.3], 3000), rng.uniform(0.7, 0.95, 3000), rng.uniform(-0.45, -0.1, 3000)].astype(np.float32)
    assert plan.pruva_yonu(np.vstack([nk, kic])) == -1
    ayna = np.vstack([nk, kic]) * np.array([1, -1, 1], dtype=np.float32)
    assert plan.pruva_yonu(ayna) == 1


def test_pruva_arka_yondeyse_kic_yelkeni_ilk_direge_baglanir():
    d = plan.direk_bul(_gemi_noktalari(), 3)
    assert plan.donanim_plani(d, {}, 0.7, -0.3, pruva=1)["kic_yelkeni"]["direk"] == 0


def _levhali_gemi(levha=True):
    """Dar govde (x +-0.2) + (istege bagli) en alta ince, genis zemin tablasi (x +-0.37): Hunyuan3D'nin biraktigi levha."""
    rng = np.random.default_rng(2)
    govde = np.c_[rng.uniform(-0.2, 0.2, 6000), rng.uniform(-0.9, 0.9, 6000), rng.uniform(-0.55, -0.2, 6000)]
    parcalar = [govde]
    if levha:
        parcalar.append(np.c_[rng.uniform(-0.37, 0.37, 5000), rng.uniform(-0.62, 0.88, 5000), rng.uniform(-0.62, -0.58, 5000)])
    return np.vstack(parcalar).astype(np.float32)


def test_zemin_levhasi_gemiden_genis_ince_alt_katman_olarak_bulunur():
    z = plan.zemin_levha(_levhali_gemi())
    assert z is not None and -0.62 < z <= -0.55


def test_levhasiz_govdenin_alti_silinmez():
    assert plan.zemin_levha(_levhali_gemi(levha=False)) is None


def test_guverte_genisligi_levhayi_saymaz():
    nk = _levhali_gemi()
    assert 0.35 < plan.guverte_genisligi(nk, -0.2, plan.zemin_levha(nk)) < 0.45


def test_yelken_plani_deterministiktir():
    d = plan.direk_bul(_gemi_noktalari(), 3)
    assert plan.donanim_plani(d, {"seren_sayisi": 2}, 0.7, -0.3) == plan.donanim_plani(d, {"seren_sayisi": 2}, 0.7, -0.3)


def _glb_dugum_adlari(yol):
    veri = Path(yol).read_bytes()
    uzunluk, tur = struct.unpack("<II", veri[12:20])
    assert tur == 0x4E4F534A                                                       # JSON parcasi
    return [n.get("name", "") for n in json.loads(veri[20:20 + uzunluk])["nodes"]]


@pytest.mark.skipif(bko.blender_bul()[0] is None, reason="Blender kurulu degil")
def test_gercek_blender_donanimi_kurar_ve_adli_parcalar_cikarir(tmp_path):
    """Gercek Blender 5.x: sentetik gemi GLB'si -> donanim -> disa aktarilan GLB'de govde, direkler, serenler, yelkenler ayri parca."""
    film = tmp_path / "film"
    (film / "01_bible" / "referans" / "nesne").mkdir(parents=True)
    kaynak = film / "01_bible" / "referans" / "nesne" / "gemi.glb"
    kod = ("import bpy;bpy.ops.wm.read_factory_settings(use_empty=True)\n"
           "bpy.ops.mesh.primitive_cube_add(size=1);o=bpy.context.active_object;o.scale=(0.6,1.9,0.35);o.location=(0,0,-0.45)\n"
           "for y,h in ((-0.5,1.0),(0.0,1.2),(0.45,0.7)):\n"
           "    bpy.ops.mesh.primitive_cylinder_add(radius=0.01,depth=h,location=(0,y,-0.27+h/2))\n"
           "    bpy.ops.object.mode_set(mode='EDIT');bpy.ops.mesh.select_all(action='SELECT');bpy.ops.mesh.subdivide(number_cuts=40)\n"
           "    bpy.ops.object.mode_set(mode='OBJECT')\n"
           f"bpy.ops.object.select_all(action='SELECT');bpy.ops.object.join();bpy.ops.export_scene.gltf(filepath=r'{kaynak}')")
    subprocess.run([bko.blender_bul()[0], "-b", "--factory-startup", "--python-expr", kod], check=True, capture_output=True)
    (film / "continuity.json").write_text(json.dumps({"objects": {"gemi": {
        "description": "galleon", "glb": "01_bible/referans/nesne/gemi.glb", "iskelet_param": {"direk_sayisi": 3, "seren_sayisi": 2}}},
        "characters": {}, "locations": {}}), encoding="utf-8")
    sonuc = bko.donanim(film, "nesne", "gemi")
    adlar = _glb_dugum_adlari(film / sonuc["export_yolu"])
    assert sum(a.startswith("yelken_") for a in adlar) >= 6 and sum(a.startswith("seren_") for a in adlar) >= 6
    assert sum(a.startswith("direk_") for a in adlar) == 3 and "govde" in adlar
    assert (film / sonuc["onizleme"][0]).is_file()
    assert (film / "01_bible" / "referans" / "nesne" / "gemi.glb").read_bytes() == kaynak.read_bytes()      # kartin glb'si degismez

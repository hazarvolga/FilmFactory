"""Blender icinde calisir (`Blender -b --python _blender_donanim.py -- job.json`): bir geminin govdesini korur, guverte ustu donanimi
(direk, seren, siskin yelken, civadra, bas yelkenleri, kic yelkeni, ip) prosedurel olarak yeniden kurar ve GLB + onizleme verir.

Plan `_blender_donanim_plan.py`'den gelir (saf, testli). Deterministiktir (rastgelelik yok). Malzemeler duz PBR (glTF'e aktarilir)."""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _blender_donanim_plan as plan  # noqa: E402

RENKLER = {"ahsap": (0.05, 0.032, 0.02), "direk": (0.05, 0.034, 0.022), "kumas": (0.025, 0.025, 0.03), "ip": (0.07, 0.055, 0.04)}
ROUGH = {"ahsap": 0.75, "direk": 0.7, "kumas": 0.92, "ip": 0.9}


def _malzeme(ad):
    m = bpy.data.materials.get(f"m_{ad}") or bpy.data.materials.new(f"m_{ad}")
    m.diffuse_color = (*RENKLER[ad], 1.0)
    try:
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*RENKLER[ad], 1.0)
        b.inputs["Roughness"].default_value = ROUGH[ad]
    except (AttributeError, KeyError):
        pass
    return m


def _nesne(ad, bm, malzeme, duz=True):
    me = bpy.data.meshes.new(ad)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = duz
    me.materials.append(_malzeme(malzeme))
    o = bpy.data.objects.new(ad, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def _silindir(ad, p0, p1, r, malzeme, kesit=10):
    a, b = Vector(p0), Vector(p1)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=kesit, radius1=r, radius2=r, depth=(b - a).length)
    o = _nesne(ad, bm, malzeme)
    o.location = (a + b) / 2
    o.rotation_euler = (b - a).to_track_quat("Z", "Y").to_euler()
    return o


def _yelken(ad, orta_y, kat, pruva, kalinlik=0.004):
    """Kare yelken: uste serene bagli, taban hafif kavisli, pruvaya dogru siskin. Cift yuz (kalinlik)."""
    nx, ny = 16, 20
    w, z_alt, z_ust = kat["genislik"], kat["z_alt"], kat["z_ust"]
    h = z_ust - z_alt
    bm = bmesh.new()
    sut = []
    for j in range(ny + 1):
        v = j / ny
        satir = []
        for i in range(nx + 1):
            u = 2 * i / nx - 1
            x = u * w / 2 * (1 - 0.1 * v)
            z = z_alt + v * h + 0.05 * h * (1 - u * u) * (1 - v) ** 2          # tabani ortada hafif yukari kavisli
            kabar = kat["kabarma"] * (1 - u * u) ** 0.9 * math.sin(math.pi * v ** 0.85) * (1 - 0.3 * v)
            satir.append(bm.verts.new((x, orta_y + pruva * kabar, z)))
        sut.append(satir)
    for j in range(ny):
        for i in range(nx):
            bm.faces.new((sut[j][i], sut[j][i + 1], sut[j + 1][i + 1], sut[j + 1][i]) if pruva < 0 else
                         (sut[j][i + 1], sut[j][i], sut[j + 1][i], sut[j + 1][i + 1]))
    bmesh.ops.solidify(bm, geom=list(bm.faces), thickness=kalinlik)
    return _nesne(ad, bm, "kumas")


def _ucgen_yelken(ad, uclar, x_kabarma, kalinlik=0.004, n=12):
    """YZ duzleminde ucgen yelken (civadra yelkenleri, kic yelkeni); orta noktaya dogru X'te siskin."""
    A, B, C = (Vector((0, y, z)) for y, z in uclar)
    bm = bmesh.new()
    nok = {}
    for i in range(n + 1):
        for j in range(n + 1 - i):
            s, t = i / n, j / n
            p = A * (1 - s - t) + B * s + C * t
            p.x = x_kabarma * 27 * s * t * (1 - s - t)
            nok[(i, j)] = bm.verts.new(p)
    for i in range(n):
        for j in range(n - i):
            bm.faces.new((nok[(i, j)], nok[(i + 1, j)], nok[(i, j + 1)]))
            if i + j <= n - 2:
                bm.faces.new((nok[(i + 1, j)], nok[(i + 1, j + 1)], nok[(i, j + 1)]))
    bmesh.ops.solidify(bm, geom=list(bm.faces), thickness=kalinlik)
    return _nesne(ad, bm, "kumas")


def _govde_hazirla(job):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=job["glb"])
    meshler = [o for o in bpy.data.objects if o.type == "MESH"]
    bpy.ops.object.select_all(action="DESELECT")
    for o in meshler:
        o.select_set(True)
    bpy.context.view_layer.objects.active = meshler[0]
    if len(meshler) > 1:
        bpy.ops.object.join()
    govde = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    me = govde.data
    v = np.empty(len(me.vertices) * 3, dtype=np.float32)
    me.vertices.foreach_get("co", v)
    return govde, v.reshape(-1, 3)


def _govdeyi_kes(govde, kesim, zemin):
    bm = bmesh.new()
    bm.from_mesh(govde.data)
    sil = [vt for vt in bm.verts if vt.co.z > kesim or vt.co.z < zemin]
    bmesh.ops.delete(bm, geom=sil, context="VERTS")
    bm.to_mesh(govde.data)
    bm.free()
    govde.data.materials.clear()
    govde.data.materials.append(_malzeme("ahsap"))
    for p in govde.data.polygons:
        p.use_smooth = True
    govde.name = "govde"


def _donanimi_kur(p, guverte_z, beam):
    pr = p["pruva"]
    sayim = {"yelken": 0, "seren": 0}
    for mi, m in enumerate(p["direkler"], 1):
        _silindir(f"direk_{mi}", (m["x"], m["y"], guverte_z), (m["x"], m["y"], m["tepe_z"]), 0.014, "direk")
        for ki, kat in enumerate(m["yelkenler"], 1):
            _yelken(f"yelken_{mi}_{ki}", m["y"] + pr * 0.012, kat, pr)
            _silindir(f"seren_{mi}_{ki}", (-kat["seren_genislik"] / 2, m["y"], kat["seren_z"]),
                      (kat["seren_genislik"] / 2, m["y"], kat["seren_z"]), 0.008, "direk")
            sayim["yelken"] += 1
            sayim["seren"] += 1
        h = m["tepe_z"] - guverte_z
        for k, f in enumerate((0.35, 0.5, 0.65), 1):                           # her yandan uc halat (shroud)
            for yan in (-1, 1):
                _silindir(f"ip_{mi}_{k}_{'s' if yan < 0 else 'o'}", (0, m["y"], guverte_z + f * h),
                          (yan * beam * 0.46, m["y"] + (k - 2) * 0.06, guverte_z + 0.01), 0.0025, "ip", 6)
    c = p["civadra"]
    _silindir("civadra", (0, c["y0"], c["z0"]), (0, c["y1"], c["z1"]), 0.012, "direk")
    for bi, b in enumerate(p["bas_yelkenleri"], 1):
        _ucgen_yelken(f"yelken_bas_{bi}", b["uclar"], b["kabarma"])
        sayim["yelken"] += 1
    k = p["kic_yelkeni"]
    _ucgen_yelken("yelken_kic", k["uclar"], k["kabarma"])
    sayim["yelken"] += 1
    ds = p["direkler"]
    for a, b in zip(ds[:-1], ds[1:]):                                          # direk uclari arasi stay
        _silindir(f"ip_stay_{a['y']:.2f}", (0, a["y"], a["tepe_z"] * 0.98), (0, b["y"], b["tepe_z"] * 0.98), 0.0025, "ip", 6)
    return sayim


def _eevee_motoru(scene):
    """Blender 4.2-4.x'te BLENDER_EEVEE_NEXT, 3.x ve 5.x'te BLENDER_EEVEE dinamik secilir."""
    try:
        secenekler = {it.identifier for it in scene.render.bl_rna.properties["engine"].enum_items}
        if "BLENDER_EEVEE_NEXT" in secenekler:
            return "BLENDER_EEVEE_NEXT"
        if "BLENDER_EEVEE" in secenekler:
            return "BLENDER_EEVEE"
    except (AttributeError, KeyError, TypeError):
        pass
    return "BLENDER_EEVEE"


def _onizleme(dizin, v):
    sc = bpy.context.scene
    sc.render.engine = _eevee_motoru(sc)
    sc.render.resolution_x, sc.render.resolution_y = 1200, 700
    sc.view_settings.view_transform = "Standard"
    gun = bpy.data.lights.new("gun", "SUN")
    gun.energy = 4.0
    gno = bpy.data.objects.new("gun", gun)
    gno.rotation_euler = (math.radians(55), 0, math.radians(30))
    sc.collection.objects.link(gno)
    dunya = bpy.data.worlds.new("dunya")
    dunya.use_nodes = True
    dunya.node_tree.nodes["Background"].inputs[0].default_value = (0.55, 0.6, 0.68, 1.0)
    sc.world = dunya
    cam = bpy.data.objects.new("kamera", bpy.data.cameras.new("kamera"))
    sc.collection.objects.link(cam)
    sc.camera = cam
    merkez = Vector((0, float(v[:, 1].mean()), float(v[:, 2].mean())))
    uzak = float(np.linalg.norm(v.max(0) - v.min(0))) * 1.25
    Path(dizin).mkdir(parents=True, exist_ok=True)
    yollar = []
    for ad, az, el in (("yan", 90, 6), ("uc_ceyrek", 35, 16), ("onden", 0, 8)):
        a, e = math.radians(az), math.radians(el)
        cam.location = merkez + Vector((math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), math.sin(e))) * uzak
        cam.rotation_euler = (merkez - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = str(Path(dizin) / f"{ad}.png")
        bpy.ops.render.render(write_still=True)
        yollar.append(sc.render.filepath)
    return yollar


def main():
    job = json.loads(Path(sys.argv[sys.argv.index("--") + 1]).read_text(encoding="utf-8"))
    govde, v = _govde_hazirla(job)
    kesim = plan.kesim_yuksekligi(v)
    pruva = job.get("pruva") or plan.pruva_yonu(v)
    param = job.get("param") or {}
    direkler = plan.direk_bul(v, int(param.get("direk_sayisi") or 3))
    if not direkler:
        raise SystemExit("HATA: meshte direk bulunamadi")
    levha = plan.zemin_levha(v)
    zemin = levha if levha is not None else float(v[:, 2].min()) - 1.0          # levha yoksa altini silme
    beam = plan.guverte_genisligi(v, kesim, levha)
    alt = v[(v[:, 2] < kesim) & (v[:, 2] > zemin)]
    y_on = float(np.quantile(alt[:, 1], 0.005) if pruva < 0 else np.quantile(alt[:, 1], 0.995))
    guverte_z = kesim - 0.10
    _govdeyi_kes(govde, kesim, zemin)
    p = plan.donanim_plani(direkler, param, genislik=beam * 1.6, guverte_z=guverte_z, pruva=pruva, y_on=y_on)
    sayim = _donanimi_kur(p, guverte_z, beam)
    print(f"DONANIM direk={len(direkler)} pruva={pruva} yelken={sayim['yelken']} seren={sayim['seren']} kesim={kesim:.3f} "
          f"levha={'var' if levha is not None else 'yok'} genislik={beam:.2f}")
    cikis = Path(job["export_yolu"])
    cikis.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=str(cikis), export_format="GLB")
    print(f"GLB DISA AKTARILDI: {cikis}")
    for y in _onizleme(job["onizleme_dizin"], v):
        print(f"ONIZLEME {y}")


if __name__ == "__main__":
    main()

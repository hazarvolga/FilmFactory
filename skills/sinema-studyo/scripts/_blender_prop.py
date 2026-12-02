"""Blender icinde calisan parametrik donel simetrik prop kurucu (`bpy`).

Kullanim (blender_kopru.prop_kur tarafindan cagrilir):
  Blender --background --factory-startup --python-exit-code 1 --python _blender_prop.py -- job.json
"""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Vector


def _temiz_sahne():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = "METRIC"
    bpy.context.scene.unit_settings.scale_length = 1.0


def _pbr_malzeme(ad, cfg):
    mat = bpy.data.materials.new(name=ad)
    mat.use_nodes = True
    bsdf = next((n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
    if bsdf:
        bsdf.inputs["Base Color"].default_value = tuple(cfg.get("base_color", [0.7, 0.7, 0.7, 1.0]))
        bsdf.inputs["Metallic"].default_value = float(cfg.get("metallic", 0.0))
        bsdf.inputs["Roughness"].default_value = float(cfg.get("roughness", 0.4))
        if "IOR" in bsdf.inputs:
            bsdf.inputs["IOR"].default_value = float(cfg.get("ior", 1.45))
        tr = float(cfg.get("transmission", 0.0))
        if tr > 0.0:
            if "Transmission Weight" in bsdf.inputs:
                bsdf.inputs["Transmission Weight"].default_value = tr
            elif "Transmission" in bsdf.inputs:
                bsdf.inputs["Transmission"].default_value = tr
            if "Alpha" in bsdf.inputs:
                bsdf.inputs["Alpha"].default_value = 0.35
    return mat


def _lathe_olustur(parca, eksen="Z"):
    profil = parca["profil"]
    seg = int(parca.get("segment", 48))
    bm = bmesh.new()
    verts = []
    for r, h in profil:
        if eksen == "Y":
            verts.append(bm.verts.new((float(r), float(h), 0.0)))
        elif eksen == "X":
            verts.append(bm.verts.new((float(h), float(r), 0.0)))
        else:
            verts.append(bm.verts.new((float(r), 0.0, float(h))))
    edges = [bm.edges.new((verts[i], verts[i + 1])) for i in range(len(verts) - 1)]
    axis_vec = Vector((0.0, 1.0, 0.0)) if eksen == "Y" else (Vector((1.0, 0.0, 0.0)) if eksen == "X" else Vector((0.0, 0.0, 1.0)))
    bmesh.ops.spin(bm, geom=verts + edges, cent=Vector((0.0, 0.0, 0.0)), axis=axis_vec, angle=2.0 * math.pi, steps=seg, use_merge=True)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    mesh = bpy.data.meshes.new(parca["ad"])
    bm.to_mesh(mesh)
    bm.free()
    for poly in mesh.polygons:
        poly.use_smooth = True
    obj = bpy.data.objects.new(parca["ad"], mesh)
    konum = parca.get("konum")
    if konum:
        obj.location = tuple(float(v) for v in konum)
    bpy.context.collection.objects.link(obj)
    return obj


def _tube_olustur(parca):
    noktalar = parca["noktalar"]
    yaricap = float(parca.get("yaricap", 0.01))
    cd = bpy.data.curves.new(parca["ad"] + "_curve", type="CURVE")
    cd.dimensions = "3D"
    cd.bevel_depth = yaricap
    cd.bevel_resolution = 8
    cd.use_fill_caps = True
    sp = cd.splines.new("NURBS")
    sp.points.add(len(noktalar) - 1)
    for i, pt in enumerate(noktalar):
        sp.points[i].co = (float(pt[0]), float(pt[1]), float(pt[2]), 1.0)
    sp.use_endpoint_u = True
    sp.order_u = min(4, len(noktalar))
    c_obj = bpy.data.objects.new(parca["ad"], cd)
    bpy.context.collection.objects.link(c_obj)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    eval_obj = c_obj.evaluated_get(dg)
    mesh = bpy.data.meshes.new_from_object(eval_obj)
    mesh.name = parca["ad"]
    for poly in mesh.polygons:
        poly.use_smooth = True
    bpy.data.objects.remove(c_obj, do_unlink=True)
    bpy.data.curves.remove(cd, do_unlink=True)
    obj = bpy.data.objects.new(parca["ad"], mesh)
    bpy.context.collection.objects.link(obj)
    return obj


def _tabana_oturt(objeler):
    """Tum parcalari taban ortasi (X=0, Y=0, z_min=0) olacak sekilde hizalar."""
    xs, ys, zs = [], [], []
    bpy.context.view_layer.update()
    for obj in objeler:
        for köse in obj.bound_box:
            w = obj.matrix_world @ Vector(köse)
            xs.append(w.x)
            ys.append(w.y)
            zs.append(w.z)
    if not zs:
        return 0.0, 0.0
    cx = 0.5 * (min(xs) + max(xs))
    cy = 0.5 * (min(ys) + max(ys))
    zmin = min(zs)
    for obj in objeler:
        obj.location.x -= cx
        obj.location.y -= cy
        obj.location.z -= zmin
    bpy.context.view_layer.update()
    return round(max(zs) - zmin, 4), 0.0


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if not argv:
        raise SystemExit("job.json yolu gerekli")
    job = json.loads(Path(argv[0]).read_text(encoding="utf-8"))
    plan = job["plan"]
    export_yolu = Path(job["export_yolu"])
    export_yolu.parent.mkdir(parents=True, exist_ok=True)

    _temiz_sahne()
    matlar = {ad: _pbr_malzeme(ad, cfg) for ad, cfg in (plan.get("malzemeler") or {}).items()}
    objeler = []
    for p in plan.get("parcalar") or []:
        tur = p.get("tur")
        if tur == "lathe":
            obj = _lathe_olustur(p, "Z")
        elif tur == "lathe_y":
            obj = _lathe_olustur(p, "Y")
        elif tur == "lathe_x":
            obj = _lathe_olustur(p, "X")
        elif tur == "tube":
            obj = _tube_olustur(p)
        else:
            continue
        m = matlar.get(p.get("malzeme"))
        if m:
            obj.data.materials.append(m)
        objeler.append(obj)

    boy_m, z_min = _tabana_oturt(objeler)
    bpy.ops.export_scene.gltf(
        filepath=str(export_yolu),
        export_format="GLB",
        export_materials="EXPORT",
        export_apply=True,
    )
    print(f"PROP_KUR {plan['tip']} parcalar={len(objeler)} yukseklik_m={boy_m} z_min={z_min} mats={len(matlar)}")


if __name__ == "__main__":
    main()

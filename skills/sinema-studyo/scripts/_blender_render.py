"""Blender icinde calisir (`Blender -b --python _blender_render.py -- shot_job.json`): sahneyi job.json'dan kurar ve kareleri cizer.

Faz 1: .blend verilmezse bos sahne + sureklilikteki GLB'ler (yoksa yer tutucu kup), tek anahtar isik, koyu notr dunya.
Renk: Standard gorunum, look yok, 16 bit PNG (LOOK=0 temiz master; renk DaVinci'de verilir). Kamera `kamera` blogundan,
kare kare konumlandirilir (animasyon sistemi yok, deterministik). Hata olursa cikis kodu 1.
"""
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector


def _job():
    return json.loads(Path(sys.argv[sys.argv.index("--") + 1]).read_text(encoding="utf-8"))


def _sahne_hazirla(job):
    if job.get("scene_path"):
        bpy.ops.wm.open_mainfile(filepath=job["scene_path"])
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)
    return bpy.context.scene


def _glb_ice_aktar(glbs):
    """GLB'leri yan yana dizer; yoksa yer tutucu kup. Dondurur: (merkez, boyut)."""
    nesneler = []
    for i, yol in enumerate(glbs):
        onceki = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=yol)
        yeni = [o for o in bpy.data.objects if o not in onceki]
        for o in yeni:
            if o.parent is None:
                o.location.x += i * 6.0
        nesneler += yeni
    if not nesneler:
        bpy.ops.mesh.primitive_cube_add(size=2.0, location=(0, 0, 1.0))
        nesneler = [bpy.context.active_object]
    noktalar = [o.matrix_world @ Vector(c) for o in nesneler if o.type == "MESH" for c in o.bound_box]
    if not noktalar:
        return Vector((0, 0, 1)), 2.0
    alt = Vector((min(p.x for p in noktalar), min(p.y for p in noktalar), min(p.z for p in noktalar)))
    ust = Vector((max(p.x for p in noktalar), max(p.y for p in noktalar), max(p.z for p in noktalar)))
    return (alt + ust) / 2.0, max((ust - alt).length, 0.5)


def _isik_ve_dunya(scene):
    gunes = bpy.data.lights.new("anahtar", "SUN")
    gunes.energy = 3.0
    nesne = bpy.data.objects.new("anahtar", gunes)
    nesne.rotation_euler = (math.radians(50), 0, math.radians(35))
    scene.collection.objects.link(nesne)
    dunya = bpy.data.worlds.new("dunya")
    dunya.color = (0.02, 0.025, 0.03)
    try:                                      # Blender 5.x: dunya rengi Background dugumunden okunur
        dunya.use_nodes = True
        dunya.node_tree.nodes["Background"].inputs[0].default_value = (0.02, 0.025, 0.03, 1.0)
    except (AttributeError, KeyError):
        print("UYARI: dunya rengi dugumden ayarlanamadi")
    scene.world = dunya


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


def _motor_ayarla(scene, job):
    istenen = job["engine"]
    scene.render.engine = _eevee_motoru(scene) if istenen in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT") else istenen
    scene.render.resolution_x, scene.render.resolution_y = int(job["width"]), int(job["height"])
    scene.render.resolution_percentage = 100
    scene.render.fps = int(job["fps"])
    scene.view_settings.view_transform = job["view_transform"]
    scene.view_settings.look = job["look"]
    ayar = scene.render.image_settings
    ayar.file_format, ayar.color_depth, ayar.color_mode = "PNG", "16", "RGB"
    ornek = int(job.get("samples") or 64)
    if job["engine"] == "CYCLES":
        scene.cycles.samples = ornek
        scene.cycles.use_adaptive_sampling = True
        scene.cycles.adaptive_threshold = 0.02
        scene.cycles.use_denoising = True
        try:
            scene.cycles.denoiser = "OPENIMAGEDENOISE"
            scene.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
        except Exception:  # noqa: BLE001
            pass
        scene.cycles.max_bounces = 6
        scene.cycles.diffuse_bounces = 3
        scene.cycles.glossy_bounces = 3
        scene.render.use_persistent_data = True
        try:
            tercih = bpy.context.preferences.addons["cycles"].preferences
            tercih.compute_device_type = "METAL"
            tercih.get_devices()
            metal_var = any(d.type == "METAL" for d in tercih.devices)
            for d in tercih.devices:
                d.use = (d.type == "METAL") if metal_var else True
            scene.cycles.device = "GPU"
        except Exception as exc:  # noqa: BLE001  GPU yoksa CPU ile devam
            print(f"UYARI: Cycles GPU acilamadi ({exc}); CPU kullanilacak")
    else:
        try:
            scene.eevee.taa_render_samples = ornek
        except AttributeError:
            print("UYARI: eevee ornek sayisi ayarlanamadi (API farki)")


def _kamera_yerlestir(kamera, merkez, boyut, plan, i):
    t = 0.0 if plan["frame_count"] <= 1 else i / (plan["frame_count"] - 1)
    mesafe = (plan["baslangic_mesafe"] + (plan["bitis_mesafe"] - plan["baslangic_mesafe"]) * t) * boyut / 4.0
    az = math.radians(-20.0 + plan["yorunge_derece"] * t)
    el = math.radians(plan["yukselme_derece"])
    kamera.location = merkez + Vector((math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el))) * mesafe
    yon = merkez - kamera.location
    kamera.rotation_euler = yon.to_track_quat("-Z", "Y").to_euler()


def main():
    job = _job()
    scene = _sahne_hazirla(job)
    has_blend = bool(job.get("scene_path"))
    _motor_ayarla(scene, job)
    kare_dizin = Path(job["frames_dir"])
    kare_dizin.mkdir(parents=True, exist_ok=True)
    frame_count = int(job["frame_count"])

    if has_blend and scene.camera is not None:
        f0 = int(scene.frame_start)
        f1 = int(scene.frame_end)
        if frame_count <= 1 or f1 <= f0:
            frames = [f0]
        elif frame_count == 2:
            frames = [f0, f1]
        else:
            frames = [round(f0 + (f1 - f0) * i / (frame_count - 1)) for i in range(frame_count)]
        for idx, frame_no in enumerate(frames):
            scene.frame_set(frame_no)
            scene.render.filepath = str(kare_dizin / f"frame_{idx + 1:05d}.png")
            bpy.ops.render.render(write_still=True)
            if idx == len(frames) - 1 and job.get("closing_context") and scene.camera.data.type == "PERSP":
                camera = scene.camera.data
                # Twice the field width at the same optical centre. Its middle half is the shot.
                camera.lens /= 2
                camera.shift_x /= 2
                camera.shift_y /= 2
                scene.render.filepath = str(kare_dizin / "closing_context.png")
                bpy.ops.render.render(write_still=True)
            print(f"KARE {idx + 1}/{len(frames)} (f={frame_no}) -> {scene.render.filepath}")
        return

    merkez, boyut = _glb_ice_aktar(job.get("glbs") or [])
    _isik_ve_dunya(scene)
    kamera = bpy.data.objects.new("kamera", bpy.data.cameras.new("kamera"))
    scene.collection.objects.link(kamera)
    scene.camera = kamera
    plan = job["kamera"]
    for i in range(frame_count):
        _kamera_yerlestir(kamera, merkez, boyut, plan, i)
        scene.render.filepath = str(kare_dizin / f"frame_{i + 1:05d}.png")
        bpy.ops.render.render(write_still=True)
        print(f"KARE {i + 1}/{frame_count} -> {scene.render.filepath}")


if __name__ == "__main__":
    main()

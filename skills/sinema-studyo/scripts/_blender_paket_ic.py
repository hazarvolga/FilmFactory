"""Blender ici paket dagiticisi (headless): `blender --background --factory-startup [girdi.blend] --python-exit-code 1
--python _blender_paket_ic.py -- <job.json>`.

Sira: job oku -> surum denetimi -> (glb ise ice aktar) -> LOOK=0 hazirligi -> her adim: izin listesi yeniden denetimi,
betik sabit import tablosundan, run(**kw), LOOK=0 son denetimi -> (turntable) kare render -> yalniz yeni yola kayit
(save_as_mainfile copy=True) -> tek satir `@@JSON@@{...}`. Hata: {"ok": false, "error": ...}, cikis 1.
Upstream CLI ve `--save` hic kullanilmaz; vendor klasoru sabittir (job'daki baska bir klasor reddedilir).
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _blender_paket_kurallar as kur  # noqa: E402
import bpy  # noqa: E402

ISARET = "@@JSON@@"
JOB_SURUM = 1
VENDOR_DIR = (Path(__file__).resolve().parent.parent / "vendor" / "blender-skills").resolve()
MOTORLAR = {"workbench": "BLENDER_WORKBENCH", "eevee": "BLENDER_EEVEE"}


class PaketHatasi(RuntimeError):
    """Dagiticinin kendi denetim hatasi (metin aynen raporlanir)."""


def _emit(veri):
    print(ISARET + json.dumps(veri, ensure_ascii=False, separators=(",", ":"), default=str), flush=True)


def _job_yolu():
    arg = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if len(arg) != 1:
        raise PaketHatasi("Dagitici tek arguman bekler: job.json yolu.")
    return Path(arg[0])


def _yukle(betik):
    """Sabit import tablosu: ad izin listesinden gelir, yol ya da dinamik yukleme yok."""
    if betik not in kur.IZINLI:
        raise PaketHatasi(f"Betik izin listesinde yok: {betik!r}")
    if betik == "qa_check":
        import qa_check as modul
    elif betik == "review_shots":
        import review_shots as modul
    elif betik == "scene_audit":
        import scene_audit as modul
    elif betik == "scene_mood":
        import scene_mood as modul
    elif betik == "precipitation":
        import precipitation as modul
    elif betik == "surface_weather":
        import surface_weather as modul
    elif betik == "lightning":
        import lightning as modul
    else:
        import turntable as modul
    return modul


def _look0_hazirla(sc):
    vs = sc.view_settings
    vs.view_transform = "Standard"
    vs.look = "None"
    vs.exposure = 0.0
    vs.gamma = 1.0
    return bool(sc.render.use_compositing)


def _adlar(sc):
    adlar = [ng.name for ng in bpy.data.node_groups]
    grup = sc.compositing_node_group if hasattr(sc, "compositing_node_group") else None
    if grup is not None:
        adlar += [n.name for n in grup.nodes]
    return adlar


def _durum(sc, compositing_onceki):
    vs = sc.view_settings
    return {"view_transform": vs.view_transform, "look": vs.look, "exposure": float(vs.exposure),
            "gamma": float(vs.gamma), "use_compositing": bool(sc.render.use_compositing),
            "use_compositing_onceki": compositing_onceki, "adlar": _adlar(sc)}


def _render(sc, render):
    r = sc.render
    motor = render.get("motor")
    if motor not in MOTORLAR:
        raise PaketHatasi(f"Gecersiz render motoru: {motor!r}")
    if sc.camera is None:
        raise PaketHatasi("Render icin sahne kamerasi yok.")
    r.engine = MOTORLAR[motor]
    r.resolution_x, r.resolution_y = (int(v) for v in render["boyut"])
    r.resolution_percentage = 100
    r.film_transparent = False
    r.image_settings.file_format = "PNG"
    klasor = Path(render["klasor"])
    klasor.mkdir(parents=True, exist_ok=True)
    yollar = []
    for kare, ad in zip(render["kareler"], render["adlar"]):
        sc.frame_set(int(kare))
        r.filepath = str(klasor / f"{ad}.png")
        bpy.ops.render.render(write_still=True)
        yollar.append(r.filepath)
    return yollar


def main():
    try:
        job = json.loads(_job_yolu().read_text(encoding="utf-8"))
        if job.get("surum") != JOB_SURUM or job.get("look0") is not True:
            raise PaketHatasi(f"Desteklenmeyen job surumu: {job.get('surum')!r} (beklenen {JOB_SURUM}, look0 true).")
        if Path(job["vendor_dir"]).resolve() != VENDOR_DIR:
            raise PaketHatasi("vendor_dir sabit vendor klasoru degil.")
        sys.path.insert(0, str(VENDOR_DIR))
        girdi = Path(job["girdi"]).resolve()
        cikti = Path(job["cikti_blend"]).resolve() if job.get("cikti_blend") else None
        if cikti is not None and cikti == girdi:
            raise PaketHatasi("Cikti .blend girdi ile ayni olamaz (kaynak ezilmez).")
        hata = kur.yazma_yollari_hatasi(job, None)
        if hata:
            raise PaketHatasi(hata)
        if job["girdi_tur"] == "glb":
            bpy.ops.wm.read_factory_settings(use_empty=True)
            bpy.ops.import_scene.gltf(filepath=str(girdi))
        sc = bpy.context.scene
        compositing_onceki = _look0_hazirla(sc)
        sonuclar = []
        for adim in job["adimlar"]:
            betik = adim["betik"]
            kw = kur.kw_dogrula(betik, adim.get("kw") or {})
            sonuc = _yukle(betik).run(**kw)
            ihlal = kur.look0_ihlalleri(_durum(sc, compositing_onceki))
            if ihlal:
                raise PaketHatasi("LOOK=0 ihlali: " + "; ".join(ihlal))
            sonuclar.append({"betik": betik, "sonuc": sonuc})
        gorseller = _render(sc, job["render"]) if job.get("render") else []
        if cikti is not None:
            hata = kur.yazma_yollari_hatasi(job, bpy.data.filepath)  # Blender'in actigi gercek dosya (M1)
            if cikti == girdi or hata:
                raise PaketHatasi(hata or "Cikti .blend girdi ile ayni olamaz (kaynak ezilmez).")
            cikti.parent.mkdir(parents=True, exist_ok=True)
            bpy.ops.wm.save_as_mainfile(filepath=str(cikti), copy=True)
        _emit({"ok": True, "islem": job["islem"], "adimlar": sonuclar, "gorseller": gorseller,
               "koleksiyonlar": sorted(c.name for c in bpy.data.collections), "look0": _durum(sc, compositing_onceki)})
    except Exception as e:  # noqa: BLE001 - tek satir rapor, yigin dokumu yok
        _emit({"ok": False, "error": str(e) if isinstance(e, PaketHatasi) else f"{type(e).__name__}: {e}"})
        sys.exit(1)


if __name__ == "__main__":
    main()

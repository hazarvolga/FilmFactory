#!/usr/bin/env python3
"""sinema-studyo Blender koprusu (blender_kopru.py, faz 1): headless Blender ile plan cekimi.

  blender_kopru.py durum [--json]
  blender_kopru.py cekim <film> --shot <id> [--motor eevee|cycles] [--ornek 64] [--genislik 1920 --yukseklik 1080] [--fps 24]
                         [--kare N] [--sahne dosya.blend] --onay [--json]
  blender_kopru.py ac <film> --grup nesne|karakter|mekan --ad <id> [--arka] [--json]   kartin .glb'sini Blender'da acar
  blender_kopru.py glb-al <film> --grup nesne|karakter|mekan --ad <id> [--dosya yol.glb] [--json]   Blender cikisini karta kilitler
  blender_kopru.py donanim <film> --ad <id> [--grup nesne] [--pruva -1|1] [--json]   gemi govdesini koruyup direk/seren/yelkeni yeniden kurar
  blender_kopru.py set-kur <film> --mekan <location_id> [--json]   Master 3D Set (.blend) kurar (Katman 1)
  blender_kopru.py sahne-kur <film> (--plan <shot_id> | --tumu) [--uzerine-yaz] [--json]   Plan bazli 3D sahne (.blend) kurar (Katman 2)
  blender_kopru.py qa|atmosfer|hava|turntable <film> ...   vendor blender-skills paketi (_blender_paket_cli.py, LOOK=0 kilitli)

Unity koprusunun ikizi: kareler 04_cekim/blender/<shot>/frames'e cizilir, mp4'e paketlenir, 04_cekim/takes/'e konur ve
take-log.csv'ye `katman=blender` yazilir. Renk: Standard gorunum, look yok (LOOK=0 temiz master; renk DaVinci'de verilir).
Agir GPU isidir: `--onay` olmadan calismaz, once tahmini sureyi soyler.
"""
import argparse
import datetime as dt
import glob
import json
import math
import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _asset_state  # noqa: E402
import _blender_floorplan  # noqa: E402
import _blender_paket  # noqa: E402
import _blender_paket_cli  # noqa: E402
import _blender_kamera  # noqa: E402
import _blender_prop_plan  # noqa: E402
import _blender_sahne_kur  # noqa: E402
import _isik_cevirici  # noqa: E402
import _lisans_hunyuan  # noqa: E402
import _look_dna  # noqa: E402
import _ortak  # noqa: E402
import _polyhaven  # noqa: E402
from unity_kopru import GRUP_ESLEME, _kareleri_paketle, _take_log_ekle  # noqa: E402

BLENDER_APP_GLOB = "/Applications/Blender*.app/Contents/MacOS/Blender"
RENDER_SCRIPT = Path(__file__).resolve().parent / "_blender_render.py"
AC_SCRIPT = Path(__file__).resolve().parent / "_blender_ac.py"
DONANIM_SCRIPT = Path(__file__).resolve().parent / "_blender_donanim.py"
PROP_SCRIPT = Path(__file__).resolve().parent / "_blender_prop.py"
CIKIS_KLASORU = "_blender_cikis"
MOTORLAR = {"eevee": "BLENDER_EEVEE", "cycles": "CYCLES"}
BLENDER_ZAMAN_ASIMI_S = _ortak.zaman_asimi_oku("BLENDER_ZAMAN_ASIMI_S", 3600)
FLUX_ZAMAN_ASIMI_S = _ortak.zaman_asimi_oku("FLUX_ZAMAN_ASIMI_S", 1800)
GLB_GRUPLARI = (("objects", "props"), ("characters", "characters"), ("locations", "location"))


def blender_bul(app_glob=BLENDER_APP_GLOB):
    """Kurulu Blender ikilisini bulur -> (secilen_yol_veya_None, bulunan_liste). BLENDER_PATH oncelikli."""
    adaylar = []
    env_yol = os.environ.get("BLENDER_PATH", "").strip()
    if env_yol and os.path.isfile(env_yol) and os.access(env_yol, os.X_OK):
        adaylar.append(env_yol)
    for ad in ("blender", "Blender"):
        yol = shutil.which(ad)
        if yol and yol not in adaylar:
            adaylar.append(yol)
    for yol in sorted(glob.glob(app_glob), reverse=True):
        if os.path.isfile(yol) and os.access(yol, os.X_OK) and yol not in adaylar:
            adaylar.append(yol)
    return (adaylar[0] if adaylar else None), adaylar


def _surum(blender):
    try:
        r = subprocess.run([blender, "--version"], capture_output=True, text=True, timeout=30)
        return (r.stdout.strip().splitlines() or [""])[0] or None
    except (OSError, subprocess.SubprocessError):
        return None


def durum(app_glob=BLENDER_APP_GLOB):
    yol, liste = blender_bul(app_glob=app_glob)
    surum = _surum(yol) if yol else None
    return {"ok": bool(yol and RENDER_SCRIPT.is_file()), "blender_path": yol, "surum": surum,
            "surum_uygun": _blender_paket.surum_uygun(surum), "surumler": liste, "render_script": str(RENDER_SCRIPT),
            "render_script_mevcut": RENDER_SCRIPT.is_file()}


def _glb_yollari(film, cont, shot):
    """Planin nesne/karakter/mekanlarindan dosyasi gercekten var olan GLB'ler (mutlak yol, sirali, tekrarsiz)."""
    yollar = []
    for grup, alan in GLB_GRUPLARI:
        ids = shot.get(alan) or []
        for kimlik in ([ids] if isinstance(ids, str) else ids):
            kayit = (cont.get(grup) or {}).get(kimlik)
            rel = kayit.get("glb") if isinstance(kayit, dict) else None
            if rel and (film / rel).is_file() and str(film / rel) not in yollar:
                yollar.append(str(film / rel))
    return yollar


def _job_kur(film, shot_id, motor="eevee", genislik=1920, yukseklik=1080, fps=24, ornek=64, kare=None, sahne=""):
    if motor not in MOTORLAR:
        raise ValueError(f"Gecersiz motor: {motor} (beklenen: {', '.join(MOTORLAR)})")
    film = Path(film)
    sl = _ortak.json_oku(film / "03_previz" / "shotlist.json", {"shots": []}) or {"shots": []}
    shot = next((s for s in sl.get("shots") or [] if s.get("id") == shot_id), None)
    if not shot:
        raise ValueError(f"Plan bulunamadi: {shot_id}")
    cont = _ortak.json_oku(film / "continuity.json", {}) or {}
    fps = int(fps or sl.get("fps") or 24)
    kare_say = max(1, round(float(shot.get("duration_s") or 4.0) * fps))
    kare_say = min(kare_say, int(kare)) if kare else kare_say
    cikti = film / "04_cekim" / "blender" / shot_id
    return {
        "shot_id": shot_id, "scene_path": str(sahne or ""), "output_dir": str(cikti), "frames_dir": str(cikti / "frames"),
        "width": int(genislik), "height": int(yukseklik), "fps": fps, "frame_count": kare_say,
        "engine": MOTORLAR[motor], "samples": int(ornek), "view_transform": "Standard", "look": "None",
        "glbs": _glb_yollari(film, cont, shot),
        "kamera": _blender_kamera.kamera_plani(shot.get("size"), shot.get("angle"), shot.get("move"), kare_say),
        "prompt": str(shot.get("action") or shot.get("start_state") or shot.get("notes_tr") or ""),
    }


def shot_job_hazirla(film, shot_id, **kw):
    """shotlist.json + continuity.json verisinden Blender icin shot_job.json uretir."""
    job = _job_kur(film, shot_id, **kw)
    yol = Path(job["output_dir"]) / "shot_job.json"
    yol.parent.mkdir(parents=True, exist_ok=True)
    _ortak.json_yaz(yol, job)
    return yol, job


def tahmin_dk(job):
    """Kaba sure tahmini (dk): Eevee ~0.8 sn/kare, Cycles ornek*0.05 sn/kare (1080p'ye gore piksel oranli)."""
    sn_kare = (0.8 if job["engine"] == "BLENDER_EEVEE" else 0.05 * job["samples"]) * job["width"] * job["height"] / (1920 * 1080)
    return max(1, math.ceil(job["frame_count"] * sn_kare / 60))


def _komut(blender, job_yol, sahne=""):
    return [blender, "--background", "--factory-startup", *([sahne] if sahne else []),
            "--python-exit-code", "1", "--python", str(RENDER_SCRIPT), "--", str(job_yol)]


def _blender_calistir(blender, job_yol, sahne=""):
    p = _ortak.sinirli_calistir(_komut(blender, job_yol, sahne), BLENDER_ZAMAN_ASIMI_S, "Blender render")
    return p.returncode, p.stdout, p.stderr


def _mlx_bosalt():
    """GPU/RAM icin MLX modellerini bellekten bosaltir (en iyi caba)."""
    try:
        import oto
        oto._mlx_bosalt()
    except Exception:  # noqa: BLE001
        pass


def _plan_motoru(film, shot_id):
    """Planin engine alani (kucuk harf); shotlist/plan yoksa config varsayilani."""
    sl = _ortak.json_oku(Path(film) / "03_previz" / "shotlist.json", {}) or {}
    for sh in sl.get("shots") or []:
        if isinstance(sh, dict) and sh.get("id") == shot_id:
            return str(sh.get("engine") or _ortak.varsayilan_motor()).lower()
    return str(_ortak.varsayilan_motor()).lower()


def cekim(film, shot_id, motor="eevee", genislik=1920, yukseklik=1080, fps=24, ornek=64, kare=None, sahne="",
          onay=False, codec="h264", calistir=None, blender=None):
    """Blender headless ile plani cizer; kareleri mp4'e paketler, 04_cekim/takes/ + take-log.csv'ye (katman=blender) yazar."""
    film = Path(film)
    if not sahne:                       # plan .blend'i varsa onu cek (yoksa bos yedek sahne, koyu dunya ve yer tutucu kup)
        plan_blend = film / "03_previz" / "blender" / f"{shot_id}.blend"
        if plan_blend.is_file():
            sahne = str(plan_blend)
    job = _job_kur(film, shot_id, motor, genislik, yukseklik, fps, ornek, kare, sahne)
    if not onay:
        raise ValueError(f"Agir GPU isi: onay gerekli. Tahmini sure ~{tahmin_dk(job)} dk ({job['frame_count']} kare, {motor}, "
                         f"{job['width']}x{job['height']}). Onaylarsaniz --onay ile tekrar calistirin.")
    blender = blender or blender_bul()[0]
    if not blender and calistir is None:
        raise RuntimeError("Blender bulunamadi (/Applications/Blender*.app veya BLENDER_PATH).")
    job_yol, job = shot_job_hazirla(film, shot_id, motor=motor, genislik=genislik, yukseklik=yukseklik, fps=fps,
                                    ornek=ornek, kare=kare, sahne=sahne)
    kare_dizin = Path(job["frames_dir"])
    if kare_dizin.is_dir():
        for eski in kare_dizin.glob("frame_*.png"):
            eski.unlink()
    cmd = _komut(blender or "Blender", job_yol, sahne)
    if calistir is not None:
        rc, out, err = calistir(cmd, job)
    else:
        _mlx_bosalt()
        rc, out, err = _blender_calistir(blender, job_yol, sahne)
    if rc != 0:
        raise RuntimeError(f"Blender basarisiz (cikis {rc}): {(err or out)[-600:]}")
    if not any(kare_dizin.glob("frame_*.png")):
        raise RuntimeError(f"Blender kare uretmedi: {kare_dizin}/frame_*.png bulunamadi.")
    take_stem = f"{shot_id}__blender__{dt.datetime.now().strftime('%Y%m%d_%H%M%S')}"
    hedef = film / "04_cekim" / "takes" / f"{take_stem}.mp4"
    hedef.parent.mkdir(parents=True, exist_ok=True)
    if codec == "h264":
        _kareleri_paketle(kare_dizin, hedef, job["fps"])
    else:
        _kareleri_paketle(kare_dizin, hedef, job["fps"], codec=codec)
    # Kok neden: her render GECTI yaziliyordu. Plan motoru blender degilse bu bir blockout/previz render'idir (icerik denetimi
    # yok, gercek cekim degil): kapi=ONIZLEME, okuyucular take saymaz.
    onizleme = _plan_motoru(film, shot_id) != "blender"
    _take_log_ekle(film, shot_id, take_stem, not_=f"blender-onizleme-{motor}" if onizleme else f"blender-{motor}",
                   katman="blender", kapi="ONIZLEME" if onizleme else "GECTI")
    return {"ok": True, "shot": shot_id, "take": take_stem, "rel_path": hedef.relative_to(film).as_posix(),
            "job_path": job_yol.relative_to(film).as_posix(), "kare": job["frame_count"], "motor": motor}


def _kart(film, grup, ad):
    """(continuity grubu, referans klasoru, kart kaydi) - bilinmeyen grup/kart ValueError."""
    if grup not in GRUP_ESLEME:
        raise ValueError(f"Gecersiz grup: {grup} (beklenen: {', '.join(GRUP_ESLEME)})")
    cont_grup, klasor = GRUP_ESLEME[grup]
    kayit = ((_ortak.json_oku(Path(film) / "continuity.json", {}) or {}).get(cont_grup) or {}).get(ad)
    if kayit is None:
        raise ValueError(f"Kart bulunamadi: {cont_grup}.{ad}")
    return cont_grup, klasor, kayit if isinstance(kayit, dict) else {"description": str(kayit)}


def _export_rel(klasor, ad):
    return f"01_bible/referans/{klasor}/{CIKIS_KLASORU}/{ad}.glb"


def ac(film, grup, ad, arka=False, baslat=None, blender=None):
    """Kartin .glb'sini Blender'da acar (arka=True: ice alip kendisi disa aktarir). GUI modunda Blender acik kalir."""
    film = Path(film)
    _, klasor, kayit = _kart(film, grup, ad)
    glb_rel = kayit.get("glb")
    if not glb_rel or not (film / glb_rel).is_file():
        raise ValueError(f"{ad} kartinin .glb dosyasi yok: once '3D .glb Uret' ya da 'Yukle' ile bir 3B model ekleyin.")
    blender = blender or blender_bul()[0]
    if not blender and baslat is None:
        raise RuntimeError("Blender bulunamadi (/Applications/Blender*.app veya BLENDER_PATH).")
    export_rel = _export_rel(klasor, ad)
    job_yol = film / "04_cekim" / "blender" / "_ac" / f"{klasor}_{ad}.json"
    job_yol.parent.mkdir(parents=True, exist_ok=True)
    _ortak.json_yaz(job_yol, {"glb": str(film / glb_rel), "export_yolu": str(film / export_rel), "arka": bool(arka)})
    taban = [blender or "Blender", "--background", "--factory-startup", "--python-exit-code", "1"] if arka else [blender or "Blender"]
    cmd = [*taban, "--python", str(AC_SCRIPT), "--", str(job_yol)]
    if arka:
        p = _ortak.sinirli_calistir(cmd, BLENDER_ZAMAN_ASIMI_S, "Blender GLB gidis-donusu")
        if p.returncode != 0 or not (film / export_rel).is_file():
            raise RuntimeError(f"Blender GLB gidis-donusu basarisiz (cikis {p.returncode}): {(p.stderr or p.stdout)[-600:]}")
    elif baslat is not None:
        baslat(cmd)
    else:
        subprocess.Popen(cmd, start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return {"ok": True, "grup": grup, "ad": ad, "glb": glb_rel, "export_yolu": export_rel, "arka": bool(arka)}


ONIZLEME_KAMERALARI = ({"az": 38, "el": 14, "dist": 2.3}, {"az": 88, "el": 10, "dist": 2.4}, {"az": 142, "el": 16, "dist": 2.4})


def _onizleme_yenile(film, klasor, ad, glb):
    """Kilitlenen yeni .glb icin kart onizleme resimlerini (3 aci) yeniler; render olmazsa kilitleme yine gecerlidir.
    Donus: (film'e gore resim yollari, uyari veya '')."""
    import _glb_kamera
    cikti = Path(film) / "01_bible" / "referans" / klasor / f"{ad}__glb_onizleme"
    try:
        kareler = _glb_kamera.glb_acilar_render(glb, list(ONIZLEME_KAMERALARI), cikti)
    except _glb_kamera.GlbHatasi as exc:
        return [], f"GLB onizleme renderi atlandi: {exc}"
    return [Path(y).relative_to(film).as_posix() for _, y in sorted(kareler.items())], ""


def glb_al(film, grup, ad, dosya=None, onizleme=True):
    """Blender'dan disa aktarilan .glb'yi dogrular, kartin .glb yoluna koyar (eskisi .bak olur) ve continuity.json'a kilitler."""
    film = Path(film)
    cont_grup, klasor, kayit = _kart(film, grup, ad)
    kaynak = Path(dosya).expanduser().resolve() if dosya else film / _export_rel(klasor, ad)
    if not kaynak.is_file():
        raise ValueError(f"Blender cikisi bulunamadi: {kaynak}. Blender'da Dosya > Dışa Aktar > glTF 2.0 (.glb) ile bu yola kaydedin.")
    veri = kaynak.read_bytes()
    if len(veri) < 12 or veri[:4] != b"glTF":
        raise ValueError(f"Gecersiz GLB (binary glTF basligi bekleniyor): {kaynak.name}")
    hedef_rel = str(kayit.get("glb") or f"01_bible/referans/{klasor}/{ad}.glb")
    hedef = film / hedef_rel
    hedef.parent.mkdir(parents=True, exist_ok=True)
    if hedef.is_file() and hedef.resolve() != kaynak:
        shutil.copy2(hedef, hedef.with_name(hedef.name + ".bak"))
    if hedef.resolve() != kaynak:
        shutil.copy2(kaynak, hedef)
    cont_yol = film / "continuity.json"
    cont = _ortak.json_oku(cont_yol, {}) or {}
    grup_haritasi = dict(cont.get(cont_grup) or {})
    # Hunyuan3D kokenli GLB Blender'da duzenlense de lisans bolge kisiti izlenir (_lisans_hunyuan)
    grup_haritasi[ad] = {**kayit, "glb": hedef_rel, "kaynak_glb": "blender", **_lisans_hunyuan.turetilmis_izi(kayit)}
    _ortak.json_yaz(cont_yol, {**cont, cont_grup: grup_haritasi})
    oniz, uyari = _onizleme_yenile(film, klasor, ad, hedef) if onizleme else ([], "")
    sonuc = {"ok": True, "grup": grup, "ad": ad, "glb": hedef_rel, "bytes": hedef.stat().st_size, "onizleme": oniz}
    return {**sonuc, "onizleme_uyari": uyari} if uyari else sonuc


def donanim(film, grup, ad, pruva=None, blender=None, calistir=None):
    """Gemi kartinin .glb'sinde govdeyi korur, guverte ustu donanimi (direk, seren, siskin yelken, ip) Blender'da yeniden kurar.
    Sonuc `_blender_cikis/<ad>.glb` ve onizleme goruntuleridir; kartin kendi .glb'si DEGISMEZ (kilitleme: 'glb-al')."""
    film = Path(film)
    _, klasor, kayit = _kart(film, grup, ad)
    glb_rel = kayit.get("glb")
    if not glb_rel or not (film / glb_rel).is_file():
        raise ValueError(f"{ad} kartinin .glb dosyasi yok: once '3D .glb Uret' ya da 'Yukle' ile bir 3B model ekleyin.")
    blender = blender or blender_bul()[0]
    if not blender and calistir is None:
        raise RuntimeError("Blender bulunamadi (/Applications/Blender*.app veya BLENDER_PATH).")
    export_rel = _export_rel(klasor, ad)
    onizleme_dizin = film / "04_cekim" / "blender" / "_donanim" / ad
    job_yol = onizleme_dizin / "job.json"
    onizleme_dizin.mkdir(parents=True, exist_ok=True)
    _ortak.json_yaz(job_yol, {"glb": str(film / glb_rel), "export_yolu": str(film / export_rel), "onizleme_dizin": str(onizleme_dizin),
                              "param": kayit.get("iskelet_param") or {}, "pruva": pruva})
    cmd = [blender or "Blender", "--background", "--factory-startup", "--python-exit-code", "1",
           "--python", str(DONANIM_SCRIPT), "--", str(job_yol)]
    rc, out, err = calistir(cmd, job_yol) if calistir is not None else (lambda p: (p.returncode, p.stdout, p.stderr))(
        _ortak.sinirli_calistir(cmd, BLENDER_ZAMAN_ASIMI_S, "Blender donanim kurulumu"))
    if rc != 0 or not (film / export_rel).is_file():
        raise RuntimeError(f"Blender donanim kurulumu basarisiz (cikis {rc}): {(err or out)[-800:]}")
    ozet = next((ln for ln in out.splitlines() if ln.startswith("DONANIM ")), "")
    return {"ok": True, "grup": grup, "ad": ad, "glb": glb_rel, "export_yolu": export_rel, "ozet": ozet,
            "onizleme": [p.relative_to(film).as_posix() for p in sorted(onizleme_dizin.glob("*.png"))]}


def prop_kur(film, ad, tip=None, yukseklik_m=None, blender=None, calistir=None, onizleme=True):
    """Donel simetrik prop (kum_saati, surahi, sise, namlu, sutun, fener) icin Blender'da parametrik .glb kurar.
    Sonuc `_blender_cikis/<ad>.glb` + 3 acili onizleme PNG'dir; kartin kendi .glb'si DEGISMEZ (kilitleme: 'glb-al')."""
    film = Path(film)
    _, klasor, kayit = _kart(film, "nesne", ad)
    plan = _blender_prop_plan.prop_plani(ad, kayit, tip=tip, yukseklik_m=yukseklik_m)
    blender = blender or blender_bul()[0]
    if not blender and calistir is None:
        raise RuntimeError("Blender bulunamadi (/Applications/Blender*.app veya BLENDER_PATH).")
    export_rel = _export_rel(klasor, ad)
    export_yol = film / export_rel
    calisma_dizin = film / "04_cekim" / "blender" / "_prop" / ad
    job_yol = calisma_dizin / "job.json"
    calisma_dizin.mkdir(parents=True, exist_ok=True)
    _ortak.json_yaz(job_yol, {"plan": plan, "export_yolu": str(export_yol)})
    cmd = [blender or "Blender", "--background", "--factory-startup", "--python-exit-code", "1",
           "--python", str(PROP_SCRIPT), "--", str(job_yol)]
    rc, out, err = calistir(cmd, job_yol) if calistir is not None else (lambda p: (p.returncode, p.stdout, p.stderr))(
        _ortak.sinirli_calistir(cmd, BLENDER_ZAMAN_ASIMI_S, "Blender parametrik prop kurulumu"))
    if rc != 0 or not export_yol.is_file():
        raise RuntimeError(f"Blender prop kurulumu basarisiz (cikis {rc}): {(err or out)[-800:]}")
    ozet = next((ln for ln in out.splitlines() if ln.startswith("PROP_KUR ")), "")
    oniz_yollar, uyari = [], ""
    if onizleme:
        try:
            import _glb_kamera
            oniz_dir = export_yol.parent / f"{ad}__onizleme"
            kareler = _glb_kamera.glb_acilar_render(
                export_yol,
                [{"az": 38, "el": 16, "dist": 2.75}, {"az": 155, "el": 14, "dist": 2.75}, {"az": 265, "el": 16, "dist": 2.75}],
                oniz_dir,
            )
            oniz_yollar = [p.relative_to(film).as_posix() for p in kareler.values()]
        except Exception as exc:
            uyari = str(exc)
    sonuc = {
        "ok": True, "ad": ad, "tip": plan["tip"], "yukseklik_m": plan["yukseklik_m"],
        "on_yon": plan["on_yon"], "parcalar": [p["ad"] for p in plan["parcalar"]],
        "malzemeler": list(plan["malzemeler"].keys()), "export_yolu": export_rel,
        "bytes": export_yol.stat().st_size, "ozet": ozet, "onizleme": oniz_yollar,
    }
    return {**sonuc, "onizleme_uyari": uyari} if uyari else sonuc


_ORAN_BOYUT = {"21:9": (1344, 576), "2.39:1": (1344, 576), "9:16": (768, 1344), "16:9": (1344, 768)}


def _kare_boyutu(aspect, boyut=None):
    if boyut:
        p = str(boyut).lower().split("x")
        if len(p) != 2 or not p[0].isdigit() or not p[1].isdigit():
            raise ValueError(f"Gecersiz boyut: {boyut} (beklenen WxH, orn. 1344x768)")
        return int(p[0]), int(p[1])
    return _ORAN_BOYUT.get(str(aspect or "16:9").strip(), (1344, 768))


def _boyama_talimati(shot, cont, ozel="", son=False, film=None):
    """Blender 3B blok/model karesini fotogercekci film karesine donusturen FLUX edit talimati."""
    if str(ozel or "").strip():
        return str(ozel).strip()
    dna_veri = _look_dna.yukle(film) if film is not None else {}
    dna_parca = _look_dna.dna_prompt_parca(film, shot) if dna_veri else ""
    ek_yasaklar = dna_veri.get("yasakli_terimler") if isinstance(dna_veri.get("yasakli_terimler"), list) else []

    def _dna_temiz(metin):
        if not dna_parca or not metin:
            return metin
        if _isik_cevirici.yasakli_terim_tara(metin, ek_yasaklar=ek_yasaklar):
            return _isik_cevirici.metin_temizle(metin, ek_yasaklar=ek_yasaklar)["metin"]
        return metin

    parcalar = [
        "Transform this 3D Blender reference render into a photorealistic 35mm cinematic film still, "
        "preserving the exact subject silhouette, object placement, angle, and camera perspective."
    ]
    donem = str((cont or {}).get("donem") or "").strip()
    if donem:
        parcalar.append(f"Period and world: {donem}.")
    anahtarlar = ("end_prompt", "action", "start_state") if son else ("start_state", "action")
    for key in anahtarlar:
        val = str((shot or {}).get(key) or "").strip()
        if val:
            val = _dna_temiz(val)
            if val:
                parcalar.append(val.rstrip(".") + ".")
            break
    mekan_id = str((shot or {}).get("location") or "").strip()
    mekan = ((cont or {}).get("locations") or {}).get(mekan_id) if mekan_id else None
    if isinstance(mekan, dict) and mekan.get("description"):
        parcalar.append(f"Environment: {str(mekan['description']).strip().rstrip('.')}.")
    nesneler = []
    for pid in (shot or {}).get("props") or []:
        n = ((cont or {}).get("objects") or {}).get(pid)
        if isinstance(n, dict) and n.get("description"):
            nesneler.append(str(n["description"]).strip().rstrip("."))
    if nesneler:
        parcalar.append("Subject details: " + "; ".join(nesneler) + ".")
    durum_metin = _asset_state.durum_ozeti(film, shot, cont)
    if durum_metin:
        parcalar.append(f"Asset state: {durum_metin.rstrip('.')}.")
    yerlesim_metin = _asset_state.spatial_layout_ozeti(cont, mekan_id)
    if yerlesim_metin:
        parcalar.append(f"Spatial layout: {yerlesim_metin.rstrip('.')}.")
    if dna_parca:
        parcalar.append(f"Look DNA & lighting: {dna_parca.rstrip('.')}.")
    parcalar.append(
        "Rich authentic physical materials, atmospheric cinematic lighting, natural textures, "
        "retain every solid face and opening of the supplied geometry."
    )
    return " ".join(parcalar)


def _sureklilik_refleri(film, shot, cont):
    """Plana bagli onayli karakter ve nesne referans PNG'lerini (en fazla 3) toplar.

    Kalici kural: Baska bir planin tam sahne keyframe'i (`03_previz/keyframes/`) ve 2B mekan
    plakalari (`locations`) Blender 3B kamera acisiyla catisip sahneyi kopyaladigi icin
    dislanir; yalniz 01_bible/referans altindaki karakter ve nesne kartlari gonderilir.
    """
    bulunan, gorulen = [], set()
    film_kok = Path(film).resolve()

    def _ekle(kayit):
        yol_str = _ortak.sureklilik_ref(kayit)
        if not yol_str:
            return
        norm = yol_str.replace("\\", "/").lstrip("./")
        if norm.startswith("03_previz/keyframes/"):
            return
        p = (film_kok / norm).resolve()
        if p.is_file() and "__sayfa__" in p.name:   # karakter sayfasi: birlesik sayfa degil onden panel (kart aynen kalir)
            import _referans
            p = Path(_referans.tek_gorunum(p)).resolve()
        if p.is_file() and str(p) not in gorulen:
            gorulen.add(str(p))
            bulunan.append(p)

    chars = (cont or {}).get("characters") or {}
    objs = (cont or {}).get("objects") or {}
    for cid in (shot.get("characters") or []):
        _ekle(chars.get(cid))
    for oid in (shot.get("props") or []):
        _ekle(objs.get(oid))
    return bulunan[:3]


def _flux_boya(ham_png, hedef_png, w, h, talimat, seed, refs=()):
    gorsel_py = Path(__file__).resolve().parent / "gorsel.py"
    cmd = [sys.executable, str(gorsel_py), "duzelt", str(ham_png),
           "--bolge", f"0,0,{w},{h}", "--sert", "--talimat", talimat,
           "-o", str(hedef_png), "--seed", str(seed)]
    for ref in (refs or [])[:3]:
        cmd.extend(["--ref", str(ref)])
    p = _ortak.sinirli_calistir(cmd, FLUX_ZAMAN_ASIMI_S, "FLUX kare boyama")
    if p.returncode != 0 or not Path(hedef_png).is_file():
        raise RuntimeError(f"FLUX kare boyama basarisiz (cikis {p.returncode}): {(p.stderr or p.stdout)[-600:]}")


def kareler(film, shot_id, seed=42, boyut=None, talimat="", sahne="", ornek=32,
            blender=None, calistir=None, boya=None):
    """Blender EEVEE ile planin ilk+son karesini (2 kare) cizer, FLUX ile fotogercekci boyar ve shotlist.json'a baglar."""
    film = Path(film)
    sl_yol = film / "03_previz" / "shotlist.json"
    sl = _ortak.json_oku(sl_yol, {}) or {}
    cont = _ortak.json_oku(film / "continuity.json", {}) or {}
    shot = next((s for s in sl.get("shots") or [] if isinstance(s, dict) and s.get("id") == shot_id), None)
    if not shot:
        raise ValueError(f"Plan bulunamadi: {shot_id}")
    if not sahne:
        oto_blend = film / "03_previz" / "blender" / f"{shot_id}.blend"
        if oto_blend.is_file():
            sahne = str(oto_blend)
    w, h = _kare_boyutu(sl.get("aspect"), boyut)
    job = _job_kur(film, shot_id, "eevee", w, h, 24, ornek, 2, sahne)
    if not sahne and not job.get("glbs"):
        raise ValueError(
            f"{shot_id} planina bagli .glb 3B model yok. Once Kadro'dan bir nesne/mekana .glb ekleyip plana baglayin."
        )
    blender = blender or blender_bul()[0]
    if not blender and calistir is None:
        raise RuntimeError("Blender bulunamadi (/Applications/Blender*.app veya BLENDER_PATH).")
    kf_ham = film / "04_cekim" / "blender" / shot_id / "kf_ham"
    kf_ham.mkdir(parents=True, exist_ok=True)
    for eski in kf_ham.glob("frame_*.png"):
        eski.unlink()
    job["frames_dir"] = str(kf_ham)
    hareket = str(shot.get("move") or "").lower().replace("-", " ")
    yakin = str(shot.get("size") or "").lower()
    job["closing_context"] = bool(sahne) and (any(x in hareket for x in ("dolly in", "push in", "approach"))
                                              or "close" in yakin or "yakın" in yakin)
    baglam = kf_ham / "closing_context.png"
    baglam.unlink(missing_ok=True)
    job_yol = film / "04_cekim" / "blender" / shot_id / "kf_job.json"
    _ortak.json_yaz(job_yol, job)
    cmd = _komut(blender or "Blender", job_yol, sahne)
    if calistir is not None:
        rc, out, err = calistir(cmd, job)
    else:
        rc, out, err = _blender_calistir(blender, job_yol, sahne)
    if rc != 0:
        raise RuntimeError(f"Blender 2 kare cizimi basarisiz (cikis {rc}): {(err or out)[-600:]}")
    hamlar = sorted(kf_ham.glob("frame_*.png"))
    if len(hamlar) < 2:
        raise RuntimeError(f"Blender 2 kare uretmedi (bulunan: {len(hamlar)}): {kf_ham}")
    ham_ilk, ham_son = hamlar[0], hamlar[-1]

    kf_dir = film / "03_previz" / "keyframes"
    kf_dir.mkdir(parents=True, exist_ok=True)
    hedef_ilk = kf_dir / f"{shot_id}__b3d_ilk__s{seed}.png"
    hedef_son = kf_dir / f"{shot_id}__b3d_son__s{seed}.png"
    istem = _boyama_talimati(shot, cont, talimat, son=False, film=film)
    istem_son_ham = _boyama_talimati(shot, cont, talimat, son=True, film=film)
    refs = _sureklilik_refleri(film, shot, cont)
    ref_ek = (
        " Image 1 (the 3D Blender blockout) strictly defines the camera angle, composition, "
        "horizon, background architecture and subject placement. Extract ONLY the character face/costume "
        "and object design from the additional reference images; NEVER copy the background, walls, sky, "
        "or scene layout of any additional reference image."
    )
    if refs:
        istem = f"{istem}{ref_ek}"
        istem_son_ham = f"{istem_son_ham}{ref_ek}"
    fizik_profili = str((cont or {}).get("fizik_profili") or "gercekci").strip().lower()
    fizik_aktif = (shot.get("fizik_kilidi") is not False) and fizik_profili not in ("fantastik", "fantasy", "serbest", "off")
    hareketli = bool(sahne) and ham_ilk.read_bytes() != ham_son.read_bytes()
    son_tutarlilik = (" Preserve the closing render's perspective, apparent sizes, framing and occlusion. "
                      "Apply the same physical materials and lighting." if hareketli else
        " The second image is the painted opening frame of this exact same shot: strictly preserve its "
        "exact environment, quay, buildings, props, lighting, and color palette, updating ONLY the subject "
        "and camera position to match the first image (the 3D Blender closing frame)."
    )
    istem_son = (
        f"{istem_son_ham}{son_tutarlilik}"
        + (
            " Keep stationary geometry rigid. Match visible surfaces, silhouettes and framing to the supplied render."
            if fizik_aktif else ""
        )
    )
    boya_fn = boya or _flux_boya
    if boya is None:
        boya_fn(ham_ilk, hedef_ilk, w, h, istem, seed, refs=refs)
        refs_son = refs if hareketli else [hedef_ilk, *refs][:3]
        if job["closing_context"] and baglam.is_file():
            import cv2

            genis = kf_ham / f"closing_paint_{seed}.png"
            boya_fn(baglam, genis, w, h, istem_son + " Texture the visible geometry in place. Keep its outline fixed.", seed, refs=refs_son)
            resim = cv2.imread(str(genis), cv2.IMREAD_UNCHANGED)
            if resim is None or resim.shape[:2] != (h, w):
                raise RuntimeError("Geniş boyama karesi beklenen boyutta değil.")
            kirp = resim[h // 4:h - h // 4, w // 4:w - w // 4]
            if not cv2.imwrite(str(hedef_son), cv2.resize(kirp, (w, h), interpolation=cv2.INTER_CUBIC)):
                raise RuntimeError("Son kadraj kaydedilemedi.")
            meta = _ortak.json_oku(Path(str(genis) + ".json"), {}) or {}
            _ortak.json_yaz(Path(str(hedef_son) + ".json"), {**meta, "ham_kadraj": str(ham_son), "baglam_olcegi": 2})
        else:
            boya_fn(ham_son, hedef_son, w, h, istem_son, seed, refs=refs_son)
    else:
        boya_fn(ham_ilk, hedef_ilk, w, h, istem, seed)
        boya_fn(ham_son, hedef_son, w, h, istem_son, seed)

    rel_ilk = hedef_ilk.relative_to(film).as_posix()
    rel_son = hedef_son.relative_to(film).as_posix()
    # Blender + FLUX dakikalar surebilir: basta okunan kopya bayat olabilir. Kilit altinda taze oku, yalniz
    # kendi iki alanimizi (keyframe, end_keyframe) yaz; arada GUI'de yapilan plan duzenlemeleri korunur.
    baglandi = []

    def _anahtarlari_bagla(taze):
        taze = taze if isinstance(taze, dict) else {}
        shots = []
        for s in (taze.get("shots") or []):
            if isinstance(s, dict) and s.get("id") == shot_id:
                s = {**s, "keyframe": rel_ilk, "end_keyframe": rel_son}
                baglandi.append(True)
            shots.append(s)
        return {**taze, "shots": shots}

    _ortak.json_guncelle(sl_yol, _anahtarlari_bagla, {"shots": []})
    return {
        "ok": True,
        "shot": shot_id,
        "keyframe": rel_ilk,
        "end_keyframe": rel_son,
        "ham_ilk": ham_ilk.relative_to(film).as_posix(),
        "ham_son": ham_son.relative_to(film).as_posix(),
        "referanslar": [r.relative_to(film.resolve()).as_posix() for r in refs],
        "boyut": f"{w}x{h}",
        "seed": seed,
        "plan_baglandi": bool(baglandi),
    }


def floorplan(film, sahne, svg=True, blend=False, blender=None, calistir=None):
    """Sahne icin 2B SVG ve istege bagli headless Blender .blend/.png floor plan uretir."""
    film = Path(film)
    if blend and calistir is None:
        blender = blender or blender_bul()[0]
        if not blender:
            raise RuntimeError("Blender bulunamadi (/Applications/Blender*.app veya BLENDER_PATH).")
    return _blender_floorplan.floorplan_uret(
        film, sahne, svg=bool(svg), blend=bool(blend), blender=blender, calistir=calistir
    )


def kaynak_polyhaven(
    film=None,
    tur="hdri",
    ara="",
    kategori="",
    limit=20,
    indir=None,
    cozunurluk="2k",
    fetch=None,
    indirici=None,
):
    """Poly Haven CC0 varlik arama veya filme indirip rights.json'a kaydetme."""
    if indir:
        if not film:
            raise ValueError("Poly Haven indirme icin film yolu gereklidir.")
        res = _polyhaven.indir(
            Path(film),
            indir,
            tur=tur,
            cozunurluk=cozunurluk,
            fetch=fetch,
            indirici=indirici,
        )
        return {"ok": True, "islem": "indir", **res}
    sonuclar = _polyhaven.ara(tur=tur, sorgu=ara, kategori=kategori, limit=int(limit), fetch=fetch)
    return {
        "ok": True,
        "islem": "ara",
        "tur": tur,
        "sorgu": ara,
        "kategori": kategori,
        "toplam": len(sonuclar),
        "sonuclar": sonuclar,
    }


def set_kur(film, mekan, blender=None, calistir=None):
    """Katman 1: Mekan icin Master 3D Set `.blend` sahnesini headless Blender ile kurar."""
    film_p = Path(film)
    if calistir is None:
        blender = blender or blender_bul()[0]
        if not blender:
            raise RuntimeError("Blender bulunamadi (/Applications/Blender*.app veya BLENDER_PATH).")
    return _blender_sahne_kur.master_set_kur(film_p, mekan, blender=blender, calistir=calistir)


def sahne_kur(film, plan=None, tumu=False, master_olustur=True, blender=None, calistir=None, uzerine_yaz=False):
    """Katman 2: Tek bir plan veya tum shotlist icin 3D `.blend` sahnesini headless Blender ile kurar."""
    if not plan and not tumu:
        raise ValueError("Plan kimligi (--plan) veya --tumu belirtilmelidir.")
    if plan and tumu:
        raise ValueError("--plan ve --tumu ayni anda kullanilamaz.")
    film_p = Path(film)
    if calistir is None:
        blender = blender or blender_bul()[0]
        if not blender:
            raise RuntimeError("Blender bulunamadi (/Applications/Blender*.app veya BLENDER_PATH).")
    if plan:
        return _blender_sahne_kur.plan_sahnesi_kur(
            film_p, plan, master_olustur=bool(master_olustur), blender=blender, calistir=calistir,
            uzerine_yaz=bool(uzerine_yaz),
        )
    sl = _ortak.json_oku(film_p / "03_previz" / "shotlist.json", {"shots": []}) or {"shots": []}
    shot_ids = [
        str(s.get("id")).strip()
        for s in (sl.get("shots") or [])
        if isinstance(s, dict) and str(s.get("id") or "").strip()
    ]
    if not shot_ids:
        raise ValueError("shotlist.json icinde plan bulunamadi.")
    sahneler = []
    hatalar = []
    for sid in shot_ids:
        try:
            sahneler.append(_blender_sahne_kur.plan_sahnesi_kur(
                film_p, sid, master_olustur=bool(master_olustur), blender=blender, calistir=calistir,
                uzerine_yaz=bool(uzerine_yaz),
            ))
        except Exception as e:  # noqa: BLE001 - kismi sonuc: bir plan hatasi digerlerini kesmez
            hatalar.append({"shot_id": sid, "hata": f"{type(e).__name__}: {e}"})
    return {
        "ok": not hatalar, "tumu": True, "toplam": len(shot_ids), "basarili": len(sahneler),
        "basarisiz": len(hatalar), "sahneler": sahneler, "hatalar": hatalar,
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    alt = ap.add_subparsers(dest="komut", required=True)
    p = alt.add_parser("durum")
    p.add_argument("--json", action="store_true")
    p = alt.add_parser("cekim")
    p.add_argument("film")
    p.add_argument("--shot", required=True)
    p.add_argument("--motor", choices=list(MOTORLAR), default="eevee")
    p.add_argument("--ornek", type=int, default=64)
    p.add_argument("--genislik", type=int, default=1920)
    p.add_argument("--yukseklik", type=int, default=1080)
    p.add_argument("--fps", type=int, default=24)
    p.add_argument("--kare", type=int, default=None, help="yalniz ilk N kareyi ciz (deneme)")
    p.add_argument("--sahne", default="", help="hazir .blend sahnesi (yoksa GLB'lerden kurulur)")
    p.add_argument("--codec", default="h264", choices=["h264", "hevc10", "prores"])
    p.add_argument("--onay", action="store_true", help="agir GPU isini baslat (onaysiz yalniz tahmin verir)")
    p.add_argument("--json", action="store_true")
    for ad_ in ("ac", "glb-al"):
        p = alt.add_parser(ad_)
        p.add_argument("film")
        p.add_argument("--grup", required=True, choices=list(GRUP_ESLEME))
        p.add_argument("--ad", required=True)
        if ad_ == "ac":
            p.add_argument("--arka", action="store_true", help="arayuz acmadan ice al, disa aktar ve kapat (test/otomasyon)")
        else:
            p.add_argument("--dosya", default=None, help="varsayilan: kartin _blender_cikis/<ad>.glb dosyasi")
        p.add_argument("--json", action="store_true")
    p = alt.add_parser("donanim")
    p.add_argument("film")
    p.add_argument("--ad", required=True)
    p.add_argument("--grup", default="nesne", choices=list(GRUP_ESLEME))
    p.add_argument("--pruva", type=int, choices=(-1, 1), default=None, help="pruvanin Y isareti (bos: meshten otomatik)")
    p.add_argument("--json", action="store_true")
    p = alt.add_parser("kareler")
    p.add_argument("film")
    p.add_argument("--shot", required=True)
    p.add_argument("--seed", type=int, default=42)
    p.add_argument("--boyut", default=None, help="WxH (bos: filmin en-boy oranina gore)")
    p.add_argument("--talimat", default="", help="ozel FLUX boyama talimati (bos: plandan otomatik)")
    p.add_argument("--sahne", default="", help="istege bagli .blend sahnesi")
    p.add_argument("--json", action="store_true")
    p = alt.add_parser("floorplan")
    p.add_argument("film")
    p.add_argument("--sahne", required=True, help="sahne kimligi veya no (orn. sc01 veya 1)")
    p.add_argument("--svg", action="store_true", help="2B SVG floorplan uret (varsayilan)")
    p.add_argument("--blend", action="store_true", help="headless Blender ile .blend/.png uret")
    p.add_argument("--json", action="store_true")
    p_kaynak = alt.add_parser("kaynak")
    kaynak_alt = p_kaynak.add_subparsers(dest="saglayici", required=True)
    p_ph = kaynak_alt.add_parser("polyhaven")
    p_ph.add_argument("film", nargs="?", default=None, help="film yolu (indirme icin zorunlu, aramada opsiyonel)")
    p_ph.add_argument("--tur", choices=["hdri", "texture", "model"], default="hdri")
    p_ph.add_argument("--ara", default="", help="arama sorgusu")
    p_ph.add_argument("--kategori", default="", help="kategori filtresi")
    p_ph.add_argument("--limit", type=int, default=20, help="en fazla sonuc sayisi")
    p_ph.add_argument("--indir", default=None, help="indirilecek Poly Haven varlik kimligi")
    p_ph.add_argument("--cozunurluk", default="2k", help="cozunurluk (orn. 1k, 2k, 4k)")
    p_ph.add_argument("--json", action="store_true")
    p_prop = alt.add_parser("prop-kur")
    p_prop.add_argument("film")
    p_prop.add_argument("--ad", required=True, help="continuity.json objects icindeki nesne kimligi")
    p_prop.add_argument("--tip", choices=list(_blender_prop_plan.TIPLER), default=None, help="donel simetrik arketip (bos: tariften)")
    p_prop.add_argument("--yukseklik-m", type=float, default=None, help="metre olcusu (bos: tariften)")
    p_prop.add_argument("--json", action="store_true")
    p_set = alt.add_parser("set-kur")
    p_set.add_argument("film")
    p_set.add_argument("--mekan", required=True, help="continuity.json mekan kimligi (location_id)")
    p_set.add_argument("--json", action="store_true")
    p_sahne = alt.add_parser("sahne-kur")
    p_sahne.add_argument("film")
    g_sahne = p_sahne.add_mutually_exclusive_group(required=True)
    g_sahne.add_argument("--plan", default=None, help="shotlist.json plan kimligi (shot_id)")
    g_sahne.add_argument("--tumu", action="store_true", help="shotlist.json icindeki tum planlar icin sahne kur")
    p_sahne.add_argument("--uzerine-yaz", action="store_true", help="mevcut (el yapimi olabilir) .blend dosyasini ez")
    p_sahne.add_argument("--json", action="store_true")
    _blender_paket_cli.parser_ekle(alt)
    a = ap.parse_args(argv)
    try:
        if a.komut in _blender_paket_cli.KOMUTLAR:
            res = _blender_paket_cli.yonlendir(a, _ortak.film_yolu(a.film))
        elif a.komut == "durum":
            res = durum()
        elif a.komut == "donanim":
            res = donanim(_ortak.film_yolu(a.film), a.grup, a.ad, pruva=a.pruva)
        elif a.komut == "prop-kur":
            res = prop_kur(_ortak.film_yolu(a.film), a.ad, tip=a.tip, yukseklik_m=a.yukseklik_m)
        elif a.komut == "ac":
            res = ac(_ortak.film_yolu(a.film), a.grup, a.ad, arka=a.arka)
        elif a.komut == "glb-al":
            res = glb_al(_ortak.film_yolu(a.film), a.grup, a.ad, dosya=a.dosya)
        elif a.komut == "kareler":
            res = kareler(_ortak.film_yolu(a.film), a.shot, seed=a.seed, boyut=a.boyut,
                          talimat=a.talimat, sahne=a.sahne)
        elif a.komut == "floorplan":
            svg_bayrak = True if (a.svg or not a.blend) else False
            res = floorplan(_ortak.film_yolu(a.film), a.sahne, svg=svg_bayrak, blend=a.blend)
        elif a.komut == "set-kur":
            res = set_kur(_ortak.film_yolu(a.film), a.mekan)
        elif a.komut == "sahne-kur":
            ek = {"uzerine_yaz": True} if a.uzerine_yaz else {}
            res = sahne_kur(_ortak.film_yolu(a.film), plan=a.plan, tumu=a.tumu, **ek)
        elif a.komut == "kaynak":
            film_yolu = _ortak.film_yolu(a.film) if a.film else None
            res = kaynak_polyhaven(
                film=film_yolu,
                tur=a.tur,
                ara=a.ara,
                kategori=a.kategori,
                limit=a.limit,
                indir=a.indir,
                cozunurluk=a.cozunurluk,
            )
        else:
            res = cekim(_ortak.film_yolu(a.film), a.shot, motor=a.motor, genislik=a.genislik, yukseklik=a.yukseklik, fps=a.fps,
                        ornek=a.ornek, kare=a.kare, sahne=a.sahne, onay=a.onay, codec=a.codec)
        print(json.dumps(res, ensure_ascii=False) if a.json else json.dumps(res, ensure_ascii=False, indent=2))
    except (_polyhaven.PolyHavenHatasi, ValueError, RuntimeError) as exc:
        _ortak.hata(str(exc), 1)


if __name__ == "__main__":
    main()

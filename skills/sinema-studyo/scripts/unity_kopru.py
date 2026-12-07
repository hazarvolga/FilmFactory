#!/usr/bin/env python3
"""sinema-studyo Unity 3B koprusu (unity_kopru.py): Unity Editor batchmode cekim & GLB ice aktarma.

  unity_kopru.py durum [--json]
  unity_kopru.py cekim <film> --proje <unity_proj> --shot <id> [--sahne Assets/Scenes/Main.unity] [--json]
  unity_kopru.py glb-al <film> --dosya <yol.glb> --grup <nesne|karakter|mekan> --ad <id> [--json]
"""
import argparse
import datetime as dt
import glob
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _ortak  # noqa: E402
import _bulut_kip  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parents[3]
BRIDGE_CS = REPO_ROOT / "unity" / "FilmFactoryBridge.cs"
UNITY_HUB_GLOB = "/Applications/Unity/Hub/Editor/*/Unity.app/Contents/MacOS/Unity"
GRUP_ESLEME = {
    "nesne": ("objects", "nesne"),
    "karakter": ("characters", "karakter"),
    "mekan": ("locations", "mekan"),
}
TAKE_LOG_BASLIK = ["shot", "take", "katman", "seed", "karar", "not", "izlendi", "kapi"]


def unity_bul(hub_glob=UNITY_HUB_GLOB):
    """Kurulu Unity Editor ikilisini bulur -> (secilen_yol_veya_None, bulunan_liste)."""
    adaylar = []
    env_yol = os.environ.get("UNITY_EDITOR_PATH", "").strip()
    if env_yol and os.path.isfile(env_yol) and os.access(env_yol, os.X_OK):
        adaylar.append(env_yol)
    which_yol = shutil.which("unity") or shutil.which("Unity")
    if which_yol and which_yol not in adaylar:
        adaylar.append(which_yol)
    for yol in sorted(glob.glob(hub_glob), reverse=True):
        if os.path.isfile(yol) and os.access(yol, os.X_OK) and yol not in adaylar:
            adaylar.append(yol)
    return (adaylar[0] if adaylar else None), adaylar


def durum(hub_glob=UNITY_HUB_GLOB):
    yol, liste = unity_bul(hub_glob=hub_glob)
    return {
        "ok": bool(yol and BRIDGE_CS.is_file()),
        "unity_path": yol,
        "surumler": liste,
        "bridge_script": str(BRIDGE_CS),
        "bridge_mevcut": BRIDGE_CS.is_file(),
    }


def shot_job_hazirla(film, shot_id, sahne="", genislik=1920, yukseklik=1080, fps=24):
    """shotlist.json + continuity.json verisinden Unity batchmode icin shot_job.json uretir."""
    film = Path(film)
    sl = _ortak.json_oku(film / "03_previz" / "shotlist.json", {"shots": []}) or {"shots": []}
    shot = next((s for s in sl.get("shots") or [] if s.get("id") == shot_id), None)
    if not shot:
        raise ValueError(f"Plan bulunamadi: {shot_id}")
    out_dir = film / "04_cekim" / "unity" / shot_id
    out_dir.mkdir(parents=True, exist_ok=True)
    out_mp4 = out_dir / f"{shot_id}__unity_raw.mp4"
    job = {
        "shot_id": shot_id,
        "scene_path": str(sahne or ""),
        "output_dir": str(out_dir),
        "output_mp4": str(out_mp4),
        "width": int(genislik),
        "height": int(yukseklik),
        "fps": int(fps or sl.get("fps") or 24),
        "duration_s": float(shot.get("duration_s") or 4.0),
        "camera_size": str(shot.get("size") or "Wide shot"),
        "camera_angle": str(shot.get("angle") or "eye level"),
        "camera_move": str(shot.get("move") or "static"),
        "prompt": str(shot.get("action") or shot.get("start_state") or shot.get("notes_tr") or ""),
    }
    job_yol = out_dir / "shot_job.json"
    _ortak.json_yaz(job_yol, job)
    return job_yol, job


def _take_log_ekle(film, shot_id, take_stem, not_="unity-batchmode", katman="unity", kapi="GECTI"):
    _ortak.take_log_yaz(film, {
        "zaman": dt.datetime.now().isoformat(timespec="seconds"),
        "shot": shot_id,
        "take": take_stem,
        "katman": katman,
        "seed": "0",
        "karar": "",
        "not": not_,
        "izlendi": "",
        "kapi": kapi,
    })


def _kareleri_paketle(frames_dir, hedef_mp4, fps, codec="h264"):
    if codec == "hevc10":
        vopt = _ortak.rec709_hevc10(crf=13)
    elif codec == "prores":
        vopt = ["-c:v", "prores_ks", "-profile:v", "3", "-pix_fmt", "yuv422p10le", *_ortak.REC709_ETIKET]
    elif codec == "prores_hw":
        vopt = _ortak.rec709_prores_hw()
    else:
        vopt = _ortak.rec709_h264(crf=15)
    cmd = [
        "ffmpeg", "-v", "error", "-y",
        "-framerate", str(int(fps)),
        "-i", str(Path(frames_dir) / "frame_%05d.png"),
        "-vf", f"scale=iw:ih:{_ortak.REC709_DONUSUM}",
        *vopt,
        str(hedef_mp4),
    ]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"FFmpeg kare paketleme hatasi: {r.stderr[-600:]}")


def cekim(film, proje, shot_id, sahne="", genislik=1920, yukseklik=1080, fps=24, codec="h264", calistir=None):
    """Unity Editor batchmode ile plan ceker ve 04_cekim/takes/ + take-log.csv'ye kaydeder."""
    if calistir is None:
        _bulut_kip.yerel_yol_engelle("yerel Unity cekimi")
    film = Path(film)
    proje_yol = Path(proje).expanduser().resolve()
    if not proje_yol.is_dir():
        raise ValueError(f"Unity proje klasoru bulunamadi: {proje_yol}")
    unity_bin, _ = unity_bul()
    if calistir is None and not unity_bin:
        raise RuntimeError("Unity Editor bulunamadi (/Applications/Unity/Hub/Editor/*/Unity.app veya UNITY_EDITOR_PATH).")
    job_yol, job = shot_job_hazirla(film, shot_id, sahne=sahne, genislik=genislik, yukseklik=yukseklik, fps=fps)
    cmd = [
        unity_bin or "Unity",
        "-batchmode", "-quit",
        "-projectPath", str(proje_yol),
        "-executeMethod", "FilmFactoryBridge.RenderShot",
        "-shotJob", str(job_yol),
    ]
    if calistir is not None:
        rc, out, err = calistir(cmd, job)
    else:
        proc = subprocess.run(cmd, capture_output=True, text=True)
        rc, out, err = proc.returncode, proc.stdout, proc.stderr
    if rc != 0:
        raise RuntimeError(f"Unity batchmode basarisiz (cikis {rc}): {(err or out)[-600:]}")

    ts = dt.datetime.now().strftime("%Y%m%d_%H%M%S")
    take_stem = f"{shot_id}__unity__{ts}"
    hedef_mp4 = film / "04_cekim" / "takes" / f"{take_stem}.mp4"
    hedef_mp4.parent.mkdir(parents=True, exist_ok=True)
    raw_mp4 = Path(job["output_mp4"])
    frames_dir = Path(job["output_dir"]) / "frames"
    if raw_mp4.is_file() and raw_mp4.stat().st_size > 0:
        shutil.copy2(raw_mp4, hedef_mp4)
    elif frames_dir.is_dir() and any(frames_dir.glob("frame_*.png")):
        if codec == "h264":
            _kareleri_paketle(frames_dir, hedef_mp4, job["fps"])
        else:
            _kareleri_paketle(frames_dir, hedef_mp4, job["fps"], codec=codec)
    else:
        raise RuntimeError(f"Unity cikti uretmedi: ne {raw_mp4} ne de {frames_dir}/frame_*.png bulundu.")

    _take_log_ekle(film, shot_id, take_stem)
    return {
        "ok": True,
        "shot": shot_id,
        "take": take_stem,
        "rel_path": hedef_mp4.relative_to(film).as_posix(),
        "job_path": job_yol.relative_to(film).as_posix(),
    }


def glb_al(film, dosya, grup, ad):
    """Unity'den disa aktarilan .glb dosyasini filmin referans klasorune kopyalar ve continuity.json'a baglar."""
    if grup not in GRUP_ESLEME:
        raise ValueError(f"Gecersiz grup: {grup} (beklenen: {', '.join(GRUP_ESLEME)})")
    src = Path(dosya).expanduser().resolve()
    if not src.is_file() or src.stat().st_size == 0:
        raise ValueError(f"GLB dosyasi bulunamadi veya bos: {src}")
    if src.suffix.lower() != ".glb":
        raise ValueError(f"Dosya .glb uzantili olmali: {src.name}")
    film = Path(film)
    cont_grup, klasor = GRUP_ESLEME[grup]
    hedef = film / "01_bible" / "referans" / klasor / f"{ad}.glb"
    hedef.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, hedef)

    cont_yol = film / "continuity.json"
    cont = _ortak.json_oku(cont_yol, {}) or {}
    g_map = dict(cont.get(cont_grup) or {})
    mevcut = g_map.get(ad)
    kayit = dict(mevcut) if isinstance(mevcut, dict) else {"description": str(mevcut or ad.replace("_", " "))}
    rel = hedef.relative_to(film).as_posix()
    kayit["glb"] = rel
    kayit["kaynak_glb"] = "unity"
    kayit.pop("glb_turetildigi", None)
    kayit.setdefault("kaynak", "unity")
    g_map[ad] = kayit
    cont[cont_grup] = g_map
    _ortak.json_yaz(cont_yol, cont)
    return {"ok": True, "ad": ad, "grup": grup, "cont_grup": cont_grup, "glb": rel, "bytes": hedef.stat().st_size}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    alt = ap.add_subparsers(dest="komut", required=True)

    p = alt.add_parser("durum")
    p.add_argument("--json", action="store_true")

    p = alt.add_parser("cekim")
    p.add_argument("film")
    p.add_argument("--proje", required=True)
    p.add_argument("--shot", required=True)
    p.add_argument("--sahne", default="")
    p.add_argument("--genislik", type=int, default=1920)
    p.add_argument("--yukseklik", type=int, default=1080)
    p.add_argument("--fps", type=int, default=24)
    p.add_argument("--codec", default="h264", choices=["h264", "hevc10", "prores"])
    p.add_argument("--json", action="store_true")

    p = alt.add_parser("glb-al")
    p.add_argument("film")
    p.add_argument("--dosya", required=True)
    p.add_argument("--grup", required=True, choices=list(GRUP_ESLEME))
    p.add_argument("--ad", required=True)
    p.add_argument("--json", action="store_true")

    a = ap.parse_args(argv)
    try:
        if a.komut == "durum":
            res = durum()
        elif a.komut == "cekim":
            res = cekim(_ortak.film_yolu(a.film), a.proje, a.shot, sahne=a.sahne,
                        genislik=a.genislik, yukseklik=a.yukseklik, fps=a.fps, codec=a.codec)
        else:
            res = glb_al(_ortak.film_yolu(a.film), a.dosya, a.grup, a.ad)
        print(json.dumps(res, ensure_ascii=False) if a.json else json.dumps(res, ensure_ascii=False, indent=2))
    except (ValueError, RuntimeError) as exc:
        _ortak.hata(str(exc), 1)


if __name__ == "__main__":
    main()

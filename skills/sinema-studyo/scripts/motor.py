#!/usr/bin/env python3
"""sinema-studyo motor: engines/*.json profillerini okuyup H3 disindaki motorlarla cekim yapar.

  motor.py liste                                          profiller, dogrulanma durumu, lisans
  motor.py <film> --motor ltx-mlx [--sadece sc01_sh02] [--seed 42,7] [--dry-run]
  motor.py <film> --motor comfyui --oran 16:9

shotlist.json'da "engine": "<profil adi>" olan cekimleri ceker. Prompt, cekim_kuyrugu.py ile ayni
continuity.json kilitlerinden kurulur. Take'ler ayni adlandirmayla 04_cekim/takes/ ve take-log.csv'ye yazilir,
boylece kurgu, renk ve lisans araclari motoru ayirt etmeden calisir.

Motor koku: ~/.config/sinema-studyo/config.json -> {"motorlar": {"ltx-mlx": "/yol/mlx-video", "comfyui": "/yol/workflows"}}
"verified": false olan profillerde argv bayraklari ilk kullanimdan once --help ile dogrulanmalidir.
Desteklenen tipler: cli (argv sablonu), comfyui_api (API bicimli workflow + {{placeholder}}).
"""
import argparse
import datetime
import hashlib
import ipaddress
import json
import math
import os
import platform
import shutil
import subprocess
import sys
import time
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _kapi  # noqa: E402
import _bulut_kip  # noqa: E402
import _ortak  # noqa: E402
from _ortak import hata  # noqa: E402


def profiller():
    return {json.loads(p.read_text(encoding="utf-8"))["name"]: json.loads(p.read_text(encoding="utf-8"))
            for p in sorted(_ortak.ENGINES.glob("*.json"))}


def k_liste():
    for ad, p in profiller().items():
        lis = p.get("license", {})
        print(f"{ad:16} {'dogrulandi' if p.get('verified') else 'DOGRULANMADI'}  {p.get('type')}  "
              f"{p.get('fps')} fps  kare {p.get('frames', {}).get('rule')}  lisans: {lis.get('name', '?')}")
        print(f"{'':16} {p.get('description', '')}")


def kare_hesap(p, sure, mod):
    fr = p.get("frames", {"a": 1, "b": 0, "min": 1})
    a_, b_, mn = int(fr.get("a", 1)), int(fr.get("b", 0)), int(fr.get("min", 1))
    hedef = max(mn, round(sure * int(p.get("fps", 24))))
    k = max(0, math.ceil((hedef - b_) / a_))
    n = a_ * k + b_
    tavan = int(p.get("caps", {}).get(mod, n))
    while n > tavan and k > 0:
        k -= 1
        n = a_ * k + b_
    return max(n, mn)


def argv_kur(sablon, d):
    out = []
    for x in sablon:
        if isinstance(x, dict):
            if d.get(x.get("if")):
                out += argv_kur(x.get("args", []), d)
            continue
        out.append(str(x).format(**d))
    return out


def comfy_istek(sunucu, yol, govde=None, ham=None, ctype="application/json"):
    data = ham if ham is not None else (json.dumps(govde).encode() if govde is not None else None)
    req = urllib.request.Request(sunucu + yol, data=data, headers={"content-type": ctype} if data else {},
                                 method="POST" if data else "GET")
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def comfy_yukle(sunucu, dosya):
    sinir = uuid.uuid4().hex
    icerik = Path(dosya).read_bytes()
    govde = (f"--{sinir}\r\nContent-Disposition: form-data; name=\"image\"; filename=\"{Path(dosya).name}\"\r\n"
             f"Content-Type: image/png\r\n\r\n").encode() + icerik + f"\r\n--{sinir}--\r\n".encode()
    j = json.loads(comfy_istek(sunucu, "/upload/image", ham=govde, ctype=f"multipart/form-data; boundary={sinir}"))
    return j.get("name", Path(dosya).name)


def comfy_calistir(p, kok, d, hedef):
    sunucu = p.get("server", "http://127.0.0.1:8188").rstrip("/")
    wf_yol = Path(kok) / p.get("workflows", {}).get(d["mod"], p.get("workflow"))
    if not wf_yol.exists():
        hata(f"ComfyUI workflow yok: {wf_yol} (Save (API Format) ile disa aktar)")
    metin = wf_yol.read_text(encoding="utf-8")
    if d.get("init_image"):
        d = dict(d, init_image=comfy_yukle(sunucu, d["init_image"]))
    for k_, v in {"prompt": d["prompt"], "negative": d.get("negative", ""), "frames": d["frames"], "width": d["w"],
                  "height": d["h"], "fps": d["fps"], "seed": d["seed"], "init_image": d.get("init_image", ""),
                  "end_image": d.get("end_image", ""), "output_prefix": d["prefix"]}.items():
        metin = metin.replace("{{" + k_ + "}}", json.dumps(v)[1:-1] if isinstance(v, str) else str(v))
    pid = json.loads(comfy_istek(sunucu, "/prompt", {"prompt": json.loads(metin)}))["prompt_id"]
    while True:
        time.sleep(3)
        h = json.loads(comfy_istek(sunucu, f"/history/{pid}"))
        if pid in h:
            break
    for node in h[pid].get("outputs", {}).values():
        for anahtar in ("videos", "gifs", "images"):
            for f in node.get(anahtar, []):
                q = urllib.parse.urlencode({"filename": f["filename"], "subfolder": f.get("subfolder", ""),
                                            "type": f.get("type", "output")})
                Path(hedef).write_bytes(comfy_istek(sunucu, f"/view?{q}"))
                return 0
    hata("ComfyUI cikti uretmedi")


def _yerel_motor_mu(p):
    """cli profili yerel surectir; ComfyUI API'si yalniz loopback sunucuyu gosteriyorsa yereldir."""
    if p.get("type") == "bulut":
        return False
    if p.get("type") == "cli":
        return True
    host = (urllib.parse.urlparse(str(p.get("server") or "")).hostname or "").lower()
    if host in ("localhost", ""):
        return True
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return False
    return ip.is_loopback or ip.is_unspecified


def _bulut_cekim(a, p, film, sl, shots):
    """Ucretli bulut video motoru (omni): plan basina `bulut_motor.video_cek`; yonetmen onayi (--ucret-onayi) olmadan cekmez."""
    import bulut_motor
    prov = p["provider"]
    toplam = sum(float(s.get("duration_s") or 3) for s in shots)
    print(f"{a.motor}: {len(shots)} plan, ~{toplam:g} sn, ücretli bulut çağrısı (plan başına bir istek, KR-1 defterine yazılır).")
    if str(sl.get("aspect") or "16:9") not in ("16:9", "9:16"):
        print(f"NOT: {sl.get('aspect')} desteklenmez; 16:9 üretilir, kurguda {sl.get('aspect')} için kırpılır.")
    if a.dry_run:
        for s in shots:
            print(f"DRY-RUN {a.motor} {s['id']} {float(s.get('duration_s') or 3):g} sn")
        return
    if not a.ucret_onayi:
        hata("Ücretli bulut çekimi: yönetmen onayıyla --ucret-onayi verin (plan sayısı ve süre yukarıda).")
    if not bulut_motor.anahtar_oku(prov):
        hata(f"{prov} için API anahtarı yok: Kurulum > Bulut API'leri bölümünden ekleyin.")
    for s in shots:
        try:
            r = bulut_motor.video_cek(film, s["id"], prov, sure_sn=float(s.get("duration_s") or 3))
        except (RuntimeError, ValueError) as e:
            hata(f"{s['id']}: {e}")
        print(f"{s['id']} -> {r['rel_path']} (take {r['take']})")


def main():
    if len(sys.argv) > 1 and sys.argv[1] == "liste":
        return k_liste()
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("film")
    ap.add_argument("--motor", required=True)
    ap.add_argument("--sadece")
    ap.add_argument("--seed")
    ap.add_argument("--oran", default="16:9", help="profil size.defaults anahtari")
    ap.add_argument("--katman", default="taslak", help="take adindaki katman etiketi")
    ap.add_argument("--kapi-atla", metavar="GEREKCE", help="kapiyi yonetmenin acik gerekcesiyle atla; onaylar.json ve durum raporuna yazilir")
    ap.add_argument("--ucret-onayi", action="store_true", help="ucretli bulut motorlari (omni) icin yonetmen onayi")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    pr = profiller()
    if a.motor not in pr:
        hata(f"profil yok: {a.motor} (var olanlar: {', '.join(pr)})")
    p = pr[a.motor]
    if a.motor == "videoturko-h3":
        hata("H3 icin cekim_kuyrugu.py kullan (bolge kapisi, katmanlar ve kalite kapisi orada).")
    import cekim_kuyrugu as ck
    film = _ortak.film_yolu(a.film)
    sl = _ortak.json_oku(film / "03_previz" / "shotlist.json")
    _kapi.uygula(film, "BRIEF", _kapi.brief_sorunu(film), a.dry_run, a.kapi_atla, f"motor {a.motor}")
    _kapi.uygula(film, "STORYBOARD", _kapi.storyboard_sorunu(film), a.dry_run, a.kapi_atla, f"motor {a.motor}")
    cont = _ortak.json_oku(film / "continuity.json")
    shots = [s for s in sl.get("shots", []) if s.get("engine") == a.motor]
    if a.sadece:
        ids = {x.strip() for x in a.sadece.split(",")}
        shots = [s for s in shots if s["id"] in ids]
    secili = {s["id"] for s in shots}
    _kapi.uygula(film, "NIYET", _kapi.niyet_sorunu(film, secili), a.dry_run, a.kapi_atla, f"motor {a.motor}",
                 en_az=_kapi.NIYET_SURUM)
    _kapi.uygula(film, "BITIS KARESI", _kapi.bitis_karesi_sorunu(film, secili), a.dry_run, a.kapi_atla,
                 f"motor {a.motor}", en_az=_kapi.NIYET_SURUM)
    if not shots:
        print(f"engine={a.motor} cekim yok.")
        return
    if p.get("type") == "bulut":
        return _bulut_cekim(a, p, film, sl, shots)
    if not p.get("verified"):
        print(f"UYARI: {a.motor} profili DOGRULANMADI: {p.get('verify_hint', 'argv bayraklarini --help ile kontrol et')}")
    lis = p.get("license", {})
    print(f"Lisans: {lis.get('name', '?')} | ticari: {lis.get('commercial', 'kontrol et')} | {lis.get('doc', '')}")
    os_ad = {"Darwin": "darwin", "Linux": "linux", "Windows": "windows"}.get(platform.system(), "any")
    kok = (_ortak.ayarlar().get("motorlar") or {}).get(a.motor) or os.environ.get(f"MOTOR_{a.motor.upper().replace('-', '_')}")
    if not kok and not a.dry_run:
        hata(f"{a.motor} koku tanimsiz: config.json -> motorlar.{a.motor} veya MOTOR_{a.motor.upper().replace('-', '_')}")
    w, h = p.get("size", {}).get("defaults", {}).get(a.oran, [1280, 720])
    fps = int(p.get("fps", 24))
    takes = film / "04_cekim" / "takes"
    prm = film / "04_cekim" / "prompts"
    for s in shots:
        mod = "i2v" if s.get("keyframe") else "t2v"
        kare = kare_hesap(p, float(s.get("duration_s") or 3), mod)
        prompt = ck.prompt_kur(s, cont)
        if not p.get("native_audio") or not p.get("prompt", {}).get("audio_sentence", True):
            prompt = prompt.split(" Audio:")[0]
        ph = hashlib.sha1(prompt.encode()).hexdigest()[:7]
        seeds = [int(x) for x in a.seed.split(",")] if a.seed else (s.get("seeds") or [42])
        for seed in seeds:
            take = f"{s['id']}__{a.motor}-{a.katman}__s{seed}__p{ph}"
            hedef = takes / f"{take}.mp4"
            d = {"prompt": prompt, "prompt_file": str(prm / f"{take}.txt"), "frames": kare, "w": w, "h": h, "fps": fps,
                 "seed": seed, "output": str(hedef), "init_image": str(film / s["keyframe"]) if s.get("keyframe") else "",
                 "engine_root": kok or "<motor koku>", "vt_root": str(_ortak.vt_root()), "mod": mod, "prefix": take,
                 "negative": p.get("prompt", {}).get("negative_default", ""), "tam_metal": "1"}
            print(f"- {s['id']} seed {seed}: {kare} kare ({kare / fps:.2f} sn) {w}x{h} {mod} -> {hedef.name}")
            if hedef.exists():
                print("  var, atlandi")
                continue
            if p.get("type") == "cli":
                kom = p.get("commands", {}).get(os_ad) or p.get("commands", {}).get("any")
                if not kom and a.dry_run and p.get("commands"):
                    os_ = next(iter(p["commands"]))
                    print(f"  (bu isletim sisteminde komut yok; {os_} tanimi gosteriliyor)")
                    kom = p["commands"][os_]
                if not kom:
                    hata(f"{a.motor}: {os_ad} icin komut tanimi yok")
                argv = argv_kur(kom["argv"], d)
                print("  $ " + " ".join(argv))
            else:
                print(f"  ComfyUI {p.get('server')} workflow={p.get('workflows', {}).get(mod, p.get('workflow'))}")
            if a.dry_run:
                continue
            if _yerel_motor_mu(p):
                _bulut_kip.yerel_yol_engelle(f"yerel video motoru ({a.motor})")  # prompt/take dosyasina dokunmadan once
            prm.mkdir(parents=True, exist_ok=True)
            takes.mkdir(parents=True, exist_ok=True)
            Path(d["prompt_file"]).write_text(prompt, encoding="utf-8")
            t0 = time.time()
            if p.get("type") == "cli":
                env = dict(os.environ, **{k_: v.format(**d) for k_, v in kom.get("env", {}).items()})
                r = subprocess.run(argv, cwd=kom.get("cwd", "{engine_root}").format(**d), env=env)
                kod = r.returncode
                if kod == 0 and not hedef.exists() and kom.get("output", {}).get("discover"):
                    kl = Path(kom["output"]["discover"].format(**d))
                    yeni = sorted(kl.rglob("*.mp4"), key=lambda x: x.stat().st_mtime)
                    if yeni:
                        shutil.copy(yeni[-1], hedef)
            else:
                kod = comfy_calistir(p, kok, d, hedef)
            sure = time.time() - t0
            if kod != 0 or not hedef.exists():
                print(f"  HATA: motor cikis kodu {kod}, cikti yok")
                continue
            n = _ortak.ffprobe_kare(hedef)
            ck.take_log_yaz(film, {"zaman": datetime.datetime.now().isoformat(timespec="seconds"), "shot": s["id"],
                                   "katman": a.katman, "genislik": w, "yukseklik": h, "kare": n, "seed": seed,
                                   "prompt_hash": ph, "baslangic_karesi": s.get("keyframe") or "",
                                   "sure_sn": round(sure, 1), "kapi": "YOK", "take": take, "karar": "",
                                   "not": f"motor={a.motor}; kalite kapisi yok, paftaya bak"})
            subprocess.run([sys.executable, str(_ortak.SCRIPTS / "frames.py"), "sheet", str(hedef), "-o",
                            str(film / "04_cekim" / "sheets" / f"{take}.jpg")], capture_output=True)
            print(f"  tamam: {n} kare, {sure:.0f} sn [olculdu]. Pafta: 04_cekim/sheets/{take}.jpg")


if __name__ == "__main__":
    main()

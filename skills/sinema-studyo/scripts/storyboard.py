#!/usr/bin/env python3
"""sinema-studyo storyboard: gorsel storyboard tahtasi ve animatic (ffmpeg).

  storyboard.py tahta    <film> [--sutun 3] [--sayfa 9]      03_previz/storyboard_p1.png ... (onay kapisi icin)
  storyboard.py animatic <film> [--muzik 06_ses/muzik/temp.wav] [--zoom 1.06]
                                                             03_previz/animatic/animatic-vN.mp4 (shotlist sureleri)

Her plan icin gorsel: shotlist 'keyframe' > 03_previz/keyframes/<id>__*.png (en yeni) > bos kare.
Alt yazi: id, oncelik, sure, plan olcegi / aci / hareket, amac. Keyframe yoksa once:
  mlx_medya.py gorsel --film <film> --shot <id> --katman taslak
"""
import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _metin  # noqa: E402
import _ortak  # noqa: E402
from _ortak import hata  # noqa: E402

W, ALT = 640, 120                 # hucre genisligi ve alt serit; yukseklik filmin en-boy oranindan
BASLIK_Y, ALT_Y = 10, 40          # hucre alt seridinde iki yazi satirinin dikey konumu (piksel)
ANIM_W, ANIM_H, ANIM_YAZI_Y = 1280, 720, 672


def gorsel(film, s):
    if s.get("keyframe") and (film / s["keyframe"]).exists():
        return film / s["keyframe"]
    kf = sorted((film / "03_previz" / "keyframes").glob(f"{s['id']}__*.png"), key=lambda p: p.stat().st_mtime)
    return kf[-1] if kf else None


def ff(cmd):
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", *cmd], capture_output=True, text=True)
    if r.returncode:
        hata("ffmpeg: " + r.stderr[-600:])


def hucre_yuksekligi(sl):
    """Shotlist en-boy oranina gore hucre gorsel yuksekligi (16:9 -> 360, 21:9 -> 274; cift sayi)."""
    kw, kh = _ortak.kare_boyutu(sl.get("aspect") or "16:9")
    return int(round(W * kh / kw / 2) * 2)


def hucre_metni(s):
    """Hucre alt seridinin yazisi: olcek/aci/hareket, amac, surekli notu; niyet kartinda asil an varsa o cumle de."""
    asil_an = ((s.get("niyet") or {}).get("asil_an") or "").strip()
    return "\n".join(x for x in [", ".join(v for v in [s.get("size"), s.get("angle"), s.get("move")] if v),
                                 (s.get("purpose") or "")[:80], (s.get("continuity_note") or "")[:80],
                                 f"asıl an: {asil_an}"[:80] if asil_an else ""] if x)


def hucre(film, s, i, tmp, H):
    """Tek storyboard hucresi: kare + alt serit (id/oncelik/sure sari, olcek/amac beyaz)."""
    img = gorsel(film, s)
    bas = f"{i:02d}  {s['id']}  [{s.get('priority', '')}]  {s.get('duration_s', '?')} sn  {s.get('engine', 'h3')}"
    alt = hucre_metni(s)
    p1 = _metin.png(bas, tmp / f"b{i}.png", W - 24, 28, boy=20, renk="yellow")
    p2 = _metin.png(alt or "-", tmp / f"a{i}.png", W - 24, ALT - ALT_Y, boy=16)
    out = tmp / f"h{i:03d}.png"
    if img:
        giris = ["-i", str(img)]
        taban = f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},pad={W}:{H + ALT}:0:0:color=0x111111[b0]"
        ekler = []
    else:
        giris = ["-f", "lavfi", "-i", f"color=c=0x333333:s={W}x{H + ALT}:d=1"]
        taban = f"[0:v]drawbox=x=0:y={H}:w={W}:h={ALT}:color=0x111111:t=fill[b0]"
        ekler = [(_metin.png("KEYFRAME YOK", tmp / f"y{i}.png", W, H, boy=28, renk="0x888888",
                             hiza="center", dikey="center"), 0, 0)]
    ekler += [(p1, 12, H + BASLIK_Y), (p2, 12, H + ALT_Y)]
    girdi, vf = bindirme_grafi(giris, taban, ekler)
    ff([*girdi, "-filter_complex", vf, "-map", "[o]", "-frames:v", "1", str(out)])
    return out, bool(img)


def bindirme_grafi(giris, taban, ekler):
    """taban etiketi [b0] olan filtre zincirine PNG katmanlarini sirayla bindirir; cikis [o]."""
    girdi = list(giris)
    parca = [taban]
    for k, (png, x, y) in enumerate(ekler, 1):
        girdi += ["-i", str(png)]
        hedef = "o" if k == len(ekler) else f"b{k}"
        parca.append(f"[b{k - 1}][{k}:v]overlay={x}:{y}[{hedef}]")
    if not ekler:
        parca[0] = parca[0].replace("[b0]", "[o]")
    return girdi, ";".join(parca)


def k_tahta(a):
    film = _ortak.film_yolu(a.film)
    sl = _ortak.json_oku(film / "03_previz" / "shotlist.json")
    shots = sl.get("shots", [])
    if not shots:
        hata("shotlist bos")
    tmp = Path(tempfile.mkdtemp(prefix="sb_"))
    H = hucre_yuksekligi(sl)
    hucreler, eksik = [], []
    for i, s in enumerate(shots, 1):
        h, var = hucre(film, s, i, tmp, H)
        hucreler.append(h)
        if not var:
            eksik.append(s["id"])
    sayfalar = []
    for p in range(0, len(hucreler), a.sayfa):
        grup = hucreler[p:p + a.sayfa]
        while len(grup) % a.sutun:
            bos = tmp / f"bos{len(grup)}_{p}.png"
            ff(["-f", "lavfi", "-i", f"color=c=0x000000:s={W}x{H + ALT}:d=1", "-frames:v", "1", str(bos)])
            grup.append(bos)
        satir = len(grup) // a.sutun
        girdi = sum((["-i", str(g)] for g in grup), [])
        yer = "|".join(f"{(k % a.sutun) * W}_{(k // a.sutun) * (H + ALT)}" for k in range(len(grup)))
        out = film / "03_previz" / f"storyboard_p{p // a.sayfa + 1}.png"
        ff([*girdi, "-filter_complex", "".join(f"[{k}:v]" for k in range(len(grup))) +
            f"xstack=inputs={len(grup)}:layout={yer}[o]" if len(grup) > 1 else "[0:v]null[o]",
            "-map", "[o]", "-frames:v", "1", str(out)])
        sayfalar.append(out)
        _ = satir
    for x in sayfalar:
        print(f"tahta: {x}")
    if eksik:
        print(f"Keyframe'i olmayan {len(eksik)} plan (gri): {', '.join(eksik)}")
    import _gramer
    _gramer.yazdir(_gramer.olcek_uyarilari(shots) + _gramer.coverage_uyarilari(shots))
    print("Kapi: tahtayi yonetmene goster; onay olmadan video cekimine gecme (SKILL.md, asama 4).")


def k_animatic(a):
    film = _ortak.film_yolu(a.film)
    sl = _ortak.json_oku(film / "03_previz" / "shotlist.json")
    fps = int(sl.get("fps", 24))
    tmp = Path(tempfile.mkdtemp(prefix="anim_"))
    parcalar = []
    for i, s in enumerate(sl.get("shots", []), 1):
        sure = float(s.get("duration_s") or 3)
        n = max(1, round(sure * fps))
        img = gorsel(film, s)
        yazi = _metin.png(f"{s['id']}  {sure} sn  {s.get('move', '')}", tmp / f"t{i}.png", ANIM_W - 40, 40,
                          boy=24, renk="yellow")
        out = tmp / f"p{i:03d}.mp4"
        if img:
            giris = ["-loop", "1", "-i", str(img)]
            taban = (f"[0:v]scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,"
                     f"zoompan=z='1+({a.zoom}-1)*on/{n}':d={n}:s={ANIM_W}x{ANIM_H}:fps={fps}[b0]")
        else:
            giris = ["-f", "lavfi", "-i", f"color=c=0x333333:s={ANIM_W}x{ANIM_H}:r={fps}"]
            taban = "[0:v]null[b0]"
        girdi, vf = bindirme_grafi(giris, taban, [(yazi, 20, ANIM_YAZI_Y)])
        ff([*girdi, "-filter_complex", vf, "-map", "[o]", "-frames:v", str(n), "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-r", str(fps), str(out)])
        parcalar.append(out)
    liste = tmp / "liste.txt"
    liste.write_text("".join(f"file '{p}'\n" for p in parcalar), encoding="utf-8")
    kl = film / "03_previz" / "animatic"
    kl.mkdir(parents=True, exist_ok=True)
    v = 1
    while (kl / f"animatic-v{v}.mp4").exists():
        v += 1
    out = kl / f"animatic-v{v}.mp4"
    muz = ["-i", str(film / a.muzik)] if a.muzik else []
    audio = []
    if muz:
        audio = ["-map", "1:a:0", "-c:a", "aac", "-shortest"]
        if a.muzik_baslangic is not None:
            delay_ms = round(max(0, a.muzik_baslangic) * 1000)
            audio += ["-af", f"adelay={delay_ms}:all=1,apad"]
    ff(["-f", "concat", "-safe", "0", "-i", str(liste), *muz, "-map", "0:v", *audio, "-c:v", "copy", str(out)])
    print(f"animatic: {out} ({len(parcalar)} plan)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    alt = ap.add_subparsers(dest="komut", required=True)
    p = alt.add_parser("tahta"); p.add_argument("film"); p.add_argument("--sutun", type=int, default=3)
    p.add_argument("--sayfa", type=int, default=9)
    p = alt.add_parser("animatic"); p.add_argument("film"); p.add_argument("--muzik"); p.add_argument("--muzik-baslangic", type=float); p.add_argument("--zoom", type=float, default=1.06)
    a = ap.parse_args()
    {"tahta": k_tahta, "animatic": k_animatic}[a.komut](a)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""sinema-studyo sosyal: dikey/kare yeniden cerceveleme, kisa kesimler, guvenli alan kontrolu.

  sosyal.py cerceve <video> --oran 9:16|4:5|1:1 [--mod izle|merkez|bulanik] [--film F] -o out.mp4
        izle   : plan basina goruntu agirlik merkezini bulur, kirpmayi o plana sabitler (planda kayma yok)
        merkez : ortadan kirpar
        bulanik: tum kadraj ortada, arka plan bulanik dolgu (yatay icerik icin guvenli)
        --film  : video bu filmin kaba kurgusuysa kesme noktalari edit.json'dan alinir (yoksa sahne tespiti)
  sosyal.py kisa <film> --sure 15|30|6 [--oran 9:16] [--mod izle] [--muzik 06_ses/muzik/MX_tam.wav]
        oncelikli planlardan (HERO > ESSENTIAL > ...) sureye sigan kronolojik kesim: 05_kurgu/edit_<sure>s.json,
        kaba kurgu ve 08_teslim/sosyal/<slug>_<sure>s_<oran>.mp4
  sosyal.py guvenli <video> --platform reels|tiktok|shorts [--at 2.0] -o kontrol.png
        platform arayuzunun kapattigi bolgeleri isaretler (yaklasik degerler [tahmin]; guncel platforma bak)

  sosyal.py hesaplar | durum | taslak <film> --hesap N [--kind K] [--gercek --onay]   (Sosyal Merkez'e TASLAK; varsayilan dry-run; yayinlamaz)

Platform dosyasi icin son adim: finish.py export <mp4> -o <ad> --preset instagram_reels|tiktok|youtube_1080
"""
import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _ortak  # noqa: E402
from _ortak import hata, json_oku, json_yaz  # noqa: E402

ORAN = {"9:16": (1080, 1920), "4:5": (1080, 1350), "1:1": (1080, 1080), "16:9": (1920, 1080)}
ONCELIK = {"HERO": 0, "ESSENTIAL": 1, "SUPPORT": 2, "RECOVERY": 3, "OPTIONAL": 4}
# (ust, alt, sag) piksel, 1080x1920 uzerinde [tahmin, 2026]
GUVENLI = {"reels": (220, 420, 120), "tiktok": (150, 400, 140), "shorts": (120, 330, 110)}


def probe(v):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                        "stream=width,height:format=duration", "-of", "json", str(v)], capture_output=True, text=True)
    j = json.loads(r.stdout)
    return int(j["streams"][0]["width"]), int(j["streams"][0]["height"]), float(j["format"]["duration"])


def sahne_kesmeleri(v, esik=0.3):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(v), "-vf", f"select='gt(scene,{esik})',showinfo", "-f", "null", "-"],
                       capture_output=True, text=True)
    out = []
    for satir in r.stderr.splitlines():
        if "pts_time:" in satir:
            try:
                out.append(float(satir.split("pts_time:")[1].split()[0]))
            except ValueError:
                pass
    return out


def agirlik_x(v, bas, son, w_kucuk=320):
    """Plandaki goruntu detayinin yatay agirlik merkezi (0-1). Kenar enerjisi + hafif merkez yanliligi."""
    import numpy as np
    W, H, _ = probe(v)
    h_k = int(round(H * w_kucuk / W / 2) * 2)
    r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{bas:.3f}", "-t", f"{max(0.2, son - bas):.3f}", "-i", str(v),
                        "-vf", f"fps=3,scale={w_kucuk}:{h_k},format=gray", "-f", "rawvideo", "-"], capture_output=True)
    kare = np.frombuffer(r.stdout, dtype=np.uint8)
    n = len(kare) // (w_kucuk * h_k)
    if n == 0:
        return 0.5
    kare = kare[: n * w_kucuk * h_k].reshape(n, h_k, w_kucuk).astype(np.float32)
    gx = np.abs(np.diff(kare, axis=2))
    hareket = np.abs(np.diff(kare, axis=0)).mean(axis=0) if n > 1 else np.zeros((h_k, w_kucuk))
    enerji = gx.mean(axis=(0, 1))
    enerji = np.concatenate([enerji, enerji[-1:]])
    enerji = enerji + 2.0 * hareket.mean(axis=0)
    xs = np.arange(w_kucuk) / (w_kucuk - 1)
    yanlilik = np.exp(-((xs - 0.5) ** 2) / 0.18)
    a = enerji * yanlilik
    return float((a * xs).sum() / (a.sum() + 1e-9))


def k_cerceve(a, video=None, cikti=None):
    video = video or a.video
    cikti = cikti or a.o
    if a.oran not in ORAN:
        hata(f"oran: {', '.join(ORAN)}")
    tw, th = ORAN[a.oran]
    W, H, sure = probe(video)
    if a.mod == "bulanik":
        vf = (f"[0:v]scale=iw:ih:{_ortak.REC709_DONUSUM},split=2[a][b];[a]scale={tw}:{th}:force_original_aspect_ratio=increase,crop={tw}:{th},boxblur=30:3,"
              f"eq=brightness=-0.08[bg];[b]scale={tw}:-2[fg];[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1[v]")
        sonuc = {"mod": "bulanik"}
    else:
        cw = int(round(H * tw / th / 2) * 2)
        if cw > W:
            hata("kaynak hedef orandan daha dar; --mod bulanik kullan")
        if a.mod == "merkez":
            dilimler = [(0.0, sure, 0.5)]
        else:
            if getattr(a, "film", None):
                kes, _ = _ortak.kesmeler(_ortak.film_yolu(a.film))
                sinirlar = [k[0] for k in kes][1:]
            else:
                sinirlar = sahne_kesmeleri(video)
            noktalar = [0.0] + [x for x in sinirlar if 0.2 < x < sure - 0.2] + [sure]
            dilimler = [(b, s, agirlik_x(video, b, s)) for b, s in zip(noktalar, noktalar[1:]) if s - b > 0.05]
        parca, et = [], []
        for i, (b, s, x) in enumerate(dilimler):
            px = int(min(max(0, x * W - cw / 2), W - cw))
            parca.append(f"[0:v]trim=start={b:.4f}:end={s:.4f},setpts=PTS-STARTPTS,crop={cw}:{H}:{px}:0,"
                         f"scale={tw}:{th}:flags=lanczos:{_ortak.REC709_DONUSUM},setsar=1[p{i}]")
            et.append(f"[p{i}]")
        vf = ";".join(parca) + ";" + "".join(et) + f"concat=n={len(et)}:v=1:a=0[v]"
        sonuc = {"mod": a.mod, "planlar": [{"bas": round(b, 2), "son": round(s, 2), "merkez_x": round(x, 3)} for b, s, x in dilimler]}
    Path(cikti).parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(video), "-filter_complex", vf, "-map", "[v]", "-map", "0:a?",
                        *_ortak.rec709_h264(17), "-c:a", "aac",
                        "-b:a", "256k", "-movflags", "+faststart", str(cikti)], capture_output=True, text=True)
    if r.returncode:
        hata("cerceveleme basarisiz: " + r.stderr[-600:])
    print(json.dumps({"cikti": str(cikti), "oran": a.oran, **sonuc}, ensure_ascii=False, indent=1))


def k_kisa(a):
    film = _ortak.film_yolu(a.film)
    ed = _ortak.edit_oku(film)
    sl = json_oku(film / "03_previz" / "shotlist.json", {"shots": []})
    onc = {s["id"]: ONCELIK.get(str(s.get("priority", "SUPPORT")).upper(), 2) for s in sl.get("shots", [])}
    kes, fps = _ortak.kesmeler(film, ed)
    klipler = list(zip(ed["klipler"], kes))
    if not klipler:
        hata("edit.json bos")
    hedef = float(a.sure)
    min_plan = 0.8 if hedef <= 10 else 1.2
    zorunlu = {0, len(klipler) - 1}
    sira = sorted(range(len(klipler)), key=lambda i: (i not in zorunlu, onc.get(klipler[i][1][2], 2), -(klipler[i][1][1] - klipler[i][1][0])))
    secim, toplam = [], 0.0
    for i in sira:
        uz = klipler[i][1][1] - klipler[i][1][0]
        if toplam + min(uz, min_plan) > hedef and i not in zorunlu:
            continue
        secim.append(i)
        toplam += min(uz, max(min_plan, uz))
        if toplam >= hedef and zorunlu <= set(secim):
            break
    secim.sort()
    uzunluk = {i: klipler[i][1][1] - klipler[i][1][0] for i in secim}
    olcek = min(1.0, hedef / sum(uzunluk.values()))
    yeni = []
    for i in secim:
        k, (bas, son, shot) = klipler[i]
        giris = int(k.get("giris", 0))
        tam = round((son - bas) * fps)
        n = max(round(min_plan * fps), round(tam * olcek))
        orta = giris + (tam - n) // 2  # planin ortasini al: aksiyon genelde ortada
        yeni.append({**k, "giris": orta, "cikis": orta + n})
    gercek = sum(x["cikis"] - x["giris"] for x in yeni) / fps
    ek = dict(ed, klipler=yeni, baslik=f"{ed.get('baslik', film.name)} {int(hedef)}s")
    muzik = a.muzik or ("06_ses/muzik/MX_tam.wav" if (film / "06_ses/muzik/MX_tam.wav").exists() else None)
    ek["ses"] = [{"dosya": muzik, "at": 0, "rol": "music", "sure": round(gercek, 3), "fade_out": min(1.5, gercek / 6)}] if muzik else []
    ek["klip_sesi_db"] = -12 if muzik else 0
    yol = film / "05_kurgu" / f"edit_{int(hedef)}s.json"
    json_yaz(yol, ek)
    print(f"{yol.name}: {len(yeni)} plan, {gercek:.2f} sn (hedef {hedef}). Planlar: {', '.join(klipler[i][1][2] for i in secim)}")
    r = subprocess.run([sys.executable, str(_ortak.SCRIPTS / "kurgu_cikar.py"), str(film), "--edit", str(yol)],
                       capture_output=True, text=True)
    if r.returncode:
        hata("kurgu basarisiz: " + (r.stdout + r.stderr)[-800:])
    rough = sorted((film / "05_kurgu" / "rough").glob(f"{film.name}_rough_{int(hedef)}s_v*.mp4"), key=lambda p: p.stat().st_mtime)[-1]
    out = film / "08_teslim" / "sosyal" / f"{film.name}_{int(hedef)}s_{a.oran.replace(':', 'x')}.mp4"
    if a.oran == "16:9":
        out.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(rough), "-c", "copy", str(out)], check=True)
        print(f"kisa kesim: {out}")
    else:
        a.film = str(film)
        a_ed = argparse.Namespace(oran=a.oran, mod=a.mod, film=None)
        k_cerceve(a_ed, rough, out)
    print("Kontrol: muzik kesimi duz; Music-First ise 'vurus snap' ile planlari vurusa oturt. Son kartta logo/CTA icin: bitir card + join.")


def k_guvenli(a):
    if a.platform not in GUVENLI:
        hata(f"platform: {', '.join(GUVENLI)}")
    W, H, _ = probe(a.video)
    u, alt, sag = GUVENLI[a.platform]
    sx, sy = W / 1080, H / 1920
    vf = (f"drawbox=x=0:y=0:w=iw:h={int(u * sy)}:color=red@0.35:t=fill,"
          f"drawbox=x=0:y=ih-{int(alt * sy)}:w=iw:h={int(alt * sy)}:color=red@0.35:t=fill,"
          f"drawbox=x=iw-{int(sag * sx)}:y=0:w={int(sag * sx)}:h=ih:color=red@0.25:t=fill")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(a.at), "-i", a.video, "-vf", vf, "-frames:v", "1", a.o], check=True)
    print(f"{a.o}: kirmizi alanlar {a.platform} arayuzunun ortusu [tahmin]. Yazi, yuz ve logo kirmiziya girmemeli.")


def main():
    if sys.argv[1:2] in (["hesaplar"], ["durum"], ["taslak"]):      # Sosyal Merkez taslak koprusu (F8), yalniz taslak
        import _sosyal_merkez
        return _sosyal_merkez.cli(sys.argv[1:])
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    alt = ap.add_subparsers(dest="komut", required=True)
    p = alt.add_parser("cerceve"); p.add_argument("video"); p.add_argument("--oran", default="9:16")
    p.add_argument("--mod", choices=["izle", "merkez", "bulanik"], default="izle"); p.add_argument("--film")
    p.add_argument("-o", required=True)
    p = alt.add_parser("kisa"); p.add_argument("film"); p.add_argument("--sure", type=float, default=15)
    p.add_argument("--oran", default="9:16"); p.add_argument("--mod", choices=["izle", "merkez", "bulanik"], default="izle")
    p.add_argument("--muzik")
    p = alt.add_parser("guvenli"); p.add_argument("video"); p.add_argument("--platform", default="reels")
    p.add_argument("--at", type=float, default=1.0); p.add_argument("-o", required=True)
    a = ap.parse_args()
    {"cerceve": k_cerceve, "kisa": k_kisa, "guvenli": k_guvenli}[a.komut](a)


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""sinema-studyo dinamik kurgu: kliplerin heyecanli anlarini olcer, muzik vurusuna gore hizlanan kesmeler kurar.

AI klipleri genelde yavas ve sabit uretilir. Dinamizmi kurgu kurar:
  1) her klibin hareket egrisi olculur (kare farki + parlaklik sicramasi); bir sekans tek parca degil bir AN HAVUZUDUR:
     ayni klipten cakismayan bircok an farkli yerlerde kullanilir, kullanilan an tekrar secilmez,
  2) kesme noktalari muzigin vuruslarindan ve fragman yapisindan gelir (kurulum yavas, montaj hizlanir),
  3) dusuk enerjili planlar kuruluma, yuksek enerjililer montaja gider,
  4) dijital kamera hareketi eklenir: itme (punch-in), sarsinti, beyaz flas, glitch, hiz degisimi, karartma + darbe.

  dinamik.py hareket <film>                       05_kurgu/hareket.json: klip basina hareket egrisi ve tepe anlari
  dinamik.py anlar <film> [--her-klip 6] [--uzunluk 0.8]
        her sekanstan cakismayan an adaylarini cikarir (hareketli + sakin), 05_kurgu/anlar.json ve anlar.png paftasi.
        anlar.json'da bir ana "favori": true, "yasak": true veya "duygu": ["korku", "sok"] yazarsan fragman/ritim buna uyar.
        Kurgucu rolu: ajan paftayi Read ile acar, her ani duygusuna gore etiketler, yonetmen onaylar.
        Duygular: sakinlik, merak, tekinsizlik, gerilim, korku, sok, aksiyon, umut, huzun, cozum
  dinamik.py fragman <film> [--muzik 06_ses/muzik/MX_tam.wav | --beats beats.json | --bpm 100]
                     [--sure 60] [--yapi fragman|teaser|aksiyon] [--kartlar "BU KIS|HICBIR SEY YALNIZ DEGIL|GECE"]
                     [--stil murch|schoonmaker|kahn|menke|lee-smith|sixel|walker|machliss|allen|eisenstein]
                     [--sirali] [--oran 16:9] [--seed 1] [--dry-run]
        -> 05_kurgu/fragman/<slug>_fragman_vN.mp4, fragman_plan.json, edit_fragman.json (Resolve icin duz kesmeler)
  dinamik.py ritim <film> [--muzik ...] [--kesme 2]
        mevcut edit.json sirasini korur; her klibi en hareketli penceresinden alir ve kesmeleri vurusa oturtur
        -> 05_kurgu/edit_ritim.json (sonra: kurgu_cikar.py <film> --edit 05_kurgu/edit_ritim.json)

Hikaye bagi (varsayilan): her bolum hikayedeki kendi konumuna yakin sahnelerden secer (kurulum bastan, gerilim
ortadan, montaj ikinci yaridan agirlikli) ve bolum icindeki anlar hikaye sirasina dizilir; kesme uzunluklari vurus
katlari oldugu icin kesmeler muzikte kalir. --serbest: hikaye sirasini birak, yalniz enerji + duygu.
--sirali: edit.json sirasini birebir izler (yalniz pencere ve sure degisir).
"""
import argparse
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _metin  # noqa: E402
import _ortak
from _ses_zaman import hareket_tepesi, olay_yeniden_yerlestir, ses_yeniden_yerlestir  # noqa: E402
from _ortak import hata, json_oku, json_yaz  # noqa: E402

ANALIZ_FPS = 12
ORAN = {"16:9": (1920, 1080), "2.39:1": (1920, 804), "9:16": (1080, 1920), "1:1": (1080, 1080)}

# bolumlerin istedigi duygular (anlar.json "duygu" etiketleriyle eslesir)
DUYGU = {"kurulum": {"sakinlik", "merak", "tekinsizlik"}, "gerilim": {"gerilim", "tekinsizlik", "merak"},
         "montaj": {"korku", "sok", "aksiyon", "gerilim"}, "dugme": {"sok", "korku"}}
# kurgucu stilleri (references/kurgucu-stilleri.md). carpan: kesme uzunlugu; efekt: montaj/gerilim efekt havuzu;
# oran: efekt olasiligi; duygu: duygu etiketi bonusu; hikaye: hikaye bagi agirligi; montaj_hedef: montaj enerji hedefi;
# paralel: montajda hikayenin iki yarisini sirayla kes; carpisma: montajda yuksek/dusuk enerjiyi donusumlu kes
STIL = {
    "fragman-evi": dict(carpan=1.0, efekt=None, oran=1.0, duygu=0.6, hikaye=1.0, montaj_hedef=0.95, darbe=True),
    "murch": dict(carpan=1.3, efekt=["itme"], oran=0.2, duygu=1.2, hikaye=1.3, montaj_hedef=0.8, darbe=True),
    "schoonmaker": dict(carpan=0.9, efekt=["dondur", "flas", "itme"], oran=0.6, duygu=0.6, hikaye=1.0, montaj_hedef=0.9, darbe=True),
    "kahn": dict(carpan=1.4, efekt=["itme"], oran=0.3, duygu=0.8, hikaye=1.5, montaj_hedef=0.85, darbe=True),
    "menke": dict(carpan=1.2, efekt=["dondur"], oran=0.2, duygu=0.8, hikaye=0.3, montaj_hedef=0.85, darbe=False),
    "lee-smith": dict(carpan=0.9, efekt=["itme", "sarsinti"], oran=0.5, duygu=0.6, hikaye=1.0, montaj_hedef=0.95, darbe=True, paralel=True),
    "sixel": dict(carpan=0.6, efekt=["sarsinti", "itme"], oran=0.7, duygu=0.5, hikaye=0.8, montaj_hedef=1.0, darbe=True),
    "walker": dict(carpan=2.0, efekt=[], oran=0.0, duygu=1.0, hikaye=1.2, montaj_hedef=0.6, darbe=True),
    "machliss": dict(carpan=1.0, efekt=["flas"], oran=0.3, duygu=0.5, hikaye=1.0, montaj_hedef=0.95, darbe=True, vurus_kilidi=True),
    "allen": dict(carpan=0.8, efekt=["glitch", "flas"], oran=0.5, duygu=0.6, hikaye=0.8, montaj_hedef=0.95, darbe=True),
    "eisenstein": dict(carpan=0.8, efekt=["flas"], oran=0.2, duygu=0.8, hikaye=0.2, montaj_hedef=0.95, darbe=False, carpisma=True),
    "godard": dict(carpan=0.7, efekt=["flas"], oran=0.35, duygu=0.6, hikaye=0.4, montaj_hedef=0.85, darbe=False),
    "tarkovsky": dict(carpan=2.5, efekt=[], oran=0.0, duygu=1.1, hikaye=1.3, montaj_hedef=0.45, darbe=False),
    "kurosawa": dict(carpan=0.85, efekt=["itme", "sarsinti"], oran=0.55, duygu=0.7, hikaye=1.2, montaj_hedef=0.95, darbe=True),
}
# bolum: (ad, bas_oran, son_oran, kesme_vurus_bas, kesme_vurus_son, hedef_enerji 0-1, hiz, efektler)
YAPI = {
    "fragman": [("kurulum", 0.00, 0.26, 4, 4, 0.25, 1.0, []),
                ("gerilim", 0.26, 0.52, 2, 2, 0.5, 1.0, ["itme"]),
                ("karartma", 0.52, 0.56, 0, 0, 0, 1.0, ["darbe"]),
                ("montaj", 0.56, 0.88, 1, 0.5, 0.95, 1.15, ["sarsinti", "flas", "itme", "glitch"]),
                ("sessizlik", 0.88, 0.92, 0, 0, 0, 1.0, ["darbe"]),
                ("dugme", 0.92, 1.00, 99, 99, 0.7, 1.0, ["flas"])],
    "teaser": [("kurulum", 0.00, 0.45, 4, 4, 0.2, 1.0, []),
               ("karartma", 0.45, 0.50, 0, 0, 0, 1.0, ["darbe"]),
               ("montaj", 0.50, 0.85, 2, 1, 0.85, 1.1, ["flas", "glitch", "itme"]),
               ("sessizlik", 0.85, 0.90, 0, 0, 0, 1.0, []),
               ("dugme", 0.90, 1.00, 99, 99, 0.6, 1.0, ["flas"])],
    "aksiyon": [("kurulum", 0.00, 0.15, 2, 2, 0.4, 1.0, ["itme"]),
                ("montaj", 0.15, 0.80, 1, 0.5, 1.0, 1.2, ["sarsinti", "flas", "itme", "glitch"]),
                ("karartma", 0.80, 0.84, 0, 0, 0, 1.0, ["darbe"]),
                ("dugme", 0.84, 1.00, 99, 99, 0.8, 1.0, ["sarsinti"])],
}


# ------------------------------------------------------------------ hareket olcumu
def egri(video):
    import numpy as np
    w, h = 160, 90
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-vf", f"fps={ANALIZ_FPS},scale={w}:{h},format=gray",
                          "-f", "rawvideo", "-"], capture_output=True).stdout
    n = len(raw) // (w * h)
    if n < 2:
        return [0.0] * max(n, 1)
    f = np.frombuffer(raw[: n * w * h], dtype=np.uint8).reshape(n, h, w).astype(np.float32)
    fark = np.abs(np.diff(f, axis=0)).mean(axis=(1, 2))
    parlak = np.abs(np.diff(f.mean(axis=(1, 2))))
    e = fark + 1.5 * parlak
    e = np.concatenate([[e[0]], e])
    return [round(float(x), 3) for x in e]


def klipler(film):
    """edit.json klipleri (yoksa SECILDI take'ler) -> [{shot, yol, giris_kare, cikis_kare, fps}]"""
    log = _ortak.take_log(film)
    ed = _ortak.json_oku(film / "05_kurgu" / "edit.json", {"klipler": []})
    fps = int(ed.get("fps", 24))
    out = []
    kaynak = ed.get("klipler") or [{"shot": r["shot"]} for r in log if r.get("karar", "").upper() == "SECILDI"]
    for k in kaynak:
        take = Path(k["take"]).stem if k.get("take") else _ortak.secili_take(log, k["shot"])
        if not take:
            continue
        yol = film / (k["take"] if k.get("take") else f"04_cekim/takes/{take}.mp4")
        if not yol.exists():
            continue
        n = _ortak.ffprobe_kare(yol)
        out.append({"shot": k["shot"], "yol": yol, "giris": int(k.get("giris", 0)), "cikis": int(k.get("cikis", n)),
                    "toplam": n, "fps": fps})
    return out


def k_hareket(a):
    film = _ortak.film_yolu(a.film)
    ks = klipler(film)
    if not ks:
        hata("klip yok: edit.json klipleri veya take-log SECILDI")
    veri = {}
    print(f"{'plan':14} {'ort':>6} {'tepe':>6} {'tepe_sn':>7}  {'sure':>5}")
    for k in ks:
        e = egri(k["yol"])
        tepe = max(range(len(e)), key=lambda i: e[i])
        veri[str(k["yol"].relative_to(film))] = {"shot": k["shot"], "egri": e, "analiz_fps": ANALIZ_FPS,
                                                 "ortalama": round(sum(e) / len(e), 3), "tepe_sn": round(tepe / ANALIZ_FPS, 2)}
        print(f"{k['shot']:14} {sum(e) / len(e):6.2f} {e[tepe]:6.2f} {tepe / ANALIZ_FPS:7.2f}  {len(e) / ANALIZ_FPS:5.1f}")
    json_yaz(film / "05_kurgu" / "hareket.json", veri)
    dusuk = [v["shot"] for v in veri.values() if v["ortalama"] < 1.0]
    if dusuk:
        print(f"\nNeredeyse durgun planlar ({len(dusuk)}): {', '.join(dusuk)}. Kurguda kisa tut, itme/sarsinti ekle "
              "veya daha hareketli promptla yeniden cek (references/dinamik-kurgu.md §2).")


def hareket_yukle(film, ks):
    p = film / "05_kurgu" / "hareket.json"
    veri = json_oku(p, {}) if p.exists() else {}
    for k in ks:
        anahtar = str(k["yol"].relative_to(film))
        if anahtar not in veri:
            e = egri(k["yol"])
            veri[anahtar] = {"shot": k["shot"], "egri": e, "analiz_fps": ANALIZ_FPS, "ortalama": round(sum(e) / len(e), 3)}
        k["egri"] = veri[anahtar]["egri"]
    json_yaz(p, veri)
    tum = [x for k in ks for x in k["egri"]]
    ust = sorted(tum)[int(len(tum) * 0.95)] if tum else 1
    for k in ks:
        k["norm"] = [min(1.0, x / max(ust, 1e-6)) for x in k["egri"]]
    return ks


def cakisma(a0, a1, araliklar):
    return max([max(0.0, min(a1, b1) - max(a0, b0)) for b0, b1 in araliklar] or [0.0])


def pencere(k, sure_sn, hedef, kullanilan=(), tercih=None, duygular=None, yalniz_etiketli=False, duygu_bonus=0.6):
    """Klip icinde sure_sn uzunlugunda pencere: kullanilmis anlarla en fazla %20 cakisir, yasak anlara girmez,
    favori anlara bonus alir. hedef>=0.8 -> en yuksek enerji, aksi halde hedefe en yakin. Donus (bas_sn, ort) | (None, 0)."""
    e = k["norm"]
    tercih = tercih or {}
    bas_i = int(k["giris"] / k["fps"] * ANALIZ_FPS)
    son_i = min(len(e), int(k["cikis"] / k["fps"] * ANALIZ_FPS))
    n = max(1, int(round(sure_sn * ANALIZ_FPS)))
    if son_i - bas_i < n:
        n = max(1, son_i - bas_i)
    pref = [0.0]
    for x in e:
        pref.append(pref[-1] + x)
    en, en_t, en_ort = None, None, 0
    for i in range(bas_i, son_i - n + 1):
        a0, a1 = i / ANALIZ_FPS, (i + n) / ANALIZ_FPS
        if cakisma(a0, a1, kullanilan) > 0.2 * (a1 - a0):
            continue
        if cakisma(a0, a1, tercih.get("yasak", [])) > 0:
            continue
        ort = (pref[i + n] - pref[i]) / n
        puan = ort if hedef >= 0.8 else -abs(ort - hedef)
        if cakisma(a0, a1, tercih.get("favori", [])) >= 0.5 * (a1 - a0):
            puan += 0.3
        if duygular is not None:
            uyan = [ar for d_, ars in tercih.get("duygu", {}).items() if d_ in duygular for ar in ars]
            etiketli = cakisma(a0, a1, uyan) >= 0.5 * (a1 - a0)
            if yalniz_etiketli and not etiketli:
                continue
            if etiketli:
                puan += duygu_bonus
        if en is None or puan > en:
            en, en_t, en_ort = puan, i, ort
    if en_t is None:
        return None, 0
    return en_t / ANALIZ_FPS, en_ort


def tercih_yukle(film):
    p = film / "05_kurgu" / "anlar.json"
    out = {}
    if p.exists():
        for yol, v in json_oku(p).items():
            duygu = {}
            for x in v.get("anlar", []):
                for d_ in x.get("duygu", []) or []:
                    duygu.setdefault(d_.lower().replace("ş", "s").replace("ö", "o").replace("ü", "u"), []).append([x["bas"], x["son"]])
            out[yol] = {"favori": [[x["bas"], x["son"]] for x in v.get("anlar", []) if x.get("favori")],
                        "yasak": [[x["bas"], x["son"]] for x in v.get("anlar", []) if x.get("yasak")], "duygu": duygu}
    return out


def k_anlar(a):
    film = _ortak.film_yolu(a.film)
    ks = hareket_yukle(film, klipler(film))
    p = film / "05_kurgu" / "anlar.json"
    eski = json_oku(p, {}) if p.exists() else {}
    veri, kareler = {}, []
    for k in ks:
        anahtar = str(k["yol"].relative_to(film))
        isaret = {(round(x["bas"], 2)): x for x in eski.get(anahtar, {}).get("anlar", [])}
        kul, anlar = [], []
        for hedef, tur in ((1.0, "hareketli"), (0.15, "sakin")):
            adet = a.her_klip - (a.her_klip // 3) if tur == "hareketli" else a.her_klip // 3
            for _ in range(adet):
                bas, ort = pencere(k, a.uzunluk, hedef, kul)
                if bas is None:
                    break
                kul.append((bas, bas + a.uzunluk))
                x = {"bas": round(bas, 2), "son": round(bas + a.uzunluk, 2), "enerji": round(ort, 2), "tur": tur}
                onceki = isaret.get(round(bas, 2), {})
                x.update({kk: onceki[kk] for kk in ("favori", "yasak", "not", "duygu") if kk in onceki})
                anlar.append(x)
        anlar.sort(key=lambda x: x["bas"])
        veri[anahtar] = {"shot": k["shot"], "anlar": anlar}
        for x in anlar:
            kareler.append((k, x))
    json_yaz(p, veri)
    # pafta: her an icin orta kare + etiket
    tmp = Path(tempfile.mkdtemp(prefix="anlar_"))
    fnt = _ortak.font()
    hucre = []
    for j, (k, x) in enumerate(kareler):
        out = tmp / f"h{j:03d}.png"
        etiket = (f"{k['shot']} @{x['bas']:.1f}s  e={x['enerji']:.2f}  {x['tur']}"
                  + ("  FAV" if x.get("favori") else "") + ("  YASAK" if x.get("yasak") else "")
                  + (f"  [{','.join(x['duygu'])}]" if x.get("duygu") else ""))
        etk = _metin.png(etiket, tmp / f"t{j}.png", 378, 22, boy=14, font_dosyasi=fnt)
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{(x['bas'] + x['son']) / 2:.3f}", "-i", str(k["yol"]),
                            "-i", str(etk), "-frames:v", "1", "-filter_complex",
                            "[0:v]scale=384:216:force_original_aspect_ratio=increase,crop=384:216,"
                            "pad=384:244:0:0:color=0x111111[b];[b][1:v]overlay=6:220[o]", "-map", "[o]", str(out)],
                           capture_output=True, text=True)
        if r.returncode or not out.exists():
            print(f"UYARI: an karesi alinamadi ({k['shot']} @{x['bas']:.1f}s): {r.stderr[-200:]}", file=sys.stderr)
            continue
        hucre.append(out)
    sutun = 4
    satirlar = []
    for r in range(0, len(hucre), sutun):
        grup = hucre[r:r + sutun]
        while len(grup) < sutun:
            bos = tmp / f"bos{r}_{len(grup)}.png"
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=black:s=384x244", "-frames:v", "1",
                            str(bos)], capture_output=True)
            grup.append(bos)
        so = tmp / f"satir{r}.png"
        subprocess.run(["ffmpeg", "-v", "error", "-y", *sum((["-i", str(g)] for g in grup), []), "-filter_complex",
                        "".join(f"[{i}:v]" for i in range(sutun)) + f"hstack=inputs={sutun}", str(so)], capture_output=True)
        satirlar.append(so)
    pafta = film / "05_kurgu" / "anlar.png"
    if len(satirlar) == 1:
        shutil.copy(satirlar[0], pafta)
    elif satirlar:
        subprocess.run(["ffmpeg", "-v", "error", "-y", *sum((["-i", str(g)] for g in satirlar), []), "-filter_complex",
                        "".join(f"[{i}:v]" for i in range(len(satirlar))) + f"vstack=inputs={len(satirlar)}", str(pafta)],
                       capture_output=True)
    shutil.rmtree(tmp, ignore_errors=True)
    toplam = sum(len(v["anlar"]) for v in veri.values())
    print(f"{toplam} an, {len(veri)} sekans -> {p.name}, pafta: {pafta}")
    for v in veri.values():
        print(f"  {v['shot']:14} " + "  ".join(f"{x['bas']:.1f}s({x['enerji']:.2f})" for x in v["anlar"]))
    print("Ajan: paftayi Read ile ac; deformasyonlu/bozuk anlari anlar.json'da \"yasak\": true, guclu anlari \"favori\": true yap.")


# ------------------------------------------------------------------ vuruslar ve plan
def vuruslar(film, a, sure):
    if a.beats:
        b = json_oku(film / a.beats if not Path(a.beats).exists() else a.beats)
        return b["beats"], b.get("bpm")
    if a.muzik:
        m = film / a.muzik if not Path(a.muzik).exists() else Path(a.muzik)
        out = Path(tempfile.mkdtemp()) / "beats.json"
        subprocess.run([sys.executable, str(_ortak.SCRIPTS / "beats.py"), "analyze", str(m), "-o", str(out)],
                       capture_output=True, check=True)
        b = json.loads(out.read_text())
        return b["beats"], b.get("bpm")
    bpm = a.bpm or 100
    return [i * 60 / bpm for i in range(int(sure * bpm / 60) + 2)], bpm


def plan_kur(a, ks, beats, sure):
    rnd = random.Random(a.seed)
    yapi = YAPI[a.yapi]
    st = STIL[getattr(a, "stil", "fragman-evi")]
    beat = (beats[-1] - beats[0]) / max(1, len(beats) - 1) if len(beats) > 1 else 0.6
    kullanildi = {}
    araliklar = {i: [] for i in range(len(ks))}
    tercih = getattr(a, "_tercih", {})
    etiket_var = any(v.get("duygu") for v in tercih.values())
    if not etiket_var:
        print("  not: anlarda duygu etiketi yok; secim yalniz hareket enerjisine gore (dinamik.py anlar + etiketleme onerilir)")
    plan, sira_i = [], 0
    sirali = sorted(range(len(ks)), key=lambda i: i)
    for ad, b0, b1, kv0, kv1, hedef, hiz, efekt in yapi:
        t0, t1 = b0 * sure, b1 * sure
        if kv0 == 0:
            plan.append({"tur": "siyah", "bolum": ad, "sure": round(t1 - t0, 3), "efekt": efekt})
            continue
        t = t0
        onceki_ef = None
        if ad == "montaj":
            hedef = st["montaj_hedef"]
        if st["efekt"] is not None and ad in ("montaj", "gerilim"):
            efekt = list(st["efekt"])
        if not st.get("darbe", True):
            efekt = [x for x in efekt if x != "darbe"]
        sayac = 0
        while t < t1 - 0.2:
            ilerleme = (t - t0) / max(t1 - t0, 1e-6)
            kv = (kv0 + (kv1 - kv0) * ilerleme) * (1 if kv0 >= 99 else st["carpan"])
            if st.get("vurus_kilidi") and kv < 99:
                kv = max(1, round(kv))
            hedef_an = hedef
            if st.get("carpisma") and ad == "montaj":
                hedef_an = 0.95 if sayac % 2 == 0 else 0.2
            sayac += 1
            hedef_son = t1 if kv >= 99 else t + kv * beat
            sonraki = min([b for b in beats if b >= hedef_son - beat * 0.25] or [hedef_son])
            d = max(0.25, min(t1, sonraki) - t)
            if t1 - (t + d) < 0.3:
                d = t1 - t
            adaylar = sirali if a.sirali else list(range(len(ks)))
            def ara(i):
                tr = tercih.get(str(ks[i]["yol"].relative_to(a._film)), {})
                return pencere(ks[i], d * hiz, hedef_an, araliklar[i], tr, DUYGU.get(ad) if etiket_var else None,
                               a.yalniz_etiketli and etiket_var, st["duygu"])
            if a.sirali:
                i = adaylar[sira_i % len(adaylar)]
                sira_i += 1
                bas, ort = ara(i)
            else:
                en = None
                for j in adaylar:
                    b_, o_ = ara(j)
                    if b_ is None:
                        continue
                    pu = (o_ if hedef_an >= 0.8 else -abs(o_ - hedef_an)) - 0.12 * kullanildi.get(j, 0) + rnd.random() * 0.04
                    if not a.serbest and len(ks) > 1:
                        konum = j / (len(ks) - 1)
                        hedef_konum = {"kurulum": 0.15, "gerilim": 0.45, "montaj": 0.65, "dugme": 0.9}.get(ad, (b0 + b1) / 2)
                        pu -= st["hikaye"] * (0.25 if ad == "montaj" else 0.6) * abs(konum - hedef_konum)
                    if en is None or pu > en[0]:
                        en = (pu, j, b_, o_)
                if en is None:
                    araliklar = {j: [] for j in range(len(ks))}  # havuz bitti: anlar yeniden kullanilabilir
                    print("  not: tum anlar kullanildi, havuz sifirlandi (daha fazla cekim veya daha kisa fragman)")
                    i = rnd.randrange(len(ks))
                    bas, ort = ara(i)
                else:
                    _, i, bas, ort = en
            if bas is None:
                bas, ort = ks[i]["giris"] / ks[i]["fps"], 0
            kullanildi[i] = kullanildi.get(i, 0) + 1
            araliklar[i].append((bas, bas + d * hiz))
            sec = [x for x in efekt if x != "darbe" and x != onceki_ef]
            ef = []
            if ad == "montaj" and sec and rnd.random() < st["oran"]:
                ef = [rnd.choice(sec)]
                if rnd.random() < 0.3 * st["oran"] and "flas" in (st["efekt"] or ["flas"]):
                    ef.append("flas")
            elif ad in ("gerilim",) and sec and rnd.random() < 0.5 * st["oran"]:
                ef = [rnd.choice(sec)]
            elif ad == "dugme":
                ef = list(efekt)
            onceki_ef = ef[0] if ef else None
            plan.append({"tur": "klip", "bolum": ad, "shot": ks[i]["shot"], "dosya": str(ks[i]["yol"]), "hikaye": i,
                         "kaynak_bas": round(bas, 3), "sure": round(d, 3), "hiz": hiz, "enerji": round(ort, 2),
                         "efekt": sorted(set(ef))})
            t += d
    if (not a.serbest and not a.sirali) and st["hikaye"] >= 0.5:
        # bolum icinde hikaye sirasina diz; slot sureleri (vurus katlari) yerinde kalir, icerik yer degistirir
        out, i = [], 0
        while i < len(plan):
            j = i
            while j < len(plan) and plan[j]["tur"] == "klip" and plan[j]["bolum"] == plan[i]["bolum"]:
                j += 1
            if j == i:
                out.append(plan[i]); i += 1; continue
            grup = plan[i:j]
            sureler = [(g["sure"], g["efekt"]) for g in grup]
            icerik = sorted(grup, key=lambda g: (g["hikaye"], g["kaynak_bas"]))
            if st.get("paralel") and grup[0]["bolum"] == "montaj" and len(icerik) > 3:
                yari = len(icerik) // 2
                a_, b_ = icerik[:yari], icerik[yari:]
                icerik = [x for ikili in zip(a_, b_) for x in ikili] + a_[len(b_):] + b_[len(a_):]
            for (sr, ef), g in zip(sureler, icerik):
                ks_i = ks[g["hikaye"]]
                # icerigin kendi penceresini koru; sure degistiyse pencereyi ortala
                orta = g["kaynak_bas"] + g["sure"] * g["hiz"] / 2
                yeni_bas = max(ks_i["giris"] / ks_i["fps"], min(orta - sr * g["hiz"] / 2,
                                                                  ks_i["cikis"] / ks_i["fps"] - sr * g["hiz"]))
                out.append({**g, "sure": sr, "efekt": ef, "kaynak_bas": round(yeni_bas, 3)})
            i = j
        plan = out
    return plan


def kart_ekle(plan, kartlar):
    if not kartlar:
        return plan
    metinler = [x.strip() for x in kartlar.split("|") if x.strip()]
    out, j = [], 0
    for p in plan:
        out.append(p)
        if p["tur"] == "siyah" and j < len(metinler) - 1:
            out.append({"tur": "kart", "metin": metinler[j], "sure": 1.6, "bolum": p["bolum"], "efekt": []})
            j += 1
    if metinler:
        out.append({"tur": "kart", "metin": metinler[-1], "sure": 2.5, "bolum": "baslik", "efekt": ["darbe"]})
    return out


# ------------------------------------------------------------------ render
def segment_vf(p, W, H, fps):
    n = max(1, round(p["sure"] * fps))
    vf = [f"setpts=PTS/{p['hiz']}" if p.get("hiz", 1) != 1 else "null",
          f"scale={W}:{H}:force_original_aspect_ratio=increase:{_ortak.REC709_DONUSUM},crop={W}:{H},setsar=1,fps={fps}"]
    for ef in p["efekt"]:
        if ef == "itme":
            vf.append(f"zoompan=z='1+0.14*on/{n}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s={W}x{H}:fps={fps}")
        elif ef == "sarsinti":
            vf.append(f"crop=iw*0.92:ih*0.92:x='(iw-ow)/2+sin(t*47)*iw*0.025':y='(ih-oh)/2+cos(t*39)*ih*0.025',scale={W}:{H}")
        elif ef == "glitch":
            vf.append("rgbashift=rh=12:bh=-12:enable='lt(t,0.14)',noise=alls=35:allf=t:enable='lt(t,0.14)'")
        elif ef == "flas":
            vf.append("fade=t=in:st=0:d=0.12:color=white")
        elif ef == "dondur":
            yarim = max(1, int(n * 0.55))
            vf.append(f"trim=end_frame={yarim},tpad=stop_mode=clone:stop_duration={(n - yarim) / fps + 0.1:.3f}")
    vf.append(f"trim=end_frame={n},setpts=PTS-STARTPTS,format=yuv420p")
    return ",".join(vf), n


def k_fragman(a):
    film = _ortak.film_yolu(a.film)
    ks = klipler(film)
    if not ks:
        hata("klip yok: once cekim + SECILDI veya edit.json")
    hareket_yukle(film, ks)
    sure = float(a.sure)
    if a.muzik and not a.sure_verildi:
        m = film / a.muzik if not Path(a.muzik).exists() else Path(a.muzik)
        sure = _ortak.ffprobe_sure(m) or sure
    beats, bpm = vuruslar(film, a, sure)
    a._film, a._tercih = film, tercih_yukle(film)
    plan = kart_ekle(plan_kur(a, ks, beats, sure), a.kartlar)
    W, H = ORAN[a.oran]
    fps = ks[0]["fps"]
    kl = film / "05_kurgu" / "fragman"
    kl.mkdir(parents=True, exist_ok=True)
    print(f"{a.yapi} / stil {a.stil}: {sure:.1f} sn, {bpm and round(bpm, 1)} BPM, {sum(1 for p in plan if p['tur'] == 'klip')} kesme")
    t = 0.0
    for p in plan:
        etiket = (f"{p['shot']}@{p['kaynak_bas']:.1f}s" if p.get("shot") else None) or p.get("metin") or "siyah"
        print(f"  {t:6.2f}  {p['bolum']:9} {p['tur']:5} {p['sure']:5.2f}s  {etiket:16} {','.join(p['efekt'])}")
        t += p["sure"]
    json_yaz(kl / "fragman_plan.json", {"yapi": a.yapi, "stil": a.stil, "sure": sure, "bpm": bpm, "plan": plan})
    # Resolve icin duz kesmeler (efektsiz)
    ed = {"fps": fps, "baslik": f"{film.name} fragman", "cozunurluk": [W, H], "klip_sesi_db": None,
          "klipler": [{"shot": p["shot"], "take": str(Path(p["dosya"]).relative_to(film)),
                       "giris": round(p["kaynak_bas"] * fps), "cikis": round((p["kaynak_bas"] + p["sure"] * p["hiz"]) * fps)}
                      for p in plan if p["tur"] == "klip"],
          "ses": [{"dosya": a.muzik, "at": 0, "rol": "music"}] if a.muzik else []}
    json_yaz(film / "05_kurgu" / "edit_fragman.json", ed)
    if a.dry_run:
        return
    tmp = Path(tempfile.mkdtemp(prefix="fragman_"))
    parcalar, darbeler, t = [], [], 0.0
    fnt = _ortak.font("baslik")
    for i, p in enumerate(plan):
        out = tmp / f"{i:03d}.mp4"
        n = max(1, round(p["sure"] * fps))
        if p["tur"] == "klip":
            vf, n = segment_vf(p, W, H, fps)
            cmd = ["-ss", f"{p['kaynak_bas']:.3f}", "-i", p["dosya"], "-vf", vf, "-frames:v", str(n), "-an"]
        elif p["tur"] == "siyah":
            cmd = ["-f", "lavfi", "-i", f"color=c=black:s={W}x{H}:r={fps}", "-frames:v", str(n)]
        else:
            kart = _metin.png(p["metin"], tmp / f"k{i}.png", W, H, boy=int(H * 0.07), hiza="center", dikey="center",
                              font_dosyasi=fnt)
            cmd = ["-f", "lavfi", "-i", f"color=c=black:s={W}x{H}:r={fps}", "-i", str(kart), "-filter_complex",
                   f"[0:v][1:v]overlay=0:0,fade=t=in:st=0:d=0.25,fade=t=out:st={max(0, p['sure'] - 0.3):.2f}:d=0.3[o]",
                   "-map", "[o]", "-frames:v", str(n)]
        if "darbe" in p["efekt"]:
            darbeler.append(t)
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", *cmd, *_ortak.rec709_h264(16, "fast"),
                            "-r", str(fps), str(out)], capture_output=True, text=True)
        if r.returncode:
            hata(f"segment {i} basarisiz: {r.stderr[-500:]}")
        parcalar.append(out)
        t += n / fps
    liste = tmp / "liste.txt"
    liste.write_text("".join(f"file '{p}'\n" for p in parcalar), encoding="utf-8")
    v = 1
    while (kl / f"{film.name}_fragman_v{v}.mp4").exists():
        v += 1
    cikti = kl / f"{film.name}_fragman_v{v}.mp4"
    ses_in, fc = [], []
    if a.muzik:
        m = film / a.muzik if not Path(a.muzik).exists() else Path(a.muzik)
        ses_in = ["-i", str(m)]
        fc.append(f"[1:a]atrim=0:{t:.3f},afade=t=out:st={max(0, t - 1.0):.3f}:d=1[mz]")
        kaynaklar = ["[mz]"]
    else:
        kaynaklar = []
    for j, dt in enumerate(darbeler):
        ms = int(dt * 1000)
        fc.append(f"aevalsrc='0.9*sin(2*PI*(42+30*exp(-6*t))*t)*exp(-3.2*t)':s=48000:d=2.5,"
                  f"aformat=channel_layouts=stereo,adelay={ms}|{ms}[d{j}]")
        kaynaklar.append(f"[d{j}]")
    if kaynaklar:
        fc.append("".join(kaynaklar) + f"amix=inputs={len(kaynaklar)}:normalize=0:duration=longest,atrim=0:{t:.3f}[a]")
        ses_map = ["-filter_complex", ";".join(fc), "-map", "0:v", "-map", "[a]", "-c:a", "aac", "-b:a", "320k"]
    else:
        ses_map = ["-map", "0:v"]
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(liste), *ses_in, *ses_map,
                        "-c:v", "copy", *_ortak.REC709_ETIKET, "-movflags", "+faststart", str(cikti)], capture_output=True, text=True)
    if r.returncode:
        hata("birlestirme basarisiz: " + r.stderr[-600:])
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"\nfragman: {cikti} ({t:.2f} sn). Plan: 05_kurgu/fragman/fragman_plan.json; duz kesmeler: edit_fragman.json")
    print("Kontrol: izle; sikici kesme varsa --seed degistir, durgun plan cok cikiyorsa hareket.json'a bak.")


def vurus_izgarasi(beats, beat, bitis):
    """Vurus listesini zaman cizelgesinin basina (0) dogru ve `bitis` sonrasina uzatir: muzigin ilk vurusu 0'dan sonra
    baslasa bile (giris bolumu) kesmeler ayni vurus grid'ine oturabilir."""
    if not beats or beat <= 0:
        return list(beats)
    baslangic = beats[0] - int(beats[0] / beat) * beat
    n = int((max(bitis, beats[-1]) - baslangic) / beat) + 2
    return [round(baslangic + i * beat, 6) for i in range(n)]


def kesme_hedefi(t, uz, hedef_d, izgara):
    """t'den baslayan klip icin kesme zamani: klibe (t+0.4 .. t+uz) sigan vuruslardan istenen sureye en yakini;
    sigan vurus yoksa klibin sonu. Klibi vurusa kadar uzatmaz (klip bitince baska vurusa kayma olmaz)."""
    adaylar = [b for b in izgara if t + 0.4 <= b <= t + uz + 1e-9]
    if not adaylar:
        return round(t + uz, 6)
    return min(adaylar, key=lambda b: abs(b - (t + hedef_d)))


def kare_penceresi(bas, d, fps, alt, ust):
    """Saniye penceresini kareye cevirir; klibin [alt, ust] araliginin disina tasmaz (sure korunur, kayar)."""
    uzunluk = round(d * fps)
    giris = round(bas * fps)
    cikis = giris + uzunluk
    if cikis > ust:
        cikis = ust
        giris = max(alt, cikis - uzunluk)
    return max(alt, giris), cikis


def k_ritim(a):
    film = _ortak.film_yolu(a.film)
    ed = _ortak.edit_oku(film)
    ks = hareket_yukle(film, klipler(film))
    sure = sum((k["cikis"] - k["giris"]) / k["fps"] for k in ks)
    beats, bpm = vuruslar(film, a, sure)
    beat = (beats[-1] - beats[0]) / max(1, len(beats) - 1) if len(beats) > 1 else 0.6
    kesme = a.kesme * (STIL[a.stil]["carpan"] if getattr(a, "stil", None) else 1.0)  # stil: kesme uzunlugu carpani
    yeni, t = [], 0.0
    eski_sureler, yeni_sureler, tepeler, harita = [], [], [], {}
    izgara = vurus_izgarasi(beats, beat, sum((k["cikis"] - k["giris"]) / k["fps"] for k in ks) + 10)
    for k, eski in zip(ks, ed["klipler"]):
        uz = (k["cikis"] - k["giris"]) / k["fps"]
        vurus = max(1, round(min(uz, kesme * 2 * beat) / beat))
        bitis = kesme_hedefi(t, uz, vurus * beat, izgara)
        d = max(0.4, min(uz, bitis - t))
        d = round(d * k["fps"]) / k["fps"]   # kare sinirina yuvarla; t kareye gore ilerler, hata birikmez
        bas, _ = pencere(k, d, 1.0, (), tercih_yukle(film).get(str(k["yol"].relative_to(film))))
        bas = bas if bas is not None else k["giris"] / k["fps"]
        g, c = kare_penceresi(bas, d, k["fps"], k["giris"], k["cikis"])
        yeni.append({**eski, "giris": g, "cikis": c})
        if eski.get("take"):
            harita.setdefault(eski["take"], (t, g / k["fps"], c / k["fps"]))
        eski_sureler.append(uz)
        yeni_sureler.append((c - g) / k["fps"])
        tepeler.append(hareket_tepesi(k["egri"], ANALIZ_FPS, g / k["fps"], c / k["fps"]))
        t += d
    ed["klipler"] = yeni
    ses = ed.get("ses") or []
    # goruntu olayina bagli efektler yeni pencereye olay anina gore, digerleri oransal tasinir
    ed["ses"] = (ses_yeniden_yerlestir([x for x in ses if not x.get("olay")], eski_sureler, yeni_sureler, tepeler=tepeler)
                 + olay_yeniden_yerlestir([x for x in ses if x.get("olay")], harita))
    if sum(yeni_sureler) < 0.85 * sum(eski_sureler):
        print(f"  uyari: ritim kurgusu duz kurgudan kisa ({sum(yeni_sureler):.1f} sn, duz {sum(eski_sureler):.1f} sn); "
              f"brief sure hedefini kontrol edin")
    if a.muzik:
        ed["ses"] = [s for s in ed.get("ses", []) if s.get("rol") != "music"] + [{"dosya": a.muzik, "at": 0, "rol": "music"}]
    json_yaz(film / "05_kurgu" / "edit_ritim.json", ed)
    print(f"edit_ritim.json: {len(yeni)} klip, {t:.2f} sn, {bpm and round(bpm, 1)} BPM. "
          f"Siradaki: kurgu_cikar.py {film} --edit 05_kurgu/edit_ritim.json")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    alt = ap.add_subparsers(dest="komut", required=True)
    p = alt.add_parser("hareket"); p.add_argument("film")
    p = alt.add_parser("anlar"); p.add_argument("film"); p.add_argument("--her-klip", type=int, default=6)
    p.add_argument("--uzunluk", type=float, default=0.8)
    for ad in ("fragman", "ritim"):
        p = alt.add_parser(ad); p.add_argument("film"); p.add_argument("--muzik"); p.add_argument("--beats")
        p.add_argument("--bpm", type=float); p.add_argument("--seed", type=int, default=1)
        if ad == "fragman":
            p.add_argument("--sure", type=float); p.add_argument("--yapi", choices=list(YAPI), default="fragman")
            p.add_argument("--kartlar"); p.add_argument("--sirali", action="store_true")
            p.add_argument("--serbest", action="store_true", help="hikaye sirasini gozetme")
            p.add_argument("--stil", choices=list(STIL), default="fragman-evi",
                           help="kurgucu stili (references/kurgucu-stilleri.md)")
            p.add_argument("--yalniz-etiketli", action="store_true", help="yalniz bolumun duygusuyla etiketli anlari kullan")
            p.add_argument("--oran", choices=list(ORAN), default="16:9"); p.add_argument("--dry-run", action="store_true")
        else:
            p.add_argument("--kesme", type=float, default=2, help="klip basina hedef vurus sayisi")
            p.add_argument("--stil", choices=list(STIL), help="kurgucu stili: kesme uzunlugunu stilin carpaniyla olcekler")
    a = ap.parse_args()
    if a.komut == "fragman":
        a.sure_verildi = a.sure is not None
        a.sure = a.sure or 60
    {"hareket": k_hareket, "anlar": k_anlar, "fragman": k_fragman, "ritim": k_ritim}[a.komut](a)


if __name__ == "__main__":
    main()

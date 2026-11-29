#!/usr/bin/env python3
"""sinema-studyo besteci: resme gore film muzigi (yalniz ACE-Step ile seslendirme).

Ilke: notalari ve zamanlamayi ajan yazar (score_plan.json), sesi ACE-Step giydirir.

  besteci.py spot      <film>                         edit.json kesmelerinden 06_ses/cue_sheet.json iskeleti (sahne basina cue)
  besteci.py tempo     <film> [--cue 1M1] [--bpm-min 60 --bpm-max 140 --tolerans-kare 1]
                                                      hit point'leri olcu basina oturtan tempo + olcu birimi; cue'ya yazar
  besteci.py maket     <film> --cue 1M1               score_plan temasindan kesin zamanli maket WAV + MIDI (ACE-Step cover kaynagi)
  besteci.py uret      <film> --cue 1M1 [--mod cover|metin] [--aday 3] [--dry-run]
                                                      ACE-Step istegi: bpm/ton/olcu kilitli, yapi etiketleri, maket ve tema referansi
  besteci.py duzelt    <film> --cue 1M1 --dosya aday_s43.wav --bas 12 --son 16 [--prompt ...]
                                                      ACE-Step repaint: yalniz o saniyeleri yeniden uretir
  besteci.py qc        <film> --cue 1M1               adaylari olcer: tempo, hit point hatasi, ton, tema benzerligi, LUFS, VO bandi
  besteci.py sec       <film> --cue 1M1 --dosya <wav>  secilen adayi cue'ya yazar
  besteci.py birlestir <film>                         secili cue'lari zaman cizelgesine dizer -> 06_ses/muzik/MX_tam.wav,
                                                      edit.json ses seridi + rights.json kaydi
  besteci.py durum     <film>                         cue tablosu

Gereken: ffmpeg; maket ve qc icin numpy. GPU harcayan tek adim 'uret' ve 'duzelt'tir (once --dry-run).
"""
import argparse
import json
import math
import os
import struct
import subprocess
import sys
import wave
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _ortak  # noqa: E402
from _ortak import hata, json_oku, json_yaz  # noqa: E402

SR = 48000
NOTA = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
AD = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
METER = {"4/4": 4, "3/4": 3, "2/4": 2, "6/8": 6}
# Krumhansl-Kessler ton profilleri
MAJ = [6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88]
MIN = [6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17]


def yollar(film):
    film = _ortak.film_yolu(film)
    return film, film / "06_ses" / "cue_sheet.json", film / "06_ses" / "score_plan.json"


def cue_bul(cs, cid):
    c = next((c for c in cs.get("cues", []) if c["id"] == cid), None)
    if not c:
        hata(f"cue yok: {cid} (var olanlar: {', '.join(x['id'] for x in cs.get('cues', []))})")
    return c


def np_gerek():
    try:
        import numpy as np  # noqa: F401
        return np
    except ImportError:
        hata("bu adim numpy ister: pip install numpy")


# ---------------------------------------------------------------- spot
def k_spot(a):
    film, csy, _ = yollar(a.film)
    if csy.exists() and not a.yeniden:
        hata(f"zaten var: {csy} (--yeniden ile ustune yazilir)")
    kes, fps = _ortak.kesmeler(film)
    if not kes:
        hata("edit.json 'klipler' bos: once kaba kurgu (Picture-First) veya Music-First akisini kullan.")
    sl = json_oku(film / "03_previz" / "shotlist.json", {"shots": []})
    sahne = {s["id"]: s.get("scene", 1) for s in sl.get("shots", [])}
    gruplar = []
    for bas, son, shot in kes:
        sc = sahne.get(shot, 1)
        if gruplar and gruplar[-1]["sc"] == sc:
            gruplar[-1]["son"] = son
            gruplar[-1]["kes"].append((bas, shot))
        else:
            gruplar.append({"sc": sc, "bas": bas, "son": son, "kes": [(bas, shot)]})
    cues = []
    for i, g in enumerate(gruplar, 1):
        hit = [{"t": round(t - g["bas"], 3), "oncelik": 2, "not": f"kesme -> {shot}"} for t, shot in g["kes"][1:]]
        cues.append({"id": f"1M{i}", "giris": g["bas"], "cikis": g["son"], "sahne": f"S{int(g['sc']):02d}",
                     "gorev": "", "rol": "skor", "giris_bicimi": "yumusak", "cikis_bicimi": "yumusak",
                     "dinamik": [[0.0, 3], [0.7, 6], [1.0, 4]], "hit": hit, "vo": [],
                     "tema": "A", "varyasyon": "ana", "keyscale": None, "bpm": None, "meter": None,
                     "palet": "", "prompt": "", "adaylar": [], "secili": None})
    json_yaz(csy, {"fps": fps, "not": "hit.oncelik 1 = mutlaka olcu basina (downbeat), 2 = vurusa yakin olsun. "
                   "Sure saniye, cue basina gore.", "cues": cues})
    print(f"cue_sheet: {csy} ({len(cues)} cue). Siradaki: gorev/dinamik/hit'leri yonetmenle doldur, sonra 'tempo'.")


# ---------------------------------------------------------------- tempo
def tempo_ara(hits, sure, bpm_min, bpm_max, tol, hedef=None, meters=("4/4", "3/4", "6/8", "2/4")):
    en_iyi = None
    for meter in meters:
        vb = METER[meter]
        bpm = bpm_min
        while bpm <= bpm_max + 1e-9:
            beat = 60.0 / bpm
            bar = beat * vb
            ceza, hata_ms = 0.0, []
            for h in hits:
                izgara = bar if h.get("oncelik", 2) == 1 else beat
                k = round(h["t"] / izgara)
                e = abs(h["t"] - k * izgara)
                hata_ms.append(round(e * 1000, 1))
                w = 4.0 if h.get("oncelik", 2) == 1 else 1.0
                ceza += w * (e / tol) ** 2
            if hedef:
                ceza += 0.02 * ((bpm - hedef) / 10) ** 2
            if meter != "4/4":
                ceza += 0.05
            if en_iyi is None or ceza < en_iyi["ceza"]:
                en_iyi = {"bpm": round(bpm, 2), "meter": meter, "ceza": ceza, "hata_ms": hata_ms,
                          "bar_sn": bar, "beat_sn": beat}
            bpm += 0.25
    return en_iyi


def k_tempo(a):
    film, csy, _ = yollar(a.film)
    cs = json_oku(csy)
    fps = cs.get("fps", 24)
    tol = a.tolerans_kare / fps
    secim = [cue_bul(cs, a.cue)] if a.cue else cs["cues"]
    for c in secim:
        sure = c["cikis"] - c["giris"]
        if not c.get("hit"):
            print(f"{c['id']}: hit point yok; tempo serbest ({c.get('bpm') or 'secilmedi'}).")
            continue
        r = tempo_ara(c["hit"], sure, a.bpm_min, a.bpm_max, tol, c.get("bpm_hedef"),
                      (c["meter"],) if a.olcu_sabit and c.get("meter") else ("4/4", "3/4", "6/8", "2/4"))
        bar_say = max(1, math.ceil(sure / r["bar_sn"] - 0.15))
        c.update(bpm=r["bpm"], meter=r["meter"], bar_sayisi=bar_say,
                 sure_olcuye=round(bar_say * r["bar_sn"], 3))
        for h, e in zip(c["hit"], r["hata_ms"]):
            h["hata_ms"] = e
            izgara = r["bar_sn"] if h.get("oncelik", 2) == 1 else r["beat_sn"]
            n = round(h["t"] / r["beat_sn"])
            h["olcu_vurus"] = f"{n // METER[r['meter']] + 1}:{n % METER[r['meter']] + 1}"
            h["tutuyor"] = e <= tol * 1000 + 1e-6 if izgara else False
        tutmayan = [h for h in c["hit"] if h.get("oncelik", 2) == 1 and not h["tutuyor"]]
        print(f"{c['id']}: {r['bpm']} BPM {r['meter']}, {bar_say} olcu ({c['sure_olcuye']} sn; cue {sure:.2f} sn)")
        for h in c["hit"]:
            print(f"   t={h['t']:7.3f}  {h['olcu_vurus']:>6}  hata {h['hata_ms']:6.1f} ms  "
                  f"{'OK' if h['tutuyor'] else 'KAYIK'}  {h.get('not', '')}")
        if tutmayan:
            print("   UYARI: oncelik-1 hit tutmuyor. Secenekler: kesmeyi 1-2 kare kaydir, hit'i oncelik 2 yap, "
                  "veya --bpm-min/--bpm-max araligini genislet.")
    json_yaz(csy, cs)


# ---------------------------------------------------------------- tema / maket
def nota_hz(ad):
    ad = ad.strip()
    harf, gerisi = ad[0].upper(), ad[1:]
    alt = 0
    while gerisi and gerisi[0] in "#b":
        alt += 1 if gerisi[0] == "#" else -1
        gerisi = gerisi[1:]
    okt = int(gerisi or 4)
    midi = 12 * (okt + 1) + NOTA[harf] + alt
    return midi


def akor_midi(ad, okt=3):
    """'Dm', 'Bb', 'F/A', 'Csus2', 'G7', 'Ebmaj7' -> MIDI nota listesi (kok oktav okt)."""
    ad = ad.split("/")[0].strip()
    if not ad or ad in ("-", "N.C."):
        return []
    i = 2 if len(ad) > 1 and ad[1] in "#b" else 1
    kok = nota_hz(ad[:i] + str(okt))
    tur = ad[i:]
    if tur.startswith("maj7"):
        ar = [0, 4, 7, 11]
    elif tur.startswith("m7"):
        ar = [0, 3, 7, 10]
    elif tur.startswith("m"):
        ar = [0, 3, 7]
    elif tur.startswith("dim"):
        ar = [0, 3, 6]
    elif tur.startswith("sus2"):
        ar = [0, 2, 7]
    elif tur.startswith("sus4"):
        ar = [0, 5, 7]
    elif tur.startswith("7"):
        ar = [0, 4, 7, 10]
    elif tur.startswith("5"):
        ar = [0, 7]
    else:
        ar = [0, 4, 7]
    return [kok + x for x in ar]


def motif_coz(metin):
    """'D4:1 F4:0.5 A4:0.5 R:1 G4:2' -> [(midi|None, vurus)]"""
    out = []
    for parca in metin.split():
        n, _, d = parca.partition(":")
        out.append((None if n.upper() == "R" else nota_hz(n), float(d or 1)))
    return out


def donustur(motif, varyasyon):
    v = (varyasyon or "ana").lower()
    m = list(motif)
    if "buyut" in v:
        m = [(n, d * 2) for n, d in m]
    if "kucult" in v:
        m = [(n, d / 2) for n, d in m]
    if "oktav-" in v:
        m = [(n - 12 if n else n, d) for n, d in m]
    if "oktav+" in v:
        m = [(n + 12 if n else n, d) for n, d in m]
    if "ters" in v and m:
        ilk = next((n for n, _ in m if n), 60)
        m = [(2 * ilk - n if n else n, d) for n, d in m]
    return m


def plan_tema(sp, c):
    tema = sp.get("temalar", {}).get(c.get("tema") or "A")
    if not tema:
        hata(f"score_plan.json temalar.{c.get('tema')} yok. Once temayi yaz (motif + akorlar).")
    return tema


def maket_render(c, tema, yol_wav, yol_mid):
    np = np_gerek()
    bpm, meter = c.get("bpm") or tema.get("bpm") or 90, c.get("meter") or "4/4"
    vb = METER[meter]
    beat = 60.0 / bpm
    sure = c.get("sure_olcuye") or (c["cikis"] - c["giris"])
    n = int(sure * SR) + SR
    sol = np.zeros(n)
    sag = np.zeros(n)
    olaylar = []  # (bas_sn, son_sn, midi, hiz, kanal)

    def hz(m):
        return 440.0 * 2 ** ((m - 69) / 12)

    def ton(m, bas, sure_sn, gen, tip, pan=0.5):
        i0, i1 = int(bas * SR), min(n, int((bas + sure_sn) * SR))
        if i1 <= i0:
            return
        t = np.arange(i1 - i0) / SR
        f = hz(m)
        if tip == "pad":
            w = sum(np.sin(2 * np.pi * f * k * t) / k ** 1.5 for k in (1, 2, 3))
            atk, rel = min(0.6, sure_sn / 3), min(0.8, sure_sn / 3)
        elif tip == "bas":
            w = np.sin(2 * np.pi * f * t) + 0.3 * np.sin(4 * np.pi * f * t)
            atk, rel = 0.02, min(0.3, sure_sn / 3)
        else:
            w = sum(np.sin(2 * np.pi * f * k * t) * (0.6 ** k) for k in range(1, 6))
            atk, rel = 0.03, min(0.25, sure_sn / 3)
        env = np.ones_like(t)
        a_n, r_n = int(atk * SR), int(rel * SR)
        if a_n:
            env[:a_n] = np.linspace(0, 1, a_n)
        if r_n:
            env[-r_n:] *= np.linspace(1, 0, r_n)
        w = w * env * gen
        sol[i0:i1] += w * (1 - pan)
        sag[i0:i1] += w * pan
        olaylar.append((bas, bas + sure_sn, m, int(min(127, 40 + gen * 300)), {"pad": 1, "bas": 2}.get(tip, 0)))

    # dinamik egri -> kazanc
    din = c.get("dinamik") or [[0, 5], [1, 5]]

    def kazanc(tsn):
        x = tsn / max(sure, 1e-6)
        for (x0, y0), (x1, y1) in zip(din, din[1:]):
            if x0 <= x <= x1:
                return 0.15 + 0.85 * ((y0 + (y1 - y0) * (x - x0) / max(x1 - x0, 1e-6)) / 10)
        return 0.15 + 0.85 * din[-1][1] / 10

    akorlar = [x.strip() for x in tema.get("akorlar", "").split("|") if x.strip()] or ["C"]
    bar = beat * vb
    bar_say = int(math.ceil(sure / bar))
    for b in range(bar_say):
        ak = akor_midi(akorlar[b % len(akorlar)])
        g = kazanc(b * bar)
        for m in ak:
            ton(m, b * bar, bar, 0.05 * g, "pad", 0.35 + 0.1 * (m % 3))
        if ak:
            ton(ak[0] - 12, b * bar, bar * 0.9, 0.12 * g, "bas", 0.5)
    motif = donustur(motif_coz(tema["motif"]), c.get("varyasyon"))
    t = beat * float(tema.get("baslangic_vurus", vb if sure > 4 * bar else 0))
    while t < sure - beat and motif:
        for m, d in motif:
            if t >= sure - beat:
                break
            if m:
                ton(m, t, d * beat * 0.95, 0.10 * kazanc(t), "melodi", 0.55)
            t += d * beat
        t += beat * float(tema.get("ara_vurus", vb))
    for h in c.get("hit", []):  # dusuk vurgu: hit'i maketta duyulur yap
        if h.get("oncelik", 2) == 1:
            i0 = int(h["t"] * SR)
            k = np.arange(min(int(0.4 * SR), n - i0)) / SR
            w = np.sin(2 * np.pi * 55 * k) * np.exp(-k * 9) * 0.5
            sol[i0:i0 + len(w)] += w
            sag[i0:i0 + len(w)] += w
    tepe = max(np.abs(sol).max(), np.abs(sag).max(), 1e-9)
    st = np.stack([sol, sag], axis=1)[: int(sure * SR)] / tepe * 0.7
    pcm = (st * 32767).astype("<i2").tobytes()
    yol_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(yol_wav), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm)
    midi_yaz(yol_mid, olaylar, bpm, vb)
    return sure


def midi_yaz(yol, olaylar, bpm, vb, ppq=480):
    def vlq(x):
        b = [x & 0x7F]
        x >>= 7
        while x:
            b.insert(0, (x & 0x7F) | 0x80)
            x >>= 7
        return bytes(b)

    sp = 60.0 / bpm
    izler = []
    for kanal, ad in ((0, "melodi"), (1, "pad"), (2, "bas")):
        ev = []
        for bas, son, m, hiz, k in olaylar:
            if k != kanal:
                continue
            ev.append((round(bas / sp * ppq), 0x90 | k, m, hiz))
            ev.append((round(son / sp * ppq), 0x80 | k, m, 0))
        ev.sort(key=lambda e: (e[0], e[1] & 0xF0))
        veri = b"\x00\xff\x03" + vlq(len(ad)) + ad.encode()
        onceki = 0
        for t, st, m, v in ev:
            veri += vlq(t - onceki) + bytes([st, m, v])
            onceki = t
        veri += b"\x00\xff\x2f\x00"
        izler.append(veri)
    tempo = int(60_000_000 / bpm)
    t0 = (b"\x00\xff\x51\x03" + tempo.to_bytes(3, "big") + b"\x00\xff\x58\x04" + bytes([vb, 2, 24, 8])
          + b"\x00\xff\x2f\x00")
    izler.insert(0, t0)
    yol.parent.mkdir(parents=True, exist_ok=True)
    with open(yol, "wb") as f:
        f.write(b"MThd" + struct.pack(">IHHH", 6, 1, len(izler), ppq))
        for iz in izler:
            f.write(b"MTrk" + struct.pack(">I", len(iz)) + iz)


def cue_klasor(film, cid):
    return film / "06_ses" / "muzik" / "cues" / cid


def k_maket(a):
    film, csy, spy = yollar(a.film)
    cs, sp = json_oku(csy), json_oku(spy)
    c = cue_bul(cs, a.cue)
    if not c.get("bpm"):
        hata(f"{c['id']}: bpm yok. Once 'tempo' calistir veya cue'ya bpm yaz.")
    tema = plan_tema(sp, c)
    k = cue_klasor(film, c["id"])
    sure = maket_render(c, tema, k / "maket.wav", k / "maket.mid")
    c["maket"] = str((k / "maket.wav").relative_to(film))
    json_yaz(csy, cs)
    print(f"maket: {k / 'maket.wav'} ({sure:.2f} sn, {c['bpm']} BPM {c.get('meter')}) + maket.mid")


# ---------------------------------------------------------------- uret
def yapi_etiketleri(c):
    """dinamik egriden ACE-Step yapi etiketleri (instrumental): [intro] [build] [climax] [outro] ..."""
    din = c.get("dinamik") or []
    if len(din) < 2:
        return "[intro]\n[main]\n[outro]"
    out = []
    for (x0, y0), (x1, y1) in zip(din, din[1:]):
        if y1 - y0 >= 2:
            out.append("[build]")
        elif y0 - y1 >= 2:
            out.append("[breakdown]")
        elif max(y0, y1) >= 8:
            out.append("[climax]")
        else:
            out.append("[main]")
    out[0] = "[intro]" if out[0] in ("[main]", "[build]") and din[0][1] <= 4 else out[0]
    out.append("[outro]")
    return "\n".join(out)


def prompt_kur(c, sp):
    stil = sp.get("stil", {})
    tema = sp.get("temalar", {}).get(c.get("tema") or "A", {})
    parca = [c.get("prompt") or "", c.get("palet") or tema.get("palet") or stil.get("palet", ""),
             stil.get("doku", ""), c.get("gorev_en", ""), "instrumental film score cue"]
    yasak = stil.get("yasak") or []
    if yasak:
        parca.append("no " + ", no ".join(yasak))
    return ", ".join(p.strip().rstrip(",") for p in parca if p and p.strip())


def k_uret(a):
    film, csy, spy = yollar(a.film)
    cs, sp = json_oku(csy), json_oku(spy)
    c = cue_bul(cs, a.cue)
    import _kapi
    _kapi.uygula(film, "TEMA", _kapi.tema_sorunu(film, c.get("tema") or "A"), a.dry_run, a.kapi_atla, f"besteci uret {c['id']}")
    sure = c.get("sure_olcuye") or round(c["cikis"] - c["giris"], 3)
    keyscale = c.get("keyscale") or sp.get("stil", {}).get("keyscale")
    if not keyscale:
        hata("keyscale yok (cue veya score_plan.stil.keyscale). Ton kilidi olmadan cue'lar tek film gibi duyulmaz.")
    import mlx_medya
    k = cue_klasor(film, c["id"])
    src = None
    if a.mod == "cover":
        src = film / c["maket"] if c.get("maket") else k / "maket.wav"
        if not src.exists() and not a.dry_run:
            hata(f"maket yok: {src} (once 'maket' veya --mod metin)")
    tema = sp.get("temalar", {}).get(c.get("tema") or "A", {})
    ref = film / tema["ref_audio"] if tema.get("ref_audio") else None
    if ref and not ref.exists():
        print(f"UYARI: tema referansi yok, atlandi: {ref}")
        ref = None
    prompt = prompt_kur(c, sp)
    print(f"{c['id']}: {sure} sn, {c.get('bpm')} BPM, {keyscale}, {c.get('meter') or '4/4'}, mod={a.mod}, aday={a.aday}")
    print(f"prompt: {prompt}")
    ciktilar = mlx_medya.muzik_uret(
        prompt, str(k / "aday.wav"), sure=sure, seed=a.seed, bpm=round(c["bpm"]) if c.get("bpm") else None,
        keyscale=keyscale, timesignature=c.get("meter") or "4/4", task="cover" if a.mod == "cover" else None,
        src_audio=str(src) if src else None, ref_audio=str(ref) if ref else None,
        lyrics=yapi_etiketleri(c) if a.yapi else None, aday=a.aday, ekstra=a.ekstra,
        dry_run=a.dry_run, yeniden=a.yeniden, yeni_aday=not a.yeniden)
    if not a.dry_run:
        rel = [str(Path(x).relative_to(film)) for x in ciktilar]
        c["adaylar"] = sorted(set(c.get("adaylar", []) + rel))
        json_yaz(csy, cs)
        print("Siradaki: besteci.py qc " + a.film + " --cue " + c["id"])


def k_duzelt(a):
    film, csy, spy = yollar(a.film)
    cs, sp = json_oku(csy), json_oku(spy)
    c = cue_bul(cs, a.cue)
    import mlx_medya
    girdi = (film / a.dosya) if not os.path.isabs(a.dosya) else Path(a.dosya)
    n = 1
    while True:
        out = girdi.with_name(f"{girdi.stem}_r{n}.wav")
        if not out.exists():
            break
        n += 1
    mlx_medya.muzik_uret(a.prompt or prompt_kur(c, sp), str(out), sure=_ortak.ffprobe_sure(girdi) or 30,
                         seed=a.seed, bpm=round(c["bpm"]) if c.get("bpm") else None,
                         keyscale=c.get("keyscale") or sp.get("stil", {}).get("keyscale"), task="repaint",
                         src_audio=str(girdi), repaint=(a.bas, a.son), ekstra=a.ekstra, dry_run=a.dry_run)
    if not a.dry_run:
        c["adaylar"] = sorted(set(c.get("adaylar", []) + [str(out.relative_to(film))]))
        json_yaz(csy, cs)


# ---------------------------------------------------------------- qc
def ses_yukle(yol, sr=22050):
    np = np_gerek()
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(yol), "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                         capture_output=True).stdout
    if not raw:
        hata(f"ses okunamadi: {yol}")
    return np.frombuffer(raw, dtype=np.float32), sr


def kroma(y, sr, n_fft=4096, hop=2048):
    np = np_gerek()
    if len(y) < n_fft:
        y = np.pad(y, (0, n_fft - len(y)))
    fr = 1 + (len(y) - n_fft) // hop
    idx = np.arange(n_fft)[None, :] + hop * np.arange(fr)[:, None]
    S = np.abs(np.fft.rfft(y[idx] * np.hanning(n_fft), axis=1))
    f = np.fft.rfftfreq(n_fft, 1 / sr)
    ok = (f > 55) & (f < 4200)
    pc = np.round(12 * np.log2(f[ok] / 440.0) + 69).astype(int) % 12
    C = np.zeros((fr, 12))
    for k in range(12):
        C[:, k] = S[:, ok][:, pc == k].sum(axis=1)
    C /= C.sum(axis=1, keepdims=True) + 1e-9
    return C


def ton_bul(C):
    np = np_gerek()
    v = C.mean(axis=0)
    en = None
    for k in range(12):
        for prof, tur in ((MAJ, "major"), (MIN, "minor")):
            p = np.roll(prof, k)
            r = float(np.corrcoef(v, p)[0, 1])
            if en is None or r > en[0]:
                en = (r, f"{AD[k]} {tur}")
    return en[1], round(en[0], 3)


def ton_esit(a, b):
    if not a or not b:
        return False
    norm = {"Db": "C#", "Eb": "D#", "Gb": "F#", "Ab": "G#", "Bb": "A#"}
    pa, pb = a.split(), b.split()
    ka, kb = norm.get(pa[0], pa[0]), norm.get(pb[0], pb[0])
    return ka == kb and pa[-1].lower()[:3] == pb[-1].lower()[:3]


def loudness(yol):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(yol), "-af", "loudnorm=print_format=json",
                        "-f", "null", "-"], capture_output=True, text=True)
    try:
        j = json.loads(r.stderr[r.stderr.rindex("{"):r.stderr.rindex("}") + 1])
        return float(j["input_i"]), float(j["input_lra"]), float(j["input_tp"])
    except (ValueError, KeyError):
        return None, None, None


def k_qc(a):
    np = np_gerek()
    import beats
    film, csy, spy = yollar(a.film)
    cs, sp = json_oku(csy), json_oku(spy, {})
    c = cue_bul(cs, a.cue)
    k = cue_klasor(film, c["id"])
    adaylar = [film / x for x in c.get("adaylar", [])] or sorted(p for p in k.glob("*.wav") if p.name != "maket.wav")
    if not adaylar:
        hata(f"{c['id']}: aday yok ({k}).")
    beklenen_ton = c.get("keyscale") or sp.get("stil", {}).get("keyscale")
    maket = film / c["maket"] if c.get("maket") else None
    Cm = kroma(*ses_yukle(maket)) if maket and maket.exists() else None
    sonuc = []
    for p in adaylar:
        if not p.exists():
            continue
        y, sr = ses_yukle(p)
        sure = len(y) / sr
        try:
            bpm, vuruslar = beats.analyze_numpy(y, sr, c.get("bpm"))
        except Exception:  # noqa: BLE001
            bpm, vuruslar = 0.0, []
        sapma = abs(bpm - c["bpm"]) / c["bpm"] * 100 if c.get("bpm") and bpm else None
        for kat in (2, 0.5):  # yarim/cift tempo karisikligi
            if c.get("bpm") and bpm and abs(bpm * kat - c["bpm"]) / c["bpm"] * 100 < (sapma or 1e9):
                sapma = abs(bpm * kat - c["bpm"]) / c["bpm"] * 100
        hit_hata = []
        for h in c.get("hit", []):
            if vuruslar:
                hit_hata.append(round(min(abs(v - h["t"]) for v in vuruslar) * 1000, 1))
        C = kroma(y, sr)
        ton, ton_r = ton_bul(C)
        benzer = None
        if Cm is not None:
            n = min(len(C), len(Cm))
            if n > 4:
                benzer = round(float(np.mean([np.corrcoef(C[i], Cm[i])[0, 1] for i in range(n)
                                              if C[i].std() > 0 and Cm[i].std() > 0])), 3)
        vo_cakisma = None
        if c.get("vo"):
            spec = np.abs(np.fft.rfft(y[: (len(y) // 4096) * 4096].reshape(-1, 4096) * np.hanning(4096), axis=1))
            f = np.fft.rfftfreq(4096, 1 / sr)
            band = (f >= 1000) & (f <= 4000)
            oran = spec[:, band].sum(axis=1) / (spec.sum(axis=1) + 1e-9)
            t_fr = np.arange(len(oran)) * 4096 / sr
            icerde = np.zeros(len(oran), bool)
            for b0, b1 in c["vo"]:
                icerde |= (t_fr >= b0) & (t_fr <= b1)
            vo_cakisma = round(float(oran[icerde].mean()), 3) if icerde.any() else None
        lufs, lra, tp = loudness(p)
        puan = 100.0
        if sapma is not None:
            puan -= min(30, sapma * 6)
        if hit_hata:
            tol = 1000 / cs.get("fps", 24)
            puan -= min(30, sum(max(0, e - tol) for e in hit_hata) / max(1, len(hit_hata)) / 4)
        if beklenen_ton and not ton_esit(ton, beklenen_ton):
            puan -= 15
        if benzer is not None:
            puan += 20 * (benzer - 0.3)
        if vo_cakisma is not None and vo_cakisma > 0.25:
            puan -= (vo_cakisma - 0.25) * 60
        if abs(sure - (c.get("sure_olcuye") or (c["cikis"] - c["giris"]))) > 1.0:
            puan -= 10
        sonuc.append({"dosya": str(p.relative_to(film)), "puan": round(puan, 1), "sure": round(sure, 2),
                      "bpm": round(bpm, 2), "tempo_sapma_%": round(sapma, 2) if sapma is not None else None,
                      "hit_hata_ms": hit_hata, "ton": ton, "ton_guven": ton_r,
                      "ton_uyumu": ton_esit(ton, beklenen_ton) if beklenen_ton else None,
                      "tema_benzerligi": benzer, "vo_band_orani": vo_cakisma, "lufs": lufs, "lra": lra, "tp": tp})
    sonuc.sort(key=lambda x: -x["puan"])
    json_yaz(k / "qc.json", sonuc)
    satir = [f"# QC {c['id']} (beklenen: {c.get('bpm')} BPM, {beklenen_ton}, {c.get('meter')})", "",
             "| Sira | Dosya | Puan | Tempo sapma % | Hit hata ms | Ton | Tema benz. | LUFS | LRA |",
             "|---|---|---|---|---|---|---|---|---|"]
    for i, s in enumerate(sonuc, 1):
        satir.append(f"| {i} | `{Path(s['dosya']).name}` | {s['puan']} | {s['tempo_sapma_%']} | "
                     f"{', '.join(str(x) for x in s['hit_hata_ms']) or '-'} | {s['ton']}"
                     f"{'' if s['ton_uyumu'] in (None, True) else ' (!)'} | {s['tema_benzerligi']} | {s['lufs']} | {s['lra']} |")
    satir += ["", "Puan bir on elemedir: son karari yonetmen dinleyerek verir (kulaklik + hoparlor, resimle birlikte)."]
    (k / "qc.md").write_text("\n".join(satir) + "\n", encoding="utf-8")
    print("\n".join(satir))


def k_sec(a):
    film, csy, _ = yollar(a.film)
    cs = json_oku(csy)
    c = cue_bul(cs, a.cue)
    p = (film / a.dosya) if not os.path.isabs(a.dosya) else Path(a.dosya)
    if not p.exists():
        hata(f"dosya yok: {p}")
    c["secili"] = str(p.resolve().relative_to(film))
    json_yaz(csy, cs)
    print(f"{c['id']} SECILDI: {c['secili']}")


# ---------------------------------------------------------------- birlestir
def k_birlestir(a):
    film, csy, _ = yollar(a.film)
    cs = json_oku(csy)
    secili = [c for c in cs["cues"] if c.get("secili")]
    if not secili:
        hata("secili cue yok (besteci.py sec).")
    girdi, filtre, et = [], [], []
    toplam = max(c["cikis"] for c in secili) + 6
    for i, c in enumerate(secili):
        p = film / c["secili"]
        girdi += ["-i", str(p)]
        uz = c["cikis"] - c["giris"]
        fi = 1.5 if c.get("giris_bicimi", "yumusak") == "yumusak" else 0.01
        kuyruk = 0.0 if c.get("cikis_bicimi") == "sert" else float(c.get("kuyruk_sn", 2.0))
        fo = 0.02 if c.get("cikis_bicimi") == "sert" else max(0.3, kuyruk)
        bitis = uz + kuyruk
        ms = int(c["giris"] * 1000)
        gain = float(c.get("gain_db", 0))
        filtre.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo,atrim=0:{bitis:.3f},"
                      f"afade=t=in:d={fi},afade=t=out:st={max(0, bitis - fo):.3f}:d={fo},volume={gain}dB,"
                      f"adelay={ms}|{ms}[m{i}]")
        et.append(f"[m{i}]")
    filtre.append("".join(et) + f"amix=inputs={len(et)}:normalize=0:duration=longest,atrim=0:{toplam:.3f}[out]")
    out = film / "06_ses" / "muzik" / "MX_tam.wav"
    out.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", *girdi, "-filter_complex", ";".join(filtre), "-map", "[out]",
                        "-c:a", "pcm_s24le", str(out)], capture_output=True, text=True)
    if r.returncode:
        hata("birlestirme basarisiz: " + r.stderr[-800:])
    ed_yol = film / "05_kurgu" / "edit.json"
    if ed_yol.exists():
        ed = json_oku(ed_yol)
        ses = [s for s in ed.get("ses", []) if s.get("rol") != "music"]
        for c in secili:
            uz = c["cikis"] - c["giris"]
            fi = 1.5 if c.get("giris_bicimi", "yumusak") == "yumusak" else 0.01
            kuyruk = 0.0 if c.get("cikis_bicimi") == "sert" else float(c.get("kuyruk_sn", 2.0))
            fo = 0.02 if c.get("cikis_bicimi") == "sert" else max(0.3, kuyruk)
            bitis = round(uz + kuyruk, 3)
            ses.append({"dosya": c["secili"], "at": c["giris"], "rol": "music", "gain_db": c.get("gain_db", 0),
                        "ad": c["id"], "sure": bitis, "fade_in": fi, "fade_out": fo})
        ed["ses"] = ses
        json_yaz(ed_yol, ed)
    for c in secili:
        yan = Path(str(film / c["secili"]) + ".json")
        meta = json.loads(yan.read_text()) if yan.exists() else {}
        _ortak.haklar_ekle(film, "music", {"title": c["id"], "file": c["secili"],
                                           "source": meta.get("model", "ACE-Step (MLX-Serve)"),
                                           "license": meta.get("lisans", "MIT (ACE-Step 1.5)"),
                                           "commercial": meta.get("ticari", True), "seed": meta.get("seed")})
    print(f"MX: {out} ({len(secili)} cue). edit.json 'ses' seridi ve rights.json guncellendi.")


def k_durum(a):
    film, csy, _ = yollar(a.film)
    cs = json_oku(csy)
    print("| Cue | Giris | Cikis | BPM | Olcu | Ton | Aday | Secili |")
    print("|---|---|---|---|---|---|---|---|")
    for c in cs["cues"]:
        print(f"| {c['id']} | {c['giris']:.2f} | {c['cikis']:.2f} | {c.get('bpm') or '-'} | {c.get('meter') or '-'} | "
              f"{c.get('keyscale') or '-'} | {len(c.get('adaylar', []))} | {Path(c['secili']).name if c.get('secili') else '-'} |")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    alt = ap.add_subparsers(dest="komut", required=True)
    p = alt.add_parser("spot"); p.add_argument("film"); p.add_argument("--yeniden", action="store_true")
    p = alt.add_parser("tempo"); p.add_argument("film"); p.add_argument("--cue")
    p.add_argument("--bpm-min", type=float, default=60); p.add_argument("--bpm-max", type=float, default=140)
    p.add_argument("--tolerans-kare", type=float, default=1.0); p.add_argument("--olcu-sabit", action="store_true")
    p = alt.add_parser("maket"); p.add_argument("film"); p.add_argument("--cue", required=True)
    p = alt.add_parser("uret"); p.add_argument("film"); p.add_argument("--cue", required=True)
    p.add_argument("--kapi-atla", metavar="GEREKCE", help="kapiyi yonetmenin acik gerekcesiyle atla; onaylar.json ve durum raporuna yazilir")
    p.add_argument("--mod", choices=["cover", "metin"], default="cover"); p.add_argument("--aday", type=int, default=3)
    p.add_argument("--seed", type=int, default=42); p.add_argument("--yapi", action="store_true",
                                                                   help="dinamik egriden [intro]/[build]/[climax] etiketleri gonder")
    p.add_argument("--ekstra"); p.add_argument("--dry-run", action="store_true"); p.add_argument("--yeniden", action="store_true")
    p = alt.add_parser("duzelt"); p.add_argument("film"); p.add_argument("--cue", required=True)
    p.add_argument("--dosya", required=True); p.add_argument("--bas", type=float, required=True)
    p.add_argument("--son", type=float, required=True); p.add_argument("--prompt"); p.add_argument("--seed", type=int, default=7)
    p.add_argument("--ekstra"); p.add_argument("--dry-run", action="store_true")
    p = alt.add_parser("qc"); p.add_argument("film"); p.add_argument("--cue", required=True)
    p = alt.add_parser("sec"); p.add_argument("film"); p.add_argument("--cue", required=True); p.add_argument("--dosya", required=True)
    p = alt.add_parser("birlestir"); p.add_argument("film")
    p = alt.add_parser("durum"); p.add_argument("film")
    a = ap.parse_args()
    {"spot": k_spot, "tempo": k_tempo, "maket": k_maket, "uret": k_uret, "duzelt": k_duzelt, "qc": k_qc,
     "sec": k_sec, "birlestir": k_birlestir, "durum": k_durum}[a.komut](a)


if __name__ == "__main__":
    main()

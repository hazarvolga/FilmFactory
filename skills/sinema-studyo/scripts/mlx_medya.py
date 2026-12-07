#!/usr/bin/env python3
"""sinema-studyo: MLX-Serve ile keyframe gorseli, muzik, efekt ve anlatim sesi (Python 3 standart kutuphane + ffmpeg).

  mlx_medya.py modeller                                                     # yuklu modeller ve yetenekleri
  mlx_medya.py gorsel --film Filmler/<slug> --shot sc01_sh02 --katman kilit --seed 42
  mlx_medya.py gorsel --prompt "<English still prompt>" --size 1344x768 --out kare.png
  mlx_medya.py muzik  --prompt "<genre, mood, instruments>" --sure 60 --bpm 72 --seed 42 --out muzik.wav
  mlx_medya.py muzik  --prompt "..." --task cover --src-audio maket.wav --ref-audio tema.wav --out cue.wav
  mlx_medya.py muzik-duzelt --girdi cue.wav --bas 12.0 --son 18.5 --prompt "..." --out cue_r1.wav   # ACE-Step repaint
  mlx_medya.py muzik-ayir   --girdi cue.wav --parca strings --out cue_strings.wav                  # ACE-Step extract
  mlx_medya.py efekt  --prompt "<source, action, space>. TrackType: SFX" --sure 3 --seed 1 --out sfx.wav [--film F]
  mlx_medya.py ses    --metin "<English line>" --voice am_michael --out VO1.wav
  mlx_medya.py toplu  Filmler/<slug>/06_ses/sound.json [--yeniden]

ACE-Step alan adlari MLX-Serve surumune gore degisebilir: --ekstra '{"alan": deger}' ile istege ham alan eklenir.
Her muzik ciktisinin yanina <cikti>.json (model, prompt, seed, lisans) yazilir; lisans_raporu.py bunu okur.
Hepsinde --dry-run istegi gosterir, hicbir sey gondermez. Var olan cikti dosyasi atlanir (--yeniden ile yeniden uretir).
Sunucu: MLX_SERVE_URL (varsayilan http://127.0.0.1:11234). Model id'si /v1/models'tan yetenege gore secilir,
--model ile ezilebilir. Gorsel hedef boyuta kaplanip ortadan kirpilir (FLUX 1024x1024 uretir).
Kokoro Turkce desteklemez: Turkce ve cok dilli anlatim icin ses.py (Chatterbox Multilingual / Google).
"""
import argparse
import base64
import json
import os
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _google_medya  # noqa: E402
import _google_muzik  # noqa: E402
import _mlx_istemci  # noqa: E402
import _ortak  # noqa: E402

KATMAN_BOYUT = {"taslak": (640, 384), "orta": (960, 544), "kilit": (1344, 768)}
UC = {"image": "/v1/images/generations", "music": "/v1/audio/music-generations",
      "sound": "/v1/audio/sound-generations", "speech": "/v1/audio/speech",
      "image_edit": "/v1/images/edits"}


def hata(msg, kod=1):
    print("HATA: " + msg, file=sys.stderr)
    sys.exit(kod)


def modeller():
    try:
        return _mlx_istemci.modeller_listele(timeout=5, urlopen_fn=urllib.request.urlopen)
    except _mlx_istemci.MlxHatasi as e:
        hata(e.mesaj)


def model_sec(yetenek, zorla=None, dry=False):
    if zorla:
        return zorla
    secili = (_ortak.ayarlar().get("modeller") or {}).get(yetenek)
    if dry:
        return secili or f"<{yetenek} yetenekli model>"
    ms = modeller()
    if secili and any(m.get("id") == secili for m in ms):
        return secili  # kullanici GUI'den secti ve kurulu; degilse sessizce ilk hazir modele duser

    def caps(m):
        return set(m.get("capabilities") or [])
    if yetenek == "speech":
        aday = [m for m in ms if "audio" in caps(m) and not caps(m) & {"music", "sound"}]
    else:
        aday = [m for m in ms if yetenek in caps(m)]
    if not aday:
        hata(f"'{yetenek}' yetenekli model yok: MLX Core uygulamasinda (Models) indir/yukle.")
    aday.sort(key=lambda m: 0 if m.get("state") == "ready" else 1)
    return aday[0]["id"]


def flux_model_sec():
    """Tercih edilen kurulu FLUX modelini, yoksa hazir bir FLUX modelini sec."""
    tercih = (_ortak.ayarlar().get("modeller") or {}).get("image")
    adaylar = [m for m in modeller() if "flux" in m.get("id", "").lower()
               and "image" in (m.get("capabilities") or [])]
    if not adaylar:
        hata("MLX-Serve'de FLUX gorsel modeli bulunamadi.")
    return min(adaylar, key=lambda m: (m["id"] != tercih, m.get("state") != "ready"))["id"]


def istek(yol, govde, dry, timeout=1800):
    if dry:
        kisa = {k: (v[:40] + "...<base64>") if k in ("image", "src_audio", "ref_audio") and isinstance(v, str) else v
                for k, v in govde.items()}
        print(f"DRY-RUN POST {_ortak.mlx_url()}{yol}\n{json.dumps(kisa, ensure_ascii=False, indent=2)}")
        return None
    try:
        return _mlx_istemci.post_json(
            yol,
            govde,
            hedef_model=govde.get("model") if isinstance(govde, dict) else None,
            timeout=timeout,
            urlopen_fn=urllib.request.urlopen,
        )
    except _mlx_istemci.MlxHatasi as e:
        hata(e.mesaj)


def _gorsel_mime(dosya, veri):
    """Dosya icerigi (magic bytes) veya uzantidan gercek gorsel MIME turunu doner."""
    return _mlx_istemci._gorsel_mime(dosya, veri)


def istek_form(yol, alanlar, dosyalar, timeout=1800):
    """multipart/form-data POST. alanlar: {ad: metin}; dosyalar: [(alan_adi, yol)]. Donus: (govde, content-type)."""
    try:
        return _mlx_istemci.post_multipart(
            yol,
            alanlar,
            dosyalar,
            hedef_model=alanlar.get("model") if isinstance(alanlar, dict) else None,
            timeout=timeout,
            urlopen_fn=urllib.request.urlopen,
        )
    except _mlx_istemci.MlxHatasi as e:
        hata(e.mesaj)


def atla(out, yeniden):
    if Path(out).exists() and not yeniden:
        print(f"var, atlandi: {out}")
        return True
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    return False


def kaplat_kirp(png_bytes, out, w, h):
    with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as t:
        t.write(png_bytes)
        tmp = t.name
    vf = f"scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,crop={w}:{h}"
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", tmp, "-vf", vf, "-frames:v", "1", "-update", "1", str(out)],
                       capture_output=True, text=True)
    os.unlink(tmp)
    if r.returncode != 0:
        hata("gorsel kirpilamadi: " + r.stderr[-300:])


def still_prompt(film, shot_id):
    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    s = next((x for x in sl.get("shots", []) if x["id"] == shot_id), None)
    if not s:
        hata(f"shotlist'te yok: {shot_id}")
    import gorsel
    import niyet
    brief_p = film / "00_brief" / "brief.md"
    brief_metin = brief_p.read_text(encoding="utf-8") if brief_p.exists() else ""
    grafik = gorsel.grafik_niyet_mi(s, cont, brief_metin)
    s_etkin = niyet._gorsel_ipucu_koru(s, s.get("niyet")) if grafik else s
    on_ek = "Flat editorial motion graphic design frame" if grafik else "Cinematic film still"
    if not grafik:
        import _prompt_zengin
        duragan = _prompt_zengin.duragan_metin(_prompt_zengin.taze_kayit(film, s, cont))
        if duragan:  # taze zengin prompt: kadraj, ozne, mekan, isik, kilit, kalite (kamera hareketi ve Avoid girmez)
            return f"{on_ek}. {duragan}"
    parca = [on_ek, ", ".join(x for x in [s_etkin.get("size"), s_etkin.get("angle")] if x)]
    parca += [_ortak.sureklilik_tarifi(cont.get("characters", {}).get(c, "")) for c in s_etkin.get("characters") or []]
    parca += [_ortak.sureklilik_tarifi(cont.get("objects", {}).get(p, "")) for p in s_etkin.get("props") or []]
    grade = cont.get("grade_lock", "")
    if grafik and "neutral natural color" in str(grade).lower():
        grade = ""
    parca += [s_etkin.get("start_state") or s_etkin.get("action", ""),
              _ortak.sureklilik_tarifi(cont.get("locations", {}).get(s_etkin.get("location", ""), "")),
              _ortak.sureklilik_tarifi(cont.get("time_of_day", {}).get(s_etkin.get("time", ""), "")),
              s_etkin.get("lighting", ""), cont.get("capture_lock", ""), grade]
    temiz = [p.strip().rstrip(".") for p in parca if p and p.strip()]
    return ". ".join(p[0].upper() + p[1:] for p in temiz) + "."


def _aspect_boyut(film, katman):
    sl_p = film / "03_previz" / "shotlist.json"
    if sl_p.exists():
        try:
            aspect = str(json.loads(sl_p.read_text(encoding="utf-8")).get("aspect", "")).strip()
            if aspect in ("21:9", "2.39:1"):
                return {"taslak": (768, 320), "orta": (1088, 448), "kilit": (1344, 576)}[katman]
            if aspect == "9:16":
                return {"taslak": (384, 640), "orta": (576, 1024), "kilit": (768, 1344)}[katman]
        except (json.JSONDecodeError, OSError) as e:
            _ortak.hata(f"shotlist.json okunamadi ({sl_p}): {e}")
    return KATMAN_BOYUT[katman]


def k_gorsel(a):
    if a.film and a.shot:
        film = Path(a.film).expanduser().resolve()
        prompt = a.prompt or still_prompt(film, a.shot)
        if a.size:
            w, h = (int(x) for x in a.size.lower().split("x"))
        else:
            w, h = _aspect_boyut(film, a.katman)
        out = a.out or str(film / "03_previz" / "keyframes" / f"{a.shot}__{a.katman}__s{a.seed}.png")
    else:
        if not a.prompt or not a.out:
            hata("gorsel: --prompt ve --out gerekli (ya da --film + --shot).")
        prompt, out = a.prompt, a.out
        w, h = (int(x) for x in (a.size or "1344x768").lower().split("x"))
    if not a.dry_run and atla(out, a.yeniden):
        return
    govde = {"model": model_sec("image", a.model, a.dry_run), "prompt": prompt, "size": f"{w}x{h}", "seed": a.seed}
    if a.steps:
        govde["steps"] = a.steps
    sonuc = istek(UC["image"], govde, a.dry_run)
    if sonuc is None:
        print(f"(hedef {w}x{h}, cikti {out})")
        return
    veri = json.loads(sonuc[0])
    png = base64.b64decode(veri["data"][0]["b64_json"])
    kaplat_kirp(png, out, w, h)
    print(f"gorsel: {out} ({w}x{h})")


def wav_yaz(sonuc, out):
    veri, ctype = sonuc
    if "json" in ctype:
        j = json.loads(veri)
        veri = base64.b64decode(j.get("data", ""))
    Path(out).write_bytes(veri)
    print(f"ses: {out} ({len(veri) / 1024:.0f} KB)")


def _b64(yol, dry, etiket):
    if not yol:
        return None
    rp = Path(yol).expanduser().resolve()
    if not rp.exists():
        if dry:
            return f"<base64 {etiket}>"
        hata(f"{etiket} bulunamadi: {rp}")
    return base64.b64encode(rp.read_bytes()).decode("ascii")


def _yan_kayit(hedef, govde, model):
    kisa = {k: v for k, v in govde.items() if k not in ("src_audio", "ref_audio")}
    kisa["model"] = model
    ace = "ace" in model.lower()
    kisa["lisans"] = "MIT (ACE-Step 1.5)" if ace else "kontrol et"
    kisa["ticari"] = bool(ace)
    Path(str(hedef) + ".json").write_text(json.dumps(kisa, ensure_ascii=False, indent=2), encoding="utf-8")


def muzik_uret(prompt, out, sure=60, seed=42, bpm=None, keyscale=None, timesignature=None, task=None,
               src_audio=None, ref_audio=None, lyrics=None, aday=1, model=None, ekstra=None,
               dry_run=False, yeniden=False, repaint=None, yeni_aday=False):
    """ACE-Step istegi kurar ve gonderir. Donus: uretilen dosya yollari (dry-run'da hedefler)."""
    google = None if model else _google_medya.secim_muzik()
    if google and task in ("cover", "repaint", "extract", "complete"):
        hata(f"Lyria (Google) task={task} desteklemez; --mod metin kullanin ya da yerel muzik modelini secin.")
    model = google or model_sec("music", model, dry_run)
    ace_mi = dry_run or "ace" in model.lower()
    src_b64 = _b64(src_audio, dry_run, "src-audio")
    ref_b64 = _b64(ref_audio, dry_run, "ref-audio")
    if (task in ("cover", "repaint", "extract", "complete")) and not src_b64:
        hata(f"task={task} icin --src-audio (kaynak ses) gerekli.")
    ciktilar = []
    p = Path(out)
    ext = p.suffix or ".wav"
    adet = max(1, int(aday or 1))
    s = int(seed)
    for _ in range(adet):
        if adet > 1:
            hedef = str(p.with_name(f"{p.stem}_s{s}{ext}"))
            if yeni_aday and not yeniden:
                while Path(hedef).exists() or hedef in ciktilar:
                    s += 1
                    hedef = str(p.with_name(f"{p.stem}_s{s}{ext}"))
        elif yeni_aday and not yeniden and Path(out).exists():
            # aday.wav zaten varsa seed'i artirip bos aday_s<seed>.wav sec (sessiz atlama yapma)
            if s == int(seed):
                s += 1
            while True:
                cand = str(p.with_name(f"{p.stem}_s{s}{ext}"))
                if not Path(cand).exists() and cand not in ciktilar:
                    hedef = cand
                    break
                s += 1
        else:
            hedef = out
        ciktilar.append(hedef)
        if not dry_run and atla(hedef, yeniden):
            s += 1
            continue
        if google:
            if dry_run:
                print(f"DRY-RUN Google {google} muzik sure={sure} bpm={bpm} keyscale={keyscale} -> {hedef}")
            else:
                try:
                    _google_muzik.uret(hedef, google, prompt, sure, bpm, keyscale, timesignature, lyrics)
                except _google_medya.MedyaHatasi as e:
                    hata(str(e))
            s += 1
            continue
        has_lyrics = bool(lyrics and str(lyrics).strip())
        govde = {"model": model, "prompt": prompt, "instrumental": not has_lyrics, "duration_seconds": sure, "seed": s}
        ace_alan = [("bpm", bpm), ("keyscale", keyscale), ("timesignature", timesignature), ("task", task),
                    ("lyrics", lyrics), ("src_audio", src_b64), ("ref_audio", ref_b64)]
        if repaint:
            ace_alan += [("repainting_start", repaint[0]), ("repainting_end", repaint[1])]
        for alan, deger in ace_alan:
            if deger is None or deger == "":
                continue
            if ace_mi:
                govde[alan] = deger
            else:
                print(f"UYARI: {alan} yalniz ACE-Step'te gecerli; {model} icin gonderilmedi.")
        if ekstra:
            govde.update(ekstra if isinstance(ekstra, dict) else json.loads(ekstra))
        sonuc = istek(UC["music"], govde, dry_run)
        if sonuc:
            wav_yaz(sonuc, hedef)
            _yan_kayit(hedef, govde, model)
        s += 1
    return ciktilar


def k_muzik(a):
    muzik_uret(a.prompt, a.out, a.sure, a.seed, a.bpm, a.keyscale, a.timesignature, a.task, a.src_audio,
               a.ref_audio, a.lyrics, a.aday, a.model, a.ekstra, a.dry_run, a.yeniden)


def k_muzik_duzelt(a):
    muzik_uret(a.prompt, a.out, _ortak.ffprobe_sure(a.girdi) or a.sure, a.seed, a.bpm, a.keyscale, None, "repaint",
               a.girdi, a.ref_audio, None, 1, a.model, a.ekstra, a.dry_run, a.yeniden, repaint=(a.bas, a.son))


def k_muzik_ayir(a):
    prompt = a.prompt or f"isolate the {a.parca} track"
    ek = {"track_name": a.parca}
    if a.ekstra:
        ek.update(json.loads(a.ekstra))
    muzik_uret(prompt, a.out, _ortak.ffprobe_sure(a.girdi) or 30, a.seed, None, None, None, "extract", a.girdi,
               None, None, 1, a.model, ek, a.dry_run, a.yeniden)


EFEKT_LISANSLARI = (("stable-audio", "Stability AI Community License"),)


def efekt_model_kaydi(model):
    """rights.json other_models kaydi; lisansi bilinmeyen model icin kontrol notu (uydurma lisans yazilmaz)."""
    ad = str(model)
    lisans = next((lis for anahtar, lis in EFEKT_LISANSLARI if anahtar in ad.lower()),
                  "bilinmiyor: model kartindan kontrol edin")
    return {"name": ad, "license": lisans, "kullanim": "ses efekti"}


def k_efekt(a):
    if not a.dry_run and atla(a.out, a.yeniden):
        return
    model = model_sec("sound", a.model, a.dry_run)
    govde = {"model": model, "prompt": a.prompt, "duration_seconds": a.sure, "seed": a.seed}
    if a.steps:
        govde["steps"] = a.steps
    sonuc = istek(UC["sound"], govde, a.dry_run)
    if sonuc:
        wav_yaz(sonuc, a.out)
        if getattr(a, "film", None):
            _ortak.haklar_ekle(Path(a.film).expanduser().resolve(), "other_models", efekt_model_kaydi(model))


def k_ses(a):
    if not a.dry_run and atla(a.out, a.yeniden):
        return
    govde = {"model": model_sec("speech", a.model, a.dry_run), "input": a.metin, "voice": a.voice, "speed": a.speed}
    sonuc = istek(UC["speech"], govde, a.dry_run)
    if sonuc:
        wav_yaz(sonuc, a.out)


def k_toplu(a):
    plan_yol = Path(a.plan).expanduser().resolve()
    plan = json.loads(plan_yol.read_text(encoding="utf-8"))
    film = plan_yol.parent.parent if plan_yol.parent.name == "06_ses" else plan_yol.parent
    for it in plan.get("items", []):
        out = str((film / it["out"]).resolve()) if not os.path.isabs(it["out"]) else it["out"]
        ns = argparse.Namespace(dry_run=a.dry_run, yeniden=a.yeniden, model=it.get("model"), out=out,
                                seed=it.get("seed", 42), steps=it.get("steps"),
                                film=str(film) if plan_yol.parent.name == "06_ses" else None)
        tur = it.get("tur")
        print(f"- {it.get('id', '?')} [{tur}]")
        if tur == "muzik":
            muzik_uret(it["prompt"], out, it.get("sure", 60), it.get("seed", 42), it.get("bpm"), it.get("keyscale"),
                       it.get("timesignature"), it.get("task"),
                       str(film / it["src_audio"]) if it.get("src_audio") else None,
                       str(film / it["ref_audio"]) if it.get("ref_audio") else None,
                       it.get("lyrics"), it.get("aday", 1), it.get("model"), it.get("ekstra"), a.dry_run, a.yeniden)
        elif tur == "efekt":
            ns.prompt, ns.sure = it["prompt"], it.get("sure", 10)
            k_efekt(ns)
        elif tur == "ses":
            ns.metin, ns.voice, ns.speed = it["metin"], it.get("voice", "am_michael"), it.get("speed", 1.0)
            k_ses(ns)
        else:
            hata(f"bilinmeyen tur: {tur} (muzik / efekt / ses)")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    alt = ap.add_subparsers(dest="komut", required=True)

    def ortak(p):
        p.add_argument("--model")
        p.add_argument("--seed", type=int, default=42)
        p.add_argument("--dry-run", action="store_true")
        p.add_argument("--yeniden", action="store_true")

    alt.add_parser("modeller")
    g = alt.add_parser("gorsel"); ortak(g)
    g.add_argument("--film"); g.add_argument("--shot"); g.add_argument("--katman", default="taslak", choices=sorted(KATMAN_BOYUT))
    g.add_argument("--prompt"); g.add_argument("--size"); g.add_argument("--out"); g.add_argument("--steps", type=int)
    m = alt.add_parser("muzik"); ortak(m)
    m.add_argument("--prompt", required=True); m.add_argument("--sure", type=float, default=60)
    m.add_argument("--bpm", type=int); m.add_argument("--keyscale", help="ACE-Step ton kilidi, orn. 'D minor'")
    m.add_argument("--timesignature", help="ACE-Step olcu birimi, orn. '4/4'")
    m.add_argument("--ref-audio", help="ACE-Step: ayni leitmotif/tini icin referans WAV yolu")
    m.add_argument("--task", choices=["text2music", "cover", "complete"], help="ACE-Step gorev tipi")
    m.add_argument("--src-audio", help="ACE-Step cover/complete icin kaynak ses (orn. besteci maketi)")
    m.add_argument("--lyrics", help="ACE-Step yapi etiketleri, orn. '[intro]\\n[build]\\n[climax]\\n[outro]'")
    m.add_argument("--ekstra", help="istege eklenecek ham JSON alanlari")
    m.add_argument("--aday", type=int, default=1, help="farkli seed'lerle kac aday parca uretilsin (varsayilan: 1)")
    m.add_argument("--out", required=True)
    md = alt.add_parser("muzik-duzelt"); ortak(md)
    md.add_argument("--girdi", required=True); md.add_argument("--bas", type=float, required=True)
    md.add_argument("--son", type=float, required=True); md.add_argument("--prompt", required=True)
    md.add_argument("--sure", type=float, default=60); md.add_argument("--bpm", type=int); md.add_argument("--keyscale")
    md.add_argument("--ref-audio"); md.add_argument("--ekstra"); md.add_argument("--out", required=True)
    ma = alt.add_parser("muzik-ayir"); ortak(ma)
    ma.add_argument("--girdi", required=True); ma.add_argument("--parca", required=True,
                    help="strings, brass, woodwinds, piano, percussion, drums, bass, synth, pad ...")
    ma.add_argument("--prompt"); ma.add_argument("--ekstra"); ma.add_argument("--out", required=True)
    e = alt.add_parser("efekt"); ortak(e)
    e.add_argument("--prompt", required=True); e.add_argument("--sure", type=float, default=10)
    e.add_argument("--steps", type=int); e.add_argument("--out", required=True)
    e.add_argument("--film", help="verilirse kullanilan model 08_teslim/rights.json other_models'e yazilir")
    s = alt.add_parser("ses"); ortak(s)
    s.add_argument("--metin", required=True); s.add_argument("--voice", default="am_michael")
    s.add_argument("--speed", type=float, default=1.0); s.add_argument("--out", required=True)
    t = alt.add_parser("toplu")
    t.add_argument("plan"); t.add_argument("--dry-run", action="store_true"); t.add_argument("--yeniden", action="store_true")
    a = ap.parse_args()

    if a.komut == "modeller":
        for mm in modeller():
            print(f"{mm.get('id')}\t{','.join(mm.get('capabilities') or [])}\t{mm.get('state')}")
    else:
        {"gorsel": k_gorsel, "muzik": k_muzik, "muzik-duzelt": k_muzik_duzelt, "muzik-ayir": k_muzik_ayir,
         "efekt": k_efekt, "ses": k_ses, "toplu": k_toplu}[a.komut](a)


if __name__ == "__main__":
    main()

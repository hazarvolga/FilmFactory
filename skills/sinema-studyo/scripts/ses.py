#!/usr/bin/env python3
"""sinema-studyo ses: konusma sesi (TTS), VO tedavisi ve dudak senkronu. Dis skill gerektirmez.

  ses.py tts --metin "Merhaba." --dil tr [--saglayici chatterbox|kokoro|google|voxcpm2] [--ses ...] [--ref ses_ornegi.wav] --out VO1.wav
  ses.py toplu <film>                       06_ses/sound.json icindeki "tur": "vo" ogelerini uretir
  ses.py tedavi <wav...> --ortam kuru|oda|salon|sokak|telefon|radyo [--lufs -20] [--mesafe 0] [--ir oda_ir.wav] --out-dir 06_ses/vo-t
  ses.py dudak <video> --ses VO1.wav -o cikti.mp4 [--dry-run]     MuseTalk 1.5 ile agiz bolgesini yeniden cizer
  ses.py dudak <take.mp4> --ses VO1.wav --film F --shot sc01_sh01  yeni take surumu (<take>_dudakN.mp4) + take-log + lisans notu
  ses.py kilitle <film> --kaynak <onaylayan> [--vo VO1]    diyalog sesini kilitler (06_ses/diyalog_kilidi.json)
  ses.py kilit-durum <film> [--json]                       kilitli | degisti | kilitsiz | dosya_yok
  ses.py zamanlama <film> [--json]                         VO plana sigar mi (sigar | sikisik | sigmaz | h3_tavani)

Saglayicilar (varsayilan: config tts.varsayilan, yoksa chatterbox):
  chatterbox  yerel, ucretsiz, MIT; Turkce dahil 23 dil, ses klonlama (--ref). mlx-audio ile calisir:
              pip install mlx-audio   (ilk calismada model indirilir, ~6 dk; sonra ~3 sn) [olculdu 25.11.2026]
  kokoro      yerel MLX-Serve; yalniz Ingilizce ve birkac dil (Turkce yok)
  voxcpm2     yerel, Apache-2.0; tarifle tasarlanmis sesle Turkce dahil 30 dil, ayni tohum = ayni ses, kelime zamani
              (<out>.kelimeler.json). --ses hazir/<ad> ya da <ad>/<cesit> (varsayilan config tts.voxcpm2_ses,
              yoksa hazir/belgesel_hanim). Kurulum: vendor/voxcpm2 -> `bash scripts/kur.sh --kok ~/vox`.
              ~5,3 GB RAM: MiniMax H3 cekimiyle ayni anda calistirma. Uretilen ses yapaydir, izleyiciye belirt.
  google      Google Cloud Text-to-Speech (Chirp 3 HD). Kimlik: $GOOGLE_TTS_API_KEY veya `gcloud auth print-access-token`.
              Aylik ucretsiz kota vardir; asilinca faturalandirilir.
Sablonlar config.json'da degistirilebilir: tts.chatterbox_argv, musetalk_argv (liste; {model} {metin} {ref} {cikti_klasor}
{onek} {video} {ses} {cikti} yer tutuculari).
Etik: baskasinin sesini klonlamadan once yazili izin al ve rights.json -> people'a isle.
"""
import argparse
import base64
import datetime
import json
import os
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _diyalog_kilidi  # noqa: E402
import _bulut_kip  # noqa: E402
import _google_medya  # noqa: E402
import _ortak  # noqa: E402
import _voxcpm2  # noqa: E402
from _ortak import hata  # noqa: E402

CHATTERBOX_ARGV = [sys.executable, "-m", "mlx_audio.tts.generate", "--model", "{model}", "--text", "[{dil}] {metin}",
                   {"if": "ref", "args": ["--ref_audio", "{ref}"]}, "--output_path", "{cikti_klasor}",
                   "--file_prefix", "{onek}", "--audio_format", "wav"]
MUSETALK_ARGV = [sys.executable, "-m", "musetalk_mlx.infer", "--video", "{video}", "--audio", "{ses}", "--output", "{cikti}"]

ORTAM = {
    "kuru": "highpass=f=80,lowpass=f=14000,deesser=i=0.4,acompressor=threshold=-20dB:ratio=3:attack=5:release=120",
    "oda": "highpass=f=90,lowpass=f=12000,deesser=i=0.4,acompressor=threshold=-20dB:ratio=3,aecho=0.8:0.5:22|37:0.18|0.12",
    "salon": "highpass=f=90,lowpass=f=11000,acompressor=threshold=-20dB:ratio=2.5,aecho=0.8:0.6:60|95:0.25|0.18",
    "sokak": "highpass=f=120,lowpass=f=10000,acompressor=threshold=-18dB:ratio=3,aecho=0.8:0.3:120:0.08",
    "telefon": "highpass=f=300,lowpass=f=3400,acompressor=threshold=-18dB:ratio=6,volume=2dB",
    "radyo": "highpass=f=200,lowpass=f=5000,acompressor=threshold=-16dB:ratio=5,aexciter=amount=2",
}


def argv_kur(sablon, d):
    out = []
    for x in sablon:
        if isinstance(x, dict):
            if d.get(x.get("if")):
                out += argv_kur(x.get("args", []), d)
            continue
        out.append(str(x).format(**d))
    return out


def tts_chatterbox(metin, dil, ref, out, dry):
    cfg = _ortak.ayarlar()["tts"]
    with tempfile.TemporaryDirectory(prefix="sinema_tts_") as klasor:
        d = {"model": cfg.get("chatterbox_model", "mlx-community/chatterbox-fp16"), "metin": metin, "dil": dil,
             "ref": str(Path(ref).resolve()) if ref else "", "cikti_klasor": klasor, "onek": "vo"}
        argv = argv_kur(cfg.get("chatterbox_argv") or CHATTERBOX_ARGV, d)
        if dry:
            print("DRY-RUN $ " + " ".join(argv))
            return
        _bulut_kip.yerel_yol_engelle("yerel TTS (chatterbox)")
        r = subprocess.run(argv, capture_output=True, text=True)
        wavs = sorted(Path(klasor).rglob("*.wav"), key=lambda p: p.stat().st_mtime)
        if r.returncode or not wavs:
            hata("chatterbox basarisiz (pip install mlx-audio; argv'yi config tts.chatterbox_argv ile duzelt):\n"
                 + (r.stderr or r.stdout)[-800:])
        Path(out).parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wavs[-1]), "-ar", "48000", "-ac", "1", str(out)], check=True)


def tts_kokoro(metin, ses, out, dry):
    argv = [sys.executable, str(_ortak.SCRIPTS / "mlx_medya.py"), "ses", "--metin", metin, "--voice", ses or "am_michael",
            "--out", str(out)] + (["--dry-run"] if dry else [])
    if not dry:
        _bulut_kip.yerel_yol_engelle("yerel TTS (kokoro)")
    subprocess.run(argv, check=not dry)


def _voxcpm2_cikar(gecici, out):
    wav = gecici / "okuma.wav"
    if not wav.exists():
        hata(f"VoxCPM2 okuma.wav yazmadi: {gecici}")
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(wav), "-ar", "48000", "-ac", "1", str(out)], check=True)
    kelimeler = gecici / "kelimeler.json"
    if kelimeler.exists():
        shutil.copy(kelimeler, str(out) + ".kelimeler.json")


def tts_voxcpm2(metin, dil, ses, out, dry):
    """VoxCPM2 ile referansli okuma; cumle cumle, kalite sabit. Kurulu degilse baska motora gecmez, durur."""
    k = _voxcpm2.kok()
    ses = ses or _ortak.ayarlar()["tts"].get("voxcpm2_ses") or _voxcpm2.VARSAYILAN_SES
    if not _voxcpm2.kurulu(k):
        mesaj = f"VoxCPM2 kurulu degil: {k} (vendor/voxcpm2 icinde `bash scripts/kur.sh --kok ~/vox`, ya da config tts.voxcpm2_kok)"
        if not dry:
            hata(mesaj)
        print("UYARI: " + mesaj)
    gecici = Path(tempfile.mkdtemp(prefix="sinema_vox_"))
    try:
        metin_dosya = gecici / "metin.txt"
        metin_dosya.write_text("\n".join(_voxcpm2.cumlelere_bol(metin)) + "\n", encoding="utf-8")
        argv = _voxcpm2.argv(k, ses, metin_dosya, gecici / "cikti", dil)
        if dry:
            print("DRY-RUN $ " + " ".join(argv))
            return None
        _bulut_kip.yerel_yol_engelle("yerel TTS (voxcpm2)")
        r = subprocess.run(argv, capture_output=True, text=True, cwd=str(k))
        if r.returncode:
            hata(f"VoxCPM2 basarisiz (rc={r.returncode}; kod icin vendor/voxcpm2/docs/SIK_HATALAR.md):\n"
                 + (r.stderr or r.stdout)[-800:])
        _voxcpm2_cikar(gecici / "cikti", out)
    finally:
        shutil.rmtree(gecici, ignore_errors=True)
    return {"ses": ses, "model": _voxcpm2.MODEL, "lisans": _voxcpm2.LISANS, "yapay": True}


def google_token():
    if os.environ.get("GOOGLE_TTS_API_KEY"):
        return "key", os.environ["GOOGLE_TTS_API_KEY"]
    if shutil.which("gcloud"):
        r = subprocess.run(["gcloud", "auth", "print-access-token"], capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip():
            return "bearer", r.stdout.strip()
    hata("Google TTS kimligi yok: GOOGLE_TTS_API_KEY ayarla veya `gcloud auth login`.")


def tts_google(metin, dil, ses, out, dry):
    cfg = _ortak.ayarlar()["tts"]
    ses = ses or cfg.get("google_ses") or "tr-TR-Chirp3-HD-Achernar"
    lang = "-".join(ses.split("-")[:2]) if "-" in ses else {"tr": "tr-TR", "en": "en-US"}.get(dil, dil)
    govde = {"input": {"text": metin}, "voice": {"languageCode": lang, "name": ses},
             "audioConfig": {"audioEncoding": "LINEAR16", "sampleRateHertz": 48000}}
    if dry:
        print("DRY-RUN POST https://texttospeech.googleapis.com/v1/text:synthesize\n" + json.dumps(govde, ensure_ascii=False, indent=1))
        return
    tur, tok = google_token()
    url = "https://texttospeech.googleapis.com/v1/text:synthesize"
    bas = {"content-type": "application/json"}
    if tur == "key":
        url += "?key=" + tok
    else:
        bas["authorization"] = "Bearer " + tok
        proje = os.environ.get("GOOGLE_CLOUD_PROJECT")
        if proje:
            bas["x-goog-user-project"] = proje
    req = urllib.request.Request(url, data=json.dumps(govde).encode(), headers=bas, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            veri = json.load(r)
    except urllib.error.HTTPError as e:
        hata(f"Google TTS HTTP {e.code}: {e.read().decode('utf-8', 'replace')[:400]}")
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_bytes(base64.b64decode(veri["audioContent"]))


def tts_gemini(metin, ses, out, dry):
    """Gemini TTS (Google bulut, AI Studio anahtari): 24 kHz mono WAV gelir, proje standardina (48 kHz 24-bit mono) cevrilir."""
    ses = ses or _ortak.ayarlar()["tts"].get("gemini_ses") or _google_medya.VARSAYILAN_SES
    govde = {"contents": [{"role": "user", "parts": [{"text": metin}]}],
             "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {"voiceConfig": {"voice": ses}}}}
    if dry:
        print("DRY-RUN POST gemini-3.8-flash-tts:generateContent\n" + json.dumps(govde, ensure_ascii=False, indent=1))
        return
    try:
        ham = _google_medya.ses_cagrisi(_google_medya.GEMINI_TTS, govde, "ses")
        veri = _google_medya.wav_yap(ham, 48000, 1)
    except _google_medya.MedyaHatasi as e:
        hata(str(e))
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    Path(out).write_bytes(veri)


def tts(metin, dil, saglayici, ses, ref, out, dry=False, yeniden=False):
    if Path(out).exists() and not yeniden and not dry:
        print(f"var, atlandi: {out}")
        return
    cfg = _ortak.ayarlar()["tts"]
    if not saglayici and cfg.get("varsayilan") == _google_medya.GEMINI_TTS:
        saglayici = _google_medya.GEMINI_TTS  # bulut secimi tum dillerde gecerli: "ingilizce" yerel ayari ezmez
    saglayici = saglayici or (cfg.get("ingilizce") if dil == "en" and cfg.get("ingilizce") else cfg.get("varsayilan", "chatterbox"))
    if saglayici == "gemini":
        saglayici = _google_medya.GEMINI_TTS
    if saglayici == "kokoro" and dil != "en":
        print("UYARI: Kokoro Turkce desteklemez; chatterbox kullaniliyor.")
        saglayici = "chatterbox"
    print(f"TTS [{saglayici}, {dil}] -> {out}")
    ek = None
    if saglayici == "voxcpm2":
        ek = tts_voxcpm2(metin, dil, ses, out, dry)
    elif saglayici == "chatterbox":
        tts_chatterbox(metin, dil, ref, out, dry)
    elif saglayici == "kokoro":
        tts_kokoro(metin, ses, out, dry)
    elif saglayici == "google":
        tts_google(metin, dil, ses, out, dry)
    elif _google_medya.secim_konusma(saglayici):
        tts_gemini(metin, ses, out, dry)
    else:
        hata(f"bilinmeyen saglayici: {saglayici}")
    if not dry and Path(out).exists():
        yan = {"saglayici": saglayici, "dil": dil, "metin": metin, "ses": ses, "ref": ref, **(ek or {})}
        Path(str(out) + ".json").write_text(json.dumps(yan, ensure_ascii=False, indent=1), encoding="utf-8")


def k_tts(a):
    tts(a.metin, a.dil, a.saglayici, a.ses, a.ref, a.out, a.dry_run, a.yeniden)


def k_toplu(a):
    film = _ortak.film_yolu(a.film)
    plan = _ortak.json_oku(film / "06_ses" / "sound.json")
    n = 0
    for it in plan.get("items", []):
        if it.get("tur") != "vo":
            continue
        n += 1
        out = film / it["out"]
        ref = str(film / it["ref"]) if it.get("ref") else None
        tts(it["metin"], it.get("dil", "tr"), it.get("saglayici"), it.get("ses"), ref, str(out), a.dry_run, a.yeniden)
        if it.get("ref") and not a.dry_run:
            _ortak.haklar_ekle(film, "people", {"file": it["ref"], "use": "ses klonlama referansi",
                                                "consent": it.get("izin", "BELIRTILMEDI")})
    print(f"{n} VO ogesi islendi.")


def mesafe_lpf(mesafe):
    """Atmosferik yuksek frekans sonumlemesi (Zone of Interest kurali: >15 m icin kademeli LPF)."""
    m = float(mesafe or 0)
    if m <= 15.0:
        return ""
    hz = max(1200, int(round(12000 * (15.0 / m) ** 0.75)))
    return f"lowpass=f={hz}"


def tedavi_filtre(ortam, lufs=-20, mesafe=0.0, ir=None):
    """VO/ses tedavi filtresi. ir verilirse (filter_complex, True), yoksa (af, False) doner."""
    if ortam not in ORTAM:
        hata(f"ortam: {', '.join(ORTAM)}")
    zincir = ORTAM[ortam]
    lpf = mesafe_lpf(mesafe)
    if lpf:
        zincir += "," + lpf
    son = f"loudnorm=I={lufs}:TP=-2:LRA=7,aresample=48000"
    if ir:
        fc = f"[0:a]{zincir}[dry];[1:a]aresample=48000[ir];[dry][ir]afir=dry=10:wet=10,{son}[o]"
        return fc, True
    return f"{zincir},{son}", False


def k_tedavi(a):
    if a.ortam not in ORTAM:
        hata(f"ortam: {', '.join(ORTAM)}")
    ir = getattr(a, "ir", None)
    if ir and not Path(ir).exists():
        hata(f"IR dosyasi yok: {ir}")
    Path(a.out_dir).mkdir(parents=True, exist_ok=True)
    filtre, is_fc = tedavi_filtre(a.ortam, a.lufs, getattr(a, "mesafe", 0.0), ir)
    for f in a.dosyalar:
        out = Path(a.out_dir) / Path(f).name
        if is_fc:
            cmd = ["ffmpeg", "-v", "error", "-y", "-i", f, "-i", str(ir), "-filter_complex", filtre, "-map", "[o]",
                   "-ac", "1", "-c:a", "pcm_s24le", str(out)]
        else:
            cmd = ["ffmpeg", "-v", "error", "-y", "-i", f, "-af", filtre, "-ac", "1", "-c:a", "pcm_s24le", str(out)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode:
            hata(f"tedavi basarisiz ({f}): {r.stderr[-400:]}")
        print(f"{a.ortam}: {out}")


def k_kilitle(a):
    film = _ortak.film_yolu(a.film)
    try:
        ids = _diyalog_kilidi.kilitle(film, a.kaynak, ids=a.vo or None, sure_fn=_ortak.ffprobe_sure)
    except ValueError as exc:
        hata(str(exc))
    print(f"{len(ids)} VO kilitlendi: {', '.join(ids) or '-'} -> {_diyalog_kilidi.kilit_yolu(film)}")


def k_kilit_durum(a):
    film = _ortak.film_yolu(a.film)
    durum = _diyalog_kilidi.kilit_durumu(film)
    if a.json:
        print(json.dumps(durum, ensure_ascii=False, indent=2))
        return
    for vid, d in durum.items():
        print(f"{vid}: {d}")
    if not durum:
        print("VO yok (06_ses/sound.json, tur: vo).")


def k_zamanlama(a):
    film = _ortak.film_yolu(a.film)
    z = _diyalog_kilidi.zamanlama(film, sure_fn=_ortak.ffprobe_sure)
    if a.json:
        print(json.dumps(z, ensure_ascii=False, indent=2))
        return
    for pid, s in sorted(z.items()):
        ek = f" (atempo {s['atempo']})" if s.get("atempo") else ""
        print(f"{pid}: {s['durum']}{ek} | VO {s['vo_s']:g} sn / plan {s['plan_s']:g} sn | {', '.join(s['vo'])}")
        for u in s["uyarilar"]:
            print(f"    UYARI: {u}")
    if not z:
        print("Plana bagli VO yok (sound.json ogesinde 'plan' alani).")


DUDAK_MODEL = {"name": "MuseTalk 1.5", "license": "MIT", "kullanim": "dudak senkronu"}


def dudak_cikti_yolu(film, kaynak_video):
    """Dudak senkronu yeni take surumu: 04_cekim/takes/<kaynak>_dudakN.mp4 (bos ilk N). Kaynak take hic ezilmez."""
    takes = Path(film) / "04_cekim" / "takes"
    n = 1
    while (takes / f"{Path(kaynak_video).stem}_dudak{n}.mp4").exists():
        n += 1
    return takes / f"{Path(kaynak_video).stem}_dudak{n}.mp4"


def _goreli(film, yol):
    try:
        return Path(yol).resolve().relative_to(Path(film).resolve()).as_posix()
    except ValueError:
        return str(yol)


def dudak_kaydet(film, shot, kaynak_video, ses_yolu, cikti):
    """Basarili dudak senkronunu yeni take olarak take-log'a (goz kontrolu gerekli: UYARI) ve modeli rights.json'a yazar."""
    kaynak_take = Path(kaynak_video).stem
    kaynak_satir = next((r for r in reversed(_ortak.take_log(film)) if r.get("take") == kaynak_take), {})
    model = f"{DUDAK_MODEL['name']} ({DUDAK_MODEL['license']})"
    _ortak.take_log_yaz(film, {
        "zaman": datetime.datetime.now().isoformat(timespec="seconds"),
        "shot": shot, "take": Path(cikti).stem, "katman": kaynak_satir.get("katman") or "dudak",
        "genislik": kaynak_satir.get("genislik", ""), "yukseklik": kaynak_satir.get("yukseklik", ""),
        "seed": kaynak_satir.get("seed", ""), "karar": "", "kapi": "UYARI",
        "not": f"dudak senkronu: {model} | kaynak take: {kaynak_take} | ses: {_goreli(film, ses_yolu)} | goz kontrolu gerekli",
    })
    _ortak.haklar_ekle(film, "other_models", dict(DUDAK_MODEL))


def k_dudak(a):
    film = _ortak.film_yolu(a.film) if a.film else _diyalog_kilidi.film_bul(a.ses)
    if a.shot and not film:
        hata("--shot icin --film gerekli (yeni take film klasorune yazilir).")
    if not a.o and not a.shot:
        hata("cikti icin -o ya da --shot (yeni take surumu) verin.")
    if film:
        sorun = _diyalog_kilidi.dudak_sorunu(film, a.ses)
        if sorun:
            hata(sorun, 3)
    cikti = Path(a.o) if a.o else dudak_cikti_yolu(film, a.video)
    if cikti.resolve() == Path(a.video).resolve():
        hata("dudak senkronu ciktisi kaynak videoyu ezemez; baska bir -o verin.")
    cfg = _ortak.ayarlar()
    d = {"video": str(Path(a.video).resolve()), "ses": str(Path(a.ses).resolve()), "cikti": str(cikti.resolve())}
    argv = argv_kur(cfg.get("musetalk_argv") or MUSETALK_ARGV, d)
    print("MuseTalk 1.5 (MIT, MLX portu) [bu Mac'te denenmedi]. Yuz net, kameraya yakin ve 3/4'ten genis olmayan planlarda en iyi sonuc.")
    print("$ " + " ".join(argv))
    if a.dry_run:
        return
    _bulut_kip.yerel_yol_engelle("yerel MuseTalk (dudak senkronu)")
    r = subprocess.run(argv, cwd=cfg.get("musetalk_root") or None)
    if r.returncode:
        hata("MuseTalk basarisiz: config.json musetalk_root ve musetalk_argv'yi kurulumuna gore ayarla.")
    if a.shot:
        if not cikti.is_file():
            hata(f"MuseTalk cikti yazmadi: {cikti}")
        dudak_kaydet(film, a.shot, a.video, a.ses, cikti)
        print(json.dumps({"take": cikti.stem, "cikti": str(cikti), "model": DUDAK_MODEL, "kapi": "UYARI"}, ensure_ascii=False))


def main_args(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    alt = ap.add_subparsers(dest="komut", required=True)
    p = alt.add_parser("tts"); p.add_argument("--metin", required=True); p.add_argument("--dil", default="tr")
    p.add_argument("--saglayici", choices=["chatterbox", "kokoro", "google", "gemini", "voxcpm2"]); p.add_argument("--ses")
    p.add_argument("--ref"); p.add_argument("--out", required=True); p.add_argument("--dry-run", action="store_true")
    p.add_argument("--yeniden", action="store_true")
    p = alt.add_parser("toplu"); p.add_argument("film"); p.add_argument("--dry-run", action="store_true")
    p.add_argument("--yeniden", action="store_true")
    p = alt.add_parser("tedavi"); p.add_argument("dosyalar", nargs="+"); p.add_argument("--ortam", default="kuru")
    p.add_argument("--lufs", type=float, default=-20); p.add_argument("--mesafe", type=float, default=0.0)
    p.add_argument("--ir", help="konvolusyon oda yankisi icin IR wav dosyasi (FFmpeg afir)")
    p.add_argument("--out-dir", required=True)
    p = alt.add_parser("dudak"); p.add_argument("video"); p.add_argument("--ses", required=True)
    p.add_argument("-o", help="cikti mp4 (--shot verilirse bos birakilabilir: yeni take surumu)"); p.add_argument("--dry-run", action="store_true")
    p.add_argument("--film", help="kilit denetimi icin film (verilmezse ses yolundan bulunur)")
    p.add_argument("--shot", help="cikti yeni take surumu olarak bu plana kaydedilir (take-log + rights.json)")
    p = alt.add_parser("kilitle"); p.add_argument("film"); p.add_argument("--vo", action="append", help="yalniz bu VO (tekrarlanabilir)")
    p.add_argument("--kaynak", help="kilidi onaylayan (yonetmen); zorunlu")
    p = alt.add_parser("kilit-durum"); p.add_argument("film"); p.add_argument("--json", action="store_true")
    p = alt.add_parser("zamanlama"); p.add_argument("film"); p.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    {"tts": k_tts, "toplu": k_toplu, "tedavi": k_tedavi, "dudak": k_dudak, "kilitle": k_kilitle,
     "kilit-durum": k_kilit_durum, "zamanlama": k_zamanlama}[a.komut](a)



def main():
    main_args()


if __name__ == "__main__":
    main()

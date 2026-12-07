#!/usr/bin/env python3
"""sinema-studyo dublaj: cok dilli surum, altyazi ve dudak eslemesi (tamami yerel, ucretsiz).

  dublaj.py hazirla <film>                       06_ses/dublaj.json: edit.json diyalog seritleri + sound.json metinleri
  dublaj.py yazi    <wav> [--dil tr] [--kelime]  mlx-whisper ile transkripsiyon (metin + zaman), JSON yazdirir
                                                 --kelime: her kelimenin baslangic/bitis zamani da gelir
  dublaj.py uret    <film> --dil en [--saglayici chatterbox] [--dry-run]
                                                 ceviriyi orijinal sesle (klonlayarak) seslendirir, sureyi yuvaya sigdirir
  dublaj.py srt     <film> --dil en|tr [--kelime]
                                                 08_teslim/altyazi/<slug>.<dil>.srt (42 karakter, en fazla 2 satir)
                                                 --kelime: zamani gercek sesten alir (kelime zaman damgasi; metin yine
                                                 senaryodan) ve kelime vurgulu <slug>.<dil>.ass yan dosyasini da yazar
  dublaj.py surum   <film> --dil en              05_kurgu/edit_en.json (diyalog seritleri dublajla degisir)
  dublaj.py dudak   <film> --dil en [--dry-run]  dublaj.json 'yuzler' planlarini MuseTalk ile yeniden ceker
                                                 -> 04_cekim/takes_en/, edit_en.json bu take'leri kullanir

Ceviri metnini ajan yazar (dublaj.json -> satirlar[].ceviri.<dil>); bu betik ceviri yapmaz.
Ses klonlama rizasi: dublaj, orijinal seslendirenin sesiyle yapilir; izin rights.json -> people'da olmali.
Sonra: kurgu_cikar.py <film> --edit 05_kurgu/edit_en.json  (ciktilar _en ekiyle yazilir)
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _altyazi  # noqa: E402
import _diyalog_kilidi  # noqa: E402
import _bulut_kip  # noqa: E402
import _ortak  # noqa: E402
from _ortak import hata, json_oku, json_yaz  # noqa: E402

WHISPER_ARGV = [sys.executable, "-m", "mlx_whisper.cli", "{ses}", "--model", "{model}", "--language", "{dil}",
                "--output-format", "json", "--output-dir", "{klasor}"]
TEMPO_MIN, TEMPO_MAX = 0.80, 1.25
SESSIZLIK_DB, SESSIZLIK_MIN_SN = -35, 0.2      # kelime baslarini konusmanin gercek basina yaslamak icin


def yol(film):
    return film / "06_ses" / "dublaj.json"


def k_hazirla(a):
    film = _ortak.film_yolu(a.film)
    if yol(film).exists() and not a.yeniden:
        hata(f"zaten var: {yol(film)} (--yeniden)")
    ed = _ortak.edit_oku(film)
    plan = json_oku(film / "06_ses" / "sound.json", {"items": []})
    metin = {}
    for it in plan.get("items", []):
        if it.get("tur") in ("vo", "ses"):
            metin[it["out"]] = it
            metin[Path(it["out"]).name] = it
    sat = []
    for i, s in enumerate([x for x in ed.get("ses", []) if x.get("rol") == "dialogue"], 1):
        kay = film / s["dosya"]
        it = metin.get(s["dosya"]) or metin.get(Path(s["dosya"]).name) or {}
        sat.append({"id": it.get("id") or f"D{i}", "at": float(s["at"]), "sure": round(_ortak.ffprobe_sure(kay), 3),
                    "kaynak": s["dosya"], "metin": it.get("metin", ""), "ref": it.get("ref") or s["dosya"],
                    "konusan": it.get("konusan", ""), "ortam": it.get("ortam", "kuru"), "ceviri": {}})
    json_yaz(yol(film), {"kaynak_dil": a.kaynak_dil, "diller": [], "satirlar": sat, "yuzler": [],
                         "not": "ceviri.<dil> alanlarini doldur; bos 'metin' icin: dublaj.py yazi <wav>. "
                                "yuzler: [{'shot': 'sc02_sh03'}] dudak eslemesi gereken planlar."})
    bos = [x["id"] for x in sat if not x["metin"]]
    print(f"dublaj.json: {len(sat)} diyalog satiri." + (f" Metni bos: {', '.join(bos)}" if bos else ""))


def whisper(ses, dil, kelime=False):
    _bulut_kip.yerel_yol_engelle("yerel whisper (transkripsiyon)")
    cfg = _ortak.ayarlar()
    klasor = tempfile.mkdtemp(prefix="whisper_")
    d = {"ses": str(Path(ses).resolve()), "model": cfg.get("whisper_model", "mlx-community/whisper-large-v3-turbo"),
         "dil": dil, "klasor": klasor}
    argv = [x.format(**d) for x in (cfg.get("whisper_argv") or WHISPER_ARGV)]
    if kelime and "--word-timestamps" not in argv:
        argv += ["--word-timestamps", "True"]
    r = subprocess.run(argv, capture_output=True, text=True)
    js = list(Path(klasor).glob("*.json"))
    if r.returncode or not js:
        hata("mlx-whisper basarisiz (pip install mlx-whisper; config whisper_argv):\n" + (r.stderr or r.stdout)[-600:])
    return json.loads(js[0].read_text(encoding="utf-8"))


def k_yazi(a):
    j = whisper(a.ses, a.dil, kelime=a.kelime)
    cikti = {"metin": j.get("text", "").strip(),
             "bolumler": [{"bas": round(s["start"], 2), "son": round(s["end"], 2), "metin": s["text"].strip()}
                          for s in j.get("segments", [])]}
    if a.kelime:
        cikti["kelimeler"] = [{**k, "bas": round(k["bas"], 2), "son": round(k["son"], 2)}
                              for k in _altyazi.kelime_listesi(j)]
    print(json.dumps(cikti, ensure_ascii=False, indent=1))


def sigdir(girdi, hedef_sure, cikti, ortam):
    """Dublaj satirini orijinal yuvaya sigdirir: atempo 0.80-1.25, sonra ortam tedavisi."""
    import ses
    d = _ortak.ffprobe_sure(girdi)
    oran = d / hedef_sure if hedef_sure else 1.0
    uygulanan = min(TEMPO_MAX, max(TEMPO_MIN, oran))
    af = (f"atempo={uygulanan:.4f}," if abs(uygulanan - 1) > 0.01 else "") + ses.ORTAM.get(ortam, ses.ORTAM["kuru"])
    af += ",loudnorm=I=-20:TP=-2:LRA=7,aresample=48000"
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(girdi), "-af", af, "-ac", "1", "-c:a", "pcm_s24le",
                        str(cikti)], capture_output=True, text=True)
    if r.returncode:
        hata("sigdirma basarisiz: " + r.stderr[-400:])
    return oran, uygulanan


def k_uret(a):
    import ses
    film = _ortak.film_yolu(a.film)
    db = json_oku(yol(film))
    kl = film / "06_ses" / "dublaj" / a.dil
    uyari = []
    for s in db["satirlar"]:
        m = (s.get("ceviri") or {}).get(a.dil)
        if not m:
            uyari.append(f"{s['id']}: ceviri yok")
            continue
        ham = kl / "ham" / f"{s['id']}.wav"
        son = kl / f"{s['id']}.wav"
        ref = str(film / s["ref"]) if s.get("ref") else None
        ses.tts(m, a.dil, a.saglayici, None, ref, str(ham), a.dry_run, a.yeniden)
        if a.dry_run:
            continue
        oran, uyg = sigdir(ham, s["sure"], son, s.get("ortam", "kuru"))
        s.setdefault("dublaj", {})[a.dil] = str(son.relative_to(film))
        if abs(oran - uyg) > 0.01:
            hedef = int(len(m) / oran * 0.95)
            uyari.append(f"{s['id']}: dublaj %{(oran - 1) * 100:+.0f} uzun/kisa; tempo sinirda kaldi. "
                         f"Ceviriyi ~{hedef} karaktere indir/genislet.")
    if a.dil not in db.get("diller", []):
        db.setdefault("diller", []).append(a.dil)
    if not a.dry_run:
        json_yaz(yol(film), db)
    print("\n".join(uyari) if uyari else f"{a.dil}: tum satirlar uretildi ve yuvaya sigdi.")


def srt_zaman(sn):
    ms = int(round(sn * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def satir_sesi(film, satir, dil, kaynak):
    """Bir diyalog satirinin o dildeki ses dosyasi (yoksa None): kaynak dilde orijinal, degilse dublaj."""
    goreli = satir.get("kaynak") if kaynak else (satir.get("dublaj") or {}).get(dil)
    dosya = film / goreli if goreli else None
    return dosya if dosya and dosya.exists() else None


def sessizlikler(dosya, sure):
    """Ses dosyasindaki sessiz araliklar (ffmpeg silencedetect); olculemezse bos liste."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(dosya), "-af",
                        f"silencedetect=noise={SESSIZLIK_DB}dB:d={SESSIZLIK_MIN_SN}", "-f", "null", "-"],
                       capture_output=True, text=True)
    return _altyazi.sessizlik_araliklari(r.stderr, sure) if r.returncode == 0 else []


def kelimeli_cuelar(film, db, dil, tanima=None, sessizlik=None):
    """Tum diyalog satirlarini gercek sese oturtur. Doner: (cue listesi, sesi olmadigi icin tahmini kalan satirlar)."""
    tanima = tanima or whisper
    sessizlik = sessizlik or sessizlikler
    kaynak = dil == db.get("kaynak_dil", "tr")
    kelimeler, tahmini = [], []
    for s in sorted(db["satirlar"], key=lambda x: x["at"]):
        m = s.get("metin") if kaynak else (s.get("ceviri") or {}).get(dil)
        if not m:
            continue
        ses_dosyasi = satir_sesi(film, s, dil, kaynak)
        tanilan = _altyazi.kelime_listesi(tanima(ses_dosyasi, dil, kelime=True)) if ses_dosyasi else []
        if not tanilan:
            tahmini.append(s["id"])
        else:
            tanilan = _altyazi.sessizlige_yasla(tanilan, sessizlik(ses_dosyasi, s["sure"]))
        hizali = _altyazi.hizala(m, tanilan, s["sure"])
        kelimeler += [{**k, "bas": k["bas"] + s["at"], "son": k["son"] + s["at"], **({"yeni": True} if i == 0 else {})}
                      for i, k in enumerate(hizali)]
    return _altyazi.cue_kur(kelimeler), tahmini


def k_srt_kelime(a, film, db):
    cues, tahmini = kelimeli_cuelar(film, db, a.dil)
    if not cues:
        hata(f"{a.dil} icin metni olan diyalog satiri yok (dublaj.json -> satirlar[].metin / ceviri.{a.dil}).")
    for n, cps in _altyazi.hizli_cuelar(cues):
        print(f"UYARI blok {n}: okuma hizi {cps} karakter/sn (>{_altyazi.OKUMA_SINIRI}). Metni kisalt.")
    if tahmini:
        print("UYARI sesi bulunamadi ya da taninamadi, zaman tahmini (esit dagitim): " + ", ".join(tahmini))
    out = film / "08_teslim" / "altyazi" / f"{film.name}.{a.dil}.srt"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(_altyazi.srt_metni(cues), encoding="utf-8")
    print(f"SRT: {out} ({len(cues)} blok, kelime senkronlu).")
    boyut = (json_oku(film / "05_kurgu" / "edit.json", {}) or {}).get("cozunurluk") or [1920, 1080]
    try:
        _altyazi.ass_yaz(cues, out.with_suffix(".ass"), int(boyut[0]), int(boyut[1]))
        print(f"ASS: {out.with_suffix('.ass')} (kelime vurgulu; Resolve / YouTube icin yan dosya).")
    except ImportError:
        print("ASS yazilmadi: pysubs2 kurulu degil (uv pip install pysubs2). SRT hazir.")
    print(f"Gommek icin: finish.py subs <video> --srt {out} -o <out> [--burn]")


def k_srt(a):
    film = _ortak.film_yolu(a.film)
    db = json_oku(yol(film))
    if a.kelime:
        return k_srt_kelime(a, film, db)
    kaynak = a.dil == db.get("kaynak_dil", "tr")
    bloklar, n = [], 0
    for s in sorted(db["satirlar"], key=lambda x: x["at"]):
        m = s.get("metin") if kaynak else (s.get("ceviri") or {}).get(a.dil)
        if not m:
            continue
        satirlar = textwrap.wrap(m, 42)
        parcalar = [satirlar[i:i + 2] for i in range(0, len(satirlar), 2)] or [[m]]
        dilim = s["sure"] / len(parcalar)
        for k, p in enumerate(parcalar):
            n += 1
            b = s["at"] + k * dilim
            bloklar.append(f"{n}\n{srt_zaman(b)} --> {srt_zaman(b + max(1.0, dilim) - 0.04)}\n" + "\n".join(p))
            cps = len(" ".join(p)) / max(dilim, 0.1)
            if cps > 17:
                print(f"UYARI {s['id']}: okuma hizi {cps:.0f} karakter/sn (>17). Metni kisalt.")
    out = film / "08_teslim" / "altyazi" / f"{film.name}.{a.dil}.srt"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n\n".join(bloklar) + "\n", encoding="utf-8")
    print(f"SRT: {out} ({n} blok). Gommek icin: finish.py subs <video> --srt {out} -o <out> [--burn]")


def k_surum(a):
    film = _ortak.film_yolu(a.film)
    db = json_oku(yol(film))
    ed = _ortak.edit_oku(film)
    eslem = {s["kaynak"]: s.get("dublaj", {}).get(a.dil) for s in db["satirlar"]}
    eksik = [k for k, v in eslem.items() if not v]
    yeni = []
    for s in ed.get("ses", []):
        if s.get("rol") == "dialogue" and eslem.get(s["dosya"]):
            yeni.append({**s, "dosya": eslem[s["dosya"]], "dil": a.dil})
        else:
            yeni.append(s)
    ed["ses"] = yeni
    ed["baslik"] = f"{ed.get('baslik', film.name)} ({a.dil.upper()})"
    out = film / "05_kurgu" / f"edit_{a.dil}.json"
    eski = _ortak.json_oku(out, {}) if out.exists() else {}
    if eski.get("klipler"):
        ed["klipler"] = eski["klipler"]  # dudak eslemesiyle degismis take'leri koru
    json_yaz(out, ed)
    if any(s.get("dil") is None and s.get("rol") == "dialogue" for s in yeni):
        print("UYARI: bazi diyalog seritleri hala kaynak dilde: " + ", ".join(eksik))
    print(f"{out} yazildi. Siradaki: kurgu_cikar.py {film} --edit 05_kurgu/edit_{a.dil}.json")


def k_dudak(a):
    if not a.dry_run:
        _bulut_kip.yerel_yol_engelle("yerel dudak esleme (dublaj)")  # segment WAV'ine/edit dosyasina dokunmadan once
    film = _ortak.film_yolu(a.film)
    degisen = sorted(k for k, v in _diyalog_kilidi.kilit_durumu(film).items() if v == "degisti")
    if degisen:
        hata(f"kilitli VO kilitten sonra degisti: {', '.join(degisen)}; dublaj zamanlamasi eski sese gore. "
             "Yonetmen sesi yeniden kilitlemeli (sinema.py ses kilitle).", 3)
    db = json_oku(yol(film))
    ed_dil = film / "05_kurgu" / f"edit_{a.dil}.json"
    if not ed_dil.exists():
        hata(f"once: dublaj.py surum {a.film} --dil {a.dil}")
    ed = json_oku(ed_dil)
    kes, fps = _ortak.kesmeler(film, _ortak.edit_oku(film))
    log = _ortak.take_log(film)
    hedefler = {y["shot"] for y in db.get("yuzler", [])}
    if not hedefler:
        hata("dublaj.json 'yuzler' bos: dudak eslemesi gereken planlari yaz ([{'shot': 'sc02_sh03'}]).")
    uretilen, basarisiz = 0, []
    for (bas, son, shot), klip in zip(kes, ed["klipler"]):
        if shot not in hedefler:
            continue
        take = Path(klip["take"]).stem if klip.get("take") else _ortak.secili_take(log, shot)
        kaynak = film / (klip["take"] if klip.get("take") else f"04_cekim/takes/{take}.mp4")
        satir = [s for s in db["satirlar"] if s.get("dublaj", {}).get(a.dil) and s["at"] < son and s["at"] + s["sure"] > bas]
        if not satir:
            print(f"{shot}: bu planda {a.dil} dublaj satiri yok, atlandi.")
            continue
        seg = film / "06_ses" / "dublaj" / a.dil / f"_{shot}.wav"
        uz = son - bas
        giris = int(klip.get("giris", 0)) / fps
        girdi, fc, et = [], [], []
        for i, s in enumerate(satir):
            girdi += ["-i", str(film / s["dublaj"][a.dil])]
            ms = int(max(0.0, s["at"] - bas + giris) * 1000)
            fc.append(f"[{i}:a]adelay={ms}|{ms}[d{i}]")
            et.append(f"[d{i}]")
        fc.append("".join(et) + f"amix=inputs={len(et)}:normalize=0,apad,atrim=0:{uz + giris:.3f}[o]")
        hedef = film / "04_cekim" / f"takes_{a.dil}" / f"{Path(kaynak).stem}__{a.dil}.mp4"
        print(f"{shot}: {len(satir)} satir -> {hedef.name}")
        if a.dry_run:
            subprocess.run([sys.executable, str(_ortak.SCRIPTS / "ses.py"), "dudak", str(kaynak), "--ses", str(seg),
                            "-o", str(hedef), "--dry-run"])
            continue
        # Gecici hedeflere yaz; yalniz cocuk basarili olunca yayimla (mevcut WAV/video basarisizlikta korunur).
        seg_gecici = seg.with_name(seg.stem + ".yeni.wav")
        hedef_gecici = hedef.with_name(hedef.stem + ".yeni.mp4")
        seg.parent.mkdir(parents=True, exist_ok=True)
        hedef.parent.mkdir(parents=True, exist_ok=True)
        for g in (seg_gecici, hedef_gecici):
            g.unlink(missing_ok=True)
        r = subprocess.run(["ffmpeg", "-v", "error", "-y", *girdi, "-filter_complex", ";".join(fc), "-map", "[o]", str(seg_gecici)],
                           capture_output=True, text=True)
        if r.returncode:
            seg_gecici.unlink(missing_ok=True)
            hata("segment sesi kurulamadi: " + r.stderr[-400:])
        r = subprocess.run([sys.executable, str(_ortak.SCRIPTS / "ses.py"), "dudak", str(kaynak), "--ses", str(seg_gecici),
                            "-o", str(hedef_gecici)])
        if r.returncode == 0 and hedef_gecici.is_file():
            os.replace(seg_gecici, seg)
            os.replace(hedef_gecici, hedef)
            klip["take"] = str(hedef.relative_to(film))
            uretilen += 1
        else:
            basarisiz.append(shot)
        for g in (seg_gecici, hedef_gecici):
            g.unlink(missing_ok=True)
    if not a.dry_run:
        if basarisiz:
            hata("dudak esleme basarisiz: " + ", ".join(basarisiz) + (
                "; edit dosyasi guncellenmedi." if not uretilen else "; basarili take'ler yazilmadi, tekrar dene."))
        if not uretilen:
            print("dudak eslemesi gereken take uretilmedi; edit dosyasi degismedi.")
            return
        json_yaz(ed_dil, ed)
        print(f"{ed_dil} dudak eslemeli take'lerle guncellendi.")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    alt = ap.add_subparsers(dest="komut", required=True)
    p = alt.add_parser("hazirla"); p.add_argument("film"); p.add_argument("--kaynak-dil", default="tr")
    p.add_argument("--yeniden", action="store_true")
    p = alt.add_parser("yazi"); p.add_argument("ses"); p.add_argument("--dil", default="tr")
    p.add_argument("--kelime", action="store_true")
    p = alt.add_parser("uret"); p.add_argument("film"); p.add_argument("--dil", required=True)
    p.add_argument("--saglayici", choices=["chatterbox", "kokoro", "google"]); p.add_argument("--dry-run", action="store_true")
    p.add_argument("--yeniden", action="store_true")
    p = alt.add_parser("srt"); p.add_argument("film"); p.add_argument("--dil", required=True)
    p.add_argument("--kelime", action="store_true")
    p = alt.add_parser("surum"); p.add_argument("film"); p.add_argument("--dil", required=True)
    p = alt.add_parser("dudak"); p.add_argument("film"); p.add_argument("--dil", required=True)
    p.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    {"hazirla": k_hazirla, "yazi": k_yazi, "uret": k_uret, "srt": k_srt, "surum": k_surum, "dudak": k_dudak}[a.komut](a)


if __name__ == "__main__":
    main()

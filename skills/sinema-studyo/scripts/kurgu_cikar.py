#!/usr/bin/env python3
"""sinema-studyo: edit.json -> kaba kurgu MP4 + DaVinci Resolve icin EDL (CMX3600) ve FCPXML 1.8.

  kurgu_cikar.py Filmler/<slug>                                  # taslak: rough MP4 + EDL + FCPXML
  kurgu_cikar.py Filmler/<slug> --render-yok                     # yalniz EDL + FCPXML
  kurgu_cikar.py Filmler/<slug> --surum master                   # 4K master zaman cizelgesi (eksik 4K'yi listeler)
  kurgu_cikar.py Filmler/<slug> --surum master --upscale-eksik   # eksik 4K'leri finish.py upscale (10-bit HEVC) ile uretir
  kurgu_cikar.py Filmler/<slug> --surum master --master-boyut 1080x1920 --motor realesrgan --upscale-eksik --loudnorm \
      --cikti 08_teslim/masters/<slug>_1080p_ai_LOOK0.mp4      # cam gibi master: AI ham take'e, kurgu sonra
  kurgu_cikar.py Filmler/<slug> --surum master --codec prores    # teslim codec'i: hevc10 (varsayilan) | prores (.mov) | h264
  kurgu_cikar.py Filmler/<slug> --surum master --renk            # ic renkli master: 07_renk/grade.json LUT'lari her klibe
      (temiz master'dan sonra ikinci gecis; ad _RENK; temiz _LOOK0 master'a dokunulmaz)

edit.json: {"fps": 24, "baslik": "...", "cozunurluk": [1920, 1080],
            "klipler": [{"shot": "sc01_sh01", "take": "04_cekim/takes/<take>.mp4", "giris": 12, "cikis": 180}],
            "ses": [{"dosya": "06_ses/muzik/cues/1M1/aday_s43.wav", "at": 0.0, "rol": "music", "gain_db": -4},
                    {"dosya": "06_ses/vo/VO1.wav", "at": 3.2, "rol": "dialogue"}],
            "klip_sesi_db": 0}
ses: ayri seritler (rol: dialogue | music | effects). FCPXML'de rol etiketli bagli klip olarak, kaba kurgu
MP4'te miksli olarak yer alir. "klip_sesi_db": null -> cekim sesi kapatilir (muzik klibi).
giris/cikis kare cinsinden (cikis dahil degil); yoksa tum klip. take bossa take-log'daki SECILDI take kullanilir.
master surumunde her klip icin once ayni cekimin 'kilit' SECILDI take'i, yoksa ayni take aranir; yukseltilmis
take 08_teslim/up_<WxH>_<motor>/<take>.mp4 (eski 4K optik: 08_teslim/4k/; ayni dosya adi: Resolve'da Relink ile
conform). AI yukseltme ham take'e uygulanir, kurgu ve tipografi katmani final cozunurlukte sonra gelir.
Kaba kurgu yalniz duz kesme yapar.
"""
import argparse
import csv
import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _ortak  # noqa: E402
import _bulut_kip  # noqa: E402
import _miks_kaynak  # noqa: E402
import _ses_seviye  # noqa: E402
import _renk  # noqa: E402

ROL = {"dialogue": "dialogue", "music": "music", "effects": "effects", "ambience": "effects", "foley": "effects"}


MOTORLAR = ("auto", "realesrgan", "optical", "hybrid")
TESLIM_CODECLERI = ("hevc10", "prores", "h264")
AI_MODEL = "realesr-animevideov3"
AI_MODEL_FOTO = "realesrgan-x4plus"
# sn/kare [olculdu 2026-11-27, 544x960 -> 1080x1920, M5 Max]: animevideov3 22 sn / 56 kare, hibrit (x4plus) 102 sn / 56 kare
TAHMIN_SN_KARE = {"optical": 0.05, "realesrgan": 0.4, "hybrid": 1.9}


def ai_model_coz(grafik=False, modeller_dir=None):
    """Fotogercekci filmlerde realesrgan-x4plus.bin diskte varsa onu, yoksa ya da grafik/anime ise animevideov3 secer."""
    if grafik:
        return AI_MODEL
    if modeller_dir is None:
        import finish
        _, modeller_dir = finish._realesrgan_bul()
    if modeller_dir and (Path(modeller_dir) / f"{AI_MODEL_FOTO}.bin").is_file():
        return AI_MODEL_FOTO
    repo_kok = Path(__file__).resolve().parents[3]
    if (repo_kok / "vendor" / "videoturko" / "upscaler" / "models" / f"{AI_MODEL_FOTO}.bin").is_file():
        return AI_MODEL_FOTO
    return AI_MODEL


def taslak_uyarisi(olaylar):
    """Master uretiminde taslak (640x384) veya 4 adimli (__a4) take kullaniliyorsa uyari metni doner."""
    for o in olaylar or []:
        ad = str(o.get("take") or Path(o.get("yol") or "").stem).lower()
        meta = o.get("orj") or o.get("meta") or {}
        if "__taslak__" in ad or "__a4" in ad or (meta.get("w") and int(meta["w"]) <= 640):
            return ("UYARI: Master taslak (640x384 / 4 adim) take'lerden uretiliyor; "
                    "gercek 2K/4K detay icin once 'kilit' (1344x768 / 6 adim) cekin.")
    return ""


def upscale(src, hedef, target_size="3840x2160", motor="optical", ai_model=AI_MODEL):
    """Take bazli notr master (LOOK=0): skill ici finish.py upscale, gercek Rec.709, 10-bit HEVC tek kodlama.
    motor=realesrgan ham take'e saf AI uygular (kurgudan ONCE; ogrenilenler.md 19)."""
    return subprocess.run([sys.executable, str(_ortak.SCRIPTS / "finish.py"), "upscale", str(src), "-o", str(hedef),
                           "--size", target_size, "--engine", motor, "--model", ai_model, "--codec", "hevc10"],
                          capture_output=True, text=True)


def master_boyut_coz(secim, coz):
    """--master-boyut WxH verildiyse onu, yoksa edit.json yonune gore 4K'yi (16:9, 9:16, 21:9) doner."""
    if secim:
        w, h = (int(x) for x in str(secim).lower().split("x"))
        return (w, h)
    w, h = coz
    if h > w:
        return (2160, 3840)
    return (3840, 1608) if (w / max(1, h)) > 2.1 else (3840, 2160)


def upscale_klasoru(w, h, motor):
    """08_teslim altindaki take klasoru. Eski 4K optik conform'lar '4k' klasorunde kalir (Resolve relink)."""
    if motor == "optical" and (w, h) in ((3840, 2160), (3840, 1608)):
        return "4k"
    return f"up_{w}x{h}_{motor}"


VEKTOR_KATMANLAR = ("__kod__", "__still__")


def take_motoru(meta, w, h, motor, take=""):
    """Hedefi zaten karsilayan take ve kod/still (cinecode vektor) take'leri GAN'a sokulmaz: yalniz optik olcekleme."""
    if any(k in str(take) for k in VEKTOR_KATMANLAR):
        return "optical"
    if meta and meta.get("w", 0) >= w and meta.get("h", 0) >= h:
        return "optical"
    return motor


def upscale_tahmin_sn(kare, motor):
    return kare * TAHMIN_SN_KARE.get(motor, TAHMIN_SN_KARE["hybrid"])


def motor_coz(motor):
    """auto: realesrgan ikilisi varsa AI, yoksa optik."""
    if motor != "auto":
        return motor
    if _bulut_kip.zorunlu_mu():
        return "optical"
    import finish
    return "realesrgan" if finish._realesrgan_bul()[0] else "optical"


KISA_KLIP_ORAN = 1.5   # plan suresi / klip suresi bundan buyukse kurgu uyarir (Faz 1.2)


def _sn(sn):
    return f"{sn:.1f}".rstrip("0").rstrip(".").replace(".", ",")


def kisa_klip_uyarisi(shot_id, plan_sure, klip_kare, fps):
    """Klip plan suresinin cok altindaysa Turkce uyari, degilse ''. Plan suresini otomatik degistirmez; oneri yazar."""
    if not plan_sure or plan_sure <= 0 or klip_kare <= 0:
        return ""
    klip_sure = klip_kare / fps
    if plan_sure / klip_sure <= KISA_KLIP_ORAN:
        return ""
    yuzde = round(100 * klip_sure / plan_sure)
    return (f"{shot_id}: klip plandan kısa, plan süresinin %{yuzde}'u ({_sn(klip_sure)} sn / plan {_sn(plan_sure)} sn). "
            f"Öneri: planın süresini {_sn(klip_sure)} sn'ye indirin (müzik ve ses zamanlaması plan süresine göre "
            "kuruludur).")


def kisa_klip_uyarilari(film, olaylar, fps):
    """olaylar: [{'shot', 'giris', 'cikis'}]; shotlist duration_s ile karsilastirir."""
    sl = _ortak.json_oku(Path(film) / "03_previz" / "shotlist.json", {"shots": []})
    sureler = {s.get("id"): float(s.get("duration_s") or 0) for s in sl.get("shots") or []}
    uyarilar = []
    for o in olaylar:
        m = kisa_klip_uyarisi(o.get("shot"), sureler.get(o.get("shot"), 0), int(o["cikis"]) - int(o.get("giris", 0)), fps)
        if m:
            uyarilar.append(m)
    return uyarilar


def hata(msg, kod=1):
    print("HATA: " + msg, file=sys.stderr)
    sys.exit(kod)


def probe(yol):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries",
                        "stream=codec_type,width,height,nb_frames,channels:format=duration", "-of", "json", str(yol)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        hata(f"ffprobe okuyamadi: {yol}")
    j = json.loads(r.stdout)
    v = next((s for s in j.get("streams", []) if s.get("codec_type") == "video"), None)
    a = next((s for s in j.get("streams", []) if s.get("codec_type") == "audio"), None)
    if not v:
        hata(f"video akisi yok: {yol}")
    n = v.get("nb_frames")
    if not n or not str(n).isdigit():
        r2 = subprocess.run(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v:0", "-show_entries",
                             "stream=nb_read_frames", "-of", "default=nw=1:nk=1", str(yol)], capture_output=True, text=True)
        n = r2.stdout.strip()
    return {"w": int(v["width"]), "h": int(v["height"]), "kare": int(n),
            "ses": bool(a), "kanal": int(a.get("channels", 2)) if a else 0}


def tc(kare, fps):
    s, f = divmod(int(kare), fps)
    m, s = divmod(s, 60)
    h, m = divmod(m, 60)
    return f"{h:02d}:{m:02d}:{s:02d}:{f:02d}"


def take_log(film):
    p = film / "04_cekim" / "take-log.csv"
    if not p.exists():
        return []
    with open(p, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def secili(log, shot, katman=None):
    r = [x for x in log if x["shot"] == shot and x.get("karar", "").upper() == "SECILDI"
         and (katman is None or x["katman"] == katman)]
    return r[-1]["take"] if r else None


def surum_no(klasor, onek, uzanti):
    """Siradaki surum; `_arsiv/` altina tasinmis eski surumler de sayilir (numara geri donmez)."""
    n = 1
    while any((k / f"{onek}_v{n}{uzanti}").exists() for k in (klasor, klasor / "_arsiv")):
        n += 1
    return klasor / f"{onek}_v{n}{uzanti}"


def edl_yaz(yol, baslik, fps, olaylar):
    satirlar = [f"TITLE: {baslik}", "FCM: NON-DROP FRAME", ""]
    kayit = 3600 * fps                                   # 01:00:00:00
    for i, o in enumerate(olaylar, 1):
        uzun = o["cikis"] - o["giris"]
        satirlar.append(f"{i:03d}  AX       AA/V  C        {tc(o['giris'], fps)} {tc(o['cikis'], fps)} "
                        f"{tc(kayit, fps)} {tc(kayit + uzun, fps)}")
        satirlar.append(f"* FROM CLIP NAME: {o['yol'].name}")
        satirlar.append("")
        kayit += uzun
    yol.write_text("\n".join(satirlar), encoding="utf-8")


def fcpxml_yaz(yol, baslik, fps, cozunurluk, olaylar, sesler=(), overlays=()):
    def r(kare):
        return f"{int(kare)}/{fps}s" if kare else "0s"

    kok = ET.Element("fcpxml", version="1.8")
    res = ET.SubElement(kok, "resources")
    W, H = cozunurluk
    ET.SubElement(res, "format", id="r1", name=f"FFVideoFormat{H}p{fps}", frameDuration=f"1/{fps}s",
                  width=str(W), height=str(H))
    formatlar, varliklar, sayac = {}, {}, 2
    for o in olaylar:
        anahtar = (o["meta"]["w"], o["meta"]["h"])
        if anahtar not in formatlar:
            fid = f"r{sayac}"
            sayac += 1
            formatlar[anahtar] = fid
            ET.SubElement(res, "format", id=fid, frameDuration=f"1/{fps}s", width=str(anahtar[0]), height=str(anahtar[1]))
        if o["yol"] not in varliklar:
            aid = f"r{sayac}"
            sayac += 1
            varliklar[o["yol"]] = aid
            attrs = {"id": aid, "name": o["yol"].stem, "src": o["yol"].resolve().as_uri(), "start": "0s",
                     "duration": r(o["meta"]["kare"]), "hasVideo": "1", "format": formatlar[anahtar]}
            if o["meta"]["ses"]:
                attrs.update(hasAudio="1", audioSources="1", audioChannels=str(o["meta"]["kanal"] or 2),
                             audioRate="48000")
            ET.SubElement(res, "asset", **attrs)
    toplam = sum(o["cikis"] - o["giris"] for o in olaylar)
    lib = ET.SubElement(kok, "library")
    ev = ET.SubElement(lib, "event", name=baslik)
    proj = ET.SubElement(ev, "project", name=yol.stem)
    seq = ET.SubElement(proj, "sequence", format="r1", duration=r(toplam), tcStart="0s", tcFormat="NDF",
                        audioLayout="stereo", audioRate="48k")
    spine = ET.SubElement(seq, "spine")
    ofs = 0
    klipler = []
    for o in olaylar:
        uzun = o["cikis"] - o["giris"]
        el = ET.SubElement(spine, "asset-clip", ref=varliklar[o["yol"]], name=o["yol"].stem, offset=r(ofs),
                           start=r(o["giris"]), duration=r(uzun), format=formatlar[(o["meta"]["w"], o["meta"]["h"])],
                           tcFormat="NDF")
        klipler.append((ofs, ofs + uzun, el, o))
        ofs += uzun
    # ust video seridi (lane="1"): saydam overlay / motion grafik katmanlari (yalniz gercek dosya URI'si; klasor yazilmaz)
    def _ov_dosya_coz(ham_yol: Path) -> Path | None:
        p = Path(ham_yol).resolve()
        if p.is_file():
            return p
        if p.is_dir():
            mov = p.with_suffix(".mov")
            if mov.is_file():
                return mov
            pngler = sorted(p.glob("*.png"))
            return pngler[0] if pngler else None
        return p

    ov_list = list(overlays) if overlays else [
        {"olay_index": idx, "yol": o["overlay"]["yol"], "ad": o["overlay"].get("ad") or f"{o['yol'].stem}_overlay",
         "kare": int(o["overlay"].get("kare_sayisi") or o["overlay"].get("kare") or (o["cikis"] - o["giris"]))}
        for idx, o in enumerate(olaylar)
        if isinstance(o.get("overlay"), dict) and o["overlay"].get("yol")
    ]
    for ov in ov_list:
        idx = int(ov.get("olay_index", -1))
        if not (0 <= idx < len(klipler)):
            continue
        ov_yol = _ov_dosya_coz(Path(ov["yol"]))
        if ov_yol is None:
            continue
        _, _, spine_el, o = klipler[idx]
        uzun = max(1, o["cikis"] - o["giris"])
        ov_kare = max(1, int(ov.get("kare_sayisi") or ov.get("kare") or uzun))
        if ov_yol not in varliklar:
            aid = f"r{sayac}"
            sayac += 1
            varliklar[ov_yol] = aid
            ET.SubElement(
                res, "asset", id=aid, name=str(ov.get("ad") or ov_yol.stem),
                src=ov_yol.as_uri(), start="0s", duration=r(ov_kare), hasVideo="1", format="r1",
            )
        ET.SubElement(
            spine_el, "asset-clip", ref=varliklar[ov_yol], name=str(ov.get("ad") or ov_yol.stem),
            lane="1", offset=r(o["giris"]), start="0s", duration=r(min(uzun, ov_kare)),
            format="r1", tcFormat="NDF",
        )
    # ses seritleri: her ses, basladigi andaki video klibine bagli (connected) klip olur; lane negatif = alt serit
    lane = {"dialogue": -1, "effects": -2, "music": -3}
    for s_ in sesler:
        bas = round(s_["at"] * fps)
        ana = next((k for k in klipler if k[0] <= bas < k[1]), klipler[-1] if klipler else None)
        if not ana:
            continue
        aid = f"r{sayac}"
        sayac += 1
        tam = max(s_["kare"], round(_ortak.ffprobe_sure(s_["yol"]) * fps))
        ET.SubElement(res, "asset", id=aid, name=s_["yol"].stem, src=s_["yol"].resolve().as_uri(), start="0s",
                      duration=r(tam), hasAudio="1", audioSources="1", audioChannels="2", audioRate="48000")
        rol = ROL.get(s_.get("rol", "effects"), "effects")
        a0, _, _, o = ana
        ET.SubElement(ana[2], "asset-clip", ref=aid, name=s_.get("ad") or s_["yol"].stem, lane=str(lane[rol]),
                      offset=r(o["giris"] + (bas - a0)), start=r(round(float(s_.get("trim") or 0) * fps)),
                      duration=r(s_["kare"]), audioRole=rol)
    ET.indent(kok, space="  ")
    govde = ET.tostring(kok, encoding="unicode")
    yol.write_text('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE fcpxml>\n' + govde + "\n", encoding="utf-8")


_SEQ_PATTERNS = (
    (re.compile(r"^(\d{6})\.png$"), "%06d.png"),
    (re.compile(r"^frame_(\d{4})\.png$"), "frame_%04d.png"),
)


def overlay_bul(film, shot_id):
    """03_previz/kod/overlays/ altinda shot_id veya kisa eki (sh01) icin saydam PNG sekansi/tek PNG arar."""
    if not shot_id:
        return None
    kok = Path(film) / "03_previz" / "kod" / "overlays"
    if not kok.is_dir():
        return None
    adaylar = [str(shot_id)]
    if "_" in str(shot_id):
        kisa = str(shot_id).split("_")[-1]
        if kisa and kisa not in adaylar:
            adaylar.append(kisa)
    for ad in adaylar:
        d = kok / ad
        if d.is_dir():
            dosyalar = sorted(p.name for p in d.iterdir() if p.is_file())
            for rx, desen in _SEQ_PATTERNS:
                eslesen = [(int(m.group(1)), fn) for fn in dosyalar if (m := rx.match(fn))]
                if eslesen:
                    eslesen.sort(key=lambda x: x[0])
                    return {
                        "tur": "sekans",
                        "yol": d,
                        "desen": desen,
                        "baslangic": eslesen[0][0],
                        "kare_sayisi": len(eslesen),
                    }
        tek = kok / f"{ad}.png"
        if tek.is_file():
            return {
                "tur": "png",
                "yol": tek,
                "desen": tek.name,
                "baslangic": 0,
                "kare_sayisi": 1,
            }
    return None


def _teslim_kodlayici(codec):
    """master teslim codec'i -> (pix_fmt, overlay format, video bayraklari, ses bayraklari). LOOK=0, Rec.709."""
    if codec == "prores":       # Apple ProRes 422 HQ (finish.py prores_master ile ayni)
        return ("yuv422p10le", ":format=yuv422p10",
                ["-c:v", "prores_ks", "-profile:v", "3", "-pix_fmt", "yuv422p10le", *_ortak.REC709_ETIKET],
                ["-c:a", "pcm_s24le", "-ar", "48000"])
    if codec == "h264":         # H.264 8-bit Rec.709
        return "yuv420p", ":format=yuv420", _ortak.rec709_h264(15), ["-c:a", "aac", "-b:a", "320k"]
    return "yuv420p10le", ":format=yuv420p10", _ortak.rec709_hevc10(13), ["-c:a", "aac", "-b:a", "320k"]


def renk_filtresi(lut_yolu, extra=""):
    """Tek lut3d (guc LUT'a gomulu) + dogrulanmis extra; guvenli tirnaklama _renk.lut3d_filtresi'nde."""
    try:
        return _renk.lut3d_filtresi(lut_yolu, extra)
    except _renk.RenkHatasi as e:
        hata(str(e))


def renk_hazirla(film, klipler, olaylar, dry_run=False):
    """07_renk/grade.json'u cozer, her olaya `renk_vf` yazar (default < sahne < plan). Katman bos ise acik hata.
    dry_run: guc gomulu LUT yalniz adlandirilir, .onbellek'e yazilmaz."""
    try:
        grade, uyarilar = _renk.oku(film)
    except _renk.RenkHatasi as e:
        hata(str(e))
    if not _renk.lut_var(grade):
        hata(_renk.BOS_KATMAN_MESAJI)
    for u in uyarilar:
        print(f"  renk uyarisi: {u}")
    sl = _ortak.json_oku(Path(film) / "03_previz" / "shotlist.json", {"shots": []})
    sahne = {s.get("id"): s.get("scene") for s in sl.get("shots") or [] if isinstance(s, dict)}
    for k, o in zip(klipler, olaylar):
        c = _renk.coz(grade, k.get("shot") or "", sahne.get(k.get("shot"), ""))
        try:
            lut_fn = _renk.karisik_lut_yolu if dry_run else _renk.karisik_lut
            lut = lut_fn(film, c["lut"], float(c["strength"])) if c["lut"] else None
        except _renk.RenkHatasi as e:
            hata(f"{k.get('shot')}: {e}")
        if lut:
            o["renk_vf"] = renk_filtresi(lut, c["extra"])
        elif c["extra"]:
            o["renk_vf"] = c["extra"]
        print(f"  renk {k.get('shot') or '-'}: {c['lut'] or 'LUT yok'} (guc {c['strength']:g}, {c['katman'] or '-'})")


def rough_cmd(cikti, fps, cozunurluk, olaylar, sesler=(), klip_db=0.0, yuksek=False, loudnorm=False, codec=None):
    """yuksek: master ara dosyasi 1080p'de bile 10-bit HEVC CRF 13 (8-bit H.264 CRF 17 detayi yer).
    loudnorm: final miks -14 LUFS / -1 dBTP (tek kodlama; ayrica bitir upscale gecisi gerekmez).
    codec: master teslim codec'i (hevc10 | prores | h264); None = bugunku secim (cozunurluge gore)."""
    W, H = cozunurluk
    is_4k = W >= 3840 or H >= 3840 or yuksek
    pix = "yuv420p10le" if is_4k else "yuv420p"
    if codec:
        pix, ov_fmt_teslim, vcodec_teslim, acodec_teslim = _teslim_kodlayici(codec)
    girdi, filtre, etiket = [], [], []
    in_idx = 0
    gecis_var = len(olaylar) > 1 and any(
        o.get("gecis") in ("dissolve", "fade") and float(o.get("gecis_sn") or 0) > 0
        for o in olaylar[1:]
    )
    tb_ek = ",settb=AVTB" if gecis_var else ""
    sureler = []
    for i, o in enumerate(olaylar):
        v_idx = in_idx
        in_idx += 1
        girdi += ["-i", str(o["yol"])]
        bas, son = o["giris"], o["cikis"]
        sure = (son - bas) / fps
        sureler.append(sure)
        ov = o.get("overlay")
        renk = f"{o['renk_vf']}," if o.get("renk_vf") else ""   # ic renkli master: klibin kendi LUT'u (geciste karismaz)
        if ov:
            ov_idx = in_idx
            in_idx += 1
            if ov["tur"] == "sekans":
                girdi += ["-framerate", str(fps), "-start_number", str(ov["baslangic"]), "-i", str(ov["yol"] / ov["desen"])]
            else:
                girdi += ["-loop", "1", "-framerate", str(fps), "-t", f"{sure:.6f}", "-i", str(ov["yol"])]
            filtre.append(
                f"[{v_idx}:v]trim=start_frame={bas}:end_frame={son},setpts=PTS-STARTPTS,"
                f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos:out_range=tv:out_color_matrix=bt709,crop={W}:{H},"
                f"fps={fps},{renk}setsar=1[vb{i}]"
            )
            filtre.append(f"[{ov_idx}:v]setpts=PTS-STARTPTS,scale={W}:{H}:flags=lanczos,format=rgba,setsar=1[vo{i}]")
            ov_fmt = ov_fmt_teslim if codec else (":format=yuv420p10" if is_4k else ":format=yuv420")
            filtre.append(f"[vb{i}][vo{i}]overlay=0:0:eof_action=pass{ov_fmt},format={pix},setsar=1{tb_ek}[v{i}]")
        else:
            filtre.append(
                f"[{v_idx}:v]trim=start_frame={bas}:end_frame={son},setpts=PTS-STARTPTS,"
                f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos:out_range=tv:out_color_matrix=bt709,crop={W}:{H},"
                f"fps={fps},{renk}format={pix},setsar=1{tb_ek}[v{i}]"
            )
        if o["meta"]["ses"]:
            filtre.append(f"[{v_idx}:a]atrim=start={bas / fps:.6f}:end={son / fps:.6f},asetpts=PTS-STARTPTS,"
                          f"aresample=48000,aformat=channel_layouts=stereo,apad,atrim=0:{sure:.6f}[a{i}]")
        else:
            filtre.append(f"aevalsrc=0|0:d={sure:.6f}:s=48000,aformat=channel_layouts=stereo[a{i}]")
        etiket.append(f"[v{i}][a{i}]")
    # concat/xfade kare ozelliklerinden transfer/primaries'i dusurur; cikis bayraklari tek basina yetmez (bitir qc FAIL verir)
    if gecis_var:
        v_cur, a_cur, t_cur = "[v0]", "[a0]", sureler[0]
        for i in range(1, len(olaylar)):
            o = olaylar[i]
            d_i = sureler[i]
            g_tur = o.get("gecis")
            g_sn = float(o.get("gecis_sn") or 0.0) if g_tur in ("dissolve", "fade") else 0.0
            g_sn = min(g_sn, max(0.0, min(t_cur, d_i) * 0.4))
            v_next = "[vcat]" if i == len(olaylar) - 1 else f"[vx{i}]"
            a_next = "[a_cat]" if i == len(olaylar) - 1 else f"[ax{i}]"
            if g_sn >= 1.0 / fps:
                offset = max(0.0, t_cur - g_sn)
                filtre.append(f"{v_cur}[v{i}]xfade=transition=fade:duration={g_sn:.4f}:offset={offset:.4f}{v_next}")
                filtre.append(f"{a_cur}[a{i}]acrossfade=d={g_sn:.4f}:c1=tri:c2=tri{a_next}")
                t_cur = t_cur + d_i - g_sn
            else:
                filtre.append(f"{v_cur}[v{i}]concat=n=2:v=1:a=0{v_next}")
                filtre.append(f"{a_cur}[a{i}]concat=n=2:v=0:a=1{a_next}")
                t_cur = t_cur + d_i
            v_cur, a_cur = v_next, a_next
        filtre.append("[vcat]setparams=range=tv:colorspace=bt709:color_trc=bt709:color_primaries=bt709[v]")
        toplam = t_cur
        ses_cikis = "[a_cat]"
    else:
        filtre.append("".join(etiket) + f"concat=n={len(olaylar)}:v=1:a=1[vcat][a0]")
        filtre.append("[vcat]setparams=range=tv:colorspace=bt709:color_trc=bt709:color_primaries=bt709[v]")
        toplam = sum(sureler)
        ses_cikis = "[a0]"
    kat = [f"{ses_cikis}volume=0[ak]" if klip_db is None else f"{ses_cikis}volume={klip_db}dB[ak]"]
    et = ["[ak]"]
    for j, s_ in enumerate(sesler):
        idx = in_idx
        in_idx += 1
        girdi += ["-i", str(s_["yol"])]
        ms = int(s_["at"] * 1000)
        fz = ""
        if s_.get("fade_in"):
            fz += f"afade=t=in:d={float(s_['fade_in'])},"
        if s_.get("fade_out"):
            uz = float(s_.get("sure") or (s_["kare"] / fps))
            fz += f"afade=t=out:st={max(0.0, uz - float(s_['fade_out'])):.3f}:d={float(s_['fade_out'])},"
        bas_kes = f"atrim=start={float(s_['trim'])},asetpts=PTS-STARTPTS," if s_.get("trim") else ""
        sure_kes = f"atrim=0:{float(s_['sure']):.3f}," if s_.get("sure") else ""
        kazanc = float(s_.get("gain_db") or 0) + float(s_.get("norm_db") or 0)
        kis = f",volume='{s_['kisma']}':eval=frame" if s_.get("kisma") else ""
        kat.append(f"[{idx}:a]aresample=48000,aformat=channel_layouts=stereo,{bas_kes}{sure_kes}{fz}"
                   f"volume={kazanc:g}dB,adelay={ms}|{ms}{kis}[s{j}]")
        et.append(f"[s{j}]")
    kat.append("".join(et) + f"amix=inputs={len(et)}:normalize=0:duration=first,atrim=0:{toplam:.6f}"
               + (",loudnorm=I=-14.0:TP=-1.0:LRA=11,aresample=48000" if loudnorm else "") + "[a]")
    filtre += kat
    if codec:
        vcodec, acodec = vcodec_teslim, acodec_teslim
    else:
        vcodec = _ortak.rec709_hevc10(13) if is_4k else _ortak.rec709_h264(17, preset="veryfast")
        acodec = ["-c:a", "aac", "-b:a", "320k" if is_4k else "192k"]
    return ["ffmpeg", "-v", "error", "-y"] + girdi + ["-filter_complex", ";".join(filtre), "-map", "[v]", "-map", "[a]",
                                                       *vcodec,
                                                       *acodec, "-movflags", "+faststart", str(cikti)]


def rough_render(cikti, fps, cozunurluk, olaylar, sesler=(), klip_db=0.0, yuksek=False, loudnorm=False, codec=None):
    cmd = rough_cmd(cikti, fps, cozunurluk, olaylar, sesler, klip_db, yuksek, loudnorm, codec)
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        hata("ffmpeg kaba kurgu basarisiz:\n" + r.stderr[-1500:])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("film")
    ap.add_argument("--surum", default="taslak", choices=["taslak", "master"])
    ap.add_argument("--edit", help="edit.json yolu (varsayilan 05_kurgu/edit.json)")
    ap.add_argument("--render-yok", action="store_true", help="MP4 uretme, yalniz EDL + FCPXML")
    ap.add_argument("--upscale-eksik", action="store_true", help="master: eksik 4K'leri uret (klip basina ~3,9 sn/kare)")
    ap.add_argument("--master-boyut", metavar="WxH", help="master hedefi (1920x1080, 2560x1440, 3840x2160, 1080x1920 ...); yoksa 4K")
    ap.add_argument("--motor", default="auto", choices=MOTORLAR,
                    help="master take yukseltme motoru: auto (realesrgan varsa AI), realesrgan, optical, hybrid")
    ap.add_argument("--loudnorm", action="store_true", help="final miksi -14 LUFS'a normalize et")
    ap.add_argument("--codec", choices=TESLIM_CODECLERI,
                    help="yalniz --surum master: teslim codec'i (varsayilan hevc10; prores -> .mov)")
    ap.add_argument("--renk", action="store_true",
                    help="yalniz --surum master: ic renkli master (07_renk/grade.json); ad _RENK, temiz master korunur")
    ap.add_argument("--cikti", help="MP4 cikti yolu (varsayilan 05_kurgu/rough/<slug>_<surum>_vN.mp4)")
    ap.add_argument("--etiket", help="cikti adina ek (varsayilan: edit_<etiket>.json'dan)")
    ap.add_argument("--katman-bindir", action="store_true",
                    help="03_previz/kod/overlays/ altindaki saydam motion graphic katmanlarini videoya bindir")
    ap.add_argument("--kapi-atla", metavar="GEREKCE", help="kapiyi yonetmenin acik gerekcesiyle atla; onaylar.json ve durum raporuna yazilir")
    ap.add_argument("--clamp-onayla", action="store_true",
                    help="master take edit.json cikis degerinden kisa oldugunda kesmeyi kisaltmaya izin ver")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    if a.codec and a.surum != "master":
        ap.error("--codec yalniz --surum master icin gecerli")
    if a.renk and a.surum != "master":
        ap.error("--renk yalniz --surum master icin gecerli")
    if a.renk and a.cikti and "_LOOK0" in Path(a.cikti).name:
        ap.error("--renk ciktisi temiz master adini (_LOOK0) tasiyamaz; _RENK kullanin")
    codec = (a.codec or "hevc10") if a.surum == "master" else None
    uzanti = ".mov" if codec == "prores" else ".mp4"
    if a.cikti and Path(a.cikti).suffix.lower() != uzanti and codec == "prores":
        ap.error("ProRes master cikti uzantisi .mov olmali")

    film = _ortak.film_yolu(a.film)
    ed_yol = (Path(a.edit) if Path(a.edit).exists() else film / a.edit).resolve() if a.edit else film / "05_kurgu" / "edit.json"
    if not ed_yol.exists():
        hata(f"edit.json yok: {ed_yol}")
    ed = json.loads(ed_yol.read_text(encoding="utf-8"))
    fps = int(ed.get("fps", 24))
    coz = tuple(ed.get("cozunurluk", [1920, 1080]))
    motor = "optical"
    if a.surum == "master":
        coz = master_boyut_coz(a.master_boyut, coz)
        motor = motor_coz(a.motor)
    baslik = ed.get("baslik") or film.name
    log = take_log(film)
    if not ed.get("klipler"):
        hata("edit.json 'klipler' bos.")
    import _kapi
    _kapi.uygula(film, "RED TAKE", _kapi.red_secim_sorunu(log, {k.get("shot") for k in ed["klipler"] if k.get("shot")}),
                 a.dry_run, a.kapi_atla, f"kurgu {a.surum}")

    olaylar, eksik_4k = [], []
    for k in ed["klipler"]:
        take = Path(k["take"]).stem if k.get("take") else secili(log, k["shot"])
        if not take:
            hata(f"{k['shot']}: take yazilmamis ve take-log'da SECILDI yok.")
        kaynak = (film / k["take"]).resolve() if k.get("take") else film / "04_cekim" / "takes" / f"{take}.mp4"
        if not kaynak.exists():
            hata(f"klip yok: {kaynak}")
        meta = probe(kaynak)
        giris = int(k.get("giris", 0))
        cikis = int(k.get("cikis", meta["kare"]))
        if not (0 <= giris < cikis <= meta["kare"]):
            hata(f"{k['shot']}: giris/cikis ({giris}/{cikis}) klibin 0..{meta['kare']} araliginda degil.")
        yol, kurgu_take = kaynak, take
        if a.surum == "master":
            kilit = secili(log, k["shot"], "kilit")
            hedef_take = kurgu_take = kilit or take
            yol = film / "08_teslim" / upscale_klasoru(coz[0], coz[1], motor) / f"{hedef_take}.mp4"
            if kilit and kilit != take:
                print(f"  {k['shot']}: kilit take kullaniliyor ({kilit}); giris/cikis DaVinci'de kontrol et.")
            if not yol.exists():
                raw = film / "04_cekim" / "raw" / f"{hedef_take}.avi"
                src = raw if raw.exists() else film / "04_cekim" / "takes" / f"{hedef_take}.mp4"
                eksik_4k.append((src, yol))
                ov = overlay_bul(film, k.get("shot")) if a.katman_bindir else None
                gecis_ek = {gk_: k[gk_] for gk_ in ("gecis", "gecis_sn") if k.get(gk_) is not None}
                olaylar.append({"yol": yol, "giris": giris, "cikis": cikis, "meta": None, "src": src, "orj": meta,
                                "take": kurgu_take, "overlay": ov, **gecis_ek})
                continue
            meta4 = probe(yol)
            if meta4["kare"] <= 0:
                hata(f"{k['shot']}: master take okunamadi (0 kare): {yol}")
            if meta4["kare"] != meta["kare"]:
                if meta4["kare"] < cikis and not a.clamp_onayla:
                    hata(f"{k['shot']}: master take ({meta4['kare']} kare) edit.json cikis ({cikis}) degerinden kisa; "
                         "kesmeyi kisaltmak icin --clamp-onayla verin.", kod=2)
                cikis = min(cikis, meta4["kare"])
                giris = min(giris, max(0, cikis - 1))
            meta = meta4
        ov = overlay_bul(film, k.get("shot")) if a.katman_bindir else None
        gecis_ek = {gk_: k[gk_] for gk_ in ("gecis", "gecis_sn") if k.get(gk_) is not None}
        olaylar.append({"yol": yol, "giris": giris, "cikis": cikis, "meta": meta, "take": kurgu_take, "overlay": ov, **gecis_ek})

    # kapi kurguda gercekten kullanilan take'e bakar (master: kilit take; tasarim 7.7 madde 3)
    plan_klipleri = [{"shot": k["shot"], "take": o["take"],
                      "giris": o["giris"], "cikis": o["cikis"]}
                     for k, o in zip(ed["klipler"], olaylar) if k.get("shot")]
    _kapi.uygula(film, "KESILEMEZ AN", _kapi.kesilemez_sorunu(film, plan_klipleri, fps), a.dry_run, a.kapi_atla,
                 f"kurgu {a.surum}", en_az=_kapi.NIYET_SURUM)

    for uyari_metni in kisa_klip_uyarilari(film, plan_klipleri, fps):
        print(f"UYARI: {uyari_metni}")

    if a.renk:
        renk_hazirla(film, ed["klipler"], olaylar, dry_run=a.dry_run)

    if a.surum == "master":
        uyari = taslak_uyarisi(olaylar)
        if uyari:
            print(uyari)

    if eksik_4k:
        ai_model = ai_model_coz(grafik=False)
        print(f"Eksik master take ({coz[0]}x{coz[1]}, motor={motor}, model={ai_model}): {len(eksik_4k)} klip")
        toplam_sn = 0.0
        take_motorlari = {}
        for src, hedef in eksik_4k:
            m = probe(src) if src.exists() else {"kare": 0, "w": 0, "h": 0}
            tm = take_motoru(m, coz[0], coz[1], motor, take=src.stem)
            take_motorlari[hedef] = tm
            toplam_sn += upscale_tahmin_sn(m["kare"], tm)
            print(f"  - {hedef.name}  (kaynak: {src.name}, {m['w']}x{m['h']}, {m['kare']} kare, {tm})")
        print(f"  Tahmini sure: ~{toplam_sn / 60:.1f} dk [olculdu: 544x960 -> 1080x1920]")
        if not a.upscale_eksik or a.dry_run:
            print("Uretmek icin: --upscale-eksik")
            sys.exit(0 if a.dry_run else 2)
        for src, hedef in eksik_4k:
            hedef.parent.mkdir(parents=True, exist_ok=True)
            print(f"  {coz[0]}x{coz[1]} ({take_motorlari[hedef]}/{ai_model}): {hedef.name} ...", flush=True)
            r = upscale(src, hedef, target_size=f"{coz[0]}x{coz[1]}", motor=take_motorlari[hedef], ai_model=ai_model)
            if r.returncode != 0:
                hata(f"upscale basarisiz ({src.name}):\n{r.stdout[-800:]}{r.stderr[-800:]}")
        for o in olaylar:
            if o["meta"] is None:
                o["meta"] = probe(o["yol"])
                if o["meta"]["kare"] <= 0:
                    hata(f"yukseltilen klip okunamadi (0 kare): {o['yol']}")
                if o["meta"]["kare"] != o["orj"]["kare"]:
                    if o["meta"]["kare"] < o["cikis"] and not a.clamp_onayla:
                        hata(f"{o['take']}: yukseltilen master take ({o['meta']['kare']} kare) cikis ({o['cikis']}) degerinden kisa; "
                             "kesmeyi kisaltmak icin --clamp-onayla verin.", kod=2)
                    o["cikis"] = min(o["cikis"], o["meta"]["kare"])
                    o["giris"] = min(o["giris"], max(0, o["cikis"] - 1))

    sesler = []
    for s_ in ed.get("ses", []):
        if s_.get("muted"):
            continue
        sy = (film / s_["dosya"]).resolve()
        if not sy.exists():
            hata(f"ses dosyasi yok: {sy}")
        uz = float(s_.get("sure") or (_ortak.ffprobe_sure(sy) - float(s_.get("trim") or 0)))
        sesler.append({**s_, "yol": sy, "kare": max(1, round(uz * fps))})
    sesler = _ses_seviye.seviyele(sesler, fps, efekt_tepe=float(ed.get("efekt_tepe_db", _ses_seviye.EFEKT_TEPE_DB)),
                                  kisma_db=float(ed.get("muzik_kisma_db", _ses_seviye.MUZIK_KISMA_DB)),
                                  diyalog_kisma_db=float(ed.get("diyalog_kisma_db", _ses_seviye.DIYALOG_KISMA_DB)))
    for s_ in sesler:
        if "norm_db" in s_:
            print(f"  efekt {Path(s_['dosya']).name}: normalize {s_['norm_db']:+.1f} dB (tepe hedefi "
                  f"{ed.get('efekt_tepe_db', _ses_seviye.EFEKT_TEPE_DB)} dBFS)")
        if s_.get("kisma"):
            print(f"  muzik {Path(s_['dosya']).name}: efekt anlarinda {ed.get('muzik_kisma_db', _ses_seviye.MUZIK_KISMA_DB)} dB kisilir")
    toplam = sum(o["cikis"] - o["giris"] for o in olaylar)
    print(f"Ses seritleri: {len(sesler)} ({', '.join(sorted({x.get('rol', 'effects') for x in sesler})) or '-'})")
    print(f"Zaman cizelgesi: {len(olaylar)} klip, {toplam} kare ({toplam / fps:.2f} sn), {coz[0]}x{coz[1]} @ {fps}")
    for o in olaylar:
        ek = f"  + katman: {o['overlay']['yol'].relative_to(film)}" if o.get("overlay") else ""
        print(f"  {o['yol'].name}  [{o['giris']}-{o['cikis']})  {o['meta']['w']}x{o['meta']['h']}{ek}")
    if a.dry_run:
        return

    exp = film / "05_kurgu" / "export"
    exp.mkdir(parents=True, exist_ok=True)
    etiket = a.etiket or (ed_yol.stem.replace("edit_", "") if ed_yol.stem not in ("edit",) else "")
    onek = f"{film.name}_{a.surum}" + (f"_{etiket}" if etiket else "")
    edl = exp / f"{onek}.edl"
    fcp = exp / f"{onek}.fcpxml"
    edl_yaz(edl, baslik, fps, olaylar)
    fcpxml_yaz(fcp, baslik, fps, coz, olaylar, sesler)
    print(f"EDL   : {edl}\nFCPXML: {fcp}")
    if not a.render_yok:
        if a.cikti:
            cikti = Path(a.cikti) if Path(a.cikti).is_absolute() else film / a.cikti
            cikti.parent.mkdir(parents=True, exist_ok=True)
        else:
            klasor = film / "05_kurgu" / "rough"
            klasor.mkdir(parents=True, exist_ok=True)
            ad = f"{film.name}_{'rough' if a.surum == 'taslak' else 'master'}" + ("_RENK" if a.renk else "")
            cikti = surum_no(klasor, ad + (f"_{etiket}" if etiket else ""), uzanti)
        rough_render(cikti, fps, coz, olaylar, sesler, ed.get("klip_sesi_db", 0),
                     yuksek=a.surum == "master", loudnorm=a.loudnorm, codec=codec)
        print(f"MP4   : {cikti}")
        try:
            edit_rel = ed_yol.resolve().relative_to(film.resolve()).as_posix()
        except ValueError:
            edit_rel = None
        _miks_kaynak.yaz(cikti, film, edit_rel)       # bu MP4 hangi kurgudan geldi: GUI ve pilot bayat ciktiyi tamam saymaz
    print("DaVinci: File > Import > Timeline > .fcpxml (sorun olursa EDL).")


if __name__ == "__main__":
    main()

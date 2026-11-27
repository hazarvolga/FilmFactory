#!/usr/bin/env python3
"""sinema-studyo: edit.json -> kaba kurgu MP4 + DaVinci Resolve icin EDL (CMX3600) ve FCPXML 1.8.

  kurgu_cikar.py Filmler/<slug>                                  # taslak: rough MP4 + EDL + FCPXML
  kurgu_cikar.py Filmler/<slug> --render-yok                     # yalniz EDL + FCPXML
  kurgu_cikar.py Filmler/<slug> --surum master                   # 4K master zaman cizelgesi (eksik 4K'yi listeler)
  kurgu_cikar.py Filmler/<slug> --surum master --upscale-eksik   # eksik 4K'leri finish.py upscale (optik, 10-bit HEVC) ile uretir

edit.json: {"fps": 24, "baslik": "...", "cozunurluk": [1920, 1080],
            "klipler": [{"shot": "sc01_sh01", "take": "04_cekim/takes/<take>.mp4", "giris": 12, "cikis": 180}],
            "ses": [{"dosya": "06_ses/muzik/cues/1M1/aday_s43.wav", "at": 0.0, "rol": "music", "gain_db": -4},
                    {"dosya": "06_ses/vo/VO1.wav", "at": 3.2, "rol": "dialogue"}],
            "klip_sesi_db": 0}
ses: ayri seritler (rol: dialogue | music | effects). FCPXML'de rol etiketli bagli klip olarak, kaba kurgu
MP4'te miksli olarak yer alir. "klip_sesi_db": null -> cekim sesi kapatilir (muzik klibi).
giris/cikis kare cinsinden (cikis dahil degil); yoksa tum klip. take bossa take-log'daki SECILDI take kullanilir.
master surumunde her klip icin once ayni cekimin 'kilit' SECILDI take'i, yoksa ayni take aranir; 4K dosya
08_teslim/4k/<take>.mp4 (ayni dosya adi: Resolve'da Relink ile conform). Kaba kurgu yalniz duz kesme yapar.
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

ROL = {"dialogue": "dialogue", "music": "music", "effects": "effects", "ambience": "effects", "foley": "effects"}


def upscale(src, hedef, target_size="3840x2160"):
    """4K 10-bit notr master (LOOK=0): skill ici finish.py upscale, optik mod, gercek Rec.709, tek kodlama."""
    return subprocess.run([sys.executable, str(_ortak.SCRIPTS / "finish.py"), "upscale", str(src), "-o", str(hedef),
                           "--size", target_size, "--engine", "optical", "--codec", "hevc10"], capture_output=True, text=True)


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
    n = 1
    while (klasor / f"{onek}_v{n}{uzanti}").exists():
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


def fcpxml_yaz(yol, baslik, fps, cozunurluk, olaylar, sesler=()):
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


def rough_cmd(cikti, fps, cozunurluk, olaylar, sesler=(), klip_db=0.0):
    W, H = cozunurluk
    is_4k = W >= 3840
    pix = "yuv420p10le" if is_4k else "yuv420p"
    girdi, filtre, etiket = [], [], []
    in_idx = 0
    for i, o in enumerate(olaylar):
        v_idx = in_idx
        in_idx += 1
        girdi += ["-i", str(o["yol"])]
        bas, son = o["giris"], o["cikis"]
        sure = (son - bas) / fps
        ov = o.get("overlay")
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
                f"fps={fps},setsar=1[vb{i}]"
            )
            filtre.append(f"[{ov_idx}:v]setpts=PTS-STARTPTS,scale={W}:{H}:flags=lanczos,format=rgba,setsar=1[vo{i}]")
            filtre.append(f"[vb{i}][vo{i}]overlay=0:0:eof_action=pass,format={pix},setsar=1[v{i}]")
        else:
            filtre.append(
                f"[{v_idx}:v]trim=start_frame={bas}:end_frame={son},setpts=PTS-STARTPTS,"
                f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos:out_range=tv:out_color_matrix=bt709,crop={W}:{H},"
                f"fps={fps},format={pix},setsar=1[v{i}]"
            )
        if o["meta"]["ses"]:
            filtre.append(f"[{v_idx}:a]atrim=start={bas / fps:.6f}:end={son / fps:.6f},asetpts=PTS-STARTPTS,"
                          f"aresample=48000,aformat=channel_layouts=stereo,apad,atrim=0:{sure:.6f}[a{i}]")
        else:
            filtre.append(f"aevalsrc=0|0:d={sure:.6f}:s=48000,aformat=channel_layouts=stereo[a{i}]")
        etiket.append(f"[v{i}][a{i}]")
    # concat kare ozelliklerinden transfer/primaries'i dusurur; cikis bayraklari tek basina yetmez (bitir qc FAIL verir)
    filtre.append("".join(etiket) + f"concat=n={len(olaylar)}:v=1:a=1[vcat][a0]")
    filtre.append("[vcat]setparams=range=tv:colorspace=bt709:color_trc=bt709:color_primaries=bt709[v]")
    toplam = sum(o["cikis"] - o["giris"] for o in olaylar) / fps
    kat = ["[a0]volume=0[ak]" if klip_db is None else f"[a0]volume={klip_db}dB[ak]"]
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
        kat.append(f"[{idx}:a]aresample=48000,aformat=channel_layouts=stereo,{bas_kes}{sure_kes}{fz}"
                   f"volume={s_.get('gain_db', 0)}dB,adelay={ms}|{ms}[s{j}]")
        et.append(f"[s{j}]")
    kat.append("".join(et) + f"amix=inputs={len(et)}:normalize=0:duration=first,atrim=0:{toplam:.6f}[a]")
    filtre += kat
    vcodec = (["-c:v", "libx265", "-crf", "13", "-preset", "medium", "-pix_fmt", "yuv420p10le", "-tag:v", "hvc1",
               "-x265-params", "colorprim=bt709:transfer=bt709:colormatrix=bt709:range=limited",
               "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"]
              if is_4k else ["-c:v", "libx264", "-crf", "17", "-preset", "medium", "-pix_fmt", "yuv420p",
                             "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv"])
    ab = "320k" if is_4k else "192k"
    return ["ffmpeg", "-v", "error", "-y"] + girdi + ["-filter_complex", ";".join(filtre), "-map", "[v]", "-map", "[a]",
                                                       *vcodec,
                                                       "-c:a", "aac", "-b:a", ab, "-movflags", "+faststart", str(cikti)]


def rough_render(cikti, fps, cozunurluk, olaylar, sesler=(), klip_db=0.0):
    cmd = rough_cmd(cikti, fps, cozunurluk, olaylar, sesler, klip_db)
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
    ap.add_argument("--etiket", help="cikti adina ek (varsayilan: edit_<etiket>.json'dan)")
    ap.add_argument("--katman-bindir", action="store_true",
                    help="03_previz/kod/overlays/ altindaki saydam motion graphic katmanlarini videoya bindir")
    ap.add_argument("--kapi-atla", metavar="GEREKCE", help="kapiyi yonetmenin acik gerekcesiyle atla; onaylar.json ve durum raporuna yazilir")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    film = _ortak.film_yolu(a.film)
    ed_yol = (Path(a.edit) if Path(a.edit).exists() else film / a.edit).resolve() if a.edit else film / "05_kurgu" / "edit.json"
    if not ed_yol.exists():
        hata(f"edit.json yok: {ed_yol}")
    ed = json.loads(ed_yol.read_text(encoding="utf-8"))
    fps = int(ed.get("fps", 24))
    coz = tuple(ed.get("cozunurluk", [1920, 1080]))
    if a.surum == "master":
        coz = (3840, 1608) if (coz[0] / max(1, coz[1])) > 2.1 else (3840, 2160)
    baslik = ed.get("baslik") or film.name
    log = take_log(film)
    if not ed.get("klipler"):
        hata("edit.json 'klipler' bos.")
    import _kapi
    _kapi.uygula(film, "RED TAKE", _kapi.red_secim_sorunu(log, {k.get("shot") for k in ed["klipler"] if not k.get("take")}),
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
            yol = film / "08_teslim" / "4k" / f"{hedef_take}.mp4"
            if kilit and kilit != take:
                print(f"  {k['shot']}: kilit take kullaniliyor ({kilit}); giris/cikis DaVinci'de kontrol et.")
            if not yol.exists():
                raw = film / "04_cekim" / "raw" / f"{hedef_take}.avi"
                src = raw if raw.exists() else film / "04_cekim" / "takes" / f"{hedef_take}.mp4"
                eksik_4k.append((src, yol))
                ov = overlay_bul(film, k.get("shot")) if a.katman_bindir else None
                olaylar.append({"yol": yol, "giris": giris, "cikis": cikis, "meta": None, "src": src, "orj": meta,
                                "take": kurgu_take, "overlay": ov})
                continue
            meta4 = probe(yol)
            if meta4["kare"] != meta["kare"]:
                cikis = min(cikis, meta4["kare"])
                giris = min(giris, cikis - 1)
            meta = meta4
        ov = overlay_bul(film, k.get("shot")) if a.katman_bindir else None
        olaylar.append({"yol": yol, "giris": giris, "cikis": cikis, "meta": meta, "take": kurgu_take, "overlay": ov})

    # kapi kurguda gercekten kullanilan take'e bakar (master: kilit take; tasarim 7.7 madde 3)
    plan_klipleri = [{"shot": k["shot"], "take": o["take"],
                      "giris": o["giris"], "cikis": o["cikis"]}
                     for k, o in zip(ed["klipler"], olaylar) if k.get("shot")]
    _kapi.uygula(film, "KESILEMEZ AN", _kapi.kesilemez_sorunu(film, plan_klipleri, fps), a.dry_run, a.kapi_atla,
                 f"kurgu {a.surum}", en_az=_kapi.NIYET_SURUM)

    if eksik_4k:
        print(f"Eksik 4K master: {len(eksik_4k)} klip")
        toplam_kare = 0
        for src, hedef in eksik_4k:
            n = probe(src)["kare"] if src.exists() else 0
            toplam_kare += n
            print(f"  - {hedef.name}  (kaynak: {src.name}, {n} kare)")
        print(f"  Tahmini sure: ~{toplam_kare * 3.9 / 60:.1f} dk [olculdu: ~3,9 sn/kare]")
        if not a.upscale_eksik or a.dry_run:
            print("Uretmek icin: --upscale-eksik")
            sys.exit(0 if a.dry_run else 2)
        for src, hedef in eksik_4k:
            hedef.parent.mkdir(parents=True, exist_ok=True)
            print(f"  4K: {hedef.name} ...", flush=True)
            r = upscale(src, hedef, target_size=f"{coz[0]}x{coz[1]}")
            if r.returncode != 0:
                hata(f"upscale basarisiz ({src.name}):\n{r.stdout[-800:]}{r.stderr[-800:]}")
        for o in olaylar:
            if o["meta"] is None:
                o["meta"] = probe(o["yol"])
                if o["meta"]["kare"] != o["orj"]["kare"]:
                    o["cikis"] = min(o["cikis"], o["meta"]["kare"])

    sesler = []
    for s_ in ed.get("ses", []):
        sy = (film / s_["dosya"]).resolve()
        if not sy.exists():
            hata(f"ses dosyasi yok: {sy}")
        uz = float(s_.get("sure") or (_ortak.ffprobe_sure(sy) - float(s_.get("trim") or 0)))
        sesler.append({**s_, "yol": sy, "kare": max(1, round(uz * fps))})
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
        klasor = film / "05_kurgu" / "rough"
        klasor.mkdir(parents=True, exist_ok=True)
        cikti = surum_no(klasor, f"{film.name}_{'rough' if a.surum == 'taslak' else 'master'}" + (f"_{etiket}" if etiket else ""), ".mp4")
        rough_render(cikti, fps, coz, olaylar, sesler, ed.get("klip_sesi_db", 0))
        print(f"MP4   : {cikti}")
    print("DaVinci: File > Import > Timeline > .fcpxml (sorun olursa EDL).")


if __name__ == "__main__":
    main()

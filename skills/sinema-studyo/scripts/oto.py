#!/usr/bin/env python3
"""sinema-studyo oto: 3 durakli otonom pilot ve adim-adim rehber durum makinesi.

  sinema.py oto durum  <film> [--json]
  sinema.py oto baslat <film> [--durak 1|2|3] [--dry-run] [--json]
  sinema.py oto adim   <film> [--onayla] [--not "..."] [--dry-run] [--json]
  sinema.py oto durdur <film> [--json]
  sinema.py oto devam  <film> [--durak 1|2|3] [--dry-run] [--json]

Yalniz mevcut sinema.py komutlarini sirayla calistirir; paralel uretim mantigi yazmaz.
Otomatik onaylar `--kaynak otomatik` ile kaydedilir. H3 lisans beyani (h3_lisans_kabul)
ve `--kapi-atla` pilot tarafindan ASLA kullanilmaz.
"""
import argparse
import csv
import datetime
import json
import os
import subprocess
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _ortak  # noqa: E402

VIDEO_UZANTI = frozenset({".mp4", ".mov", ".mkv"})
KATMAN_SECENEK = ("taslak", "orta", "kilit")
ADIM_SECENEK = (4, 6, 8)
BOYUT_SECENEK = ("1920x1080", "2560x1440", "3840x2160", "1080x1920", "1440x2560", "2160x3840")
DIKEY_ESLEME = {"1920x1080": "1080x1920", "2560x1440": "1440x2560", "3840x2160": "2160x3840"}
BOYUT_ETIKET = {"1920x1080": "1080p", "1080x1920": "1080p", "2560x1440": "1440p", "1440x2560": "1440p",
                "3840x2160": "4k", "2160x3840": "4k"}
KATMAN_DK = {"taslak": 1.7, "orta": 6.0, "kilit": 14.0}
KATMAN_PUAN = {"kilit": 40.0, "orta": 30.0, "kod": 25.0, "taslak": 10.0}
DURAK1_ADIMLAR = (
    "sinopsis",
    "sahneler",
    "senaryo",
    "baglanti",
    "plan_taslagi",
    "ses_taslagi",
    "storyboard_tahta",
)


def _json_oku_sessiz(yol, varsayilan=None):
    p = Path(yol)
    if not p.exists():
        return json.loads(json.dumps(varsayilan)) if varsayilan is not None else {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return json.loads(json.dumps(varsayilan)) if varsayilan is not None else {}


def _oto_oku(film):
    return _json_oku_sessiz(
        Path(film) / "oto.json",
        {
            "durum": "hazir",
            "aktif_durak": 1,
            "durdur_istendi": False,
            "baglanti_tamam": False,
            "son_hata": None,
            "guncelleme": None,
            "gecmis": [],
        },
    )


def _oto_yaz(film, veri):
    veri["guncelleme"] = datetime.datetime.now().isoformat(timespec="seconds")
    _ortak.json_yaz(Path(film) / "oto.json", veri)


def _sinema_calistir(komut, args):
    cmd = [sys.executable, str(_ortak.SCRIPTS / "sinema.py"), komut, *[str(x) for x in args]]
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r.returncode, r.stdout, r.stderr


def _take_log_satirlari(film):
    p = Path(film) / "04_cekim" / "take-log.csv"
    if not p.exists():
        return []
    try:
        with p.open(newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f))
    except Exception:  # noqa: BLE001
        return []


def _aspect_coz(shotlist):
    return str((shotlist or {}).get("aspect") or (shotlist or {}).get("aspect_ratio") or "16:9").strip()


def _varsayilan_cozunurluk(shotlist):
    oran = _aspect_coz(shotlist)
    if oran == "9:16":
        return [1080, 1920]
    if oran == "1:1":
        return [1080, 1080]
    return [1920, 1080]


def _kaynak_norm(kayit):
    if not isinstance(kayit, dict):
        return None
    onay = kayit.get("onay") if isinstance(kayit.get("onay"), dict) else {}
    k = str(onay.get("kaynak") or kayit.get("kaynak") or "").strip().lower()
    if k in ("yonetmen", "otomatik"):
        return k
    if str(kayit.get("durum") or "").strip().lower() == "onayli" or kayit.get("onayli"):
        return "yonetmen"
    return None


def _otomatik_onay_sayisi(hikaye, onaylar):
    say = 0
    for bolum in ("sinopsis", "senaryo"):
        b = hikaye.get(bolum)
        if isinstance(b, dict) and b.get("durum") == "onayli" and _kaynak_norm(b) == "otomatik":
            say += 1
    for k in (onaylar.get("kapilar") or {}).values():
        if isinstance(k, dict) and _kaynak_norm(k) == "otomatik":
            say += 1
    for k in (onaylar.get("planlar") or {}).values():
        if isinstance(k, dict):
            if _kaynak_norm(k) == "otomatik":
                say += 1
            else:
                for alt in k.values():
                    if isinstance(alt, dict) and _kaynak_norm(alt) == "otomatik":
                        say += 1
    return say


def _h3_lisans_gerekli(shotlist):
    shots = shotlist.get("shots") or []
    uses_h3 = any(str(s.get("engine") or "h3").lower() == "h3" for s in shots) if shots else True
    if not uses_h3:
        return False
    return shotlist.get("h3_lisans_kabul") is not True


def _cue_sayisi(film):
    for rel in ("06_ses/cue_sheet.json", "06_ses/muzik/cue_sheet.json"):
        cs = _json_oku_sessiz(Path(film) / rel, {})
        if cs.get("cues"):
            return len(cs["cues"])
    return 0


def _video_var(klasor):
    d = Path(klasor)
    if not d.is_dir():
        return False
    return any(p.is_file() and p.suffix.lower() in VIDEO_UZANTI for p in d.iterdir())


def durum_hesapla(film):
    """Film dosyalarindan + oto.json'dan guncel pilot durumunu ve adim listesini hesaplar."""
    film = Path(film).resolve()
    oto = _oto_oku(film)
    hikaye = _json_oku_sessiz(film / "02_senaryo" / "hikaye.json", {})
    senaryo = _json_oku_sessiz(film / "02_senaryo" / "senaryo.json", {})
    shotlist = _json_oku_sessiz(film / "03_previz" / "shotlist.json", {})
    onaylar = _json_oku_sessiz(film / "onaylar.json", {})
    edit = _json_oku_sessiz(film / "05_kurgu" / "edit.json", {})
    takes = _take_log_satirlari(film)

    brief_satir = _ortak.brief_dolu_satir(film / "00_brief" / "brief.md")
    brief_tamam = brief_satir >= _ortak.BRIEF_MIN_ALAN

    sin_dosya = (film / "02_senaryo" / "sinopsis.md").exists()
    sin_meta = hikaye.get("sinopsis") if isinstance(hikaye.get("sinopsis"), dict) else {}
    sin_onayli = sin_dosya and sin_meta.get("durum") == "onayli"

    sahneler = senaryo.get("sahneler") if isinstance(senaryo.get("sahneler"), list) else []
    sahneler_var = len(sahneler) > 0

    sen_meta = hikaye.get("senaryo") if isinstance(hikaye.get("senaryo"), dict) else {}
    sen_onayli = sahneler_var and sen_meta.get("durum") == "onayli"
    sen_detayli = sahneler_var and any(
        isinstance(s, dict) and (s.get("metin") or s.get("diyalog") or s.get("aksiyon") or s.get("gorsel"))
        for s in sahneler
    )

    shots = shotlist.get("shots") if isinstance(shotlist.get("shots"), list) else []
    plan_var = len(shots) > 0
    cue_say = _cue_sayisi(film)
    ses_var = cue_say > 0

    previz_dir = film / "03_previz"
    tahta_var = previz_dir.is_dir() and any(previz_dir.glob("storyboard*.png"))

    baglanti_tamam = bool(oto.get("baglanti_tamam")) or (sen_onayli and plan_var)
    cekim_tamam = len(takes) > 0
    kurgu_tamam = bool(edit.get("klipler")) and _video_var(film / "05_kurgu" / "rough")
    master_tamam = _video_var(film / "08_teslim" / "masters")
    lisans_tamam = (film / "08_teslim" / "LICENSE_REPORT.md").exists()

    def _adim(aid, ad, durak, sekme, durum, kaynak, ozet):
        return {
            "id": aid,
            "ad": ad,
            "durak": durak,
            "sekme": sekme,
            "durum": durum,
            "kaynak": kaynak,
            "ozet": ozet,
        }

    adimlar = [
        _adim(
            "brief", "Brief", 1, "brief",
            "tamam" if brief_tamam else "bekliyor",
            "yonetmen" if brief_tamam else None,
            f"{brief_satir}/{_ortak.BRIEF_MIN_ALAN} satir dolu",
        ),
        _adim(
            "sinopsis", "Sinopsis", 1, "brief",
            "tamam" if sin_onayli else ("hazir" if sin_dosya else "bekliyor"),
            _kaynak_norm(sin_meta) if sin_onayli else None,
            "Onayli" if sin_onayli else ("Taslak hazir, onay bekliyor" if sin_dosya else "Henuz uretilmedi"),
        ),
        _adim(
            "sahneler", "Sahne Listesi", 1, "brief",
            "tamam" if sahneler_var else "bekliyor",
            None,
            f"{len(sahneler)} sahne" if sahneler_var else "Henuz olusturulmadi",
        ),
        _adim(
            "senaryo", "Senaryo", 1, "brief",
            "tamam" if sen_onayli else ("hazir" if sen_detayli else "bekliyor"),
            _kaynak_norm(sen_meta) if sen_onayli else None,
            "Onayli" if sen_onayli else ("Taslak hazir, onay bekliyor" if sen_detayli else "Henuz yazilmadi"),
        ),
        _adim(
            "baglanti", "Baglanti Denetimi", 1, "mimari",
            "tamam" if baglanti_tamam else "bekliyor",
            None,
            "Temiz" if baglanti_tamam else "Denetlenmedi",
        ),
        _adim(
            "plan_taslagi", "Plan Taslagi", 1, "storyboard",
            "tamam" if plan_var else "bekliyor",
            None,
            f"{len(shots)} plan" if plan_var else "Henuz uretilmedi",
        ),
        _adim(
            "ses_taslagi", "Ses ve Muzik Taslagi", 1, "besteci",
            "tamam" if ses_var else "bekliyor",
            None,
            f"{cue_say} cue" if ses_var else "Henuz uretilmedi",
        ),
        _adim(
            "storyboard_tahta", "Storyboard Tahtasi", 1, "storyboard",
            "tamam" if tahta_var else "bekliyor",
            _kaynak_norm((onaylar.get("kapilar") or {}).get("storyboard")) if tahta_var else None,
            "Tahta hazir" if tahta_var else "Henuz olusturulmadi",
        ),
        _adim(
            "cekim", "Cekim (AI / Kod)", 2, "cekim",
            "tamam" if cekim_tamam else "bekliyor",
            None,
            f"{len(takes)} take" if cekim_tamam else "Cekim bekleniyor",
        ),
        _adim(
            "kurgu", "Kurgu", 2, "kurgu",
            "tamam" if kurgu_tamam else "bekliyor",
            None,
            "Kaba kurgu hazir" if kurgu_tamam else "Kurgu bekleniyor",
        ),
        _adim(
            "master", "1080p / 4K Master", 3, "master",
            "tamam" if master_tamam else "bekliyor",
            None,
            "Master hazir" if master_tamam else "Master bekleniyor",
        ),
        _adim(
            "lisans", "Lisans Raporu", 3, "lisans",
            "tamam" if lisans_tamam else "bekliyor",
            None,
            "Rapor hazir" if lisans_tamam else "Rapor bekleniyor",
        ),
    ]

    son_tamam = None
    ilk_eksik = None
    for x in adimlar:
        if x["durum"] == "tamam":
            son_tamam = x
        elif ilk_eksik is None:
            ilk_eksik = x

    durak1_bitti = all(x["durum"] == "tamam" for x in adimlar if x["durak"] == 1)
    durak2_bitti = all(x["durum"] == "tamam" for x in adimlar if x["durak"] == 2)
    durak3_bitti = all(x["durum"] == "tamam" for x in adimlar if x["durak"] == 3)
    hepsi_bitti = ilk_eksik is None

    kayitli_durum = oto.get("durum") or "hazir"
    kayitli_durak = int(oto.get("aktif_durak") or 1)
    if hepsi_bitti:
        durum = "tamam"
    elif kayitli_durum in ("calisiyor", "duraklatildi", "hata"):
        durum = kayitli_durum
    elif durak3_bitti and kayitli_durak == 3:
        durum = "tamam"
    elif durak2_bitti and kayitli_durak == 2:
        durum = "tamam"
    elif durak1_bitti and kayitli_durak == 1:
        durum = "tamam"
    else:
        durum = "hazir"

    mevcut_asama = son_tamam["id"] if son_tamam else "brief"
    sonraki_adim = ilk_eksik["id"] if ilk_eksik else None
    sonraki_sekme = ilk_eksik["sekme"] if ilk_eksik else "lisans"
    aktif_durak = ilk_eksik["durak"] if ilk_eksik else 3

    if hepsi_bitti:
        ozet = "Tum asamalar tamamlandi. Film teslime hazir."
    elif durum == "duraklatildi":
        ozet = f"Pilot duraklatildi. Siradaki adim: {ilk_eksik['ad']}."
    elif durum == "hata" and oto.get("son_hata"):
        ozet = f"Pilot hata nedeniyle durdu: {oto['son_hata']}"
    elif ilk_eksik["durum"] == "hazir":
        ozet = f"Oneri hazir ({ilk_eksik['ad']}). Inceleyip onaylayabilir veya sonraki asamaya gecebilirsiniz."
    else:
        ozet = f"Siradaki adim: {ilk_eksik['ad']} (Durak {ilk_eksik['durak']})."

    oran = _aspect_coz(shotlist)
    coz = _varsayilan_cozunurluk(shotlist)
    return {
        "film": film.name,
        "aspect_ratio": oran,
        "durum": durum,
        "aktif_durak": aktif_durak,
        "mevcut_asama": mevcut_asama,
        "sonraki_adim": sonraki_adim,
        "sonraki_sekme": sonraki_sekme,
        "ozet": ozet,
        "otomatik_onay_sayisi": _otomatik_onay_sayisi(hikaye, onaylar),
        "h3_lisans_gerekli": _h3_lisans_gerekli(shotlist),
        "durdur_istendi": bool(oto.get("durdur_istendi")),
        "gpu_tahmin_dk": 0.0,
        "katman": "taslak",
        "adim": 4,
        "boyut": f"{coz[0]}x{coz[1]}",
        "uyarilar": [],
        "adimlar": adimlar,
        "calistirilan": [],
        "son_hata": oto.get("son_hata"),
    }


def _durak1_komutlari(film, adim_id, adim_durum):
    """Bir Durak 1 adimi icin calistirilacak (komut, args, aciklama) listesini dondurur."""
    f = str(film)
    if adim_id == "sinopsis":
        cmds = []
        if adim_durum != "hazir":
            cmds.append(("hikaye", ["sinopsis", f]))
        cmds.append(("hikaye", ["onayla", f, "sinopsis", "--not", "Otomatik pilot (Durak 1)", "--kaynak", "otomatik"]))
        return cmds
    if adim_id == "sahneler":
        return [("hikaye", ["sahneler", f])]
    if adim_id == "senaryo":
        cmds = []
        if adim_durum != "hazir":
            cmds.append(("hikaye", ["senaryo", f]))
        cmds.append(("hikaye", ["onayla", f, "senaryo", "--not", "Otomatik pilot (Durak 1)", "--kaynak", "otomatik"]))
        return cmds
    if adim_id == "baglanti":
        return [("hikaye", ["baglanti", f, "--json"])]
    if adim_id == "plan_taslagi":
        return [("hikaye", ["plan-taslagi", f, "--yaz"])]
    if adim_id == "ses_taslagi":
        return [("hikaye", ["ses-taslagi", f, "--yaz", "--cue-olarak-uygula"])]
    if adim_id == "storyboard_tahta":
        return [("storyboard", ["tahta", f])]
    return []


def _baglanti_sorunu_var(stdout):
    try:
        j = json.loads(stdout)
    except Exception:  # noqa: BLE001
        return None
    sorunlar = j.get("sorunlar") or j.get("hatalar") or []
    yeni = j.get("yeni_oneriler") or []
    if sorunlar:
        return f"baglanti denetiminde {len(sorunlar)} sorun bulundu; once continuity.json'u duzeltin."
    if isinstance(yeni, list) and len(yeni) > 0:
        return f"baglanti denetiminde {len(yeni)} kayitsiz oge var (yeni_oneriler); once Sureklilik'e ekleyin."
    if j.get("temiz") is False:
        return "baglanti denetimi temiz degil; continuity.json baglantilarini kontrol edin."
    return None


def _mlx_bosalt():
    """MLX-Serve'de yuklu modelleri H3 oncesi bellekten bosaltir (cevrimdisiysa sessizce gecer)."""
    base = _ortak.mlx_url()
    try:
        with urllib.request.urlopen(f"{base}/v1/models", timeout=3) as r:
            data = json.loads(r.read().decode("utf-8", errors="replace"))
    except Exception:  # noqa: BLE001
        return []
    bosaltilan = []
    for m in data.get("data") or []:
        mid = m.get("id")
        if not mid:
            continue
        state = str(m.get("state") or "").lower()
        if state and state not in ("loaded", "ready", "active"):
            continue
        try:
            req = urllib.request.Request(
                f"{base}/v1/unload-model",
                data=json.dumps({"model": mid}).encode("utf-8"),
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=5):
                bosaltilan.append(mid)
        except Exception:  # noqa: BLE001
            continue
    return bosaltilan


def _cue_sheet_oku(film):
    for rel in ("06_ses/cue_sheet.json", "06_ses/muzik/cue_sheet.json"):
        p = Path(film) / rel
        if p.exists():
            return p, _json_oku_sessiz(p, {})
    return None, {}


def _en_iyi_muzik_adayi(film, cid, cue):
    cdir = Path(film) / "06_ses" / "muzik" / "cues" / cid
    qc = _json_oku_sessiz(cdir / "qc.json", [])
    if isinstance(qc, list) and qc:
        sirali = sorted(
            [x for x in qc if isinstance(x, dict) and x.get("dosya")],
            key=lambda x: float(x.get("puan") or 0),
            reverse=True,
        )
        if sirali:
            return sirali[0]["dosya"]
    if cue.get("adaylar"):
        return cue["adaylar"][-1]
    if cdir.is_dir():
        wavs = sorted(p for p in cdir.glob("aday*.wav") if p.is_file())
        if wavs:
            return str(wavs[-1].relative_to(film))
    return None


def _take_puanla(satir):
    katman = str(satir.get("katman") or "taslak").strip().lower()
    puan = KATMAN_PUAN.get(katman, 10.0)
    kapi = str(satir.get("kapi") or "").strip().upper()
    if kapi == "GECTI":
        puan += 20.0
    elif kapi == "RED":
        puan -= 15.0
    try:
        gur = float(satir.get("gurultu") or 0)
        puan -= min(10.0, max(0.0, gur) * 2.0)
    except ValueError:
        pass
    return puan


def _dailies_oto_sec(film):
    """take-log.csv'de SECILDI olmayan her plan icin en yuksek puanli take'i SECILDI isaretler."""
    p = Path(film) / "04_cekim" / "take-log.csv"
    if not p.exists():
        return 0
    with p.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        sutunlar = list(reader.fieldnames or [])
        satirlar = list(reader)
    if not satirlar or not sutunlar:
        return 0

    gruplar = {}
    for idx, r in enumerate(satirlar):
        sid = r.get("shot") or ""
        if sid:
            gruplar.setdefault(sid, []).append(idx)

    degisti = 0
    for _, indeksler in gruplar.items():
        if any(str(satirlar[i].get("karar") or "").upper() == "SECILDI" for i in indeksler):
            continue
        en_iyi = max(indeksler, key=lambda i: (_take_puanla(satirlar[i]), i))
        satirlar[en_iyi]["karar"] = "SECILDI"
        if str(satirlar[en_iyi].get("kapi") or "").upper() == "RED" and not str(satirlar[en_iyi].get("not") or "").strip():
            satirlar[en_iyi]["not"] = "Otomatik pilot secimi"
        degisti += 1

    if degisti:
        with p.open("w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=sutunlar)
            w.writeheader()
            for r in satirlar:
                w.writerow({k: r.get(k, "") for k in sutunlar})
    return degisti


def _en_yeni_ses_dosyasi(film):
    film = Path(film)
    adaylar = [
        film / "06_ses" / "mix" / "mix_youtube_14lufs.wav",
        film / "06_ses" / "muzik" / "MX_tam.wav",
    ]
    mix_dir = film / "06_ses" / "mix"
    if mix_dir.is_dir():
        adaylar = [adaylar[0], *sorted(mix_dir.glob("mix-v*.wav"), reverse=True), adaylar[1]]
    for p in adaylar:
        if p.is_file():
            return p.relative_to(film).as_posix()
    _, cs = _cue_sheet_oku(film)
    for c in cs.get("cues") or []:
        sec = c.get("secili")
        if sec and (film / sec).is_file():
            return str(sec)
    return None


def _edit_json_hazirla(film):
    """SECILDI take'lerden ve secili muzikten 05_kurgu/edit.json'i otomatik doldurur."""
    film = Path(film)
    sl = _json_oku_sessiz(film / "03_previz" / "shotlist.json", {"shots": []})
    log = _take_log_satirlari(film)
    ed_yol = film / "05_kurgu" / "edit.json"
    ed = _json_oku_sessiz(
        ed_yol,
        {"fps": int(sl.get("fps") or 24), "baslik": sl.get("film") or film.name, "cozunurluk": _varsayilan_cozunurluk(sl), "klipler": [], "ses": []},
    )
    secili_by_shot = {}
    for r in log:
        if str(r.get("karar") or "").upper() == "SECILDI" and r.get("shot") and r.get("take"):
            secili_by_shot[r["shot"]] = r["take"]

    klipler = []
    sirali_idler = [s["id"] for s in sl.get("shots") or [] if s.get("id")]
    for sid in sirali_idler + [k for k in secili_by_shot if k not in sirali_idler]:
        t = secili_by_shot.get(sid)
        if t:
            klipler.append({"shot": sid, "take": f"04_cekim/takes/{t}.mp4"})
    if klipler:
        ed["klipler"] = klipler

    if not ed.get("ses"):
        ses_rel = _en_yeni_ses_dosyasi(film)
        if ses_rel:
            ed["ses"] = [{"dosya": ses_rel, "at": 0.0, "rol": "music", "gain_db": 0}]
    if ed.get("ses"):
        ed["klip_sesi_db"] = None

    ed_yol.parent.mkdir(parents=True, exist_ok=True)
    _ortak.json_yaz(ed_yol, ed)
    return ed


def _overlay_var(film):
    d = Path(film) / "03_previz" / "kod" / "overlays"
    if not d.is_dir():
        return False
    return any(d.iterdir())


def _en_yeni_rough_mp4(film):
    film = Path(film)
    for klasor in (film / "05_kurgu" / "rough", film / "05_kurgu"):
        if klasor.is_dir():
            mp4ler = sorted(
                (p for p in klasor.iterdir() if p.is_file() and p.suffix.lower() in VIDEO_UZANTI),
                key=lambda p: p.stat().st_mtime,
                reverse=True,
            )
            if mp4ler:
                return mp4ler[0]
    return None


def _adim_varsayilan(katman, adim_val):
    if adim_val is None:
        return 4 if katman == "taslak" else 6
    return int(adim_val)


def _durak2_plan(film, katman, adim_val):
    """Durak 2 icin planlanan komut listesi ve GPU dakika tahminini uretir."""
    film = Path(film)
    sl = _json_oku_sessiz(film / "03_previz" / "shotlist.json", {"shots": []})
    shots = sl.get("shots") or []
    log = _take_log_satirlari(film)
    plan = []

    _, cs = _cue_sheet_oku(film)
    cues = cs.get("cues") or []
    if cues and not any(c.get("secili") for c in cues):
        c0 = cues[0]
        cid = c0["id"]
        tema = c0.get("tema") or "A"
        plan.append(("muzik", "onay", ["ver", str(film), "--kapi", "tema", "--tema", tema, "--kaynak", "otomatik", "--not", "Otomatik pilot (Durak 2)"]))
        plan.append(("muzik", "besteci", ["uret", str(film), "--cue", cid, "--mod", "metin", "--aday", "1"]))
        plan.append(("muzik", "besteci", ["qc", str(film), "--cue", cid]))

    kod_var_shots = [s["id"] for s in shots if str(s.get("engine") or "").lower() == "kod"]
    kod_cekilen = {r.get("shot") for r in log if str(r.get("katman") or "").lower() == "kod"}
    if any(sid not in kod_cekilen for sid in kod_var_shots):
        plan.append(("kod_cekim", "kod", [str(film), "--json"]))

    h3_shots = [s["id"] for s in shots if str(s.get("engine") or "h3").lower() == "h3"]
    h3_cekilen = {r.get("shot") for r in log if str(r.get("katman") or "").lower() == katman}
    eksik_h3 = [sid for sid in h3_shots if sid not in h3_cekilen]
    if eksik_h3:
        plan.append(("h3_cekim", "cekim", [str(film), "--katman", katman, "--adim", str(adim_val)]))

    kurgu_args = [str(film)]
    if _overlay_var(film):
        kurgu_args.append("--katman-bindir")
    plan.append(("kurgu", "kurgu", kurgu_args))

    gpu_dk = round(len(eksik_h3) * KATMAN_DK.get(katman, 1.7), 1)
    return plan, gpu_dk


def _realesrgan_hazir():
    import shutil as _shutil
    ad = _ortak.ayarlar().get("realesrgan") or "realesrgan-ncnn-vulkan"
    repo_kok = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
    adaylar = [
        os.path.expanduser(ad) if os.path.sep in ad else None,
        _shutil.which(ad),
        os.path.join(repo_kok, "vendor", "videoturko", "upscaler", "realesrgan-ncnn-vulkan"),
        os.path.join(repo_kok, "vendor", "videoturko", "tools", "realesrgan", "realesrgan-ncnn-vulkan"),
    ]
    return any(bool(y and os.path.isfile(y) and os.access(y, os.X_OK)) for y in adaylar)


def _durak3_plan(film, boyut):
    film = Path(film)
    sl = _json_oku_sessiz(film / "03_previz" / "shotlist.json", {})
    oran = _aspect_coz(sl)
    hedef_boyut = DIKEY_ESLEME.get(boyut, boyut) if oran == "9:16" else boyut
    # kaba kurgu yalniz on kosul: AI ham take'lere uygulanir, master kurgu final cozunurlukte yeniden kurulur
    # (ogrenilenler.md 19: 1080'e Lanczos ile buyutulmus kurguya AI uygulamak detay kazandirmaz)
    src = _en_yeni_rough_mp4(film)
    tag = BOYUT_ETIKET.get(hedef_boyut, "4k")
    motor = "realesrgan" if _realesrgan_hazir() else "optical"
    hedef = film / "08_teslim" / "masters" / f"{film.name}_{tag}_{'ai' if motor == 'realesrgan' else motor}_LOOK0.mp4"
    kurgu_args = [str(film), "--surum", "master", "--master-boyut", hedef_boyut, "--motor", motor,
                  "--upscale-eksik", "--loudnorm", "--cikti", str(hedef)]
    if _overlay_var(film):
        kurgu_args.append("--katman-bindir")
    return [
        ("master", "kurgu", kurgu_args),
        ("qc", "bitir", ["qc", str(hedef), "--target-lufs", "-14"]),
        ("lisans", "lisans", [str(film)]),
    ], src, hedef


def _durdur_kontrol(film, calistirilan):
    oto = _oto_oku(film)
    if oto.get("durdur_istendi"):
        oto["durum"] = "duraklatildi"
        _oto_yaz(film, oto)
        son = durum_hesapla(film)
        son["calistirilan"] = calistirilan
        return son
    return None


def _hata_kaydet(film, adim_id, mesaj, calistirilan):
    oto = _oto_oku(film)
    oto["durum"] = "hata"
    oto["son_hata"] = f"{adim_id}: {mesaj}"
    _oto_yaz(film, oto)
    son = durum_hesapla(film)
    son["calistirilan"] = calistirilan
    return son


def baslat(film, durak=1, dry_run=False, calistir=None, katman="taslak", adim=None, boyut="1920x1080", mlx_bosalt_fn=None):
    """Secilen durak (1, 2 veya 3) adimlarini sirayla yurutur."""
    film = Path(film).resolve()
    runner_fn = calistir or _sinema_calistir
    adim_val = _adim_varsayilan(katman, adim)
    if adim_val == 4 and katman != "taslak":
        rapor = durum_hesapla(film)
        rapor["durum"] = "hata"
        rapor["son_hata"] = "--adim 4 yalniz taslak katmanda kullanilir."
        rapor["ozet"] = rapor["son_hata"]
        return 2, rapor

    rapor = durum_hesapla(film)
    rapor["katman"] = katman
    rapor["adim"] = adim_val
    rapor["boyut"] = boyut

    if durak == 2 and rapor["h3_lisans_gerekli"]:
        mesaj = (
            "MiniMax H3 lisansi (h3_lisans_kabul) yonetmen tarafindan onaylanmadan "
            "Durak 2 baslatilamaz. Brief sekmesinden H3 lisans onayini verin."
        )
        plan, gpu_dk = _durak2_plan(film, katman, adim_val)
        rapor["gpu_tahmin_dk"] = gpu_dk
        rapor["calistirilan"] = [{"adim": a_id, "komut": [k, *args], "durum": "planlandi"} for a_id, k, args in plan]
        rapor["durum"] = "hazir" if dry_run else "hata"
        rapor["son_hata"] = mesaj
        rapor["ozet"] = mesaj
        return (0 if dry_run else 2), rapor

    if dry_run:
        if durak == 1:
            plan = []
            for x in rapor["adimlar"]:
                if x["durak"] == 1 and x["durum"] != "tamam" and x["id"] in DURAK1_ADIMLAR:
                    for k, args in _durak1_komutlari(film, x["id"], x["durum"]):
                        plan.append({"adim": x["id"], "komut": [k, *args], "durum": "planlandi"})
            rapor["calistirilan"] = plan
            rapor["ozet"] = f"Durak 1 dry-run: {len(plan)} komut planlandi (H3 GPU yok)."
            return 0, rapor
        if durak == 2:
            plan, gpu_dk = _durak2_plan(film, katman, adim_val)
            rapor["gpu_tahmin_dk"] = gpu_dk
            rapor["calistirilan"] = [{"adim": a_id, "komut": [k, *args], "durum": "planlandi"} for a_id, k, args in plan]
            rapor["ozet"] = f"Durak 2 dry-run ({katman}, {adim_val} adim): {len(plan)} komut, tahmini GPU ~{gpu_dk} dk."
            return 0, rapor
        plan, _, _ = _durak3_plan(film, boyut)
        rapor["calistirilan"] = [{"adim": a_id, "komut": [k, *args], "durum": "planlandi"} for a_id, k, args in plan]
        rapor["ozet"] = f"Durak 3 dry-run ({boyut}, -14 LUFS): {len(plan)} komut planlandi."
        return 0, rapor

    oto = _oto_oku(film)
    oto["durum"] = "calisiyor"
    oto["aktif_durak"] = durak
    oto["durdur_istendi"] = False
    oto["son_hata"] = None
    _oto_yaz(film, oto)

    calistirilan = []
    uyarilar = []

    if durak == 1:
        for adim_id in DURAK1_ADIMLAR:
            durdu = _durdur_kontrol(film, calistirilan)
            if durdu is not None:
                return 0, durdu
            guncel = durum_hesapla(film)
            adim_obj = next((x for x in guncel["adimlar"] if x["id"] == adim_id), None)
            if not adim_obj or adim_obj["durum"] == "tamam":
                continue
            for komut, args in _durak1_komutlari(film, adim_id, adim_obj["durum"]):
                rc, out, err = runner_fn(komut, args)
                calistirilan.append({"adim": adim_id, "komut": [komut, *args], "cikis": rc})
                if rc != 0:
                    return 1, _hata_kaydet(film, adim_id, (err or out or f"{komut} cikis {rc}").strip()[-400:], calistirilan)
                if adim_id == "baglanti":
                    sorun = _baglanti_sorunu_var(out)
                    if sorun:
                        oto = _oto_oku(film)
                        oto["baglanti_tamam"] = False
                        _oto_yaz(film, oto)
                        return 1, _hata_kaydet(film, adim_id, sorun, calistirilan)
                    oto = _oto_oku(film)
                    oto["baglanti_tamam"] = True
                    _oto_yaz(film, oto)

    elif durak == 2:
        # 2.1 Muzik
        durdu = _durdur_kontrol(film, calistirilan)
        if durdu is not None:
            return 0, durdu
        _, cs = _cue_sheet_oku(film)
        cues = cs.get("cues") or []
        if cues and not any(c.get("secili") for c in cues):
            c0 = cues[0]
            cid = c0["id"]
            tema = c0.get("tema") or "A"
            for komut, args in (
                ("onay", ["ver", str(film), "--kapi", "tema", "--tema", tema, "--kaynak", "otomatik", "--not", "Otomatik pilot (Durak 2)"]),
                ("besteci", ["uret", str(film), "--cue", cid, "--mod", "metin", "--aday", "1"]),
                ("besteci", ["qc", str(film), "--cue", cid]),
            ):
                rc, out, err = runner_fn(komut, args)
                calistirilan.append({"adim": "muzik", "komut": [komut, *args], "cikis": rc})
                if rc != 0:
                    return 1, _hata_kaydet(film, "muzik", (err or out or f"{komut} cikis {rc}").strip()[-400:], calistirilan)
            _, cs2 = _cue_sheet_oku(film)
            c0_yeni = next((c for c in (cs2.get("cues") or []) if c.get("id") == cid), c0)
            en_iyi = _en_iyi_muzik_adayi(film, cid, c0_yeni)
            if en_iyi:
                for komut, args in (
                    ("besteci", ["sec", str(film), "--cue", cid, "--dosya", en_iyi]),
                    ("besteci", ["birlestir", str(film)]),
                ):
                    rc, out, err = runner_fn(komut, args)
                    calistirilan.append({"adim": "muzik", "komut": [komut, *args], "cikis": rc})
                    if rc != 0:
                        return 1, _hata_kaydet(film, "muzik", (err or out or f"{komut} cikis {rc}").strip()[-400:], calistirilan)

        # 2.2 Kod cekimi
        durdu = _durdur_kontrol(film, calistirilan)
        if durdu is not None:
            return 0, durdu
        sl = _json_oku_sessiz(film / "03_previz" / "shotlist.json", {"shots": []})
        shots = sl.get("shots") or []
        log = _take_log_satirlari(film)
        kod_shots = [s["id"] for s in shots if str(s.get("engine") or "").lower() == "kod"]
        kod_done = {r.get("shot") for r in log if str(r.get("katman") or "").lower() == "kod"}
        if any(sid not in kod_done for sid in kod_shots):
            rc, out, err = runner_fn("kod", [str(film), "--json"])
            calistirilan.append({"adim": "kod_cekim", "komut": ["kod", str(film), "--json"], "cikis": rc})
            if rc != 0:
                return 1, _hata_kaydet(film, "kod_cekim", (err or out or f"kod cikis {rc}").strip()[-400:], calistirilan)

        # 2.3 H3 cekimi
        durdu = _durdur_kontrol(film, calistirilan)
        if durdu is not None:
            return 0, durdu
        log = _take_log_satirlari(film)
        h3_shots = [s["id"] for s in shots if str(s.get("engine") or "h3").lower() == "h3"]
        h3_done = {r.get("shot") for r in log if str(r.get("katman") or "").lower() == katman}
        if any(sid not in h3_done for sid in h3_shots):
            (mlx_bosalt_fn or _mlx_bosalt)()
            args = [str(film), "--katman", katman, "--adim", str(adim_val)]
            rc, out, err = runner_fn("cekim", args)
            calistirilan.append({"adim": "h3_cekim", "komut": ["cekim", *args], "cikis": rc})
            if rc not in (0, 5):
                return 1, _hata_kaydet(film, "h3_cekim", (err or out or f"cekim cikis {rc}").strip()[-400:], calistirilan)

        # 2.4 Dailies oto-secim
        durdu = _durdur_kontrol(film, calistirilan)
        if durdu is not None:
            return 0, durdu
        secilen = _dailies_oto_sec(film)
        calistirilan.append({"adim": "dailies", "komut": ["dailies_oto_sec", str(secilen)], "cikis": 0})

        # 2.5 Kurgu
        durdu = _durdur_kontrol(film, calistirilan)
        if durdu is not None:
            return 0, durdu
        _edit_json_hazirla(film)
        k_args = [str(film)]
        if _overlay_var(film):
            k_args.append("--katman-bindir")
        rc, out, err = runner_fn("kurgu", k_args)
        calistirilan.append({"adim": "kurgu", "komut": ["kurgu", *k_args], "cikis": rc})
        if rc != 0:
            return 1, _hata_kaydet(film, "kurgu", (err or out or f"kurgu cikis {rc}").strip()[-400:], calistirilan)

    elif durak == 3:
        plan3, src, hedef = _durak3_plan(film, boyut)
        if not src:
            return 1, _hata_kaydet(film, "master", "05_kurgu/rough/*.mp4 bulunamadi; once Durak 2 (Kurgu) tamamlanmali.", calistirilan)
        hedef.parent.mkdir(parents=True, exist_ok=True)
        for adim_id, komut, args in plan3:
            durdu = _durdur_kontrol(film, calistirilan)
            if durdu is not None:
                return 0, durdu
            rc, out, err = runner_fn(komut, args)
            calistirilan.append({"adim": adim_id, "komut": [komut, *args], "cikis": rc})
            if adim_id == "lisans" and rc == 2:
                uyarilar.append("Lisans raporunda kritik uyarilar var (08_teslim/LICENSE_REPORT.md).")
                continue
            if rc != 0:
                return 1, _hata_kaydet(film, adim_id, (err or out or f"{komut} cikis {rc}").strip()[-400:], calistirilan)

    oto = _oto_oku(film)
    oto["durum"] = "tamam"
    oto["aktif_durak"] = durak
    oto["son_hata"] = None
    _oto_yaz(film, oto)
    son = durum_hesapla(film)
    son["katman"] = katman
    son["adim"] = adim_val
    son["boyut"] = boyut
    son["uyarilar"] = uyarilar
    son["calistirilan"] = calistirilan
    return 0, son


def adim(film, onayla=False, not_="", dry_run=False, calistir=None):
    """Mevcut asamayi (istenirse) onaylar ve yalnizca tek bir sonraki adimi hazirlar."""
    film = Path(film).resolve()
    runner_fn = calistir or _sinema_calistir
    rapor = durum_hesapla(film)
    hedef = next((x for x in rapor["adimlar"] if x["durum"] != "tamam"), None)
    if not hedef:
        return 0, rapor

    komutlar = []
    if onayla and hedef["id"] in ("sinopsis", "senaryo") and hedef["durum"] == "hazir":
        kaynak = "yonetmen" if (not_ or "").strip() else "otomatik"
        not_metni = (not_ or "").strip() or "Onayla ve sonraki asamaya gec"
        komutlar.append((hedef["id"], "hikaye", ["onayla", str(film), hedef["id"], "--not", not_metni, "--kaynak", kaynak]))
        # Onaylandiktan sonraki tek hazirlik adimi (varsa)
        idx = rapor["adimlar"].index(hedef)
        if idx + 1 < len(rapor["adimlar"]):
            sonraki = rapor["adimlar"][idx + 1]
            if sonraki["id"] in DURAK1_ADIMLAR and sonraki["durum"] != "tamam":
                ilk = _durak1_komutlari(film, sonraki["id"], sonraki["durum"])
                if ilk:
                    komutlar.append((sonraki["id"], ilk[0][0], ilk[0][1]))
    elif hedef["id"] in DURAK1_ADIMLAR:
        ilk = _durak1_komutlari(film, hedef["id"], hedef["durum"])
        if ilk:
            komutlar.append((hedef["id"], ilk[0][0], ilk[0][1]))

    if dry_run:
        rapor["calistirilan"] = [{"adim": a_id, "komut": [k, *args], "durum": "planlandi"} for a_id, k, args in komutlar]
        return 0, rapor

    calistirilan = []
    for a_id, komut, args in komutlar:
        rc, out, err = runner_fn(komut, args)
        calistirilan.append({"adim": a_id, "komut": [komut, *args], "cikis": rc})
        if rc != 0:
            oto = _oto_oku(film)
            oto["durum"] = "hata"
            oto["son_hata"] = f"{a_id}: {(err or out or f'cikis {rc}').strip()[-300:]}"
            _oto_yaz(film, oto)
            son = durum_hesapla(film)
            son["calistirilan"] = calistirilan
            return 1, son
        if a_id == "baglanti":
            sorun = _baglanti_sorunu_var(out)
            oto = _oto_oku(film)
            if sorun:
                oto["durum"] = "hata"
                oto["baglanti_tamam"] = False
                oto["son_hata"] = sorun
                _oto_yaz(film, oto)
                son = durum_hesapla(film)
                son["calistirilan"] = calistirilan
                return 1, son
            oto["baglanti_tamam"] = True
            _oto_yaz(film, oto)

    oto = _oto_oku(film)
    oto["durum"] = "hazir"
    oto["son_hata"] = None
    _oto_yaz(film, oto)
    son = durum_hesapla(film)
    son["calistirilan"] = calistirilan
    return 0, son


def durdur(film):
    film = Path(film).resolve()
    oto = _oto_oku(film)
    oto["durdur_istendi"] = True
    oto["durum"] = "duraklatildi"
    _oto_yaz(film, oto)
    return 0, durum_hesapla(film)


def devam(film, durak=1, dry_run=False, calistir=None, katman="taslak", adim=None, boyut="1920x1080", mlx_bosalt_fn=None):
    film = Path(film).resolve()
    if not dry_run:
        oto = _oto_oku(film)
        oto["durdur_istendi"] = False
        oto["durum"] = "hazir"
        oto["son_hata"] = None
        _oto_yaz(film, oto)
    return baslat(film, durak=durak, dry_run=dry_run, calistir=calistir, katman=katman, adim=adim, boyut=boyut, mlx_bosalt_fn=mlx_bosalt_fn)


def _yazdir(rapor, as_json):
    if as_json:
        print(json.dumps(rapor, ensure_ascii=False, indent=2))
        return
    print(f"Film: {rapor['film']} | durum: {rapor['durum']} | durak: {rapor['aktif_durak']}")
    print(f"Ozet: {rapor['ozet']}")
    for x in rapor["adimlar"]:
        k = f" [{x['kaynak']}]" if x["kaynak"] else ""
        print(f"  - [D{x['durak']}] {x['ad']:22} {x['durum']:10}{k}  ({x['ozet']})")
    if rapor.get("son_hata"):
        print(f"HATA: {rapor['son_hata']}", file=sys.stderr)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    alt = ap.add_subparsers(dest="komut", required=True)

    p = alt.add_parser("durum"); p.add_argument("film"); p.add_argument("--json", dest="as_json", action="store_true")

    p = alt.add_parser("baslat"); p.add_argument("film")
    p.add_argument("--durak", type=int, choices=[1, 2, 3], default=1)
    p.add_argument("--katman", choices=KATMAN_SECENEK, default="taslak")
    p.add_argument("--adim", type=int, choices=ADIM_SECENEK, default=None)
    p.add_argument("--boyut", choices=BOYUT_SECENEK, default="1920x1080")
    p.add_argument("--dry-run", action="store_true"); p.add_argument("--json", dest="as_json", action="store_true")

    p = alt.add_parser("adim"); p.add_argument("film")
    p.add_argument("--onayla", action="store_true"); p.add_argument("--not", dest="not_", default="")
    p.add_argument("--dry-run", action="store_true"); p.add_argument("--json", dest="as_json", action="store_true")

    p = alt.add_parser("durdur"); p.add_argument("film"); p.add_argument("--json", dest="as_json", action="store_true")

    p = alt.add_parser("devam"); p.add_argument("film")
    p.add_argument("--durak", type=int, choices=[1, 2, 3], default=1)
    p.add_argument("--katman", choices=KATMAN_SECENEK, default="taslak")
    p.add_argument("--adim", type=int, choices=ADIM_SECENEK, default=None)
    p.add_argument("--boyut", choices=BOYUT_SECENEK, default="1920x1080")
    p.add_argument("--dry-run", action="store_true"); p.add_argument("--json", dest="as_json", action="store_true")

    a = ap.parse_args(argv)
    film = _ortak.film_yolu(a.film)
    if not film.exists():
        print(f"HATA: film klasoru bulunamadi: {film}", file=sys.stderr)
        sys.exit(2)

    if a.komut == "durum":
        rc, rapor = 0, durum_hesapla(film)
    elif a.komut == "baslat":
        rc, rapor = baslat(film, durak=a.durak, dry_run=a.dry_run, katman=a.katman, adim=a.adim, boyut=a.boyut)
    elif a.komut == "adim":
        rc, rapor = adim(film, onayla=a.onayla, not_=a.not_, dry_run=a.dry_run)
    elif a.komut == "durdur":
        rc, rapor = durdur(film)
    else:
        rc, rapor = devam(film, durak=a.durak, dry_run=a.dry_run, katman=a.katman, adim=a.adim, boyut=a.boyut)

    _yazdir(rapor, a.as_json)
    sys.exit(rc)


if __name__ == "__main__":
    main()

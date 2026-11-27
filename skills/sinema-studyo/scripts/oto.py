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
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _ortak  # noqa: E402

VIDEO_UZANTI = frozenset({".mp4", ".mov", ".mkv"})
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


def _kaynak_norm(kayit):
    if not isinstance(kayit, dict):
        return None
    k = str(kayit.get("kaynak") or "").strip().lower()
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
        if isinstance(k, dict) and _kaynak_norm(k) == "otomatik":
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
    hepsi_bitti = ilk_eksik is None

    kayitli_durum = oto.get("durum") or "hazir"
    if hepsi_bitti:
        durum = "tamam"
    elif kayitli_durum in ("calisiyor", "duraklatildi", "hata"):
        durum = kayitli_durum
    elif durak1_bitti and int(oto.get("aktif_durak") or 1) == 1:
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

    return {
        "film": film.name,
        "durum": durum,
        "aktif_durak": aktif_durak,
        "mevcut_asama": mevcut_asama,
        "sonraki_adim": sonraki_adim,
        "sonraki_sekme": sonraki_sekme,
        "ozet": ozet,
        "otomatik_onay_sayisi": _otomatik_onay_sayisi(hikaye, onaylar),
        "h3_lisans_gerekli": _h3_lisans_gerekli(shotlist),
        "durdur_istendi": bool(oto.get("durdur_istendi")),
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


def baslat(film, durak=1, dry_run=False, calistir=None):
    """Durak 1 adimlarini sirayla yurutur (Durak 2/3 icin H3 lisans kapisi uygulanir)."""
    film = Path(film).resolve()
    runner_fn = calistir or _sinema_calistir
    rapor = durum_hesapla(film)

    if durak in (2, 3) and rapor["h3_lisans_gerekli"]:
        mesaj = (
            "MiniMax H3 lisansi (h3_lisans_kabul) yonetmen tarafindan onaylanmadan "
            f"Durak {durak} baslatilamaz. Brief sekmesinden H3 lisans onayini verin."
        )
        rapor["durum"] = "hata" if not dry_run else "hazir"
        rapor["son_hata"] = mesaj
        rapor["ozet"] = mesaj
        return (0 if dry_run else 2), rapor

    if dry_run:
        plan = []
        for x in rapor["adimlar"]:
            if x["durak"] <= durak and x["durum"] != "tamam" and x["id"] in DURAK1_ADIMLAR:
                for k, args in _durak1_komutlari(film, x["id"], x["durum"]):
                    plan.append({"adim": x["id"], "komut": [k, *args], "durum": "planlandi"})
        rapor["calistirilan"] = plan
        rapor["ozet"] = f"Durak {durak} dry-run: {len(plan)} komut planlandi."
        return 0, rapor

    if durak in (2, 3):
        rapor["ozet"] = (
            f"Durak {durak} GPU/Master adimlari icin once Durak 1 tamamlanmali ve "
            "cekime/mastera kullanici onayiyla gecilmelidir."
        )
        return 0, rapor

    oto = _oto_oku(film)
    oto["durum"] = "calisiyor"
    oto["aktif_durak"] = durak
    oto["durdur_istendi"] = False
    oto["son_hata"] = None
    _oto_yaz(film, oto)

    calistirilan = []
    for adim_id in DURAK1_ADIMLAR:
        # Her adim oncesi durdur bayragini kontrol et
        oto = _oto_oku(film)
        if oto.get("durdur_istendi"):
            oto["durum"] = "duraklatildi"
            _oto_yaz(film, oto)
            son = durum_hesapla(film)
            son["calistirilan"] = calistirilan
            return 0, son

        guncel = durum_hesapla(film)
        adim_obj = next((x for x in guncel["adimlar"] if x["id"] == adim_id), None)
        if not adim_obj or adim_obj["durum"] == "tamam":
            continue

        for komut, args in _durak1_komutlari(film, adim_id, adim_obj["durum"]):
            rc, out, err = runner_fn(komut, args)
            kayit = {"adim": adim_id, "komut": [komut, *args], "cikis": rc}
            calistirilan.append(kayit)
            if rc != 0:
                hata_msg = (err or out or f"{komut} cikis {rc}").strip()[-400:]
                oto = _oto_oku(film)
                oto["durum"] = "hata"
                oto["son_hata"] = f"{adim_id}: {hata_msg}"
                _oto_yaz(film, oto)
                son = durum_hesapla(film)
                son["calistirilan"] = calistirilan
                return 1, son
            if adim_id == "baglanti":
                sorun = _baglanti_sorunu_var(out)
                if sorun:
                    oto = _oto_oku(film)
                    oto["durum"] = "hata"
                    oto["baglanti_tamam"] = False
                    oto["son_hata"] = sorun
                    _oto_yaz(film, oto)
                    son = durum_hesapla(film)
                    son["calistirilan"] = calistirilan
                    return 1, son
                oto = _oto_oku(film)
                oto["baglanti_tamam"] = True
                _oto_yaz(film, oto)

    oto = _oto_oku(film)
    oto["durum"] = "tamam"
    oto["son_hata"] = None
    _oto_yaz(film, oto)
    son = durum_hesapla(film)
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


def devam(film, durak=1, dry_run=False, calistir=None):
    film = Path(film).resolve()
    if not dry_run:
        oto = _oto_oku(film)
        oto["durdur_istendi"] = False
        oto["durum"] = "hazir"
        oto["son_hata"] = None
        _oto_yaz(film, oto)
    return baslat(film, durak=durak, dry_run=dry_run, calistir=calistir)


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
    p.add_argument("--dry-run", action="store_true"); p.add_argument("--json", dest="as_json", action="store_true")

    p = alt.add_parser("adim"); p.add_argument("film")
    p.add_argument("--onayla", action="store_true"); p.add_argument("--not", dest="not_", default="")
    p.add_argument("--dry-run", action="store_true"); p.add_argument("--json", dest="as_json", action="store_true")

    p = alt.add_parser("durdur"); p.add_argument("film"); p.add_argument("--json", dest="as_json", action="store_true")

    p = alt.add_parser("devam"); p.add_argument("film")
    p.add_argument("--durak", type=int, choices=[1, 2, 3], default=1)
    p.add_argument("--dry-run", action="store_true"); p.add_argument("--json", dest="as_json", action="store_true")

    a = ap.parse_args(argv)
    film = _ortak.film_yolu(a.film)
    if not film.exists():
        print(f"HATA: film klasoru bulunamadi: {film}", file=sys.stderr)
        sys.exit(2)

    if a.komut == "durum":
        rc, rapor = 0, durum_hesapla(film)
    elif a.komut == "baslat":
        rc, rapor = baslat(film, durak=a.durak, dry_run=a.dry_run)
    elif a.komut == "adim":
        rc, rapor = adim(film, onayla=a.onayla, not_=a.not_, dry_run=a.dry_run)
    elif a.komut == "durdur":
        rc, rapor = durdur(film)
    else:
        rc, rapor = devam(film, durak=a.durak, dry_run=a.dry_run)

    _yazdir(rapor, a.as_json)
    sys.exit(rc)


if __name__ == "__main__":
    main()

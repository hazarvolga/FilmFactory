#!/usr/bin/env python3
"""sinema-studyo Look DNA yoneticisi (01_bible/look_dna.json).

Yonetmenin gorsel anayasasini (yonetmen dili, DP/lens kilidi, isik profili, yasakli
terimler) okur, yazar, kilitler ve cekim/gorsel/Blender motorlari icin deterministik
gozlenebilir Ingilizce prompt parcasina derler.

Geriye donuk uyumluluk:
  - 01_bible/look_dna.json yoksa 01_bible/05-look-bible.md dosyasindaki dolu alanlari
    (Immutable prompt tokens, Lighting sources, Capture format / camera feel vb.) okur.
  - Her iki dosya da yoksa ya da bossa bos sozluk {} doner; eski filmlerin promptlari
    degismez.

CLI:
  sinema.py dna goster <film> [--json]
  sinema.py dna kilitle <film> --not "<yonetmen notu>" [--json]
  sinema.py dna oner <film> [--yaz] [--json]
  sinema.py dna isik-test <film> [--shot <id>] [--json]
"""
import argparse
import copy
import datetime
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _isik_cevirici  # noqa: E402
import _ortak  # noqa: E402

SCHEMA_VERSION = "1.0"
DNA_REL = Path("01_bible") / "look_dna.json"
LOOK_BIBLE_REL = Path("01_bible") / "05-look-bible.md"

_SABLON = {
    "schema_version": SCHEMA_VERSION,
    "kilitli": False,
    "kilit_notu": "",
    "kilit_tarihi": "",
    "yonetmen_dili": {
        "referans_etiket": "gozlenebilir_nitelik_bazli",
        "isim_yasagi_dogrulandi": True,
        "kamera_mizaci": "",
        "kurgu_ritmi": "",
        "alan_derinligi": "",
    },
    "dp_lens_kilidi": {
        "odak_araligi_mm": [],
        "en_boy_orani": "",
        "kamera_hareket_siniri": "",
        "renk_notrlugu": "",
    },
    "isik_profili": {
        "ana_yon": "",
        "kontrast_duzeyi": "",
        "sicaklik_tanim": "",
        "golge_sertligi": "",
        "pratik_kaynaklar": [],
    },
    "yasakli_terimler": ["arri", "kessler", "aputure", "8:1", "5600k", "neon glow"],
    "degismez_tokenlar": "",
}

_LOOK_BIBLE_ALANLARI = {
    "capture format / camera feel": "kamera_hissi",
    "lens family": "lens_ailesi",
    "aspect ratio": "en_boy_orani",
    "framing grammar": "cerceve_grameri",
    "camera movement grammar": "kamera_hareketi",
    "lighting sources": "isik_kaynaklari",
    "contrast and exposure": "kontrast",
    "palette": "palet",
    "texture / grain": "doku",
    "atmosphere / weather": "atmosfer",
    "forbidden aesthetics / negative constraints": "yasakli",
    "immutable prompt tokens": "degismez_tokenlar",
}


# Boru hatti bayraklari (LOOK=0, baked LUT) renk mirasi/master icindir; goruntu promptuna asla girmez.
_BORU_HATTI_BAYRAGI = re.compile(r"LOOK\s*=\s*0|baked\s+LUT", re.IGNORECASE)


def sablon() -> dict:
    """Yeni film icin bos/varsayilan look_dna.json sablonunun derin kopyasini dondurur."""
    return copy.deepcopy(_SABLON)


def _dna_yolu(film) -> Path:
    return Path(film) / DNA_REL


def _look_bible_oku(film) -> dict:
    """01_bible/05-look-bible.md dosyasindaki dolu CAPP alanlarini look_dna biciminde okur.

    Dosya yoksa veya tum alanlar bos sablon ise {} doner.
    """
    yol = Path(film) / LOOK_BIBLE_REL
    if not yol.exists():
        return {}
    try:
        metin = yol.read_text(encoding="utf-8")
    except OSError:
        return {}

    alanlar = {}
    for satir in metin.splitlines():
        s = satir.strip()
        if not s or s.startswith("#") or s.startswith(">"):
            continue
        if s.startswith("- "):
            s = s[2:].strip()
        if ":" not in s:
            continue
        ham_anahtar, _, ham_deger = s.partition(":")
        anahtar = ham_anahtar.strip().strip("*").strip().lower()
        deger = ham_deger.strip().strip("*").strip()
        if not deger or "{{" in deger or (deger.startswith("(") and deger.endswith(")")):
            continue
        if anahtar in _LOOK_BIBLE_ALANLARI:
            alanlar[_LOOK_BIBLE_ALANLARI[anahtar]] = deger

    if not alanlar:
        return {}

    veri = sablon()
    veri["kaynak"] = "05-look-bible.md"
    veri["dp_lens_kilidi"]["renk_notrlugu"] = ""

    kamera_parca = [alanlar.get("kamera_hissi", ""), alanlar.get("cerceve_grameri", "")]
    kamera_mizaci = ", ".join(p for p in kamera_parca if p)
    if kamera_mizaci:
        veri["yonetmen_dili"]["kamera_mizaci"] = kamera_mizaci

    if alanlar.get("kamera_hareketi"):
        veri["dp_lens_kilidi"]["kamera_hareket_siniri"] = alanlar["kamera_hareketi"]
    if alanlar.get("en_boy_orani"):
        veri["dp_lens_kilidi"]["en_boy_orani"] = alanlar["en_boy_orani"]
    if alanlar.get("lens_ailesi"):
        odaklar = [int(m) for m in re.findall(r"\b(\d{2,3})\s*mm\b", alanlar["lens_ailesi"], re.IGNORECASE)]
        if odaklar:
            veri["dp_lens_kilidi"]["odak_araligi_mm"] = odaklar
    if alanlar.get("isik_kaynaklari"):
        veri["isik_profili"]["sicaklik_tanim"] = alanlar["isik_kaynaklari"]
    if alanlar.get("kontrast"):
        veri["isik_profili"]["kontrast_duzeyi"] = alanlar["kontrast"]
    if alanlar.get("yasakli"):
        ek_yasak = [x.strip() for x in re.split(r"[,;]+", alanlar["yasakli"]) if x.strip()]
        veri["yasakli_terimler"] = ek_yasak
    if alanlar.get("degismez_tokenlar"):
        veri["degismez_tokenlar"] = alanlar["degismez_tokenlar"]

    # Palet/doku/atmosfer varsa degismez_tokenlar disinda kaybolmasin
    ek_gorsel = [alanlar.get(k, "") for k in ("palet", "doku", "atmosfer") if alanlar.get(k)]
    if ek_gorsel:
        veri["dp_lens_kilidi"]["renk_notrlugu"] = ", ".join(ek_gorsel)

    return veri


_BOS = ("", None, [], {})


def _bosluk_doldur(hedef: dict, kaynak: dict) -> dict:
    """JSON (hedef) degerleri onceliklidir; yalniz bos alanlar bible (kaynak) ile doldurulur. Yeni sozluk doner."""
    sonuc = copy.deepcopy(hedef)
    for k, v in kaynak.items():
        if k not in sonuc or (not isinstance(sonuc[k], bool) and sonuc[k] in _BOS):
            sonuc[k] = copy.deepcopy(v)
        elif isinstance(sonuc[k], dict) and isinstance(v, dict):
            sonuc[k] = _bosluk_doldur(sonuc[k], v)
        elif k == "yasakli_terimler" and isinstance(sonuc[k], list) and isinstance(v, list):
            sonuc[k] = sonuc[k] + [x for x in v if x not in sonuc[k]]
    return sonuc


def yukle(film) -> dict:
    """Filmin Look DNA sozlugunu yukler.

    look_dna.json varsa ve dolu 05-look-bible.md de varsa ikisi birlestirilir (JSON onceliklidir,
    bos alanlar bible ile dolar). Yalniz bible varsa onu, ikisi de yoksa/bossa {} doner.
    """
    yol = _dna_yolu(film)
    bible = _look_bible_oku(film)
    if yol.exists():
        veri = _ortak.json_oku(yol)
        veri = veri if isinstance(veri, dict) else {}
        return _bosluk_doldur(veri, bible) if bible and veri else (veri or bible)
    return bible


def _tum_metin_alanlari(veri: dict) -> list:
    metinler = []
    if not isinstance(veri, dict):
        return metinler
    yd = veri.get("yonetmen_dili") or {}
    if isinstance(yd, dict):
        for k in ("referans_etiket", "kamera_mizaci", "kurgu_ritmi", "alan_derinligi"):
            if yd.get(k):
                metinler.append((f"yonetmen_dili.{k}", str(yd[k])))
    dp = veri.get("dp_lens_kilidi") or {}
    if isinstance(dp, dict):
        for k in ("kamera_hareket_siniri", "renk_notrlugu"):
            if dp.get(k):
                metinler.append((f"dp_lens_kilidi.{k}", str(dp[k])))
    ip = veri.get("isik_profili") or {}
    if isinstance(ip, dict):
        for k in ("ana_yon", "kontrast_duzeyi", "sicaklik_tanim", "golge_sertligi"):
            if ip.get(k):
                metinler.append((f"isik_profili.{k}", str(ip[k])))
        pratik = ip.get("pratik_kaynaklar") or []
        if isinstance(pratik, list):
            for idx, p in enumerate(pratik):
                if p:
                    metinler.append((f"isik_profili.pratik_kaynaklar[{idx}]", str(p)))
    if veri.get("degismez_tokenlar"):
        metinler.append(("degismez_tokenlar", str(veri["degismez_tokenlar"])))
    return metinler


def dogrula(veri: dict) -> list:
    """Look DNA icindeki yonetmen/DP adlarini ve yasakli terimleri denetleyip uyari listesi doner."""
    if not isinstance(veri, dict) or not veri:
        return []
    uyarilar = []
    for alan, metin in _tum_metin_alanlari(veri):
        adlar = _isik_cevirici.yonetmen_adi_tara(metin)
        for ad in adlar:
            u = f"{alan}: yonetmen/DP ozel adi bulundu ('{ad}'); gozlenebilir nitelikle degistirin."
            if u not in uyarilar:
                uyarilar.append(u)
        yasaklar = _isik_cevirici.yasakli_terim_tara(metin)
        for tok in yasaklar:
            if any(tok.lower() == a.lower() for a in adlar):
                continue
            u = f"{alan}: yasakli teknik/ekipman terimi bulundu ('{tok}')."
            if u not in uyarilar:
                uyarilar.append(u)
    return uyarilar


def kaydet(film, veri: dict) -> Path:
    """Look DNA sozlugunu 01_bible/look_dna.json dosyasina atomik olarak yazar."""
    kayit = copy.deepcopy(veri) if isinstance(veri, dict) else sablon()
    kayit.setdefault("schema_version", SCHEMA_VERSION)
    yd = kayit.setdefault("yonetmen_dili", {})
    if isinstance(yd, dict):
        isim_var = any(
            _isik_cevirici.yonetmen_adi_tara(metin)
            for _, metin in _tum_metin_alanlari(kayit)
        )
        yd["isim_yasagi_dogrulandi"] = not isim_var
    yol = _dna_yolu(film)
    with _ortak.dosya_kilidi(yol):
        _ortak.json_yaz(yol, kayit)
    return yol


def kilitle(film, not_metni: str = "") -> dict:
    """Filmin Look DNA'sini yonetmen notuyla kilitler ve 01_bible/look_dna.json olarak kaydeder."""
    veri = yukle(film)
    if not veri:
        veri = sablon()
    veri["schema_version"] = veri.get("schema_version") or SCHEMA_VERSION
    veri["kilitli"] = True
    veri["kilit_notu"] = str(not_metni or "").strip()
    veri["kilit_tarihi"] = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
    kaydet(film, veri)
    return veri


def kilit_ac(film, neden: str) -> dict:
    """Yonetmen kilidini gerekceyle acar; onceki kilit (not, tarih) ve acma gerekcesi `kilit_gecmisi`ne eklenir.
    Gerekce zorunludur (bos ise ValueError). DNA degerleri degismez; yalniz yeniden duzenlenebilir olur."""
    gerekce = str(neden or "").strip()
    if not gerekce:
        raise ValueError("Look DNA kilidini acmak icin gerekce yazin.")
    veri = yukle(film)
    if not veri or not veri.get("kilitli"):
        return veri
    gecmis = list(veri.get("kilit_gecmisi") or [])
    gecmis.append({
        "kilit_notu": veri.get("kilit_notu", ""),
        "kilit_tarihi": veri.get("kilit_tarihi", ""),
        "acma_nedeni": gerekce,
        "acma_tarihi": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
    })
    veri["kilit_gecmisi"] = gecmis[-20:]
    veri["kilitli"] = False
    veri["kilit_notu"] = ""
    veri.pop("kilit_tarihi", None)
    kaydet(film, veri)
    return veri


def dna_prompt_parca(film, shot: dict | None = None) -> str:
    """Filmin Look DNA + (varsa) plan isigindan deterministik gozlenebilir Ingilizce prompt parcasi derler.

    Filmde ne look_dna.json ne de dolu 05-look-bible.md varsa "" doner (geriye donuk uyumlu).
    """
    veri = yukle(film)
    if not veri:
        return ""

    ek_yasaklar = veri.get("yasakli_terimler") if isinstance(veri.get("yasakli_terimler"), list) else []
    parcalar = []

    def ekle_temiz(metin: str) -> None:
        if not metin or not str(metin).strip() or _BORU_HATTI_BAYRAGI.search(str(metin)):
            return
        sonuc = _isik_cevirici.metin_temizle(str(metin), ek_yasaklar=ek_yasaklar)
        if not sonuc["metin"]:
            return
        for p in sonuc["metin"].split(", "):
            temiz = p.strip()
            if temiz and all(x.lower() != temiz.lower() for x in parcalar):
                parcalar.append(temiz)

    # 1. Degismez prompt tokenlari (varsa)
    if veri.get("degismez_tokenlar"):
        ekle_temiz(veri["degismez_tokenlar"])

    # 2. Yonetmen dili (gorsel kareyi etkileyen nitelikler)
    yd = veri.get("yonetmen_dili") or {}
    if isinstance(yd, dict):
        ekle_temiz(yd.get("kamera_mizaci", ""))
        ekle_temiz(yd.get("alan_derinligi", ""))

    # 3. DP & Lens kilidi
    dp = veri.get("dp_lens_kilidi") or {}
    if isinstance(dp, dict):
        ekle_temiz(dp.get("kamera_hareket_siniri", ""))
        ekle_temiz(dp.get("renk_notrlugu", ""))

    # 4. Gozlenebilir isik ceviri parcasi
    shot_dict = shot if isinstance(shot, dict) else {}
    isik = _isik_cevirici.isik_cevir(
        isik_profili=veri.get("isik_profili"),
        shot_lighting=str(shot_dict.get("lighting") or ""),
        time_of_day=str(shot_dict.get("time_of_day") or ""),
        ek_yasaklar=ek_yasaklar,
    )
    if isik["prompt_en"]:
        for p in isik["prompt_en"].split(", "):
            temiz = p.strip()
            if temiz and all(x.lower() != temiz.lower() for x in parcalar):
                parcalar.append(temiz)

    return ", ".join(parcalar)


def _parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(
        prog="sinema.py dna",
        description="Look DNA goster, kilitle ve gozlenebilir isik testi calistir.",
    )
    alt = ap.add_subparsers(dest="komut", required=True)

    p = alt.add_parser("goster", help="Filmin Look DNA kaydini ve prompt onizlemesini goster")
    p.add_argument("film", help="Film klasoru veya slug")
    p.add_argument("--json", action="store_true", help="JSON cikti")

    p = alt.add_parser("kilitle", help="Look DNA'yi yonetmen notuyla kilitle")
    p.add_argument("film", help="Film klasoru veya slug")
    p.add_argument("--not", dest="not_metni", default="", help="Yonetmenin kilit onay notu")
    p.add_argument("--json", action="store_true", help="JSON cikti")

    p = alt.add_parser("kilit-ac", help="Look DNA kilidini yonetmen gerekcesiyle ac")
    p.add_argument("film", help="Film klasoru veya slug")
    p.add_argument("--neden", required=True, help="Kilidi acma gerekcesi (yonetmenin sozleri)")
    p.add_argument("--json", action="store_true", help="JSON cikti")

    p = alt.add_parser("oner", help="Brief/anlatim/sureklilikten Look DNA onerisi (yerel dil modeli)")
    p.add_argument("film", help="Film klasoru veya slug")
    p.add_argument("--yaz", action="store_true", help="Yalniz bos alanlari doldurup kaydet (kilitli DNA'ya dokunmaz)")
    p.add_argument("--json", action="store_true", help="JSON cikti")

    p = alt.add_parser("isik-test", help="Isik profili ve (opsiyonel) plan icin gozlenebilir Ingilizce test")
    p.add_argument("film", help="Film klasoru veya slug")
    p.add_argument("--shot", default="", help="shotlist.json icindeki plan kimligi (orn. s01)")
    p.add_argument("--json", action="store_true", help="JSON cikti")
    return ap


def _plan_bul(film: Path, shot_id: str) -> dict:
    sl = _ortak.json_oku(film / "03_previz" / "shotlist.json", {"shots": []})
    for s in sl.get("shots", []):
        if str(s.get("id", "")) == shot_id:
            return s
    _ortak.hata(f"shotlist.json icinde plan bulunamadi: {shot_id!r}", 2)
    return {}


def k_dna(args=None) -> None:
    """CLI handler: goster <film> [--json], kilitle <film> --not '...', isik-test <film> [--shot <id>] [--json]."""
    if isinstance(args, argparse.Namespace):
        a = args
    else:
        a = _parser().parse_args(args)

    film = _ortak.film_yolu(a.film)

    if a.komut == "goster":
        veri = yukle(film)
        onizleme = dna_prompt_parca(film)
        uyarilar = dogrula(veri)
        if getattr(a, "json", False):
            print(json.dumps({
                "film": str(film),
                "mevcut": bool(veri),
                "look_dna": veri,
                "prompt_onizleme": onizleme,
                "uyarilar": uyarilar,
            }, ensure_ascii=False, indent=2))
            return
        if not veri:
            print(f"Look DNA yok: {film} (01_bible/look_dna.json veya dolu 05-look-bible.md bulunamadi)")
            return
        durum = "KILITLI" if veri.get("kilitli") else "ACIK"
        print(f"Look DNA [{durum}] : {film}")
        if veri.get("kilit_notu"):
            print(f"  Kilit notu      : {veri['kilit_notu']}")
        print(f"  Prompt onizleme : {onizleme or '(bos)'}")
        for u in uyarilar:
            print(f"  UYARI           : {u}")
        return

    if a.komut == "kilitle":
        not_metni = getattr(a, "not_metni", "") or ""
        veri = kilitle(film, not_metni=not_metni)
        if getattr(a, "json", False):
            print(json.dumps({"film": str(film), "look_dna": veri}, ensure_ascii=False, indent=2))
        else:
            print(f"Look DNA kilitlendi: {_dna_yolu(film)}")
            if veri.get("kilit_notu"):
                print(f"  Not: {veri['kilit_notu']}")
        return

    if a.komut == "kilit-ac":
        try:
            veri = kilit_ac(film, getattr(a, "neden", "") or "")
        except ValueError as exc:
            print(f"HATA: {exc}", file=sys.stderr)
            raise SystemExit(2) from exc
        if getattr(a, "json", False):
            print(json.dumps({"film": str(film), "look_dna": veri}, ensure_ascii=False, indent=2))
        else:
            print(f"Look DNA kilidi acildi: {_dna_yolu(film)}")
        return

    if a.komut == "oner":
        import _look_oneri
        try:
            veri = _look_oneri.bos_alanlara_yaz(film) if a.yaz else _look_oneri.oner(film)
        except _look_oneri.LookOneriHatasi as exc:
            print(f"HATA: {exc}", file=sys.stderr)
            raise SystemExit(2) from exc
        if getattr(a, "json", False):
            print(json.dumps({"film": str(film), "yazildi": bool(a.yaz), "look_dna": veri,
                              "uyarilar": dogrula(veri)}, ensure_ascii=False, indent=2))
        else:
            print(("Look DNA onerisi bos alanlara yazildi: " if a.yaz else "Look DNA onerisi (yazilmadi): ") + str(film))
        return

    if a.komut == "isik-test":
        veri = yukle(film)
        shot_id = getattr(a, "shot", "") or ""
        shot = _plan_bul(film, shot_id) if shot_id else {}
        ek_yasaklar = veri.get("yasakli_terimler") if isinstance(veri.get("yasakli_terimler"), list) else []
        sonuc = _isik_cevirici.isik_cevir(
            isik_profili=veri.get("isik_profili") if veri else None,
            shot_lighting=str(shot.get("lighting") or ""),
            time_of_day=str(shot.get("time_of_day") or ""),
            ek_yasaklar=ek_yasaklar,
        )
        cikti = {
            "film": str(film),
            "shot_id": shot_id or None,
            "prompt_en": sonuc["prompt_en"],
            "uyarilar": sonuc["uyarilar"],
            "temizlenen": sonuc["temizlenen"],
        }
        if getattr(a, "json", False):
            print(json.dumps(cikti, ensure_ascii=False, indent=2))
        else:
            baslik = f"Isik testi ({shot_id})" if shot_id else "Isik testi (film profili)"
            print(f"{baslik}:")
            print(f"  prompt_en  : {sonuc['prompt_en'] or '(bos)'}")
            if sonuc["temizlenen"]:
                print(f"  temizlenen : {', '.join(sonuc['temizlenen'])}")
            for u in sonuc["uyarilar"]:
                print(f"  UYARI      : {u}")
        return


if __name__ == "__main__":
    k_dna(sys.argv[1:])

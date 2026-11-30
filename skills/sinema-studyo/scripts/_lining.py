#!/usr/bin/env python3
"""sinema-studyo Script Lining ve Coverage Map motoru (03_previz/coverage_map.json).

kutuphane/06-senaryo-storyboard-mizansen.md bolum 10'daki minimum iliski modelini uygular:
  - 02_senaryo/senaryo.json icindeki her sahneden aksiyon (olay) ve diyalog (replik)
    beat'lerini cikarir.
  - 03_previz/shotlist.json icindeki planlari sahne numarasi, sahnenin `planlar` listesi
    veya planin `beat` alani uzerinden beat'lerle eslestirir.
  - Kapsama oranini, eksik beat'leri ve diyalog reaction / coverage uyarilarini hesaplar.
  - 03_previz/coverage_map.json dosyasina atomik olarak yazar.
"""
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _ortak  # noqa: E402

SENARYO_REL = Path("02_senaryo") / "senaryo.json"
SHOTLIST_REL = Path("03_previz") / "shotlist.json"
COVERAGE_REL = Path("03_previz") / "coverage_map.json"

_CUMLE_BOL_RE = re.compile(r"(?<=[.!?])\s+")
_MASTER_COVERAGE = frozenset({"master", "master_shot", "wide_master", "establishing_master"})
_REACTION_COVERAGE = frozenset({
    "reaction",
    "reaction_shot",
    "close-up",
    "close_up",
    "closeup",
    "cu",
    "two-shot",
    "two_shot",
    "twoshot",
    "over-the-shoulder",
    "over_the_shoulder",
    "ots",
    "reverse",
    "reverse_shot",
})
_TUM_BEAT_ISARETLERI = frozenset({"*", "all", "hepsi", "tum", "tumu", "master"})


def _int_deger(v) -> int | None:
    if v is None or isinstance(v, bool):
        return None
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def _metin_cumleleri(metin: str) -> list[str]:
    ham = str(metin or "").strip()
    if not ham:
        return []
    out: list[str] = []
    for satir in ham.splitlines():
        s = satir.strip()
        if not s:
            continue
        for parca in _CUMLE_BOL_RE.split(s):
            t = parca.strip()
            if t:
                out.append(t)
    return out


def _sahne_beatleri(sahne: dict, sahne_id: str) -> list[dict]:
    """Tek bir sahneden aksiyon ve diyalog beat listesini deterministik olarak cikarir."""
    beatler: list[dict] = []
    sayac = 0

    # Acik `beats` alani verilmisse once onu oku
    acik_beatler = sahne.get("beats")
    if isinstance(acik_beatler, list) and acik_beatler:
        for oge in acik_beatler:
            sayac += 1
            if isinstance(oge, dict):
                bid = str(oge.get("id") or f"{sahne_id}_b{sayac:02d}").strip()
                tur = str(oge.get("tur") or oge.get("type") or "aksiyon").strip().lower()
                metin = str(oge.get("metin") or oge.get("text") or oge.get("soz") or "").strip()
                kim = str(oge.get("kim") or oge.get("speaker") or "").strip()
                kabul = str(oge.get("kabul_gerekcesi") or "").strip()
                if metin:
                    beatler.append({"id": bid, "tur": tur, "metin": metin, "kim": kim, "kabul_gerekcesi": kabul})
            elif isinstance(oge, str) and oge.strip():
                beatler.append({
                    "id": f"{sahne_id}_b{sayac:02d}",
                    "tur": "aksiyon",
                    "metin": oge.strip(),
                    "kim": "",
                    "kabul_gerekcesi": "",
                })
        return beatler

    # Aksiyon beatleri: `olay` (bossa `ozet`)
    aksiyon_kaynak = str(sahne.get("olay") or "").strip() or str(sahne.get("ozet") or "").strip()
    for cumle in _metin_cumleleri(aksiyon_kaynak):
        sayac += 1
        beatler.append({
            "id": f"{sahne_id}_b{sayac:02d}",
            "tur": "aksiyon",
            "metin": cumle,
            "kim": "",
            "kabul_gerekcesi": "",
        })

    # Diyalog beatleri: `replik`
    replikler = sahne.get("replik") or []
    if isinstance(replikler, list):
        for r in replikler:
            if isinstance(r, dict):
                soz = str(r.get("soz") or r.get("text") or "").strip()
                kim = str(r.get("kim") or r.get("speaker") or "").strip()
                if not soz:
                    continue
                sayac += 1
                metin = f"{kim}: {soz}" if kim else soz
                beatler.append({
                    "id": f"{sahne_id}_b{sayac:02d}",
                    "tur": "diyalog",
                    "metin": metin,
                    "kim": kim,
                    "kabul_gerekcesi": str(r.get("kabul_gerekcesi") or "").strip(),
                })
            elif isinstance(r, str) and r.strip():
                sayac += 1
                beatler.append({
                    "id": f"{sahne_id}_b{sayac:02d}",
                    "tur": "diyalog",
                    "metin": r.strip(),
                    "kim": "",
                    "kabul_gerekcesi": "",
                })

    return beatler


def _beat_referanslari(shot: dict) -> list[str]:
    ham = shot.get("beat")
    if ham is None:
        ham = shot.get("beats")
    if not ham:
        return []
    if isinstance(ham, str):
        parcalar = [p.strip() for p in re.split(r"[,;]+", ham) if p.strip()]
        return parcalar
    if isinstance(ham, (list, tuple)):
        return [str(x).strip() for x in ham if str(x).strip()]
    return [str(ham).strip()]


def _plan_sahneye_ait_mi(shot: dict, sahne_no: int, sahne_plan_idleri: set[str], beat_idleri: set[str]) -> bool:
    sid = str(shot.get("id") or "").strip()
    if sid and sid in sahne_plan_idleri:
        return True
    if _int_deger(shot.get("scene")) == sahne_no:
        return True
    for ref in _beat_referanslari(shot):
        if ref in beat_idleri:
            return True
    return False


def _plan_beati_kapsar_mi(shot: dict, beat: dict, beat_sira: int) -> bool:
    refs = _beat_referanslari(shot)
    if not refs:
        return False
    bid = beat["id"].lower()
    kisa_id = f"b{beat_sira:02d}"
    kisa_no = str(beat_sira)
    metin_low = beat["metin"].lower()
    for ref in refs:
        r = ref.lower()
        if r in _TUM_BEAT_ISARETLERI:
            return True
        if r == bid or r == kisa_id or r == kisa_no:
            return True
        if len(r) >= 4 and r in metin_low:
            return True
    return False


def _plan_coverage(shot: dict) -> str:
    return str(shot.get("coverage") or "").strip().lower()


def _plan_durumu(planlar: list[dict]) -> str:
    if not planlar:
        return "eksik"
    if any(p.get("keyframe") for p in planlar):
        return "previz_hazir"
    return "planlandi"


def lining_hesapla(film) -> dict:
    """02_senaryo/senaryo.json ve 03_previz/shotlist.json'dan Script Lining ve Coverage Map hesaplar."""
    film_p = Path(film)
    senaryo_yol = film_p / SENARYO_REL
    shotlist_yol = film_p / SHOTLIST_REL

    senaryo = _ortak.json_oku(senaryo_yol, {}) if senaryo_yol.exists() else {}
    sl = _ortak.json_oku(shotlist_yol, {}) if shotlist_yol.exists() else {}
    if not isinstance(senaryo, dict):
        senaryo = {}
    if not isinstance(sl, dict):
        sl = {}

    film_adi = str(sl.get("film") or senaryo.get("film") or film_p.name)
    sahneler_ham = senaryo.get("sahneler") if isinstance(senaryo.get("sahneler"), list) else []
    shots_ham = sl.get("shots") if isinstance(sl.get("shots"), list) else []

    sahneler_cikti: list[dict] = []
    uyarilar: list[str] = []
    toplam_beat = 0
    ortulu_beat = 0

    for idx, sahne in enumerate(sahneler_ham, 1):
        if not isinstance(sahne, dict):
            continue
        sahne_no = _int_deger(sahne.get("no")) or idx
        sahne_id = str(sahne.get("id") or f"s{sahne_no:02d}")
        baslik = str(sahne.get("baslik") or sahne.get("slugline") or sahne_id).strip()
        kabul_gerekcesi = str(sahne.get("kabul_gerekcesi") or "").strip()

        beatler_ham = _sahne_beatleri(sahne, sahne_id)
        beat_idleri = {b["id"] for b in beatler_ham}
        sahne_plan_idleri = {str(x).strip() for x in (sahne.get("planlar") or []) if str(x).strip()}

        sahne_planlari = [
            sh for sh in shots_ham
            if isinstance(sh, dict) and _plan_sahneye_ait_mi(sh, sahne_no, sahne_plan_idleri, beat_idleri)
        ]

        # Sahnedeki planlarin herhangi biri acik `beat` eslestirmesi kullaniyor mu?
        acik_beat_modu = any(bool(_beat_referanslari(sh)) for sh in sahne_planlari)
        coverage_turleri = sorted({c for sh in sahne_planlari if (c := _plan_coverage(sh))})

        beat_sonuclari: list[dict] = []
        sahne_ortulu = 0
        for b_idx, beat in enumerate(beatler_ham, 1):
            eslesen: list[dict] = []
            for sh in sahne_planlari:
                cov = _plan_coverage(sh)
                refs = _beat_referanslari(sh)
                if refs:
                    if _plan_beati_kapsar_mi(sh, beat, b_idx):
                        eslesen.append(sh)
                elif cov in _MASTER_COVERAGE:
                    eslesen.append(sh)
                elif not acik_beat_modu:
                    # Eski/basit shotlistlerde hicbir plan beat alani tasimiyorsa sahne planlari sahneyi orter
                    eslesen.append(sh)

            ortulu = bool(eslesen)
            if ortulu:
                sahne_ortulu += 1
            else:
                beat_kabul = beat.get("kabul_gerekcesi") or kabul_gerekcesi
                if not beat_kabul:
                    uyarilar.append(
                        f"{sahne_id} ({baslik}) {beat['id']} [{beat['tur']}]: kapsayan plan yok — \"{beat['metin'][:80]}\""
                    )

            beat_sonuclari.append({
                "id": beat["id"],
                "tur": beat["tur"],
                "metin": beat["metin"],
                "kim": beat["kim"],
                "ortulu": ortulu,
                "planlar": [str(sh.get("id") or "") for sh in eslesen if sh.get("id")],
                "coverage": sorted({c for sh in eslesen if (c := _plan_coverage(sh))}),
                "oncelik": sorted({str(sh.get("priority") or "").strip().upper() for sh in eslesen if sh.get("priority")}),
                "durum": _plan_durumu(eslesen),
            })

        # §10: Diyalog sahnesinde reaction / close-up / two-shot coverage uyarisi
        diyalog_var = any(b["tur"] == "diyalog" for b in beatler_ham)
        if diyalog_var and sahne_planlari and not kabul_gerekcesi:
            if not (set(coverage_turleri) & _REACTION_COVERAGE):
                uyarilar.append(
                    f"{sahne_id} ({baslik}): diyalog sahnesinde reaction/close-up/two-shot coverage eksik"
                )

        if not beatler_ham and not sahne_planlari and not kabul_gerekcesi:
            uyarilar.append(f"{sahne_id} ({baslik}): sahnede hem beat hem plan eksik")

        s_toplam = len(beatler_ham)
        s_eksik = s_toplam - sahne_ortulu
        s_oran = round(sahne_ortulu / s_toplam, 4) if s_toplam > 0 else 0.0

        toplam_beat += s_toplam
        ortulu_beat += sahne_ortulu

        sahneler_cikti.append({
            "sahne_id": sahne_id,
            "sahne_no": sahne_no,
            "baslik": baslik,
            "planlar": [str(sh.get("id") or "") for sh in sahne_planlari if sh.get("id")],
            "coverage_turleri": coverage_turleri,
            "toplam_beat": s_toplam,
            "ortulu_beat": sahne_ortulu,
            "eksik_beat_sayisi": s_eksik,
            "kapsama_orani": s_oran,
            "kabul_gerekcesi": kabul_gerekcesi,
            "beatler": beat_sonuclari,
        })

    eksik_beat_sayisi = toplam_beat - ortulu_beat
    kapsama_orani = round(ortulu_beat / toplam_beat, 4) if toplam_beat > 0 else 0.0

    return {
        "film": film_adi,
        "toplam_beat": toplam_beat,
        "ortulu_beat": ortulu_beat,
        "eksik_beat_sayisi": eksik_beat_sayisi,
        "kapsama_orani": kapsama_orani,
        "sahneler": sahneler_cikti,
        "uyarilar": uyarilar,
    }


def lining_yaz(film) -> tuple[Path, dict]:
    """Coverage Map verisini hesaplar ve 03_previz/coverage_map.json dosyasina yazar."""
    veri = lining_hesapla(film)
    hedef = Path(film) / COVERAGE_REL
    _ortak.json_yaz(hedef, veri)
    return hedef, veri

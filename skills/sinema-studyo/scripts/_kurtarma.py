#!/usr/bin/env python3
"""sinema-studyo 3-Deneme Minimal-Diff ve Kurtarma Plani motoru.

Basarisiz bir AI video cekiminde her seyi bastan yazmak yerine kontrollu iyilestirme uygular:
  1. 3-Deneme Minimal-Diff (MAX_DENEME = 3): her denemede YALNIZCA TEK bir parametre degisir:
       - Deneme 1: seed
       - Deneme 2: aksiyon/hareket sadelestirme (tek alan)
       - Deneme 3: kamera veya referans kilitleme (tek alan)
     Deneme 4+ icin `limit_asildi: True` doner ve kurtarma planina gecis onerilir.
  2. 6 Kurtarma Plani Sablonu:
       ("silhouette", "over_shoulder", "reaction", "insert", "atmosphere", "pov")
     Hata sinifina gore en dusuk riskli kurtarma planini secer ve `recovery_of` bagli
     hazir plan sozlugu uretir.

CLI:
  sinema.py kurtarma oner <film> --shot <id> --hata <sinif> [--deneme N] [--json]
"""
import argparse
import copy
import hashlib
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _ortak  # noqa: E402

MAX_DENEME = 3
SHOTLIST_REL = Path("03_previz") / "shotlist.json"

RECOVERY_TURLERI = (
    "silhouette",
    "over_shoulder",
    "reaction",
    "insert",
    "atmosphere",
    "pov",
)

_STATIK_RE = re.compile(
    r"^(?:static|locked(?:[- ]?off)?|lock[- ]?off|fixed|still|tripod|sabit|kilitli|hareketsiz|none|yok|-)"
    r"(?:[\s/,.;:-]+(?:static|locked(?:[- ]?off)?|lock[- ]?off|fixed|still|tripod|sabit|kilitli|hareketsiz|none|yok|-))*$",
    re.I,
)

# Hata sinifi -> (birincil_kurtarma_turu, alternatifler, Turkce gerekce)
_HATA_KURTARMA_HARITASI: dict[str, tuple[str, tuple[str, ...], str]] = {
    "anatomy": (
        "silhouette",
        ("over_shoulder", "insert"),
        "Anatomi/uzuv bozulmasini gizlemek icin kontrastli siluet veya omuz ustu cerceve onerilir.",
    ),
    "anatomi": (
        "silhouette",
        ("over_shoulder", "insert"),
        "Anatomi/uzuv bozulmasini gizlemek icin kontrastli siluet veya omuz ustu cerceve onerilir.",
    ),
    "hand": (
        "insert",
        ("silhouette", "over_shoulder"),
        "El/parmak bozulmasinda kontrollu tek nesneli insert veya siluet daha guvenlidir.",
    ),
    "identity-drift": (
        "over_shoulder",
        ("silhouette", "reaction"),
        "Kimlik kaymasinda yuzu dogrudan gostermeyen omuz ustu (OTS) veya siluet surekliligi korur.",
    ),
    "identity_drift": (
        "over_shoulder",
        ("silhouette", "reaction"),
        "Kimlik kaymasinda yuzu dogrudan gostermeyen omuz ustu (OTS) veya siluet surekliligi korur.",
    ),
    "kimlik": (
        "over_shoulder",
        ("silhouette", "reaction"),
        "Kimlik kaymasinda yuzu dogrudan gostermeyen omuz ustu (OTS) veya siluet surekliligi korur.",
    ),
    "prop-physics": (
        "insert",
        ("reaction", "atmosphere"),
        "Nesne/fizik bozulmasinda kisa, sabit tekil insert plan fiziksel etkileşimi izole eder.",
    ),
    "prop_physics": (
        "insert",
        ("reaction", "atmosphere"),
        "Nesne/fizik bozulmasinda kisa, sabit tekil insert plan fiziksel etkileşimi izole eder.",
    ),
    "fizik": (
        "insert",
        ("reaction", "atmosphere"),
        "Nesne/fizik bozulmasinda kisa, sabit tekil insert plan fiziksel etkileşimi izole eder.",
    ),
    "unwanted-camera": (
        "atmosphere",
        ("insert", "silhouette"),
        "Istenmeyen kamera hareketinde sabit atmosferik kesme (cutaway) ritmi bozmadan gecis saglar.",
    ),
    "unwanted_camera": (
        "atmosphere",
        ("insert", "silhouette"),
        "Istenmeyen kamera hareketinde sabit atmosferik kesme (cutaway) ritmi bozmadan gecis saglar.",
    ),
    "kamera": (
        "atmosphere",
        ("insert", "silhouette"),
        "Istenmeyen kamera hareketinde sabit atmosferik kesme (cutaway) ritmi bozmadan gecis saglar.",
    ),
    "lip-sync": (
        "reaction",
        ("over_shoulder", "insert"),
        "Dudak senkronu hatasinda dinleyicinin tepki plani (reaction) sesin altini temiz kapatir.",
    ),
    "lipsync": (
        "reaction",
        ("over_shoulder", "insert"),
        "Dudak senkronu hatasinda dinleyicinin tepki plani (reaction) sesin altini temiz kapatir.",
    ),
    "diyalog": (
        "reaction",
        ("over_shoulder", "insert"),
        "Diyalog/ifade hatasinda tepki plani veya omuz ustu kesme duygusal akisi korur.",
    ),
    "blocking": (
        "pov",
        ("over_shoulder", "atmosphere"),
        "Mizansen/eksen hatasinda karakterin bakis acisindan (POV) plan uzamsal yon hissini kurtarir.",
    ),
    "eyeline": (
        "pov",
        ("over_shoulder", "reaction"),
        "Bakis yonu uyumsuzlugunda POV veya omuz ustu kesme 180 derece eksenini toparlar.",
    ),
}

_KURTARMA_SABLONLARI: dict[str, dict[str, str]] = {
    "silhouette": {
        "size": "wide silhouette",
        "movement": "static locked-off",
        "prompt_ek": "backlit silhouette against motivated background light, clear body outline, static locked-off camera",
        "aksiyon_sablon": "Subject seen in clean backlit silhouette, minimal slow posture shift.",
    },
    "over_shoulder": {
        "size": "over-the-shoulder",
        "movement": "static locked-off",
        "prompt_ek": "over-the-shoulder framing from behind foreground shoulder, face partially obscured, static locked-off camera",
        "aksiyon_sablon": "Framed over the shoulder from behind, keeping gaze toward scene focal point.",
    },
    "reaction": {
        "size": "close-up reaction",
        "movement": "static locked-off",
        "prompt_ek": "quiet close-up reaction shot, subtle eye movement and breathing, static locked-off camera",
        "aksiyon_sablon": "Subtle listening reaction beat with steady eye line and minimal head motion.",
    },
    "insert": {
        "size": "insert",
        "movement": "static locked-off",
        "prompt_ek": "tight static insert detail shot of key prop or surface texture, shallow depth of field, locked-off camera",
        "aksiyon_sablon": "Isolated detail insert on key object without complex hand interaction.",
    },
    "atmosphere": {
        "size": "wide atmosphere",
        "movement": "static locked-off",
        "prompt_ek": "quiet environmental atmosphere cutaway, subtle ambient motion only (wind, dust, light), static locked-off camera",
        "aksiyon_sablon": "Environmental cutaway holding on room/location texture and ambient light.",
    },
    "pov": {
        "size": "pov",
        "movement": "static locked-off",
        "prompt_ek": "subjective first-person POV framing looking toward target object or space, steady natural perspective",
        "aksiyon_sablon": "First-person POV observing the focal element directly.",
    },
}


def _hata_norm(hata_sinifi: str) -> str:
    s = str(hata_sinifi or "").strip().lower()
    return re.sub(r"\s+", "-", s) or "genel"


def _yeni_seed(eski_seed, shot_id: str, hata: str, deneme_no: int) -> int:
    if isinstance(eski_seed, int) and not isinstance(eski_seed, bool):
        return eski_seed + 101 * deneme_no
    anahtar = f"{shot_id}:{hata}:{deneme_no}".encode("utf-8")
    return 10000 + (int(hashlib.sha256(anahtar).hexdigest()[:8], 16) % 890000)


def _aksiyon_sadelestir(metin: str) -> str:
    ham = str(metin or "").strip()
    if not ham:
        return "Single slow, controlled beat; minimal subject movement."
    # Ilk cumleyi veya baglac oncesi tek eylemi tut
    parca = re.split(r"[.;!?]+|\bthen\b|\band then\b|\bwhile\b|\bsonra\b|\bardindan\b", ham, maxsplit=1, flags=re.I)[0].strip(" ,;:-")
    if not parca:
        parca = ham
    if parca.lower() == ham.lower():
        return f"{parca} (single slow, restrained motion)"
    return f"{parca} (simplified single action)"


def _hareket_sadelestir(metin: str) -> str:
    ham = str(metin or "").strip()
    if not ham or _STATIK_RE.match(ham):
        return "static locked-off"
    return "slow subtle push-in (single axis)"


def minimal_diff_plan(shot: dict, hata_sinifi: str, deneme_no: int) -> dict:
    """3-Deneme Minimal-Diff motoru: her denemede yalnizca tek parametre degistirir.

    - deneme_no == 1 -> yalnizca `seed` degisir
    - deneme_no == 2 -> yalnizca `action` (yoksa `movement`/`camera_movement`) sadelestirilir
    - deneme_no == 3 -> yalnizca kamera (`camera_movement`/`movement`) veya referans (`ref_lock`) kilitlenir
    - deneme_no > MAX_DENEME (3) -> `limit_asildi: True`, kurtarma plani onerilir
    """
    if not isinstance(shot, dict):
        raise TypeError("shot bir sozluk (dict) olmali")
    if isinstance(deneme_no, bool) or not isinstance(deneme_no, int) or deneme_no < 1:
        raise ValueError("deneme_no 1 veya daha buyuk bir tam sayi olmali")

    hata = _hata_norm(hata_sinifi)
    shot_id = str(shot.get("id") or "shot")
    guncel = copy.deepcopy(shot)

    if deneme_no > MAX_DENEME:
        kurtarma = kurtarma_plani_oner(shot, hata)
        return {
            "deneme_no": deneme_no,
            "hata_sinifi": hata,
            "degisen_alan": None,
            "eski": None,
            "yeni": None,
            "diff_ozeti": (
                f"Deneme limiti ({MAX_DENEME}) asildi (#{deneme_no}); parametre kurcalamayi durdurun, "
                f"'{kurtarma['tur']}' kurtarma planina gecin."
            ),
            "limit_asildi": True,
            "guncel_shot": guncel,
            "onerilen_kurtarma": kurtarma,
        }

    if deneme_no == 1:
        alan = "seed"
        eski = shot.get("seed")
        yeni = _yeni_seed(eski, shot_id, hata, deneme_no)
        guncel[alan] = yeni
        ozet = f"Deneme 1/{MAX_DENEME} [{hata}]: yalnizca '{alan}' degisti ({eski!r} -> {yeni!r})."
    elif deneme_no == 2:
        if str(shot.get("action") or "").strip():
            alan = "action"
            eski = shot.get("action")
            yeni = _aksiyon_sadelestir(eski)
        elif str(shot.get("movement") or "").strip():
            alan = "movement"
            eski = shot.get("movement")
            yeni = _hareket_sadelestir(eski)
        elif str(shot.get("camera_movement") or "").strip():
            alan = "camera_movement"
            eski = shot.get("camera_movement")
            yeni = _hareket_sadelestir(eski)
        else:
            alan = "action"
            eski = shot.get("action")
            yeni = _aksiyon_sadelestir("")
        guncel[alan] = yeni
        ozet = f"Deneme 2/{MAX_DENEME} [{hata}]: yalnizca '{alan}' sadelestirildi."
    else:  # deneme_no == 3
        cam_alan = "camera_movement" if "camera_movement" in shot else ("movement" if "movement" in shot else None)
        cam_deger = str(shot.get(cam_alan) or "").strip() if cam_alan else ""
        if cam_alan and cam_deger and not _STATIK_RE.match(cam_deger):
            alan = cam_alan
            eski = shot.get(alan)
            yeni = "static locked-off"
            guncel[alan] = yeni
            ozet = f"Deneme 3/{MAX_DENEME} [{hata}]: yalnizca '{alan}' sabit kameraya kilitlendi."
        else:
            alan = "ref_lock"
            eski = shot.get("ref_lock")
            yeni = True
            guncel[alan] = yeni
            ozet = f"Deneme 3/{MAX_DENEME} [{hata}]: kamera zaten sabit; yalnizca '{alan}' kilitlendi (True)."

    return {
        "deneme_no": deneme_no,
        "hata_sinifi": hata,
        "degisen_alan": alan,
        "eski": eski,
        "yeni": yeni,
        "diff_ozeti": ozet,
        "limit_asildi": False,
        "guncel_shot": guncel,
    }


def kurtarma_plani_oner(shot: dict, hata_sinifi: str) -> dict:
    """Hata sinifina gore 6 sablondan en uygun kurtarma planini onerir ve hazir plan sozlugu uretir."""
    if not isinstance(shot, dict):
        raise TypeError("shot bir sozluk (dict) olmali")

    hata = _hata_norm(hata_sinifi)
    tur, alternatifler, gerekce = _HATA_KURTARMA_HARITASI.get(
        hata,
        (
            "atmosphere",
            ("insert", "reaction"),
            f"'{hata}' hatasi icin en dusuk riskli evrensel kurtarma plani sabit atmosferik kesmedir.",
        ),
    )
    sablon = _KURTARMA_SABLONLARI[tur]
    kaynak_id = str(shot.get("id") or "shot")
    sure = shot.get("duration_s")
    try:
        hedef_sure = round(min(max(float(sure), 1.5), 4.0), 2) if sure is not None else 3.0
    except (TypeError, ValueError):
        hedef_sure = 3.0

    plan = {
        "id": f"{kaynak_id}_rec_{tur}",
        "recovery_of": kaynak_id,
        "recovery_type": tur,
        "recovery_reason": hata,
        "size": sablon["size"],
        "movement": sablon["movement"],
        "duration_s": hedef_sure,
        "action": sablon["aksiyon_sablon"],
        "prompt_ek": sablon["prompt_ek"],
    }
    for kopya_alan in ("scene", "beat", "location", "time_of_day", "lighting", "engine"):
        if shot.get(kopya_alan) is not None:
            plan[kopya_alan] = shot[kopya_alan]

    return {
        "tur": tur,
        "hata_sinifi": hata,
        "recovery_of": kaynak_id,
        "gerekce": gerekce,
        "alternatifler": list(alternatifler),
        "kurtarma_plani": plan,
    }


def _plan_bul(film: Path, shot_id: str) -> dict:
    sl = _ortak.json_oku(film / SHOTLIST_REL, {"shots": []})
    for s in sl.get("shots", []):
        if isinstance(s, dict) and s.get("id") == shot_id:
            return s
    _ortak.hata(f"shotlist.json icinde plan bulunamadi: {shot_id!r}", 2)
    return {}


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="sinema.py kurtarma",
        description="3-Deneme Minimal-Diff ve 6 sablonlu kurtarma plani onerici.",
    )
    sub = p.add_subparsers(dest="komut", required=True)

    p_oner = sub.add_parser("oner", help="Belirli bir plan ve hata sinifi icin minimal-diff + kurtarma plani oner.")
    p_oner.add_argument("film", help="Film klasoru veya adi")
    p_oner.add_argument("--shot", required=True, help="Plan kimligi (shot id)")
    p_oner.add_argument("--hata", required=True, help="Hata sinifi (orn: anatomy, identity-drift, prop-physics, unwanted-camera)")
    p_oner.add_argument("--deneme", type=int, default=1, help="Deneme numarasi (1..3 minimal-diff, 4+ kurtarma)")
    p_oner.add_argument("--json", action="store_true", help="JSON cikti ver")
    return p


def k_kurtarma(args=None) -> None:
    """CLI handler: oner <film> --shot <id> --hata <sinif> [--deneme N] [--json]."""
    if isinstance(args, argparse.Namespace):
        a = args
    else:
        a = _parser().parse_args(args)

    film = _ortak.film_yolu(a.film)
    if a.komut == "oner":
        shot = _plan_bul(film, a.shot)
        diff = minimal_diff_plan(shot, a.hata, a.deneme)
        kurtarma = diff.get("onerilen_kurtarma") or kurtarma_plani_oner(shot, a.hata)
        cikti = {
            "film": str(film),
            "shot_id": a.shot,
            "minimal_diff": diff,
            "kurtarma_plani": kurtarma,
        }
        if getattr(a, "json", False):
            print(json.dumps(cikti, ensure_ascii=False, indent=2))
            return

        print(f"Kurtarma Onerisi [{a.shot}] (hata: {diff['hata_sinifi']}, deneme: {diff['deneme_no']}/{MAX_DENEME})")
        print(f"  Minimal-Diff : {diff['diff_ozeti']}")
        if diff["degisen_alan"]:
            print(f"  Degisen Alan : {diff['degisen_alan']} ({diff['eski']!r} -> {diff['yeni']!r})")
        print(f"  Kurtarma Tur : {kurtarma['tur']} (alternatifler: {', '.join(kurtarma['alternatifler'])})")
        print(f"  Gerekce      : {kurtarma['gerekce']}")
        print(f"  Yeni Plan ID : {kurtarma['kurtarma_plani']['id']} (recovery_of={kurtarma['recovery_of']})")


if __name__ == "__main__":
    k_kurtarma(sys.argv[1:])

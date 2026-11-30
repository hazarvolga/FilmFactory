#!/usr/bin/env python3
"""sinema-studyo 3-Katmanli Renk Mirasi motoru (Project Look -> Scene Look -> Shot Override).

kutuphane/13 bolum 10.3 ve 03 ACES 2.0 ilkelerini uygular:
  - Katman 1: Project Look (`01_bible/look_dna.json` + `01_bible/renk_mirasi.json["project"]`)
  - Katman 2: Scene Look   (`01_bible/renk_mirasi.json["scenes"][<scene>]`)
  - Katman 3: Shot Override (`01_bible/renk_mirasi.json["shots"][<shot_id>]` + `shotlist.json` ici `color_override`)

Degismez guvenlik/teslim kurallari:
  - `master_look_zero`: her zaman `True` (4K master DaVinci Resolve icin temiz `LOOK=0` uretilir).
  - `hdr_direction`: her zaman `"HDR_TO_SDR_TRIM_ONLY"` (asla SDR -> HDR yukseltme yapilmaz).
"""
import argparse
import copy
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _look_dna  # noqa: E402
import _ortak  # noqa: E402

SCHEMA_VERSION = "1.0"
ACES_VERSION = "2.0"
HDR_DIRECTION = "HDR_TO_SDR_TRIM_ONLY"
MASTER_LOOK_ZERO = True

RENK_MIRASI_REL = Path("01_bible") / "renk_mirasi.json"
SHOTLIST_REL = Path("03_previz") / "shotlist.json"

_VARSAYILAN_PROJECT = {
    "aces_version": ACES_VERSION,
    "working_space": "ACEScct",
    "odt": "Rec.709 (100 nits)",
    "lut": None,
    "lut_strength": 0.0,
    "cdl": {
        "slope": [1.0, 1.0, 1.0],
        "offset": [0.0, 0.0, 0.0],
        "power": [1.0, 1.0, 1.0],
        "saturation": 1.0,
    },
    "exposure_ev": 0.0,
    "temp_shift": 0.0,
    "tint_shift": 0.0,
    "notlar": "",
}

_SABLON = {
    "schema_version": SCHEMA_VERSION,
    "aces_version": ACES_VERSION,
    "master_look_zero": MASTER_LOOK_ZERO,
    "hdr_direction": HDR_DIRECTION,
    "project": copy.deepcopy(_VARSAYILAN_PROJECT),
    "scenes": {},
    "shots": {},
}

_COZULEN_ALANLAR = (
    "working_space",
    "odt",
    "lut",
    "lut_strength",
    "exposure_ev",
    "temp_shift",
    "tint_shift",
    "notlar",
)


def sablon() -> dict:
    """Yeni film icin bos/varsayilan renk_mirasi.json sablonunun derin kopyasini dondurur."""
    return copy.deepcopy(_SABLON)


def yukle(film) -> dict:
    """01_bible/renk_mirasi.json dosyasini okur; yoksa veya bozuksa {} dondurur."""
    yol = Path(film) / RENK_MIRASI_REL
    if not yol.exists():
        return {}
    veri = _ortak.json_oku(yol, {})
    return veri if isinstance(veri, dict) else {}


def _cdl_birlestir(taban: dict, uzerine: dict) -> dict:
    sonuc = copy.deepcopy(taban)
    if not isinstance(uzerine, dict):
        return sonuc
    for k in ("slope", "offset", "power", "saturation"):
        if k in uzerine and uzerine[k] is not None:
            sonuc[k] = copy.deepcopy(uzerine[k])
    return sonuc


def _katman_uygula(hedef: dict, kaynak_haritasi: dict, katman_adi: str, veri: dict, uyarilar: list[str]) -> bool:
    """Bir katmandaki tanimli alanlari hedef sozluge yazar ve kaynak haritasini gunceller."""
    if not isinstance(veri, dict) or not veri:
        return False

    if veri.get("master_look_zero") is False:
        uyarilar.append(
            f"{katman_adi}: master_look_zero=False istendi ancak 4K master kurali geregi True (LOOK=0) korundu."
        )
    if "hdr_direction" in veri and veri["hdr_direction"] not in (None, "", HDR_DIRECTION):
        uyarilar.append(
            f"{katman_adi}: hdr_direction={veri['hdr_direction']!r} reddedildi; "
            f"yalnizca {HDR_DIRECTION!r} izinlidir (asla SDR->HDR yapilmaz)."
        )

    degisti = False
    for alan in _COZULEN_ALANLAR:
        if alan in veri and veri[alan] is not None:
            hedef[alan] = copy.deepcopy(veri[alan])
            kaynak_haritasi[alan] = katman_adi
            degisti = True

    if isinstance(veri.get("cdl"), dict) and veri["cdl"]:
        hedef["cdl"] = _cdl_birlestir(hedef["cdl"], veri["cdl"])
        for cdl_k, cdl_v in veri["cdl"].items():
            if cdl_k in ("slope", "offset", "power", "saturation") and cdl_v is not None:
                kaynak_haritasi[f"cdl.{cdl_k}"] = katman_adi
                degisti = True

    return degisti


def _look_dna_katmani(dna: dict) -> dict:
    """look_dna.json icindeki renk/notrluk notlarini proje tabanina yansitir."""
    if not isinstance(dna, dict) or not dna:
        return {}
    out = {}
    dp = dna.get("dp_lens_kilidi") if isinstance(dna.get("dp_lens_kilidi"), dict) else {}
    notrluk = str(dp.get("renk_notrlugu") or "").strip()
    if notrluk:
        out["notlar"] = notrluk
    return out


def _shot_kaydi_bul(sl: dict, shot_id: str) -> dict:
    for s in sl.get("shots", []):
        if isinstance(s, dict) and s.get("id") == shot_id:
            return s
    return {}


def _sahne_verisi_bul(miras: dict, scene_id) -> dict:
    if scene_id is None:
        return {}
    sahneler = miras.get("scenes") or miras.get("sahneler") or {}
    if not isinstance(sahneler, dict):
        return {}
    adaylar = [str(scene_id)]
    if str(scene_id).isdigit():
        n = int(scene_id)
        adaylar.extend([f"sc{n:02d}", f"S{n:02d}", f"scene_{n}"])
    for anahtar in adaylar:
        if isinstance(sahneler.get(anahtar), dict):
            return sahneler[anahtar]
    return {}


def renk_coz(film, shot_id: str) -> dict:
    """Belirli bir plan icin 3 katmanli renk mirasini cozer (Project -> Scene -> Shot).

    Her kosulda `master_look_zero: True` ve `hdr_direction: "HDR_TO_SDR_TRIM_ONLY"` korunur.
    """
    film_yol = Path(film)
    miras = yukle(film_yol)
    dna = _look_dna.yukle(film_yol)
    sl = _ortak.json_oku(film_yol / SHOTLIST_REL, {"shots": []})
    shot = _shot_kaydi_bul(sl, shot_id)
    scene_id = shot.get("scene")

    uyarilar: list[str] = []
    # Kok duzeyde kural ihlali kontrolu
    if miras.get("master_look_zero") is False:
        uyarilar.append("kok: master_look_zero=False istendi ancak 4K master kurali geregi True (LOOK=0) korundu.")
    if "hdr_direction" in miras and miras["hdr_direction"] not in (None, "", HDR_DIRECTION):
        uyarilar.append(
            f"kok: hdr_direction={miras['hdr_direction']!r} reddedildi; "
            f"yalnizca {HDR_DIRECTION!r} izinlidir (asla SDR->HDR yapilmaz)."
        )

    cozulen = copy.deepcopy(_VARSAYILAN_PROJECT)
    kaynak_haritasi = {k: "varsayilan" for k in _COZULEN_ALANLAR}
    for cdl_k in ("slope", "offset", "power", "saturation"):
        kaynak_haritasi[f"cdl.{cdl_k}"] = "varsayilan"

    uygulanan_katmanlar: list[str] = []

    # Katman 0.5: Look DNA tabani
    dna_katmani = _look_dna_katmani(dna)
    if _katman_uygula(cozulen, kaynak_haritasi, "look_dna", dna_katmani, uyarilar):
        uygulanan_katmanlar.append("look_dna")

    # Katman 1: Project Look
    proje_katmani = miras.get("project") or miras.get("proje") or {}
    if _katman_uygula(cozulen, kaynak_haritasi, "project", proje_katmani, uyarilar):
        uygulanan_katmanlar.append("project")

    # Katman 2: Scene Look
    sahne_katmani = _sahne_verisi_bul(miras, scene_id)
    if _katman_uygula(cozulen, kaynak_haritasi, "scene", sahne_katmani, uyarilar):
        uygulanan_katmanlar.append("scene")

    # Katman 3: Shot Override (renk_mirasi.json + shotlist.json color_override)
    shot_haritasi = miras.get("shots") or miras.get("planlar") or {}
    shot_katmani = shot_haritasi.get(shot_id) if isinstance(shot_haritasi, dict) else {}
    shot_inline = shot.get("color_override") if isinstance(shot.get("color_override"), dict) else {}
    birlesik_shot = {}
    if isinstance(shot_katmani, dict):
        birlesik_shot.update(shot_katmani)
    if shot_inline:
        birlesik_shot.update(shot_inline)
    if _katman_uygula(cozulen, kaynak_haritasi, "shot", birlesik_shot, uyarilar):
        uygulanan_katmanlar.append("shot")

    return {
        "shot_id": shot_id,
        "scene": scene_id,
        "aces_version": ACES_VERSION,
        "working_space": cozulen["working_space"],
        "odt": cozulen["odt"],
        "master_look_zero": MASTER_LOOK_ZERO,
        "hdr_direction": HDR_DIRECTION,
        "lut": cozulen["lut"],
        "lut_strength": cozulen["lut_strength"],
        "cdl": cozulen["cdl"],
        "exposure_ev": cozulen["exposure_ev"],
        "temp_shift": cozulen["temp_shift"],
        "tint_shift": cozulen["tint_shift"],
        "notlar": cozulen["notlar"],
        "uygulanan_katmanlar": uygulanan_katmanlar,
        "kaynak_haritasi": kaynak_haritasi,
        "uyarilar": uyarilar,
    }


def resolve_renk_raporu(film) -> dict:
    """DaVinci Resolve teslimi icin tum planlarin cozulmus LUT/ACES/override raporunu uretir."""
    film_yol = Path(film)
    sl = _ortak.json_oku(film_yol / SHOTLIST_REL, {"shots": []})
    miras = yukle(film_yol)
    planlar = []
    tum_uyarilar: list[str] = []

    for s in sl.get("shots", []):
        if not isinstance(s, dict) or not s.get("id"):
            continue
        cozum = renk_coz(film_yol, s["id"])
        planlar.append(cozum)
        for u in cozum["uyarilar"]:
            if u not in tum_uyarilar:
                tum_uyarilar.append(u)

    # Plan yoksa bile kok uyarilari gorunsun
    if not planlar:
        ornek = renk_coz(film_yol, "__project__")
        tum_uyarilar.extend(ornek["uyarilar"])

    override_sayisi = sum(1 for p in planlar if "shot" in p["uygulanan_katmanlar"])
    sahne_override_sayisi = sum(1 for p in planlar if "scene" in p["uygulanan_katmanlar"])

    return {
        "film": str(film_yol),
        "aces_version": ACES_VERSION,
        "master_look_zero": MASTER_LOOK_ZERO,
        "hdr_direction": HDR_DIRECTION,
        "renk_mirasi_mevcut": bool(miras),
        "plan_sayisi": len(planlar),
        "sahne_override_sayisi": sahne_override_sayisi,
        "shot_override_sayisi": override_sayisi,
        "planlar": planlar,
        "uyarilar": tum_uyarilar,
    }


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="sinema.py renk-mirasi",
        description="3-katmanli renk mirasi cozucu ve DaVinci Resolve raporu (LOOK=0, ACES 2.0).",
    )
    sub = p.add_subparsers(dest="komut", required=True)
    p_rapor = sub.add_parser("rapor", help="Tum planlar veya tek bir plan icin renk mirasi raporu.")
    p_rapor.add_argument("film", help="Film klasoru veya adi")
    p_rapor.add_argument("--shot", default="", help="Yalnizca belirtilen plani coz")
    p_rapor.add_argument("--json", action="store_true", help="JSON cikti ver")
    return p


def k_renk_mirasi(args=None) -> None:
    if isinstance(args, argparse.Namespace):
        a = args
    else:
        a = _parser().parse_args(args)

    film = _ortak.film_yolu(a.film)
    if a.komut == "rapor":
        veri = renk_coz(film, a.shot) if a.shot else resolve_renk_raporu(film)
        if getattr(a, "json", False):
            print(json.dumps(veri, ensure_ascii=False, indent=2))
            return
        if a.shot:
            print(f"Renk Mirasi [{a.shot}] (ACES {veri['aces_version']}, LOOK=0={veri['master_look_zero']}):")
            print(f"  Calisma Alani : {veri['working_space']} -> {veri['odt']}")
            print(f"  HDR Yonu      : {veri['hdr_direction']}")
            print(f"  LUT           : {veri['lut'] or '(yok)'} (guc={veri['lut_strength']})")
            print(f"  Katmanlar     : {', '.join(veri['uygulanan_katmanlar']) or 'varsayilan'}")
        else:
            print(f"DaVinci Resolve Renk Raporu: {film} (ACES {veri['aces_version']}, LOOK=0={veri['master_look_zero']})")
            print(f"  HDR Yonu : {veri['hdr_direction']}")
            print(f"  Planlar  : {veri['plan_sayisi']} (sahne override={veri['sahne_override_sayisi']}, shot override={veri['shot_override_sayisi']})")
            for p_item in veri["planlar"]:
                print(f"  - {p_item['shot_id']}: lut={p_item['lut'] or '-'} katman={','.join(p_item['uygulanan_katmanlar']) or 'varsayilan'}")


if __name__ == "__main__":
    k_renk_mirasi(sys.argv[1:])

#!/usr/bin/env python3
"""sinema-studyo Otonom Blender 3B Sahne Kurucu (_blender_sahne_kur.py).

2 Katmanli Studyo Hiyerarsisi (saf Python spec uretimi + headless Blender kurucusu):
  - Katman 1 · Master 3D Set (`01_bible/referans/mekan/<location_id>.blend`):
      `continuity.json` (`locations`, `spatial_layouts`, `donem`), `look_dna.json`
      ve `<film>/01_bible/referans/polyhaven/` altindaki CC0 HDRI dosyalarindan
      mekan arketipini (`acik_deniz`, `liman_rihtim`, `dar_sokak`, `kapali_oda`,
      `genis_arazi`) otomatik siniflandirir, temel geometri, referans noktalari,
      HDRI/dunya dugumu ve motive temel isiklarla Master Set `.blend` dosyasini kurar.
  - Katman 2 · Plan Sahnesi (`03_previz/blender/<shot_id>.blend`):
      `shotlist.json`, `continuity.json`, `look_dna.json` ve varsa Master Set
      `.blend` dosyasini taban (miras) olarak acar; kamera animasyonunu (`1..56`
      kare, 24fps, lens mm, `crane/dolly/push/pull/arc/static` + deniz salinimi),
      taninabilir insan siluetlerini (bas kuresi + govde/pelerin konisi + 2 kol +
      adim atan 2 bacak — duz silindir yasak, ogrenilenler.md §45) ve prop `.glb`
      yollarini ekleyip plan `.blend` sahnesini kaydeder.

Tum sahneler `BLENDER_EEVEE`, `view_transform='Standard'`, `look='None'` (`LOOK=0`)
ile temiz master olarak kaydedilir.

Headless Blender icinden `--background --factory-startup --python-exit-code 1
--python _blender_sahne_kur.py -- <job.json>` ile calisir.
"""
from __future__ import annotations

import glob
import json
import math
import os
import re
import shutil
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _gercek_boy  # noqa: E402
import _karakter  # noqa: E402
import _look_dna  # noqa: E402
import _ortak  # noqa: E402
import _polyhaven  # noqa: E402

BLENDER_APP_GLOB = "/Applications/Blender*.app/Contents/MacOS/Blender"
BLENDER_ZAMAN_ASIMI_S = _ortak.zaman_asimi_oku("BLENDER_ZAMAN_ASIMI_S", 3600)
_SAFE_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,95}$")

ARKETIPLER = ("acik_deniz", "liman_rihtim", "dar_sokak", "kapali_oda", "genis_arazi")

# Oncelik sirali arketip anahtar kelimeleri: liman/rihtim acik denizden once kontrol edilir.
_ARKETIP_KURALLARI: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "liman_rihtim",
        (
            "liman",
            "rihtim",
            "rıhtım",
            "iskele",
            "tersane",
            "harbor",
            "harbour",
            "quay",
            "pier",
            "dock",
            "wharf",
            "port",
            "shipyard",
            "boatyard",
            "waterfront",
            "galata",
            "marina",
        ),
    ),
    (
        "acik_deniz",
        (
            "acik_deniz",
            "açık deniz",
            "open sea",
            "high seas",
            "ocean",
            "okyanus",
            "deniz",
            "maritime",
            "galleon",
            "kalyon",
            "frigate",
            "ship deck",
            "guverte",
            "güverte",
            "deck",
            "gemi",
            "vessel",
            "sea storm",
            "dalga",
            "waves",
        ),
    ),
    (
        "dar_sokak",
        (
            "dar_sokak",
            "sokak",
            "cadde",
            "alley",
            "alleyway",
            "street",
            "cobblestone",
            "lane",
            "bazaar",
            "carsi",
            "çarşı",
            "pasaj",
            "gecit",
            "geçit",
            "narrow",
            "courtyard",
            "avlu",
        ),
    ),
    (
        "kapali_oda",
        (
            "kapali_oda",
            "oda",
            "room",
            "interior",
            "ic_mekan",
            "iç mekan",
            "cabin",
            "kamara",
            "chamber",
            "cellar",
            "mahzen",
            "basement",
            "tavern",
            "meyhane",
            "study",
            "library",
            "office",
            "ofis",
            "salon",
            "hall",
            "bunker",
            "depo",
            "warehouse",
            "atolye",
            "atölye",
            "lab",
            "corridor",
            "koridor",
            "tunnel",
            "tunel",
            "tünel",
        ),
    ),
)

_ARKETIP_BOUNDS: dict[str, tuple[float, float]] = {
    "acik_deniz": (120.0, 120.0),
    "liman_rihtim": (48.0, 40.0),
    "dar_sokak": (10.0, 36.0),
    "kapali_oda": (10.0, 12.0),
    "genis_arazi": (80.0, 80.0),
}

_SIZE_DISTANCE: tuple[tuple[str, float], ...] = (
    ("EWS", 18.0),
    ("EXTREME WIDE", 18.0),
    ("WS", 12.0),
    ("WIDE", 12.0),
    ("FS", 8.5),
    ("FULL", 8.5),
    ("MLS", 7.0),
    ("MEDIUM LONG", 7.0),
    ("MS", 5.2),
    ("MEDIUM SHOT", 5.2),
    ("MCU", 3.4),
    ("MEDIUM CLOSE", 3.4),
    ("ECU", 1.6),
    ("EXTREME CLOSE", 1.6),
    ("DETAIL", 1.6),
    ("CU", 2.4),
    ("CLOSE", 2.4),
    ("MEDIUM", 5.2),
)

_SIZE_LENS_RATIO: tuple[tuple[str, float], ...] = (
    ("EWS", 0.0),
    ("EXTREME WIDE", 0.0),
    ("WS", 0.15),
    ("WIDE", 0.15),
    ("FS", 0.35),
    ("FULL", 0.35),
    ("MLS", 0.45),
    ("MEDIUM LONG", 0.45),
    ("MS", 0.55),
    ("MEDIUM", 0.55),
    ("MCU", 0.75),
    ("MEDIUM CLOSE", 0.75),
    ("CU", 0.9),
    ("CLOSE", 0.9),
    ("ECU", 1.0),
    ("EXTREME CLOSE", 1.0),
    ("DETAIL", 1.0),
)

_HUMAN_SILHOUETTE_PARTS = (
    "head_sphere",
    "torso_cloak_cone",
    "arm_left",
    "arm_right",
    "leg_left_stride",
    "leg_right_stride",
)

_GECE_ANAHTARLARI = (
    "night",
    "gece",
    "moon",
    "dolunay",
    "ay isigi",
    "ay ışığı",
    "midnight",
    "dark",
    "karanlik",
    "karanlık",
    "torch",
    "lantern",
    "fener",
    "candle",
    "mum",
    "chiaroscuro",
    "storm",
    "firtina",
    "fırtına",
)

_DENIZ_ANAHTARLARI = (
    "sea",
    "ocean",
    "deniz",
    "okyanus",
    "galleon",
    "kalyon",
    "deck",
    "guverte",
    "güverte",
    "ship",
    "gemi",
    "wave",
    "dalga",
    "maritime",
    "storm",
    "firtina",
)


def _guvenli_kimlik(deger: str, alan: str = "kimlik") -> str:
    """Path traversal icermeyen tek segmentli guvenli kimlik dogrulamasi."""
    if not isinstance(deger, str):
        raise ValueError(f"Gecersiz {alan}: {deger!r}")
    temiz = deger.strip()
    if (
        not temiz
        or temiz != deger
        or temiz in (".", "..")
        or ".." in temiz
        or "/" in temiz
        or "\\" in temiz
        or "\x00" in temiz
        or not _SAFE_ID_RE.fullmatch(temiz)
    ):
        raise ValueError(f"Guvenli olmayan {alan}: {deger!r}")
    return temiz


def _guvenli_film_ici_yol(film: Path, rel_yol: str) -> Path | None:
    """Film klasoru icinde kalan gercek dosya yolunu dondurur; disari tasan yollari reddeder."""
    if not rel_yol or not isinstance(rel_yol, str):
        return None
    if "\x00" in rel_yol:
        return None
    try:
        kok = film.resolve()
        hedef = (film / rel_yol).resolve()
        hedef.relative_to(kok)
    except (OSError, ValueError):
        return None
    return hedef if hedef.is_file() else None


def _float_al(val, varsayilan: float = 0.0) -> float:
    try:
        return float(val)
    except (TypeError, ValueError):
        return float(varsayilan)


def blender_bul(app_glob: str = BLENDER_APP_GLOB) -> str | None:
    """Kurulu Blender ikilisini bulur (BLENDER_PATH > PATH > /Applications/Blender*.app)."""
    env_yol = os.environ.get("BLENDER_PATH", "").strip()
    if env_yol and os.path.isfile(env_yol) and os.access(env_yol, os.X_OK):
        return env_yol
    for ad in ("blender", "Blender"):
        yol = shutil.which(ad)
        if yol:
            return yol
    for yol in sorted(glob.glob(app_glob), reverse=True):
        if os.path.isfile(yol) and os.access(yol, os.X_OK):
            return yol
    return None


def set_arketipi_bul(location_id: str, loc_data: dict | str | None = None) -> str:
    """Mekan kimligi ve aciklamasindan 5 studyo arketipinden birini secer (tam kelime eslesmesi)."""
    parcalar = [str(location_id or "")]
    if isinstance(loc_data, dict):
        for k in ("name", "ad", "label", "description", "tarif", "lock_tokens", "notes", "ortam", "mimari"):
            v = loc_data.get(k)
            if v:
                parcalar.append(str(v))
    elif isinstance(loc_data, str):
        parcalar.append(loc_data)
    metin = re.sub(r"[_-]+", " ", " ".join(parcalar).lower())
    for arketip, kelimeler in _ARKETIP_KURALLARI:
        for k in kelimeler:
            kn = re.sub(r"[_-]+", " ", k.lower())
            if re.search(rf"(?<![a-z0-9çğıöşü]){re.escape(kn)}(?![a-z0-9çğıöşü])", metin):
                return arketip
    return "genis_arazi"


def _polyhaven_hdri_bul(film: Path, gece: bool | None = None, ic_mekan: bool | None = None) -> str | None:
    """<film>/01_bible/referans/polyhaven/ altindaki CC0 HDRI'lerden mekan/saate uygun olani secer.

    gece/ic_mekan verilmezse eski davranis (deterministik ilk aday) korunur.
    """
    return _polyhaven.yerel_hdri_bul(film, gece=gece, ic_mekan=ic_mekan)


def _cozunurluk_coz(look_dna: dict) -> tuple[int, int]:
    """look_dna en-boy oranindan temiz previz cozunurlugu cikarir."""
    oran = str(((look_dna.get("dp_lens_kilidi") or {}).get("en_boy_orani")) or "").strip().lower()
    if any(k in oran for k in ("2.39", "2.35", "21:9", "scope")):
        return 1344, 576
    if any(k in oran for k in ("9:16", "vertical", "dikey")):
        return 768, 1344
    return 1344, 768


def _gece_mi(loc_data: dict | str | None, look_dna: dict, shot: dict | None = None) -> bool:
    parcalar: list[str] = []
    if isinstance(loc_data, dict):
        for k in ("description", "tarif", "lock_tokens", "time_of_day", "atmosfer"):
            if loc_data.get(k):
                parcalar.append(str(loc_data[k]))
    elif isinstance(loc_data, str):
        parcalar.append(loc_data)
    isik = look_dna.get("isik_profili") or {}
    for k in ("sicaklik_tanim", "kontrast_duzeyi", "ana_yon"):
        if isik.get(k):
            parcalar.append(str(isik[k]))
    if isinstance(shot, dict):
        for k in ("time_of_day", "lighting", "start_state", "action"):
            if shot.get(k):
                parcalar.append(str(shot[k]))
    metin = " ".join(parcalar).lower()
    return any(k in metin for k in _GECE_ANAHTARLARI)


_STUDYO_ANAHTARLARI = ("aydinlik", "aydınlık", "high-key", "high key", "bright studio")
_STUDYO_ZEMIN_RGBA = [0.44, 0.45, 0.46, 1.0]   # orta acik nötr gri: zemin 3 genis isikla yanip beyaza kirpilmasin
_STUDYO_FON_RGB = [0.86, 0.87, 0.89]
_STUDYO_FON_GUCU = 0.85
_STUDYO_VURGU_W = 60.0                       # plan vurgu isigi yakin kamerada zeminde parlak leke (%5 kirpik) birakiyordu; 60 W iken %0
_STUDYO_ISIK_CARPANI = 0.5                    # olculdu: 1.0 iken kareler %22-40 kirpik beyaz, 0.5 iken %0.2


def aydinlik_studyo_mu(look_dna: dict) -> bool:
    """Look DNA isik profili "aydinlik / high-key studyo" mu? Gece belirtisi varsa HAYIR (gece kazanir)."""
    isik = (look_dna or {}).get("isik_profili") or {}
    metin = " ".join(str(isik.get(k) or "") for k in ("ana_yon", "kontrast_duzeyi", "sicaklik_tanim", "golge_sertligi")).lower()
    if any(k in metin for k in _GECE_ANAHTARLARI):
        return False
    return any(k in metin for k in _STUDYO_ANAHTARLARI)


def _studyo_isiklari() -> list[dict]:
    """Notr, yumusak (genis alan isigi) studyo aydinlatmasi: sert gunes yok, golgeler cok yumusak."""
    return [
        {"name": "StudioKey_Soft", "type": "AREA", "location": [0.0, -7.0, 9.0], "rotation_deg": [40.0, 0.0, 0.0],
         "energy": 1100.0 * _STUDYO_ISIK_CARPANI, "color": [1.0, 0.99, 0.97], "size": 8.0},
        {"name": "StudioFill_Soft", "type": "AREA", "location": [-8.0, -4.0, 6.0], "rotation_deg": [55.0, 0.0, -50.0],
         "energy": 600.0 * _STUDYO_ISIK_CARPANI, "color": [0.98, 0.99, 1.0], "size": 10.0},
        {"name": "StudioTop_Soft", "type": "AREA", "location": [0.0, 0.0, 12.0], "rotation_deg": [0.0, 0.0, 0.0],
         "energy": 500.0 * _STUDYO_ISIK_CARPANI, "color": [1.0, 1.0, 1.0], "size": 12.0},
    ]


def _landmarks_coz(layout) -> list[dict]:
    """spatial_layouts icindeki ogeler/landmarks listesini standartlastirir."""
    sonuc: list[dict] = []
    if not isinstance(layout, dict):
        return sonuc
    ham = (
        layout.get("ogeler")
        or layout.get("elements")
        or layout.get("landmarks")
        or layout.get("anchor_points")
        or layout.get("referans_noktalari")
        or []
    )
    if not isinstance(ham, list):
        return sonuc
    for idx, item in enumerate(ham):
        if isinstance(item, dict):
            oid = str(item.get("id") or item.get("ad") or item.get("name") or f"landmark_{idx + 1}").strip()
            sonuc.append(
                {
                    "id": oid,
                    "label": str(item.get("label") or item.get("ad") or oid),
                    "x": _float_al(item.get("x"), 0.0),
                    "y": _float_al(item.get("y"), 0.0),
                    "z": _float_al(item.get("z"), 0.0),
                    "yon_deg": _float_al(item.get("yon_deg") if "yon_deg" in item else item.get("rot_deg"), 0.0),
                    "tur": str(item.get("tur") or item.get("type") or "landmark"),
                    "scale": [
                        _float_al(item.get("sx"), 2.0),
                        _float_al(item.get("sy"), 2.0),
                        _float_al(item.get("sz"), 3.0),
                    ],
                }
            )
        elif isinstance(item, str) and item.strip():
            aci = (idx / max(1, len(ham))) * 2.0 * math.pi
            sonuc.append(
                {
                    "id": item.strip(),
                    "label": item.strip(),
                    "x": round(math.cos(aci) * 6.0, 2),
                    "y": round(math.sin(aci) * 6.0, 2),
                    "z": 0.0,
                    "yon_deg": 0.0,
                    "tur": "landmark",
                    "scale": [2.0, 2.0, 3.0],
                }
            )
    return sonuc


def _temel_isiklar_kur(arketip: str, gece: bool, look_dna: dict) -> list[dict]:
    """Arketip ve Look DNA isik profiline gore motive temel isiklari uretir."""
    isik_prof = look_dna.get("isik_profili") or {}
    pratikler = isik_prof.get("pratik_kaynaklar") or []
    sicak_pratik = any(
        any(k in str(p).lower() for k in ("lantern", "fener", "torch", "candle", "mum", "fire", "lamp"))
        for p in pratikler
    )

    if gece:
        isiklar = [
            {
                "name": "MasterKey_Moon",
                "type": "SUN",
                "location": [0.0, 0.0, 20.0],
                "rotation_deg": [52.0, 0.0, 38.0],
                "energy": 1.4 if arketip != "kapali_oda" else 0.6,
                "color": [0.62, 0.74, 0.96],
                "size": 2.0,
            },
            {
                "name": "MasterPractical_Warm",
                "type": "POINT",
                "location": [-3.5, 2.5, 2.4] if arketip != "kapali_oda" else [-1.5, 1.0, 1.8],
                "rotation_deg": [0.0, 0.0, 0.0],
                "energy": 420.0 if (sicak_pratik or arketip in ("liman_rihtim", "dar_sokak", "kapali_oda")) else 240.0,
                "color": [1.0, 0.64, 0.28],
                "size": 0.35,
            },
            {
                "name": "MasterRim_Cool",
                "type": "AREA",
                "location": [7.0, 8.0, 5.5],
                "rotation_deg": [65.0, 0.0, 145.0],
                "energy": 180.0,
                "color": [0.55, 0.70, 0.95],
                "size": 4.0,
            },
        ]
    else:
        isiklar = [
            {
                "name": "MasterKey_Sun",
                "type": "SUN",
                "location": [0.0, 0.0, 24.0],
                "rotation_deg": [48.0, 0.0, 35.0],
                "energy": 3.4,
                "color": [1.0, 0.95, 0.88],
                "size": 1.5,
            },
            {
                "name": "MasterFill_Sky",
                "type": "AREA",
                "location": [-8.0, -6.0, 7.0],
                "rotation_deg": [60.0, 0.0, -40.0],
                "energy": 140.0,
                "color": [0.76, 0.86, 1.0],
                "size": 6.0,
            },
        ]
    return isiklar


def master_set_spec_kur(film, location_id: str) -> dict:
    """Katman 1 (Saf Python): Master 3D Set spesifikasyonunu kurar.

    `continuity.json` (`locations[location_id]`, `spatial_layouts[location_id]`, `donem`),
    `look_dna.json` ve `<film>/01_bible/referans/polyhaven/` icindeki CC0 HDRI'yi okur.
    """
    loc_id = _guvenli_kimlik(location_id, "location_id")
    film_p = Path(film)
    cont = _ortak.json_oku(film_p / "continuity.json", {}) or {}
    look_dna = _look_dna.yukle(film_p) or {}

    locations = cont.get("locations") if isinstance(cont.get("locations"), dict) else {}
    loc_data = locations.get(loc_id) if isinstance(locations, dict) else None

    layouts = cont.get("spatial_layouts") if isinstance(cont.get("spatial_layouts"), dict) else {}
    layout = layouts.get(loc_id) if isinstance(layouts, dict) else None

    arketip = set_arketipi_bul(loc_id, loc_data)
    def_en, def_boy = _ARKETIP_BOUNDS[arketip]
    en_m = _float_al((layout or {}).get("en_m") if isinstance(layout, dict) else None, def_en)
    boy_m = _float_al((layout or {}).get("boy_m") if isinstance(layout, dict) else None, def_boy)

    gece = _gece_mi(loc_data, look_dna)
    studyo = (not gece) and aydinlik_studyo_mu(look_dna)
    hdri_path = None if studyo else _polyhaven_hdri_bul(film_p, gece=gece, ic_mekan=(arketip == "kapali_oda"))
    w, h = _cozunurluk_coz(look_dna)

    loc_glb = None
    loc_glb_kaynak = ""
    loc_glb_bolge = ""
    if isinstance(loc_data, dict):
        loc_glb_kaynak = str(loc_data.get("kaynak_nesne") or "").strip()
        loc_glb_bolge = str(loc_data.get("bolge") or "").strip()
        if loc_glb_kaynak:
            objs = cont.get("objects") if isinstance(cont.get("objects"), dict) else {}
            hedef_obj = objs.get(loc_glb_kaynak)
            obj_glb = hedef_obj.get("glb") if isinstance(hedef_obj, dict) else None
            if not obj_glb:
                aday = f"01_bible/referans/nesne/{loc_glb_kaynak}.glb"
                if (film_p / aday).is_file():
                    obj_glb = aday
            if obj_glb:
                glb_p = _guvenli_film_ici_yol(film_p, str(obj_glb))
                if glb_p is not None:
                    loc_glb = str(glb_p)
        if not loc_glb and loc_data.get("glb"):
            glb_p = _guvenli_film_ici_yol(film_p, str(loc_data["glb"]))
            if glb_p is not None:
                loc_glb = str(glb_p)

    blend_rel = f"01_bible/referans/mekan/{loc_id}.blend"
    blend_abs = str((film_p / blend_rel).resolve())

    return {
        "tier": "master_set",
        "location_id": loc_id,
        "arketip": arketip,
        "donem": str(cont.get("donem") or ""),
        "gece": gece,
        "blend_path": blend_abs,
        "blend_rel": blend_rel,
        "hdri_path": hdri_path,
        "location_glb": loc_glb,
        "location_glb_kaynak": loc_glb_kaynak,
        "location_glb_bolge": loc_glb_bolge,
        "bounds": {"en_m": max(4.0, en_m), "boy_m": max(4.0, boy_m)},
        "landmarks": _landmarks_coz(layout),
        "profil": "studyo_aydinlik" if studyo else "standart",
        "zemin_rgba": list(_STUDYO_ZEMIN_RGBA) if studyo else None,
        "lights": _studyo_isiklari() if studyo else _temel_isiklar_kur(arketip, gece, look_dna),
        "world": {
            "hdri_path": hdri_path,
            "bg_color": list(_STUDYO_FON_RGB) if studyo else ([0.015, 0.022, 0.038] if gece else [0.16, 0.22, 0.30]),
            "strength": 1.0 if studyo else (0.45 if (hdri_path and gece) else (0.95 if hdri_path else (0.25 if gece else 0.8))),
        },
        "render": {
            "engine": "BLENDER_EEVEE",
            "view_transform": "Standard",
            "look": "None",
            "fps": 24,
            "width": w,
            "height": h,
        },
    }


def _lens_mm_sec(shot_size: str, look_dna: dict) -> float:
    """look_dna.json `dp_lens_kilidi.odak_araligi_mm` ve shot.size'dan odak uzunlugu (mm) secer."""
    odaklar_ham = ((look_dna.get("dp_lens_kilidi") or {}).get("odak_araligi_mm")) or []
    odaklar = sorted(
        {float(x) for x in odaklar_ham if isinstance(x, (int, float)) and not isinstance(x, bool) and 10 <= x <= 300}
    )
    if not odaklar:
        odaklar = [24.0, 35.0, 50.0, 85.0]
    if len(odaklar) == 1:
        return odaklar[0]

    s = str(shot_size or "").strip().upper()
    oran = 0.5
    for anahtar, r in _SIZE_LENS_RATIO:
        if anahtar in s:
            oran = r
            break
    idx = min(len(odaklar) - 1, max(0, round(oran * (len(odaklar) - 1))))
    return odaklar[idx]


def _kamera_hareket_turu(move: str) -> str:
    m = str(move or "").strip().lower().replace("_", "-")
    if not m or "static" in m or "locked" in m or "sabit" in m or "tripod" in m:
        return "static-shot"
    if "crane-up" in m or "crane up" in m or "jib-up" in m or "jib up" in m or "pedestal-up" in m:
        return "crane-up"
    if "crane-down" in m or "crane down" in m or "jib-down" in m or "jib down" in m or "pedestal-down" in m:
        return "crane-down"
    if "dolly-in" in m or "dolly in" in m:
        return "dolly-in"
    if "dolly-out" in m or "dolly out" in m:
        return "dolly-out"
    if "push-in" in m or "push in" in m or "zoom-in" in m or "zoom in" in m:
        return "push-in"
    if "pull-out" in m or "pull out" in m or "pull-back" in m or "pull back" in m or "zoom-out" in m:
        return "pull-out"
    if "arc-left" in m or "arc left" in m or "orbit-left" in m or "orbit left" in m:
        return "arc-left"
    if "arc-right" in m or "arc right" in m or "orbit-right" in m or "orbit right" in m:
        return "arc-right"
    if "orbit" in m or "arc" in m or "circle" in m:
        return "arc-right"
    if "crane" in m:
        return "crane-up"
    if "dolly" in m or "track" in m:
        return "dolly-in"
    return "static-shot"


def _taban_mesafe(size: str) -> float:
    s = str(size or "").strip().upper()
    for anahtar, dist in _SIZE_DISTANCE:
        if anahtar in s:
            return dist
    return 6.5


def _aci_yukselme_deg(angle: str) -> float:
    a = str(angle or "").strip().lower()
    if any(k in a for k in ("bird", "top", "overhead", "kus bakisi", "kuş bakışı")):
        return 58.0
    if any(k in a for k in ("high", "ust", "üst")):
        return 26.0
    if any(k in a for k in ("worm", "ground")):
        return -18.0
    if any(k in a for k in ("low", "alt")):
        return -10.0
    return 5.0


def _kamera_anim_spec_kur(shot: dict, look_dna: dict, arketip: str, fps: int = 24, frame_end: int = 56,
                          onceki: dict | None = None) -> dict:
    """`shot.size`, `shot.angle`, `shot.move` ve `look_dna` lens kilidinden 1..56 kamera spec'i kurar.

    `onceki` (onceki planin kamera spec'i) verilirse plan onun SON pozundan baslar (lens, mesafe, eksen, yukseklik, hedef);
    planin kendi hareketi (yay, itme, vinc) bu baslangica gore korunur: kesme noktasinda kadraj atlamaz."""
    size = str(shot.get("size") or "MS")
    angle = str(shot.get("angle") or "eye-level")
    move_raw = str(shot.get("move") or "static-shot")
    move_type = _kamera_hareket_turu(move_raw)
    lens_mm = _lens_mm_sec(size, look_dna)

    base_dist = _taban_mesafe(size)
    elev_deg = _aci_yukselme_deg(angle)
    target = [0.0, 0.0, 1.45]

    az_start_deg = -14.0
    z_taban = 0.0
    if onceki:
        lens_mm = float(onceki["lens_mm"])
        elev_deg = float(onceki["elev_deg"])
        target = list(onceki["target"])
        az_start_deg = float(onceki["az_end_deg"])
        base_dist = float(onceki["dist_end"])
        z_taban = float(onceki["z_offset_end"])
    az_end_deg = az_start_deg
    dist_start = base_dist
    dist_end = base_dist
    z_offset_start = z_taban
    z_offset_end = z_taban

    if move_type == "crane-up":
        z_offset_end = z_taban + max(2.2, base_dist * 0.42)
        dist_end = base_dist * 1.12
    elif move_type == "crane-down":
        if onceki:
            z_offset_end = max(0.0, z_taban - max(2.2, base_dist * 0.42))
        else:
            z_offset_start = max(2.2, base_dist * 0.42)
            z_offset_end = 0.0
            dist_start = base_dist * 1.12
    elif move_type in ("dolly-in", "push-in"):
        dist_end = max(1.1, base_dist * 0.65)
    elif move_type in ("dolly-out", "pull-out"):
        dist_end = base_dist * 1.45
    elif move_type == "arc-left":
        az_end_deg = az_start_deg - 36.0
    elif move_type == "arc-right":
        az_end_deg = az_start_deg + 36.0
    # static-shot: start == end

    def _pos(dist: float, az_deg: float, z_off: float) -> list[float]:
        az = math.radians(az_deg)
        el = math.radians(elev_deg)
        x = target[0] + math.sin(az) * math.cos(el) * dist
        y = target[1] - math.cos(az) * math.cos(el) * dist
        z = max(0.35, target[2] + math.sin(el) * dist + z_off)
        return [round(x, 3), round(y, 3), round(z, 3)]

    start_loc = _pos(dist_start, az_start_deg, z_offset_start)
    end_loc = _pos(dist_end, az_end_deg, z_offset_end)

    deniz_metin = " ".join(
        str(shot.get(k) or "") for k in ("location", "action", "start_state", "notes_tr")
    ).lower()
    maritime = arketip in ("acik_deniz", "liman_rihtim") or any(k in deniz_metin for k in _DENIZ_ANAHTARLARI)
    sea_swell = {
        "enabled": bool(maritime),
        "roll_deg": 2.4 if arketip == "acik_deniz" else (1.2 if maritime else 0.0),
        "heave_m": 0.28 if arketip == "acik_deniz" else (0.12 if maritime else 0.0),
        "period_frames": 28,
    }

    return {
        "frame_start": 1,
        "frame_end": int(frame_end),
        "fps": int(fps),
        "size": size,
        "angle": angle,
        "move_raw": move_raw,
        "move_type": move_type,
        "lens_mm": lens_mm,
        "target": target,
        "az_start_deg": az_start_deg,
        "az_end_deg": az_end_deg,
        "dist_start": round(dist_start, 3),
        "dist_end": round(dist_end, 3),
        "z_offset_start": round(z_offset_start, 3),
        "z_offset_end": round(z_offset_end, 3),
        "elev_deg": elev_deg,
        "start_location": start_loc,
        "end_location": end_loc,
        "sea_swell": sea_swell,
    }


_DEVAM_ANAHTARLARI = ("lens_mm", "elev_deg", "target", "az_end_deg", "dist_end", "z_offset_end")


def _devam_pozu_tam(cam) -> bool:
    return isinstance(cam, dict) and all(cam.get(k) is not None for k in _DEVAM_ANAHTARLARI)


def _plan_mekan_kimligi(shot: dict) -> str:
    return str(shot.get("location") or "").strip()


def _plan_arketipi(cont: dict, shot: dict) -> str:
    loc_id = _plan_mekan_kimligi(shot)
    if not loc_id:
        return "genis_arazi"
    locations = cont.get("locations") if isinstance(cont.get("locations"), dict) else {}
    return set_arketipi_bul(_guvenli_kimlik(loc_id, "location_id"), locations.get(loc_id) if isinstance(locations, dict) else None)


def _onceki_kamera_pozu(film_p: Path, cont: dict, shots: list, onceki_shot: dict, look_dna: dict, fps: int) -> tuple[dict, str]:
    """Onceki planin SON kamera pozu. Once o plan icin GERCEKTE kurulmus sahnenin kaydi (`<plan>__scene_job.json`),
    yoksa onceki planin KENDI mekan/fps/sure degerleriyle (bu planinkilerle degil) hesaplanan spec. Dondurur: (spec, kaynak)."""
    kayit = _ortak.json_oku(film_p / "03_previz" / "blender" / f"{onceki_shot.get('id')}__scene_job.json", {}) or {}
    cam = kayit.get("camera") if isinstance(kayit, dict) else None
    if _devam_pozu_tam(cam) and str(kayit.get("location_id") or "") == _plan_mekan_kimligi(onceki_shot):
        return cam, "cizilmis_sahne"
    return _zincirli_kamera_spec(film_p, cont, shots, onceki_shot, look_dna, fps), "hesap"


def _zincirli_kamera_spec(film_p: Path, cont: dict, shots: list, shot: dict, look_dna: dict, fps: int) -> dict:
    """`chain_from` ("Onceki planin devami") varsa plan kamerasini onceki planin SON pozundan baslatir (zincir boyunca).
    Uygulanmayan durumlar (zincir yok sayilir, kamera planin kendi spec'ine duser; sebep `devam_uyari`):
    kaynak plan listede bu plandan ONCE degil (dongu/gecersiz kimlik) ya da kaynak plan FARKLI mekanda (kamera pozu o mekana ait)."""
    ids = [x.get("id") for x in shots if isinstance(x, dict)]
    arketip = _plan_arketipi(cont, shot)
    frame_end = _kare_sayisi(shot, fps)
    kaynak = str(shot.get("chain_from") or "").strip()
    onceki, devam_kaynagi, uyari = None, "", ""
    if kaynak:
        if shot.get("id") not in ids or kaynak not in ids or ids.index(kaynak) >= ids.index(shot.get("id")):
            uyari = f"chain_from={kaynak}: kaynak plan bu plandan once degil ya da yok; kamera devami uygulanmadi."
        else:
            onceki_shot = shots[ids.index(kaynak)]
            if _plan_mekan_kimligi(onceki_shot) != _plan_mekan_kimligi(shot):
                uyari = (f"chain_from={kaynak}: farkli mekan ({_plan_mekan_kimligi(onceki_shot) or '-'} / "
                         f"{_plan_mekan_kimligi(shot) or '-'}); kamera devami uygulanmadi.")
            else:
                onceki, devam_kaynagi = _onceki_kamera_pozu(film_p, cont, shots, onceki_shot, look_dna, fps)
    spec = _kamera_anim_spec_kur(shot, look_dna, arketip, fps=fps, frame_end=frame_end, onceki=onceki)
    if onceki:
        spec["devam_kaynak"] = kaynak
        spec["devam_onceki"] = devam_kaynagi
    if uyari:
        spec["devam_uyari"] = uyari
    return spec


def _karakter_spec_kur(film: Path, cont: dict, shot: dict) -> list[dict]:
    """Plandaki her karakter icin siluet/GLB spesifikasyonu kurar (insanlar asla duz silindir olmaz, §45)."""
    char_ids = shot.get("characters") or []
    if isinstance(char_ids, str):
        char_ids = [char_ids]
    char_map = cont.get("characters") if isinstance(cont.get("characters"), dict) else {}

    sonuc: list[dict] = []
    n = len(char_ids)
    for idx, cid_raw in enumerate(char_ids):
        cid = str(cid_raw or "").strip()
        if not cid:
            continue
        kayit = char_map.get(cid) if isinstance(char_map, dict) else None
        tur = _karakter.karakter_turu(kayit) if kayit is not None else "insan"
        glb_path = None
        if isinstance(kayit, dict) and kayit.get("glb"):
            gp = _guvenli_film_ici_yol(film, str(kayit["glb"]))
            if gp is not None:
                glb_path = str(gp)

        x = round((idx - (n - 1) / 2.0) * 1.6, 3)
        y = 0.0
        z = 0.0

        if tur == "insan":
            sonuc.append(
                {
                    "id": cid,
                    "tur": "insan",
                    "silhouette_type": "human_articulated",
                    "parts": list(_HUMAN_SILHOUETTE_PARTS),
                    "height_m": 1.75,
                    "location": [x, y, z],
                    "glb_path": glb_path,
                }
            )
        else:
            sonuc.append(
                {
                    "id": cid,
                    "tur": tur,
                    "silhouette_type": f"{tur}_blockout",
                    "parts": ["body_hull", "head_sphere", "limbs"],
                    "height_m": 1.2 if tur == "hayvan" else 2.2,
                    "location": [x, y, z],
                    "glb_path": glb_path,
                }
            )
    return sonuc


def _prop_spec_kur(film: Path, cont: dict, shot: dict) -> list[dict]:
    """Plandaki nesnelerin continuity.json (`objects`) GLB yollarini toplar."""
    prop_ids: list[str] = []
    for alan in ("props", "objects"):
        val = shot.get(alan) or []
        if isinstance(val, str):
            val = [val]
        for pid in val:
            s = str(pid or "").strip()
            if s and s not in prop_ids:
                prop_ids.append(s)

    obj_map = cont.get("objects") if isinstance(cont.get("objects"), dict) else {}
    sonuc: list[dict] = []
    # ayni varligin iki kaydi (amat, amat_kalyonu) iki GLB olarak yan yana konmaz (K33/K8)
    for pid in _ortak.tekil_kimlikler(prop_ids):
        kayit = obj_map.get(pid) if isinstance(obj_map, dict) else None
        glb_path = None
        if isinstance(kayit, dict) and kayit.get("glb"):
            gp = _guvenli_film_ici_yol(film, str(kayit["glb"]))
            if gp is not None:
                glb_path = str(gp)
        boy = _gercek_boy.boy_coz(kayit) or {}
        boy_m = float(boy.get("gercek_boy_m") or _VARSAYILAN_PROP_BOY_M)
        sonuc.append({
            "id": pid,
            "glb_path": glb_path,
            "gercek_boy_m": boy_m,
            "boy_kaynagi": boy.get("boy_kaynagi") or "varsayilan",
            "su_cekimi_m": _gercek_boy.su_cekimi_m(kayit, boy_m),
        })
    return _proplari_diz(sonuc)


_VARSAYILAN_PROP_BOY_M = 1.0
_PROP_ARALIK_M = 1.0
_PROP_DERINLIK_Y = 2.5
_REFERANS_OZNE_M = 2.0  # kamera mesafe tablosu (_SIZE_DISTANCE) bu boyda bir ozneye gore ayarli
_KAHRAMAN_HEDEF_ORANI = 0.25  # buyuk nesnede kamera hedefi boyun dortte biri (gemide guverte), direk tepesi degil


def _proplari_diz(proplar: list[dict]) -> list[dict]:
    """Proplari x ekseninde boylarina gore cakismadan, ortalanmis dizer."""
    genislik = [p["gercek_boy_m"] for p in proplar]
    toplam = sum(genislik) + _PROP_ARALIK_M * max(0, len(proplar) - 1)
    x, sonuc = -toplam / 2.0, []
    for p, g in zip(proplar, genislik):
        sonuc.append({**p, "location": [round(x + g / 2.0, 3), _PROP_DERINLIK_Y, 0.0]})
        x += g + _PROP_ARALIK_M
    return sonuc


# Plan olcegine gore kahraman nesnenin yatay gorus alanindaki payi (genis planda yarisi, yakinda bir parcasi).
_KADRAJ_PAYI = (("EXTREME WIDE", 0.25), ("EWS", 0.25), ("WIDE", 0.5), ("WS", 0.5), ("FULL", 0.8), ("FS", 0.8),
                ("MEDIUM CLOSE", 1.8), ("MCU", 1.8), ("MEDIUM", 1.2), ("MS", 1.2), ("CLOSE", 2.8), ("CU", 2.8))
_SENSOR_YARI_GENISLIK_MM = 18.0  # 36 mm tam kare


def kahraman_mesafesi(size: str, lens_mm: float, boy_m: float) -> float:
    """Kahraman nesneyi plan olcegine uygun kaplayacak kamera mesafesi (m): lens gorus acisindan hesaplanir."""
    s = str(size or "").upper()
    pay = next((p for k, p in _KADRAJ_PAYI if k in s), 1.0)
    yatay_gorus = boy_m / pay
    return yatay_gorus / (2.0 * (_SENSOR_YARI_GENISLIK_MM / float(lens_mm)))


def sahne_olcek_carpani(props: list[dict], characters: list[dict], cam: dict | None = None) -> float:
    """Insansiz planda kahraman nesne insan olceginden buyukse kamera kadraja gore uzaklasir (K33: 50 m kalyon)."""
    if characters or not props or not cam:
        return 1.0
    boy = max(p["gercek_boy_m"] for p in props)
    if boy <= _REFERANS_OZNE_M:
        return 1.0
    hedef = kahraman_mesafesi(cam.get("size"), float(cam.get("lens_mm") or 35.0), boy)
    return max(1.0, hedef / max(0.1, float(cam.get("dist_start") or 1.0)))


def glb_yerlesim_hesapla(bb_min, bb_max, boy_m: float, konum, su_cekimi_m: float = 0.0):
    """(olcek, oteleme): GLB'nin en uzun boyutu `boy_m` olur, taban merkezi `konum`a, alt yuzu su_cekimi kadar asagi.
    bbox orijine gore (olceklenmemis) dunya koordinatidir; olcek orijin etrafinda uygulanir."""
    uzunluk = max(float(b) - float(a) for a, b in zip(bb_min, bb_max))
    if uzunluk <= 0 or boy_m <= 0:
        return 1.0, (0.0, 0.0, 0.0)
    s = float(boy_m) / uzunluk
    oteleme = (float(konum[0]) - (bb_min[0] + bb_max[0]) / 2.0 * s,
               float(konum[1]) - (bb_min[1] + bb_max[1]) / 2.0 * s,
               float(konum[2]) - float(su_cekimi_m) - bb_min[2] * s)
    return s, tuple(round(v, 6) for v in oteleme)


def _kamera_olcekle(cam: dict, carpan: float, kahraman: dict | None = None) -> dict:
    """Kamera mesafelerini carpanla buyutur; hedefi kahraman nesnenin x'ine ve guverte yuksekligine koyar."""
    if carpan <= 1.0 or not kahraman:
        return cam
    alanlar = ("dist_start", "dist_end", "z_offset_start", "z_offset_end")
    hedef_z = max(float(cam["target"][2]),
                  kahraman["gercek_boy_m"] * _KAHRAMAN_HEDEF_ORANI - float(kahraman.get("su_cekimi_m") or 0.0))
    hedef = [float(kahraman["location"][0]), float(cam["target"][1]), hedef_z]
    return {**cam, **{k: round(float(cam[k]) * carpan, 3) for k in alanlar}, "target": [round(v, 3) for v in hedef],
            "olcek_carpani": round(carpan, 3)}


def _kare_sayisi(shot: dict, fps: int = 24) -> int:
    """Plan suresinden (duration_s * fps) bitis karesi; sure yoksa/gecersizse eski 56 varsayilani."""
    try:
        sure = float(shot.get("duration_s"))
    except (TypeError, ValueError):
        return 56
    if not (sure > 0):
        return 56
    return max(2, round(sure * int(fps or 24)))


def _alternatif_master_bul(film_p: Path, loc_id: str, loc_data) -> str | None:
    """Kanonik master yolu yoksa el yapimi/amat-v2 tarzi set .blend dosyasini bulur (film'e gore goreli yol).

    Sira: (1) continuity mekan kaydinda `master_blend`; (2) 03_previz/blender/*_set_*.blend icinde
    dosya adi mekan kimliginin (>=4 harfli) bir parcasini iceren ilk dosya (alfabetik, deterministik)."""
    kok = film_p.resolve()
    acik = str((loc_data or {}).get("master_blend") or "").strip() if isinstance(loc_data, dict) else ""
    if acik:
        aday = (kok / acik).resolve()
        if aday.is_file() and aday.is_relative_to(kok):
            return aday.relative_to(kok).as_posix()
    parcalar = [t for t in loc_id.lower().split("_") if len(t) >= 4]
    klasor = kok / "03_previz" / "blender"
    if parcalar and klasor.is_dir():
        for f in sorted(klasor.glob("*_set_*.blend")):
            if any(t in f.stem.lower() for t in parcalar):
                return f.relative_to(kok).as_posix()
    return None


def plan_sahnesi_spec_kur(film, shot_id: str) -> dict:
    """Katman 2 (Saf Python): Plan bazli 3D Blender sahne spesifikasyonunu kurar.

    `shotlist.json`, `continuity.json`, `look_dna.json` okur ve varsa
    `<film>/01_bible/referans/mekan/<location_id>.blend` Master Set dosyasini miras alir.
    """
    sid = _guvenli_kimlik(shot_id, "shot_id")
    film_p = Path(film)
    sl = _ortak.json_oku(film_p / "03_previz" / "shotlist.json", {"shots": []}) or {"shots": []}
    shot = next((s for s in (sl.get("shots") or []) if isinstance(s, dict) and s.get("id") == sid), None)
    if shot is None:
        raise ValueError(f"Plan bulunamadi: {sid}")

    cont = _ortak.json_oku(film_p / "continuity.json", {}) or {}
    look_dna = _look_dna.yukle(film_p) or {}

    raw_loc = str(shot.get("location") or "").strip()
    loc_id = _guvenli_kimlik(raw_loc, "location_id") if raw_loc else ""

    locations = cont.get("locations") if isinstance(cont.get("locations"), dict) else {}
    loc_data = locations.get(loc_id) if (loc_id and isinstance(locations, dict)) else None
    arketip = set_arketipi_bul(loc_id, loc_data) if loc_id else "genis_arazi"

    master_rel = f"01_bible/referans/mekan/{loc_id}.blend" if loc_id else None
    master_expected = str((film_p / master_rel).resolve()) if master_rel else None
    master_mevcut = bool(master_expected and Path(master_expected).is_file())
    if loc_id and not master_mevcut:
        alt_rel = _alternatif_master_bul(film_p, loc_id, loc_data)
        if alt_rel:
            master_rel = alt_rel
            master_expected = str((film_p / alt_rel).resolve())
            master_mevcut = True

    fps = int(sl.get("fps") or 24)
    w, h = _cozunurluk_coz(look_dna)
    gece = _gece_mi(loc_data, look_dna, shot=shot)
    studyo = (not gece) and aydinlik_studyo_mu(look_dna)
    hdri_path = None if studyo else _polyhaven_hdri_bul(film_p, gece=gece, ic_mekan=(arketip == "kapali_oda"))

    blend_rel = f"03_previz/blender/{sid}.blend"
    blend_abs = str((film_p / blend_rel).resolve())
    frame_end = _kare_sayisi(shot, fps)
    karakterler = _karakter_spec_kur(film_p, cont, shot)
    proplar = _prop_spec_kur(film_p, cont, shot)
    kamera = _zincirli_kamera_spec(film_p, cont, sl.get("shots") or [], shot, look_dna, fps)
    if "devam_kaynak" not in kamera:  # zincirli plan onceki planin (zaten olcekli) pozundan baslar
        kahraman = max(proplar, key=lambda p: p["gercek_boy_m"]) if proplar else None
        kamera = _kamera_olcekle(kamera, sahne_olcek_carpani(proplar, karakterler, kamera), kahraman)

    return {
        "tier": "plan_sahnesi",
        "shot_id": sid,
        "location_id": loc_id,
        "arketip": arketip,
        "donem": str(cont.get("donem") or ""),
        "gece": gece,
        "master_miras": master_mevcut,
        "master_blend_path": master_expected if master_mevcut else None,
        "master_blend_rel": master_rel if master_mevcut else None,
        "master_blend_expected": master_expected,
        "blend_path": blend_abs,
        "blend_rel": blend_rel,
        "hdri_path": hdri_path,
        "profil": "studyo_aydinlik" if studyo else "standart",
        "zemin_rgba": list(_STUDYO_ZEMIN_RGBA) if studyo else None,
        "world": ({"hdri_path": None, "bg_color": list(_STUDYO_FON_RGB), "strength": _STUDYO_FON_GUCU} if studyo else
                  {"hdri_path": hdri_path, "bg_color": [0.02, 0.025, 0.04] if gece else [0.16, 0.22, 0.30], "strength": 0.45}),
        "camera": kamera,
        "characters": karakterler,
        "props": proplar,
        "shot_lights": [
            {
                "name": f"ShotAccent_{sid}",
                "type": "AREA",
                "location": [2.2, -2.8, 2.4],
                "rotation_deg": [68.0, 0.0, 32.0],
                "energy": 95.0 if gece else (_STUDYO_VURGU_W if studyo else 160.0),
                "color": [1.0, 0.72, 0.42] if gece else ([1.0, 0.99, 0.97] if studyo else [1.0, 0.96, 0.90]),
                "size": 1.6 if not studyo else 4.0,
            }
        ],
        "render": {
            "engine": "BLENDER_EEVEE",
            "view_transform": "Standard",
            "look": "None",
            "fps": fps,
            "frame_start": 1,
            "frame_end": frame_end,
            "width": w,
            "height": h,
        },
    }


def _headless_calistir(cmd: list[str], spec: dict, blender_bin: str | None, calistir=None) -> None:
    if calistir is not None:
        rc, out, err = calistir(cmd, spec)
    else:
        if not blender_bin:
            raise RuntimeError("Blender bulunamadi (/Applications/Blender*.app veya BLENDER_PATH).")
        p = _ortak.sinirli_calistir(cmd, BLENDER_ZAMAN_ASIMI_S, "Blender sahne kurulumu")
        rc, out, err = p.returncode, p.stdout, p.stderr
    if rc != 0:
        raise RuntimeError(f"Blender sahne kurulumu basarisiz (cikis {rc}): {(err or out)[-600:]}")


def master_set_kur(film, location_id: str, blender: str | None = None, calistir=None) -> dict:
    """Katman 1: Headless Blender ile Master Set `.blend` dosyasini kurar ve kaydeder."""
    film_p = Path(film)
    spec = master_set_spec_kur(film_p, location_id)
    blend_yol = Path(spec["blend_path"])
    blend_yol.parent.mkdir(parents=True, exist_ok=True)

    job_yol = blend_yol.parent / f"{spec['location_id']}__master_job.json"
    _ortak.json_yaz(job_yol, spec)

    blender_bin = blender or blender_bul()
    cmd = [
        blender_bin or "Blender",
        "--background",
        "--factory-startup",
        "--python-exit-code",
        "1",
        "--python",
        str(Path(__file__).resolve()),
        "--",
        str(job_yol),
    ]
    _headless_calistir(cmd, spec, blender_bin, calistir=calistir)

    return {
        "ok": True,
        "tier": "master_set",
        "location_id": spec["location_id"],
        "arketip": spec["arketip"],
        "blend_path": spec["blend_rel"],
        "blend_abs": spec["blend_path"],
        "hdri_path": spec["hdri_path"],
        "landmark_sayisi": len(spec["landmarks"]),
        "isik_sayisi": len(spec["lights"]),
        "job_path": job_yol.relative_to(film_p.resolve()).as_posix(),
    }


def plan_sahnesi_kur(
    film,
    shot_id: str,
    master_olustur: bool = True,
    blender: str | None = None,
    calistir=None,
    uzerine_yaz: bool = False,
) -> dict:
    """Katman 2: Master Set'i miras alarak plan bazli `.blend` sahnesini kurar ve kaydeder.

    Hedef `.blend` zaten varsa (el yapimi olabilir) `uzerine_yaz=True` olmadikca dokunulmaz ve Blender calistirilmaz."""
    film_p = Path(film)
    spec = plan_sahnesi_spec_kur(film_p, shot_id)

    if Path(spec["blend_path"]).is_file() and not uzerine_yaz:
        return {
            "ok": True,
            "tier": "plan_sahnesi",
            "atlandi": True,
            "neden": "mevcut_blend",
            "mesaj": f"{spec['blend_rel']} zaten var; ezmek icin --uzerine-yaz kullanin.",
            "shot_id": spec["shot_id"],
            "location_id": spec["location_id"],
            "arketip": spec["arketip"],
            "master_miras": spec["master_miras"],
            "master_olusturuldu": False,
            "master_blend_path": spec["master_blend_rel"],
            "blend_path": spec["blend_rel"],
        }

    master_sonuc = None
    if master_olustur and spec["location_id"] and not spec["master_miras"]:
        master_sonuc = master_set_kur(film_p, spec["location_id"], blender=blender, calistir=calistir)
        spec["master_blend_path"] = spec["master_blend_expected"]
        spec["master_blend_rel"] = f"01_bible/referans/mekan/{spec['location_id']}.blend"
        spec["master_miras"] = True

    blend_yol = Path(spec["blend_path"])
    blend_yol.parent.mkdir(parents=True, exist_ok=True)
    job_yol = blend_yol.parent / f"{spec['shot_id']}__scene_job.json"

    blender_bin = blender or blender_bul()
    cmd = [
        blender_bin or "Blender",
        "--background",
        "--factory-startup",
        "--python-exit-code",
        "1",
        "--python",
        str(Path(__file__).resolve()),
        "--",
        str(job_yol),
    ]
    with tempfile.TemporaryDirectory(dir=blend_yol.parent) as gecici:
        gecici_job = Path(gecici) / "job.json"
        # Keep the output in the same directory so Blender's relative links survive the rename.
        aday = blend_yol.with_name(f".{blend_yol.stem}-{Path(gecici).name}.blend")
        is_spec = {**spec, "blend_path": str(aday)} if blend_yol.exists() else spec
        _ortak.json_yaz(gecici_job, is_spec)
        cmd[-1] = str(gecici_job)
        try:
            _headless_calistir(cmd, is_spec, blender_bin, calistir=calistir)
            if is_spec is not spec:
                shutil.copy2(blend_yol, blend_yol.with_suffix(".blend.bak"))
                aday.replace(blend_yol)
            _ortak.json_yaz(job_yol, spec)
        finally:
            aday.unlink(missing_ok=True)

    return {
        "ok": True,
        "tier": "plan_sahnesi",
        "shot_id": spec["shot_id"],
        "location_id": spec["location_id"],
        "arketip": spec["arketip"],
        "master_miras": spec["master_miras"],
        "master_olusturuldu": master_sonuc is not None,
        "master_blend_path": spec["master_blend_rel"],
        "blend_path": spec["blend_rel"],
        "blend_abs": spec["blend_path"],
        "kamera": spec["camera"],
        "karakter_sayisi": len(spec["characters"]),
        "prop_sayisi": len(spec["props"]),
        "job_path": job_yol.relative_to(film_p.resolve()).as_posix(),
    }


# ------------------------------------------------------------------ Headless Blender (bpy)


def _bpy_eevee_motoru(scene) -> str:
    """Blender 4.x'te BLENDER_EEVEE_NEXT, 3.x ve 5.x'te BLENDER_EEVEE dinamik secilir."""
    try:
        secenekler = {it.identifier for it in scene.render.bl_rna.properties["engine"].enum_items}
        if "BLENDER_EEVEE" in secenekler:
            return "BLENDER_EEVEE"
        if "BLENDER_EEVEE_NEXT" in secenekler:
            return "BLENDER_EEVEE_NEXT"
    except (AttributeError, KeyError, TypeError):
        pass
    return "BLENDER_EEVEE"


def _bpy_render_ayarla(scene, render_cfg: dict) -> None:
    scene.render.engine = _bpy_eevee_motoru(scene)
    scene.render.resolution_x = int(render_cfg.get("width") or 1344)
    scene.render.resolution_y = int(render_cfg.get("height") or 576)
    scene.render.resolution_percentage = 100
    scene.render.fps = int(render_cfg.get("fps") or 24)
    if "frame_start" in render_cfg:
        scene.frame_start = int(render_cfg["frame_start"])
    if "frame_end" in render_cfg:
        scene.frame_end = int(render_cfg["frame_end"])
    scene.view_settings.view_transform = str(render_cfg.get("view_transform") or "Standard")
    scene.view_settings.look = str(render_cfg.get("look") or "None")


def _bpy_malzeme(ad: str, rgba: tuple[float, float, float, float], roughness: float = 0.7, metallic: float = 0.0):
    import bpy  # type: ignore[import-not-found]

    mat = bpy.data.materials.get(ad) or bpy.data.materials.new(ad)
    try:
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf is not None:
            bsdf.inputs["Base Color"].default_value = rgba
            bsdf.inputs["Roughness"].default_value = roughness
            bsdf.inputs["Metallic"].default_value = metallic
    except (AttributeError, KeyError):
        mat.diffuse_color = rgba
    return mat


def _bpy_malzeme_ata(obj, mat) -> None:
    if obj.data.materials:
        obj.data.materials[0] = mat
    else:
        obj.data.materials.append(mat)


def _bpy_dunya_kur(scene, world_cfg: dict) -> None:
    import bpy  # type: ignore[import-not-found]

    dunya = bpy.data.worlds.new("StudioWorld")
    scene.world = dunya
    bg_col = world_cfg.get("bg_color") or [0.02, 0.025, 0.04]
    strength = _float_al(world_cfg.get("strength"), 0.5)
    hdri_path = world_cfg.get("hdri_path")

    try:
        dunya.use_nodes = True
        nt = dunya.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputWorld")
        bg = nt.nodes.new("ShaderNodeBackground")
        bg.inputs["Strength"].default_value = strength
        nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

        if hdri_path and Path(hdri_path).is_file():
            env = nt.nodes.new("ShaderNodeTexEnvironment")
            env.image = bpy.data.images.load(str(hdri_path), check_existing=True)
            nt.links.new(env.outputs["Color"], bg.inputs["Color"])
        else:
            bg.inputs["Color"].default_value = (bg_col[0], bg_col[1], bg_col[2], 1.0)
    except Exception as exc:  # noqa: BLE001
        print(f"UYARI: dunya dugumu kurulamadi ({exc})")
        dunya.color = (bg_col[0], bg_col[1], bg_col[2])


def _bpy_isik_ekle(scene, isik_cfg: dict) -> None:
    import bpy  # type: ignore[import-not-found]

    ltype = str(isik_cfg.get("type") or "AREA").upper()
    if ltype not in ("POINT", "SUN", "SPOT", "AREA"):
        ltype = "AREA"
    ldata = bpy.data.lights.new(str(isik_cfg.get("name") or "StudioLight"), type=ltype)
    ldata.energy = _float_al(isik_cfg.get("energy"), 100.0)
    col = isik_cfg.get("color") or [1.0, 1.0, 1.0]
    ldata.color = (float(col[0]), float(col[1]), float(col[2]))
    if ltype == "AREA" and hasattr(ldata, "size"):
        ldata.size = _float_al(isik_cfg.get("size"), 2.0)
    elif ltype == "POINT" and hasattr(ldata, "shadow_soft_size"):
        ldata.shadow_soft_size = _float_al(isik_cfg.get("size"), 0.25)

    lob = bpy.data.objects.new(ldata.name, ldata)
    loc = isik_cfg.get("location") or [0.0, 0.0, 5.0]
    rot = isik_cfg.get("rotation_deg") or [0.0, 0.0, 0.0]
    lob.location = (float(loc[0]), float(loc[1]), float(loc[2]))
    lob.rotation_euler = (math.radians(float(rot[0])), math.radians(float(rot[1])), math.radians(float(rot[2])))
    scene.collection.objects.link(lob)


def _bpy_arketip_geometrisi_kur(arketip: str, en_m: float, boy_m: float, zemin_rgba=None) -> None:
    import bpy  # type: ignore[import-not-found]

    mat_su = _bpy_malzeme("Set_Water", (0.015, 0.035, 0.055, 1.0), roughness=0.14, metallic=0.1)
    mat_tas = _bpy_malzeme("Set_Stone", (0.14, 0.14, 0.15, 1.0), roughness=0.85)
    mat_ahsap = _bpy_malzeme("Set_Wood", (0.12, 0.08, 0.05, 1.0), roughness=0.78)
    mat_toprak = _bpy_malzeme("Set_Terrain", tuple(zemin_rgba) if zemin_rgba else (0.11, 0.12, 0.09, 1.0), roughness=0.92)

    if arketip == "acik_deniz":
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=24, y_subdivisions=24, size=max(en_m, boy_m), location=(0, 0, 0))
        deniz = bpy.context.active_object
        deniz.name = "Set_OpenSea"
        for v in deniz.data.vertices:
            v.co.z = 0.22 * math.sin(v.co.x * 0.22) * math.cos(v.co.y * 0.18)
        deniz.data.update()
        _bpy_malzeme_ata(deniz, mat_su)
    elif arketip == "liman_rihtim":
        bpy.ops.mesh.primitive_plane_add(size=max(en_m, boy_m) * 2.0, location=(0.0, -boy_m * 0.35, -0.4))
        su = bpy.context.active_object
        su.name = "Set_HarborWater"
        _bpy_malzeme_ata(su, mat_su)

        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0.0, boy_m * 0.2, 0.0))
        rihtim = bpy.context.active_object
        rihtim.name = "Set_QuayWall"
        rihtim.scale = (en_m * 0.9, boy_m * 0.45, 1.4)
        _bpy_malzeme_ata(rihtim, mat_tas)

        for idx, bx in enumerate((-en_m * 0.25, 0.0, en_m * 0.25)):
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(bx, 0.2, 1.05))
            bollard = bpy.context.active_object
            bollard.name = f"Set_Bollard_{idx + 1}"
            bollard.scale = (0.45, 0.45, 0.7)
            _bpy_malzeme_ata(bollard, mat_ahsap)
    elif arketip == "dar_sokak":
        bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0.0, 0.0, 0.0))
        zemin = bpy.context.active_object
        zemin.name = "Set_CobblestoneStreet"
        zemin.scale = (en_m, boy_m, 1.0)
        _bpy_malzeme_ata(zemin, mat_tas)

        for taraf, sign in (("Left", -1.0), ("Right", 1.0)):
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sign * (en_m * 0.5 + 1.5), 0.0, 4.5))
            duvar = bpy.context.active_object
            duvar.name = f"Set_AlleyFacade_{taraf}"
            duvar.scale = (3.0, boy_m, 9.0)
            _bpy_malzeme_ata(duvar, mat_tas)
    elif arketip == "kapali_oda":
        bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0.0, 0.0, 0.0))
        zemin = bpy.context.active_object
        zemin.name = "Set_RoomFloor"
        zemin.scale = (en_m, boy_m, 1.0)
        _bpy_malzeme_ata(zemin, mat_ahsap)

        duvarlar = (
            ("Back", (0.0, boy_m * 0.5, 2.0), (en_m, 0.3, 4.0)),
            ("Left", (-en_m * 0.5, 0.0, 2.0), (0.3, boy_m, 4.0)),
            ("Right", (en_m * 0.5, 0.0, 2.0), (0.3, boy_m, 4.0)),
            ("Ceiling", (0.0, 0.0, 4.0), (en_m, boy_m, 0.25)),
        )
        for ad, loc, scl in duvarlar:
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
            d = bpy.context.active_object
            d.name = f"Set_RoomWall_{ad}"
            d.scale = scl
            _bpy_malzeme_ata(d, mat_tas)
    else:
        bpy.ops.mesh.primitive_grid_add(x_subdivisions=16, y_subdivisions=16, size=max(en_m, boy_m), location=(0, 0, 0))
        arazi = bpy.context.active_object
        arazi.name = "Set_Terrain"
        for v in arazi.data.vertices:
            r = math.hypot(v.co.x, v.co.y)
            if r > 10.0:
                v.co.z = 0.6 * math.sin(v.co.x * 0.08) * math.cos(v.co.y * 0.08) + (r - 10.0) * 0.04
        arazi.data.update()
        _bpy_malzeme_ata(arazi, mat_toprak)


def _bpy_master_set_kur(job: dict) -> None:
    import bpy  # type: ignore[import-not-found]

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene

    bounds = job.get("bounds") or {}
    en_m = _float_al(bounds.get("en_m"), 24.0)
    boy_m = _float_al(bounds.get("boy_m"), 24.0)

    _bpy_arketip_geometrisi_kur(str(job.get("arketip") or "genis_arazi"), en_m, boy_m, job.get("zemin_rgba"))

    # Mekan GLB (veya bagli kaynak_nesne GLB) varsa ice aktar, kaynak_nesne ise gercek set olcegine ve bolge kotuna oturt
    loc_glb = job.get("location_glb")
    if loc_glb and Path(loc_glb).is_file():
        onceki = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=str(loc_glb))
        yeni = [o for o in bpy.data.objects if o not in onceki]
        if job.get("location_glb_kaynak") and yeni:
            from mathutils import Vector  # type: ignore[import-not-found]
            bpy.context.view_layer.update()
            pts = [o.matrix_world @ Vector(c) for o in yeni if o.type == "MESH" for c in o.bound_box]
            if pts:
                xs, ys, zs = [p.x for p in pts], [p.y for p in pts], [p.z for p in pts]
                max_dim = max(max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs), 1e-4)
                bolge = str(job.get("location_glb_bolge") or "").strip()
                hedef_boy = 32.0 if bolge in ("guverte", "alt_guverte", "dis") else max(en_m, boy_m) * 0.75
                olcek = (hedef_boy / max_dim) if max_dim < 6.0 else 1.0
                kokler = [o for o in yeni if o.parent is None or o.parent not in yeni]
                for o in kokler:
                    o.scale = (o.scale.x * olcek, o.scale.y * olcek, o.scale.z * olcek)
                bpy.context.view_layer.update()
                pts2 = [o.matrix_world @ Vector(c) for o in yeni if o.type == "MESH" for c in o.bound_box]
                xs2, ys2, zs2 = [p.x for p in pts2], [p.y for p in pts2], [p.z for p in pts2]
                cx, cy = 0.5 * (min(xs2) + max(xs2)), 0.5 * (min(ys2) + max(ys2))
                zmin, h_z = min(zs2), max(zs2) - min(zs2)
                if bolge == "guverte":
                    z_ref = zmin + 0.32 * h_z
                elif bolge == "alt_guverte":
                    z_ref = zmin + 0.18 * h_z
                else:
                    z_ref = zmin
                for o in kokler:
                    o.location.x -= cx
                    o.location.y -= cy
                    o.location.z -= z_ref

    # Landmarks (spatial_layouts)
    mat_lm = _bpy_malzeme("Set_Landmark", (0.20, 0.19, 0.18, 1.0), roughness=0.82)
    for lm in job.get("landmarks") or []:
        scl = lm.get("scale") or [2.0, 2.0, 3.0]
        sx, sy, sz = float(scl[0]), float(scl[1]), float(scl[2])
        bpy.ops.mesh.primitive_cube_add(
            size=1.0,
            location=(_float_al(lm.get("x")), _float_al(lm.get("y")), _float_al(lm.get("z")) + sz * 0.5),
        )
        ob = bpy.context.active_object
        ob.name = f"Landmark_{lm.get('id', 'ref')}"
        ob.scale = (sx, sy, sz)
        ob.rotation_euler = (0.0, 0.0, math.radians(_float_al(lm.get("yon_deg"))))
        _bpy_malzeme_ata(ob, mat_lm)

    _bpy_dunya_kur(scene, job.get("world") or {})
    for isik in job.get("lights") or []:
        _bpy_isik_ekle(scene, isik)

    _bpy_render_ayarla(scene, job.get("render") or {})

    blend_yol = Path(job["blend_path"])
    blend_yol.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_yol))


def _bpy_insan_silueti_ekle(scene, char_cfg: dict) -> None:
    """Taninabilir insan silueti: bas kuresi + govde/pelerin konisi + 2 kol + adim atan 2 bacak (duz silindir yasak)."""
    import bpy  # type: ignore[import-not-found]

    cid = str(char_cfg.get("id") or "char")
    loc = char_cfg.get("location") or [0.0, 0.0, 0.0]
    bx, by, bz = float(loc[0]), float(loc[1]), float(loc[2])

    glb_path = char_cfg.get("glb_path")
    if glb_path and Path(glb_path).is_file():
        onceki = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=str(glb_path))
        for ob in bpy.data.objects:
            if ob not in onceki and ob.parent is None:
                ob.location = (bx, by, bz)
        return

    mat_cloak = _bpy_malzeme(f"Char_{cid}_Cloak", (0.16, 0.14, 0.13, 1.0), roughness=0.82)
    mat_skin = _bpy_malzeme(f"Char_{cid}_Head", (0.45, 0.35, 0.28, 1.0), roughness=0.65)

    root = bpy.data.objects.new(f"Char_{cid}", None)
    root.location = (bx, by, bz)
    scene.collection.objects.link(root)

    # 1. Bas kuresi (head_sphere)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=12, radius=0.13, location=(bx, by, bz + 1.62))
    head = bpy.context.active_object
    head.name = f"Char_{cid}_head_sphere"
    _bpy_malzeme_ata(head, mat_skin)
    head.parent = root
    head.matrix_parent_inverse = root.matrix_world.inverted()

    # 2. Govde / pelerin konisi (torso_cloak_cone)
    bpy.ops.mesh.primitive_cone_add(
        vertices=16, radius1=0.34, radius2=0.20, depth=0.86, location=(bx, by, bz + 1.05)
    )
    torso = bpy.context.active_object
    torso.name = f"Char_{cid}_torso_cloak_cone"
    _bpy_malzeme_ata(torso, mat_cloak)
    torso.parent = root
    torso.matrix_parent_inverse = root.matrix_world.inverted()

    # 3. Iki kol (arm_left, arm_right)
    for ad, sign, pitch in (("arm_left", -1.0, 12.0), ("arm_right", 1.0, -10.0)):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(bx + sign * 0.29, by, bz + 1.12))
        arm = bpy.context.active_object
        arm.name = f"Char_{cid}_{ad}"
        arm.scale = (0.10, 0.11, 0.62)
        arm.rotation_euler = (math.radians(pitch), math.radians(sign * -10.0), 0.0)
        _bpy_malzeme_ata(arm, mat_cloak)
        arm.parent = root
        arm.matrix_parent_inverse = root.matrix_world.inverted()

    # 4. Adim atan iki bacak (leg_left_stride, leg_right_stride)
    for ad, sign, stride_y, stride_deg in (
        ("leg_left_stride", -1.0, 0.14, 14.0),
        ("leg_right_stride", 1.0, -0.14, -14.0),
    ):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(bx + sign * 0.12, by + stride_y, bz + 0.38))
        leg = bpy.context.active_object
        leg.name = f"Char_{cid}_{ad}"
        leg.scale = (0.12, 0.14, 0.76)
        leg.rotation_euler = (math.radians(stride_deg), 0.0, 0.0)
        _bpy_malzeme_ata(leg, mat_cloak)
        leg.parent = root
        leg.matrix_parent_inverse = root.matrix_world.inverted()


def _bpy_kamera_anim_kur(scene, cam_cfg: dict, shot_id: str) -> None:
    import bpy  # type: ignore[import-not-found]
    from mathutils import Euler, Vector  # type: ignore[import-not-found]

    cam_data = bpy.data.cameras.new(f"ShotCam_{shot_id}")
    cam_data.lens = _float_al(cam_cfg.get("lens_mm"), 35.0)
    cam_obj = bpy.data.objects.new(f"ShotCam_{shot_id}", cam_data)
    scene.collection.objects.link(cam_obj)
    scene.camera = cam_obj

    f0 = int(cam_cfg.get("frame_start") or 1)
    f1 = int(cam_cfg.get("frame_end") or 56)
    target = Vector(cam_cfg.get("target") or [0.0, 0.0, 1.45])

    az0 = _float_al(cam_cfg.get("az_start_deg"), -14.0)
    az1 = _float_al(cam_cfg.get("az_end_deg"), -14.0)
    d0 = _float_al(cam_cfg.get("dist_start"), 6.0)
    d1 = _float_al(cam_cfg.get("dist_end"), 6.0)
    z0 = _float_al(cam_cfg.get("z_offset_start"), 0.0)
    z1 = _float_al(cam_cfg.get("z_offset_end"), 0.0)
    elev = math.radians(_float_al(cam_cfg.get("elev_deg"), 5.0))

    swell = cam_cfg.get("sea_swell") or {}
    swell_on = bool(swell.get("enabled"))
    roll_deg = _float_al(swell.get("roll_deg"), 0.0)
    heave_m = _float_al(swell.get("heave_m"), 0.0)
    period = max(4.0, _float_al(swell.get("period_frames"), 28.0))

    # Deterministik kare ornekleme (hem yay hem deniz salinimi puruzsuz olsun)
    step = 4 if (f1 - f0) >= 8 else 1
    frames = list(range(f0, f1 + 1, step))
    if frames[-1] != f1:
        frames.append(f1)

    for fr in frames:
        t = 0.0 if f1 <= f0 else (fr - f0) / float(f1 - f0)
        az = math.radians(az0 + (az1 - az0) * t)
        dist = d0 + (d1 - d0) * t
        z_off = z0 + (z1 - z0) * t
        heave = heave_m * math.sin(2.0 * math.pi * (fr - f0) / period) if swell_on else 0.0

        loc = Vector(
            (
                target.x + math.sin(az) * math.cos(elev) * dist,
                target.y - math.cos(az) * math.cos(elev) * dist,
                max(0.35, target.z + math.sin(elev) * dist + z_off + heave),
            )
        )
        cam_obj.location = loc
        rot_quat = (target - loc).to_track_quat("-Z", "Y")
        rot_eul = rot_quat.to_euler("XYZ")
        if swell_on and roll_deg != 0.0:
            roll_rad = math.radians(roll_deg * math.sin(2.0 * math.pi * (fr - f0) / period))
            rot_eul = Euler((rot_eul.x, rot_eul.y + roll_rad, rot_eul.z), "XYZ")
        cam_obj.rotation_euler = rot_eul
        cam_obj.keyframe_insert(data_path="location", frame=fr)
        cam_obj.keyframe_insert(data_path="rotation_euler", frame=fr)


def _bpy_varlik_ekle(ch: dict) -> None:
    """Insan olmayan varlik: glb_path varsa GLB ice aktarilir, yoksa kure yer tutucu."""
    import bpy  # type: ignore[import-not-found]

    loc = ch.get("location") or [0.0, 0.0, 0.0]
    bx, by, bz = float(loc[0]), float(loc[1]), float(loc[2])
    glb_path = ch.get("glb_path")
    if glb_path and Path(glb_path).is_file():
        onceki = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=str(glb_path))
        for ob in bpy.data.objects:
            if ob not in onceki and ob.parent is None:
                ob.location = (bx, by, bz)
        return
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.55, location=(bx, by, bz + 0.6))
    bpy.context.active_object.name = f"Char_{ch.get('id', 'entity')}"


def _bpy_glb_gercek_boya_getir(prop: dict, yeni: list, loc) -> None:
    """Ice aktarilan GLB'yi bir kok bos nesneye baglar; gercek boya olcekler ve su hattina/zemine oturtur (K33)."""
    import bpy
    from mathutils import Vector

    kok = bpy.data.objects.new(f"PropKok_{prop.get('id', 'obj')}", None)
    bpy.context.scene.collection.objects.link(kok)
    for ob in yeni:
        if ob.parent is None:
            ob.parent = kok
    bpy.context.view_layer.update()
    koseler = [ob.matrix_world @ Vector(c) for ob in yeni if ob.type == "MESH" for c in ob.bound_box]
    if not koseler:
        kok.location = tuple(float(v) for v in loc)
        return
    bb_min = tuple(min(k[i] for k in koseler) for i in range(3))
    bb_max = tuple(max(k[i] for k in koseler) for i in range(3))
    olcek, oteleme = glb_yerlesim_hesapla(bb_min, bb_max, float(prop.get("gercek_boy_m") or 0.0), loc,
                                          float(prop.get("su_cekimi_m") or 0.0))
    kok.scale = (olcek, olcek, olcek)
    kok.location = oteleme


def _bpy_plan_sahnesi_kur(job: dict) -> None:
    import bpy  # type: ignore[import-not-found]

    master_path = job.get("master_blend_path")
    if master_path and Path(master_path).is_file():
        bpy.ops.wm.open_mainfile(filepath=str(master_path))
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)
        _bpy_arketip_geometrisi_kur(str(job.get("arketip") or "genis_arazi"), 24.0, 24.0, job.get("zemin_rgba"))
        _bpy_dunya_kur(
            bpy.context.scene,
            job.get("world") or {
                "hdri_path": job.get("hdri_path"),
                "bg_color": [0.02, 0.025, 0.04] if job.get("gece") else [0.16, 0.22, 0.30],
                "strength": 0.45,
            },
        )

    scene = bpy.context.scene

    # Proplar (.glb veya yer tutucu)
    mat_prop = _bpy_malzeme("Shot_Prop", (0.28, 0.22, 0.16, 1.0), roughness=0.68)
    for prop in job.get("props") or []:
        glb = prop.get("glb_path")
        loc = prop.get("location") or [0.0, 2.5, 0.0]
        if glb and Path(glb).is_file():
            onceki = set(bpy.data.objects)
            bpy.ops.import_scene.gltf(filepath=str(glb))
            yeni = [ob for ob in bpy.data.objects if ob not in onceki]
            _bpy_glb_gercek_boya_getir(prop, yeni, loc)
        else:
            bpy.ops.mesh.primitive_cube_add(size=1.0, location=(float(loc[0]), float(loc[1]), float(loc[2]) + 0.5))
            ob = bpy.context.active_object
            ob.name = f"Prop_{prop.get('id', 'obj')}"
            _bpy_malzeme_ata(ob, mat_prop)

    # Karakterler (insan silueti: bas + govde/pelerin konisi + 2 kol + 2 bacak)
    for ch in job.get("characters") or []:
        if ch.get("tur") == "insan":
            _bpy_insan_silueti_ekle(scene, ch)
        else:
            _bpy_varlik_ekle(ch)

    # Plan kamerasi + animasyon
    _bpy_kamera_anim_kur(scene, job.get("camera") or {}, str(job.get("shot_id") or "shot"))

    # Plan ek isiklari
    for isik in job.get("shot_lights") or []:
        _bpy_isik_ekle(scene, isik)

    _bpy_render_ayarla(scene, job.get("render") or {})

    blend_yol = Path(job["blend_path"])
    blend_yol.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_yol))


def _bpy_calistir(job_path: str) -> None:
    job = json.loads(Path(job_path).read_text(encoding="utf-8"))
    tier = job.get("tier")
    if tier == "master_set":
        _bpy_master_set_kur(job)
    elif tier == "plan_sahnesi":
        _bpy_plan_sahnesi_kur(job)
    else:
        raise ValueError(f"Bilinmeyen sahne kurulum katmani: {tier!r}")


if __name__ == "__main__":
    if "--" in sys.argv:
        idx = sys.argv.index("--")
        if idx + 1 < len(sys.argv):
            _bpy_calistir(sys.argv[idx + 1])

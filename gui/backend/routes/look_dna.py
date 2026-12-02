"""Look DNA (01_bible/look_dna.json): read, validate+save, suggest from brief/rules, and director lock. Wraps skill `_look_dna`."""

from __future__ import annotations

import asyncio
import copy
import json
import urllib.error
from collections.abc import Callable
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .. import models_scan  # noqa: F401  (puts the skill scripts on sys.path)
from ..brief_draft import _yorumcu
from ..guards import get_project_dir

import _look_dna  # skill module, on sys.path via models_scan  # isort: skip

router = APIRouter(tags=["look-dna"])

_GORSEL_PROFIL_IDLERI = (
    "barok_chiaroscuro",
    "siirsel_uzun_plan",
    "dogal_el_kamerasi",
    "simetrik_mimari",
    "yuksek_kinetik",
    "belgesel_gozlemci",
)

_DNA_ONERI_ALANLARI = (
    "referans_etiket",
    "kamera_mizaci",
    "kurgu_ritmi",
    "alan_derinligi",
    "en_boy_orani",
    "kamera_hareket_siniri",
    "renk_notrlugu",
    "ana_yon",
    "kontrast_duzeyi",
    "sicaklik_tanim",
    "golge_sertligi",
)

_DNA_ONERI_SEMA = {
    "type": "object",
    "properties": {
        **{k: {"type": "string"} for k in _DNA_ONERI_ALANLARI},
        "referans_etiket": {"type": "string", "enum": list(_GORSEL_PROFIL_IDLERI)},
    },
    "required": list(_DNA_ONERI_ALANLARI),
    "additionalProperties": False,
}

_DNA_ONERI_SISTEM = (
    "Sen bir sinema goruntu yonetmeni asistanisin. Verilen brief, anlatim ve sureklilik kurallarindan "
    "filmin Look DNA (gorsel anayasa) alanlarini kisa, net Turkce ifadelerle doldurursun.\n"
    "KURALLAR:\n"
    "- ASLA yonetmen, goruntu yonetmeni (DP), film veya ekipman/marka adi yazma (ARRI, Kessler, Aputure, "
    "5600K, 8:1, neon glow yasak).\n"
    "- referans_etiket alanina su 6 gozlenebilir profilden en uygun tek birini sec: "
    + ", ".join(_GORSEL_PROFIL_IDLERI) + ".\n"
    "- Yalnizca gozlenebilir nitelikler yaz (orn. 'sabit, nefes alan el kamerasi', 'soldan yumusak yan isik', "
    "'soguk golge, sicak vurgu', 'notr, LUT yok').\n"
    "- Her alan en fazla 1 kisa ifade (4-10 kelime) olsun.\n"
    "- en_boy_orani alanina metinde gecen orani (orn. '16:9', '2.39:1', '9:16') yaz; yoksa '16:9' yaz."
)


def _dna_kaynak_metni(film: Path) -> str:
    parcalar: list[str] = []
    for baslik, rel, limit in (
        ("Brief", "00_brief/brief.md", 3500),
        ("Anlatim", "00_brief/anlatim.md", 4000),
        ("Sinopsis", "02_senaryo/sinopsis.md", 2500),
    ):
        yol = film / rel
        if yol.is_file():
            txt = yol.read_text(encoding="utf-8", errors="replace").strip()
            if txt:
                parcalar.append(f"[{baslik}]\n{txt[:limit]}")
    cont_yol = film / "continuity.json"
    if cont_yol.is_file():
        try:
            cont = json.loads(cont_yol.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            cont = {}
        if isinstance(cont, dict):
            secili = {
                k: cont[k]
                for k in ("donem", "camera_rules", "lighting_rules", "color_palette", "kacinilacaklar")
                if cont.get(k)
            }
            if secili:
                parcalar.append("[Sureklilik Kurallari]\n" + json.dumps(secili, ensure_ascii=False)[:2500])
    return "\n\n".join(parcalar)


def suggest_look_dna(
    film: Path,
    gonder: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Brief, anlatim ve continuity kurallarindan Look DNA taslagi onerir; diske HICBIR SEY yazmaz."""
    kaynak = _dna_kaynak_metni(film)
    if not kaynak:
        raise HTTPException(
            status_code=422,
            detail="Once Başlangıç (brief.md), Brief (anlatim.md) veya süreklilik kurallarından en az birini doldurun.",
        )
    govde = {
        "model": _yorumcu._model(),
        "temperature": 0,
        "max_tokens": 500,
        "messages": [
            {"role": "system", "content": _DNA_ONERI_SISTEM},
            {"role": "user", "content": kaynak},
        ],
        "response_format": {
            "type": "json_schema",
            "json_schema": {"name": "look_dna_onerisi", "strict": True, "schema": _DNA_ONERI_SEMA},
        },
    }
    fn = gonder or (lambda g: _yorumcu._post("/v1/chat/completions", g))
    try:
        yanit = fn(govde)
        ham = json.loads(yanit["choices"][0]["message"]["content"])
    except (urllib.error.URLError, OSError) as exc:
        raise HTTPException(status_code=503, detail="Yerel dil modeline ulasilamadi (MLX-Serve kapali olabilir).") from exc
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=502, detail="Dil modelinin Look DNA yaniti okunamadi; tekrar deneyin.") from exc
    if not isinstance(ham, dict):
        raise HTTPException(status_code=502, detail="Dil modelinin Look DNA yaniti beklenen bicimde degil.")

    mevcut = _load(film)
    dna = copy.deepcopy(mevcut) if mevcut else _look_dna.sablon()
    al = lambda k: str(ham.get(k, "")).strip()[:160]
    yd = dna.setdefault("yonetmen_dili", {})
    dp = dna.setdefault("dp_lens_kilidi", {})
    ip = dna.setdefault("isik_profili", {})
    if al("referans_etiket") in _GORSEL_PROFIL_IDLERI:
        yd["referans_etiket"] = al("referans_etiket")
    for k in ("kamera_mizaci", "kurgu_ritmi", "alan_derinligi"):
        if al(k):
            yd[k] = al(k)
    for k in ("en_boy_orani", "kamera_hareket_siniri", "renk_notrlugu"):
        if al(k):
            dp[k] = al(k)
    for k in ("ana_yon", "kontrast_duzeyi", "sicaklik_tanim", "golge_sertligi"):
        if al(k):
            ip[k] = al(k)
    return {"dna": dna, "uyarilar": _look_dna.dogrula(dna)}


class LookDnaSaveRequest(BaseModel):
    dna: dict[str, Any]


class LookDnaLockRequest(BaseModel):
    not_: str = ""


class LookDnaUnlockRequest(BaseModel):
    neden: str


def _state(film, dna: dict[str, Any]) -> dict[str, Any]:
    return {
        "dna": dna,
        "var": bool(dna),
        "kilitli": bool(dna.get("kilitli")) if isinstance(dna, dict) else False,
        "uyarilar": _look_dna.dogrula(dna),
        "sablon": _look_dna.sablon(),
    }


def _load(film) -> dict[str, Any]:
    try:
        return _look_dna.yukle(film)
    except SystemExit as exc:  # skill helpers exit on a corrupt JSON file
        raise HTTPException(status_code=422, detail="look_dna.json okunamadi (bozuk JSON).") from exc


@router.get("/projects/{slug}/look-dna")
async def get_look_dna(slug: str) -> dict[str, Any]:
    film = get_project_dir(slug)
    return _state(film, _load(film))


@router.put("/projects/{slug}/look-dna")
async def save_look_dna(slug: str, req: LookDnaSaveRequest) -> dict[str, Any]:
    film = get_project_dir(slug)
    current = _load(film)
    if current.get("kilitli"):
        raise HTTPException(status_code=409, detail="Look DNA kilitli; once yonetmen kilidi acilmali.")
    try:
        _look_dna.kaydet(film, req.dna)
    except SystemExit as exc:
        raise HTTPException(status_code=422, detail="look_dna.json yazilamadi.") from exc
    return _state(film, _load(film))


@router.post("/projects/{slug}/look-dna/suggest")
async def suggest_look_dna_route(slug: str) -> dict[str, Any]:
    """Brief, anlatim ve continuity kurallarindan Look DNA taslagi onerir; kaydetmez."""
    film = get_project_dir(slug)
    current = _load(film)
    if current.get("kilitli"):
        raise HTTPException(status_code=409, detail="Look DNA kilitli; once yonetmen kilidi acilmali.")
    return await asyncio.to_thread(suggest_look_dna, film)


@router.post("/projects/{slug}/look-dna/lock")
async def lock_look_dna(slug: str, req: LookDnaLockRequest) -> dict[str, Any]:
    film = get_project_dir(slug)
    try:
        dna = _look_dna.kilitle(film, req.not_)
    except SystemExit as exc:
        raise HTTPException(status_code=422, detail="Look DNA kilitlenemedi.") from exc
    return _state(film, dna)


@router.post("/projects/{slug}/look-dna/unlock")
async def unlock_look_dna(slug: str, req: LookDnaUnlockRequest) -> dict[str, Any]:
    """Yonetmen kilidini gerekceyle acar (gerekce zorunlu; kilit gecmisi look_dna.json'da tutulur)."""
    film = get_project_dir(slug)
    try:
        dna = _look_dna.kilit_ac(film, req.neden)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except SystemExit as exc:
        raise HTTPException(status_code=422, detail="Look DNA kilidi acilamadi.") from exc
    return _state(film, dna)

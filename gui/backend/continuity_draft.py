"""Continuity suggestions from the brief and the shot list (local language model). Nothing is saved here.

The model proposes ids and short English descriptions for characters, locations and times of day, camera and
colour locks, and which ids each shot uses. Ids are cleaned to `a-z0-9_`; a description with Turkish words
outside proper names is dropped and reported, because it goes straight into image and video prompts.
"""

from __future__ import annotations

import json
import re
import urllib.error
from collections.abc import Callable
from typing import Any

from fastapi import HTTPException

from .brief_draft import _yorumcu

GRUPLAR = ("characters", "locations", "objects", "time_of_day")
ID_TEMIZ = str.maketrans("çğıöşüâîÇĞİÖŞÜ", "cgiosuaicgiosu")
MAX_GIRDI = 12000

SISTEM = """You are a film continuity supervisor. From the brief (Turkish) and the shot list, propose what must stay
the same in every shot. Write every description in ENGLISH, short (one noun phrase, max 25 words), concrete and visual.
- characters: only people or creatures that appear on screen; none if the brief forbids people.
- locations: each distinct place. objects: each distinct hero object, product, vehicle, building or technical diagram.
- time_of_day: each distinct time and weather.
- id: short lowercase snake_case (e.g. "rainy_kitchen", "early_morning_rain", "ifc_wireframe_model").
- capture_lock: camera and lens language for every frame. grade_lock: neutral colour and contrast (no stylized look).
- plan_baglari: for each shot id, the location id, the time id and the character ids it uses ("" or [] if none).
Return only the JSON."""

_OGE = {"type": "object", "additionalProperties": False, "required": ["id", "tarif"],
        "properties": {"id": {"type": "string"}, "tarif": {"type": "string"}}}
SEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": [*GRUPLAR, "capture_lock", "grade_lock", "plan_baglari"],
    "properties": {
        **{g: {"type": "array", "items": _OGE} for g in GRUPLAR},
        "capture_lock": {"type": "string"},
        "grade_lock": {"type": "string"},
        "plan_baglari": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "required": ["shot", "location", "time", "characters"],
            "properties": {"shot": {"type": "string"}, "location": {"type": "string"}, "time": {"type": "string"},
                           "characters": {"type": "array", "items": {"type": "string"}}}}},
    },
}


def temiz_id(deger: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "_", str(deger).translate(ID_TEMIZ).lower()).strip("_")
    return s[:40]


MAX_ANLATIM = 8000


def _girdi(brief_md: str, shots: list[dict[str, Any]], anlatim: str = "") -> str:
    planlar = [{k: s.get(k, "") for k in ("id", "purpose", "size", "location", "time", "characters", "lighting", "mood")}
               for s in shots]
    hikaye = f"STORY (director's own words):\n{anlatim.strip()[:MAX_ANLATIM]}\n\n" if anlatim.strip() else ""
    metin = f"BRIEF:\n{brief_md.strip()}\n\n{hikaye}SHOTS:\n{json.dumps(planlar, ensure_ascii=False)}"
    return metin[:MAX_GIRDI + MAX_ANLATIM]


def draft_continuity(brief_md: str, shots: list[dict[str, Any]],
                     gonder: Callable[[dict[str, Any]], dict[str, Any]] | None = None, anlatim: str = "") -> dict[str, Any]:
    """Returns {oneri: {...}, uyarilar: [...]}; raises HTTPException with a plain reason on failure."""
    if not brief_md.strip():
        raise HTTPException(status_code=422, detail="Once brief'i doldurun; oneri briefden hazirlanir.")
    govde = {
        "model": _yorumcu._model(), "temperature": 0, "max_tokens": 1500,
        "messages": [{"role": "system", "content": SISTEM}, {"role": "user", "content": _girdi(brief_md, shots, anlatim)}],
        "response_format": {"type": "json_schema",
                            "json_schema": {"name": "sureklilik_onerisi", "strict": True, "schema": SEMA}},
    }
    gonder = gonder or (lambda g: _yorumcu._post("/v1/chat/completions", g))
    try:
        ham = json.loads(gonder(govde)["choices"][0]["message"]["content"])
    except (urllib.error.URLError, OSError) as exc:
        raise HTTPException(status_code=503, detail="Yerel dil modeline ulasilamadi (MLX-Serve kapali olabilir).") from exc
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=502, detail="Dil modelinin yaniti okunamadi; tekrar deneyin.") from exc
    return _temizle(ham, brief_md, {s.get("id") for s in shots})


def _ingilizce_mi(metin: str, adlar: set[str]) -> bool:
    return not _yorumcu._turkce_kalan(metin, adlar)


def _temizle(ham: Any, brief_md: str, plan_idleri: set[Any]) -> dict[str, Any]:
    if not isinstance(ham, dict):
        raise HTTPException(status_code=502, detail="Dil modelinin yaniti beklenen bicimde degil.")
    adlar = _yorumcu._ozel_adlar(brief_md)
    uyarilar: list[str] = []
    oneri: dict[str, Any] = {}
    for g in GRUPLAR:
        ogeler: dict[str, str] = {}
        for oge in ham.get(g) or []:
            oid, tarif = temiz_id((oge or {}).get("id", "")), str((oge or {}).get("tarif", "")).strip()
            if not oid or not tarif or oid in ogeler:
                continue
            if not _ingilizce_mi(tarif, adlar):
                uyarilar.append(f"{oid}: tarif Ingilizce degil, alinmadi")
                continue
            ogeler[oid] = tarif
        oneri[g] = ogeler
    for kilit in ("capture_lock", "grade_lock"):
        deger = str(ham.get(kilit, "")).strip()
        oneri[kilit] = deger if deger and _ingilizce_mi(deger, adlar) else ""
    baglar = []
    for b in ham.get("plan_baglari") or []:
        if not isinstance(b, dict) or b.get("shot") not in plan_idleri:
            continue
        loc, zaman = temiz_id(b.get("location", "")), temiz_id(b.get("time", ""))
        karakter = [temiz_id(c) for c in b.get("characters") or [] if temiz_id(c) in oneri["characters"]]
        baglar.append({"shot": b["shot"],
                       "location": loc if loc in oneri["locations"] else "",
                       "time": zaman if zaman in oneri["time_of_day"] else "",
                       "characters": karakter})
    oneri["plan_baglari"] = baglar
    return {"oneri": oneri, "uyarilar": uyarilar}

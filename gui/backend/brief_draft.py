"""Filmi anlat: the director's sentence, paragraph, synopsis or full screenplay becomes a draft brief through the local language model.

Uses the skill's own model client (`_yorumcu`: MLX-Serve URL, configured model, unload), so the GUI and
`niyet` share one model setting. The draft is never saved here: the director reviews it in the form first.
"""

from __future__ import annotations

import json
import sys
import urllib.error
from collections.abc import Callable
from typing import Any

from fastapi import HTTPException

from .config import SINEMA_PY

if str(SINEMA_PY.parent) not in sys.path:
    sys.path.insert(0, str(SINEMA_PY.parent))
import _yorumcu  # skill module: MLX-Serve client

ALANLAR = ("amac", "izleyici", "sure", "platform", "ton", "yasaklar", "ses", "muzik", "teslim", "gpu")

SISTEM = """Sen bir film yapimcisinin asistanisin. Yonetmen filmini anlatir: bir cumle, bir paragraf, bir sinopsis ya da tam bir senaryo olabilir.
Metinde ne varsa ondan cikar, yeni olay, karakter ya da sahne uydurma. Uzun metinde ana fikri ve tonu ozetle.
Her alan kisa bir Turkce ifade olsun (en fazla bir cumle). Yonetmenin soylemedigini akla yakin, sade bir varsayimla doldur.
amac: film ne ise yarayacak. izleyici: kimler izleyecek. sure: ornek "10 sn", "30 sn", "1 dk".
platform: ornek "YouTube 16:9", "Instagram Reels 9:16", "Sinema 21:9". ton: duygu ve hava.
yasaklar: filmde asla olmamasi gerekenler. ses: anlatim/seslendirme/diyalog var mi.
muzik: muzigin karakteri (calgi ve duygu, parca adi degil). teslim: bicim ve zaman. gpu: ornek "1 saat".
Yalniz istenen JSON'u dondur."""

SEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": list(ALANLAR),
    "properties": {k: {"type": "string"} for k in ALANLAR},
}

MAX_METIN = 30000
MAX_CUMLE = MAX_METIN  # eski ad


def draft_brief(cumle: str, gonder: Callable[[dict[str, Any]], dict[str, Any]] | None = None) -> dict[str, str]:
    """One sentence -> {field: short Turkish value}. Raises HTTPException with a plain reason on failure."""
    cumle = (cumle or "").strip()
    if not cumle:
        raise HTTPException(status_code=422, detail="Filmi anlatin: bir cumle, paragraf, sinopsis ya da senaryo yazin.")
    if len(cumle) > MAX_METIN:
        raise HTTPException(status_code=422, detail=f"Anlatim en fazla {MAX_METIN} karakter olmali (simdi {len(cumle)}).")
    govde = {
        "model": _yorumcu._model(), "temperature": 0, "max_tokens": 600,
        "messages": [{"role": "system", "content": SISTEM}, {"role": "user", "content": cumle}],
        "response_format": {"type": "json_schema",
                            "json_schema": {"name": "brief_taslagi", "strict": True, "schema": SEMA}},
    }
    gonder = gonder or (lambda g: _yorumcu._post("/v1/chat/completions", g))
    try:
        yanit = gonder(govde)
        alanlar = json.loads(yanit["choices"][0]["message"]["content"])
    except (urllib.error.URLError, OSError) as exc:
        raise HTTPException(status_code=503, detail="Yerel dil modeline ulasilamadi (MLX-Serve kapali olabilir).") from exc
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=502, detail="Dil modelinin yaniti okunamadi; tekrar deneyin.") from exc
    if not isinstance(alanlar, dict):
        raise HTTPException(status_code=502, detail="Dil modelinin yaniti beklenen bicimde degil.")
    return {k: str(alanlar.get(k, "")).strip() for k in ALANLAR}


def unload_model() -> None:
    _yorumcu.bosalt()

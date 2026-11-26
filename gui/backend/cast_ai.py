"""Kadro (karakter, mekan) metinleri: Turkce <-> Ingilizce ceviri ve Turkce revize notu -> Ingilizce talimat.

Yerel dil modeliyle (skill'in `_yorumcu` istemcisi) calisir. Hicbir sey kaydedilmez; cagiran sonucu gosterir.
"""

from __future__ import annotations

import json
import urllib.error
from collections.abc import Callable
from typing import Any

from fastapi import HTTPException

from .brief_draft import _yorumcu

MAX_METIN = 2000
KINDS = {"karakter": "a person or creature", "mekan": "a place", "saat": "a time of day and lighting",
         "nesne": "a vessel or object",
         "kural": "a camera, color, sound or quality rule for the film's images"}

SISTEM = {
    "tr2en": """You write one short English description for an image model from the director's Turkish description of {kind} in a film.
Keep concrete visual details (age, face, clothing, props, materials, light). Keep proper nouns. Do not invent new details.
One or two comma-separated phrases, no markdown, no director names. Return only JSON.""",
    "note2en": """You turn a Turkish revision note about {kind} into ONE short English edit instruction for an image editor,
for example "Make the beard shorter and the coat red". Say only what changes. No markdown. Return only JSON.""",
    "neg2en": """You turn a Turkish list of things that must NEVER appear in a film image into a short comma-separated English negative prompt
(nouns and short phrases only, for example "crenellated castle, electric wires, modern buildings"). Return only JSON.""",
    "rule2en": """You turn the director's Turkish film rule into the precise English phrase an image/video prompt needs.
Keep technical terms (35mm, anamorphic, Rec.709, LUFS, chiaroscuro). Concise, comma-separated, no markdown. Return only JSON.""",
    "en2tr": """You translate a short English description of {kind} in a film into natural, short Turkish for the director. Return only JSON.""",
}
SEMA = {"type": "object", "additionalProperties": False, "required": ["text"], "properties": {"text": {"type": "string"}}}


def translate(text: str, mode: str, kind: str = "karakter",
              gonder: Callable[[dict[str, Any]], dict[str, Any]] | None = None, context: str = "") -> str:
    text = (text or "").strip()
    if mode not in SISTEM or kind not in KINDS:
        raise HTTPException(status_code=422, detail="Gecersiz ceviri istegi.")
    if not text:
        raise HTTPException(status_code=422, detail="Metin bos.")
    if len(text) > MAX_METIN:
        raise HTTPException(status_code=422, detail=f"Metin en fazla {MAX_METIN} karakter olmali.")
    govde = {
        "model": _yorumcu._model(), "temperature": 0, "max_tokens": 400,
        "messages": [{"role": "system", "content": SISTEM[mode].format(kind=KINDS[kind])},
                     {"role": "user", "content": text if not context.strip()
                      else f"{text}\n\n(Current English description, only to resolve ambiguous words: {context.strip()[:600]})"}],
        "response_format": {"type": "json_schema", "json_schema": {"name": "ceviri", "strict": True, "schema": SEMA}},
    }
    gonder = gonder or (lambda g: _yorumcu._post("/v1/chat/completions", g))
    try:
        sonuc = json.loads(gonder(govde)["choices"][0]["message"]["content"])
    except (urllib.error.URLError, OSError) as exc:
        raise HTTPException(status_code=503, detail="Yerel dil modeline ulasilamadi (MLX-Serve kapali olabilir).") from exc
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=502, detail="Dil modelinin yaniti okunamadi; tekrar deneyin.") from exc
    metin = str(sonuc.get("text", "")).strip() if isinstance(sonuc, dict) else ""
    if not metin:
        raise HTTPException(status_code=502, detail="Dil modeli bos ceviri dondurdu; tekrar deneyin.")
    return metin


def unload_model() -> None:
    _yorumcu.bosalt()

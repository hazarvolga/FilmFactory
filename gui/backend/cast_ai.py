"""Kadro (karakter, mekan) metinleri: Turkce <-> Ingilizce ceviri, karakter yapilandirma (Tarif Motoru v2)
ve Turkce revize notu -> Ingilizce talimat.

Hikaye dil modeliyle (`_yorumcu.hikaye_modeli` / `_yorumcu.hikaye_sohbet`; BYOK secili degilse yerel MLX-Serve)
calisir. Hicbir sey kaydedilmez; cagiran sonucu gosterir. `unload_model()` `_yorumcu.hikaye_bosalt()` cagirir
(BYOK seciliyse MLX-Serve'e dokunmaz).
"""

from __future__ import annotations

import json
import re
import urllib.error
from collections.abc import Callable
from pathlib import Path
from typing import Any

from fastapi import HTTPException

from .brief_draft import _yorumcu  # puts the skill scripts on sys.path

import _karakter_yapilandir  # skill module  # isort: skip
import _kart_oner  # skill module  # isort: skip
import _kart_profil  # skill module  # isort: skip
import _look_dna  # skill module  # isort: skip
import _mekan_denetim  # skill module  # isort: skip
import _mlx_istemci  # skill module  # isort: skip
import _ortak  # skill module  # isort: skip
import _prompt_saglayici  # skill module  # isort: skip
import _tarif_denetim  # skill module  # isort: skip

MAX_METIN = _karakter_yapilandir.MAX_METIN
AD_RE = _karakter_yapilandir.AD_RE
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
    "en2tr": (
        "You translate a short English visual description of {kind} in a film into natural, idiomatic Turkish for the director. "
        "Translate by concrete visual meaning and craft usage, never word-for-word literal nonsense "
        "(for example, translate 'waxed mustache' as 'uçları balmumuyla kıvrılmış bıyık', never 'balmumu kokulu bıyık'). "
        "Keep details concise and natural, no em dashes, no filler cliches. Return only JSON."
    ),
}
SEMA = {"type": "object", "additionalProperties": False, "required": ["text"], "properties": {"text": {"type": "string"}}}

KARAKTER_YAPILANDIR_SEMA = _karakter_yapilandir.KARAKTER_YAPILANDIR_SEMA
KARAKTER_YAPILANDIR_SISTEM = _karakter_yapilandir.KARAKTER_YAPILANDIR_SISTEM
_ornek_mesajlari = _karakter_yapilandir.ornek_mesajlari
_proje_baglami = _karakter_yapilandir.proje_baglami
_yapilandir_kullanici_mesaji = _karakter_yapilandir.yapilandir_kullanici_mesaji
_ayristir_ve_denetle = _karakter_yapilandir.ayristir_ve_denetle


def _cagir_llm(
    govde: dict[str, Any],
    gonder: Callable[[dict[str, Any]], dict[str, Any]] | None,
) -> tuple[dict[str, Any], str]:
    cagir = gonder or _yorumcu.hikaye_sohbet
    try:
        yanit = cagir(govde)
        ham_metin = yanit["choices"][0]["message"]["content"]
        return json.loads(ham_metin), ham_metin
    except _prompt_saglayici.SaglayiciHatasi as exc:
        raise HTTPException(status_code=422 if exc.kod == 2 else exc.kod, detail=exc.mesaj) from None
    except (_mlx_istemci.MlxHatasi, _yorumcu.YorumHatasi) as exc:
        raise HTTPException(status_code=503, detail=getattr(exc, "mesaj", None) or str(exc)) from exc
    except (urllib.error.URLError, OSError) as exc:
        raise HTTPException(status_code=503, detail="Yerel dil modeline ulasilamadi (MLX-Serve kapali olabilir).") from exc
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=502, detail="Dil modelinin yaniti okunamadi; tekrar deneyin.") from exc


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
        "model": _yorumcu.hikaye_modeli(), "temperature": 0, "max_tokens": 400,
        "messages": [{"role": "system", "content": SISTEM[mode].format(kind=KINDS[kind])},
                     {"role": "user", "content": text if not context.strip()
                      else f"{text}\n\n(Current English description, only to resolve ambiguous words: {context.strip()[:600]})"}],
        "response_format": {"type": "json_schema", "json_schema": {"name": "ceviri", "strict": True, "schema": SEMA}},
    }
    sonuc, _ = _cagir_llm(govde, gonder)
    metin = str(sonuc.get("text", "")).strip() if isinstance(sonuc, dict) else ""
    if not metin:
        raise HTTPException(status_code=502, detail="Dil modeli bos ceviri dondurdu; tekrar deneyin.")
    if kind == "mekan":
        dil = "tr" if mode == "en2tr" else "en"
        metin, _ = _mekan_denetim.mekan_duzelt(metin, kaynak_metin=f"{text}\n{context}", dil=dil)
    return metin


def structure_character(
    text: str,
    *,
    film_dir: Path | None = None,
    item_id: str = "",
    gonder: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Yonetmenin Turkce karakter metnini 13 alanli Karakter Kimlik Kilidi semasina ayristirir.
    Cekirdek `skills/sinema-studyo/scripts/_karakter_yapilandir.py` moduluyle ortaktir."""
    try:
        return _karakter_yapilandir.yapilandir(text, film_dir=film_dir, item_id=item_id, gonder=gonder)
    except _karakter_yapilandir.YapilandirmaHatasi as exc:
        raise HTTPException(status_code=exc.kod, detail=exc.mesaj) from None


def unload_model() -> None:
    _yorumcu.hikaye_bosalt()

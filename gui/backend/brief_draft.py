"""Filmi anlat: the director's sentence, paragraph, synopsis or full screenplay becomes a draft brief through the local language model.

Uses the skill's own model client (`_yorumcu`: MLX-Serve URL, configured model, unload), so the GUI and
`niyet` share one model setting. The draft is never saved here: the director reviews it in the form first.
"""

from __future__ import annotations

import json
import re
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


_SURE = re.compile(r"(\d+(?:[.,]\d+)?)\s*(sn|saniye|dk|dakika|saat|gun)")
_BIRIM_SN = {"sn": 1, "saniye": 1, "dk": 60, "dakika": 60, "saat": 3600, "gun": 86400}
_ASCII = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
# Metinde dayanagi yoksa dil modelinin uydurdugu alanlar bos birakilir (yonetmen kendisi doldurur).
_DAYANAK = {
    "yasaklar": ("yasak", "olmasin", "olmamali", "asla", "istemiyorum", "kullanma", "never", "without", "hic "),
    "ses": ("ses", "seslendirme", "diyalog", "konus", "sessiz", "sound", "voice", "music", "muzik"),
    "muzik": ("muzik", "music", "fon ", "skor", "melodi"),
    "izleyici": ("izleyici", "cocuk", "yetiskin", "genc", "aile", "audience", "kitle"),
    "teslim": ("teslim", "format", "mp4", "tarih", "deadline"),
}


def _saniye(deger: str) -> float | None:
    m = _SURE.search(deger.lower().translate(_ASCII))
    return float(m.group(1).replace(",", ".")) * _BIRIM_SN[m.group(2)] if m else None


def _sure_etiketi(sn: float) -> str:
    return f"{round(sn / 3600) if sn >= 3600 else round(sn / 60) if sn >= 60 else round(sn)} {'saat' if sn >= 3600 else 'dk' if sn >= 60 else 'sn'}"


def normalle(alanlar: dict[str, str], metin: str) -> dict[str, str]:
    """Dil modelinin gecersiz ya da uydurma degerlerini sinirlar: sure makul aralikta, GPU butcesi 30 dk/1/2/4 saat, platform
    metinde gecmiyorsa YouTube 16:9, dayanagi olmayan alanlar bos."""
    m = (metin or "").lower().translate(_ASCII)
    sonuc = dict(alanlar)
    sn = _saniye(sonuc.get("sure", ""))
    sonuc["sure"] = _sure_etiketi(sn) if sn is not None and 5 <= sn <= 3 * 3600 else "30 sn"
    g = _saniye(sonuc.get("gpu", ""))
    sonuc["gpu"] = "1 saat" if g is None else "30 dk" if g <= 1800 else "1 saat" if g <= 3600 else "2 saat" if g <= 7200 else "4 saat"
    p = sonuc.get("platform", "").lower().translate(_ASCII)
    sonuc["platform"] = ("Instagram Reels 9:16" if ("instagram" in p or "reels" in p) and ("instagram" in m or "reels" in m) else
                         "TikTok 9:16" if "tiktok" in p and "tiktok" in m else
                         "Sinema 21:9" if ("sinema" in p or "21:9" in p) and ("sinema" in m or "21:9" in m or "cinema" in m) else "YouTube 16:9")
    for alan, anahtarlar in _DAYANAK.items():
        if sonuc.get(alan) and not any(k in m for k in anahtarlar):
            sonuc[alan] = ""
    return sonuc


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
    return normalle({k: str(alanlar.get(k, "")).strip() for k in ALANLAR}, cumle)


def unload_model() -> None:
    _yorumcu.bosalt()

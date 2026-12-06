"""Filmi anlat: the director's sentence, paragraph, synopsis or full screenplay becomes a draft brief through the local language model.

Uses the skill's own model client (`_yorumcu`: MLX-Serve URL, configured model, unload), so the GUI and
`niyet` share one model setting. The draft is never saved here: the director reviews it in the form first.
"""

from __future__ import annotations

import hashlib
import json
import re
import sys
import urllib.error
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi import HTTPException

from .config import SINEMA_PY

if str(SINEMA_PY.parent) not in sys.path:
    sys.path.insert(0, str(SINEMA_PY.parent))
import _kilit_oneri  # skill module: brief-derived capture/grade lock suggestions
import _ortak  # skill module: locked json helpers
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
    except _yorumcu._mlx_istemci.MlxHatasi as exc:
        raise HTTPException(status_code=503, detail=exc.mesaj) from exc
    except (urllib.error.URLError, OSError) as exc:
        raise HTTPException(status_code=503, detail="Yerel dil modeline ulasilamadi (MLX-Serve kapali olabilir).") from exc
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=502, detail="Dil modelinin yaniti okunamadi; tekrar deneyin.") from exc
    if not isinstance(alanlar, dict):
        raise HTTPException(status_code=502, detail="Dil modelinin yaniti beklenen bicimde degil.")
    return normalle({k: str(alanlar.get(k, "")).strip() for k in ALANLAR}, cumle)


def suggest_locks(
    brief_md: str,
    anlatim: str = "",
    *,
    mevcut_continuity: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Brief ve anlatimdaki isik/renk dilinden capture_lock ve grade_lock onerisi (dosya yazmaz; kayitli kilidi ezmez)."""
    return _kilit_oneri.kilit_oner(brief_md, anlatim, mevcut_continuity=mevcut_continuity)


def unload_model() -> None:
    _yorumcu.bosalt()
    hikaye = _yorumcu.hikaye_modeli()
    if hikaye and hikaye != _yorumcu._model():
        _yorumcu.hikaye_bosalt()


# ------------------------------------------------------------------ Senaryodan oner (ikinci taslak gecisi)
KURGU_IDLERI = ("otomatik", "murch", "schoonmaker", "kahn", "menke", "lee-smith", "sixel", "walker", "machliss",
                "allen", "eisenstein", "godard", "tarkovsky", "kurosawa", "fragman-evi")
ONERI_ALANLARI = ("ton", "yasak", "referans", "zorunlu", "izleyici", "ses", "muzik", "kurgu")
# Dayanak (metinden alinti) ZORUNLU alanlar: ton, yasak, referans, zorunlu. Alinti kaynak metinde bulunmazsa alan onerilmez (uydurma onlemi).
DAYANAKLI_ALANLAR = ("ton", "yasak", "referans", "zorunlu")
ONERI_KAYNAK_DOSYASI = "00_brief/oneri_kaynak.json"
MAX_KAYNAK = 24000
MAX_ANLATIM = 6000
MAX_ALAN = 300

ONERI_SISTEM = """Sen bir film yapimcisinin asistanisin. Yonetmenin hikayesini (anlatim ve sahneler) okuyup brief'in yaratici alanlari icin kisa Turkce oneriler yazarsin.
Yeni olay, karakter, sahne ya da nesne uydurma. Her alan en fazla bir cumle.
DAYANAK KURALI: ton, yasak, referans ve zorunlu icin ayri bir dayanak yaz: metinden ayni sozcuklerle alinmis KISA bir alinti (en fazla 12 sozcuk).
Alinti metinde birebir gecmiyorsa alani ve dayanagini bos birak.
ton: filmin duygusu ve havasi (metindeki sifat ve imgelerden). yasak: yonetmenin ya da metnin acikca istemedigi seyler ("spoiler-free", "olmasin" gibi).
referans: metinde adi gecen yazar, eser, film ya da tarz. zorunlu: metinde mutlaka gorunmesi gereken ozel nesne, mesaj ya da kart.
izleyici: kimler izler (akla yakin, sade bir varsayim). ses: anlatim, diyalog ve ortam sesi ipuclari. muzik: muzigin karakteri (calgi ve duygu, parca adi degil).
kurgu: yalniz su kimliklerden biri ya da bos metin (bos = duz kurgu): otomatik, murch, schoonmaker, kahn, menke, lee-smith, sixel, walker, machliss, allen, eisenstein, godard, tarkovsky, kurosawa, fragman-evi.
Emin degilsen alani ve dayanagini bos birak. Yalniz istenen JSON'u dondur."""

_ONERI_OZELLIKLER = {k: {"type": "string"} for k in ONERI_ALANLARI}
_ONERI_OZELLIKLER.update({f"{k}_dayanak": {"type": "string"} for k in DAYANAKLI_ALANLAR})
ONERI_SEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": list(_ONERI_OZELLIKLER),
    "properties": _ONERI_OZELLIKLER,
}


def _kisalt(deger: Any, sinir: int) -> str:
    s = " ".join(str(deger or "").split())
    return s if len(s) <= sinir else s[: sinir - 1] + "…"


def _sahne_metni(sahne: dict[str, Any]) -> str:
    parcalar = [f"Sahne {sahne.get('no', '')}: {_kisalt(sahne.get('baslik'), 120)}"]
    for etiket, anahtar in (("mekan", "mekan"), ("saat", "saat"), ("ozet", "ozet"), ("olay", "olay")):
        if sahne.get(anahtar):
            parcalar.append(f"{etiket}: {_kisalt(sahne[anahtar], 500)}")
    if sahne.get("karakterler"):
        parcalar.append("karakterler: " + ", ".join(str(k) for k in sahne["karakterler"][:10]))
    for r in (sahne.get("replik") or [])[:3]:
        if isinstance(r, dict):
            parcalar.append(f"replik {_kisalt(r.get('kim'), 40)}: {_kisalt(r.get('soz'), 120)}")
    ses = sahne.get("ses")
    if isinstance(ses, dict) and any(ses.values()):
        parcalar.append("ses: " + "; ".join(_kisalt(ses.get(k), 120) for k in ("ortam", "muzik", "efekt") if ses.get(k)))
    return "\n".join(parcalar)


def _guvenli_json(yol: Path) -> Any:
    try:
        return json.loads(yol.read_text(encoding="utf-8")) if yol.is_file() else {}
    except (OSError, ValueError):
        return {}


def kaynak_metni(film_dir: Path) -> tuple[str, str]:
    """(metin, tur): onayli ya da taslak senaryonun sahneleri; senaryo yoksa sinopsis + anlatim. Hicbiri yoksa ('', '')."""
    sen = _guvenli_json(film_dir / "02_senaryo" / "senaryo.json")
    sahneler = [s for s in (sen.get("sahneler") or []) if isinstance(s, dict)] if isinstance(sen, dict) else []
    if sahneler:
        # Sahne metni ana kaynak; yonetmenin kendi anlatimi (referans, "spoiler-free" gibi ipuclari) de eklenir.
        anlatim_yolu = film_dir / "00_brief" / "anlatim.md"
        anlatim = anlatim_yolu.read_text(encoding="utf-8").strip()[:MAX_ANLATIM] if anlatim_yolu.is_file() else ""
        govde = "\n\n".join(_sahne_metni(s) for s in sahneler)[:MAX_KAYNAK]
        return (govde + (f"\n\nANLATIM:\n{anlatim}" if anlatim else "")), "senaryo"
    def oku(rel: str) -> str:
        p = film_dir / rel
        return p.read_text(encoding="utf-8").strip() if p.is_file() else ""
    sinopsis, anlatim = oku("02_senaryo/sinopsis.md"), oku("00_brief/anlatim.md")
    metin = "\n\n".join(x for x in (f"Sinopsis:\n{sinopsis}" if sinopsis else "", f"Anlatim:\n{anlatim}" if anlatim else "") if x)
    return (metin[:MAX_KAYNAK], "sinopsis") if metin else ("", "")


def kaynak_hash(film_dir: Path) -> str:
    """Senaryo metninin kisa ozeti: oneriler uretildiginden beri senaryo degisti mi? Kaynak yoksa bos metin."""
    metin, _ = kaynak_metni(film_dir)
    return hashlib.sha256(metin.encode("utf-8")).hexdigest()[:16] if metin else ""


def oneri_kaynak(film_dir: Path) -> dict[str, Any] | None:
    """00_brief/oneri_kaynak.json: onerilerin hangi senaryo ozetinden uretildigi (yoksa None)."""
    veri = _guvenli_json(film_dir / ONERI_KAYNAK_DOSYASI)
    return veri if isinstance(veri, dict) and veri.get("hash") else None


_TR_ASCII = str.maketrans("çğıöşüâîûÇĞİÖŞÜÂÎÛ", "cgiosuaiucgiosuaiu")


def _norm(metin: Any) -> str:
    """Dayanak karsilastirmasi: kucuk harf, Turkce karaktersiz, noktalama ve bosluk tekil."""
    govde = str(metin or "").translate(_TR_ASCII).lower()
    return " ".join(re.sub(r"[^a-z0-9]+", " ", govde).split())


def normalle_oneri(alanlar: dict[str, Any], kaynak: str = "") -> tuple[dict[str, str], dict[str, str], list[str]]:
    """(fields, dayanaklar, uyarilar). kurgu yalniz izinli kimlik (degilse bos = duz kurgu); diger alanlar kisa ve tek satir.
    ton, yasak, referans, zorunlu: dayanak alintisi kaynak metinde bulunmazsa alan bos birakilir ve uyari yazilir."""
    sonuc = {k: _kisalt(alanlar.get(k, ""), MAX_ALAN) for k in ONERI_ALANLARI}
    kurgu = sonuc["kurgu"].lower()
    sonuc["kurgu"] = kurgu if kurgu in KURGU_IDLERI else ""
    dayanaklar: dict[str, str] = {}
    uyarilar: list[str] = []
    kaynak_norm = _norm(kaynak)
    for k in DAYANAKLI_ALANLAR:
        if not sonuc[k]:
            continue
        alinti = _kisalt(alanlar.get(f"{k}_dayanak", ""), MAX_ALAN)
        n = _norm(alinti)
        if len(n) >= 3 and n in kaynak_norm:
            dayanaklar[k] = alinti
        else:
            uyarilar.append(f"{k}: dayanak metinde bulunamadi, onerilmedi")
            sonuc[k] = ""
    return sonuc, dayanaklar, uyarilar


def suggest_from_script(
    film_dir: Path,
    gonder: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
    *,
    kaynak_yaz: bool = True,
) -> dict[str, Any]:
    """Hikayeden (sahneler + anlatim; senaryo yoksa sinopsis + anlatim) ton, yasak, referans, zorunlu icerik, izleyici, ses, muzik ve kurgu onerisi.
    ton, yasak, referans, zorunlu metinden alintiyla dayandirilir; dayanaksiz alan onerilmez. Hicbir sey brief'e yazilmaz;
    kaynak_yaz ise 00_brief/oneri_kaynak.json (hash + zaman) kaydedilir. Donus: {fields, dayanaklar, uyarilar, kaynak}."""
    metin, tur = kaynak_metni(film_dir)
    if not metin:
        raise HTTPException(status_code=422, detail="Once bir senaryo ya da sinopsis olusturun; oneriler ondan hazirlanir.")
    govde = {
        "model": _yorumcu._model(), "temperature": 0, "max_tokens": 900,
        "messages": [{"role": "system", "content": ONERI_SISTEM}, {"role": "user", "content": metin}],
        "response_format": {"type": "json_schema",
                            "json_schema": {"name": "brief_onerisi", "strict": True, "schema": ONERI_SEMA}},
    }
    gonder = gonder or (lambda g: _yorumcu._post("/v1/chat/completions", g))
    try:
        yanit = gonder(govde)
        alanlar = json.loads(yanit["choices"][0]["message"]["content"])
    except _yorumcu._mlx_istemci.MlxHatasi as exc:
        raise HTTPException(status_code=503, detail=exc.mesaj) from exc
    except (urllib.error.URLError, OSError) as exc:
        raise HTTPException(status_code=503, detail="Yerel dil modeline ulasilamadi (MLX-Serve kapali olabilir).") from exc
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=502, detail="Dil modelinin yaniti okunamadi; tekrar deneyin.") from exc
    if not isinstance(alanlar, dict):
        raise HTTPException(status_code=502, detail="Dil modelinin yaniti beklenen bicimde degil.")
    kaynak = {"hash": hashlib.sha256(metin.encode("utf-8")).hexdigest()[:16],
              "zaman": datetime.now(UTC).isoformat(timespec="seconds"), "tur": tur}
    if kaynak_yaz:
        _ortak.json_guncelle(film_dir / ONERI_KAYNAK_DOSYASI, lambda _eski: dict(kaynak), {})
    fields, dayanaklar, uyarilar = normalle_oneri(alanlar, metin)
    return {"fields": fields, "dayanaklar": dayanaklar, "uyarilar": uyarilar, "kaynak": kaynak}

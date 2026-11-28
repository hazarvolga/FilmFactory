"""Gerceklik kritik nesne (gemi, arac, yapi, silah, donem esyasi): kritik isareti, gercek kaynak arama/secme, yapi karti.

Her yazma skill komutlarindan (`gorsel kaynak`, `gorsel kaynak-sec`) ya da skill modullerinden (`_kaynak`, `_yapi`) gecer. Otomatik
kararlar (kritik isareti, kaynak secimi, yapi karti) kaynagiyla birlikte doner; yonetmen her birini degistirebilir.
Ag erisimi yalniz nesne sorgusu icindir (film adi ya da brief dis servise gitmez).
"""

from __future__ import annotations

import asyncio
import re
from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ..brief_draft import _yorumcu
from ..guards import film_arg, get_project_dir, validate_slug
from ..readers import read_continuity
from ..runner import runner
from .cast import AD_RE
from .intent import _image_job_running

import _iskelet  # skill module  # isort: skip
import _kaynak  # skill module  # isort: skip
import _muhendislik as _muhendislik_tablo  # skill module  # isort: skip
import _ortak  # skill module  # isort: skip
import _referans_yolu  # skill module  # isort: skip
import _sureklilik  # skill module  # isort: skip
import _yapi  # skill module  # isort: skip

router = APIRouter(tags=["cast-realism"])
KOMUT_TIMEOUT_SN = 300.0
SORGU_RE = re.compile(r"^[^\n\r\t]{2,80}$")
KAYNAK_ON = "01_bible/referans/nesne/"


class CriticalRequest(BaseModel):
    kritik: bool


class SearchRequest(BaseModel):
    sorgu: str | None = None


class SelectRequest(BaseModel):
    dosya: str


class DescriptionRequest(BaseModel):
    en: str


class StructureItem(BaseModel):
    ad: str
    deger: str


class StructureRequest(BaseModel):
    ogeler: list[StructureItem]


def _nesne(slug: str, ad: str) -> dict[str, Any]:
    validate_slug(slug)
    if not AD_RE.match(ad):
        raise HTTPException(status_code=422, detail="Kisa ad yalniz kucuk harf, rakam ve alt cizgi icermeli.")
    raw = (read_continuity(slug)["continuity"].get("objects") or {}).get(ad)
    if raw is None:
        raise HTTPException(status_code=404, detail="Nesne kayitli degil.")
    return dict(raw) if isinstance(raw, dict) else {"description": str(raw)}


def _muhendislik(kayit: dict[str, Any], ad: str) -> dict[str, Any] | None:
    """Nesne turunun muhendislik alanlari ve yapi kartinda hangilerinin bulundugu (tablo disi nesnede None).
    Alt tur, zenginlestirmeyle AYNI metinden (tarif ya da lock_tokens + yapi karti) cikarilir."""
    tarif = str(kayit.get("description") or kayit.get("lock_tokens") or "")
    ogeler = _yapi.kart_oku(kayit)
    alt = _sureklilik.alt_tur(str(kayit.get("tur") or ""), ad, tarif, _yapi.kart_metni(ogeler))
    if alt is None:
        return None
    return {"alt_tur": alt["id"], "ad": alt["ad"], "alanlar": _muhendislik_tablo.alan_durumu(alt, ogeler)}


def _iskelet_bilgisi(kayit: dict[str, Any], ad: str) -> dict[str, Any] | None:
    """Iskelet ureticisi olan nesne icin: parametreler (etkin), sinirlar, secili referans yolu ve bilesenlerin hazir olup olmadigi."""
    tarif = str(kayit.get("description") or kayit.get("lock_tokens") or "")
    ogeler = _yapi.kart_oku(kayit)
    alt = _sureklilik.alt_tur(str(kayit.get("tur") or ""), ad, tarif, _yapi.kart_metni(ogeler))
    aile = _iskelet.aile_icin(alt["id"]) if alt else None
    if aile is None:
        return None
    ok, neden = _iskelet.hazir()
    param = _iskelet.dogrula(aile, {**_iskelet.parametre_coz(aile, ogeler, tarif), **(kayit.get("iskelet_param") or {})})
    return {"aile": aile["ad"], "alt_tur": alt["id"], "param": param, "referans_yolu": str(kayit.get("referans_yolu") or "otomatik"),
            "sinirlar": {k: [v[0], v[1]] for k, v in aile["sayilar"].items()}, "secenekler": {k: list(v) for k, v in aile["secenekler"].items()},
            "hazir": {"ok": ok, "neden": neden}}


def _payload(slug: str, ad: str) -> dict[str, Any]:
    kayit = _nesne(slug, ad)
    return {"kritik": bool(kayit.get("kritik")), "tur": str(kayit.get("tur") or ""), "kritik_kaynak": str(kayit.get("kritik_kaynak") or ""),
            "kaynak_secili": kayit.get("kaynak_secili") or None, "kaynak_secim": str(kayit.get("kaynak_secim") or ""),
            "kaynak_yok": str(kayit.get("kaynak_yok") or ""), "tarif_kelime": _sureklilik.tarif_kelime(kayit),
            "yapi_karti": kayit.get("yapi_karti") or {"ogeler": [], "kaynak": ""}, "muhendislik": _muhendislik(kayit, ad),
            "iskelet": _iskelet_bilgisi(kayit, ad),
            "kaynaklar": _kaynak.kaynaklari_oku(get_project_dir(slug), ad)}


@router.get("/projects/{slug}/cast/objects/{ad}/realism")
async def get_realism(slug: str, ad: str) -> dict[str, Any]:
    return _payload(slug, ad)


@router.put("/projects/{slug}/cast/objects/{ad}/critical")
async def put_critical(slug: str, ad: str, body: CriticalRequest) -> dict[str, Any]:
    """Yonetmen karari: nesneyi gerceklik kritik yap ya da sicradan say (kaynaklar silinmez)."""
    _nesne(slug, ad)
    _kaynak.kritik_isaretle(get_project_dir(slug), ad, body.kritik, "yonetmen")
    return _payload(slug, ad)


def _mesaj(err: str, out: str, varsayilan: str) -> str:
    """Skill hata ciktisindan kullaniciya gosterilecek metin: UYARI satirlari ve 'HATA:' oneki atilir."""
    satirlar = [s.strip() for s in (err.strip() or out.strip()).splitlines() if s.strip() and not s.strip().startswith("UYARI:")]
    return (" ".join(satirlar).removeprefix("HATA: ")[-400:]) or varsayilan


async def _gorsel(args: list[str]) -> str:
    code, out, err = await runner.run_capture("gorsel", args, timeout=KOMUT_TIMEOUT_SN)
    if code == 3:   # ag ya da yerel model erisilemedi (skill cikis kodu 3)
        raise HTTPException(status_code=503, detail=_mesaj(err, out, "Ag ya da yerel model erisilemedi."))
    if code != 0:
        raise HTTPException(status_code=500, detail=_mesaj(err, out, "Komut basarisiz."))
    return out


@router.post("/projects/{slug}/cast/objects/{ad}/sources/search")
async def post_search(slug: str, ad: str, body: SearchRequest) -> dict[str, Any]:
    """Wikimedia Commons'ta lisansli gercek kaynak ara; adaylar puanlanip galeriye eklenir."""
    _nesne(slug, ad)
    if _image_job_running():
        raise HTTPException(status_code=409, detail="Bir gorsel/cekim isi (sd-cli) calisiyor; bitince tekrar deneyin.")
    sorgu = (body.sorgu or "").strip()
    if sorgu and not SORGU_RE.match(sorgu):
        raise HTTPException(status_code=422, detail="Arama sorgusu 2-80 karakter, tek satir olmali.")
    await _gorsel(["kaynak", film_arg(slug), "--nesne", ad, "--json", *(["--sorgu", sorgu] if sorgu else [])])
    return _payload(slug, ad)


@router.post("/projects/{slug}/cast/objects/{ad}/sources/select")
async def post_select(slug: str, ad: str, body: SelectRequest) -> dict[str, Any]:
    """Yonetmen kaynagi secer; yapi karti (yonetmen karti yoksa) kaynaktan uretilir."""
    _nesne(slug, ad)
    if not body.dosya.startswith(f"{KAYNAK_ON}{ad}__foto__") or ".." in body.dosya:
        raise HTTPException(status_code=422, detail="Secilen dosya bu nesnenin kaynak adaylarindan biri degil.")
    if _image_job_running():
        raise HTTPException(status_code=409, detail="Bir gorsel/cekim isi (sd-cli) calisiyor; bitince tekrar deneyin.")
    await _gorsel(["kaynak-sec", film_arg(slug), "--nesne", ad, "--dosya", body.dosya, "--kaynak", "yonetmen", "--json"])
    return _payload(slug, ad)


@router.post("/projects/{slug}/cast/objects/{ad}/enrich")
async def post_enrich(slug: str, ad: str) -> dict[str, Any]:
    """Kisa tarifi 30-60 kelimelik gorsel sartnameye genisletme ONERISI (diske yazilmaz; yonetmen onaylayinca form kaydeder)."""
    kayit = _nesne(slug, ad)
    if _image_job_running():
        raise HTTPException(status_code=409, detail="Bir gorsel/cekim isi (sd-cli) calisiyor; bitince tekrar deneyin.")
    tarif = str(kayit.get("description") or kayit.get("lock_tokens") or "").strip()
    if not tarif:
        raise HTTPException(status_code=422, detail="Once Turkce tarifi yazin ve kaydedin; zenginlestirme mevcut tarife dayanir.")
    try:
        metin = await asyncio.to_thread(_sureklilik.zenginlestir, ad, tarif, str(kayit.get("tur") or ""), _yapi.kart_oku(kayit))
    except _sureklilik.OneriHatasi as exc:
        raise HTTPException(status_code=exc.kod, detail=exc.mesaj) from exc
    finally:
        await asyncio.to_thread(_yorumcu.bosalt)
    return {"oneri": metin, "kelime": _sureklilik.tarif_kelime(metin), "onceki_kelime": _sureklilik.tarif_kelime(tarif)}


@router.put("/projects/{slug}/cast/objects/{ad}/description")
async def put_description(slug: str, ad: str, body: DescriptionRequest) -> dict[str, Any]:
    """Yonetmenin onayladigi (ornegin zenginlestirilmis) Ingilizce tarif. Gorsel modele gittigi icin Turkce harf ve asiri uzunluk reddedilir."""
    _nesne(slug, ad)
    metin = body.en.strip()
    kelime = _sureklilik.tarif_kelime(metin)
    if _yorumcu._turkce_kalan(metin, set()):
        raise HTTPException(status_code=422, detail="Tarif Ingilizce olmali (Turkce harf var).")
    if not 3 <= kelime <= _sureklilik.ZENGIN_MAKS_KELIME:
        raise HTTPException(status_code=422, detail=f"Tarif 3-{_sureklilik.ZENGIN_MAKS_KELIME} kelime olmali ({kelime} kelime).")
    _kaynak.tarif_yaz(get_project_dir(slug), ad, metin)
    return _payload(slug, ad)


@router.put("/projects/{slug}/cast/objects/{ad}/structure")
async def put_structure(slug: str, ad: str, body: StructureRequest) -> dict[str, Any]:
    """Yonetmenin duzenledigi yapi karti. Ingilizce olmayan ya da tekrar eden madde sessizce atilmaz: 422."""
    _nesne(slug, ad)
    ham = [o.model_dump() for o in body.ogeler if o.ad.strip() or o.deger.strip()]
    try:
        temiz = _yapi.kart_dogrula(ham)
        if len(temiz) != len(ham):
            raise ValueError("Maddeler Ingilizce olmali (GUI Turkce notu cevirir) ve adlar tekrar etmemeli.")
        _yapi.kart_yaz(get_project_dir(slug), ad, temiz, "yonetmen")
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _payload(slug, ad)



class ReferencePathRequest(BaseModel):
    yol: str


class SkeletonRequest(BaseModel):
    param: dict[str, Any]


def _nesne_alan_yaz(slug: str, ad: str, **alanlar: Any) -> None:
    """continuity.json objects.<ad> altina sunucu alanlari yazar (yonetmen karari)."""
    yol = get_project_dir(slug) / "continuity.json"
    cont = _ortak.json_oku(yol, {}) or {}
    kayit = (cont.get("objects") or {}).get(ad)
    kayit = dict(kayit) if isinstance(kayit, dict) else {"description": str(kayit or "")}
    _ortak.json_yaz(yol, {**cont, "objects": {**cont.get("objects", {}), ad: {**kayit, **alanlar}}})


@router.put("/projects/{slug}/cast/objects/{ad}/reference-path")
async def put_reference_path(slug: str, ad: str, body: ReferencePathRequest) -> dict[str, Any]:
    """Yonetmen karari: referans nasil uretilsin (otomatik | iskelet | sahne | pano)."""
    _nesne(slug, ad)
    if body.yol not in _referans_yolu.YOLLAR:
        raise HTTPException(status_code=422, detail=f"Yol su degerlerden biri olmali: {', '.join(_referans_yolu.YOLLAR)}.")
    _nesne_alan_yaz(slug, ad, referans_yolu=body.yol)
    return _payload(slug, ad)


@router.put("/projects/{slug}/cast/objects/{ad}/skeleton")
async def put_skeleton(slug: str, ad: str, body: SkeletonRequest) -> dict[str, Any]:
    """Iskelet parametreleri (direk sayisi, top sirasi, fener ...): sinira kirpilir, bilinmeyen anahtar atilir."""
    bilgi = _iskelet_bilgisi(_nesne(slug, ad), ad)
    if bilgi is None:
        raise HTTPException(status_code=422, detail="Bu nesne turu icin iskelet uretici yok.")
    aile = _iskelet.aile_icin(bilgi["alt_tur"])
    _nesne_alan_yaz(slug, ad, iskelet_param=_iskelet.dogrula(aile, {**bilgi["param"], **body.param}))
    return _payload(slug, ad)

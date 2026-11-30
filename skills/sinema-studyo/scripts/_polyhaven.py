#!/usr/bin/env python3
"""Poly Haven CC0 API istemcisi (HDRI, doku, 3B model arama ve indirme).

FilmFactory Faz 3 (P1): Dis kutuphane gerektirmez (saf Python stdlib).
Indirilen her varlik `<film>/01_bible/referans/polyhaven/<tur>/<asset_id>/<dosya>` altina
kaydedilir ve `<film>/08_teslim/rights.json` icindeki `stock` listesine CC0 1.0 olarak islenir.
"""
from __future__ import annotations

from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import tempfile
import urllib.error
import urllib.parse
import urllib.request

import _ortak

API_TABAN = "https://api.polyhaven.com"
SAYFA_TABAN = "https://polyhaven.com/a"
USER_AGENT = "FilmFactory/3.0"
VARSAYILAN_ZAMAN_ASIMI = 30

# Kullanici dostu tekil/cogul tur adlari -> (normalize_tur, api_t_parametresi)
TUR_ESLEME = {
    "hdri": ("hdri", "hdris"),
    "hdris": ("hdri", "hdris"),
    "texture": ("texture", "textures"),
    "textures": ("texture", "textures"),
    "model": ("model", "models"),
    "models": ("model", "models"),
}

_GUVENLI_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")
_COZUNURLUK_YEDEK = ("2k", "1k", "4k", "8k", "16k")


class PolyHavenHatasi(Exception):
    """Poly Haven API erisim, cozumleme veya dosya bulunamama hatasi."""


def _tur_normalize(tur: str) -> tuple[str, str]:
    anahtar = str(tur or "").strip().lower()
    if anahtar not in TUR_ESLEME:
        desteklenen = ", ".join(sorted({"hdri", "texture", "model"}))
        raise ValueError(f"Desteklenmeyen Poly Haven varlik turu: {tur!r} (desteklenen: {desteklenen})")
    return TUR_ESLEME[anahtar]


def guvenli_asset_id(asset_id: str) -> str:
    """Tek segmentli, path traversal icermeyen asset_id dogrulamasi."""
    if not isinstance(asset_id, str):
        raise ValueError(f"Gecersiz asset_id: {asset_id!r}")
    temiz = asset_id.strip()
    if (
        not temiz
        or temiz != asset_id
        or temiz in (".", "..")
        or ".." in temiz
        or "/" in temiz
        or "\\" in temiz
        or "\x00" in temiz
        or not _GUVENLI_ID_RE.fullmatch(temiz)
    ):
        raise ValueError(f"Gecersiz veya guvensiz asset_id: {asset_id!r}")
    return temiz


def _guvenli_dosya_adi(url: str, varsayilan_ad: str) -> str:
    yol = urllib.parse.urlparse(url).path
    ham_ad = urllib.parse.unquote(Path(yol).name) if yol else ""
    ad = ham_ad.strip() or varsayilan_ad
    if ad in (".", "..") or ".." in ad or "/" in ad or "\\" in ad or "\x00" in ad:
        raise ValueError(f"Guvenli olmayan dosya adi: {ad!r}")
    return ad


def _url_guvenli_mi(url: str) -> bool:
    p = urllib.parse.urlparse(str(url or ""))
    return p.scheme in ("https", "http") and bool(p.netloc)


def _getir_bayt(url: str, timeout: int = VARSAYILAN_ZAMAN_ASIMI) -> bytes:
    if not _url_guvenli_mi(url):
        raise PolyHavenHatasi(f"Gecersiz URL: {url!r}")
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
            return resp.read()
    except (urllib.error.URLError, OSError) as exc:
        raise PolyHavenHatasi(f"Poly Haven istegi basarisiz ({url}): {exc}") from exc


def _getir_json(url: str, fetch=None) -> dict:
    try:
        ham = fetch(url) if fetch is not None else _getir_bayt(url)
    except PolyHavenHatasi:
        raise
    except (OSError, ValueError) as exc:
        raise PolyHavenHatasi(f"Poly Haven verisi alinamadi ({url}): {exc}") from exc

    if isinstance(ham, dict):
        return ham
    if isinstance(ham, (bytes, bytearray)):
        ham = ham.decode("utf-8")
    if isinstance(ham, str):
        try:
            veri = json.loads(ham)
        except json.JSONDecodeError as exc:
            raise PolyHavenHatasi(f"Poly Haven JSON bozuk ({url}): {exc}") from exc
        if isinstance(veri, dict):
            return veri
    raise PolyHavenHatasi(f"Poly Haven beklenmeyen yanit bicimi ({url})")


def ara(
    tur: str = "hdri",
    sorgu: str = "",
    kategori: str = "",
    limit: int = 20,
    fetch=None,
) -> list[dict]:
    """Poly Haven katalogunda varlik arar ve indirme sayisina gore sirali dondurur.

    Donus ogeleri:
      {id, ad, tur, kategoriler, etiketler, indirme_sayisi, url}
    """
    norm_tur, api_tur = _tur_normalize(tur)
    url = f"{API_TABAN}/assets?{urllib.parse.urlencode({'t': api_tur})}"
    ham = _getir_json(url, fetch=fetch)

    q = str(sorgu or "").strip().lower()
    kat = str(kategori or "").strip().lower()
    sonuclar = []

    for asset_id, meta in ham.items():
        if not isinstance(meta, dict):
            continue
        ad = str(meta.get("name") or asset_id)
        kategoriler = [str(x) for x in (meta.get("categories") or []) if x]
        etiketler = [str(x) for x in (meta.get("tags") or []) if x]

        if kat and not any(c.lower() == kat for c in kategoriler):
            continue

        if q:
            eslesti = (
                q in str(asset_id).lower()
                or q in ad.lower()
                or any(q in t.lower() for t in etiketler)
                or any(q in c.lower() for c in kategoriler)
            )
            if not eslesti:
                continue

        try:
            indirme = int(meta.get("download_count") or 0)
        except (TypeError, ValueError):
            indirme = 0

        sonuclar.append(
            {
                "id": str(asset_id),
                "ad": ad,
                "tur": norm_tur,
                "kategoriler": kategoriler,
                "etiketler": etiketler,
                "indirme_sayisi": indirme,
                "url": f"{SAYFA_TABAN}/{asset_id}",
            }
        )

    sonuclar.sort(key=lambda x: (-x["indirme_sayisi"], x["id"]))
    if limit is not None:
        return sonuclar[: max(0, int(limit))]
    return sonuclar


def _cozunurluk_sec(dal: dict, istenen: str) -> tuple[str | None, dict | None]:
    if not isinstance(dal, dict) or not dal:
        return None, None
    hedef = str(istenen or "2k").strip().lower()
    # Kucuk-buyuk harf duyarsiz eslesme
    anahtar_harita = {str(k).lower(): k for k in dal}
    if hedef in anahtar_harita and isinstance(dal[anahtar_harita[hedef]], dict):
        gercek = anahtar_harita[hedef]
        return str(gercek), dal[gercek]
    for yedek in _COZUNURLUK_YEDEK:
        if yedek in anahtar_harita and isinstance(dal[anahtar_harita[yedek]], dict):
            gercek = anahtar_harita[yedek]
            return str(gercek), dal[gercek]
    for k, v in dal.items():
        if isinstance(v, dict):
            return str(k), v
    return None, None


def _format_sec(res_dict: dict, oncelik: tuple[str, ...]) -> tuple[str | None, dict | None]:
    if not isinstance(res_dict, dict):
        return None, None
    for fmt in oncelik:
        bilgi = res_dict.get(fmt)
        if isinstance(bilgi, dict) and bilgi.get("url"):
            return fmt, bilgi
    for fmt, bilgi in res_dict.items():
        if isinstance(bilgi, dict) and bilgi.get("url"):
            return str(fmt), bilgi
    return None, None


def dosya_url_bul(
    asset_id: str,
    tur: str = "hdri",
    cozunurluk: str = "2k",
    fetch=None,
) -> dict:
    """`/files/{asset_id}` yanitindan en uygun indirme URL'sini, dosya adini ve formati cikarir."""
    temiz_id = guvenli_asset_id(asset_id)
    norm_tur, _ = _tur_normalize(tur)
    url = f"{API_TABAN}/files/{urllib.parse.quote(temiz_id, safe='')}"
    veri = _getir_json(url, fetch=fetch)

    adaylar: list[tuple[str, tuple[str, ...]]]
    if norm_tur == "hdri":
        adaylar = [("hdri", ("exr", "hdr"))]
    elif norm_tur == "model":
        adaylar = [
            ("gltf", ("gltf", "glb")),
            ("glb", ("glb",)),
            ("blend", ("blend",)),
        ]
    else:  # texture
        adaylar = [
            ("Diffuse", ("png", "jpg", "exr")),
            ("blend", ("blend",)),
            ("gltf", ("gltf", "glb")),
        ]

    for bolum, format_onceligi in adaylar:
        dal = veri.get(bolum)
        secilen_res, res_dict = _cozunurluk_sec(dal, cozunurluk)
        if not res_dict:
            continue
        fmt, bilgi = _format_sec(res_dict, format_onceligi)
        if bilgi and bilgi.get("url"):
            indirme_url = str(bilgi["url"])
            dosya_adi = _guvenli_dosya_adi(indirme_url, f"{temiz_id}_{secilen_res}.{fmt}")
            try:
                boyut = int(bilgi.get("size") or 0)
            except (TypeError, ValueError):
                boyut = 0
            return {
                "asset_id": temiz_id,
                "tur": norm_tur,
                "cozunurluk": secilen_res,
                "format": fmt,
                "url": indirme_url,
                "dosya_adi": dosya_adi,
                "boyut": boyut,
                "md5": str(bilgi.get("md5") or ""),
            }

    raise PolyHavenHatasi(
        f"Poly Haven dosyasi bulunamadi: asset_id={temiz_id!r}, tur={norm_tur!r}, cozunurluk={cozunurluk!r}"
    )


def _atomik_bayt_yaz(hedef: Path, veri: bytes) -> None:
    hedef.parent.mkdir(parents=True, exist_ok=True)
    tmp_yol = None
    try:
        with tempfile.NamedTemporaryFile(mode="wb", dir=hedef.parent, delete=False) as f:
            tmp_yol = f.name
            f.write(veri)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_yol, hedef)
    except BaseException:
        if tmp_yol and os.path.exists(tmp_yol):
            try:
                os.unlink(tmp_yol)
            except OSError:
                pass
        raise


def _haklar_kaydet(film: Path, kayit: dict) -> Path:
    """Kaydi tek sema altinda `08_teslim/rights.json` -> `stock` listesine yazar (kimlik: id + source)."""
    rights_yol = film.joinpath(*_ortak.HAKLAR_YOLU)
    alan = _ortak.HAKLAR_STOK_ALANI
    veri = _ortak.json_oku(rights_yol, {})
    if not isinstance(veri, dict):
        veri = {}
    for ad in _ortak.HAKLAR_ALANLARI:
        if not isinstance(veri.get(ad), list):
            veri[ad] = []
    stok = veri[alan]

    kayit = {**kayit, "file": kayit.get("local_path")}
    for i, mevcut in enumerate(stok):
        if isinstance(mevcut, dict) and mevcut.get("id") == kayit["id"] and mevcut.get("source") == kayit["source"]:
            stok[i] = kayit
            break
    else:
        stok.append(kayit)

    _ortak.json_yaz(rights_yol, veri)
    return rights_yol


def indir(
    film: str | Path,
    asset_id: str,
    tur: str = "hdri",
    cozunurluk: str = "2k",
    fetch=None,
    indirici=None,
) -> dict:
    """Poly Haven varligini indirir ve `<film>/08_teslim/rights.json` (`stock`) icinde CC0 1.0 olarak kaydeder.

    Hedef: `<film>/01_bible/referans/polyhaven/<tur>/<asset_id>/<filename>`
    `indirici` verilirse `indirici(url) -> bytes` olarak cagirilir.
    """
    temiz_id = guvenli_asset_id(asset_id)
    norm_tur, _ = _tur_normalize(tur)
    film_yol = Path(film).resolve()

    bilgi = dosya_url_bul(temiz_id, tur=norm_tur, cozunurluk=cozunurluk, fetch=fetch)
    dosya_adi = _guvenli_dosya_adi(bilgi["url"], bilgi["dosya_adi"])

    taban = (film_yol / "01_bible" / "referans" / "polyhaven" / norm_tur).resolve()
    hedef = (taban / temiz_id / dosya_adi).resolve()
    if not hedef.is_relative_to(taban):
        raise ValueError(f"Guvenli olmayan hedef yolu: {hedef}")

    ham_bayt = indirici(bilgi["url"]) if indirici is not None else _getir_bayt(bilgi["url"])
    if not isinstance(ham_bayt, (bytes, bytearray)):
        raise PolyHavenHatasi("Indirici bytes donmelidir")

    _atomik_bayt_yaz(hedef, bytes(ham_bayt))

    rel_yol = hedef.relative_to(film_yol).as_posix()
    sayfa_url = f"{SAYFA_TABAN}/{temiz_id}"
    zaman = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    rights_kaydi = {
        "id": temiz_id,
        "source": _ortak.HAKLAR_STOK_KAYNAK_POLYHAVEN,
        "license": "CC0 1.0",
        "url": sayfa_url,
        "local_path": rel_yol,
        "commercial_ok": True,
        "downloaded_at": zaman,
    }
    rights_yol = _haklar_kaydet(film_yol, rights_kaydi)

    return {
        "id": temiz_id,
        "tur": norm_tur,
        "cozunurluk": bilgi["cozunurluk"],
        "format": bilgi["format"],
        "url": sayfa_url,
        "download_url": bilgi["url"],
        "dosya_adi": dosya_adi,
        "local_path": rel_yol,
        "dosya_yolu": str(hedef),
        "boyut": len(ham_bayt),
        "license": "CC0 1.0",
        "commercial_ok": True,
        "rights_path": str(rights_yol),
    }

"""`prompt` rolu icin istege bagli OpenAI uyumlu uc (BYOK, saglayicidan bagimsiz).

Ayar yalniz ortam degiskenlerinden okunur; dosyaya, ayara ya da koda yazilmaz:
  FF_PROMPT_BASE_URL   ornek: https://<sunucu>/v1   (sonuna /chat/completions eklenir)
  FF_PROMPT_API_KEY    Bearer anahtari
  FF_PROMPT_MODEL      uctaki model adi
  FF_PROMPT_TIMEOUT_S  istek zaman asimi, varsayilan 600 sn (soguk acilis icin)
Uc degisken birlikte verilmisse bu uc kullanilir; verilmemisse yerel MLX-Serve.

Anahtar hicbir gunluge, hata mesajina ya da JSON ciktisina dusmez: hata metinleri `_maskele` ile temizlenir.
Yonlendirme (HTTP anlamiyla): 303 (ve 301/302) sonucu yeni adreste govdesiz GET ile alir; 307/308 POST'u govdesiyle
korur. Uzun islerde sunucu (or. Modal) zincirleme 303 verebilir: ust sinir EN_FAZLA_YONLENDIRME, toplam sure tek
zaman asimi butcesi icindedir (her istek kalan sureyle sinirli). Anahtar yalniz ayni sema+host'a tasinir.
"""
from __future__ import annotations

import json
import os
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Any

ORTAM_URL = "FF_PROMPT_BASE_URL"
ORTAM_ANAHTAR = "FF_PROMPT_API_KEY"
ORTAM_MODEL = "FF_PROMPT_MODEL"
ORTAM_ZAMAN = "FF_PROMPT_TIMEOUT_S"
BYOK_ID = "openai_uyumlu"
ZORUNLU = (ORTAM_URL, ORTAM_ANAHTAR, ORTAM_MODEL)
VARSAYILAN_ZAMAN_ASIMI_SN = 600.0
EN_FAZLA_YONLENDIRME = 20
YONLENDIRME_KODLARI = (301, 302, 303, 307, 308)
GOVDE_KORUYAN_KODLAR = (307, 308)
HATA_GOVDE_SINIRI = 300


class SaglayiciHatasi(RuntimeError):
    """kod: 2 ayar, 502 uc yaniti, 503 erisim. `mesaj` Turkce ve anahtarsizdir."""

    def __init__(self, kod: int, mesaj: str) -> None:
        super().__init__(mesaj)
        self.kod = kod
        self.mesaj = mesaj


@dataclass(frozen=True)
class UcAyari:
    base_url: str
    model: str
    zaman_asimi: float
    anahtar: str = field(repr=False)

    def __str__(self) -> str:
        return f"OpenAI uyumlu uç ({self.host}, model {self.model})"

    @property
    def host(self) -> str:
        return urllib.parse.urlsplit(self.base_url).netloc


def _zaman_asimi() -> float:
    try:
        deger = float(os.environ.get(ORTAM_ZAMAN, ""))
    except ValueError:
        return VARSAYILAN_ZAMAN_ASIMI_SN
    return deger if deger > 0 else VARSAYILAN_ZAMAN_ASIMI_SN


def ayar() -> UcAyari | None:
    """Uc degisken birlikte doluysa uc ayari, degilse None (yerel MLX-Serve)."""
    degerler = {ad: os.environ.get(ad, "").strip() for ad in ZORUNLU}
    if not all(degerler.values()):
        return None
    url = degerler[ORTAM_URL].rstrip("/")
    if urllib.parse.urlsplit(url).scheme not in ("http", "https") or not urllib.parse.urlsplit(url).netloc:
        raise SaglayiciHatasi(2, f"{ORTAM_URL} http:// ya da https:// ile başlayan bir adres olmalı.")
    return UcAyari(base_url=url, model=degerler[ORTAM_MODEL], zaman_asimi=_zaman_asimi(), anahtar=degerler[ORTAM_ANAHTAR])


def eksik_uyarisi() -> str:
    """Degiskenlerin bir kismi verilmisse hangilerinin eksik oldugu (degerler yazilmaz); hic yoksa ''."""
    dolu = [ad for ad in ZORUNLU if os.environ.get(ad, "").strip()]
    if not dolu or len(dolu) == len(ZORUNLU):
        return ""
    eksik = [ad for ad in ZORUNLU if ad not in dolu]
    return f"OpenAI uyumlu uç için {', '.join(eksik)} eksik; yerel MLX-Serve kullanılıyor."


def _maskele(metin: str, anahtar: str) -> str:
    return metin.replace(anahtar, "***") if anahtar else metin


def _ac(istek: urllib.request.Request, timeout: float):
    """Yonlendirmeyi kendisi izlemeyen acici: 30x HTTPError olarak doner (urllib 303'te POST'u GET'e cevirir)."""
    return urllib.request.build_opener(_YonlendirmeyiIzleme).open(istek, timeout=timeout)


class _YonlendirmeyiIzleme(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):  # noqa: ANN001, D102
        return None


_saat = time.monotonic


def _istek(url: str, veri: bytes | None, anahtar: str | None) -> urllib.request.Request:
    """veri None ise govdesiz GET (303 sonucu), degilse JSON POST."""
    basliklar = {"Accept": "application/json"}
    if veri is not None:
        basliklar["Content-Type"] = "application/json"
    if anahtar:
        basliklar["Authorization"] = f"Bearer {anahtar}"
    return urllib.request.Request(url, data=veri, headers=basliklar, method="GET" if veri is None else "POST")


def _zaman_asimi_hatasi(ayar_: UcAyari) -> SaglayiciHatasi:
    return SaglayiciHatasi(503, f"Prompt sağlayıcısı {ayar_.host} {ayar_.zaman_asimi:g} sn içinde yanıt vermedi "
                                f"(zaman aşımı; soğuk açılış uzun sürebilir, {ORTAM_ZAMAN} ile artırın).")


def _ayni_koken(a: str, b: str) -> bool:
    x, y = urllib.parse.urlsplit(a), urllib.parse.urlsplit(b)
    return (x.scheme, x.netloc) == (y.scheme, y.netloc)


def _http_hatasi(exc: urllib.error.HTTPError, ayar_: UcAyari) -> SaglayiciHatasi:
    try:
        govde = exc.read().decode("utf-8", errors="replace")[:HATA_GOVDE_SINIRI] if exc.fp else ""
    except OSError:
        govde = ""
    kod = 503 if exc.code in (408, 429) or exc.code >= 500 else 502
    return SaglayiciHatasi(kod, _maskele(f"Prompt sağlayıcısı {ayar_.host} HTTP {exc.code} döndürdü: {govde}".strip(),
                                         ayar_.anahtar))


def _gonder(ayar_: UcAyari, veri: bytes) -> bytes:
    hedef = f"{ayar_.base_url}/chat/completions"
    anahtar: str | None = ayar_.anahtar
    govde: bytes | None = veri
    son = _saat() + ayar_.zaman_asimi
    for _ in range(EN_FAZLA_YONLENDIRME + 1):
        kalan = son - _saat()
        if kalan <= 0:
            raise _zaman_asimi_hatasi(ayar_)
        try:
            with _ac(_istek(hedef, govde, anahtar), kalan) as yanit:
                return yanit.read()
        except urllib.error.HTTPError as exc:
            konum = (exc.headers or {}).get("Location") if exc.code in YONLENDIRME_KODLARI else None
            if not konum:
                raise _http_hatasi(exc, ayar_) from None
            yeni = urllib.parse.urljoin(hedef, konum)
            anahtar = anahtar if (anahtar and _ayni_koken(hedef, yeni)) else None
            govde = govde if exc.code in GOVDE_KORUYAN_KODLAR else None
            hedef = yeni
    raise SaglayiciHatasi(502, f"Prompt sağlayıcısı {ayar_.host} {EN_FAZLA_YONLENDIRME} yönlendirmeden sonra yanıt vermedi.")


def sohbet(govde: dict[str, Any], ayar_: UcAyari) -> dict[str, Any]:
    """OpenAI uyumlu /chat/completions cagrisi; govdedeki model uc modeliyle degistirilir."""
    veri = json.dumps({**govde, "model": ayar_.model}).encode("utf-8")
    try:
        ham = _gonder(ayar_, veri)
    except SaglayiciHatasi:
        raise
    except (urllib.error.URLError, OSError) as exc:
        neden = getattr(exc, "reason", exc)
        if isinstance(exc, (TimeoutError, socket.timeout)) or isinstance(neden, (TimeoutError, socket.timeout)):
            raise _zaman_asimi_hatasi(ayar_) from None
        raise SaglayiciHatasi(503, _maskele(f"Prompt sağlayıcısına bağlanılamadı ({ayar_.host}): {neden}. Adresi ve ağ "
                                            "bağlantısını denetleyin ya da FF_PROMPT_* değişkenlerini kaldırıp yerel "
                                            "MLX-Serve'e dönün.", ayar_.anahtar)) from None
    try:
        return json.loads(ham)
    except ValueError:
        raise SaglayiciHatasi(502, f"Prompt sağlayıcısı {ayar_.host} JSON olmayan bir yanıt döndürdü.") from None

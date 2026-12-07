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

import ipaddress
import json
import logging
import math
import os
import re
import socket
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Any

_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

import _bulut_kip  # noqa: E402
import _bulut_kullanim  # noqa: E402

logger = logging.getLogger(__name__)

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


def _anahtar_deseni(anahtar: str) -> "re.Pattern[str]":
    """Anahtarin her karakteri duz ya da JSON `\\uXXXX` (buyuk/kucuk hex) kacisiyla eslesir; '/' icin `\\/` da."""
    parcalar = []
    for c in anahtar:
        secenek = [re.escape(c), f"\\\\+u{ord(c):04x}"]
        if c == "/":
            secenek.append("\\\\+/")
        parcalar.append("(?:" + "|".join(secenek) + ")")
    return re.compile("".join(parcalar), re.IGNORECASE)


def _maskele(metin: str, anahtar: str) -> str:
    """Anahtari duz ya da unicode-kacisli biciminde `***` yapar (kesilmis/ic ice metinlerde de)."""
    return _anahtar_deseni(anahtar).sub("***", metin) if anahtar else metin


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
        govde = _maskele(exc.read(4 * HATA_GOVDE_SINIRI).decode("utf-8", errors="replace"), ayar_.anahtar)[:HATA_GOVDE_SINIRI] if exc.fp else ""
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
            if _yerel_uc_mu(yeni):
                _parca = urllib.parse.urlsplit(yeni)  # kullanici bilgisi (anahtar) mesaja girmesin: yalniz ana makine
                _bulut_kip.yerel_yol_engelle(f"yerel yönlendirme ({_parca.hostname or '?'})")
            anahtar = anahtar if (anahtar and _ayni_koken(hedef, yeni)) else None
            govde = govde if exc.code in GOVDE_KORUYAN_KODLAR else None
            hedef = yeni
    raise SaglayiciHatasi(502, f"Prompt sağlayıcısı {ayar_.host} {EN_FAZLA_YONLENDIRME} yönlendirmeden sonra yanıt vermedi.")


def _yerel_uc_mu(base_url: str) -> bool:
    """127.0.0.1 / localhost / ::1 / 0.0.0.0 uclarini tespit eder; bunlar bulut defterine yazilmaz."""
    host = (urllib.parse.urlsplit(str(base_url or "")).hostname or "").strip().lower()
    if not host:
        return False
    if host in ("localhost", "127.0.0.1", "::1", "0.0.0.0") or host.endswith(".localhost"):
        return True
    try:
        ip = ipaddress.ip_address(host)
        return ip.is_loopback or ip.is_unspecified
    except ValueError:
        return False


def _saglayici_kimligi(ayar_: UcAyari) -> str:
    host = (urllib.parse.urlsplit(ayar_.base_url).hostname or "").strip().lower()
    if host == "generativelanguage.googleapis.com" or host.endswith(".googleapis.com"):
        return "google_ai"
    if host == "modal.com" or host.endswith(".modal.com") or host.endswith(".modal.run"):
        return "modal"
    return BYOK_ID


_MAX_TOKEN = 10**12


def _token_degeri(sozluk: dict[str, Any], *anahtarlar: str) -> tuple[int | None, bool]:
    """(gecerli_deger, gecersiz_veri_goruldu). Asiri tamsayi/Inf/NaN/bool durumunda asla firlatmaz."""
    for ad in anahtarlar:
        if ad not in sozluk or sozluk[ad] is None:
            continue
        v = sozluk[ad]
        if isinstance(v, bool):
            return None, True
        if isinstance(v, int):
            if 0 <= v <= _MAX_TOKEN:
                return v, False
            return None, True
        if isinstance(v, float):
            if math.isfinite(v) and 0.0 <= v <= float(_MAX_TOKEN):
                return int(v), False
            return None, True
        return None, True
    return None, False


def _yanit_maskele(deger: Any, anahtar: str) -> Any:
    """Ayristirilmis yanitin tum metinlerinde (ic ice JSON, bosluklu/kesik dahil) anahtari `***` yapar."""
    if not anahtar:
        return deger
    if isinstance(deger, str):
        return _maskele(deger, anahtar)
    if isinstance(deger, dict):
        return {k: _yanit_maskele(v, anahtar) for k, v in deger.items()}
    if isinstance(deger, list):
        return [_yanit_maskele(v, anahtar) for v in deger]
    return deger


def _usage_cikart(yanit: dict[str, Any], girdi_bayt: int, cikti_bayt: int) -> tuple[dict[str, int | float], str]:
    gecersiz = False
    usage = yanit.get("usage") if isinstance(yanit, dict) else None
    if isinstance(usage, dict):
        girdi, g_bad = _token_degeri(usage, "prompt_tokens", "input_tokens")
        cikti, c_bad = _token_degeri(usage, "completion_tokens", "output_tokens")
        gecersiz = gecersiz or g_bad or c_bad
        if not (g_bad or c_bad) and (girdi is not None or cikti is not None):
            return {
                "token_girdi": girdi or 0,
                "token_cikti": cikti or 0,
                "adet": 1,
            }, "gercek_usage"
    meta = yanit.get("usageMetadata") if isinstance(yanit, dict) else None
    if isinstance(meta, dict):
        girdi, g_bad = _token_degeri(meta, "promptTokenCount")
        cikti, c_bad = _token_degeri(meta, "candidatesTokenCount")
        gecersiz = gecersiz or g_bad or c_bad
        if not (g_bad or c_bad) and (girdi is not None or cikti is not None):
            return {
                "token_girdi": girdi or 0,
                "token_cikti": cikti or 0,
                "adet": 1,
            }, "gercek_usage"
    if gecersiz:
        logger.warning("Prompt saglayici gecersiz/aralik disi usage degeri yok sayildi.")
    return {
        "token_girdi": max(0, girdi_bayt // 4),
        "token_cikti": max(0, cikti_bayt // 4),
        "adet": 1,
    }, "tahmin"


def _kullanim_kaydet(
    ayar_: UcAyari,
    *,
    is_turu: str,
    film: str,
    saglayici: str | None,
    birim: dict[str, int | float],
    kaynak: str,
    basarili: bool,
    hata: str = "",
) -> None:
    if _yerel_uc_mu(ayar_.base_url):
        return
    try:
        _bulut_kullanim.kaydet(
            saglayici=saglayici or _saglayici_kimligi(ayar_),
            model=ayar_.model,
            is_turu=is_turu,
            film=_bulut_kullanim.aktif_film(film),
            birim=birim,
            kaynak=kaynak,
            basarili=basarili,
            hata=hata,
            gizliler=(ayar_.anahtar,),
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Prompt saglayici kullanim kaydi yazilamadi: %s", exc)


def sohbet(
    govde: dict[str, Any],
    ayar_: UcAyari,
    *,
    is_turu: str = "prompt",
    film: str = "",
    saglayici: str | None = None,
) -> dict[str, Any]:
    """OpenAI uyumlu /chat/completions cagrisi; govdedeki model uc modeliyle degistirilir."""
    if _yerel_uc_mu(ayar_.base_url):
        _bulut_kip.yerel_yol_engelle(f"yerel OpenAI uyumlu uç ({ayar_.host})")
    veri = json.dumps({**govde, "model": ayar_.model}).encode("utf-8")
    try:
        ham = _gonder(ayar_, veri)
    except SaglayiciHatasi as err:
        _kullanim_kaydet(
            ayar_,
            is_turu=is_turu,
            film=film,
            saglayici=saglayici,
            birim={"token_girdi": 0, "token_cikti": 0, "saniye": 0.0, "adet": 0},
            kaynak="tahmin",
            basarili=False,
            hata=err.mesaj,
        )
        raise
    except (urllib.error.URLError, OSError) as exc:
        neden = getattr(exc, "reason", exc)
        if isinstance(exc, (TimeoutError, socket.timeout)) or isinstance(neden, (TimeoutError, socket.timeout)):
            err = _zaman_asimi_hatasi(ayar_)
        else:
            err = SaglayiciHatasi(
                503,
                _maskele(
                    f"Prompt sağlayıcısına bağlanılamadı ({ayar_.host}): {neden}. Adresi ve ağ "
                    "bağlantısını denetleyin ya da FF_PROMPT_* değişkenlerini kaldırıp yerel "
                    "MLX-Serve'e dönün.",
                    ayar_.anahtar,
                ),
            )
        _kullanim_kaydet(
            ayar_,
            is_turu=is_turu,
            film=film,
            saglayici=saglayici,
            birim={"token_girdi": 0, "token_cikti": 0, "saniye": 0.0, "adet": 0},
            kaynak="tahmin",
            basarili=False,
            hata=err.mesaj,
        )
        raise err from None
    if ayar_.anahtar:  # istekte kullanilan anahtar yanitta yansirsa (anahtar sonradan degisse bile) hic donmez
        ham = _maskele(ham.decode("utf-8", errors="replace"), ayar_.anahtar).encode("utf-8")
    try:
        yanit = json.loads(ham)
    except ValueError:
        err = SaglayiciHatasi(502, f"Prompt sağlayıcısı {ayar_.host} JSON olmayan bir yanıt döndürdü.")
        _kullanim_kaydet(
            ayar_,
            is_turu=is_turu,
            film=film,
            saglayici=saglayici,
            birim={"token_girdi": 0, "token_cikti": 0, "saniye": 0.0, "adet": 0},
            kaynak="tahmin",
            basarili=False,
            hata=err.mesaj,
        )
        raise err from None
    yanit = _yanit_maskele(yanit, ayar_.anahtar)
    try:
        birim, kaynak = _usage_cikart(yanit, len(veri), len(ham))
        _kullanim_kaydet(
            ayar_,
            is_turu=is_turu,
            film=film,
            saglayici=saglayici,
            birim=birim,
            kaynak=kaynak,
            basarili=True,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("Prompt saglayici kullanim okuma/kaydi atlandi: %s", exc)
    return yanit

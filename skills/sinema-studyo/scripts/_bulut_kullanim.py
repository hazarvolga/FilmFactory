#!/usr/bin/env python3
"""Bulut kredileri, fiyat tablosu ve harcama defteri tek kaynak modulu (PAKET KR-1).

Veri dosyalari kullanici dizininde (~/.filmfactory/) 0600 izinle saklanir; depoya kisisel bilgi,
API anahtari, fatura hesap numarasi veya proje/musteri adi yazilmaz:
  - kullanim.jsonl : append-only harcama defteri (_ortak.dosya_kilidi ile kilitli)
  - fiyatlar.json  : istege bagli birim fiyat tablosu (yoksa bos iskelet {"fiyatlar": {}})
  - krediler.json  : saglayici baslangic kredisi, para birimi ve donem (tek_sefer | aylik)

Defter yazim hatasi asil bulut/yerel isini asla bozmaz; yalniz logging.warning yazar.
"""
from __future__ import annotations

import contextlib
import contextvars
import datetime as dt
import json
import logging
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterable
from pathlib import Path
from typing import Any

_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

import _ortak  # noqa: E402

logger = logging.getLogger(__name__)

_ORIJINAL_SUBPROCESS_RUN = subprocess.run
_ORIJINAL_WHICH = shutil.which

IS_TURLERI: tuple[str, ...] = ("hikaye", "prompt", "video", "gorsel", "ses", "muzik")
DONEMLER: tuple[str, ...] = ("tek_sefer", "aylik")
KAYNAKLAR: tuple[str, ...] = ("gercek_usage", "tahmin")
ESIK_ORAN = 0.20
SON_KAYIT_SINIR = 20

VARSAYILAN_FIYATLAR: dict[str, Any] = {"fiyatlar": {}}
VARSAYILAN_KREDILER: dict[str, Any] = {"krediler": {}}

TAHMINI_NOTU = (
    "Tüm harcama ve kalan bakiye değerleri yerel defterden hesaplanan tahmini tutarlardır; "
    "kesin bakiye için sağlayıcı konsolunu kontrol edin. Düşük kredi uyarısı yerel veya bulut işlerini engellemez."
)

SAGLAYICI_META: dict[str, dict[str, str | None]] = {
    "google_ai": {
        "ad": "Google AI Studio (Gemini & Omni Flash)",
        "varsayilan_para_birimi": "USD",
        "konsol_url": "https://aistudio.google.com/usage",
        "ek_konsol_url": "https://console.cloud.google.com/billing",
    },
    "minimax_h3": {
        "ad": "MiniMax H3 / Hailuo API",
        "varsayilan_para_birimi": "USD",
        "konsol_url": "https://platform.minimax.io/",
        "ek_konsol_url": None,
    },
    "colab_a100": {
        "ad": "Google Colab A100 (SeedVR2-3B 4K)",
        "varsayilan_para_birimi": "BIRIM",
        "konsol_url": "https://colab.research.google.com/",
        "ek_konsol_url": "https://console.cloud.google.com/billing",
    },
    "meshy_3d": {
        "ad": "Meshy 3D API",
        "varsayilan_para_birimi": "USD",
        "konsol_url": "https://www.meshy.ai/",
        "ek_konsol_url": None,
    },
    "elevenlabs": {
        "ad": "ElevenLabs",
        "varsayilan_para_birimi": "USD",
        "konsol_url": "https://elevenlabs.io/",
        "ek_konsol_url": None,
    },
    "fal_ai": {
        "ad": "fal.ai",
        "varsayilan_para_birimi": "USD",
        "konsol_url": "https://fal.ai/dashboard",
        "ek_konsol_url": None,
    },
    "higgsfield": {
        "ad": "Higgsfield AI",
        "varsayilan_para_birimi": "USD",
        "konsol_url": "https://cloud.higgsfield.ai/",
        "ek_konsol_url": None,
    },
    "openai_uyumlu": {
        "ad": "OpenAI uyumlu uç (BYOK)",
        "varsayilan_para_birimi": "USD",
        "konsol_url": "https://modal.com/settings/usage",
        "ek_konsol_url": None,
    },
    "modal": {
        "ad": "Modal",
        "varsayilan_para_birimi": "USD",
        "konsol_url": "https://modal.com/settings/usage",
        "ek_konsol_url": None,
    },
}
GECERLI_SAGLAYICILAR: frozenset[str] = frozenset(SAGLAYICI_META.keys())

KONSOL_BAGLANTILARI: list[dict[str, str]] = [
    {"id": "aistudio_usage", "ad": "Google AI Studio Kullanım", "url": "https://aistudio.google.com/usage"},
    {"id": "cloud_billing", "ad": "Google Cloud Billing", "url": "https://console.cloud.google.com/billing"},
    {"id": "modal_usage", "ad": "Modal Kullanım", "url": "https://modal.com/settings/usage"},
    {"id": "colab", "ad": "Google Colab", "url": "https://colab.research.google.com/"},
    {"id": "minimax", "ad": "MiniMax Platform", "url": "https://platform.minimax.io/"},
    {"id": "fal_ai", "ad": "fal.ai Panel", "url": "https://fal.ai/dashboard"},
    {"id": "elevenlabs", "ad": "ElevenLabs", "url": "https://elevenlabs.io/"},
    {"id": "meshy_3d", "ad": "Meshy 3D", "url": "https://www.meshy.ai/"},
    {"id": "higgsfield", "ad": "Higgsfield AI", "url": "https://cloud.higgsfield.ai/"},
]

_ANSI_RE = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")
_MAX_SAYI = 10**12
_GIZLI_DESENLER: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"AIza[0-9A-Za-z_-]{10,}"), "***"),
    (re.compile(r"\bsk-[0-9A-Za-z_-]{10,}"), "***"),
    (re.compile(r"\b(Bearer|Key)\s+[0-9A-Za-z._-]{8,}", re.IGNORECASE), r"\1 ***"),
    (re.compile(r"([?&](?:api_?key|key|token)=)[^&\s]+", re.IGNORECASE), r"\1***"),
    (
        re.compile(r"((?:x-goog-api-key|xi-api-key|hf-api-key|authorization)\s*[:=]\s*)\S+", re.IGNORECASE),
        r"\1***",
    ),
    (re.compile(r"\bbillingAccounts/[0-9A-Za-z._-]+", re.IGNORECASE), "billingAccounts/***"),
    (re.compile(r"\bprojects/[0-9A-Za-z._-]+", re.IGNORECASE), "projects/***"),
    (re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"), "***@***"),
)
_GIZLI_TESPIT_RE = re.compile(
    r"(?:AIza[0-9A-Za-z_-]{8,}|\bsk-[0-9A-Za-z_-]{8,}|\bBearer\s+\S+|\bapi[_-]?key\b|\bsecret[_-]?key\b"
    r"|\bprivate[_-]?key\b|\baccess[_-]?token\b|\bbilling[_-]?account\b|\bbillingAccounts/|\bpassword\b"
    r"|[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,})",
    re.IGNORECASE,
)
IZINLI_HATA_SINIFLARI: frozenset[str] = frozenset(
    {
        "http_400",
        "http_401",
        "http_403",
        "http_404",
        "http_408",
        "http_429",
        "http_4xx",
        "http_5xx",
        "zaman_asimi",
        "ag_hatasi",
        "yanit_hatasi",
        "yapilandirma_hatasi",
        "islem_hatasi",
    }
)
_HTTP_KOD_RE = re.compile(r"\bHTTP\s+(\d{3})\b", re.IGNORECASE)
_COLAB_HESAP_SATIR_RE = re.compile(
    r"^\s*(?:account|user|email|e-?posta|hesap|kullanici|kullanıcı)\s*:",
    re.IGNORECASE,
)
_COLAB_SAYI_RE = re.compile(r"(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:[.,]\d+)?)")
_COLAB_BAKIYE_RE = re.compile(
    r"\b(?:compute\s*units?(?:\s*(?:balance|remaining))?|balance|remaining|bakiye|kalan)\b",
    re.IGNORECASE,
)
_COLAB_TUKETIM_RE = re.compile(r"\b(?:burn\s*rate|consumption\s*rate|rate|t[uü]ketim)\b", re.IGNORECASE)
_COLAB_OTURUM_RE = re.compile(r"\b(?:active\s*sessions?|sessions?|oturum(?:lar)?)\b", re.IGNORECASE)
_COLAB_HIZ_RE = re.compile(
    r"(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:[.,]\d+)?)\s*(?:/\s*(?:hr|h|hour|sa|saat)|units?\s*/\s*(?:hr|h|sa))?",
    re.IGNORECASE,
)
_AKTIF_FILM: contextvars.ContextVar[str] = contextvars.ContextVar("ff_aktif_film", default="")
IZINLI_TAHMINI_NOTLARI: frozenset[str] = frozenset(
    {
        "ffprobe ölçülemedi; istenen süre kullanıldı",
    }
)
TARIFE_PARA_BIRIMI_HATASI = "tarife kalemleri aynı para biriminde olmalı"
_YASAKLI_ANAHTAR_ADLARI = frozenset(
    {
        "__proto__",
        "constructor",
        "prototype",
        "api_key",
        "apikey",
        "secret",
        "token",
        "password",
        "authorization",
        "bearer",
        "cookie",
        "private_key",
        "billing_account",
        "fatura_no",
        "hesap_no",
    }
)


def _kullanici_dizin() -> Path:
    """Her cagrida dinamik Path.home() / '.filmfactory' cozer (modul yuklemesinde donmaz)."""
    return Path.home() / ".filmfactory"


def kullanim_yolu() -> Path:
    return _kullanici_dizin() / "kullanim.jsonl"


def fiyatlar_yolu() -> Path:
    return _kullanici_dizin() / "fiyatlar.json"


def krediler_yolu() -> Path:
    return _kullanici_dizin() / "krediler.json"


def _gercek_ev_dizin() -> Path | None:
    try:
        import pwd

        return Path(pwd.getpwuid(os.getuid()).pw_dir).resolve()
    except Exception:  # noqa: BLE001
        return None


def _test_gercek_ev_korumasi(dizin: Path) -> bool:
    """pytest altinda HOME izole edilmemis eski testler gercek ~/.filmfactory'ye yazmasin."""
    if "PYTEST_CURRENT_TEST" not in os.environ:
        return False
    gercek_ev = _gercek_ev_dizin()
    if gercek_ev is None:
        return False
    try:
        return dizin.resolve() == (gercek_ev / ".filmfactory").resolve()
    except OSError:
        return False


def _gecici_yol_mu(yol: str) -> bool:
    try:
        p = Path(yol).resolve()
        tmp_kok = Path(tempfile.gettempdir()).resolve()
        if p == tmp_kok or tmp_kok in p.parents:
            return True
        if str(p).startswith(("/tmp/", "/private/tmp/", "/var/folders/", "/private/var/folders/")):
            return True
        ev = Path.home().resolve()
        gercek_ev = _gercek_ev_dizin()
        if gercek_ev is not None and ev != gercek_ev and (p == ev or ev in p.parents):
            return True
    except OSError:
        return False
    return False


def _sayi(deger: Any) -> float:
    if isinstance(deger, bool) or not isinstance(deger, (int, float)):
        return 0.0
    if isinstance(deger, int):
        if deger < 0 or deger > _MAX_SAYI:
            return 0.0
        return float(deger)
    if not math.isfinite(deger) or deger < 0.0 or deger > float(_MAX_SAYI):
        return 0.0
    return float(deger)


def _tam_sayi(deger: Any) -> int:
    if isinstance(deger, bool) or not isinstance(deger, (int, float)):
        return 0
    if isinstance(deger, int):
        return deger if 0 <= deger <= _MAX_SAYI else 0
    if not math.isfinite(deger) or deger < 0.0 or deger > float(_MAX_SAYI):
        return 0
    return int(round(deger))


def _gecerli_oran(deger: Any) -> float | None:
    if deger is None or isinstance(deger, bool) or not isinstance(deger, (int, float)):
        return None
    if isinstance(deger, int):
        return float(deger) if 0 <= deger <= _MAX_SAYI else None
    if math.isfinite(deger) and 0.0 <= deger <= float(_MAX_SAYI):
        return float(deger)
    return None


def hata_siniflandir(hata: Any = "", *, http_kod: int | None = None) -> str:
    """Ham hata metnini veya istisnayi yalniz izinli kisa sinif koduna cevirir (serbest metin/hesap/eposta gecirmez)."""
    kod = http_kod
    if kod is None and hasattr(hata, "code") and isinstance(getattr(hata, "code", None), int):
        kod = int(hata.code)
    metin = str(hata or "").strip()
    if kod is None and metin in IZINLI_HATA_SINIFLARI:
        return metin
    if kod is None and not metin:
        return ""
    if kod is None and metin:
        m = _HTTP_KOD_RE.search(metin)
        if m:
            kod = int(m.group(1))
    if kod is not None:
        if kod in (400, 401, 403, 404, 408, 429):
            return f"http_{kod}"
        if 400 <= kod < 500:
            return "http_4xx"
        if 500 <= kod < 600:
            return "http_5xx"
    if isinstance(hata, TimeoutError):
        return "zaman_asimi"
    low = metin.casefold()
    if any(k in low for k in ("zaman asimi", "zaman aşımı", "timeout", "timed out")):
        return "zaman_asimi"
    if isinstance(hata, OSError) or any(
        k in low for k in ("baglanilamadi", "bağlanılamadı", "ag baglanti", "ağ bağlantı", "connection", "refused", "dns", "network")
    ):
        return "ag_hatasi"
    if any(k in low for k in ("anahtar", "api_key", "bolge", "lisans", "desteklenmeyen", "yapilandirma", "eksik")):
        return "yapilandirma_hatasi"
    if isinstance(hata, ValueError) or any(
        k in low for k in ("json", "yanit", "yanıt", "video yok", "url alinamadi", "file_id", "yonlendirme", "yönlendirme")
    ):
        return "yanit_hatasi"
    return "islem_hatasi"


def _varsayilan_para_birimi(saglayici: str) -> str:
    meta = SAGLAYICI_META.get(saglayici)
    if meta and meta.get("varsayilan_para_birimi"):
        return str(meta["varsayilan_para_birimi"])
    return "USD"


def gizli_anahtar_icerir_mi(metin: str) -> bool:
    s = str(metin or "").strip()
    if not s:
        return False
    if s.casefold() in _YASAKLI_ANAHTAR_ADLARI:
        return True
    return bool(_GIZLI_TESPIT_RE.search(s))


def _gizli_temizle(metin: str, gizliler: Iterable[str] = (), sinir: int = 240) -> str:
    s = re.sub(r"[\r\n\t]+", " ", str(metin or "")).strip()
    for gizli in gizliler:
        g = str(gizli or "").strip()
        if g:
            s = s.replace(g, "***")
    for desen, yerine in _GIZLI_DESENLER:
        s = desen.sub(yerine, s)
    if len(s) > sinir:
        s = s[: sinir - 3].rstrip() + "..."
    return s


def _film_slug(film: Any) -> str:
    if film is None:
        return ""
    if isinstance(film, Path):
        return film.name.strip()
    s = str(film).strip()
    if not s:
        return ""
    if "/" in s or "\\" in s:
        return Path(s).name.strip()
    return s


def aktif_film(film: str | Path | None = "") -> str:
    """Film baglamini cozer: acik film argumani > ContextVar > FF_AKTIF_FILM ortam degiskeni."""
    for aday in (film, _AKTIF_FILM.get(), os.environ.get("FF_AKTIF_FILM", "")):
        slug = _film_slug(aday)
        if slug:
            return slug
    return ""


@contextlib.contextmanager
def film_baglami(film: str | Path | None):
    """BYOK metin/hikaye/prompt cagri zincirinde film slug'ini ContextVar uzerinden tasir."""
    slug = _film_slug(film)
    if not slug:
        yield ""
        return
    token = _AKTIF_FILM.set(slug)
    try:
        yield slug
    finally:
        _AKTIF_FILM.reset(token)


def _birim_normalle(birim: dict[str, Any] | None) -> dict[str, int | float]:
    """Yalniz gercekten saglanan birim alanlarini korur; gonderilmeyen/bilinmeyen sureyi uydurmaz."""
    b = birim if isinstance(birim, dict) else {}
    out: dict[str, int | float] = {}
    for alan in ("token_girdi", "token_cikti", "adet"):
        if alan in b and b[alan] is not None:
            out[alan] = _tam_sayi(b[alan])
    if "saniye" in b and b["saniye"] is not None:
        out["saniye"] = round(_sayi(b["saniye"]), 4)
    return out


def _atomik_json_yaz_0600_kilitsiz(yol: Path, veri: dict[str, Any]) -> None:
    yol = Path(yol)
    yol.parent.mkdir(parents=True, exist_ok=True)
    metin = json.dumps(veri, ensure_ascii=False, indent=2) + "\n"
    tmp_yol: str | None = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", dir=yol.parent, delete=False, encoding="utf-8") as f:
            tmp_yol = f.name
            os.chmod(tmp_yol, 0o600)
            f.write(metin)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp_yol, yol)  # izinler gecici dosyada (0600) ayarlandi; yayimlandiktan sonra hata noktasi birakilmaz
    except BaseException:
        if tmp_yol and os.path.exists(tmp_yol):
            try:
                os.unlink(tmp_yol)
            except OSError:
                pass
        raise


def _atomik_json_yaz_0600(yol: Path, veri: dict[str, Any]) -> None:
    yol = Path(yol)
    with _ortak.dosya_kilidi(yol):
        _atomik_json_yaz_0600_kilitsiz(yol, veri)


def _fiyat_girisi_temizle(girdi: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    pb = str(girdi.get("para_birimi") or "").strip().upper()
    if pb:
        out["para_birimi"] = pb
    for alan in ("token_girdi_1m", "token_cikti_1m", "saniye", "adet"):
        v = _gecerli_oran(girdi.get(alan))
        if v is not None:
            out[alan] = v
    if isinstance(girdi.get("modeller"), dict):
        modeller: dict[str, dict[str, Any]] = {}
        for m_ad, m_val in girdi["modeller"].items():
            if isinstance(m_ad, str) and m_ad.strip() and isinstance(m_val, dict):
                m_temiz = _fiyat_girisi_temizle({k: v for k, v in m_val.items() if k != "modeller"})
                if m_temiz:
                    modeller[m_ad.strip()] = m_temiz
        if modeller:
            out["modeller"] = modeller
    return out


def _fiyat_dosyasi_oku_yol(yol: Path) -> dict[str, Any]:
    if not yol.is_file():
        return {"fiyatlar": {}}
    try:
        ham = json.loads(yol.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"fiyatlar": {}}
    if not isinstance(ham, dict):
        return {"fiyatlar": {}}
    ic = ham.get("fiyatlar") if isinstance(ham.get("fiyatlar"), dict) else ham
    temiz: dict[str, dict[str, Any]] = {}
    for pid, val in ic.items():
        if isinstance(pid, str) and pid != "fiyatlar" and isinstance(val, dict):
            g = _fiyat_girisi_temizle(val)
            if g:
                temiz[pid] = g
    return {"fiyatlar": temiz}


def fiyat_dosyasi_oku() -> dict[str, Any]:
    """~/.filmfactory/fiyatlar.json dosyasini okur; yoksa bos iskelet {'fiyatlar': {}} doner."""
    return _fiyat_dosyasi_oku_yol(fiyatlar_yolu())


def fiyatlar_oku() -> dict[str, dict[str, Any]]:
    _bekleyen_islemi_tamamla()
    return dict(fiyat_dosyasi_oku().get("fiyatlar") or {})


_SKALER_FIYAT_ALANLARI = ("para_birimi", "token_girdi_1m", "token_cikti_1m", "saniye", "adet")


def _fiyat_para_birimi_denetle(pid: str, giris: dict[str, Any]) -> None:
    """Bir saglayici altindaki tum model tarifelerinin saglayici para birimiyle uyumlu olmasini zorunlu kilar."""
    modeller = giris.get("modeller")
    if not isinstance(modeller, dict) or not modeller:
        return
    sag_pb = str(giris.get("para_birimi") or "").strip().upper() or _varsayilan_para_birimi(pid)
    for mod_val in modeller.values():
        if not isinstance(mod_val, dict):
            continue
        mod_pb = str(mod_val.get("para_birimi") or "").strip().upper()
        if mod_pb and mod_pb != sag_pb:
            raise ValueError(TARIFE_PARA_BIRIMI_HATASI)


def _fiyat_tablo_birlestir(
    mevcut: dict[str, dict[str, Any]],
    fiyatlar: dict[str, dict[str, Any]],
    *,
    birlestir: bool = False,
) -> dict[str, dict[str, Any]]:
    tablo = {k: dict(v) for k, v in mevcut.items()} if birlestir else {}
    for pid, val in (fiyatlar or {}).items():
        if not isinstance(pid, str) or not isinstance(val, dict):
            continue
        eski = tablo.get(pid) if isinstance(tablo.get(pid), dict) else {}
        yeni = _fiyat_girisi_temizle(val)
        if birlestir:
            skaler_geldi = any(alan in val for alan in _SKALER_FIYAT_ALANLARI)
            if not skaler_geldi:
                for alan in _SKALER_FIYAT_ALANLARI:
                    if alan in eski and alan not in yeni:
                        yeni[alan] = eski[alan]
            if "modeller" not in val and isinstance(eski.get("modeller"), dict):
                yeni["modeller"] = dict(eski["modeller"])
        _fiyat_para_birimi_denetle(pid, yeni)
        tablo[pid] = yeni
    return tablo


def fiyat_tarife_dogrula(fiyatlar: dict[str, dict[str, Any]], *, birlestir: bool = True) -> None:
    """Yazim oncesi mevcut fiyatlar.json ile birlesecek nihai tabloda para birimi celiskisi olup olmadigini denetler."""
    mevcut = fiyatlar_oku() if birlestir else {}
    _fiyat_tablo_birlestir(mevcut, fiyatlar, birlestir=birlestir)


def fiyatlar_yaz(fiyatlar: dict[str, dict[str, Any]], *, birlestir: bool = False) -> dict[str, dict[str, Any]]:
    _, fiyat_tablo = kredi_fiyat_birlikte_yaz(None, fiyatlar, birlestir=birlestir)
    return fiyat_tablo


def _kredi_girisi_temizle(pid: str, girdi: dict[str, Any]) -> dict[str, Any]:
    baslangic = _sayi(girdi.get("baslangic_kredisi"))
    pb = str(girdi.get("para_birimi") or "").strip().upper() or _varsayilan_para_birimi(pid)
    donem = str(girdi.get("donem") or "").strip()
    if donem not in DONEMLER:
        donem = "tek_sefer"
    return {
        "baslangic_kredisi": round(baslangic, 6),
        "para_birimi": pb,
        "donem": donem,
    }


def _kredi_dosyasi_oku_yol(yol: Path) -> dict[str, Any]:
    if not yol.is_file():
        return {"krediler": {}}
    try:
        ham = json.loads(yol.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"krediler": {}}
    if not isinstance(ham, dict):
        return {"krediler": {}}
    ic = ham.get("krediler") if isinstance(ham.get("krediler"), dict) else ham
    temiz: dict[str, dict[str, Any]] = {}
    for pid, val in ic.items():
        if isinstance(pid, str) and pid != "krediler" and isinstance(val, dict):
            temiz[pid] = _kredi_girisi_temizle(pid, val)
    return {"krediler": temiz}


def kredi_dosyasi_oku() -> dict[str, Any]:
    """~/.filmfactory/krediler.json dosyasini okur; yoksa {'krediler': {}} doner."""
    return _kredi_dosyasi_oku_yol(krediler_yolu())


def krediler_oku() -> dict[str, dict[str, Any]]:
    _bekleyen_islemi_tamamla()
    return dict(kredi_dosyasi_oku().get("krediler") or {})


def krediler_yaz(krediler: dict[str, dict[str, Any]], *, birlestir: bool = False) -> dict[str, dict[str, Any]]:
    kredi_tablo, _ = kredi_fiyat_birlikte_yaz(krediler or {}, None, birlestir=birlestir)
    return kredi_tablo


def _json_hazirla_0600(yol: Path, veri: dict[str, Any]) -> str:
    """Gecici dosyayi tam yazar, izinleri ayarlar ve fsync eder; hedef dosyaya DOKUNMAZ. Gecici yolu doner."""
    yol = Path(yol)
    yol.parent.mkdir(parents=True, exist_ok=True)
    metin = json.dumps(veri, ensure_ascii=False, indent=2) + "\n"
    tmp_yol: str | None = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", dir=yol.parent, delete=False, encoding="utf-8") as f:
            tmp_yol = f.name
            os.chmod(tmp_yol, 0o600)
            f.write(metin)
            f.flush()
            os.fsync(f.fileno())
        return tmp_yol
    except BaseException:
        if tmp_yol and os.path.exists(tmp_yol):
            try:
                os.unlink(tmp_yol)
            except OSError:
                pass
        raise


def _gecici_sil(*yollar: str | None) -> None:
    for y in yollar:
        if y and os.path.exists(y):
            try:
                os.unlink(y)
            except OSError:
                pass


def _txn_yolu() -> Path:
    return krediler_yolu().with_name("kredi_fiyat.txn")


class NiyetKaydiBozuk(RuntimeError):
    """kredi_fiyat.txn dogrulanamadi; kayit KORUNUR, hicbir hedef dosyaya dokunulmaz."""


def _txn_kayit_dogrula(ham: Any) -> list[tuple[str, Path]]:
    """(gecici_yol, hedef) ciftlerini doner; yapi/yollar gecersizse NiyetKaydiBozuk firlatir."""
    if not isinstance(ham, dict) or not ({"kredi_tmp", "fiyat_tmp"} <= set(ham)):
        raise NiyetKaydiBozuk("kredi_fiyat.txn eksik ya da bozuk; elle incelenmeli (kayit korundu)")
    ciftler: list[tuple[str, Path]] = []
    for anahtar, hedef in (("kredi_tmp", krediler_yolu()), ("fiyat_tmp", fiyatlar_yolu())):
        tmp = ham[anahtar]
        if tmp is None:
            continue
        yol = Path(tmp) if isinstance(tmp, str) and tmp else None
        if yol is None or yol.parent != Path(hedef).parent or not yol.name.startswith("tmp") or yol.name == Path(hedef).name:
            raise NiyetKaydiBozuk("kredi_fiyat.txn gecersiz gecici yol iceriyor; elle incelenmeli (kayit korundu)")
        ciftler.append((str(yol), Path(hedef)))
    if not ciftler:
        raise NiyetKaydiBozuk("kredi_fiyat.txn bos islem iceriyor; elle incelenmeli (kayit korundu)")
    return ciftler


def _txn_kurtar_kilitli() -> None:
    """Fiyat+kredi kilitleri TUTULURKEN cagrilir. Niyet kaydi (commit noktasi) varsa iki rename'i ileri sararak tamamlar.

    Kayit once DOGRULANIR; okunamaz/bozuk/gecersiz ise kayit silinmez, NiyetKaydiBozuk (ya da OSError) yukari gider
    ve hicbir hedefe dokunulmaz. Idempotent: gecici dosya yoksa o rename zaten uygulanmistir.
    """
    txn = _txn_yolu()
    try:
        metin = txn.read_text(encoding="utf-8")
    except FileNotFoundError:
        return
    try:
        ham = json.loads(metin)
    except ValueError as exc:
        raise NiyetKaydiBozuk("kredi_fiyat.txn okunamadi; elle incelenmeli (kayit korundu)") from exc
    for tmp, hedef in _txn_kayit_dogrula(ham):
        if os.path.exists(tmp):
            os.replace(tmp, hedef)
    try:
        txn.unlink()
    except FileNotFoundError:
        pass


def _bekleyen_islemi_tamamla() -> None:
    """Kilitsiz okuyucular icin ucuz kontrol: niyet kaydi varsa kilitler altinda ileri sar."""
    if not _txn_yolu().exists():
        return
    with _ortak.dosya_kilidi(fiyatlar_yolu()), _ortak.dosya_kilidi(krediler_yolu()):
        _txn_kurtar_kilitli()


def kredi_fiyat_anlik_goruntu() -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    """Kredi ve fiyat tablolarini yazicilarla ayni kilit ciftiyle (fiyat -> kredi) okur; yarim uygulanmis cift gormez."""
    fiyat_yol = fiyatlar_yolu()
    kredi_yol = krediler_yolu()
    with _ortak.dosya_kilidi(fiyat_yol), _ortak.dosya_kilidi(kredi_yol):
        _txn_kurtar_kilitli()
        return dict(_kredi_dosyasi_oku_yol(kredi_yol).get("krediler") or {}), dict(
            _fiyat_dosyasi_oku_yol(fiyat_yol).get("fiyatlar") or {}
        )


def kredi_fiyat_birlikte_yaz(
    krediler: dict[str, dict[str, Any]] | None,
    fiyatlar: dict[str, dict[str, Any]] | None,
    *,
    birlestir: bool = True,
) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    """Kredi ve fiyat tablolarini TEK kilit cifti altinda dogrular ve kesintiye dayanikli yazar (yaz-oncesi niyet kaydi).

    1. Kilit sirasi sabit: fiyatlar -> krediler (okuyucular da ayni). Onceki yarim islem varsa once ileri sarilir.
    2. Nihai tablolar kilit altinda hesaplanir; hata varsa hicbir dosyaya dokunulmaz.
    3. Iki gecici dosya tam yazilip fsync edilir (ENOSPC/EIO burada biter, hedefler degismez).
    4. Niyet kaydi atomik yazilir: COMMIT NOKTASI. Bundan sonra islem, surec kesilse ya da bir rename hata verse bile,
       sonraki herhangi bir kilitli erisimde ileri sarilarak tamamlanir (hicbir zaman karisik cift kalmaz).
    5. Rename'ler uygulanir; gecici hata ayni istekte bir kez daha denenir, kalici hatada istisna yukari gider
       (kayit durur, sonraki erisim tamamlar).
    """
    fiyat_yol = fiyatlar_yolu()
    kredi_yol = krediler_yolu()
    with _ortak.dosya_kilidi(fiyat_yol), _ortak.dosya_kilidi(kredi_yol):
        _txn_kurtar_kilitli()
        mevcut_fiyat = dict(_fiyat_dosyasi_oku_yol(fiyat_yol).get("fiyatlar") or {}) if birlestir else {}
        fiyat_tablo = (
            _fiyat_tablo_birlestir(mevcut_fiyat, fiyatlar, birlestir=birlestir) if fiyatlar is not None else mevcut_fiyat
        )
        kredi_tablo = dict(_kredi_dosyasi_oku_yol(kredi_yol).get("krediler") or {}) if birlestir else {}
        if krediler is not None:
            for pid, val in krediler.items():
                if isinstance(pid, str) and isinstance(val, dict):
                    kredi_tablo[pid] = _kredi_girisi_temizle(pid, val)

        kredi_tmp: str | None = None
        fiyat_tmp: str | None = None
        try:
            if krediler is not None:
                kredi_tmp = _json_hazirla_0600(kredi_yol, {"krediler": kredi_tablo})
            if fiyatlar is not None:
                fiyat_tmp = _json_hazirla_0600(fiyat_yol, {"fiyatlar": fiyat_tablo})
            _atomik_json_yaz_0600_kilitsiz(_txn_yolu(), {"kredi_tmp": kredi_tmp, "fiyat_tmp": fiyat_tmp})
            try:
                _txn_kurtar_kilitli()
            except OSError:
                _txn_kurtar_kilitli()
        finally:
            if not _txn_yolu().exists():  # kayit yayimlanmadiysa (ya da tamamlandiysa) gecici artik kalmaz
                _gecici_sil(kredi_tmp, fiyat_tmp)
    return kredi_tablo, fiyat_tablo


def maliyet_hesapla(
    saglayici: str,
    model: str = "",
    birim: dict[str, Any] | None = None,
    fiyatlar: dict[str, Any] | None = None,
) -> tuple[float, str]:
    """Token (1M basina) ve saniye/adet birimlerinden tahmini maliyet ve para birimini hesaplar.

    Model duzeyi fiyat (fiyatlar[saglayici]['modeller'][model]) saglayici duzeyini alan bazinda ezer.
    """
    if fiyatlar is None:
        tablo = fiyatlar_oku()
    elif isinstance(fiyatlar, dict) and isinstance(fiyatlar.get("fiyatlar"), dict):
        tablo = fiyatlar["fiyatlar"]
    elif isinstance(fiyatlar, dict):
        tablo = fiyatlar
    else:
        tablo = {}

    sag_fiyat = tablo.get(saglayici) if isinstance(tablo.get(saglayici), dict) else {}
    modeller = sag_fiyat.get("modeller") if isinstance(sag_fiyat.get("modeller"), dict) else {}
    mod_fiyat = modeller.get(model) if (model and isinstance(modeller.get(model), dict)) else {}

    sag_pb = str(sag_fiyat.get("para_birimi") or "").strip().upper() or _varsayilan_para_birimi(saglayici)
    mod_pb = str(mod_fiyat.get("para_birimi") or "").strip().upper()
    farkli_pb = bool(mod_fiyat and mod_pb and mod_pb != sag_pb)

    def _oran(alan: str) -> float:
        kaynaklar = (mod_fiyat,) if farkli_pb else (mod_fiyat, sag_fiyat)
        for kaynak in kaynaklar:
            v = _gecerli_oran(kaynak.get(alan))
            if v is not None:
                return v
        return 0.0

    para_birimi = mod_pb if farkli_pb else (mod_pb or sag_pb)

    b = _birim_normalle(birim)
    maliyet = (
        (float(b.get("token_girdi", 0)) / 1_000_000.0) * _oran("token_girdi_1m")
        + (float(b.get("token_cikti", 0)) / 1_000_000.0) * _oran("token_cikti_1m")
        + float(b.get("saniye", 0.0)) * _oran("saniye")
        + float(b.get("adet", 0)) * _oran("adet")
    )
    return round(max(0.0, maliyet), 6), para_birimi


def kaydet(
    *,
    saglayici: str,
    model: str = "",
    is_turu: str = "prompt",
    film: str | Path = "",
    birim: dict[str, Any] | None = None,
    tahmini_maliyet: float | None = None,
    para_birimi: str | None = None,
    kaynak: str = "tahmin",
    basarili: bool = True,
    hata: Any = "",
    http_kod: int | None = None,
    tahmini_notu: str = "",
    zaman: str | None = None,
    gizliler: Iterable[str] = (),
) -> dict[str, Any] | None:
    """Harcama defterine (~/.filmfactory/kullanim.jsonl) kilitli, append-only ve 0600 izinle tek satir ekler.

    Herhangi bir yazim/kilit/izin hatasinda asil isi bozmaz; yalniz logging.warning yazar ve None doner.
    Ham saglayici hata metinleri deftere asla yazilmaz; yalniz izinli kisa hata_sinifi kaydedilir.
    """
    try:
        dizin = _kullanici_dizin()
        if _test_gercek_ev_korumasi(dizin):
            return None

        sag_id = str(saglayici or "").strip() or "bilinmeyen"
        mod_ad = _gizli_temizle(str(model or "").strip(), gizliler=gizliler, sinir=120)
        is_ad = str(is_turu or "").strip()
        if is_ad not in IS_TURLERI:
            is_ad = "prompt"
        kaynak_ad = str(kaynak or "").strip()
        if kaynak_ad not in KAYNAKLAR:
            kaynak_ad = "tahmin"
        birim_temiz = _birim_normalle(birim)

        hesaplanan_maliyet, hesaplanan_pb = maliyet_hesapla(sag_id, mod_ad, birim_temiz)
        if tahmini_maliyet is not None:
            maliyet = round(_sayi(tahmini_maliyet), 6)
        elif basarili or (
            kaynak_ad == "gercek_usage"
            and (birim_temiz.get("token_girdi", 0) > 0 or birim_temiz.get("token_cikti", 0) > 0)
        ):
            maliyet = hesaplanan_maliyet
        else:
            maliyet = 0.0

        pb = str(para_birimi or "").strip().upper() or hesaplanan_pb or _varsayilan_para_birimi(sag_id)
        zaman_str = (
            str(zaman).strip()
            if zaman
            else dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
        )
        hata_sinifi = "" if basarili else (hata_siniflandir(hata, http_kod=http_kod) or "islem_hatasi")
        not_str = str(tahmini_notu or "").strip()
        not_temiz = not_str if not_str in IZINLI_TAHMINI_NOTLARI else ""

        satir: dict[str, Any] = {
            "zaman": zaman_str,
            "saglayici": sag_id,
            "model": mod_ad,
            "is": is_ad,
            "film": _gizli_temizle(aktif_film(film), gizliler=gizliler, sinir=120),
            "birim": birim_temiz,
            "tahmini_maliyet": maliyet,
            "para_birimi": pb,
            "kaynak": kaynak_ad,
            "basarili": bool(basarili),
            "hata": hata_sinifi,
            "hata_sinifi": hata_sinifi,
        }
        if not_temiz:
            satir["tahmini_notu"] = not_temiz

        yol = dizin / "kullanim.jsonl"
        yol.parent.mkdir(parents=True, exist_ok=True)
        with _ortak.dosya_kilidi(yol):
            fd = os.open(str(yol), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
            try:
                with os.fdopen(fd, "a", encoding="utf-8") as f:
                    f.write(json.dumps(satir, ensure_ascii=False) + "\n")
                    f.flush()
                    os.fsync(f.fileno())
            except BaseException:
                raise
            os.chmod(yol, 0o600)
        return satir
    except Exception as exc:  # noqa: BLE001
        logger.warning("Bulut kullanim defteri yazilamadi: %s", _gizli_temizle(str(exc), gizliler=gizliler))
        return None


def kayitlari_oku() -> list[dict[str, Any]]:
    """~/.filmfactory/kullanim.jsonl icindeki tum gecerli kayitlari izinli alanlarla kronolojik sirada doner."""
    yol = kullanim_yolu()
    if not yol.is_file():
        return []
    out: list[dict[str, Any]] = []
    try:
        metin = yol.read_text(encoding="utf-8")
    except OSError as exc:
        logger.warning("Bulut kullanim defteri okunamadi: %s", exc)
        return []
    for ham_satir in metin.splitlines():
        s = ham_satir.strip()
        if not s:
            continue
        try:
            veri = json.loads(s)
        except ValueError:
            logger.warning("Bulut kullanim defterinde bozuk satir atlandi.")
            continue
        if isinstance(veri, dict):
            basarili = bool(veri.get("basarili", True))
            ham_hata = veri.get("hata_sinifi") or veri.get("hata") or ""
            hata_kodu = "" if basarili else (hata_siniflandir(ham_hata) or "islem_hatasi")
            ham_not = str(veri.get("tahmini_notu") or "").strip()
            kayit_out: dict[str, Any] = {
                "zaman": str(veri.get("zaman") or ""),
                "saglayici": _gizli_temizle(str(veri.get("saglayici") or "bilinmeyen"), sinir=64),
                "model": _gizli_temizle(str(veri.get("model") or ""), sinir=120),
                "is": str(veri.get("is") or "prompt") if str(veri.get("is") or "") in IS_TURLERI else "prompt",
                "film": _gizli_temizle(_film_slug(veri.get("film") or ""), sinir=120),
                "birim": _birim_normalle(veri.get("birim")),
                "tahmini_maliyet": round(_sayi(veri.get("tahmini_maliyet")), 6),
                "para_birimi": str(veri.get("para_birimi") or "USD").strip().upper() or "USD",
                "kaynak": str(veri.get("kaynak") or "tahmin") if str(veri.get("kaynak") or "") in KAYNAKLAR else "tahmin",
                "basarili": basarili,
                "hata": hata_kodu,
                "hata_sinifi": hata_kodu,
            }
            if ham_not in IZINLI_TAHMINI_NOTLARI:
                kayit_out["tahmini_notu"] = ham_not
            out.append(kayit_out)
    return out


def _zaman_utc_ay(zaman: str) -> str:
    s = str(zaman or "").strip()
    if not s:
        return ""
    try:
        iso = s[:-1] + "+00:00" if s.endswith("Z") else s
        parsed = dt.datetime.fromisoformat(iso)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=dt.timezone.utc)
        return parsed.astimezone(dt.timezone.utc).strftime("%Y-%m")
    except ValueError:
        return s[:7] if len(s) >= 7 else ""


def _colab_bilinmiyor() -> dict[str, Any]:
    return {"durum": "bilinmiyor", "ozet": "bilinmiyor", "bakiye": None, "tuketim": None, "oturum": None}


def _colab_sayi_normalle(ham: str) -> str:
    """'1,500.50' -> '1500.50', '1,500' -> '1500', '142,5' -> '142.5'."""
    if "," in ham and "." in ham:
        return ham.replace(",", "")
    if re.fullmatch(r"\d{1,3}(?:,\d{3})+", ham):
        return ham.replace(",", "")
    return ham.replace(",", ".")


def _colab_float_oku(metin: str) -> float | None:
    m = _COLAB_SAYI_RE.search(metin)
    if not m:
        return None
    try:
        val = float(_colab_sayi_normalle(m.group(1)))
    except ValueError:
        return None
    return val if math.isfinite(val) and 0.0 <= val <= float(_MAX_SAYI) else None


def _colab_alanlari_ayristir(metin: str) -> dict[str, Any]:
    """Colab usage ciktisindan YALNIZ izinli sayisal alanlari (bakiye, tuketim, oturum) ayristirir."""
    temiz = _ANSI_RE.sub("", str(metin or ""))
    bakiye: float | None = None
    tuketim: str | None = None
    oturum: int | None = None
    for ham in temiz.splitlines():
        s = ham.strip()
        if not s or s.startswith("[colab]") or "@" in s or _COLAB_HESAP_SATIR_RE.match(s):
            continue
        if _COLAB_TUKETIM_RE.search(s) and tuketim is None:
            m_hiz = _COLAB_HIZ_RE.search(s)
            if m_hiz:
                sayi_str = _colab_sayi_normalle(m_hiz.group(1))
                try:
                    v = float(sayi_str)
                except ValueError:
                    v = -1.0
                if math.isfinite(v) and 0.0 <= v <= float(_MAX_SAYI):
                    ek = "/hr" if ("/" in s or "hr" in s.casefold() or "hour" in s.casefold() or "sa" in s.casefold()) else ""
                    tuketim = f"{sayi_str}{ek}"
            continue
        if _COLAB_OTURUM_RE.search(s) and oturum is None:
            v = _colab_float_oku(s)
            if v is not None:
                oturum = int(v)
            continue
        if _COLAB_BAKIYE_RE.search(s) and bakiye is None:
            v = _colab_float_oku(s)
            if v is not None:
                bakiye = round(v, 4)
            continue

    parcalar: list[str] = []
    if bakiye is not None:
        parcalar.append(f"Bakiye: {bakiye:g} birim")
    if tuketim is not None:
        parcalar.append(f"Tüketim: {tuketim}")
    if oturum is not None:
        parcalar.append(f"Oturum: {oturum}")
    if not parcalar:
        return _colab_bilinmiyor()
    return {
        "durum": "hazir",
        "ozet": " · ".join(parcalar),
        "bakiye": bakiye,
        "tuketim": tuketim,
        "oturum": oturum,
    }


def _colab_durum_temizle(veri: Any) -> dict[str, Any]:
    """HTTP yanitlarina asla ham stdout, e-posta veya hesap satiri gecmez; yalniz izinli alanlar doner."""
    if not isinstance(veri, dict):
        return _colab_bilinmiyor()
    durum = "hazir" if str(veri.get("durum") or "") == "hazir" else "bilinmiyor"
    if durum != "hazir":
        return _colab_bilinmiyor()
    bakiye = _gecerli_oran(veri.get("bakiye"))
    tuketim_raw = veri.get("tuketim")
    tuketim = _gizli_temizle(str(tuketim_raw), sinir=32) if isinstance(tuketim_raw, str) and tuketim_raw.strip() else None
    oturum_raw = veri.get("oturum")
    oturum = _tam_sayi(oturum_raw) if isinstance(oturum_raw, (int, float)) and not isinstance(oturum_raw, bool) else None
    parcalar: list[str] = []
    if bakiye is not None:
        parcalar.append(f"Bakiye: {bakiye:g} birim")
    if tuketim is not None:
        parcalar.append(f"Tüketim: {tuketim}")
    if oturum is not None:
        parcalar.append(f"Oturum: {oturum}")
    if parcalar:
        ozet = " · ".join(parcalar)
    else:
        ayrik = _colab_alanlari_ayristir(str(veri.get("ozet") or ""))
        if ayrik["durum"] == "hazir":
            return ayrik
        return _colab_bilinmiyor()
    return {
        "durum": "hazir",
        "ozet": ozet,
        "bakiye": bakiye,
        "tuketim": tuketim,
        "oturum": oturum,
    }


def colab_kullanim_sorgula(timeout: float = 2.5) -> dict[str, Any]:
    """colab veya google-colab-cli varsa kisa zaman asimiyla `colab usage` sorgular.

    Yalniz izinli sayisal alanlari (bakiye, tuketim, oturum) doner; ham stdout veya e-posta/hesap satiri dondurmez.
    CLI yoksa, oturum acik degilse ya da hata olusursa sessizce 'bilinmiyor' doner.
    """
    cli = shutil.which("colab") or shutil.which("google-colab-cli")
    if not cli:
        return _colab_bilinmiyor()
    if (
        "PYTEST_CURRENT_TEST" in os.environ
        and subprocess.run is _ORIJINAL_SUBPROCESS_RUN
        and shutil.which is _ORIJINAL_WHICH
        and not _gecici_yol_mu(cli)
    ):
        return _colab_bilinmiyor()
    sure = min(max(float(timeout), 0.1), 3.0)
    try:
        proc = subprocess.run(
            [cli, "usage"],
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
            timeout=sure,
            check=False,
        )
    except (OSError, subprocess.SubprocessError, ValueError):
        return _colab_bilinmiyor()
    if proc.returncode != 0:
        return _colab_bilinmiyor()
    return _colab_alanlari_ayristir(proc.stdout or "")


def ozet_hesapla(simdi: dt.datetime | None = None, *, colab_sorgula: bool = True) -> dict[str, Any]:
    """GET /api/system/cloud-usage icin kilitli ozet, bakiye, kirilim ve son 20 kayit sozlesmesi."""
    an = simdi or dt.datetime.now(dt.timezone.utc)
    if an.tzinfo is None:
        an = an.replace(tzinfo=dt.timezone.utc)
    bu_ay_etiket = an.astimezone(dt.timezone.utc).strftime("%Y-%m")

    kayitlar = kayitlari_oku()
    krediler, fiyatlar = kredi_fiyat_anlik_goruntu()
    colab_durum = _colab_durum_temizle(colab_kullanim_sorgula()) if colab_sorgula else _colab_bilinmiyor()

    sag_sirasi: list[str] = list(SAGLAYICI_META.keys())
    for ek_kaynak in (krediler.keys(), fiyatlar.keys(), (r["saglayici"] for r in kayitlar)):
        for pid in ek_kaynak:
            if pid and pid not in sag_sirasi:
                sag_sirasi.append(pid)

    sag_kayitlari: dict[str, list[dict[str, Any]]] = {pid: [] for pid in sag_sirasi}
    film_gruplari: dict[tuple[str, str], dict[str, Any]] = {}
    is_gruplari: dict[tuple[str, str], dict[str, Any]] = {}

    for r in kayitlar:
        pid = r["saglayici"]
        sag_kayitlari.setdefault(pid, []).append(r)

        maliyet = r["tahmini_maliyet"] if (r["basarili"] or r["tahmini_maliyet"] > 0.0) else 0.0
        pb = r["para_birimi"]

        film_ad = r["film"] or "(genel)"
        fk = (film_ad, pb)
        fg = film_gruplari.setdefault(
            fk,
            {"film": film_ad, "para_birimi": pb, "harcanan_tahmini": 0.0, "kayit_sayisi": 0},
        )
        fg["harcanan_tahmini"] = round(fg["harcanan_tahmini"] + maliyet, 6)
        fg["kayit_sayisi"] += 1

        is_ad = r["is"] or "prompt"
        ik = (is_ad, pb)
        ig = is_gruplari.setdefault(
            ik,
            {"is": is_ad, "para_birimi": pb, "harcanan_tahmini": 0.0, "kayit_sayisi": 0},
        )
        ig["harcanan_tahmini"] = round(ig["harcanan_tahmini"] + maliyet, 6)
        ig["kayit_sayisi"] += 1

    saglayicilar: list[dict[str, Any]] = []
    for pid in sag_sirasi:
        meta = SAGLAYICI_META.get(pid) or {}
        kredi = krediler.get(pid) or {}
        fiyat = fiyatlar.get(pid) or {}
        liste = sag_kayitlari.get(pid) or []

        baslangic = round(_sayi(kredi.get("baslangic_kredisi")), 6)
        donem = str(kredi.get("donem") or "tek_sefer")
        if donem not in DONEMLER:
            donem = "tek_sefer"
        son_pb = liste[-1]["para_birimi"] if liste else ""
        para_birimi = (
            str(kredi.get("para_birimi") or "").strip().upper()
            or str(fiyat.get("para_birimi") or "").strip().upper()
            or son_pb
            or str(meta.get("varsayilan_para_birimi") or "USD")
        )

        toplam_pb: dict[str, float] = {}
        bu_ay_pb: dict[str, float] = {}
        for r in liste:
            maliyet = r["tahmini_maliyet"] if (r["basarili"] or r["tahmini_maliyet"] > 0.0) else 0.0
            r_pb = r["para_birimi"]
            if maliyet > 0.0:
                toplam_pb[r_pb] = round(toplam_pb.get(r_pb, 0.0) + maliyet, 6)
                if _zaman_utc_ay(r["zaman"]) == bu_ay_etiket:
                    bu_ay_pb[r_pb] = round(bu_ay_pb.get(r_pb, 0.0) + maliyet, 6)

        harcama_para_birimleri = {pb: tutar for pb, tutar in sorted(toplam_pb.items()) if tutar > 0.0}
        bu_ay_para_birimleri = {pb: tutar for pb, tutar in sorted(bu_ay_pb.items()) if tutar > 0.0}
        harcanan = round(harcama_para_birimleri.get(para_birimi, 0.0), 6)
        bu_ay_harcanan = round(bu_ay_para_birimleri.get(para_birimi, 0.0), 6)
        eslesmeyen_harcama = {pb: tutar for pb, tutar in harcama_para_birimleri.items() if pb != para_birimi}
        eslesmeyen_bu_ay = {pb: tutar for pb, tutar in bu_ay_para_birimleri.items() if pb != para_birimi}

        if baslangic > 0.0:
            referans_harcama = bu_ay_harcanan if donem == "aylik" else harcanan
            kalan_tahmini: float | None = round(baslangic - referans_harcama, 6)
            kalan_oran: float | None = round(kalan_tahmini / baslangic, 6)
            esik_uyari = kalan_oran < ESIK_ORAN
        else:
            kalan_tahmini = None
            kalan_oran = None
            esik_uyari = False

        saglayicilar.append(
            {
                "id": pid,
                "ad": str(meta.get("ad") or pid),
                "para_birimi": para_birimi,
                "donem": donem,
                "baslangic_kredisi": baslangic,
                "harcanan_tahmini": harcanan,
                "bu_ay_harcanan_tahmini": bu_ay_harcanan,
                "harcama_para_birimleri": harcama_para_birimleri,
                "bu_ay_para_birimleri": bu_ay_para_birimleri,
                "eslesmeyen_harcama": eslesmeyen_harcama,
                "eslesmeyen_bu_ay": eslesmeyen_bu_ay,
                "kalan_tahmini": kalan_tahmini,
                "kalan_oran": kalan_oran,
                "esik_uyari": esik_uyari,
                "kayit_sayisi": len(liste),
                "konsol_url": str(meta.get("konsol_url") or ""),
                "ek_konsol_url": meta.get("ek_konsol_url"),
                "gercek_durum": colab_durum["ozet"] if pid == "colab_a100" else None,
            }
        )

    film_kirilimi = sorted(
        film_gruplari.values(),
        key=lambda x: (-x["harcanan_tahmini"], -x["kayit_sayisi"], x["film"]),
    )
    is_kirilimi = sorted(
        is_gruplari.values(),
        key=lambda x: (-x["harcanan_tahmini"], -x["kayit_sayisi"], x["is"]),
    )
    son_kayitlar = list(reversed(kayitlar))[:SON_KAYIT_SINIR]

    kredi_tanimli = any(_sayi(k.get("baslangic_kredisi")) > 0.0 for k in krediler.values())
    bos = len(kayitlar) == 0 and not kredi_tanimli

    return {
        "bos": bos,
        "tahmini_notu": TAHMINI_NOTU,
        "toplam_kayit": len(kayitlar),
        "bu_ay_etiket": bu_ay_etiket,
        "saglayicilar": saglayicilar,
        "colab_durum": colab_durum,
        "film_kirilimi": film_kirilimi,
        "is_kirilimi": is_kirilimi,
        "son_kayitlar": son_kayitlar,
        "krediler": krediler,
        "fiyatlar": fiyatlar,
        "konsol_baglantilari": list(KONSOL_BAGLANTILARI),
    }

#!/usr/bin/env python3
"""sinema-studyo MLX-Serve dayanikli HTTP istemcisi (stdlib-only).

Tum MLX-Serve cagrilarini tek yerde toplar:
- Surecler arasi advisory dosya kilidi (`fcntl.flock`, `~/.filmfactory/mlx.lock`)
- Akilli HTTP 503 siniflandirmasi (`gecici_mesgul` vs `oom_aday` vs `kalici`)
- Baska yuklu/bosta modelleri hedefli bosaltma (`/v1/unload-model`)
- Kademeli geri cekilme (stepped backoff) ve acik Turkce hata mesajlari (`MlxHatasi`)
"""
import contextlib
import fcntl
import http.client
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import _bulut_kip
import _ortak

_ORIJINAL_URLOPEN = urllib.request.urlopen
_YEREL_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _varsayilan_urlopen(req, timeout=None):
    """Monkeypatch edilmemisse yerel MLX-Serve isteklerinde sistem proxy'sini atlar."""
    if urllib.request.urlopen is not _ORIJINAL_URLOPEN:
        return urllib.request.urlopen(req, timeout=timeout)
    return _YEREL_OPENER.open(req, timeout=timeout)

BEKLEME_ADIMLARI = (2, 4, 6, 8, 10, 12, 15, 15, 15)
VARSAYILAN_TOPLAM_BEKLEME_SN = 90.0
KILIT_POLL_SN = 0.25
KILIT_UYARI_SN = 3.0

_MESGUL_IPUCLARI = (
    "loads in flight",
    "in-flight",
    "in flight",
    "max-resident-models",
    "max_resident_models",
    "currently loading",
    "model is loading",
    "busy",
    "overloaded",
    "evict",
)
_OOM_IPUCLARI = (
    "out_of_memory",
    "out of memory",
    "insufficient memory",
    "metal oom",
    "memory limit",
)


class MlxHatasi(RuntimeError):
    """MLX-Serve istek hatasi: kod, tur ('mesgul'|'oom'|'ag'|'http'), Turkce mesaj ve ham metin."""

    def __init__(self, mesaj, kod=None, tur="http", ham=""):
        super().__init__(mesaj)
        self.kod = kod
        self.tur = tur
        self.mesaj = mesaj
        self.ham = ham


def _kilit_yolu(kilit_yolu=None):
    if kilit_yolu is not None:
        return Path(kilit_yolu)
    env = os.environ.get("FILMFACTORY_MLX_LOCK")
    if env:
        return Path(env).expanduser()
    return Path.home() / ".filmfactory" / "mlx.lock"


def _toplam_bekleme_sn(toplam_bekleme_sn=None):
    if toplam_bekleme_sn is not None:
        return float(toplam_bekleme_sn)
    env = os.environ.get("SINEMA_MLX_RETRY_SEC")
    if env:
        try:
            return max(0.0, float(env))
        except ValueError:
            pass
    return VARSAYILAN_TOPLAM_BEKLEME_SN


@contextlib.contextmanager
def mlx_kilidi(zaman_asimi_sn=120.0, kilit_yolu=None, bekle_fn=time.sleep, saat_fn=time.monotonic):
    """Surecler arasi advisory dosya kilidi (yalniz agir cikarim uclari icin)."""
    yol = _kilit_yolu(kilit_yolu)
    yol.parent.mkdir(parents=True, exist_ok=True)
    f = open(yol, "a+b")
    baslangic = saat_fn()
    uyarildi = False
    kilitlendi = False
    try:
        while True:
            try:
                fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
                kilitlendi = True
                break
            except BlockingIOError as exc:
                gecen = saat_fn() - baslangic
                if gecen >= zaman_asimi_sn:
                    raise MlxHatasi(
                        f"MLX-Serve kilidi {zaman_asimi_sn:.0f} sn icinde alinamadi ({yol}): "
                        "baska bir FilmFactory islemi MLX-Serve'i kullaniyor.",
                        kod=503,
                        tur="mesgul",
                        ham="lock_timeout",
                    ) from exc
                if not uyarildi and gecen >= KILIT_UYARI_SN:
                    print(
                        f"MLX-Serve kilidi bekleniyor ({yol}): baska bir islem calisiyor...",
                        file=sys.stderr,
                        flush=True,
                    )
                    uyarildi = True
                kalan = max(0.0, zaman_asimi_sn - gecen)
                bekle_fn(min(KILIT_POLL_SN, kalan) if kalan > 0 else KILIT_POLL_SN)
        yield yol
    finally:
        if kilitlendi:
            try:
                fcntl.flock(f.fileno(), fcntl.LOCK_UN)
            except OSError:
                pass
        f.close()


def _hata_metni_cikar(govde):
    """HTTP hata govdesinden aranabilir kucuk harfli metin cikarir."""
    ham = str(govde or "")
    parcalar = [ham]
    if ham.strip().startswith("{"):
        try:
            veri = json.loads(ham)
            if isinstance(veri, dict):
                err = veri.get("error")
                if isinstance(err, dict):
                    parcalar.append(str(err.get("type") or ""))
                    parcalar.append(str(err.get("code") or ""))
                    parcalar.append(str(err.get("message") or ""))
                elif isinstance(err, str):
                    parcalar.append(err)
                for alan in ("detail", "message", "type"):
                    if veri.get(alan):
                        parcalar.append(str(veri[alan]))
        except ValueError:
            pass
    return " ".join(p for p in parcalar if p).lower()


def hata_siniflandir(kod, govde=""):
    """HTTP hata kodunu ve govdesini 'gecici_mesgul' | 'oom_aday' | 'kalici' olarak siniflandirir."""
    metin = _hata_metni_cikar(govde)
    if kod in (502, 504):
        return "gecici_mesgul"
    if kod in (500, 503):
        if any(ipucu in metin for ipucu in _MESGUL_IPUCLARI):
            return "gecici_mesgul"
        if any(ipucu in metin for ipucu in _OOM_IPUCLARI) or ("metal" in metin and "memory" in metin):
            return "oom_aday"
        if kod == 503:
            return "gecici_mesgul"
    return "kalici"


def _gecici_ag_hatasi_mi(exc):
    """MLX-Serve soguk yukleme / gecici kopma / zaman asimi mi? (ConnectionRefusedError degil)."""
    if isinstance(exc, ConnectionRefusedError):
        return False
    if isinstance(exc, (http.client.RemoteDisconnected, ConnectionResetError, TimeoutError)):
        return True
    if isinstance(exc, urllib.error.URLError):
        neden = exc.reason
        if isinstance(neden, ConnectionRefusedError):
            return False
        return isinstance(neden, (http.client.RemoteDisconnected, ConnectionResetError, TimeoutError))
    return False


def _baglanti_reddedildi_mi(exc):
    if isinstance(exc, ConnectionRefusedError):
        return True
    return isinstance(exc, urllib.error.URLError) and isinstance(exc.reason, ConnectionRefusedError)


def _yuklu_mu(item):
    if not isinstance(item, dict):
        return False
    state = str(item.get("state") or "").lower()
    return (
        item.get("loaded") is True
        or int(item.get("bytes_resident") or 0) > 0
        or state in ("loaded", "ready", "active")
    )


def modeller_ham(taban=None, timeout=5.0, urlopen_fn=None):
    """GET /v1/models ham JSON sozlugunu doner (kilit almaz)."""
    url_taban = (taban or _ortak.mlx_url()).rstrip("/")
    fn = urlopen_fn or _varsayilan_urlopen
    try:
        with fn(f"{url_taban}/v1/models", timeout=timeout) as r:
            veri = json.loads(r.read().decode("utf-8", errors="replace"))
            return veri if isinstance(veri, dict) else {"data": []}
    except urllib.error.HTTPError as exc:
        govde = exc.read().decode("utf-8", "replace") if getattr(exc, "fp", None) is not None else ""
        raise MlxHatasi(
            f"MLX-Serve /v1/models HTTP {exc.code}: {govde[:300]}",
            kod=exc.code,
            tur="http",
            ham=govde,
        ) from exc
    except (urllib.error.URLError, OSError, ValueError) as exc:
        raise MlxHatasi(
            f"MLX-Serve'e ulasilamadi ({url_taban}): MLX-Serve.app'in acik oldugunu kontrol edin.",
            kod=None,
            tur="ag",
            ham=str(exc),
        ) from exc


def modeller_listele(taban=None, timeout=5.0, urlopen_fn=None):
    """GET /v1/models icindeki 'data' listesini doner (kilit almaz)."""
    veri = modeller_ham(taban=taban, timeout=timeout, urlopen_fn=urlopen_fn)
    data = veri.get("data")
    return data if isinstance(data, list) else []


def model_bosalt(model, taban=None, timeout=5.0, urlopen_fn=None):
    """Tek bir modeli best-effort bosaltir (POST /v1/unload-model, kilit almaz). `bulut_kip=zorunlu`: yerel durum degistirilmez."""
    if not model or _bulut_kip.zorunlu_mu():
        return False
    url_taban = (taban or _ortak.mlx_url()).rstrip("/")
    fn = urlopen_fn or _varsayilan_urlopen
    req = urllib.request.Request(
        f"{url_taban}/v1/unload-model",
        data=json.dumps({"model": model}).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with fn(req, timeout=timeout):
            return True
    except (urllib.error.URLError, OSError):
        return False


def baska_modelleri_bosalt(
    hedef_model=None,
    taban=None,
    haric_on_ek=(),
    haric_iceren=(),
    bekle_sn=0.0,
    urlopen_fn=None,
    bekle_fn=time.sleep,
):
    """hedef_model disindaki yuklu/bosta modelleri best-effort bosaltir; bosaltilan kimlikleri doner."""
    if _bulut_kip.zorunlu_mu():
        return []
    url_taban = (taban or _ortak.mlx_url()).rstrip("/")
    fn = urlopen_fn or _varsayilan_urlopen
    bosaltilan = []
    try:
        with fn(f"{url_taban}/v1/models", timeout=3.0) as r:
            veri = json.loads(r.read().decode("utf-8", errors="replace"))
    except (urllib.error.URLError, OSError, ValueError):
        return bosaltilan
    for item in (veri.get("data") or []) if isinstance(veri, dict) else []:
        if not _yuklu_mu(item):
            continue
        mid = str(item.get("id") or "")
        if not mid or (hedef_model and mid == hedef_model):
            continue
        if haric_on_ek and any(mid.startswith(on_ek) for on_ek in haric_on_ek):
            continue
        alt = mid.lower()
        if haric_iceren and any(parca.lower() in alt for parca in haric_iceren):
            continue
        if model_bosalt(mid, taban=url_taban, timeout=5.0, urlopen_fn=fn):
            bosaltilan.append(mid)
    if bosaltilan and bekle_sn > 0:
        bekle_fn(bekle_sn)
    return bosaltilan


def _gorsel_mime(dosya, veri):
    """Dosya icerigi (magic bytes) veya uzantidan gercek gorsel MIME turunu doner."""
    if veri.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if veri.startswith(b"RIFF") and veri[8:12] == b"WEBP":
        return "image/webp"
    if veri.startswith(b"\x89PNG"):
        return "image/png"
    ext = Path(dosya).suffix.lower()
    if ext in (".jpg", ".jpeg"):
        return "image/jpeg"
    if ext == ".webp":
        return "image/webp"
    return "image/png"


def istek_yap(
    yol,
    data,
    content_type,
    hedef_model=None,
    taban=None,
    timeout=1800,
    toplam_bekleme_sn=None,
    kilit=True,
    kilit_yolu=None,
    kilit_zaman_asimi_sn=120.0,
    bekleme_adimlari=None,
    bosalt_acik=True,
    urlopen_fn=None,
    bekle_fn=time.sleep,
    saat_fn=time.monotonic,
    bosalt_urlopen_fn=None,
):
    """Dayanikli MLX-Serve POST istegi: kilit + 503 siniflandirma + bosaltma + kademeli yeniden deneme."""
    _bulut_kip.yerel_yol_engelle("MLX-Serve")
    url_taban = (taban or _ortak.mlx_url()).rstrip("/")
    cap = _toplam_bekleme_sn(toplam_bekleme_sn)
    adimlar = tuple(BEKLEME_ADIMLARI if bekleme_adimlari is None else bekleme_adimlari)
    fn = urlopen_fn or _varsayilan_urlopen
    evict_fn = bosalt_urlopen_fn or fn

    kilit_ctx = (
        mlx_kilidi(
            zaman_asimi_sn=kilit_zaman_asimi_sn,
            kilit_yolu=kilit_yolu,
            bekle_fn=bekle_fn,
            saat_fn=saat_fn,
        )
        if kilit
        else contextlib.nullcontext()
    )

    with kilit_ctx:
        baslangic = saat_fn()
        harcanan = 0.0
        adim_idx = 0
        oom_denendi = False

        while True:
            req = urllib.request.Request(
                url_taban + yol,
                data=data,
                headers={"Content-Type": content_type},
                method="POST",
            )
            try:
                with fn(req, timeout=timeout) as r:
                    ham = r.read()
                    basliklar = getattr(r, "headers", None)
                    ctype = basliklar.get("content-type", "") if basliklar is not None else ""
                    return ham, ctype
            except urllib.error.HTTPError as exc:
                govde = exc.read().decode("utf-8", "replace") if getattr(exc, "fp", None) is not None else ""
                sinif = hata_siniflandir(exc.code, govde)

                if sinif == "gecici_mesgul":
                    if adim_idx < len(adimlar) and harcanan < cap:
                        if bosalt_acik:
                            baska_modelleri_bosalt(hedef_model=hedef_model, taban=url_taban, urlopen_fn=evict_fn)
                        bekle = min(float(adimlar[adim_idx]), max(0.0, cap - harcanan))
                        if bekle > 0:
                            print(
                                f"MLX-Serve mesgul (HTTP {exc.code}), {bekle:.0f} sn beklenip yeniden deneniyor... "
                                f"({adim_idx + 1}/{len(adimlar)})",
                                file=sys.stderr,
                                flush=True,
                            )
                            bekle_fn(bekle)
                            harcanan += bekle
                            adim_idx += 1
                            continue
                    sure = max(harcanan, saat_fn() - baslangic)
                    raise MlxHatasi(
                        f"MLX-Serve {sure:.0f} sn boyunca mesgul kaldi "
                        "(baska bir model islemde ve sunucu --max-resident-models 1 ile calisiyor). "
                        "Diger istegin bitmesini bekleyin veya 48 GB+ Mac'te MLX-Serve ayarlarindan "
                        "max-resident-models degerini 2 yapin.",
                        kod=exc.code,
                        tur="mesgul",
                        ham=govde,
                    ) from exc

                if sinif == "oom_aday":
                    if not oom_denendi:
                        oom_denendi = True
                        bosaltilan = (
                            baska_modelleri_bosalt(hedef_model=hedef_model, taban=url_taban, urlopen_fn=evict_fn)
                            if bosalt_acik
                            else []
                        )
                        if bosaltilan:
                            print(
                                f"MLX-Serve bellek dolu; {len(bosaltilan)} bos model bosaltildi, "
                                "2 sn sonra 1 kez yeniden deneniyor...",
                                file=sys.stderr,
                                flush=True,
                            )
                            bekle_fn(2)
                            harcanan += 2
                            continue
                    hedef_ad = hedef_model or yol
                    raise MlxHatasi(
                        f"MLX-Serve bellek yetersiz (OOM): '{hedef_ad}' yuklenemedi. "
                        "Yuklu modelleri bosaltin veya MLX-Serve'i yeniden baslatin.",
                        kod=exc.code,
                        tur="oom",
                        ham=govde,
                    ) from exc

                raise MlxHatasi(
                    f"MLX-Serve HTTP {exc.code} ({yol}): {govde[:400]}",
                    kod=exc.code,
                    tur="http",
                    ham=govde,
                ) from exc

            except (urllib.error.URLError, http.client.RemoteDisconnected, ConnectionResetError, TimeoutError) as exc:
                if _baglanti_reddedildi_mi(exc):
                    raise MlxHatasi(
                        f"MLX-Serve'e ulasilamadi ({url_taban}): MLX-Serve.app'in acik oldugunu kontrol edin.",
                        kod=None,
                        tur="ag",
                        ham=str(exc),
                    ) from exc
                if _gecici_ag_hatasi_mi(exc) and adim_idx < len(adimlar) and harcanan < cap:
                    bekle = min(float(adimlar[adim_idx]), max(0.0, cap - harcanan))
                    if bekle > 0:
                        print(
                            f"MLX-Serve baglantisi koptu ({type(exc).__name__}), {bekle:.0f} sn beklenip yeniden deneniyor... "
                            f"({adim_idx + 1}/{len(adimlar)})",
                            file=sys.stderr,
                            flush=True,
                        )
                        bekle_fn(bekle)
                        harcanan += bekle
                        adim_idx += 1
                        continue
                raise MlxHatasi(
                    f"MLX-Serve baglanti hatasi ({url_taban}{yol}): {exc}",
                    kod=None,
                    tur="ag",
                    ham=str(exc),
                ) from exc


def post_json(yol, govde, hedef_model=None, **kw):
    """JSON govdeli dayanikli POST istegi; (bytes, content_type) doner."""
    hedef = hedef_model if hedef_model is not None else (govde.get("model") if isinstance(govde, dict) else None)
    return istek_yap(
        yol,
        json.dumps(govde).encode("utf-8"),
        "application/json",
        hedef_model=hedef,
        **kw,
    )


def post_multipart(yol, alanlar, dosyalar, hedef_model=None, **kw):
    """multipart/form-data dayanikli POST istegi; (bytes, content_type) doner."""
    sinir = "ff" + os.urandom(12).hex()
    parca = []
    for k, v in alanlar.items():
        parca.append(
            f'--{sinir}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode("utf-8")
        )
    for alan, dosya in dosyalar:
        ad = Path(dosya).name
        veri = Path(dosya).read_bytes()
        mime = _gorsel_mime(dosya, veri)
        parca.append(
            (
                f'--{sinir}\r\nContent-Disposition: form-data; name="{alan}"; filename="{ad}"\r\n'
                f"Content-Type: {mime}\r\n\r\n"
            ).encode("utf-8")
            + veri
            + b"\r\n"
        )
    parca.append(f"--{sinir}--\r\n".encode("utf-8"))
    hedef = hedef_model if hedef_model is not None else (alanlar.get("model") if isinstance(alanlar, dict) else None)
    return istek_yap(
        yol,
        b"".join(parca),
        f"multipart/form-data; boundary={sinir}",
        hedef_model=hedef,
        **kw,
    )

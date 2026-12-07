"""Gorsel ve duzenleme rolleri icin Google (Nano Banana) secenegi: `generateContent` ucu, BYOK anahtari.

Secim kimligi `google:<model>`; rol anahtarlari: gorsel -> `modeller.image`, duzenleme -> `gorsel.edit`.
Anahtar yalniz `x-goog-api-key` basliginda gider (URL'ye girmez), hata metinlerinde ve defterde maskelenir.
Her basarili cagri KR-1 harcama defterine `google_ai` / `gorsel` olarak yazilir. Yonlendirme izlenmez (anahtar baska ucta kalmaz).
"""
from __future__ import annotations

import base64
import json
import math
import shutil
import struct
import subprocess
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import _bulut_kullanim
import _google_bulut
import _ortak
import _prompt_saglayici

ONEK = _google_bulut.ONEK
SAGLAYICI = _google_bulut.SAGLAYICI
UC = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
ZAMAN_ASIMI_SN = 300
EN_FAZLA_REFERANS = 14
PNG_IMZA = b"\x89PNG\r\n\x1a\n"

MODELLER: tuple[dict[str, str], ...] = (
    {"id": ONEK + "gemini-nano-banana-2.1", "label": "Nano Banana 2.1 (Google bulut)",
     "note": "Karakter, mekân, nesne ve keyframe; referans görselleri girdi alır. Ücretli bulut çağrısı."},
    {"id": ONEK + "nano-banana-pro-preview", "label": "Nano Banana Pro (Google bulut)",
     "note": "Daha yüksek kalite; yavaş ve daha pahalı olabilir. Ücretli bulut çağrısı."},
)
ORANLAR: dict[str, float] = {
    "1:1": 1.0, "2:3": 2 / 3, "3:2": 3 / 2, "3:4": 3 / 4, "4:3": 4 / 3, "4:5": 4 / 5, "5:4": 5 / 4,
    "9:16": 9 / 16, "16:9": 16 / 9, "21:9": 21 / 9,
}
UZANTI_MIME = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}


class GorselHatasi(RuntimeError):
    """Google gorsel cagrisi basarisiz (mesaj anahtardan arindirilmistir)."""


class _YonlendirmeYok(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):  # noqa: D401, ARG002
        return None


def _ac(istek: urllib.request.Request, timeout: float):
    return urllib.request.build_opener(_YonlendirmeYok).open(istek, timeout=timeout)


def secenekler() -> list[dict[str, Any]]:
    var = _google_bulut.kurulu_mu()
    return [{"id": m["id"], "label": m["label"], "loaded": var, "installed": var, "bulut": True,
             "note": m["note"] if var else f"{m['note']} {_google_bulut.KURULUM_ISARETI}"} for m in MODELLER]


def secim(islem: str) -> str | None:
    """`t2i` -> gorsel rolu, `edit` -> duzenleme rolu; Google secili ise kimligi, degilse None."""
    ayar = _ortak.ayarlar()
    deger = ((ayar.get("modeller") or {}).get("image") if islem == "t2i" else (ayar.get("gorsel") or {}).get("edit"))
    return deger if _google_bulut.secim_mi(deger) else None


def oran(w: int, h: int) -> str:
    hedef = math.log(max(1, w) / max(1, h))
    return min(ORANLAR, key=lambda k: abs(math.log(ORANLAR[k]) - hedef))


def _govde(prompt: str, w: int, h: int, gorseller, negatif: str) -> dict[str, Any]:
    metin = prompt + (f"\n\nAvoid: {negatif}" if negatif else "")
    parcalar: list[dict[str, Any]] = [{"text": metin}]
    for g in list(gorseller)[:EN_FAZLA_REFERANS]:
        yol = Path(g)
        mime = UZANTI_MIME.get(yol.suffix.lower(), "image/png")
        parcalar.append({"inline_data": {"mime_type": mime, "data": base64.b64encode(yol.read_bytes()).decode("ascii")}})
    cfg: dict[str, Any] = {"aspectRatio": oran(w, h)}
    if max(w, h) > 1536:
        cfg["imageSize"] = "2K"
    return {"contents": [{"parts": parcalar}], "generationConfig": {"responseModalities": ["TEXT", "IMAGE"], "imageConfig": cfg}}


def _kaydet(model: str, anahtar: str, *, basarili: bool, hata: str = "", film: str = "") -> None:
    _bulut_kullanim.kaydet(saglayici=SAGLAYICI, model=model, is_turu="gorsel", film=_bulut_kullanim.aktif_film(film),
                           birim={"adet": 1 if basarili else 0}, kaynak="tahmin", basarili=basarili, hata=hata, gizliler=(anahtar,))


def _png_yap(veri: bytes) -> bytes:
    if veri.startswith(PNG_IMZA):
        return veri
    ff = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
    r = subprocess.run([ff, "-v", "error", "-i", "pipe:0", "-f", "image2pipe", "-vcodec", "png", "pipe:1"],
                       input=veri, capture_output=True)
    if r.returncode or not r.stdout.startswith(PNG_IMZA):
        raise GorselHatasi("Google PNG olmayan görsel döndürdü ve PNG'ye çevrilemedi.")
    return r.stdout


def _boyutla(png: bytes, w: int, h: int) -> bytes:
    """Google en yakin desteklenen oranda (2K) uretir; gorsel hattin istedigi w x h'ye kirparak olceklenir (yerel motorla ayni sozlesme).
    PNG basligi okunamazsa ya da boyut zaten istenen ise dokunulmaz."""
    if len(png) < 24 or png[12:16] != b"IHDR":
        return png
    pw, ph = struct.unpack(">II", png[16:24])
    if (pw, ph) == (w, h) or not (w and h):
        return png
    ff = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
    vf = f"scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,crop={w}:{h}"
    r = subprocess.run([ff, "-v", "error", "-i", "pipe:0", "-vf", vf, "-f", "image2pipe", "-vcodec", "png", "pipe:1"],
                       input=png, capture_output=True)
    if r.returncode or not r.stdout.startswith(PNG_IMZA):
        raise GorselHatasi(f"Google görseli {w}x{h} boyutuna ölçeklenemedi.")
    return r.stdout


def _gorsel_cikar(yanit: dict[str, Any]) -> bytes:
    aday = (yanit.get("candidates") or [{}])[0]
    for p in (aday.get("content") or {}).get("parts") or []:
        veri = (p.get("inlineData") or p.get("inline_data") or {}).get("data")
        if veri:
            return base64.b64decode(veri)
    neden = str(aday.get("finishReason") or (yanit.get("promptFeedback") or {}).get("blockReason") or "bilinmiyor")[:60]
    raise GorselHatasi(f"Google yanıtında görsel yok (neden: {neden}). İstemi sadeleştirin ya da yerel motoru seçin.")


def uret(secim_id: str, prompt: str, cikti, w: int, h: int, gorseller=(), negatif: str = "", film: str = "") -> dict[str, Any]:
    """Tek gorsel uretir ve `cikti`ya PNG yazar. Donus: yan dosya sozlugu (anahtarsiz)."""
    anahtar = _google_bulut._anahtar()
    if not anahtar:
        raise GorselHatasi(f"Google modeli seçili ({secim_id}) ama anahtar yok. {_google_bulut.KURULUM_ISARETI}")
    model = _google_bulut.model_adi(secim_id)
    istek = urllib.request.Request(UC.format(model=model), data=json.dumps(_govde(prompt, w, h, gorseller, negatif)).encode("utf-8"),
                                   method="POST", headers={"Content-Type": "application/json", "x-goog-api-key": anahtar})
    try:
        with _ac(istek, ZAMAN_ASIMI_SN) as r:
            yanit = json.loads(r.read())
        png = _boyutla(_png_yap(_gorsel_cikar(yanit)), w, h)
    except urllib.error.HTTPError as e:
        govde = _prompt_saglayici._maskele(e.read(600).decode("utf-8", "replace") if e.fp else "", anahtar)
        mesaj = _prompt_saglayici._maskele(f"Google görsel çağrısı HTTP {e.code} döndürdü: {govde}", anahtar)
        _kaydet(model, anahtar, basarili=False, hata=mesaj)
        raise GorselHatasi(mesaj) from None
    except (urllib.error.URLError, OSError, ValueError) as e:
        mesaj = _prompt_saglayici._maskele(f"Google görsel çağrısı başarısız: {getattr(e, 'reason', e)}", anahtar)
        _kaydet(model, anahtar, basarili=False, hata=mesaj)
        raise GorselHatasi(mesaj) from None
    except GorselHatasi as e:
        _kaydet(model, anahtar, basarili=False, hata=str(e))
        raise
    Path(cikti).parent.mkdir(parents=True, exist_ok=True)
    Path(cikti).write_bytes(png)
    _kaydet(model, anahtar, basarili=True, film=film)
    return {"motor": "google", "model": model, "prompt": prompt, "negatif": negatif, "girdiler": [str(g) for g in gorseller]}

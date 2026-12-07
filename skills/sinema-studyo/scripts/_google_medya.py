"""Muzik (Lyria) ve konusma (Gemini TTS) icin Google `generateContent` tasimasi, BYOK anahtari.

Secim kimlikleri `google:<model>`; rol anahtarlari: muzik -> `modeller.music`, konusma -> `tts.varsayilan`.
Anahtar yalniz `x-goog-api-key` basliginda gider, hata metinlerinde ve defterde maskelenir, yonlendirme izlenmez.
Her cagri KR-1 harcama defterine `google_ai` olarak yazilir (muzik/ses). Cikti proje ses standardina (48 kHz 24-bit WAV) cevrilir.
"""
from __future__ import annotations

import base64
import json
import shutil
import subprocess
import urllib.error
import urllib.request
from typing import Any

import _bulut_kullanim
import _google_bulut
import _ortak
import _prompt_saglayici

ONEK = _google_bulut.ONEK
SAGLAYICI = _google_bulut.SAGLAYICI
UC = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
ZAMAN_ASIMI_SN = 600
LYRIA = ONEK + "lyria-3.5"
GEMINI_TTS = ONEK + "gemini-3.8-flash-tts"
VARSAYILAN_SES = "Kore"

SECENEKLER: dict[str, tuple[dict[str, str], ...]] = {
    "muzik": ({"id": LYRIA, "label": "Lyria 3.5 (Google bulut)",
               "note": "Tam uzunlukta şarkı/fon müziği; süre istemle yönlendirilir, cover/repaint yok. Ücretli bulut çağrısı."},),
    "konusma": ({"id": GEMINI_TTS, "label": "Gemini 3.8 Flash TTS (Google bulut)",
                 "note": "Çok dilli, Türkçe dahil; ses adı --ses ile (varsayılan Kore). Ücretli bulut çağrısı."},),
}


class MedyaHatasi(RuntimeError):
    """Google ses/muzik cagrisi basarisiz (mesaj anahtardan arindirilmistir)."""


class _YonlendirmeYok(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):  # noqa: D401, ARG002
        return None


def _ac(istek: urllib.request.Request, timeout: float):
    return urllib.request.build_opener(_YonlendirmeYok).open(istek, timeout=timeout)


def secenekler(rol: str) -> list[dict[str, Any]]:
    var = _google_bulut.kurulu_mu()
    return [{"id": m["id"], "label": m["label"], "loaded": var, "installed": var, "bulut": True,
             "note": m["note"] if var else f"{m['note']} {_google_bulut.KURULUM_ISARETI}"} for m in SECENEKLER[rol]]


def secim_muzik() -> str | None:
    deger = (_ortak.ayarlar().get("modeller") or {}).get("music")
    return deger if deger == LYRIA else None


def secim_konusma(saglayici: Any) -> bool:
    return saglayici == GEMINI_TTS


def _kaydet(model: str, anahtar: str, is_turu: str, *, basarili: bool, hata: str = "", film: str = "") -> None:
    _bulut_kullanim.kaydet(saglayici=SAGLAYICI, model=model, is_turu=is_turu, film=_bulut_kullanim.aktif_film(film),
                           birim={"adet": 1 if basarili else 0}, kaynak="tahmin", basarili=basarili, hata=hata, gizliler=(anahtar,))


def _ses_cikar(yanit: dict[str, Any]) -> bytes:
    aday = (yanit.get("candidates") or [{}])[0]
    for p in (aday.get("content") or {}).get("parts") or []:  # metin parcalari (soz/yapi) atlanir; ses parcasi aranir
        veri = (p.get("inlineData") or p.get("inline_data") or {}).get("data")
        if veri:
            return base64.b64decode(veri)
    neden = str(aday.get("finishReason") or (yanit.get("promptFeedback") or {}).get("blockReason") or "bilinmiyor")[:60]
    raise MedyaHatasi(f"Google yanıtında ses yok (neden: {neden}). İstemi sadeleştirin ya da yerel motoru seçin.")


def ses_cagrisi(secim: str, govde: dict[str, Any], is_turu: str, film: str = "") -> bytes:
    """generateContent cagrisi; ilk ses parcasini ham bayt olarak dondurur. Defter yazimi burada."""
    anahtar = _google_bulut._anahtar()
    if not anahtar:
        raise MedyaHatasi(f"Google modeli seçili ({secim}) ama anahtar yok. {_google_bulut.KURULUM_ISARETI}")
    model = _google_bulut.model_adi(secim)
    istek = urllib.request.Request(UC.format(model=model), data=json.dumps(govde).encode("utf-8"), method="POST",
                                   headers={"Content-Type": "application/json", "x-goog-api-key": anahtar})
    try:
        with _ac(istek, ZAMAN_ASIMI_SN) as r:
            veri = _ses_cikar(json.loads(r.read()))
    except urllib.error.HTTPError as e:
        govde_m = _prompt_saglayici._maskele(e.read(600).decode("utf-8", "replace") if e.fp else "", anahtar)
        mesaj = _prompt_saglayici._maskele(f"Google çağrısı ({model}) HTTP {e.code} döndürdü: {govde_m}", anahtar)
        _kaydet(model, anahtar, is_turu, basarili=False, hata=mesaj, film=film)
        raise MedyaHatasi(mesaj) from None
    except (urllib.error.URLError, OSError, ValueError) as e:
        mesaj = _prompt_saglayici._maskele(f"Google çağrısı ({model}) başarısız: {getattr(e, 'reason', e)}", anahtar)
        _kaydet(model, anahtar, is_turu, basarili=False, hata=mesaj, film=film)
        raise MedyaHatasi(mesaj) from None
    except MedyaHatasi as e:
        _kaydet(model, anahtar, is_turu, basarili=False, hata=str(e), film=film)
        raise
    _kaydet(model, anahtar, is_turu, basarili=True, film=film)
    return veri


def wav_yap(veri: bytes, sr: int, kanal: int) -> bytes:
    """Gelen ses (WAV/MP3) proje standardina cevrilir: `sr` Hz, `kanal` kanal, 24-bit PCM WAV."""
    ff = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
    r = subprocess.run([ff, "-v", "error", "-i", "pipe:0", "-ar", str(sr), "-ac", str(kanal), "-c:a", "pcm_s24le", "-f", "wav", "pipe:1"],
                       input=veri, capture_output=True)
    if r.returncode or not r.stdout.startswith(b"RIFF"):
        raise MedyaHatasi("Google sesi WAV'a çevrilemedi (geçersiz ses verisi).")
    return r.stdout

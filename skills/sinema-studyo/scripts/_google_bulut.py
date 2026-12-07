"""Metin rolleri icin Google (Gemini OpenAI uyumlu uc) secenegi: BYOK anahtari `Kurulum > Bulut API'leri` deposundan.

Secim kimligi `google:<model>`. Cagri `_prompt_saglayici.sohbet` uzerinden gider (KR-1 defterine `google_ai`
olarak film bazli yazilir, anahtar maskelenir). Anahtar yoksa acik hata verir, yerel modele dusmez.
Gemini 3 dusunme token'lari `max_tokens` butcesini yer: `reasoning_effort` ayardan (`bulut_dusunme`, varsayilan `low`).
"""
from __future__ import annotations

from typing import Any

import _ortak
import _prompt_saglayici

ONEK = "google:"
BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai"
SAGLAYICI = "google_ai"
DUSUNME_DEGERLERI = ("minimal", "low", "medium", "high")
VARSAYILAN_DUSUNME = "low"
KURULUM_ISARETI = "Kurulum > Bulut API'leri bölümünden Google anahtarı ekleyin."

MODELLER: tuple[dict[str, str], ...] = (
    {"id": ONEK + "gemini-3.1-pro-preview", "label": "Gemini 3.1 Pro (Google bulut)",
     "note": "Önerilen; Türkçe metinde doğru. Ücretli bulut çağrısı."},
    {"id": ONEK + "gemini-3-flash-preview", "label": "Gemini 3 Flash (Google bulut)",
     "note": "Hızlı ve ucuz; Türkçe harfleri bozabilir, Türkçe alanlar için Pro önerilir."},
)


def secim_mi(model: Any) -> bool:
    return isinstance(model, str) and model.startswith(ONEK) and len(model) > len(ONEK)


def model_adi(secim: str) -> str:
    return secim[len(ONEK):]


def _anahtar() -> str:
    import bulut_motor  # gec iceri alma: bulut_motor _prompt_zengin'i iceri alir (dongu)

    return bulut_motor.anahtar_oku(SAGLAYICI)


def kurulu_mu() -> bool:
    return bool(_anahtar())


def secenekler() -> list[dict[str, Any]]:
    """Rol kartlari icin Google secenekleri; anahtar yoksa `installed: False` (secilemez) ve Kurulum notu. Anahtar sizmaz."""
    var = kurulu_mu()
    return [{
        "id": m["id"],
        "label": m["label"],
        "loaded": var,
        "installed": var,
        "bulut": True,
        "note": m["note"] if var else f"{m['note']} {KURULUM_ISARETI}",
    } for m in MODELLER]


def dusunme() -> str:
    deger = str(_ortak.ayarlar().get("bulut_dusunme") or "").strip().lower()
    return deger if deger in DUSUNME_DEGERLERI else VARSAYILAN_DUSUNME


def uc_ayari(secim: str) -> _prompt_saglayici.UcAyari:
    anahtar = _anahtar()
    if not anahtar:
        raise _prompt_saglayici.SaglayiciHatasi(2, f"Google modeli seçili ({secim}) ama anahtar yok. {KURULUM_ISARETI}")
    return _prompt_saglayici.UcAyari(base_url=BASE_URL, model=model_adi(secim), zaman_asimi=_prompt_saglayici._zaman_asimi(),
                                     anahtar=anahtar)


def sohbet(govde: dict[str, Any], secim: str, *, is_turu: str = "metin", film: str = "") -> dict[str, Any]:
    """Google modeline OpenAI uyumlu sohbet cagrisi (defter + anahtar maskesi `_prompt_saglayici.sohbet` icinde)."""
    uc = uc_ayari(secim)
    govde2 = {**govde}
    govde2.setdefault("reasoning_effort", dusunme())
    return _prompt_saglayici.sohbet(govde2, uc, is_turu=is_turu, film=film, saglayici=SAGLAYICI)

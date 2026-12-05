"""Doruk plani iki kare (Faz 1.5c): filmde iki kareli doruk plani (zirve/darbe) yoksa son H3 `yaklasma` plani
zirve rolune alinir; plan turu `zirve` olur ve son kare (end_prompt, FLF2V bitis karesi) uretilir.

Karar kaynagi `tarif`tir (pilotun deterministik kurali); yonetmenin sectigi plan turu degismez, yalniz uyari yazilir.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any

import _niyet
import _ortak
import _tarif

DORUK_TURLERI = ("zirve", "darbe")
ADAY_TURU = "yaklasma"
DUZELTME_SOZU = "Pilot: sekansın doruk planı iki kareli zirve türüne alındı (son kare üretilsin)."


def _h3_mu(shot: dict[str, Any]) -> bool:
    return str(shot.get("engine") or _ortak.varsayilan_motor()).lower() == "h3"


def _tur(shot: dict[str, Any]) -> str:
    kart = shot.get("niyet")
    return str(kart.get("plan_turu") or "") if isinstance(kart, dict) else ""


def doruk_adayi(shots: list[dict[str, Any]]) -> dict[str, Any] | None:
    """Iki kareli doruk plani yoksa son H3 yaklasma plani; varsa ya da aday yoksa None."""
    h3 = [s for s in shots if isinstance(s, dict) and _h3_mu(s) and isinstance(s.get("niyet"), dict)]
    if any(_tur(s) in DORUK_TURLERI for s in h3):
        return None
    adaylar = [s for s in h3 if _tur(s) == ADAY_TURU]
    return adaylar[-1] if adaylar else None


def _zirve_karti(kart: dict[str, Any], shot: dict[str, Any]) -> dict[str, Any]:
    en = dict(kart.get("en") or {})
    ozne = str(en.get("ozne") or "the subject").strip()
    if not str(en.get("bitis") or "").strip():
        en["bitis"] = f"{shot.get('size') or 'Medium close-up'} closing beat as {ozne} completes the decisive moment"
    asil_an = str(kart.get("asil_an") or kart.get("ne") or kart.get("soz") or "").strip()[:160]
    bitis_tr = str(kart.get("bitis") or "").strip() or f"Son kare: {asil_an[:140]}"
    return _niyet.duzeltme_ekle(kart, DUZELTME_SOZU, {"plan_turu": "zirve", "asil_an": asil_an, "bitis": bitis_tr,
                                                      "en": en}, "tarif")


def uygula(film) -> list[str]:
    """Shotlist'e zirve rolunu uygular; Turkce uyari satirlari doner (degisiklik yoksa bos liste)."""
    yol = Path(film) / "03_previz" / "shotlist.json"
    uyarilar: list[str] = []

    def guncelle(sl):
        shots = list(sl.get("shots") or [])
        aday = doruk_adayi(shots)
        if aday is None:
            return sl
        kart = aday["niyet"]
        if (kart.get("kaynak") or {}).get("plan_turu") == "yonetmen":
            uyarilar.append(f"{aday.get('id')}: doruk planı olabilir ama türünü yönetmen seçti ({ADAY_TURU}); son kare "
                            "üretilmez. Gerekirse türü zirve yapın.")
            return sl
        yeni_kart = _zirve_karti(kart, aday)
        yeni_plan = {**_tarif.plana_uygula(aday, yeni_kart), "niyet": yeni_kart}
        uyarilar.append(f"{aday.get('id')}: sekansın doruk planı zirve türüne alındı (iki kare, son kare üretilecek).")
        return {**sl, "shots": [yeni_plan if s is aday else s for s in shots]}

    if yol.exists():
        _ortak.json_guncelle(yol, guncelle, varsayilan={"shots": []})
    return uyarilar

"""Kod motoru sablon secimi: skill'in `kod.sablon_sec` / `_kod_sahne3d` kodunun ince sarmalayicisi (tek dogruluk kaynagi)."""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

from .config import SINEMA_PY

if str(SINEMA_PY.parent) not in sys.path:
    sys.path.insert(0, str(SINEMA_PY.parent))
import _kod_manifest  # skill module
import _kod_motor  # skill module
import _kod_oneri  # skill module
import _kod_sahne3d  # skill module
import kod as _kod  # skill module

KOD_SABLONLAR: tuple[str, ...] = tuple(_kod.SABLONLAR)
KOD_MOTORLARI: tuple[str, ...] = tuple(_kod_motor.KOD_MOTORLARI)


def sablon_katalogu(film_dir: Path | None = None) -> list[dict[str, Any]]:
    """Yerlesik + proje ozel kod sablon manifest listesini dondurur."""
    return _kod_manifest.sablonlari_listele(film_dir)


def kod_onerileri(shotlist: dict[str, Any]) -> list[dict[str, Any]]:
    """Shotlist icin salt-okunur Story-to-Motion `kod` sablon onerilerini dondurur."""
    return _kod_oneri.plan_kod_onerileri(shotlist)


def sablon_bilgisi(shot: dict[str, Any], film_dir: Path) -> dict[str, Any]:
    """Planin kod sablonu API alanlari.

    `kod_sablon`: gecerli sablon (acik secim ya da otomatik). `kod_sablon_acik`: kayitli acik secim ya da None.
    `kod_sablon_otomatik`: True ise sablon planin varligina gore secildi (acik secim yok).
    `kod_sablonlar`: secilebilir sablon adlari.
    """
    ham = shot.get("kod_sablon") or shot.get("sablon")
    acik = str(ham) if ham and str(ham) in KOD_SABLONLAR else None
    if acik is not None:
        gecerli = acik
    elif shot.get("engine") == "kod":
        gecerli = _kod_sahne3d.sablon_otomatik(shot, film_dir)
    else:
        gecerli = "pafta"
    return {
        "kod_sablon": gecerli,
        "kod_sablon_acik": acik,
        "kod_sablon_otomatik": acik is None,
        "kod_sablonlar": list(KOD_SABLONLAR),
    }


def motor_listesi(film_dir: Path | None = None) -> list[dict[str, Any]]:
    """Secilebilir kod motorlari: cinecode ana; HyperFrames ve Remotion secmeli (hazir/neden/lisans)."""
    return _kod_motor.motor_listesi(film_dir)


def nesne_ayarlari_dogrula(ham: dict[str, Any]) -> dict[str, Any]:
    """sahne3d ana nesne alanlarini dogrular ve normallestirir (gecersiz -> ValueError)."""
    return _kod_sahne3d.nesne_ayarlari_coz(ham)

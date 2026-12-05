"""Senaryo kalite denetimleri (H3, yalniz uyari; engellemez).

Kontroller:
- Toplam sahne suresi (`sure_sn`) brief hedefinden %25'ten fazla saparsa uyari.
- `olay` metni birebir veya %90+ benzer sahneler icin "kopya sahne" uyarisi.
- Suresi veya mekani bos ayrintili (`detay=True`) sahne uyarisi.
"""
from __future__ import annotations

import difflib
import re
from typing import Any

SURE_SAPMA_ESIK = 0.25
KOPYA_BENZERLIK_ESIK = 0.90


def _olay_norm(metin: Any) -> str:
    s = re.sub(r"\s+", " ", str(metin or "").strip().casefold())
    return s.strip(" .,;:!?\"'()[]{}")


def _pozitif_sure(sahne: dict[str, Any]) -> float:
    try:
        v = float(sahne.get("sure_sn") or 0)
    except (TypeError, ValueError):
        return 0.0
    return v if v > 0 else 0.0


def sure_sapmasi_uyarisi(sahneler: list[dict[str, Any]], hedef_sn: float | None) -> list[str]:
    """Toplam sahne sure_sn brief hedefinden %25'ten fazla saparsa uyari."""
    if not hedef_sn or hedef_sn <= 0 or not sahneler:
        return []
    toplam = round(sum(_pozitif_sure(s) for s in sahneler if isinstance(s, dict)), 2)
    if toplam <= 0:
        return []
    hedef = float(hedef_sn)
    sapma = (toplam - hedef) / hedef
    if abs(sapma) <= SURE_SAPMA_ESIK:
        return []
    yuzde = round(sapma * 100)
    return [
        f"SURE_SAPMASI: senaryo toplam süresi {toplam:g} sn, brief hedefi {hedef:g} sn "
        f"({yuzde:+d}%; sınır ±%{int(SURE_SAPMA_ESIK * 100)})."
    ]


def kopya_sahne_uyarilari(sahneler: list[dict[str, Any]]) -> list[str]:
    """`olay` metni birebir veya %90+ benzer sahne ciftleri icin 'kopya sahne' uyarisi."""
    normlar: list[tuple[str, str]] = []
    for i, s in enumerate(sahneler or [], 1):
        if not isinstance(s, dict):
            continue
        norm = _olay_norm(s.get("olay"))
        if norm:
            sid = str(s.get("id") or f"s{i:02d}")
            normlar.append((sid, norm))
    uyarilar: list[str] = []
    for i in range(len(normlar)):
        id_a, metin_a = normlar[i]
        for j in range(i + 1, len(normlar)):
            id_b, metin_b = normlar[j]
            oran = 1.0 if metin_a == metin_b else difflib.SequenceMatcher(None, metin_a, metin_b).ratio()
            if oran >= KOPYA_BENZERLIK_ESIK:
                uyarilar.append(
                    f"KOPYA_SAHNE: kopya sahne ({id_a} ve {id_b}, olay benzerliği %{round(oran * 100)})."
                )
    return uyarilar


def bos_alan_uyarilari(sahneler: list[dict[str, Any]]) -> list[str]:
    """Ayrintili (detay=True) sahnelerde suresi veya mekani bossa uyari."""
    uyarilar: list[str] = []
    for i, s in enumerate(sahneler or [], 1):
        if not isinstance(s, dict) or not s.get("detay"):
            continue
        sid = str(s.get("id") or f"s{i:02d}")
        eksik = []
        if _pozitif_sure(s) <= 0:
            eksik.append("sure_sn")
        if not str(s.get("mekan") or "").strip():
            eksik.append("mekan")
        if eksik:
            uyarilar.append(f"EKSIK_SAHNE_ALANI: {sid} ayrıntılı sahnesinde boş alan: {', '.join(eksik)}.")
    return uyarilar


def senaryo_uyarilari(sahneler: list[dict[str, Any]], hedef_sn: float | None = None) -> list[str]:
    """Uc H3 senaryo denetiminin birlesik uyari listesi (yalniz uyari, engellemez)."""
    liste = [s for s in (sahneler or []) if isinstance(s, dict)]
    return [
        *sure_sapmasi_uyarisi(liste, hedef_sn),
        *kopya_sahne_uyarilari(liste),
        *bos_alan_uyarilari(liste),
    ]

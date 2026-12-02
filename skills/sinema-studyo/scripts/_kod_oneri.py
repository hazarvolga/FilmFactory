"""Story-to-Motion salt-okunur oneri motoru.

`shotlist.json` icindeki plan metinlerini inceler; baslik karti, jenerik, veri/KPI/zaman cizelgesi
veya mimari/teknik pafta planlari icin `engine="kod"` + uygun sablon (+ `veri_tur`) onerisi uretir.
Yonetmen onayini atlamaz, hicbir dosyayi degistirmez.
"""

from __future__ import annotations

from typing import Any

_KURALLAR: tuple[tuple[str, str | None, tuple[str, ...], float, str], ...] = (
    ("jenerik", None, ("jenerik", "credits", "kapanis yazi", "emegi gecen"), 0.95, "Kapanis/jenerik plani"),
    ("baslik", None, ("baslik karti", "title card", "acilis baslik", "bolum baslik"), 0.90, "Baslik karti plani"),
    ("veri", "zaman", ("zaman cizelgesi", "timeline", "kronoloji", "yillar icinde"), 0.88, "Zaman cizelgesi grafigi"),
    ("veri", "cizgi", ("trend", "artis grafigi", "line chart", "egri", "degisim orani"), 0.86, "Cizgi grafigi plani"),
    ("veri", "kpi", ("kpi", "sayac", "ozet rakam", "toplam gelir", "milyar", "yuzde"), 0.84, "KPI sayac karti"),
    ("veri", "bar", ("grafik", "chart", "karsilastirma", "istatistik", "veri", "tablo"), 0.82, "Veri/bar grafigi"),
    ("mimari", None, ("mimari", "kesit", "kat plani", "bina modeli", "cephe", "bim", "ifc"), 0.85, "Mimari 3B/kesit plani"),
    ("pafta", None, ("teknik pafta", "infografik", "sema", "diyagram", "harita"), 0.78, "Teknik pafta/sema plani"),
)


def plan_kod_onerileri(shotlist: dict[str, Any]) -> list[dict[str, Any]]:
    """Shotlist icindeki her uygun plan icin salt-okunur `kod` sablon onerisi listesi dondurur."""
    shots = shotlist.get("shots") if isinstance(shotlist, dict) else []
    if not isinstance(shots, list):
        return []
    oneriler: list[dict[str, Any]] = []
    for s in shots:
        if not isinstance(s, dict) or not s.get("id"):
            continue
        metin = " ".join(
            str(s.get(k) or "") for k in ("purpose", "notes_tr", "action", "slugline")
        ).lower()
        if not metin.strip():
            continue
        for sablon, veri_tur, kelimeler, guven, gerekce in _KURALLAR:
            if any(k in metin for k in kelimeler):
                oneriler.append({
                    "shot_id": str(s["id"]),
                    "mevcut_engine": str(s.get("engine") or "h3"),
                    "onerilen_engine": "kod",
                    "onerilen_sablon": sablon,
                    "onerilen_veri_tur": veri_tur,
                    "guven": guven,
                    "gerekce": gerekce,
                })
                break
    return oneriler

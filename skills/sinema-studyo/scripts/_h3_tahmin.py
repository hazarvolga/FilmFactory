"""Tek kaynak H3 planlama ve GPU sure tahmini (CX-3).

Tum tuketiciler (gui/backend/routes/shoot.py, oto._gpu_kalemleri, pilot._cekim_engeli)
cekim_kuyrugu.py uzerindeki katman_coz, parca_plani ve parca_sure_tahmini fonksiyonlarini
bu saf modul uzerinden tuketir; ~1.6x guvenli mod carpani yalniz cekim_kuyrugu icinde uygulanir.
"""
from __future__ import annotations

import json
import os
import sys
from collections.abc import Iterable
from pathlib import Path
from typing import Any

_SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
if _SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, _SCRIPTS_DIR)

import cekim_kuyrugu as ck  # noqa: E402


class H3TahminHatasi(ValueError):
    """H3 planlama veya sure tahmininde gecersiz katman/frames girdisi."""


def _json_oku(yol: Path, varsayilan: Any) -> Any:
    try:
        return json.loads(yol.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return varsayilan


def cekim_guvenli_mod(film: Path | str) -> bool:
    """onaylar.json icindeki `guvenli_mod` film ayari (yalniz bool True ise True)."""
    veri = _json_oku(Path(film) / "onaylar.json", {})
    return isinstance(veri, dict) and veri.get("guvenli_mod") is True


def etkin_guvenli_mod(film: Path | str, guvenli_mod: bool | None = False) -> bool:
    """onaylar.json film ayari ile acik/CLI guvenli mod seciminin tek ortak cozumu."""
    return bool(guvenli_mod) or cekim_guvenli_mod(film)


def shot_init_var(shot: dict[str, Any]) -> bool:
    """Planin ilk parcasi i2v/zincir mi (keyframe veya chain_from)."""
    if not isinstance(shot, dict):
        return False
    return bool(str(shot.get("chain_from") or "").strip() or str(shot.get("keyframe") or "").strip())


def frames_dogrula(shot: dict[str, Any]) -> str | None:
    """Planin acik `frames` alanini dogrular; gecerli veya yoksa None, hataliysa Turkce hata metni doner."""
    if not isinstance(shot, dict) or "frames" not in shot:
        return None
    raw = shot.get("frames")
    if raw is None or raw == "":
        return None
    sid = str(shot.get("id") or "?")
    if isinstance(raw, bool):
        return f"{sid}: geçersiz frames={raw!r} (17k+5 ızgarasında tam sayı olmalı: 5, 22, 39, 56, ...)."
    if isinstance(raw, float):
        if not raw.is_integer():
            return f"{sid}: geçersiz frames={raw!r} (17k+5 ızgarasında tam sayı olmalı: 5, 22, 39, 56, ...)."
        n = int(raw)
    elif isinstance(raw, int):
        n = raw
    elif isinstance(raw, str):
        s = raw.strip()
        if not s or not s.lstrip("+-").isdigit():
            return f"{sid}: geçersiz frames={raw!r} (17k+5 ızgarasında tam sayı olmalı: 5, 22, 39, 56, ...)."
        n = int(s)
    else:
        return f"{sid}: geçersiz frames={raw!r} (17k+5 ızgarasında tam sayı olmalı: 5, 22, 39, 56, ...)."
    if not ck.kare_izgarasi(n):
        return f"{sid}: frames={n} 17k+5 ızgarasında değil (5, 22, 39, 56, ... 209)."
    return None


def _id_kumesi_coz(deger: str | Iterable[str] | None) -> set[str] | None:
    if deger is None:
        return None
    if isinstance(deger, str):
        if not deger.strip():
            return None
        return {x.strip() for x in deger.split(",") if x.strip()}
    return {str(x).strip() for x in deger if str(x).strip()}


def _seed_listesi_coz(seed: str | Iterable[int] | None) -> list[int] | None:
    if seed is None:
        return None
    if isinstance(seed, str):
        s = seed.strip()
        if not s:
            return None
        return [int(x.strip()) for x in s.split(",") if x.strip().lstrip("-").isdigit()]
    return [int(x) for x in seed]


def eksik_pickup_idleri(
    film: Path | str,
    raw_shots: list[dict[str, Any]],
    log: list[dict[str, Any]],
    katman: str,
) -> list[str]:
    """Acik/planlandi pickup planlarindan `katman` katmaninda gecerli take'i olmayan H3 kimlikleri."""
    try:
        pickups = ck.pickup_planlari(Path(film), raw_shots)
    except (OSError, ValueError, KeyError, TypeError):
        return []
    cekilen = {
        r.get("shot")
        for r in (log or [])
        if str(r.get("katman") or "").lower() == katman
        and str(r.get("kapi") or "").strip().upper() not in ("HATA", "ONIZLEME")
    }
    return [
        str(p["id"])
        for p in pickups
        if isinstance(p, dict)
        and p.get("id")
        and str(p.get("engine") or "h3").lower() == "h3"
        and p["id"] not in cekilen
    ]


def h3_plani_tahmin(
    film: Path | str,
    katman: str,
    *,
    guvenli_mod: bool | None = False,
    sadece: str | Iterable[str] | None = None,
    oncelik: str | Iterable[str] | None = None,
    seed: str | Iterable[int] | None = None,
    secilenler: bool = False,
    zorla: bool = False,
    pickup_dahil: bool = True,
    olcum_yolu: Path | str | None = None,
    shotlist: dict[str, Any] | None = None,
    take_log: list[dict[str, Any]] | None = None,
    hata_firlat: bool = False,
) -> dict[str, Any]:
    """Tek saf H3 planlama ve sure tahmini yordami.

    Akis: katman_coz(..., aspect, guvenli_mod=etkin) -> parca_plani(..., init=...) ->
    parca_sure_tahmini(..., guvenli_mod=etkin) -> gercek seed adediyle carpim.
    """
    film_dir = Path(film)
    if katman not in ck.KATMAN:
        raise H3TahminHatasi(f"Geçersiz H3 katmanı: {katman!r}")

    etkin = etkin_guvenli_mod(film_dir, guvenli_mod)
    if shotlist is not None:
        sl = shotlist if isinstance(shotlist, dict) else {}
    else:
        sl_ham = _json_oku(film_dir / "03_previz" / "shotlist.json", {})
        sl = sl_ham if isinstance(sl_ham, dict) else {}

    aspect = str(sl.get("aspect") or sl.get("aspect_ratio") or "16:9").strip() or "16:9"
    kt = ck.katman_coz(katman, aspect, olcum_yolu=olcum_yolu, guvenli_mod=etkin)
    katman_kanit = ck.kanit_norm(kt.get("kanit"))
    olcum_modu = ck.olcum_modu_norm(kt.get("olcum_modu"), varsayilan=("guvenli" if etkin else "standart"))
    log = list(take_log) if take_log is not None else ck.take_log_oku(film_dir)

    raw_shots = list(sl.get("shots") or [])
    if pickup_dahil:
        try:
            raw_shots = [*raw_shots, *ck.pickup_planlari(film_dir, raw_shots)]
        except (OSError, ValueError, KeyError, TypeError):
            pass

    shots = [s for s in raw_shots if isinstance(s, dict) and str(s.get("engine") or "h3").lower() == "h3"]

    sadece_ids = _id_kumesi_coz(sadece)
    if sadece_ids is not None:
        shots = [s for s in shots if s.get("id") in sadece_ids]

    oncelik_raw = _id_kumesi_coz(oncelik)
    if oncelik_raw is not None:
        op = {x.upper() for x in oncelik_raw}
        shots = [s for s in shots if str(s.get("priority", "")).upper() in op]

    if secilenler:
        shots = [s for s in shots if ck.secili_take(log, s.get("id"), "taslak")]

    acik_tohumlar = _seed_listesi_coz(seed)
    parca_bilgisi: list[dict[str, Any]] = []
    hatalar: list[str] = []
    toplam_sn = 0.0

    for s in shots:
        sid = str(s.get("id") or "?")
        frames_hata = frames_dogrula(s)
        if frames_hata:
            hatalar.append(frames_hata)
            continue
        init_var = shot_init_var(s)
        try:
            pp = ck.parca_plani(s, kt, init=init_var, zorla=zorla, katman=katman)
        except (SystemExit, ValueError, TypeError) as exc:
            hatalar.append(f"{sid}: parça planı kurulamadı ({exc})")
            continue

        haric = sorted(ck.yasakli_tohumlar(log, pp["shot_id"]))
        secilen_tohumlar = list(acik_tohumlar) if acik_tohumlar else ck.otomatik_tohumlar_sec(s, log)
        seed_sayisi = max(1, len(secilen_tohumlar))
        # DIKKAT: guvenli mod ~1.6x carpani ck.parca_sure_tahmini icinde zaten var; ikinci kez uygulanmaz.
        tek_take_sn = ck.parca_sure_tahmini(katman, pp["parca_kareleri"], ilk_init=init_var, guvenli_mod=etkin)
        plan_sn = tek_take_sn * seed_sayisi
        toplam_sn += plan_sn

        parca_bilgisi.append({
            "shot_id": pp["shot_id"],
            "duration_s": pp["duration_s"],
            "gercek_sure_sn": pp["gercek_sure_sn"],
            "gercek_kare": pp["gercek_kare"],
            "tavan_kare": pp["tavan_kare"],
            "parca_sayisi": pp["parca_sayisi"],
            "parca_sure_sn": pp["parca_sure_sn"],
            "parca_kareleri": list(pp["parca_kareleri"]),
            "kirpildi": pp["kirpildi"],
            "parcalandi": pp["parcalandi"],
            "kanit": pp["kanit"],
            "olcum_modu": pp.get("olcum_modu", olcum_modu),
            "init": init_var,
            "pickup": bool(s.get("pickup_id")),
            "secilen_tohumlar": secilen_tohumlar,
            "haric_tohumlar": haric,
            "seed_sayisi": seed_sayisi,
            "sure_sn": round(plan_sn, 2),
            "sure_dk": round(plan_sn / 60.0, 1),
        })

    if hatalar and hata_firlat:
        raise H3TahminHatasi("; ".join(hatalar))

    min_dk, max_dk = ck.sure_araligi_dk(toplam_sn)
    return {
        "katman": katman,
        "aspect": aspect,
        "w": int(kt["w"]),
        "h": int(kt["h"]),
        "cozunurluk": f"{int(kt['w'])}x{int(kt['h'])}",
        "guvenli_mod": etkin,
        "katman_kanit": katman_kanit,
        "olcum_modu": olcum_modu,
        "parca_bilgisi": parca_bilgisi,
        "plan_sayisi": len(parca_bilgisi),
        "take_sayisi": sum(int(p["seed_sayisi"]) for p in parca_bilgisi),
        "toplam_parca_sayisi": sum(int(p["parca_sayisi"]) for p in parca_bilgisi),
        "toplam_parca_take": sum(int(p["parca_sayisi"]) * int(p["seed_sayisi"]) for p in parca_bilgisi),
        "toplam_sn": round(toplam_sn, 2),
        "toplam_dk": min_dk,
        "ust_dk": max_dk,
        "yeniden_cekim_orani": ck.RED_YENIDEN_CEKIM_ORANI,
        "sure_araligi_dk": {"min_dk": min_dk, "max_dk": max_dk},
        "hatalar": hatalar,
    }

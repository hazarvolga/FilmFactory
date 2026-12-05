"""mix.json plan duzeyi ayarlari: ducking ve dinleme profili. Katmanlar ve diger alanlar korunur."""

from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from fastapi import HTTPException

from ..guards import get_project_dir
from ._io import atomic_write_json

DUCK_VARSAYILAN: dict[str, Any] = {"acik": False, "duck_db": 10.0, "attack_ms": 20.0, "release_ms": 400.0, "esik": 0.03}
DINLEME_PROFILLERI = ("studyo", "kulaklik", "telefon", "tv")


def _mix_plan_guncelle(slug: str, degistir: Callable[[dict[str, Any]], dict[str, Any]]) -> dict[str, Any]:
    mix_path = get_project_dir(slug) / "06_ses" / "mix" / "mix.json"
    plan: dict[str, Any] = {}
    if mix_path.exists():
        try:
            okunan = json.loads(mix_path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise HTTPException(status_code=409, detail="Miks plani okunamadi; once plani duzeltin.") from exc
        plan = okunan if isinstance(okunan, dict) else {}
    yeni = degistir(plan)
    atomic_write_json(mix_path, yeni)
    return yeni


def save_mix_ducking(slug: str, degisiklik: dict[str, Any]) -> dict[str, Any]:
    """mix.json `ducking` kaydini kismi gunceller; verilmeyen alanlar onceki degerini ya da varsayilanini korur."""
    def degistir(plan: dict[str, Any]) -> dict[str, Any]:
        onceki = plan.get("ducking") if isinstance(plan.get("ducking"), dict) else {}
        korunan = {k: onceki[k] for k in DUCK_VARSAYILAN if k in onceki}
        return {**plan, "ducking": {**DUCK_VARSAYILAN, **korunan, **degisiklik}}
    return _mix_plan_guncelle(slug, degistir)["ducking"]


def save_listen_profile(slug: str, profil: str) -> str:
    """mix.json `dinleme_profili`: yalniz onizleme icindir, master ciktisini degistirmez."""
    if profil not in DINLEME_PROFILLERI:
        raise HTTPException(status_code=422, detail=f"Bilinmeyen dinleme profili: {profil}")
    return _mix_plan_guncelle(slug, lambda plan: {**plan, "dinleme_profili": profil})["dinleme_profili"]


def add_sfx_layer(slug: str, katman: dict[str, Any]) -> bool:
    """mix.json `katmanlar`a efekt katmani ekler; ayni dosya ayni zamanda zaten varsa eklemez (False)."""
    eklendi = {"durum": False}

    def degistir(plan: dict[str, Any]) -> dict[str, Any]:
        katmanlar = [k for k in plan.get("katmanlar") or [] if isinstance(k, dict)]
        if any(k.get("file") == katman["file"] and float(k.get("at") or 0) == katman["at"] for k in katmanlar):
            return plan
        eklendi["durum"] = True
        return {**plan, "katmanlar": [*katmanlar, katman]}
    _mix_plan_guncelle(slug, degistir)
    return eklendi["durum"]

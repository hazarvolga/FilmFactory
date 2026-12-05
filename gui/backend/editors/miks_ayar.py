"""mix.json plan duzeyi ayarlari: ducking ve dinleme profili. Katmanlar ve diger alanlar korunur."""

from __future__ import annotations

import json
import threading
from collections.abc import Callable
from typing import Any

from fastapi import HTTPException

from ..guards import get_project_dir
from ._io import atomic_write_json

DUCK_VARSAYILAN: dict[str, Any] = {"acik": False, "duck_db": 10.0, "attack_ms": 20.0, "release_ms": 400.0, "esik": 0.03}
DINLEME_PROFILLERI = ("studyo", "kulaklik", "telefon", "tv")
KATMAN_BAYAT = "Ses katmanı değişti. Miks planını yenile."
_YAZIM_KILIDI = threading.Lock()  # ayni surecte mix.json oku-degistir-yaz adimlari ust uste binmesin


def _mix_plan_guncelle(slug: str, degistir: Callable[[dict[str, Any]], dict[str, Any]]) -> dict[str, Any]:
    mix_path = get_project_dir(slug) / "06_ses" / "mix" / "mix.json"
    with _YAZIM_KILIDI:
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


def _trim_uygula(katman: dict[str, Any], trim: float | None, trim_var: bool) -> dict[str, Any]:
    """`trim` verilmediyse dokunmaz, 0 alanı kaldırır, öbür değer yazar (SPA `withTrim` ile aynı)."""
    if not trim_var:
        return dict(katman)
    kalan = {k: v for k, v in katman.items() if k != "trim"}
    return kalan if not trim else {**kalan, "trim": trim}


def _hedef_katman(katmanlar: list[Any], index: int, file: str) -> dict[str, Any]:
    hedef = katmanlar[index] if 0 <= index < len(katmanlar) else None
    if not isinstance(hedef, dict) or hedef.get("file") != file:
        raise HTTPException(status_code=409, detail=KATMAN_BAYAT)
    return hedef


def update_mix_layer(slug: str, istek: dict[str, Any], trim_var: bool) -> dict[str, Any]:
    """Tek katmanı ekler (`index` None), günceller ya da siler (`sil`); planın öbür alanları ve aradaki yazımlar korunur.

    `index` ile `file` eşleşmezse 409 (plan bu arada değişti). Dosya ve alan denetimi çağıranındır.
    """
    def degistir(plan: dict[str, Any]) -> dict[str, Any]:
        katmanlar = list(plan.get("katmanlar") or []) if isinstance(plan.get("katmanlar"), list) else []
        index, file = istek.get("index"), istek["file"]
        if istek.get("sil"):
            _hedef_katman(katmanlar, index, file)
            yeni = [k for i, k in enumerate(katmanlar) if i != index]
        elif index is None:
            katman = {"file": file, "at": istek["at"], "gain_db": istek["gain_db"], "bus": istek["bus"]}
            yeni = [*katmanlar, _trim_uygula(katman, istek.get("trim"), trim_var)]
        else:
            hedef = _hedef_katman(katmanlar, index, file)
            guncel = {**hedef, "at": istek["at"], "bus": istek["bus"]}
            if istek.get("gain_db") is not None:
                guncel["gain_db"] = istek["gain_db"]
            yeni = [*katmanlar[:index], _trim_uygula(guncel, istek.get("trim"), trim_var), *katmanlar[index + 1:]]
        return {**plan, "katmanlar": yeni}
    return _mix_plan_guncelle(slug, degistir)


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

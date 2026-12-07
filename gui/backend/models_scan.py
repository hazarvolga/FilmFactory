"""Model scan and settings: a thin wrapper over the skill's `_modeller` module (`sinema.py ayar modeller` uses the same code)."""

from __future__ import annotations

import sys
from typing import Any

from fastapi import HTTPException

from .config import SINEMA_PY

if str(SINEMA_PY.parent) not in sys.path:
    sys.path.insert(0, str(SINEMA_PY.parent))
import _modeller  # skill module

ROLES = _modeller.ROLES


def scan() -> dict[str, Any]:
    return _modeller.scan()


def save_cloud(kip: str | None, dusunme: str | None) -> dict[str, Any]:
    try:
        return _modeller.bulut_ayari_kaydet(kip, dusunme)
    except _modeller.ModelHatasi as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


def save(choices: dict[str, str]) -> dict[str, Any]:
    try:
        return _modeller.kaydet(choices)
    except _modeller.ModelHatasi as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

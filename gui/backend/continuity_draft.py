"""Continuity suggestions from the brief and the shot list (local language model). Nothing is saved here.

The core lives in the skill (`_sureklilik.py`) so the autopilot (`sinema.py hikaye sureklilik --yaz`) and the GUI
propose the same characters, locations, objects and times. This wrapper only maps skill errors to HTTP errors.
"""

from __future__ import annotations  # noqa: I001  (skill import must follow brief_draft's sys.path setup)

from collections.abc import Callable
from typing import Any

from fastapi import HTTPException

from .brief_draft import _yorumcu  # noqa: F401  (puts the skill scripts on sys.path)

import _sureklilik  # skill module

GRUPLAR = _sureklilik.GRUPLAR
temiz_id = _sureklilik.temiz_id


def draft_continuity(brief_md: str, shots: list[dict[str, Any]],
                     gonder: Callable[[dict[str, Any]], dict[str, Any]] | None = None, anlatim: str = "") -> dict[str, Any]:
    """Returns {oneri: {...}, uyarilar: [...]}; raises HTTPException with a plain reason on failure."""
    try:
        return _sureklilik.oner(brief_md, shots, gonder=gonder, anlatim=anlatim)
    except _sureklilik.OneriHatasi as exc:
        raise HTTPException(status_code=exc.kod, detail=exc.mesaj) from exc

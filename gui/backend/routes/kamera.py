"""Kamera katalogu (plan olcegi, aci, hareket) for GUI select boxes. Read-only; wraps skill `_kamera`."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from .. import models_scan  # noqa: F401  (puts the skill scripts on sys.path)

import _kamera  # skill module, on sys.path via models_scan  # isort: skip

router = APIRouter(tags=["kamera"])


@router.get("/kamera/katalog")
def camera_catalog() -> dict[str, Any]:
    return _kamera.katalog_ozeti()

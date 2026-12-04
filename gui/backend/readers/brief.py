"""Read-only parsers for project brief and continuity metadata."""

from __future__ import annotations

from typing import Any

from ..guards import get_project_dir
from ._core import (
    _check_gates,
    _count_brief_lines,
    _normalize_aspect,
    _normalize_territory,
    _read_json,
    film_uses_h3,
)


def read_brief(slug: str) -> dict[str, Any]:
    film_dir = get_project_dir(slug)
    brief_path = film_dir / "00_brief" / "brief.md"
    shotlist = _read_json(film_dir / "03_previz" / "shotlist.json", {}) or {}
    content = brief_path.read_text(encoding="utf-8", errors="replace") if brief_path.exists() else ""
    brief_err, h3_err = _check_gates(film_dir, shotlist)
    anlatim_path = film_dir / "00_brief" / "anlatim.md"
    return {
        "slug": slug,
        "brief_md": content,
        "anlatim": anlatim_path.read_text(encoding="utf-8", errors="replace") if anlatim_path.exists() else "",
        "content_line_count": _count_brief_lines(brief_path),
        "territory": _normalize_territory(shotlist.get("territory")),
        "h3_lisans_kabul": shotlist.get("h3_lisans_kabul") is True,
        "remotion_lisans_kabul": shotlist.get("remotion_lisans_kabul") is True,
        "h3_gerekli": film_uses_h3(shotlist),
        "aspect": _normalize_aspect(shotlist.get("aspect")),
        "fps": int(shotlist.get("fps") or 24),
        "brief_gate_error": brief_err,
        "h3_gate_error": h3_err,
    }


def read_continuity(slug: str) -> dict[str, Any]:
    film_dir = get_project_dir(slug)
    cont_path = film_dir / "continuity.json"
    data = _read_json(cont_path, {}) or {}
    return {
        "slug": slug,
        "continuity": data,
    }

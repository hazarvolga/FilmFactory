"""Read-only parsers for project brief and continuity metadata."""

from __future__ import annotations

from pathlib import Path
import sys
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

_REPO_ROOT = Path(__file__).resolve().parents[3]
_SKILL_SCRIPTS = str(_REPO_ROOT / "skills" / "sinema-studyo" / "scripts")
if _SKILL_SCRIPTS not in sys.path:
    sys.path.insert(0, _SKILL_SCRIPTS)

import _tarif_denetim  # skill module  # isort: skip
_H3_LICENSE_CANDIDATES = (
    "vendor/videoturko/docs/LISANS_UYARISI.md",
    "skills/sinema-studyo/references/lisans.md",
)


def _read_h3_license(repo_root: Path | None = None) -> tuple[str, str]:
    """Yerel MiniMax H3 lisans referans dosyasini salt-okunur okur -> (goreli_yol, tam_metin)."""
    kok = _REPO_ROOT if repo_root is None else Path(repo_root)
    for rel in _H3_LICENSE_CANDIDATES:
        yol = kok / rel
        if yol.is_file():
            try:
                return rel, yol.read_text(encoding="utf-8", errors="replace")
            except OSError:
                continue
    return "", ""


def read_brief(slug: str) -> dict[str, Any]:
    film_dir = get_project_dir(slug)
    brief_path = film_dir / "00_brief" / "brief.md"
    shotlist = _read_json(film_dir / "03_previz" / "shotlist.json", {}) or {}
    content = brief_path.read_text(encoding="utf-8", errors="replace") if brief_path.exists() else ""
    brief_err, h3_err = _check_gates(film_dir, shotlist)
    anlatim_path = film_dir / "00_brief" / "anlatim.md"
    h3_license_path, h3_license_text = _read_h3_license()
    return {
        "slug": slug,
        "brief_md": content,
        "anlatim": anlatim_path.read_text(encoding="utf-8", errors="replace") if anlatim_path.exists() else "",
        "content_line_count": _count_brief_lines(brief_path),
        "territory": _normalize_territory(shotlist.get("territory")),
        "h3_lisans_kabul": shotlist.get("h3_lisans_kabul") is True,
        "h3_license_path": h3_license_path,
        "h3_license_text": h3_license_text,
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
        "yeni_oneriler": _tarif_denetim.yeni_oneriler_birlestir(film_dir),
        "donem_uyarilari": _tarif_denetim.donem_uyarilari_hesapla(film_dir),
    }

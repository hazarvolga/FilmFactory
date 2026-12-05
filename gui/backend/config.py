"""FilmFactory Studio GUI configuration and allowlisted sinema.py paths."""

import json
import os
import re
import sys
from pathlib import Path

FILMFACTORY_ROOT = Path(
    os.environ.get("FILMFACTORY_ROOT")
    or Path(__file__).resolve().parents[2]
).resolve()

FILMLER_DIR = Path(
    os.environ.get("SINEMA_FILMLER") or (FILMFACTORY_ROOT / "Filmler")
).resolve()

_VIDEOTURKO_PYTHON = FILMFACTORY_ROOT / "vendor" / "videoturko" / ".venv" / "bin" / "python"
# FILMFACTORY_PYTHON overrides; otherwise the videoturko venv when present, else the interpreter running the GUI.
VENV_PYTHON = Path(os.environ.get("FILMFACTORY_PYTHON") or (_VIDEOTURKO_PYTHON if _VIDEOTURKO_PYTHON.exists() else sys.executable))
SINEMA_PY = FILMFACTORY_ROOT / "skills" / "sinema-studyo" / "scripts" / "sinema.py"
HOMEBREW_BIN = "/opt/homebrew/bin"

GUI_DIR = FILMFACTORY_ROOT / "gui"
GUI_DIST_DIR = GUI_DIR / "frontend" / "dist"

CONFIG_DIR = Path(
    os.environ.get("SINEMA_KUYRUK") or (Path.home() / ".config" / "sinema-studyo")
)
QUEUE_FILE = CONFIG_DIR / "kuyruk.json"
QUEUE_DUR_FILE = CONFIG_DIR / "DUR"
GPU_LOCK_FILE = CONFIG_DIR / "gpu.lock"



def sinema_version() -> str:
    """Installed sinema-studyo version, read from the skill itself (never hardcoded here)."""
    try:
        m = re.search(r'^SURUM\s*=\s*"([^"]+)"', (SINEMA_PY.parent / "_ortak.py").read_text(encoding="utf-8"), re.MULTILINE)
    except OSError:
        return "?"
    return m.group(1) if m else "?"


def mlx_rss_limit_gb() -> float:
    """H3 preflight ceiling for MLX-Serve memory: same config key the skill gate uses (_kapi.mlx_bellek_sorunu)."""
    path = Path(os.environ.get("SINEMA_CONFIG") or (CONFIG_DIR / "config.json")).expanduser()
    try:
        return float(json.loads(path.read_text(encoding="utf-8")).get("h3_mlx_rss_gb_max", 4))
    except (OSError, ValueError, AttributeError):
        return 4.0


HOST = "127.0.0.1"
PORT = int(os.environ.get("FILMFACTORY_GUI_PORT", "8742"))
MLX_SERVE_URL = os.environ.get("MLX_SERVE_URL", "http://127.0.0.1:11234").rstrip("/")

# Exact subcommands defined in skills/sinema-studyo/scripts/sinema.py (KOMUT dict)
ALLOWED_SUBCOMMANDS = frozenset({
    "doctor",
    "onay",
    "niyet",
    "hikaye",
    "ayar",
    "baslat",
    "durum",
    "storyboard",
    "medya",
    "cekim",
    "prompt",
    "kod",
    "motor",
    "kare",
    "kurgu",
    "besteci",
    "ses",
    "vurus",
    "miks",
    "renk",
    "bitir",
    "lisans",
    "dublaj",
    "sosyal",
    "afis",
    "inceleme",
    "kuyruk",
    "arsiv",
    "gorsel",
    "dinamik",
    "oto",
    "pilot",
    "bulut",
    "unity",
    "blender",
    "teslim",
})

# Mirror _ortak.H3_YASAKLI_BOLGE for fast validation before subprocess calls
H3_FORBIDDEN_TERRITORIES = frozenset({
    "EU", "AB", "EUROPE", "AVRUPA", "UK", "GB", "KR", "US", "USA", "ABD",
    "GLOBAL", "WORLD", "WW", "DUNYA", "DÜNYA", "INTERNATIONAL", "ULUSLARARASI",
    "AT", "BE", "BG", "HR", "CY", "CZ", "DK", "EE", "FI", "FR", "DE", "GR",
    "EL", "HU", "IE", "IT", "LV", "LT", "LU", "MT", "NL", "PL", "PT", "RO",
    "SK", "SI", "ES", "SE",
})

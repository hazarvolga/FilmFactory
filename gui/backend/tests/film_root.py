"""Test film root: GUI tests never read or write the real Filmler folder.

Builds a throwaway root with a new-line film (approval gates enforced) and a legacy film,
and points the backend at it before `gui.backend` is imported.
"""
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
SCRIPTS = REPO / "skills" / "sinema-studyo" / "scripts"
if str(SCRIPTS.parent / "tests") not in sys.path:
    sys.path.insert(0, str(SCRIPTS.parent / "tests"))
from yardimci import DURAGAN  # skill tests static-shot card; no model call

ROOT = Path(tempfile.mkdtemp(prefix="ff_gui_test_"))
os.environ["SINEMA_FILMLER"] = str(ROOT)
os.environ["SINEMA_CONFIG"] = str(ROOT / "yok.json")
os.environ["PATH"] = "/opt/homebrew/bin" + os.pathsep + os.environ.get("PATH", "")

NEW_FILM, LEGACY_FILM, INTENT_FILM, ORDER_FILM = "yeni-film", "eski-film", "niyet-film", "sira-film"
BRIEF = ("# Brief\n\n- Amac: test\n- Sure hedefi: 10 sn\n- Platform ve en-boy orani: YouTube 16:9\n"
         "- Gosterim bolgesi: TR\n- Ton: sakin\n- GPU butcesi: 1 saat\n")


def _build(slug: str, legacy: bool) -> None:
    film = ROOT / slug
    if legacy:
        (film / "04_cekim").mkdir(parents=True)        # an existing folder gets no hat_surumu
    subprocess.run([sys.executable, str(SCRIPTS / "film_baslat.py"), slug, "--kok", str(ROOT)],
                   check=True, capture_output=True)
    (film / "00_brief" / "brief.md").write_text(BRIEF, encoding="utf-8")
    sl_path = film / "03_previz" / "shotlist.json"
    sl = json.loads(sl_path.read_text(encoding="utf-8"))
    base = sl["shots"][0]
    sl.update(territory=["TR"], h3_lisans_kabul=True)
    sl["shots"] = []
    for i, size in enumerate(("Wide shot", "Close-up"), 1):
        kf = f"03_previz/keyframes/sc01_sh0{i}__taslak__s42.png"
        (film / kf).parent.mkdir(parents=True, exist_ok=True)
        (film / kf).write_bytes(f"kare-{i}".encode())
        sl["shots"].append(dict(base, id=f"sc01_sh0{i}", size=size, action="a slow walk", keyframe=kf, beat=str(i)))
    sl_path.write_text(json.dumps(sl, indent=1), encoding="utf-8")
    (film / "03_previz" / "storyboard_p1.png").write_bytes(b"tahta")
    if not legacy:
        _write_intent_cards(film, [s["id"] for s in sl["shots"]])
    cue = {"id": "1M1", "giris": 0, "cikis": 8, "tema": "A", "adaylar": []}
    (film / "06_ses" / "cue_sheet.json").write_text(json.dumps({"fps": 24, "cues": [cue]}), encoding="utf-8")


def _sinema(*args: str) -> None:
    subprocess.run([sys.executable, str(SCRIPTS / "sinema.py"), *args], check=True, capture_output=True)


def _write_intent_cards(film: Path, shot_ids: list) -> None:
    """2.6 films need a niyet card per shot; written from a file so no language model runs."""
    card = film.parent / f"{film.name}_kart.json"
    card.write_text(json.dumps(DURAGAN, ensure_ascii=False), encoding="utf-8")
    for sid in shot_ids:
        _sinema("niyet", "yaz", str(film), sid, f"{sid} icin yonetmenin cumlesi", "--kart", str(card))


def approve_intent(slug: str, shot_ids=("sc01_sh01", "sc01_sh02")) -> None:
    """The GUI has no niyet screen yet (roadmap piece 4); tests approve the gate through the CLI."""
    for sid in shot_ids:
        _sinema("onay", "ver", str(ROOT / slug), "--kapi", "niyet", "--shot", sid, "--not", "kart dogru")


_build(NEW_FILM, legacy=False)
_build(LEGACY_FILM, legacy=True)
_build(INTENT_FILM, legacy=False)
_build(ORDER_FILM, legacy=True)

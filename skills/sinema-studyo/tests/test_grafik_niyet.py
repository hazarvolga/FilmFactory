"""P0-3: Grafik / motion-graphic niyetlerde 'Cinematic film still' zorlanmaz ve renk/hex ipuclari korunur."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import gorsel  # noqa: E402
import mlx_medya  # noqa: E402
import niyet  # noqa: E402
from yardimci import _film, _shot  # noqa: E402


def test_grafik_niyet_algilama():
    assert gorsel.grafik_niyet_mi({"engine": "kod"}) is True
    assert gorsel.grafik_niyet_mi({"niyet": {"soz": "Koyu grafit teknik pafta, düz grafik tasarım"}}) is True
    assert gorsel.grafik_niyet_mi({"action": "isometric wireframe model"}) is True
    assert gorsel.grafik_niyet_mi({"notes_tr": "3B tel kafes kesiti"}) is True
    assert gorsel.grafik_niyet_mi({"id": "s1"}, {"capture_lock": "controlled linear motion graphic transitions"}) is True
    assert gorsel.grafik_niyet_mi({"id": "s1", "action": "a man walks in the rain"},
                                  {"capture_lock": "35mm cinema camera, natural light"}) is False


def test_still_prompt_grafik_planda_cinematic_ve_neutral_color_zorlamaz(tmp_path):
    film = tmp_path / "film"
    (film / "00_brief").mkdir(parents=True)
    (film / "03_previz").mkdir(parents=True)
    (film / "00_brief" / "brief.md").write_text("- Referanslar: Koyu grafit teknik pafta (#0F1115)\n", encoding="utf-8")
    (film / "continuity.json").write_text(json.dumps({
        "capture_lock": "Fixed orthographic and isometric technical camera, sharp vector line clarity, motion graphic",
        "grade_lock": "neutral natural color, soft contrast, no stylized color grade",
        "locations": {}, "characters": {}, "objects": {}, "time_of_day": {},
    }), encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": [{
        "id": "sc01_sh02", "engine": "h3",
        "start_state": "Technical blue (#38BDF8) 3D IFC wireframe on dark graphite (#0F1115) sheet",
        "niyet": {"soz": "Koyu grafit teknik pafta üzerinde teknik mavi (#38BDF8) tel kafes; düz grafik tasarım"},
    }]}), encoding="utf-8")
    prompt = mlx_medya.still_prompt(film, "sc01_sh02")
    assert "Cinematic film still" not in prompt
    assert "Neutral natural color" not in prompt
    assert "Flat editorial motion graphic design frame" in prompt
    assert "#38BDF8" in prompt and "#0F1115" in prompt


def test_still_prompt_sinematik_planda_eski_bicimi_korur(tmp_path):
    film = tmp_path / "film"
    (film / "03_previz").mkdir(parents=True)
    (film / "continuity.json").write_text(json.dumps({
        "capture_lock": "35mm film camera, natural light",
        "grade_lock": "neutral natural color, soft contrast, no stylized color grade",
        "locations": {}, "characters": {}, "objects": {}, "time_of_day": {},
    }), encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": [{
        "id": "sc01_sh01", "size": "Wide shot", "angle": "eye-level", "start_state": "A wooden ship in fog",
    }]}), encoding="utf-8")
    prompt = mlx_medya.still_prompt(film, "sc01_sh01")
    assert prompt.startswith("Cinematic film still.")
    assert "Neutral natural color, soft contrast" in prompt


def test_gorsel_kare_grafik_planda_photographic_zorlamaz(tmp_path, capsys):
    film = _film(tmp_path, shots=["sc01_sh01"])
    plan = {"id": "sc01_sh01", "engine": "kod", "start_state": "Dark graphite (#0F1115) grid with technical blue wireframe",
            "niyet": {"plan_turu": "duragan", "soz": "Koyu grafit teknik pafta, düz grafik tasarım"}}
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": [plan]}), encoding="utf-8")
    a = argparse.Namespace(film=str(film), shot="sc01_sh01", aday=1, seed=42, mod="foto", dry_run=True, hangi="baslangic")
    gorsel.k_kare(a)
    cikti = capsys.readouterr().out
    assert "photographic film still" not in cikti
    assert "flat 2D editorial motion graphic design frame" in cikti


def test_niyet_yaz_hex_ve_grafik_ipuclarini_start_state_icinde_korur(tmp_path):
    film = _film(tmp_path, shots=["sc01_sh02"])
    terse_model = {
        "plan_turu": "duragan", "asil_an": "Kesit ayrışır", "baslangic": "Teknik pafta üzerinde kesit görülür.",
        "bitis": "Kesit sabit kalır.", "ses_olayi": "", "kesilemez": False,
        "en": {
            "ozne": "The technical drawing",
            "hedef": "The automatic quantity takeoff lines",
            "eylem": "separates cleanly",
            "baslangic": "Section seen on the technical sheet",
            "bitis": "Section remains separated",
            "ses": "",
        },
    }
    soz = ("Koyu grafit teknik pafta (#0F1115) üzerinde teknik mavi (#38BDF8) 3B IFC "
           "kolon-kiriş-döşeme tel kafes kesitinin ayrışması; düz grafik tasarım.")
    niyet.yaz(film, "sc01_sh02", soz, yorumla=lambda s, mevcut=None: terse_model)
    start = _shot(film, "sc01_sh02")["start_state"]
    assert "#0F1115" in start and "#38BDF8" in start
    assert "dark graphite" in start.lower()
    assert "technical blue" in start.lower()
    assert "wireframe" in start.lower()
    assert "flat graphic design" in start.lower()

"""B-04: continuity.json'daki kacinilacaklar_en metindir (_sureklilik.py); zengin prompt girdisi onu harflere bolmez."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _prompt_zengin as pz  # noqa: E402
from test_prompt_zengin import CONT, _film, _plan  # noqa: E402


def test_metin_kacinilacaklar_maddelere_ayrilir(tmp_path):
    film = _film(tmp_path, cont={**CONT, "kacinilacaklar_en": "no people, no crew,  no whip pan, "})
    girdi = pz.girdi_kur(film, _plan(film))
    assert girdi["kacinilacaklar"] == ["no people", "no crew", "no whip pan"]


def test_liste_kacinilacaklar_aynen_kalir(tmp_path):
    film = _film(tmp_path, cont={**CONT, "kacinilacaklar_en": ["no people", " ", "no crew"]})
    girdi = pz.girdi_kur(film, _plan(film))
    assert girdi["kacinilacaklar"] == ["no people", "no crew"]

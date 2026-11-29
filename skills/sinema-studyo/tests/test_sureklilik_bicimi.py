"""continuity.json kayitlari: duz metin ve sozluk bicimi her yerde ayni okunur; onaylama tarifi korur."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _ortak  # noqa: E402
import gorsel  # noqa: E402
import mlx_medya  # noqa: E402


def test_tarif_her_iki_bicimden_okunur():
    assert _ortak.sureklilik_tarifi("a rainy kitchen") == "a rainy kitchen"
    assert _ortak.sureklilik_tarifi({"description": "a kitchen", "ref": "x.png"}) == "a kitchen"
    assert _ortak.sureklilik_tarifi({"lock_tokens": "old man"}) == "old man"
    assert _ortak.sureklilik_tarifi(None) == ""
    assert _ortak.sureklilik_ref("metin") is None and _ortak.sureklilik_ref({"ref": "r.png"}) == "r.png"


def _film(tmp_path, cont):
    film = tmp_path / "film"
    (film / "03_previz").mkdir(parents=True)
    plan = {"id": "a", "size": "Wide shot", "characters": ["kaptan"], "location": "mutfak", "time": "sabah",
            "start_state": "an empty table"}
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": [plan]}), encoding="utf-8")
    (film / "continuity.json").write_text(json.dumps(cont), encoding="utf-8")
    return film


def test_keyframe_istemi_sozluk_kayittan_tarifi_alir(tmp_path):
    film = _film(tmp_path, {"characters": {"kaptan": {"description": "a weathered captain", "ref": "r.png"}},
                            "locations": {"mutfak": "a small kitchen"}, "time_of_day": {"sabah": {"description": "grey dawn"}}})
    istem = mlx_medya.still_prompt(film, "a")
    assert "A weathered captain" in istem and "A small kitchen" in istem and "Grey dawn" in istem
    assert "{" not in istem and "ref" not in istem


def test_onayla_duz_metin_kaydi_sozluge_cevirir_tarifi_korur(tmp_path):
    film = _film(tmp_path, {"locations": {"mutfak": "a small kitchen"}})
    ref = film / "01_bible" / "referans" / "mekan" / "mutfak__plaka__s42.png"
    ref.parent.mkdir(parents=True)
    ref.write_bytes(b"png")
    gorsel.k_onayla(argparse.Namespace(film=str(film), karakter=None, mekan="mutfak", dosya=str(ref), stres=None))
    kayit = json.loads((film / "continuity.json").read_text(encoding="utf-8"))["locations"]["mutfak"]
    assert kayit == {"description": "a small kitchen", "ref": "01_bible/referans/mekan/mutfak__plaka__s42.png", "kaynak": "yonetmen"}

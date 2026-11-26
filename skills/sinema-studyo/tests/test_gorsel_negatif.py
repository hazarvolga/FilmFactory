"""Referans uretimi: sabit negatif liste + guidance, 3 gorunumlu karakter panosu, ekransiz mekan istemi. Model calismaz."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import gorsel  # noqa: E402


def _film(tmp_path, monkeypatch, cont):
    film = tmp_path / "film"
    film.mkdir()
    (film / "continuity.json").write_text(json.dumps(cont), encoding="utf-8")
    monkeypatch.setattr(gorsel._ortak, "film_yolu", lambda f: film)
    monkeypatch.setattr(gorsel._ortak, "ayarlar", lambda: {})
    cagrilar = []
    monkeypatch.setattr(gorsel, "calistir_motor", lambda islem, prompt, cikti, w, h, seed, g, dry, negatif="": cagrilar.append(
        dict(islem=islem, prompt=prompt, negatif=negatif)))
    return film, cagrilar


def _args(film, **kw):
    d = dict(film=str(film), ad="x", tarif=None, kaynak=None, aday=1, seed=42, dry_run=False, negatif="")
    d.update(kw)
    return argparse.Namespace(**d)


def test_negatif_listesi_birlesir(monkeypatch):
    monkeypatch.setattr(gorsel._ortak, "ayarlar", lambda: {})
    s = gorsel.negatif_listesi("karakter", {"kacinilacaklar_en": "crenellated castle"}, "red hat")
    assert "extra head" in s and s.endswith("crenellated castle, red hat")
    assert "whiteboard" in gorsel.negatif_listesi("mekan") and "extra head" not in gorsel.negatif_listesi("mekan")


def test_mlx_serve_negatifi_guidance_ile_gonderir(capsys, monkeypatch, tmp_path):
    monkeypatch.setattr(gorsel._ortak, "ayarlar", lambda: {})
    gorsel.calistir_motor("t2i", "a room", tmp_path / "o.png", 640, 384, 1, (), dry=True, negatif="text, wires")
    out = capsys.readouterr().out
    assert "negative_prompt" in out and "guidance_scale" in out and "2.5" in out
    gorsel.calistir_motor("t2i", "a room", tmp_path / "o.png", 640, 384, 1, (), dry=True)
    assert "negative_prompt" not in capsys.readouterr().out


def test_karakter_panosu_uc_gorunum_ve_negatif(tmp_path, monkeypatch):
    film, cagrilar = _film(tmp_path, monkeypatch, {"characters": {"x": "an old captain"}, "kacinilacaklar_en": "hat"})
    gorsel.k_karakter(_args(film))
    c = cagrilar[0]
    assert c["islem"] == "t2i" and "Three full-body views" in c["prompt"] and "back view" in c["prompt"] and "close-up portrait" not in c["prompt"]
    assert "exactly one head per view" in c["prompt"] and "extra head" in c["negatif"] and c["negatif"].endswith("hat")


def test_mekan_istemi_ekran_yalniz_tarif_isterse(tmp_path, monkeypatch):
    film, cagrilar = _film(tmp_path, monkeypatch, {"locations": {"x": "a stone alley at night", "y": "a control room with monitors"}})
    gorsel.k_mekan(_args(film))
    gorsel.k_mekan(_args(film, ad="y"))
    gece, oda = cagrilar
    assert "screens" not in gece["prompt"] and "screens" in gece["negatif"] and "no invented or substituted landmarks" in gece["prompt"]
    assert "screens and displays" in oda["prompt"] and "screens" not in oda["negatif"].replace("whiteboard", "")

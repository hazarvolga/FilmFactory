"""Sabitleme paketi: GUI'de yasayan dosya yazicilari skill komutlari. Hicbir model calismaz."""
import argparse
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import gorsel  # noqa: E402
import hikaye  # noqa: E402

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 16


def _film(tmp_path, monkeypatch, cont=None, shots=None):
    film = tmp_path / "film"
    (film / "03_previz" / "keyframes").mkdir(parents=True)
    (film / "00_brief").mkdir(parents=True)
    (film / "continuity.json").write_text(json.dumps(cont or {"objects": {"gemi": "a galleon"}}), encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": shots or [{"id": "p1"}, {"id": "p2", "props": ["gemi", "baska"]}]}), encoding="utf-8")
    monkeypatch.setattr(gorsel._ortak, "film_yolu", lambda f: film)
    monkeypatch.setattr(hikaye._ortak, "film_yolu", lambda f: film)
    return film


def _a(**kw):
    d = dict(film="f", karakter=None, mekan=None, nesne=None, saat=None, kare=None, dosya=None, planlar="", metin=None, json=False)
    d.update(kw)
    return argparse.Namespace(**d)


def test_kare_al_storyboard_karesini_kopyalar_ozgunu_korur(tmp_path, monkeypatch, capsys):
    film = _film(tmp_path, monkeypatch)
    (film / "03_previz" / "keyframes" / "a.png").write_bytes(PNG)
    gorsel.k_kare_al(_a(mekan="oda", kare="03_previz/keyframes/a.png"))
    hedef = film / "01_bible" / "referans" / "mekan" / "oda__kare__a.png"
    assert hedef.read_bytes() == PNG and (film / "03_previz" / "keyframes" / "a.png").exists()
    for kotu in ("continuity.json", "../../etc/passwd", "03_previz/shotlist.json"):
        with pytest.raises(SystemExit):
            gorsel.k_kare_al(_a(mekan="oda", kare=kotu))
    with pytest.raises(SystemExit):  # tam olarak biri
        gorsel.k_kare_al(_a(kare="03_previz/keyframes/a.png"))
    with pytest.raises(SystemExit):  # guvensiz kimlik
        gorsel.k_kare_al(_a(mekan="../x", kare="03_previz/keyframes/a.png"))


def test_foto_ekle_yalniz_gercek_gorsel_kabul_eder(tmp_path, monkeypatch):
    film = _film(tmp_path, monkeypatch)
    foto = tmp_path / "f.png"
    foto.write_bytes(PNG)
    gorsel.k_foto_ekle(_a(mekan="galata", dosya=str(foto)))
    gorsel.k_foto_ekle(_a(mekan="galata", dosya=str(foto)))
    kl = film / "01_bible" / "referans" / "mekan"
    assert (kl / "galata__foto__1.png").exists() and (kl / "galata__foto__2.png").exists()
    kotu = tmp_path / "k.png"
    kotu.write_bytes(b"MZ degil gorsel")
    with pytest.raises(SystemExit):
        gorsel.k_foto_ekle(_a(mekan="galata", dosya=str(kotu)))
    with pytest.raises(SystemExit):
        gorsel.k_foto_ekle(_a(mekan="galata", dosya=str(tmp_path / "yok.png")))


def test_nesne_plan_yazar_ve_digerlerinden_cikarir(tmp_path, monkeypatch):
    film = _film(tmp_path, monkeypatch)
    gorsel.k_nesne_plan(_a(nesne="gemi", planlar="p1"))
    shots = {s["id"]: s for s in json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))["shots"]}
    assert shots["p1"]["props"] == ["gemi"] and shots["p2"]["props"] == ["baska"]
    assert (film / "03_previz" / "shotlist.json.bak").exists()
    with pytest.raises(SystemExit):
        gorsel.k_nesne_plan(_a(nesne="gemi", planlar="yok_plan"))
    with pytest.raises(SystemExit):
        gorsel.k_nesne_plan(_a(nesne="kayitsiz", planlar="p1"))


def test_hikaye_anlatim_kaydeder_yedekler_ve_sinirlar(tmp_path, monkeypatch):
    film = _film(tmp_path, monkeypatch)
    hikaye.k_anlatim(_a(metin="ilk anlatim"))
    hikaye.k_anlatim(_a(metin="ikinci anlatim"))
    p = film / "00_brief" / "anlatim.md"
    assert p.read_text(encoding="utf-8").strip() == "ikinci anlatim" and p.with_name("anlatim.md.bak").read_text(encoding="utf-8").strip() == "ilk anlatim"
    with pytest.raises(SystemExit):
        hikaye.k_anlatim(_a(metin="  "))
    with pytest.raises(SystemExit):
        hikaye.k_anlatim(_a(metin="x" * (hikaye.MAX_ANLATIM + 1)))

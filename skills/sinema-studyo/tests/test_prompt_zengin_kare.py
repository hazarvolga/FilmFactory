"""Pilotun keyframe yolu (`gorsel kare`): taze zengin prompt varsa durağan bölümler, yoksa bugünkü istem aynen."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _prompt_zengin as pz  # noqa: E402
import gorsel  # noqa: E402
from test_prompt_zengin import CONT, _film, _yanit  # noqa: E402

KURAL = "Characters always face their physical task unless scripted as POV reaction."


def _kur(tmp_path, monkeypatch):
    film = _film(tmp_path, cont={**CONT, "gorsel_kurallar": {"bakis_yonu": KURAL}})
    monkeypatch.setattr(gorsel._ortak, "film_yolu", lambda f: film)
    return film


def _istem(monkeypatch, film, mod="foto"):
    yakala = []
    monkeypatch.setattr(gorsel, "calistir_motor", lambda islem, prompt, *a, **kw: yakala.append(prompt))
    gorsel.k_kare(argparse.Namespace(film=str(film), shot="sc01_sh01", aday=1, seed=42, mod=mod, dry_run=True,
                                     hangi="baslangic"))
    return yakala[0]


def _zenginle(film):
    pz.kaydet(film, "sc01_sh01", pz.uret(film, "sc01_sh01", gonder=lambda g: _yanit()))


def test_taze_zengin_kayitta_duragan_bolumler_kullanilir(tmp_path, monkeypatch):
    film = _kur(tmp_path, monkeypatch)
    _zenginle(film)
    p = _istem(monkeypatch, film)
    assert "Close-up pushing slowly into an extreme close-up" in p and "only sharp human eyes visible" in p
    assert "Rough oak crate planks" in p and "amber glow lantern sliver" in p and "no LUT look" in p
    assert "push-in toward the slit" not in p and "No glowing eyes" not in p          # kamera ve Avoid girmez
    assert "Continuity lock:" not in p and "Subject & Action" not in p and "End state" not in p
    assert "Kutu/Örtü" not in p                                                     # Turkce eylem yerine zengin metin


def test_keyframe_kurallari_zengin_kayitta_da_korunur(tmp_path, monkeypatch):
    film = _kur(tmp_path, monkeypatch)
    once = _istem(monkeypatch, film)
    _zenginle(film)
    sonra = _istem(monkeypatch, film)
    assert KURAL.rstrip(".") in once and KURAL.rstrip(".") in sonra
    kuyruk = once.split(KURAL.rstrip("."))[1]
    assert sonra.endswith(kuyruk)                                                    # kurallar + stil eki degismez


def test_kayit_yoksa_ya_da_bayatsa_istem_aynen(tmp_path, monkeypatch):
    film = _kur(tmp_path, monkeypatch)
    once = _istem(monkeypatch, film)
    _zenginle(film)
    yol = film / "03_previz" / "shotlist.json"
    sl = json.loads(yol.read_text(encoding="utf-8"))
    sl["shots"][0]["prompt_zengin"]["girdi_imzasi"] = "0" * 64
    yol.write_text(json.dumps(sl, ensure_ascii=False), encoding="utf-8")
    assert _istem(monkeypatch, film) == once


def test_eskiz_modunda_zengin_kullanilmaz(tmp_path, monkeypatch):
    film = _kur(tmp_path, monkeypatch)
    once = _istem(monkeypatch, film, mod="eskiz")
    _zenginle(film)
    assert _istem(monkeypatch, film, mod="eskiz") == once

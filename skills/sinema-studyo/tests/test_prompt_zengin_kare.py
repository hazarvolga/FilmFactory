"""Pilotun keyframe yolu (`gorsel kare`): taze zengin prompt varsa durağan bölümler, yoksa bugünkü istem aynen."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _prompt_zengin as pz  # noqa: E402
import gorsel  # noqa: E402
from test_prompt_zengin import CONT, PLAN, _film, _yanit  # noqa: E402

KURAL = "Characters always face their physical task unless scripted as POV reaction."


def _kur(tmp_path, monkeypatch, plan=None, cont=None):
    film = _film(tmp_path, plan=plan, cont={**(cont or CONT), "gorsel_kurallar": {"bakis_yonu": KURAL}})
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
    assert "Close-up pushing slowly into an extreme close-up" in p and "hidden watcher" in p
    assert "Rough oak crate planks" in p and "amber glow lantern sliver" in p
    assert "only sharp human eyes visible" not in p and "staring into the lens" not in p   # eylem (subject_action) girmez
    assert "no LUT look" not in p and "no film grain" not in p                             # FLUX olumsuzlamayi anlamaz (M9)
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


# ---------------------------------------------------------------- I6 acilis karesi yalniz baslangic durumunu cizer

def test_i6_start_state_girer_bitis_ve_eylem_girmez(tmp_path, monkeypatch):
    plan = {**PLAN, "start_state": "the watcher's eyes are half-closed behind the dark slit"}
    film = _kur(tmp_path, monkeypatch, plan=plan)
    _zenginle(film)
    p = _istem(monkeypatch, film)
    assert "eyes are half-closed behind the dark slit" in p
    assert "narrow by a millimetre" not in p and "staring into the lens" not in p and "Kutu/Örtü" not in p


def test_i6_acilista_olmayan_karakter_metne_girmez(tmp_path, monkeypatch):
    cont = {**CONT, "characters": {**CONT["characters"],
                                   "kaptan": {"description": "grey-bearded galleon captain in a red coat", "tur": "insan"}}}
    plan = {**PLAN, "characters": ["golgedeki_gozcu", "kaptan"], "start_characters": ["golgedeki_gozcu"]}
    film = _kur(tmp_path, monkeypatch, plan=plan, cont=cont)
    _zenginle(film)
    p = _istem(monkeypatch, film)
    assert "hidden watcher" in p and "grey-bearded galleon captain" not in p


def test_i6_yedek_mekan_korunur(tmp_path, monkeypatch):
    plan = {k: v for k, v in PLAN.items() if k not in ("location", "time")}
    cont = {**CONT, "locations": {"kalyon_ambari": {**CONT["locations"]["kalyon_ambari"], "ref": "01_bible/ambar.png"}}}
    film = _kur(tmp_path, monkeypatch, plan=plan, cont=cont)
    (film / "01_bible").mkdir()
    (film / "01_bible" / "ambar.png").write_bytes(b"png")
    _zenginle(film)
    p = _istem(monkeypatch, film)
    assert "17th-century Ottoman galleon cargo hold" in p and "Close-up pushing slowly" in p

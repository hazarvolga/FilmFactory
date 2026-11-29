"""Donem anahtari (`donem`), kiyafet ve mekan zamani: amat-v2 referanslari modern kiyafetli (kot pantolon), gunduz ve donemsiz cikti
(29.11.2026). Istem metinleri burada olculur; model calismaz."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _karakter as kr  # noqa: E402
import _ortak  # noqa: E402
import gorsel  # noqa: E402

DONEM = "1670 Ottoman Istanbul, period-accurate costumes, architecture and objects, no modern elements"
CONT = {
    "donem": DONEM,
    "characters": {"reis": {"description": "Ottoman sea captain in a long dark kaftan and turban", "tur": "insan"}},
    "locations": {"deck": {"description": "open main deck of a wooden galleon with masts and ropes"}},
    "time_of_day": {"gece": {"description": "Night under a silver full moon"}},
    "objects": {"gemi": {"description": "black galleon", "tur": "tasit"}},
    "capture_lock": "35mm anamorphic", "grade_lock": "cold muted palette",
}


def _film(tmp_path, monkeypatch, cont=None, shots=None):
    film = tmp_path / "film"
    (film / "03_previz").mkdir(parents=True)
    (film / "00_brief").mkdir()
    (film / "continuity.json").write_text(json.dumps(cont or CONT), encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": shots or []}), encoding="utf-8")
    monkeypatch.setattr(gorsel._ortak, "film_yolu", lambda f: film)
    monkeypatch.setattr(gorsel._ortak, "ayarlar", lambda: {})
    yakala = []
    monkeypatch.setattr(gorsel, "calistir_motor", lambda islem, prompt, *a, **kw: yakala.append(prompt))
    return film, yakala


def _args(film, **kw):
    d = dict(film=str(film), ad="x", tarif=None, kaynak=None, aday=1, seed=42, dry_run=False, negatif="", yol="otomatik")
    d.update(kw)
    return argparse.Namespace(**d)


def test_karakter_karti_sade_kiyafet_demez_tarifteki_kiyafeti_korur():
    p = kr.istem("Ottoman sea captain in a kaftan", "insan")
    assert "plain clothing" not in p
    assert "clothing exactly as described" in p


def test_karakter_karti_donemi_ekler_donemsiz_filmde_eklemez():
    assert DONEM in kr.istem("a captain", "insan", DONEM)
    assert "Period" not in kr.istem("a captain", "insan")
    assert "Period" not in kr.istem("a captain", "insan", "")


def test_hayvan_ve_yaratik_kartlari_donemden_etkilenir_ama_kiyafet_kurali_eklenmez():
    assert DONEM in kr.istem("a cat", "hayvan", DONEM)
    assert "clothing exactly as described" not in kr.istem("a cat", "hayvan", DONEM)


def test_donem_eki_bos_ya_da_yok_ise_bostur():
    assert _ortak.donem_eki({}) == ""
    assert _ortak.donem_eki({"donem": "  "}) == ""
    assert DONEM in _ortak.donem_eki({"donem": DONEM})


def test_k_karakter_donemi_istemine_koyar(tmp_path, monkeypatch):
    film, yakala = _film(tmp_path, monkeypatch)
    gorsel.k_karakter(_args(film, ad="reis"))
    assert DONEM in yakala[0] and "plain clothing" not in yakala[0] and "kaftan" in yakala[0]


def test_k_mekan_gunun_saatini_ve_donemi_istemine_koyar(tmp_path, monkeypatch):
    shots = [{"id": "a", "location": "deck", "time": "gece"}, {"id": "b", "location": "deck", "time": "gece"}]
    film, yakala = _film(tmp_path, monkeypatch, shots=shots)
    gorsel.k_mekan(_args(film, ad="deck"))
    assert "Night under a silver full moon" in yakala[0] and "1670 Ottoman Istanbul" in yakala[0]


def test_k_mekan_en_cok_kullanilan_zamani_secer(tmp_path, monkeypatch):
    cont = {**CONT, "time_of_day": {"gece": {"description": "Night"}, "sabah": {"description": "Dawn light"}}}
    shots = [{"id": "a", "location": "deck", "time": "sabah"}, {"id": "b", "location": "deck", "time": "gece"},
             {"id": "c", "location": "deck", "time": "gece"}]
    film, yakala = _film(tmp_path, monkeypatch, cont, shots)
    gorsel.k_mekan(_args(film, ad="deck"))
    assert "Night" in yakala[0] and "Dawn light" not in yakala[0]


def test_k_mekan_planda_kullanilmayan_mekanda_zaman_eklemez_ve_catlamaz(tmp_path, monkeypatch):
    film, yakala = _film(tmp_path, monkeypatch, shots=[{"id": "a", "location": "baska", "time": "gece"}])
    gorsel.k_mekan(_args(film, ad="deck"))
    assert "Time and weather" not in yakala[0] and "1670 Ottoman Istanbul" in yakala[0]


def test_donemsiz_eski_filmde_mekan_istemi_degismez(tmp_path, monkeypatch):
    cont = {k: v for k, v in CONT.items() if k != "donem"}
    film, yakala = _film(tmp_path, monkeypatch, cont)
    gorsel.k_mekan(_args(film, ad="deck"))
    assert "Period" not in yakala[0] and "Time and weather" not in yakala[0]
    assert yakala[0].startswith("Empty establishing plate of open main deck")


def test_k_nesne_pano_donemi_istemine_koyar(tmp_path, monkeypatch):
    cont = {**CONT, "objects": {"harita": {"description": "parchment map", "tur": "diger"}}}
    film, yakala = _film(tmp_path, monkeypatch, cont)
    gorsel.k_nesne(_args(film, ad="harita"))
    assert "1670 Ottoman Istanbul" in yakala[0] and "costume" not in yakala[0]


def test_keyframe_istemi_donemi_tasir(tmp_path, monkeypatch):
    shots = [{"id": "a", "size": "Wide shot", "location": "deck", "characters": [], "start_state": "the ship at night"}]
    film, yakala = _film(tmp_path, monkeypatch, shots=shots)
    monkeypatch.setattr(gorsel._referans, "tek_gorunum", lambda p: p)
    gorsel.k_kare(argparse.Namespace(film=str(film), shot="a", aday=1, seed=42, mod="foto", dry_run=True, hangi="baslangic"))
    assert DONEM in yakala[0]


def test_mekan_donemi_kostum_icermez_yoksa_bos_plakaya_kalabalik_cizilir():
    """Gercek calistirma (29.11.2026): 'period-accurate costumes' bos Galata plakasina onlarca kostumlu insan cizdirdi."""
    d = _ortak.donem_mekan({"donem": DONEM})
    assert "costume" not in d and "1670 Ottoman Istanbul" in d and "no modern elements" in d
    assert _ortak.donem_mekan({}) == ""
    assert "costume" not in _ortak.donem_mekan({"donem": "17th century Istanbul, period-appropriate costumes, architecture, and objects"})


def test_k_mekan_plakasi_insansizligi_donemden_sonra_tekrar_eder(tmp_path, monkeypatch):
    film, yakala = _film(tmp_path, monkeypatch)
    gorsel.k_mekan(_args(film, ad="deck"))
    assert "costume" not in yakala[0] and yakala[0].rstrip().endswith("No people.")

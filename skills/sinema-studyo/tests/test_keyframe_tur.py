"""Keyframe istemi karakter turune gore (insan | hayvan | yaratik): hayvana 'person' ve 'human anatomy' demez, tabak/kaide uretmesini
olumlu kisitla engeller (olcum 28.11.2026: edit ucu negative_prompt'u kabul eder ama tabagi engellemez; olumlu cumle engeller).
Kisi kapisi yalniz insanlari sayar. Model calismaz."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _karakter as kr  # noqa: E402
import gorsel  # noqa: E402
import oto  # noqa: E402

CONT = {"characters": {"kitten": {"description": "Angry kitten", "tur": "hayvan", "ref": "k.png"},
                       "rat": {"description": "Large rat", "tur": "hayvan", "ref": "r.png"},
                       "wolfman": {"description": "werewolf", "tur": "yaratik", "ref": "w.png"},
                       "woman": {"description": "a tired woman", "ref": "m.png"}},
        "locations": {"forest": {"description": "forest", "ref": "f.png"}}, "time_of_day": {}, "objects": {},
        "capture_lock": "Shot on a large-format digital cinema camera, 35mm lens feel", "grade_lock": "neutral natural color, soft contrast"}


def _istem(tmp_path, monkeypatch, karakterler, cont=None):
    film = tmp_path / "film"
    (film / "03_previz").mkdir(parents=True, exist_ok=True)
    (film / "00_brief").mkdir(exist_ok=True)
    for n in ("k", "r", "w", "m", "f"):
        (film / f"{n}.png").write_bytes(b"x")
    (film / "continuity.json").write_text(json.dumps(cont or CONT), encoding="utf-8")
    plan = {"id": "a", "size": "Wide shot", "location": "forest", "characters": karakterler, "start_state": "they meet",
            **({"time": "night"} if "night" in (cont or CONT).get("time_of_day", {}) else {})}
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": [plan]}), encoding="utf-8")
    monkeypatch.setattr(gorsel._ortak, "film_yolu", lambda f: film)
    monkeypatch.setattr(gorsel._referans, "tek_gorunum", lambda p: p)
    yakala = []
    monkeypatch.setattr(gorsel, "calistir_motor", lambda islem, prompt, *a, **kw: yakala.append(prompt))
    gorsel.k_kare(argparse.Namespace(film=str(film), shot="a", aday=1, seed=42, mod="foto", dry_run=True, hangi="baslangic"))
    return yakala[0]


def test_hayvan_plani_insan_dili_kullanmaz_tabagi_olumlu_cumleyle_engeller(tmp_path, monkeypatch):
    p = _istem(tmp_path, monkeypatch, ["kitten", "rat"])
    assert "the animal from image 1 (kitten; identity reference)" in p and "the animal from image 2 (rat; identity reference)" in p
    assert "Exactly 2 animals in the frame" in p and "face, fur, body and markings" in p
    assert "person" not in p.lower() and "people" not in p.lower() and "human anatomy" not in p and "clothing" not in p
    assert "no plate, platform, pedestal" in p and "natural real-world size" in p


def test_yaratik_ve_karma_plan(tmp_path, monkeypatch):
    p = _istem(tmp_path, monkeypatch, ["wolfman"])
    assert "the creature from image 1 (wolfman; identity reference)" in p and "Exactly 1 creature in the frame" in p
    assert "anatomy, surface details and proportions" in p and "human anatomy" not in p
    k = _istem(tmp_path, monkeypatch, ["woman", "kitten"])
    assert "the person from image 1 (woman" in k and "the animal from image 2 (kitten" in k
    assert "Exactly 1 person and 1 animal in the frame" in k and "Correct human anatomy, natural hands" in k      # insan var: kural kalir


def test_yalniz_insan_plani_eski_istem_aynen(tmp_path, monkeypatch):
    p = _istem(tmp_path, monkeypatch, ["woman"])
    assert "the person from image 1 (woman" in p and "Exactly one person in the frame." in p
    assert "never copy it as several people" not in p                                # tek gorunumlu ref: coklu aci uyarisi yok
    assert "Keep each person's face, hair, body and clothing" in p and "Correct human anatomy, natural hands" in p
    assert "no plate" not in p                                                       # insan kareleri degismez


def test_capture_ve_grade_lock_keyframe_istemine_girer(tmp_path, monkeypatch):
    p = _istem(tmp_path, monkeypatch, ["kitten"])
    assert "large-format digital cinema camera" in p and "neutral natural color, soft contrast" in p
    bos = {**CONT, "capture_lock": "", "grade_lock": ""}
    assert "cinema camera" not in _istem(tmp_path, monkeypatch, ["kitten"], bos)


def test_kisi_kapisi_yalniz_insanlari_sayar():
    assert oto.beklenen_insan(CONT, {"characters": ["kitten", "rat"]}) == 0
    assert oto.beklenen_insan(CONT, {"characters": ["woman", "kitten"]}) == 1
    assert oto.beklenen_insan(CONT, {"characters": ["woman", "unknown_id"]}) == 2          # kayitsiz kimlik insan sayilir (eski davranis)
    assert oto.beklenen_insan(CONT, {"characters": []}) == 0


def test_sayi_ve_koru_yardimcilari():
    assert kr.sayi_cumlesi({"insan": 1}) == "Exactly one person in the frame. " and kr.sayi_cumlesi({"insan": 3}) == "Exactly 3 people in the frame. "
    assert kr.sayi_cumlesi({"hayvan": 2, "yaratik": 1}) == "Exactly 2 animals and 1 creature in the frame. "
    assert kr.koru_ifadesi({"hayvan"}) == "each animal's face, fur, body and markings"
    assert kr.koru_ifadesi({"insan", "hayvan"}).startswith("each character's")


def test_onayli_isik_referansi_goruntu_olarak_eklenir_dogru_indeksle(tmp_path, monkeypatch):
    cont = {**CONT, "time_of_day": {"night": {"description": "stormy night", "ref": "i.png"}}}
    (tmp_path / "film").mkdir(exist_ok=True)
    (tmp_path / "film" / "i.png").write_bytes(b"x")
    cagrilar = []
    monkeypatch.setattr(gorsel, "calistir_motor", lambda islem, prompt, cikti, w, h, seed, gorseller, dry, negatif="": cagrilar.append((prompt, gorseller)))
    film = tmp_path / "film"
    (film / "03_previz").mkdir(parents=True, exist_ok=True)
    (film / "00_brief").mkdir(exist_ok=True)
    for n in ("k", "r", "w", "m", "f", "i"):
        (film / f"{n}.png").write_bytes(b"x")
    (film / "continuity.json").write_text(json.dumps(cont), encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": [{
        "id": "a", "size": "Wide shot", "location": "forest", "time": "night", "characters": ["kitten"], "start_state": "x"}]}), encoding="utf-8")
    monkeypatch.setattr(gorsel._ortak, "film_yolu", lambda f: film)
    monkeypatch.setattr(gorsel._referans, "tek_gorunum", lambda p: p)
    gorsel.k_kare(argparse.Namespace(film=str(film), shot="a", aday=1, seed=42, mod="foto", dry_run=True, hangi="baslangic"))
    p, gorseller = cagrilar[0]
    assert [g.name for g in gorseller] == ["k.png", "i.png", "f.png"]                     # karakter, isik, mekan (mekan hep son)
    assert "the place shown in image 3" in p and "lighting and color mood from image 2 (lighting reference only" in p
    assert "do not copy" in p.split("lighting reference only")[1][:120]


def test_isik_referansi_yoksa_cumle_yok(tmp_path, monkeypatch):
    p = _istem(tmp_path, monkeypatch, ["kitten"])
    assert "lighting reference only" not in p

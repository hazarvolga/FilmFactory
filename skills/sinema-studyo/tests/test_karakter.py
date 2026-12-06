"""Karakter turu (insan / hayvan / yaratik): karti, negatifi ve anatomi kurali turune gore. uctan-uca-test-kedi bulgusu (28.11.2026):
hayvanlar 'same single person' istemi ve 'upright bipedal humanoid' kurali yuzunden gomlekli insana donusuyordu. Model calismaz."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _karakter as kr  # noqa: E402
import _sureklilik as su  # noqa: E402
import cekim_kuyrugu  # noqa: E402
import gorsel  # noqa: E402


def test_karakter_turu_acik_tur_kazanir_yoksa_tariften_cikarilir():
    assert kr.karakter_turu({"description": "Small, agitated kitten"}) == "hayvan"
    assert kr.karakter_turu({"description": "Large, pursued rat"}) == "hayvan"
    assert kr.karakter_turu({"description": "a werewolf form of the cat"}) == "yaratik"
    assert kr.karakter_turu({"description": "a tired woman in a long coat"}) == "insan"
    assert kr.karakter_turu({"description": "a cat", "tur": "yaratik"}) == "yaratik"       # acik tur kazanir
    assert kr.karakter_turu("a grey horse") == "hayvan" and kr.karakter_turu({}) == "insan"
    assert kr.karakter_turu({"description": "a cathedral guard"}) == "insan"                  # 'cat' alt dizgisi eslesmez
    assert kr.karakter_turu({"description": "tall ominous 17th-century Ottoman captain, wearing a crimson kaftan with gold chest frogs"}) == "insan"
    assert kr.karakter_turu({"description": "a weathered hunter with wolf fur collar and eagle eyes"}) == "insan"


def test_karakter_turu_benzetmeleri_ve_deli_marangoz_insan_sayar():
    """Benzetme ve sifatlar (-like, gibi, ghostly, monstrous, beastly) tur kararini yaratik/hayvan yapmaz."""
    deli = "Tall, bearded, aged man, worn, dark wet wool cloak, sunken ghost-like face, wet Albanian cobblestones"
    assert kr.karakter_turu({"description": deli}) == "insan"
    for metin in (
        "aged carpenter with ghostly pale cheeks and dark cloak",
        "tall soldier with a monstrous scar across his jaw",
        "gruff sailor with beastly shoulders and grey beard",
        "lean scout with wolf-like narrowed eyes",
        "yüzü çökmüş ve hayalet gibi yaşlı bir adam",
        "canavar gibi iri yarı bir demirci",
    ):
        assert kr.karakter_turu({"description": metin}) == "insan", metin
    assert kr.karakter_turu({"description": "a pale translucent ghost drifting silently"}) == "yaratik"
    assert kr.karakter_turu({"description": "a massive horned beast with dark hide"}) == "yaratik"


def test_istem_turune_gore():
    insan = kr.istem("a tired woman", "insan")
    assert insan.startswith("Character reference sheet of the same single person: a tired woman")
    hayvan = kr.istem("a small kitten", "hayvan")
    assert hayvan.startswith("Animal reference sheet of the same single animal: a small kitten")
    assert "person" not in hayvan and "clothing" in hayvan and "natural" in hayvan and "five fingers" not in hayvan
    yaratik = kr.istem("a werewolf", "yaratik")
    assert yaratik.startswith("Creature reference sheet of the same single creature: a werewolf") and "person" not in yaratik


def test_negatif_hayvanda_insan_ve_giysi_yasak_insanda_degismez():
    assert "human body" in kr.negatif_ek("hayvan") and "clothing" in kr.negatif_ek("hayvan")
    assert kr.negatif_ek("insan") == ""


def test_anatomi_kurali_karakter_turune_gore():
    film = "strictly upright bipedal two-legged humanoid, never four-legged or quadruped"
    cont = {"characters": {"woman": {"description": "a woman"}, "kitten": {"description": "a kitten"},
                           "wolfman": {"description": "a werewolf", "tur": "yaratik"}}}
    assert kr.anatomi_kurali(cont, ["woman"], film) == film                       # yalniz insan: film kurali aynen
    hayvan = kr.anatomi_kurali(cont, ["kitten"], film)
    assert "bipedal" not in hayvan and "natural" in hayvan
    karma = kr.anatomi_kurali(cont, ["woman", "kitten"], film)
    assert film in karma and "natural" in karma
    assert kr.anatomi_kurali(cont, ["wolfman"], film) != film and "bipedal" not in kr.anatomi_kurali(cont, ["wolfman"], film)


def test_prompt_kur_hayvanli_planda_humanoid_kuralini_koymaz():
    cont = {"characters": {"kitten": {"description": "Small kitten"}}, "locations": {}, "time_of_day": {},
            "gorsel_kurallar": {"anatomi": "strictly upright bipedal two-legged humanoid, never four-legged or quadruped"}}
    shot = {"id": "a", "characters": ["kitten"], "action": "the kitten chases a mouse", "size": "Wide shot"}
    p = cekim_kuyrugu.prompt_kur(shot, cont)
    assert "bipedal" not in p and "natural" in p


def test_oneri_karakter_turunu_tasir_ve_yaz_kaydeder(tmp_path):
    ham = {"characters": [{"id": "kitten", "tarif": "small agitated kitten", "tur": "hayvan"},
                          {"id": "wolfman", "tarif": "werewolf form of the kitten", "tur": "gecersiz"},
                          {"id": "farmer", "tarif": "an old farmer in a hat"}],
           "locations": [], "objects": [], "time_of_day": [], "capture_lock": "", "grade_lock": "", "plan_baglari": []}
    o = su.temizle(ham, "kedi fare", set())["oneri"]
    assert o["karakter_turleri"] == {"kitten": "hayvan", "wolfman": "yaratik", "farmer": "insan"}       # gecersiz/eksik tur tariften
    film = tmp_path / "film"
    film.mkdir()
    (film / "continuity.json").write_text("{}", encoding="utf-8")
    su.yaz(film, o)
    c = json.loads((film / "continuity.json").read_text(encoding="utf-8"))["characters"]
    assert c["kitten"]["tur"] == "hayvan" and c["wolfman"]["tur"] == "yaratik" and c["farmer"]["tur"] == "insan"


def test_k_karakter_hayvanda_hayvan_istemi_ve_insan_negatifi(tmp_path, monkeypatch):
    film = tmp_path / "film"
    film.mkdir()
    (film / "continuity.json").write_text(json.dumps({"characters": {
        "kitten": {"description": "Small, agitated kitten", "tur": "hayvan"}, "woman": {"description": "a tired woman"}}}), encoding="utf-8")
    monkeypatch.setattr(gorsel._ortak, "film_yolu", lambda f: film)
    monkeypatch.setattr(gorsel._ortak, "ayarlar", lambda: {})
    cagrilar = []
    monkeypatch.setattr(gorsel, "calistir_motor", lambda islem, prompt, cikti, w, h, seed, g, dry, negatif="": cagrilar.append((prompt, negatif)))
    for ad in ("kitten", "woman"):
        gorsel.k_karakter(argparse.Namespace(film=str(film), ad=ad, tarif=None, aday=1, seed=42, dry_run=True, negatif="", kaynak=None))
    assert cagrilar[0][0].startswith("Animal reference sheet") and "human body" in cagrilar[0][1]
    assert cagrilar[1][0].startswith("Character reference sheet of the same single person") and "human body" not in cagrilar[1][1]


def test_yaratik_karti_uzuv_sayisini_soyler_hayvan_ve_insan_istemi_degismez():
    """28.11.2026 kedi-alti: 6 kurtadam kartinin 6'sinda yan/arka gorunuste uc kol ya da cift kuyruk; istemde uzuv sayisi yoktu."""
    yaratik = kr.istem("a werewolf", "yaratik")
    assert "exactly two arms and two legs in every view" in yaratik and "at most one tail" in yaratik
    assert "unless described otherwise" in yaratik                                # dort kollu yaratik tarifi kurali ezebilmeli
    neg = kr.negatif_ek("yaratik")
    assert "extra arms" in neg and "extra legs" in neg and "two tails" in neg and "human" not in neg
    assert "two arms" not in kr.istem("a small kitten", "hayvan") and "two arms" not in kr.istem("a tired woman", "insan")
    assert kr.negatif_ek("insan") == "" and "extra arms" not in kr.negatif_ek("hayvan")

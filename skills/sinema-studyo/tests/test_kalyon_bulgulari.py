"""Kalyon kabul denemesi bulgulari (27.11.2026): insansiz filmde insan/oyuncak olcek, kimlik yerine tarif,
bos kapsama alanlari, tasit referansinda yan gorunus. Model calismaz (calistir_motor taklit edilir)."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _senaryo  # noqa: E402
import gorsel  # noqa: E402

BRIEF = "# Brief\n- Yasaklar (asla olmamasi gerekenler): Insan figuru veya yapay hareketler.\n"
CONT = {"locations": {"stormy_sea": {"description": "massive turbulent ocean waves", "ref": "mekan.png"}},
        "time_of_day": {"stormy_night": {"description": "stormy night with lightning flashes"}},
        "objects": {"ottoman_galleon": {"description": "three-masted Ottoman galleon", "ref": "gemi.png"}}}


def _film(tmp_path, brief=BRIEF, characters=()):
    film = tmp_path / "film"
    (film / "03_previz").mkdir(parents=True)
    (film / "00_brief").mkdir()
    (film / "00_brief" / "brief.md").write_text(brief, encoding="utf-8")
    (film / "mekan.png").write_bytes(b"x")
    (film / "gemi.png").write_bytes(b"x")
    plan = {"id": "a", "size": "Wide shot", "location": "stormy_sea", "time": "stormy_night",
            "props": ["ottoman_galleon"], "characters": list(characters), "start_state": "the galleon climbs a wave"}
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": [plan]}), encoding="utf-8")
    (film / "continuity.json").write_text(json.dumps(CONT), encoding="utf-8")
    return film


def _istem(tmp_path, monkeypatch, **k):
    film = _film(tmp_path, **k)
    yakala = []
    monkeypatch.setattr(gorsel, "calistir_motor", lambda islem, prompt, *a, **kw: yakala.append(prompt))
    monkeypatch.setattr(gorsel._referans, "tek_gorunum", lambda p: p)
    gorsel.k_kare(argparse.Namespace(film=str(film), shot="a", aday=1, seed=42, mod="foto", dry_run=True, hangi="baslangic"))
    return yakala[0]


def test_insansiz_filmde_insan_ve_elde_tutma_yok_tam_olcek_var(tmp_path, monkeypatch):
    istem = _istem(tmp_path, monkeypatch)
    assert "relative to the people" not in istem and "held" not in istem
    assert "No people" in istem and "never a miniature" in istem and "human anatomy" not in istem


def test_istemde_kimlik_degil_tarif(tmp_path, monkeypatch):
    istem = _istem(tmp_path, monkeypatch)
    assert "stormy night with lightning flashes" in istem and "stormy_night" not in istem
    assert "stormy_sea" not in istem


def test_karakterli_planda_eski_olcek_cumlesi_kalir(tmp_path, monkeypatch):
    film_brief = "# Brief\n- Yasaklar: logo\n"
    istem = _istem(tmp_path, monkeypatch, brief=film_brief)
    assert "No people" not in istem


def test_insan_yasagi_brief_satirindan_okunur():
    assert gorsel.insan_yasak_mi(BRIEF) is True
    assert gorsel.insan_yasak_mi("- Yasaklar: logo, yazi") is False


def test_tasit_referansi_pano_degil_sahne_karesi(tmp_path, monkeypatch):
    film = _film(tmp_path)
    yakala = []
    monkeypatch.setattr(gorsel, "calistir_motor", lambda islem, prompt, *a, **kw: yakala.append(prompt))
    gorsel.k_nesne(argparse.Namespace(film=str(film), ad="ottoman_galleon", tarif=None, aday=1, seed=42, dry_run=True, negatif=""))
    assert yakala[0].startswith("Cinematic film frame of three-masted Ottoman galleon") and "left to right" not in yakala[0]
    assert gorsel.tasit_mi("hand-held rugged tablet") is False


def test_plan_taslagi_kapsamasi_ardisik_ayni_olcek_vermez():
    olcekler = [_senaryo.varsayilan_kapsama(i)["size"] for i in range(6)]
    assert all(a != b for a, b in zip(olcekler, olcekler[1:]))
    assert all(_senaryo.varsayilan_kapsama(i)["move"] for i in range(4))

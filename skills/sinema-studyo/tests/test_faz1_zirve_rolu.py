"""Faz 1.5c (Gece Limani): sekansin doruk plani `yaklasma` turundaydi; iki_kare olmadigi icin son kare uretilmedi.

Pilot niyet adiminda, filmde iki kareli doruk plani (zirve/darbe) yoksa son H3 `yaklasma` planini zirve rolune alir:
plan turu `zirve` (iki_kare) olur, bitis istemi (end_prompt) yazilir, duzeltme kaydi `tarif` kaynaklidir.
Yonetmenin sectigi plan turu degismez; yalniz uyari yazilir."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _pilot_uretici  # noqa: E402
import _tarif  # noqa: E402
import _zirve_rolu as zr  # noqa: E402
import oto  # noqa: E402

CONT = {"characters": {"fenerci": {"description": "old lighthouse keeper in a heavy wool coat"}},
        "locations": {"liman": {"description": "empty snowy fishing harbour"}},
        "objects": {"tekne": {"description": "small fishing boat with a single lamp"}}}


def _plan(sid, soz, engine="h3", props=()):
    shot = {"id": sid, "engine": engine, "characters": ["fenerci"], "location": "liman", "props": list(props),
            "duration_s": 6}
    kart = _tarif.varsayilan_niyet_karti(shot, sahne={}, cont=CONT, soz=soz)
    return {**_tarif.plana_uygula(shot, kart), "niyet": kart}


def _film(tmp_path, shots):
    f = tmp_path / "film"
    (f / "03_previz").mkdir(parents=True)
    (f / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": shots}, ensure_ascii=False), encoding="utf-8")
    (f / "continuity.json").write_text(json.dumps(CONT), encoding="utf-8")
    return f


def _sl(film):
    return json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))["shots"]


def _gece_limani():
    return [_plan("sc01_sh01", "Fenerci iskelede bekler."),
            _plan("sc01_sh02", "Fenerci denize bakar."),
            _plan("sc01_sh03", "Teknenin ışığı yakına gelir, yüzü aydınlanır.", props=["tekne"])]


def test_fikstur_turleri():
    assert [s["niyet"]["plan_turu"] for s in _gece_limani()] == ["duragan", "duragan", "yaklasma"]


def test_doruk_plani_zirve_turu_ve_bitis_istemi_alir(tmp_path):
    film = _film(tmp_path, _gece_limani())
    uyarilar = zr.uygula(film)
    sh = {s["id"]: s for s in _sl(film)}
    zirve = sh["sc01_sh03"]
    assert zirve["niyet"]["plan_turu"] == "zirve"
    assert _tarif.tarif("zirve")["iki_kare"]
    assert zirve.get("end_prompt")
    assert zirve["niyet"]["asil_an"]
    assert zirve["niyet"]["duzeltmeler"][-1]["kaynak"] == "tarif"
    assert sh["sc01_sh01"]["niyet"]["plan_turu"] == "duragan"
    assert any("sc01_sh03" in u and "zirve" in u for u in uyarilar)


def test_zaten_iki_kareli_doruk_varsa_dokunmaz(tmp_path):
    shots = _gece_limani()
    shots[1] = _plan("sc01_sh02", "Dalga iskeleye çarpar.")
    assert shots[1]["niyet"]["plan_turu"] == "darbe"
    film = _film(tmp_path, shots)
    assert zr.uygula(film) == []
    assert _sl(film)[2]["niyet"]["plan_turu"] == "yaklasma"


def test_yonetmen_turu_degismez_uyari_yazilir(tmp_path):
    shots = _gece_limani()
    kart = {**shots[2]["niyet"], "kaynak": {**shots[2]["niyet"]["kaynak"], "plan_turu": "yonetmen"}}
    shots[2] = {**shots[2], "niyet": kart}
    film = _film(tmp_path, shots)
    uyarilar = zr.uygula(film)
    assert _sl(film)[2]["niyet"]["plan_turu"] == "yaklasma"
    assert any("yönetmen" in u for u in uyarilar)


def test_h3_olmayan_plan_aday_degil(tmp_path):
    shots = _gece_limani()
    shots[2] = {**shots[2], "engine": "kod"}
    film = _film(tmp_path, shots)
    assert zr.uygula(film) == []


def test_pilot_niyet_adimi_zirve_rolunu_uygular(tmp_path, monkeypatch):
    film = _film(tmp_path, _gece_limani())
    monkeypatch.setattr(oto, "_durak1_adim_nesnesi", lambda f, h: {})
    monkeypatch.setattr(oto, "_durak1_adim_yurut", lambda *a, **k: None)
    rc, uyarilar = _pilot_uretici.calistir(film, "niyet", lambda *a: (0, "", ""))
    assert rc == 0
    assert _sl(film)[2]["niyet"]["plan_turu"] == "zirve"
    assert any("zirve" in u for u in uyarilar)

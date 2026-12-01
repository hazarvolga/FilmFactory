"""Dalga B2 (kilitli JSON/take-log yazimi, kareler re-read) ve B3 (timeout, mevcut .blend, frame_end, --tumu)."""
from __future__ import annotations

import csv
import json
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

import _blender_sahne_kur as bsk
import _ortak
import blender_kopru

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"

_ISCI = textwrap.dedent(
    """
    import sys
    sys.path.insert(0, {scripts!r})
    import _ortak
    yol, mod, n, kim = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
    for i in range(n):
        if mod == "json":
            def fn(v):
                v["sayac"] = v.get("sayac", 0) + 1
                v.setdefault("kimler", []).append(kim)
            _ortak.json_guncelle(yol, fn, {{}})
        else:
            _ortak.take_log_yaz(yol, {{"shot": kim, "take": str(i)}})
    """
).format(scripts=str(SCRIPTS))


def _iki_surec(args_a, args_b):
    ps = [subprocess.Popen([sys.executable, "-c", _ISCI, *a]) for a in (args_a, args_b)]
    assert [p.wait(timeout=120) for p in ps] == [0, 0]


def test_json_guncelle_iki_process_kayip_yok(tmp_path):
    yol = tmp_path / "x.json"
    _iki_surec([str(yol), "json", "40", "a"], [str(yol), "json", "40", "b"])
    veri = json.loads(yol.read_text(encoding="utf-8"))
    assert veri["sayac"] == 80
    assert veri["kimler"].count("a") == 40 and veri["kimler"].count("b") == 40


def test_take_log_yaz_iki_process_satir_kaybi_yok(tmp_path):
    film = tmp_path / "film"
    _iki_surec([str(film), "log", "25", "A"], [str(film), "log", "25", "B"])
    with open(film / "04_cekim" / "take-log.csv", newline="", encoding="utf-8") as f:
        satirlar = list(csv.DictReader(f))
    assert len(satirlar) == 50
    assert {(s["shot"], s["take"]) for s in satirlar} == {(k, str(i)) for k in "AB" for i in range(25)}


def test_json_guncelle_donus_degeri_ve_varsayilan(tmp_path):
    yol = tmp_path / "y.json"
    sonuc = _ortak.json_guncelle(yol, lambda v: {**v, "a": 1}, {"b": 2})
    assert sonuc == {"b": 2, "a": 1}
    assert json.loads(yol.read_text(encoding="utf-8")) == {"b": 2, "a": 1}


def _film(tmp_path, shots, cont=None):
    film = tmp_path / "film"
    (film / "03_previz").mkdir(parents=True)
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"fps": 24, "shots": shots}), encoding="utf-8")
    (film / "continuity.json").write_text(json.dumps(cont or {}), encoding="utf-8")
    return film


def test_kareler_gui_duzenlemesini_ezmez(tmp_path):
    film = _film(tmp_path, [{"id": "s1", "duration_s": 2, "glb": "x"}, {"id": "s2"}])
    sl_yol = film / "03_previz" / "shotlist.json"
    (film / "03_previz" / "blender").mkdir()
    (film / "03_previz" / "blender" / "s1.blend").write_bytes(b"BLENDER")

    def calistir(cmd, job):
        # Blender "dakikalarca" calisirken GUI plana yeni alan ekler ve s2'yi degistirir
        sl = json.loads(sl_yol.read_text(encoding="utf-8"))
        sl["shots"][0]["notes_tr"] = "GUI notu"
        sl["shots"][1]["action"] = "yeni aksiyon"
        sl_yol.write_text(json.dumps(sl), encoding="utf-8")
        cikti = Path(job["frames_dir"])
        for i in (1, 2):
            (cikti / f"frame_{i:04d}.png").write_bytes(b"png")
        return 0, "", ""

    def boya(ham, hedef, w, h, istem, seed, refs=()):
        Path(hedef).write_bytes(b"png")

    res = blender_kopru.kareler(film, "s1", blender="/fake", calistir=calistir, boya=boya)
    assert res["plan_baglandi"] is True
    sl = json.loads(sl_yol.read_text(encoding="utf-8"))
    assert sl["shots"][0]["notes_tr"] == "GUI notu"
    assert sl["shots"][0]["keyframe"] and sl["shots"][0]["end_keyframe"]
    assert sl["shots"][1]["action"] == "yeni aksiyon"
    assert "keyframe" not in sl["shots"][1]


# ------------------------------------------------------------------ B3


def test_sinirli_calistir_timeout_anlasilir_hata():
    with pytest.raises(RuntimeError, match="zaman asimina ugradi"):
        _ortak.sinirli_calistir([sys.executable, "-c", "import time; time.sleep(30)"], 0.3, "Sahte Blender")


def test_blender_calistir_timeout_mock(monkeypatch):
    def sahte_run(cmd, **kw):
        assert kw.get("timeout")
        raise subprocess.TimeoutExpired(cmd, kw["timeout"])

    monkeypatch.setattr(_ortak.subprocess, "run", sahte_run)
    with pytest.raises(RuntimeError, match="Blender render zaman asimina"):
        blender_kopru._blender_calistir("/fake/Blender", "job.json")


def test_headless_calistir_timeout_mock(monkeypatch):
    def sahte_run(cmd, **kw):
        raise subprocess.TimeoutExpired(cmd, kw["timeout"])

    monkeypatch.setattr(_ortak.subprocess, "run", sahte_run)
    with pytest.raises(RuntimeError, match="Blender sahne kurulumu zaman asimina"):
        bsk._headless_calistir(["x"], {}, "/fake/Blender")


def test_flux_boya_timeout_mock(monkeypatch, tmp_path):
    def sahte_run(cmd, **kw):
        raise subprocess.TimeoutExpired(cmd, kw["timeout"])

    monkeypatch.setattr(_ortak.subprocess, "run", sahte_run)
    with pytest.raises(RuntimeError, match="FLUX kare boyama zaman asimina"):
        blender_kopru._flux_boya(tmp_path / "a.png", tmp_path / "b.png", 8, 8, "t", 1)


def test_zaman_asimi_env(monkeypatch):
    monkeypatch.setenv("XX_T", "12.5")
    assert _ortak.zaman_asimi_oku("XX_T", 5) == 12.5
    monkeypatch.setenv("XX_T", "abc")
    assert _ortak.zaman_asimi_oku("XX_T", 5) == 5.0


def test_mevcut_el_yapimi_blend_korunur(tmp_path):
    film = _film(tmp_path, [{"id": "s1", "location": "loc_a"}], {"locations": {"loc_a": {"description": "open sea"}}})
    elle = film / "03_previz" / "blender" / "s1.blend"
    elle.parent.mkdir(parents=True)
    elle.write_bytes(b"ELLE-YAPILDI")
    cagri = []
    res = bsk.plan_sahnesi_kur(film, "s1", blender="/fake", calistir=lambda c, s: cagri.append(s) or (0, "", ""))
    assert res["atlandi"] is True and res["neden"] == "mevcut_blend"
    assert cagri == [] and elle.read_bytes() == b"ELLE-YAPILDI"
    def kur(cmd, spec):
        cagri.append(spec)
        Path(spec["blend_path"]).write_bytes(b"YENI")
        return 0, "", ""

    res2 = bsk.plan_sahnesi_kur(film, "s1", blender="/fake", calistir=kur,
                                uzerine_yaz=True)
    assert "atlandi" not in res2 and cagri
    assert elle.read_bytes() == b"YENI"
    assert elle.with_suffix(".blend.bak").read_bytes() == b"ELLE-YAPILDI"


def test_amat_set_blend_master_yoluna_eslenir(tmp_path):
    film = _film(tmp_path, [{"id": "s1", "location": "halic_su_gecesi"}], {"locations": {"halic_su_gecesi": {"description": "bay"}}})
    set_yol = film / "03_previz" / "blender" / "amat_set_a_halic.blend"
    set_yol.parent.mkdir(parents=True)
    set_yol.write_bytes(b"BLENDER")
    spec = bsk.plan_sahnesi_spec_kur(film, "s1")
    assert spec["master_miras"] is True
    assert spec["master_blend_path"] == str(set_yol.resolve())
    assert spec["master_blend_rel"] == "03_previz/blender/amat_set_a_halic.blend"


def test_frame_end_plan_suresinden(tmp_path):
    film = _film(tmp_path, [{"id": "s1", "duration_s": 5}, {"id": "s2"}])
    spec = bsk.plan_sahnesi_spec_kur(film, "s1")
    assert spec["render"]["frame_end"] == 120 and spec["camera"]["frame_end"] == 120
    assert bsk.plan_sahnesi_spec_kur(film, "s2")["render"]["frame_end"] == 56


def test_tumu_kismi_sonuc(tmp_path):
    film = _film(tmp_path, [{"id": "a"}, {"id": "b"}, {"id": "c"}])

    def calistir(cmd, spec):
        if spec.get("shot_id") == "b":
            raise RuntimeError("Blender coktu")
        return 0, "", ""

    res = blender_kopru.sahne_kur(film, tumu=True, master_olustur=False, calistir=calistir)
    assert res["ok"] is False and res["toplam"] == 3 and res["basarili"] == 2 and res["basarisiz"] == 1
    assert [s["shot_id"] for s in res["sahneler"]] == ["a", "c"]
    assert res["hatalar"][0]["shot_id"] == "b" and "coktu" in res["hatalar"][0]["hata"]

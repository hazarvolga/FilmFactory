"""Faz 1.5a inceleme I1: H3 lisansi beklenirken kod motoru planlari da bekliyordu (brief'e aykiri).

Lisans denetimi yalniz H3 cekim kaleminin hemen onunde: pilot once H3 disi kalemleri (kod_cekim, kod_yazi, Blender)
calistirir, sonra `bekliyor` olur. Lisans asla otomatik gecmez."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _pilot_uretici  # noqa: E402
import oto  # noqa: E402
import pilot  # noqa: E402
from test_oto_b13_kapi_pickup_blender import _durak2_film, _runner  # noqa: E402
from test_pilot import SIRA, SahteHat, film  # noqa: E402,F401

BUTCELI_BRIEF = ("# Brief\n- Amac: tanitim\n- Sure: 35 sn\n- Bolge: TR\n"
                 "- GPU bütçesi (en fazla kaç saat üretim): 4 saat\n")


def _lisanssiz_karma_film(tmp_path):
    f = _durak2_film(tmp_path, h3_ok=False)
    yol = f / "03_previz" / "shotlist.json"
    sl = json.loads(yol.read_text(encoding="utf-8"))
    sl["shots"] = [{"id": "sc01_sh01", "engine": "kod", "duration_s": 3.0},
                   {"id": "sc01_sh02", "engine": "h3", "duration_s": 4.0}]
    yol.write_text(json.dumps(sl), encoding="utf-8")
    (f / "00_brief" / "brief.md").write_text(BUTCELI_BRIEF, encoding="utf-8")
    return f


def test_oto_yalniz_h3_disi_kod_calisir_cekim_calismaz(tmp_path):
    f = _lisanssiz_karma_film(tmp_path)
    run, calls = _runner(f)
    rc, rapor = oto.baslat(f, durak=2, calistir=run, mlx_bosalt_fn=lambda: None, yalniz_h3_disi=True)
    komutlar = [k for k, _ in calls]
    assert rc == 0, rapor.get("son_hata")
    assert "kod" in komutlar
    assert "cekim" not in komutlar and "kurgu" not in komutlar
    assert rapor["durum"] == oto.LISANS_BEKLIYOR
    sl = json.loads((f / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    assert sl["h3_lisans_kabul"] is False                 # lisans otomatik gecmez


def test_oto_varsayilan_lisanssiz_durak2_eskisi_gibi_reddeder(tmp_path):
    f = _lisanssiz_karma_film(tmp_path)
    run, calls = _runner(f)
    rc, _ = oto.baslat(f, durak=2, calistir=run, mlx_bosalt_fn=lambda: None)
    assert rc == 2 and calls == []


def test_pilot_uretici_cekim_lisanssiz_kodu_calistirir_sonra_bekler(tmp_path, monkeypatch):
    f = _lisanssiz_karma_film(tmp_path)
    run, calls = _runner(f)
    monkeypatch.setattr(oto, "_mlx_bosalt", lambda: None)
    with pytest.raises(_pilot_uretici.LisansBekliyor):
        _pilot_uretici.calistir(f, "cekim", run)
    komutlar = [k for k, _ in calls]
    assert "kod" in komutlar and "cekim" not in komutlar


def test_pilot_lisans_bekleyisinde_bekliyor_olur(monkeypatch, film):  # noqa: F811
    onceki = {a: "gecti" for a in SIRA[:SIRA.index("cekim")]}
    hat = SahteHat(baslangic=onceki, lisans=True).bagla(monkeypatch)
    r = pilot.yurut(film)
    p = r["pilot"]
    assert hat.cagrilar[0] == "cekim"                     # H3 disi kalemler icin cekim adimi kosar
    assert p["durum"] == "bekliyor" and p["son_hata"] is None
    assert "H3 lisansı kabul edilmedi" in p["bekleme_nedeni"]

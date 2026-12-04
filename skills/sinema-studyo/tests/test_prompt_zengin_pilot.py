"""Pilot (oto) prompt zenginlestirme adimi, durum ve doctor bayat uyarilari. Model ve runner sahtedir."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _prompt_zengin as pz  # noqa: E402
import oto  # noqa: E402
from test_prompt_zengin import PLAN, _film, _plan, _yanit  # noqa: E402

pytestmark = pytest.mark.prompt_zengin_gercek
KOMUT = ["zenginlestir", "--hepsi", "--bayat", "--yaz", "--yeniden", "--json"]


def _runner(cagrilar, rc=0, out='{"planlar": [{"plan": "sc01_sh01", "durum": "uretildi", "yazildi": true}], "atlanan": []}'):
    def kos(komut, args):
        cagrilar.append((komut, list(args)))
        return rc, out, ("model kapali" if rc else "")
    return kos


def test_taze_promptu_olmayan_plan_icin_zenginlestirme_kosar(tmp_path):
    film = _film(tmp_path)
    cagrilar, calistirilan, uyarilar = [], [], []
    oto._prompt_zengin_yurut(film, _runner(cagrilar), calistirilan, uyarilar)
    assert cagrilar == [("prompt", ["zenginlestir", str(film), *KOMUT[1:]])]
    assert calistirilan[0]["adim"] == "prompt_zengin" and calistirilan[0]["cikis"] == 0
    gunluk = json.loads((film / "oto.json").read_text(encoding="utf-8"))["prompt_zengin"]
    assert gunluk["uretilen"] == ["sc01_sh01"] and gunluk["hata"] is None
    assert not (film / "onaylar.json").exists()


def test_hepsi_tazeyse_kosmaz(tmp_path):
    film = _film(tmp_path)
    pz.kaydet(film, "sc01_sh01", pz.uret(film, "sc01_sh01", gonder=lambda g: _yanit()))
    cagrilar = []
    oto._prompt_zengin_yurut(film, _runner(cagrilar), [], [])
    assert cagrilar == []


def test_hata_pilotu_durdurmaz_uyari_yazar(tmp_path):
    film = _film(tmp_path)
    uyarilar = []
    assert oto._prompt_zengin_yurut(film, _runner([], rc=1, out=""), [], uyarilar) is None
    assert any(u.startswith("[prompt]") and "kurucu" in u for u in uyarilar)


def test_oz_denetim_dususunde_son_deneme_kisaltilip_uyariya_yazilir(tmp_path):
    film = _film(tmp_path)
    son = {"subject_action": "The figure stands, then turns, then runs. " * 10, "camera_motion": "Slow push-in."}
    out = json.dumps({"planlar": [{"plan": "sc01_sh01", "durum": "hata", "yazildi": False, "kod": 422,
                                   "hata": "Öz-denetim düştü", "son_deneme": son}], "atlanan": []})
    uyarilar = []
    oto._prompt_zengin_yurut(film, _runner([], rc=1, out=out), [], uyarilar)
    satir = next(u for u in uyarilar if "son deneme" in u)
    assert satir.startswith("[prompt] sc01_sh01: son deneme") and "subject_action: The figure stands, then turns" in satir
    assert len(satir) < 700
    gunluk = json.loads((film / "oto.json").read_text(encoding="utf-8"))["prompt_zengin"]
    assert "son_deneme" not in json.dumps(_plan(film)) and gunluk["hata"]


def test_elle_bayat_kayit_uyari_olur_ezilmez(tmp_path):
    film = _film(tmp_path)
    pz.elle_kaydet(film, "sc01_sh01", "Close-up.")
    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    sl["shots"][0]["prompt_zengin"]["girdi_imzasi"] = "eski"
    (film / "03_previz" / "shotlist.json").write_text(json.dumps(sl), encoding="utf-8")
    cagrilar, uyarilar = [], []
    oto._prompt_zengin_yurut(film, _runner(cagrilar), [], uyarilar)
    assert cagrilar == [] and any("elle" in u for u in uyarilar)


def test_keyframes_adimi_once_zenginlestirir(tmp_path, monkeypatch):
    film = _film(tmp_path)
    sira = []
    monkeypatch.setattr(oto, "_prompt_zengin_yurut", lambda *a, **k: sira.append("prompt"))
    monkeypatch.setattr(oto, "_onizleme_uret", lambda *a, **k: sira.append("kare"))
    monkeypatch.setattr(oto, "_mlx_dil_modellerini_bosalt", lambda *a, **k: sira.append("bosalt"))
    oto._keyframes_yurut(film, oto._sinema_calistir, [], [])
    assert sira == ["prompt", "bosalt", "kare"]


def test_durum_ve_doctor_bayat_uyarisi(tmp_path, capsys, monkeypatch):
    film = _film(tmp_path, ek_plan=[{**PLAN, "id": "sc01_sh02"}])
    pz.kaydet(film, "sc01_sh02", {**pz.uret(film, "sc01_sh02", gonder=lambda g: _yanit()), "girdi_imzasi": "eski"})
    assert pz.film_ozeti(film)["bayat"] == ["sc01_sh02"]
    assert "sc01_sh02" in pz.bayat_uyarisi(film) and "bayat" in pz.bayat_uyarisi(film)
    import durum
    monkeypatch.setattr(sys, "argv", ["durum.py", str(film), "--yazma"])
    durum.main()
    assert "sc01_sh02" in capsys.readouterr().out
    assert _plan(film, "sc01_sh01").get("prompt_zengin") is None


def test_doctor_film_satiri(tmp_path):
    import doctor
    film = _film(tmp_path)
    s = doctor.prompt_zengin_satiri(film)
    assert s["seviye"] == "BILGI" and s["ok"] is True
    pz.kaydet(film, "sc01_sh01", {**pz.uret(film, "sc01_sh01", gonder=lambda g: _yanit()), "girdi_imzasi": "eski"})
    s = doctor.prompt_zengin_satiri(film)
    assert s["ok"] is False and "bayat" in s["detay"]

"""Faz 1.5b (Gece Limani): brief "2 H3 çekimi, gerisi FLUX ve kod" dedi; pilot plan taslaginda motor seciminde en
fazla o kadar plana engine=h3 atar, kalanlari kod motoruna verir. Yonetmenin sectigi motor degismez."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _motor_dagit as md  # noqa: E402
import _pilot_uretici  # noqa: E402


@pytest.mark.parametrize("metin,beklenen", [
    ("- GPU bütçesi (en fazla kaç saat üretim): 2 H3 çekimi, gerisi FLUX ve kod", 2),
    ("İki H3 planı yeterli.", 2),
    ("H3 ile 2 plan çekilsin", 2),
    ("H3 ile üç plan", 3),
    ("3 adet H3", 3),
    ("en fazla 1 H3 planı", 1),
    ("- GPU bütçesi (en fazla kaç saat üretim): 4 saat", None),
    ("H3 lisansı kabul edildi", None),
    ("", None),
    # inceleme I2: plan baglami olmadan sayi okunmaz
    ("Bu film bir H3 denemesi.", None),
    ("Faz 1 H3 testi", None),
    ("Focus on H3 shots.", None),
    ("MiniMax 1.5 H3", None),
    ("MiniMax 1.5 H3 plani", None),
    ("en az 2 H3 planı", None),
    ("at least 2 H3 shots", None),
    ("en az 2 H3", None),
    ("bir H3 planı", 1),
    ("on H3 çekimi", 10),
    ("2 H3 shots, rest in code", 2),
    ("H3 for 2 shots", None),
])
def test_brief_h3_siniri_okunur(metin, beklenen):
    assert md.h3_siniri(metin) == beklenen


def test_pilot_plan_taslagi_sonrasi_sinir_uygulanir(tmp_path, monkeypatch):
    import oto
    film = _film(tmp_path, "- GPU bütçesi (en fazla kaç saat üretim): 2 H3 çekimi, gerisi FLUX ve kod")
    monkeypatch.setattr(oto, "_durak1_adim_nesnesi", lambda f, h: {})
    monkeypatch.setattr(oto, "_durak1_adim_yurut", lambda *a, **k: None)
    rc, uyarilar = _pilot_uretici.calistir(film, "plan_taslagi", lambda *a: (0, "", ""))
    assert rc == 0
    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    assert [s["engine"] for s in sl["shots"]] == ["h3", "h3", "kod", "kod"]
    assert any("2 H3" in u for u in uyarilar)


def test_pilot_plan_taslagi_hata_verirse_sinir_uygulanmaz(tmp_path, monkeypatch):
    import oto
    film = _film(tmp_path, "- GPU bütçesi (en fazla kaç saat üretim): 2 H3 çekimi")
    monkeypatch.setattr(oto, "_durak1_adim_nesnesi", lambda f, h: {})
    monkeypatch.setattr(oto, "_durak1_adim_yurut", lambda *a, **k: "plan taslagi hatasi")
    rc, _ = _pilot_uretici.calistir(film, "plan_taslagi", lambda *a: (0, "", ""))
    assert rc == 1
    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    assert all(s["engine"] == "h3" for s in sl["shots"])


def _shots():
    return [
        {"id": "sc01_sh01", "engine": "h3", "characters": ["fenerci"]},
        {"id": "sc01_sh02", "engine": "h3", "characters": ["fenerci"]},
        {"id": "sc01_sh03", "engine": "h3", "characters": []},
        {"id": "sc01_sh04", "engine": "h3", "characters": ["fenerci"]},
    ]


def test_sinir_asilinca_karakterli_ilk_planlar_h3_kalir():
    yeni, degisen = md.motor_dagit(_shots(), 2)
    motorlar = {s["id"]: s["engine"] for s in yeni}
    assert motorlar == {"sc01_sh01": "h3", "sc01_sh02": "h3", "sc01_sh03": "kod", "sc01_sh04": "kod"}
    assert degisen == ["sc01_sh03", "sc01_sh04"]
    assert all(s.get("engine_kaynak") == "pilot" for s in yeni if s["id"] in degisen)
    assert _shots()[2]["engine"] == "h3"                     # girdi degismez


def test_yonetmenin_sectigi_motor_korunur_ve_sayilir():
    shots = _shots()
    shots[3] = {**shots[3], "engine_kaynak": "yonetmen"}
    yeni, degisen = md.motor_dagit(shots, 2)
    motorlar = {s["id"]: s["engine"] for s in yeni}
    assert motorlar["sc01_sh04"] == "h3"
    assert sum(1 for s in yeni if s["engine"] == "h3") == 2
    assert "sc01_sh04" not in degisen


def test_sinir_yoksa_ya_da_asilmiyorsa_degisiklik_yok():
    assert md.motor_dagit(_shots(), None)[1] == []
    assert md.motor_dagit(_shots(), 4)[1] == []
    kod = [{**s, "engine": "kod"} for s in _shots()]
    assert md.motor_dagit(kod, 1)[1] == []


def _film(tmp_path, brief_satiri):
    f = tmp_path / "film"
    (f / "00_brief").mkdir(parents=True)
    (f / "03_previz").mkdir(parents=True)
    (f / "00_brief" / "brief.md").write_text(f"# Brief\n- Amaç: deneme\n{brief_satiri}\n", encoding="utf-8")
    (f / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": _shots()}), encoding="utf-8")
    return f


def test_pilot_motor_secimi_adimi_brief_sinirini_uygular(tmp_path):
    film = _film(tmp_path, "- GPU bütçesi (en fazla kaç saat üretim): 2 H3 çekimi, gerisi FLUX ve kod")
    rc, uyarilar = _pilot_uretici.calistir(film, "motor_secimi", None)
    assert rc == 0
    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    assert [s["engine"] for s in sl["shots"]] == ["h3", "h3", "kod", "kod"]
    assert any("2 H3" in u for u in uyarilar)


def test_pilot_motor_secimi_siniri_yoksa_dosyaya_dokunmaz(tmp_path):
    film = _film(tmp_path, "- GPU bütçesi (en fazla kaç saat üretim): 4 saat")
    once = (film / "03_previz" / "shotlist.json").read_text(encoding="utf-8")
    rc, _ = _pilot_uretici.calistir(film, "motor_secimi", None)
    assert rc == 0
    assert (film / "03_previz" / "shotlist.json").read_text(encoding="utf-8") == once

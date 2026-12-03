"""Autopilot kaynak ('yonetmen' | 'otomatik') temel testleri: _kapi.py, onay.py, hikaye.py."""
import argparse
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _kapi  # noqa: E402
import _senaryo  # noqa: E402
import hikaye  # noqa: E402
import onay  # noqa: E402
from yardimci import DURAGAN  # noqa: E402


def _hazir_film(tmp_path):
    film = tmp_path / "film"
    (film / "00_brief").mkdir(parents=True)
    (film / "02_senaryo").mkdir(parents=True)
    (film / "03_previz" / "keyframes").mkdir(parents=True)
    (film / "06_ses").mkdir(parents=True)
    (film / "onaylar.json").write_text(json.dumps({"hat_surumu": "2.9.0", "onaylar": {}, "atlamalar": []}), encoding="utf-8")
    kf = film / "03_previz" / "keyframes" / "sc01_sh01.png"
    kf.write_bytes(b"\x89PNG\r\n\x1a\nfake")
    tahta = film / "03_previz" / "storyboard_p01.png"
    tahta.write_bytes(b"\x89PNG\r\n\x1a\nboard")
    kart = {**DURAGAN, "soz": "Kule gece gorunur.", "kaynak": {"plan_turu": "model"}, "duzeltmeler": [], "durum": "tamam"}
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({
        "shots": [{"id": "sc01_sh01", "scene": 1, "keyframe": "03_previz/keyframes/sc01_sh01.png", "niyet": kart}],
    }), encoding="utf-8")
    (film / "06_ses" / "score_plan.json").write_text(json.dumps({
        "temalar": {"A": {"motif": "D4:1 F4:1", "akorlar": "Dm"}},
    }), encoding="utf-8")
    return film


def test_onay_ver_kaynak_yonetmen_ve_otomatik_saklar(tmp_path):
    film = _hazir_film(tmp_path)
    assert onay.ver_niyet(film, "sc01_sh01", "oto niyet", kaynak="otomatik") == ""
    assert onay.ver_keyframe(film, "sc01_sh01", "ok", "ok", "ok", "oto goz", kaynak="otomatik") == ""
    assert onay.ver_storyboard(film, "oto storyboard", kaynak="otomatik") == ""
    assert onay.ver_tema(film, "A", "yonetmen tema") == ""  # varsayilan: yonetmen

    veri = _kapi.onay_oku(film)["onaylar"]
    assert veri["niyet"]["sc01_sh01"]["kaynak"] == "otomatik"
    assert veri["keyframe"]["sc01_sh01"]["kaynak"] == "otomatik"
    assert veri["storyboard"]["kaynak"] == "otomatik"
    assert veri["tema"]["A"]["kaynak"] == "yonetmen"

    ozet = onay.durum_ozeti(film)
    assert ozet["kaynaklar"]["storyboard"] == "otomatik"
    assert ozet["kaynaklar"]["niyet"]["sc01_sh01"] == "otomatik"
    assert ozet["kaynaklar"]["keyframe"]["sc01_sh01"] == "otomatik"
    assert ozet["kaynaklar"]["tema"]["A"] == "yonetmen"


def test_eski_onay_kayitlari_kaynak_olmadan_yonetmen_okunur(tmp_path):
    film = _hazir_film(tmp_path)
    # Eski surumden kalma kaynak alansiz onaylar.json (AMAT uyumu)
    tahta = _kapi.storyboard_dosyalari(film)
    (film / "onaylar.json").write_text(json.dumps({
        "hat_surumu": "2.4.0",
        "onaylar": {"storyboard": {"ozet": _kapi.dosya_ozeti(tahta), "sayfa": 1, "not": "eski", "zaman": "2026-11-20T10:00:00"}},
        "atlamalar": [],
    }), encoding="utf-8")
    assert _kapi.onay_kaynagi(_kapi.onay_oku(film)["onaylar"]["storyboard"]) == "yonetmen"
    assert onay.durum_ozeti(film)["kaynaklar"]["storyboard"] == "yonetmen"
    assert _kapi.onay_kaynagi(None) == "yonetmen"


def test_onay_cli_kaynak_bayragi_ve_gecersiz_kaynak_reddi(tmp_path, monkeypatch, capsys):
    film = _hazir_film(tmp_path)
    monkeypatch.setattr(sys, "argv", ["onay.py", "ver", str(film), "--kapi", "tema", "--tema", "A",
                                      "--not", "oto onay", "--kaynak", "otomatik"])
    onay.main()
    assert _kapi.onay_oku(film)["onaylar"]["tema"]["A"]["kaynak"] == "otomatik"

    with pytest.raises(SystemExit):
        onay.ver_tema(film, "A", "x", kaynak="uydurma")


def test_hikaye_onayla_kaynak_otomatik_ve_yonetmen_uzerine_yazma(tmp_path, monkeypatch):
    film = tmp_path / "film"
    (film / "00_brief").mkdir(parents=True)
    (film / "02_senaryo").mkdir(parents=True)
    (film / "00_brief" / "anlatim.md").write_text("Bir gemi kalkar.", encoding="utf-8")
    monkeypatch.setattr(hikaye._ortak, "film_yolu", lambda f: film)
    monkeypatch.setattr(hikaye._yorumcu, "_model", lambda m=None: "test/model")

    def _a(**kw):
        d = dict(film="f", yeniden=False, json=False, dosya=None, metin=None, not_="", halka="sinopsis", kaynak="yonetmen")
        d.update(kw)
        return argparse.Namespace(**d)

    hikaye.k_sinopsis(_a(), gonder=lambda g: {"choices": [{"message": {"content": "Gemi limandan kalkar."}}]})
    hikaye.k_onayla(_a(not_="oto sinopsis", kaynak="otomatik"))
    d1 = hikaye.durum_hesapla(film)["sinopsis"]
    assert d1["durum"] == "onayli" and d1["onay"]["kaynak"] == "otomatik"

    # Yonetmen kendi notuyla uzerine yazabilir
    hikaye.k_onayla(_a(not_="begendim", kaynak="yonetmen"))
    d2 = hikaye.durum_hesapla(film)["sinopsis"]
    assert d2["onay"]["kaynak"] == "yonetmen" and d2["onay"]["not"] == "begendim"

    # Senaryo onayi (otomatik)
    _senaryo.kaydet(film, {"sahneler": [{"id": "s01", "no": 1, "baslik": "Kalkis", "ozet": "Gemi", "detay": True, "planlar": []}]})
    hikaye._senaryo_durum_yaz(film, "taslak", ust=hikaye.ozet("Gemi limandan kalkar."))
    hikaye.k_onayla_senaryo(_a(halka="senaryo", not_="oto senaryo", kaynak="otomatik"))
    ds = hikaye.durum_hesapla(film)["senaryo"]
    assert ds["durum"] == "onayli" and ds["onay"]["kaynak"] == "otomatik"

    # Eski kayit (kaynak alani yok) -> yonetmen olarak okunur
    js_p = film / "02_senaryo" / "hikaye.json"
    st = json.loads(js_p.read_text(encoding="utf-8"))
    st["sinopsis"]["onay"].pop("kaynak", None)
    js_p.write_text(json.dumps(st), encoding="utf-8")
    assert hikaye.durum_hesapla(film)["sinopsis"]["onay"]["kaynak"] == "yonetmen"


def test_otomatik_kaynak_h3_lisans_ve_kapi_atla_icin_gecersiz(tmp_path):
    film = _hazir_film(tmp_path)
    # onay.py sadece keyframe|niyet|storyboard|tema kabul eder, h3_lisans_kabul'a dokunamaz
    sl_before = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    assert sl_before.get("h3_lisans_kabul") is None
    # _kapi.uygula sert kapida (TESLIM) atla olmadan yine cikis 3 ile engeller
    with pytest.raises(SystemExit) as exc:
        _kapi.uygula(film, "TESLIM", "onay yok", dry_run=False, atla=None)
    assert exc.value.code == 3
    assert _kapi.onay_oku(film)["atlamalar"] == []

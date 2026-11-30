"""Plan hazirligi: her plan icin kimlik, isik, kamera, sure, ses, niyet durumu; salt okunur, dosya yazmaz."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _hazirlik  # noqa: E402

BRIEF = "# Brief: T\n\n- Tür: Fragman\n- Süre hedefi: 2 dk\n- Tahmini plan sayısı: 3\n"


def _film(tmp_path, shots, sahneler=None, cont=None):
    tmp_path.mkdir(parents=True, exist_ok=True)
    film = tmp_path / "film"
    for d in ("00_brief", "02_senaryo", "03_previz"):
        (film / d).mkdir(parents=True)
    (film / "00_brief" / "brief.md").write_text(BRIEF, encoding="utf-8")
    (film / "02_senaryo" / "senaryo.json").write_text(json.dumps({"sahneler": sahneler or []}), encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": shots}), encoding="utf-8")
    (film / "continuity.json").write_text(json.dumps(cont or {}), encoding="utf-8")
    return film


def _shot(pid, **ek):
    return {"id": pid, "scene": 1, "purpose": f"{pid} baslik", "action": "bir olay", "duration_s": 4.0, "kamera_kaynak": "taslak",
            "kaynak": "plan_listesi", "kaynak_satir": f"1. {pid} · Baslik: bir olay", "location": "", "time": "", "characters": [], **ek}


def test_bos_planlar_her_alanda_eksik(tmp_path):
    r = _hazirlik.hesapla(_film(tmp_path, [_shot("sc01_sh01"), _shot("sc01_sh02")]))
    p = r["planlar"][0]
    assert p["kimlik"] == {"mekan": False, "saat": False, "kisi": False}
    assert p["isik"] is False and p["ses"] is False and p["niyet"] is False
    assert p["kamera"] == "taslak"
    assert p["sure"] == {"sn": 4.0, "varsayilan": True}
    assert r["ozet"] == {"toplam": 2, "mekan": 0, "saat": 0, "kisi": 0, "isik": 0, "ses": 0, "niyet": 0, "kamera_taslak": 2, "sure_varsayilan": 2}


def test_dolu_alanlar_sayilir(tmp_path):
    shots = [_shot("sc01_sh01", location="galata", time="gece", characters=["marangoz"], lighting="moonlit rim light", audio="rüzgâr",
                   kamera_kaynak="niyet"), _shot("sc01_sh02")]
    r = _hazirlik.hesapla(_film(tmp_path, shots))
    p = r["planlar"][0]
    assert p["kimlik"] == {"mekan": True, "saat": True, "kisi": True}
    assert p["isik"] is True and p["ses"] is True and p["kamera"] == "belirlendi"
    assert (r["ozet"]["mekan"], r["ozet"]["isik"], r["ozet"]["kamera_taslak"]) == (1, 1, 1)


def test_satirda_acik_sure_varsa_varsayilan_degil(tmp_path):
    shots = [_shot("sc01_sh01", duration_s=3.75, kaynak_satir="10. sc01_sh01 (Revize · Uzun 3.75 sn) · Baslik: olay")]
    r = _hazirlik.hesapla(_film(tmp_path, shots))
    assert r["planlar"][0]["sure"] == {"sn": 3.75, "varsayilan": False}


def test_sahnenin_ses_notu_plana_sayilir(tmp_path):
    shots = [_shot("sc01_sh01")]
    sahneler = [{"id": "s01", "planlar": ["sc01_sh01"], "ses": {"ortam": "dalga sesi", "muzik": "", "efekt": ""}}]
    assert _hazirlik.hesapla(_film(tmp_path, shots, sahneler))["planlar"][0]["ses"] is True


def test_film_kilitleri_sablonsa_isaretlenir_ozelse_degil(tmp_path):
    sablon = {"capture_lock": "Shot on a large-format digital cinema camera, 35mm lens feel", "grade_lock": "neutral natural color, soft contrast, no stylized color grade"}
    assert _hazirlik.hesapla(_film(tmp_path / "a", [_shot("p1")], cont=sablon))["film_kilitleri_sablon"] is True
    ozel = {"capture_lock": "handheld 35mm, swell", "grade_lock": "teal shadows, crushed blacks"}
    assert _hazirlik.hesapla(_film(tmp_path / "b", [_shot("p1")], cont=ozel))["film_kilitleri_sablon"] is False


def test_olcek_sapmasi_rapor_edilir(tmp_path):
    r = _hazirlik.hesapla(_film(tmp_path, [_shot("p1"), _shot("p2"), _shot("p3")]))
    assert r["olcek"]["toplam_sn"] == 12.0 and r["olcek"]["sure_hedef_sn"] == 120.0
    assert "OLCEK_SAPMASI" in (r["olcek"]["uyari"] or "")


def test_hesap_dosya_yazmaz(tmp_path):
    film = _film(tmp_path, [_shot("p1")])
    once = {p: p.stat().st_mtime_ns for p in film.rglob("*") if p.is_file()}
    _hazirlik.hesapla(film)
    assert {p: p.stat().st_mtime_ns for p in film.rglob("*") if p.is_file()} == once

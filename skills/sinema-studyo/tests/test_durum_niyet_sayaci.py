"""Durum ozetindeki "niyet N/M onayli": kapi yalniz H3 planlarini sayar; Blender/kod plan niyetleri istege bagli ve ayri yazilir."""
import json

import _niyet
import _ortak
import durum
from yardimci import DARBE, _film26, _kartla


def _blender(film, shot_id):
    yol = _niyet.shotlist_yolu(film)
    veri = _ortak.json_oku(yol)
    veri["shots"] = [{**s, "engine": "blender"} if s.get("id") == shot_id else s for s in veri["shots"]]
    _ortak.json_yaz(yol, veri)


def _kanit(film):
    return next(x["evidence"] for x in durum.asama_listesi(film) if x["key"].startswith("4"))


def test_blender_plan_niyeti_h3_paydasina_girmez_ve_ayri_yazilir(tmp_path):
    import onay
    film = _film26(tmp_path, shots=["a", "b"])
    _kartla(film, "a", DARBE)
    _kartla(film, "b", DARBE)
    _blender(film, "b")
    assert "niyet 0/1 onaylı" in _kanit(film) and "0/1 Blender/kod plan niyeti onaylı" in _kanit(film)
    assert onay.ver_niyet(film, "b", "Plan niyetlerini de onaylıyorum.") == ""
    kanit = _kanit(film)
    assert "niyet 0/1 onaylı" in kanit and "1/1 Blender/kod plan niyeti onaylı (istege bagli)" in kanit
    assert "0/2" not in kanit


def test_yalniz_blender_planli_filmde_h3_niyet_sayaci_yok(tmp_path):
    film = _film26(tmp_path, shots=["a"])
    _kartla(film, "a", DARBE)
    _blender(film, "a")
    kanit = _kanit(film)
    assert "niyet 0/" not in kanit and "0/1 Blender/kod plan niyeti onaylı" in kanit
    assert json.dumps(kanit)


def test_lisans_raporu_kurgudan_eskiyse_teslim_asamasi_tamam_degil(tmp_path):
    import os
    film = _film26(tmp_path, shots=["a"])
    (film / "05_kurgu").mkdir(exist_ok=True)
    (film / "08_teslim").mkdir(exist_ok=True)
    edit, rapor = film / "05_kurgu" / "edit.json", film / "08_teslim" / "LICENSE_REPORT.md"
    edit.write_text("{}", encoding="utf-8")
    rapor.write_text("r", encoding="utf-8")
    teslim = lambda: next(x for x in durum.asama_listesi(film) if x["key"].startswith("9"))   # noqa: E731
    os.utime(rapor, (1_800_000_100, 1_800_000_100))
    os.utime(edit, (1_800_000_000, 1_800_000_000))
    assert teslim()["status"] == "tamam" and "guncel" in teslim()["evidence"]
    os.utime(edit, (1_800_000_200, 1_800_000_200))                     # kurgu rapordan sonra degisti
    assert teslim()["status"] != "tamam" and "eski" in teslim()["evidence"]

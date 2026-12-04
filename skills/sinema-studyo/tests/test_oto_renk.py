"""oto._durak3_plan renk adimlari: baslangic (grade yoksa), ic renkli master ya da DaVinci paketi; QC teslim dosyasinda."""
import json

import pytest

import _renk
import oto


@pytest.fixture(autouse=True)
def _optik(monkeypatch):
    monkeypatch.setattr(oto, "_realesrgan_hazir", lambda: False)


def _film(tmp_path):
    film = tmp_path / "pilot-renk"
    (film / "03_previz").mkdir(parents=True)
    (film / "05_kurgu" / "rough").mkdir(parents=True)
    (film / "05_kurgu" / "rough" / "pilot-renk_rough_v1.mp4").write_bytes(b"mp4")
    (film / "07_renk" / "luts").mkdir(parents=True)
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"fps": 24, "aspect_ratio": "16:9", "shots": []}),
                                                      encoding="utf-8")
    return film


def _adimlar(plan):
    return [a for a, _, _ in plan]


def _args(plan, adim):
    return next(args for a, _, args in plan if a == adim)


def test_grade_yoksa_baslangic_ve_renk_master(tmp_path):
    film = _film(tmp_path)
    plan, _, hedef = oto._durak3_plan(film, "1920x1080")
    assert _adimlar(plan) == ["renk_baslangic", "master", "renk_master", "qc", "lisans"]
    assert plan[0][1:] == ("renk", ["baslangic", str(film), "--yaz"])
    assert hedef.name == "pilot-renk_1080p_optical_LOOK0.mp4"
    renk = _args(plan, "renk_master")
    assert "--renk" in renk
    assert renk[renk.index("--cikti") + 1].endswith("pilot-renk_1080p_optical_RENK.mp4")
    assert _args(plan, "master")[_args(plan, "master").index("--cikti") + 1] == str(hedef)


def test_qc_ic_renkli_dosyada(tmp_path):
    film = _film(tmp_path)
    _renk.yaz(film, {"default": {"lut": "a.cube"}})
    plan, _, _ = oto._durak3_plan(film, "1920x1080", "prores")
    assert _adimlar(plan) == ["master", "renk_master", "qc", "lisans"]
    qc = _args(plan, "qc")
    assert qc[1].endswith("pilot-renk_1080p_optical_prores_RENK.mov")
    assert qc[1] == _args(plan, "renk_master")[_args(plan, "renk_master").index("--cikti") + 1]


def test_davinci_teslim_paket_qc_temiz(tmp_path):
    film = _film(tmp_path)
    _renk.yaz(film, {"teslim": "davinci", "default": {"lut": "a.cube"}})
    plan, _, hedef = oto._durak3_plan(film, "1920x1080")
    assert _adimlar(plan) == ["master", "davinci_paket", "qc", "lisans"]
    assert plan[1][1:] == ("renk", ["davinci-paket", str(film)])
    assert _args(plan, "qc")[1] == str(hedef)


def test_grade_lutsuz_teslim_yok_renk_adimi_yok(tmp_path):
    film = _film(tmp_path)
    _renk.yaz(film, {"default": {"strength": 0.5}})
    plan, _, hedef = oto._durak3_plan(film, "1920x1080")
    assert _adimlar(plan) == ["master", "qc", "lisans"]
    assert _args(plan, "qc")[1] == str(hedef)


def test_acik_ic_teslim_lutsuz_renk_master_kalir(tmp_path):
    """Yonetmen ic teslimi acikca secip LUT'lari silmisse adim kalir; kurgu acik 'Renk katmani bos' hatasi verir."""
    film = _film(tmp_path)
    _renk.yaz(film, {"teslim": "ic", "default": {}})
    assert "renk_master" in _adimlar(oto._durak3_plan(film, "1920x1080")[0])


def test_bozuk_grade_plani_dusurmez_temiz_teslim(tmp_path):
    film = _film(tmp_path)
    (film / "07_renk" / "grade.json").write_text("{bozuk", encoding="utf-8")
    plan, _, hedef = oto._durak3_plan(film, "1920x1080")
    assert "renk_baslangic" not in _adimlar(plan)
    assert "renk_master" in _adimlar(plan)    # kurgu --renk bozuk dosyayi acik hatayla bildirir

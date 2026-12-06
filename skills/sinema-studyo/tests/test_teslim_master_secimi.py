"""teslim master secimi: 07_renk/grade.json `teslim` tercihi (ic -> _RENK, davinci -> _LOOK0 + LUT/grade dosyalari),
sonra en buyuk cozunurluk ve dosya boyutu; `--master` ile acik secim yalniz 08_teslim/masters altindan."""
import json
import os

import pytest

import teslim


def _film(tmp_path, teslim_tercihi=None):
    f = tmp_path / "film"
    (f / "03_previz").mkdir(parents=True)
    m = f / "08_teslim" / "masters"
    m.mkdir(parents=True)
    (f / "03_previz" / "shotlist.json").write_text(json.dumps({"territory": ["TR"], "shots": []}), encoding="utf-8")
    (f / "08_teslim" / "rights.json").write_text("{}", encoding="utf-8")
    (f / "08_teslim" / "LICENSE_REPORT.md").write_text("# L\n- Kritik lisans engeli gorulmedi.\n", encoding="utf-8")
    (m / "film_1080p_ai_LOOK0.mp4").write_bytes(b"t" * 30)
    (m / "film_2160p_ai_LOOK0.mp4").write_bytes(b"T" * 20)
    (m / "film_1080p_ai_RENK.mp4").write_bytes(b"r" * 40)
    (m / "film_2160p_ai_RENK.mp4").write_bytes(b"R" * 25)
    # en yeni dosya kucuk bir taslak: eski "en_yeni" kurali bunu secerdi
    taslak = m / "film_720p_ai_RENK.mp4"
    taslak.write_bytes(b"x")
    os.utime(taslak, (taslak.stat().st_atime, taslak.stat().st_mtime + 100))
    if teslim_tercihi:
        (f / "07_renk" / "luts").mkdir(parents=True)
        (f / "07_renk" / "grade.json").write_text(json.dumps({"teslim": teslim_tercihi,
                                                              "default": {"lut": "07_renk/luts/main.cube"}}), encoding="utf-8")
        (f / "07_renk" / "luts" / "main.cube").write_text("LUT_3D_SIZE 2\n", encoding="utf-8")
    return f


@pytest.fixture(autouse=True)
def kapilar_sahte(monkeypatch):
    monkeypatch.setattr(teslim, "_kapilar_raporu", lambda film: {"hazir": True})
    monkeypatch.setattr(teslim, "_master_medya_sorunu", lambda film, master: None)


def _manifest(film, sonuc):
    return json.loads((film / sonuc["paket"] / "manifest.json").read_text(encoding="utf-8"))


def test_varsayilan_ic_renk_en_buyuk_cozunurluklu_renk_master(tmp_path):
    film = _film(tmp_path)
    durum = teslim.liste(film)
    assert durum["master_onerilen"] == "08_teslim/masters/film_2160p_ai_RENK.mp4"
    assert durum["renk_teslim"] == "ic"
    adaylar = {a["rel_path"]: a for a in durum["master_adaylari"]}
    assert adaylar["08_teslim/masters/film_2160p_ai_RENK.mp4"] == {
        "rel_path": "08_teslim/masters/film_2160p_ai_RENK.mp4", "renk": "renk", "cozunurluk": 2160, "boyut": 25, "onerilen": True}
    assert adaylar["08_teslim/masters/film_1080p_ai_LOOK0.mp4"]["renk"] == "temiz"
    assert sum(a["onerilen"] for a in durum["master_adaylari"]) == 1
    sonuc = teslim.paket(film, [], tarih="2026-12-05")
    master = [d for d in _manifest(film, sonuc)["dosyalar"] if d["oge"] == "master"]
    assert [d["kaynak"] for d in master] == ["08_teslim/masters/film_2160p_ai_RENK.mp4"]


def test_davinci_tercihi_temiz_master_ve_lut_paketlenir(tmp_path):
    film = _film(tmp_path, teslim_tercihi="davinci")
    assert teslim.liste(film)["master_onerilen"] == "08_teslim/masters/film_2160p_ai_LOOK0.mp4"
    sonuc = teslim.paket(film, [], tarih="2026-12-05")
    paket = film / sonuc["paket"]
    dosyalar = _manifest(film, sonuc)["dosyalar"]
    assert [d["kaynak"] for d in dosyalar if d["oge"] == "master"] == ["08_teslim/masters/film_2160p_ai_LOOK0.mp4"]
    renk = {d["yol"] for d in dosyalar if d["oge"] == "renk"}
    assert {"renk/grade.json", "renk/luts/main.cube"} <= renk
    assert (paket / "renk" / "luts" / "main.cube").is_file()


def test_davinci_paketi_varsa_en_yenisi_kullanilir(tmp_path):
    film = _film(tmp_path, teslim_tercihi="davinci")
    dv = film / "08_teslim" / "davinci" / "20261205-101010"
    (dv / "luts").mkdir(parents=True)
    (dv / "luts" / "main_s0p8000.cube").write_text("LUT", encoding="utf-8")
    (dv / "grade.json").write_text("{}", encoding="utf-8")
    (dv / "renk_haritasi.csv").write_text("shot_id\n", encoding="utf-8")
    sonuc = teslim.paket(film, [], tarih="2026-12-05")
    renk = {d["yol"] for d in _manifest(film, sonuc)["dosyalar"] if d["oge"] == "renk"}
    assert renk == {"renk/luts/main_s0p8000.cube", "renk/grade.json", "renk/renk_haritasi.csv"}


def test_ic_tercihinde_renk_master_yoksa_temize_duser_ve_uyarir(tmp_path):
    film = _film(tmp_path, teslim_tercihi="ic")
    for p in (film / "08_teslim" / "masters").glob("*_RENK.mp4"):
        p.unlink()
    sonuc = teslim.paket(film, [], tarih="2026-12-05")
    m = _manifest(film, sonuc)
    assert [d["kaynak"] for d in m["dosyalar"] if d["oge"] == "master"] == ["08_teslim/masters/film_2160p_ai_LOOK0.mp4"]
    assert any("_RENK" in u for u in m["uyarilar"])


def test_acik_master_secimi(tmp_path):
    film = _film(tmp_path)
    sonuc = teslim.paket(film, [], tarih="2026-12-05", master="08_teslim/masters/film_1080p_ai_LOOK0.mp4")
    assert [d["kaynak"] for d in _manifest(film, sonuc)["dosyalar"] if d["oge"] == "master"] == [
        "08_teslim/masters/film_1080p_ai_LOOK0.mp4"]


@pytest.mark.parametrize("rel", ["08_teslim/rights.json", "08_teslim/masters/yok.mp4", "../disari.mp4"])
def test_acik_master_gecersiz_yol_hata(tmp_path, rel, capsys):
    film = _film(tmp_path)
    with pytest.raises(SystemExit) as e:
        teslim.paket(film, [], tarih="2026-12-05", master=rel)
    assert e.value.code == teslim.KOD_GECERSIZ_MASTER
    assert "master" in capsys.readouterr().err
    assert not (film / "08_teslim" / "paket-2026-12-05").exists()


def test_cli_master_bayragi(tmp_path, capsys):
    film = _film(tmp_path)
    teslim.main(["paket", str(film), "--master", "08_teslim/masters/film_1080p_ai_RENK.mp4", "--json"])
    sonuc = json.loads(capsys.readouterr().out)
    assert sonuc["master"] == "08_teslim/masters/film_1080p_ai_RENK.mp4"

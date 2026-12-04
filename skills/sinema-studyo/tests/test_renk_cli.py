"""color.py yeni alt komutlari: baslangic, ayarla, teslim, davinci-paket, match --film/--plan/--yaz, scopes --film."""
import csv
import json
import shutil
import subprocess

import pytest

import _renk
import color

FFMPEG = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"


def _film(tmp_path):
    film = tmp_path / "cli-film"
    (film / "03_previz").mkdir(parents=True)
    (film / "07_renk" / "luts").mkdir(parents=True)
    (film / "04_cekim" / "takes").mkdir(parents=True)
    sl = {"shots": [{"id": "sc01_sh01", "scene": 1}, {"id": "sc02_sh01", "scene": 2}]}
    (film / "03_previz" / "shotlist.json").write_text(json.dumps(sl), encoding="utf-8")
    return film


def _calistir(monkeypatch, capsys, *args):
    monkeypatch.setattr("sys.argv", ["color.py", *map(str, args)])
    color.main()
    return json.loads(capsys.readouterr().out)


def _klip(yol, renk):
    subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c={renk}:s=64x36:d=0.5:r=8",
                    "-pix_fmt", "yuv420p", str(yol)], check=True)


def _take_log(film, satirlar):
    with open(film / "04_cekim" / "take-log.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["shot", "take", "karar", "katman", "kapi"])
        w.writeheader()
        w.writerows(satirlar)


def test_make_eski_davranis(monkeypatch, capsys, tmp_path):
    out = _calistir(monkeypatch, capsys, "make", "-o", tmp_path / "a.cube", "--preset", "filmic_soft", "--size", 4)
    assert set(out) == {"lut", "size", "params"} and out["size"] == 4
    satir = (tmp_path / "a.cube").read_text().splitlines()
    assert satir[1] == "LUT_3D_SIZE 4" and len(satir) == 3 + 64


def test_baslangic_onizleme_yazmaz(monkeypatch, capsys, tmp_path):
    film = _film(tmp_path)
    out = _calistir(monkeypatch, capsys, "baslangic", film)
    assert out["yazildi"] is False and out["oneri"]["preset"] == "filmic_soft"
    assert not (film / "07_renk" / "grade.json").exists()
    assert not (film / "07_renk" / "luts" / "baslangic.cube").exists()


def test_baslangic_yaz_ve_yeniden_korumasi(monkeypatch, capsys, tmp_path):
    film = _film(tmp_path)
    out = _calistir(monkeypatch, capsys, "baslangic", film, "--yaz")
    assert out["yazildi"] is True
    grade, _ = _renk.oku(film)
    assert grade["default"] == {"lut": "07_renk/luts/baslangic.cube", "strength": 0.8}
    assert grade["kaynak"] == "otomatik" and grade["teslim"] == "ic"
    assert (film / "07_renk" / "luts" / "baslangic.cube").is_file()
    with pytest.raises(SystemExit) as e:
        _calistir(monkeypatch, capsys, "baslangic", film, "--yaz")
    assert e.value.code == 3
    assert _calistir(monkeypatch, capsys, "baslangic", film, "--yaz", "--yeniden")["yazildi"] is True


def test_ayarla_plan_ve_sil(monkeypatch, capsys, tmp_path):
    film = _film(tmp_path)
    _calistir(monkeypatch, capsys, "ayarla", film, "--hedef", "plan:sc01_sh01", "--lut", "a.cube", "--strength", 0.5,
              "--extra", "eq=contrast=1.1")
    _calistir(monkeypatch, capsys, "ayarla", film, "--hedef", "sahne:2", "--strength", 0.4)
    grade, _ = _renk.oku(film)
    assert grade["shots"]["sc01_sh01"] == {"lut": "07_renk/luts/a.cube", "strength": 0.5, "extra": "eq=contrast=1.1"}
    assert grade["scenes"]["2"] == {"strength": 0.4}
    _calistir(monkeypatch, capsys, "ayarla", film, "--hedef", "plan:sc01_sh01", "--sil")
    assert "sc01_sh01" not in _renk.oku(film)[0]["shots"]


def test_ayarla_gecersiz_extra_reddedilir(monkeypatch, capsys, tmp_path):
    film = _film(tmp_path)
    _calistir(monkeypatch, capsys, "ayarla", film, "--hedef", "default", "--strength", 0.6)
    onceki = (film / "07_renk" / "grade.json").read_text()
    for kotu in (["--extra", "drawtext=text=x"], ["--lut", "../../x.cube"]):
        with pytest.raises(SystemExit) as e:
            _calistir(monkeypatch, capsys, "ayarla", film, "--hedef", "default", *kotu)
        assert e.value.code not in (0, None)
    with pytest.raises(SystemExit):
        _calistir(monkeypatch, capsys, "ayarla", film, "--hedef", "kare:1", "--strength", 0.3)
    assert (film / "07_renk" / "grade.json").read_text() == onceki


def test_teslim_yazar(monkeypatch, capsys, tmp_path):
    film = _film(tmp_path)
    assert _calistir(monkeypatch, capsys, "teslim", film, "davinci")["teslim"] == "davinci"
    assert _renk.oku(film)[0]["teslim"] == "davinci"


def test_davinci_paket_icerik(monkeypatch, capsys, tmp_path):
    film = _film(tmp_path)
    color.lut_yaz(film / "07_renk" / "luts" / "a.cube", "teal_orange", {}, size=3)
    color.lut_yaz(film / "07_renk" / "luts" / "b.cube", "noir_bw", {}, size=3)
    _renk.yaz(film, {"default": {"lut": "a.cube", "strength": 0.5},
                     "scenes": {"2": {"lut": "b.cube", "strength": 1.0}}, "shots": {"sc02_sh01": {"extra": "eq=gamma=1.1"}}})
    out = _calistir(monkeypatch, capsys, "davinci-paket", film)
    assert out["klasor"].startswith("08_teslim/davinci/")      # M10: her paket kendi zaman damgali klasorunde
    kok = film / out["klasor"]
    assert (kok / "grade.json").is_file() and (kok / "luts" / "a_s0p5000.cube").is_file() and (kok / "luts" / "b.cube").is_file()
    satirlar = list(csv.DictReader(open(kok / "renk_haritasi.csv", encoding="utf-8")))
    assert [r["shot_id"] for r in satirlar] == ["sc01_sh01", "sc02_sh01"]
    assert satirlar[0]["lut"] == "luts/a_s0p5000.cube" and satirlar[0]["katman"] == "default"
    assert satirlar[1]["lut"] == "luts/b.cube" and satirlar[1]["extra"] == "eq=gamma=1.1"
    assert all(d.startswith(out["klasor"] + "/") for d in out["dosyalar"])
    ikinci = _calistir(monkeypatch, capsys, "davinci-paket", film)
    assert ikinci["klasor"] != out["klasor"] and (film / out["klasor"] / "grade.json").is_file()


def test_davinci_paket_lutsuz_hata(monkeypatch, capsys, tmp_path):
    with pytest.raises(SystemExit) as e:
        _calistir(monkeypatch, capsys, "davinci-paket", _film(tmp_path))
    assert "boş" in str(e.value.code)


@pytest.mark.ffmpeg_gerekli
def test_match_film_plan_yaz(monkeypatch, capsys, tmp_path):
    film = _film(tmp_path)
    _klip(film / "04_cekim" / "takes" / "ref_t1.mp4", "0x806040")
    _klip(film / "04_cekim" / "takes" / "sc02_t1.mp4", "0x404050")
    _take_log(film, [{"shot": "sc02_sh01", "take": "sc02_t1", "karar": "SECILDI", "katman": "taslak", "kapi": ""}])
    out = _calistir(monkeypatch, capsys, "match", "ref_t1", "--film", film, "--plan", "sc02_sh01", "--yaz")
    assert out["yazildi"] is True
    extra = _renk.oku(film)[0]["shots"]["sc02_sh01"]["extra"]
    assert extra.startswith("eq=contrast=") and _renk.extra_dogrula(extra) == extra


@pytest.mark.ffmpeg_gerekli
def test_scopes_film_cikti_yolu(monkeypatch, capsys, tmp_path):
    film = _film(tmp_path)
    _klip(film / "04_cekim" / "takes" / "sc01_t1.mp4", "0x808080")
    out = _calistir(monkeypatch, capsys, "scopes", "sc01_t1", "--film", film, "--at", 0.25)
    assert out["scopes"] == "07_renk/scopes/sc01_t1_250ms.png"
    assert (film / out["scopes"]).is_file()


def test_grade_dry_run_diske_yazmaz_ve_gecersizde_acik_hata(monkeypatch, capsys, tmp_path):
    film = _film(tmp_path)
    (film / "04_cekim" / "takes" / "sc01_t1.mp4").write_bytes(b"x")
    _take_log(film, [{"shot": "sc01_sh01", "take": "sc01_t1", "karar": "SECILDI", "katman": "taslak", "kapi": ""}])
    color.lut_yaz(film / "07_renk" / "luts" / "a.cube", "neutral", {}, size=2)
    _renk.yaz(film, {"default": {"lut": "a.cube", "strength": 0.5}})
    out = _calistir(monkeypatch, capsys, "grade", film, "--dry-run")
    assert out["graded"] == [{"take": "sc01_t1", "lut": "07_renk/luts/a.cube", "strength": 0.5}]
    assert not (film / "07_renk" / "luts" / ".onbellek").exists()
    (film / "07_renk" / "grade.json").write_text(json.dumps({"default": {"lut": "/etc/x.cube"}}), encoding="utf-8")
    with pytest.raises(SystemExit) as e:
        _calistir(monkeypatch, capsys, "grade", film, "--dry-run")
    assert "07_renk/luts" in str(e.value.code)


def test_video_coz_film_ile_take_once(tmp_path):
    """M12: --film ile take adi verilince once 04_cekim/takes/<ad>.mp4 denenir (kokteki ayni adli dosya degil)."""
    film = _film(tmp_path)
    (film / "sc01_t1").write_bytes(b"kok")
    (film / "sc01_t1.mp4").write_bytes(b"kok")
    (film / "04_cekim" / "takes" / "sc01_t1.mp4").write_bytes(b"take")
    assert color.video_coz(str(film), "sc01_t1").endswith("04_cekim/takes/sc01_t1.mp4")
    assert color.video_coz(str(film), "sc01_t1.mp4").endswith("cli-film/sc01_t1.mp4")


def test_lut_filter_tirnakli_yol_reddedilir():
    """I2: tek tirnakli yol lut3d tirnaklamasini kiramaz; acik hata."""
    with pytest.raises(SystemExit):
        color.lut_filter("/x/a'b.cube", 1.0)
    assert "lut3d=file='/x/a b:c.cube'" not in color.lut_filter("/x/a b:c.cube", 1.0)
    assert "a b\\:c.cube" in color.lut_filter("/x/a b:c.cube", 1.0)

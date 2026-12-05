"""ses dudak --shot: cikti yeni take surumu olur (kaynak ezilmez), take-log ve rights.json model/lisans notu yazilir."""
import csv
import json
import subprocess

import pytest

import _ortak
import ses


def _film(tmp_path):
    (tmp_path / "04_cekim" / "takes").mkdir(parents=True)
    (tmp_path / "06_ses" / "vo").mkdir(parents=True)
    (tmp_path / "04_cekim" / "takes" / "sc01_sh01__t2.mp4").write_bytes(b"video")
    (tmp_path / "06_ses" / "vo" / "VO1.wav").write_bytes(b"ses")
    _ortak.take_log_yaz(tmp_path, {"zaman": "2026-12-01T10:00:00", "shot": "sc01_sh01", "take": "sc01_sh01__t2",
                                   "katman": "kilit", "karar": "SECILDI", "kapi": "GECTI"})
    return tmp_path


def _satirlar(film):
    with open(film / "04_cekim" / "take-log.csv", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_dudak_cikti_yolu_surumlenir_kaynak_ezilmez(tmp_path):
    film = _film(tmp_path)
    kaynak = film / "04_cekim" / "takes" / "sc01_sh01__t2.mp4"
    ilk = ses.dudak_cikti_yolu(film, kaynak)
    assert ilk == film / "04_cekim" / "takes" / "sc01_sh01__t2_dudak1.mp4"
    ilk.write_bytes(b"x")
    assert ses.dudak_cikti_yolu(film, kaynak).name == "sc01_sh01__t2_dudak2.mp4"


def test_dudak_basarili_take_log_ve_lisans_kaydi(tmp_path, monkeypatch):
    film = _film(tmp_path)
    cagri = {}

    def sahte_run(argv, cwd=None, **_k):
        cagri["argv"] = argv
        (film / "04_cekim" / "takes" / "sc01_sh01__t2_dudak1.mp4").write_bytes(b"yeni")
        return subprocess.CompletedProcess(argv, 0)
    monkeypatch.setattr(ses.subprocess, "run", sahte_run)
    monkeypatch.setattr(ses._ortak, "ayarlar", lambda: {})
    ses.main_args(["dudak", str(film / "04_cekim" / "takes" / "sc01_sh01__t2.mp4"), "--ses", str(film / "06_ses" / "vo" / "VO1.wav"),
                   "--film", str(film), "--shot", "sc01_sh01"])
    assert str(film / "04_cekim" / "takes" / "sc01_sh01__t2_dudak1.mp4") in cagri["argv"]
    assert (film / "04_cekim" / "takes" / "sc01_sh01__t2.mp4").read_bytes() == b"video"
    yeni = _satirlar(film)[-1]
    assert (yeni["shot"], yeni["take"], yeni["katman"], yeni["karar"], yeni["kapi"]) == \
        ("sc01_sh01", "sc01_sh01__t2_dudak1", "kilit", "", "UYARI")
    assert "MuseTalk 1.5 (MIT)" in yeni["not"] and "sc01_sh01__t2" in yeni["not"] and "06_ses/vo/VO1.wav" in yeni["not"]
    haklar = json.loads((film / "08_teslim" / "rights.json").read_text(encoding="utf-8"))
    assert {"name": "MuseTalk 1.5", "license": "MIT", "kullanim": "dudak senkronu"} in haklar["other_models"]


def test_dudak_basarisizsa_kayit_yazilmaz(tmp_path, monkeypatch):
    film = _film(tmp_path)
    monkeypatch.setattr(ses.subprocess, "run", lambda argv, cwd=None, **_k: subprocess.CompletedProcess(argv, 1))
    monkeypatch.setattr(ses._ortak, "ayarlar", lambda: {})
    with pytest.raises(SystemExit):
        ses.main_args(["dudak", str(film / "04_cekim" / "takes" / "sc01_sh01__t2.mp4"),
                       "--ses", str(film / "06_ses" / "vo" / "VO1.wav"), "--film", str(film), "--shot", "sc01_sh01"])
    assert len(_satirlar(film)) == 1
    assert not (film / "08_teslim" / "rights.json").exists()


def test_dudak_cikti_kaynagi_ezemez(tmp_path):
    film = _film(tmp_path)
    v = str(film / "04_cekim" / "takes" / "sc01_sh01__t2.mp4")
    with pytest.raises(SystemExit):
        ses.main_args(["dudak", v, "--ses", str(film / "06_ses" / "vo" / "VO1.wav"), "-o", v, "--dry-run"])


def test_dudak_cikti_ya_da_shot_zorunlu(tmp_path):
    film = _film(tmp_path)
    with pytest.raises(SystemExit):
        ses.main_args(["dudak", str(film / "04_cekim" / "takes" / "sc01_sh01__t2.mp4"),
                       "--ses", str(film / "06_ses" / "vo" / "VO1.wav"), "--dry-run"])

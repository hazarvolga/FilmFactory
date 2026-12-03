"""Kapi kademeleri: yalniz sert kapilar durdurur, digerleri uyarir (GPU/ag gerektirmez)."""
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))

import _kapi  # noqa: E402
import _kapi_kademe  # noqa: E402
from test_kapilar import _film  # noqa: E402,F401


@pytest.fixture(autouse=True)
def bos_ayar(tmp_path, monkeypatch):
    monkeypatch.setenv("SINEMA_CONFIG", str(tmp_path / "yok.json"))


def test_sert_kume_tam():
    assert _kapi_kademe.SERT_KAPILAR == {"BELLEK", "BOLGE", "KEYFRAME KONTROL", "KILIT KEYFRAME", "TESLIM"}


@pytest.mark.parametrize("ad", ["BELLEK", "bolge", " Teslim ", "keyframe kontrol", "KILIT KEYFRAME"])
def test_sert_kapilar(ad):
    assert _kapi_kademe.kademe(ad) == "sert"


@pytest.mark.parametrize("ad", ["STORYBOARD", "NIYET", "BITIS KARESI", "KEYFRAME", "RED TAKE",
                                "KESILEMEZ AN", "TEMA", "tema A", "BRIEF", "YENI BILINMEYEN"])
def test_uyari_kapilari(ad):
    assert _kapi_kademe.kademe(ad) == "uyari"


def test_yeni_hatta_uyari_kapisi_durdurmaz(tmp_path, capsys):
    _kapi.uygula(_film(tmp_path), "STORYBOARD", "onay yok")
    err = capsys.readouterr().err
    assert "STORYBOARD KAPISI: onay yok." in err and "engel degil" in err

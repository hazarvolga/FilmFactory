"""B7 / P1-20: mekan + saat bazli yerel HDRI secimi (ag yok, dosyalar tmp_path'te)."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _blender_sahne_kur  # noqa: E402
import _polyhaven  # noqa: E402


def _hdri_koy(film: Path, adlar: list[str]) -> None:
    for ad in adlar:
        d = film / "01_bible" / "referans" / "polyhaven" / "hdri" / ad
        d.mkdir(parents=True, exist_ok=True)
        (d / f"{ad}_2k.exr").write_bytes(b"x")


ADLAR = ["abandoned_hall", "dikhololo_night", "kloofendal_clear_sky", "aaa_unknown"]


def test_gece_mekani_gece_hdri_alir(tmp_path):
    _hdri_koy(tmp_path, ADLAR)
    secim = _polyhaven.yerel_hdri_bul(tmp_path, gece=True, ic_mekan=False)
    assert "dikhololo_night" in secim


def test_gunduz_dis_mekan_gunduz_hdri_alir(tmp_path):
    _hdri_koy(tmp_path, ADLAR)
    secim = _polyhaven.yerel_hdri_bul(tmp_path, gece=False, ic_mekan=False)
    assert "kloofendal_clear_sky" in secim


def test_ic_mekan_ic_hdri_alir(tmp_path):
    _hdri_koy(tmp_path, ADLAR)
    secim = _polyhaven.yerel_hdri_bul(tmp_path, gece=False, ic_mekan=True)
    assert "abandoned_hall" in secim


def test_ipucu_yoksa_eski_siralama_geri_dusus(tmp_path):
    _hdri_koy(tmp_path, ["zzz_a", "bbb_b"])
    assert "bbb_b" in _polyhaven.yerel_hdri_bul(tmp_path, gece=True, ic_mekan=False)
    assert "bbb_b" in _polyhaven.yerel_hdri_bul(tmp_path)


def test_bos_klasor_none(tmp_path):
    assert _polyhaven.yerel_hdri_bul(tmp_path, gece=True) is None


def test_master_set_spec_continuity_geceden_hdri_secer(tmp_path):
    _hdri_koy(tmp_path, ADLAR)
    (tmp_path / "continuity.json").write_text(
        '{"locations": {"liman": {"description": "harbor", "time_of_day": "night"}}}', encoding="utf-8"
    )
    spec = _blender_sahne_kur.master_set_spec_kur(tmp_path, "liman")
    assert spec["gece"] is True
    assert "dikhololo_night" in spec["hdri_path"]

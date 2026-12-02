"""Faz 3 / Task 4: otomatik gorsel & temporal flicker dogrulama kapisi testleri."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _kod_dogrula


def _grad_kare(shift: int, w: int = 128, h: int = 72) -> np.ndarray:
    x = np.linspace(20, 200, w, dtype=np.float32)
    row = np.roll(x, shift)
    img = np.tile(row, (h, 1))
    return np.stack([img, img * 0.9, img * 0.8], axis=2).astype(np.uint8)


def test_duzgun_hareketli_kareler_gecer():
    kareler = [_grad_kare(i * 2) for i in range(6)]
    r = _kod_dogrula.kareleri_dogrula(kareler, beklenen_boyut=(128, 72))
    assert r["ok"] is True
    assert r["kare_sayisi"] == 6
    assert r["metrikler"]["max_flicker"] < 18.0


def test_bos_kare_ve_cozunurluk_uyusmazligi_yakalanir():
    bos = [np.zeros((72, 128, 3), dtype=np.uint8) for _ in range(3)]
    r = _kod_dogrula.kareleri_dogrula(bos, beklenen_boyut=(1920, 1080))
    assert r["ok"] is False
    assert any("Cozunurluk" in h for h in r["hatalar"])
    assert any("Bos/duz kare" in h for h in r["hatalar"])


def test_yuksek_temporal_flicker_yakalanir():
    # Alternatif siyah/beyaz titresim (1-frame strobe)
    koyu = np.full((64, 64, 3), 25, dtype=np.uint8)
    koyu[:, :32] = 45
    acik = np.full((64, 64, 3), 210, dtype=np.uint8)
    acik[:, :32] = 180
    r = _kod_dogrula.kareleri_dogrula([koyu, acik, koyu, acik])
    assert r["ok"] is False
    assert any("temporal flicker" in h for h in r["hatalar"])

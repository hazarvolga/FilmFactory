"""GUI 'Modeller': rol bazli model secimi ve varsayilan video motoru. MLX-Serve'e gidilmez."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _ortak  # noqa: E402
import mlx_medya  # noqa: E402

MODELLER = [{"id": "a/image-hazir", "capabilities": ["image"], "state": "ready"},
            {"id": "b/image-secili", "capabilities": ["image"], "state": "unloaded"},
            {"id": "c/muzik", "capabilities": ["audio", "music"], "state": "unloaded"}]


def _ayar(monkeypatch, **kw):
    monkeypatch.setattr(_ortak, "ayarlar", lambda: {"modeller": kw.get("modeller", {}), "video_motoru": kw.get("video_motoru", "h3")})
    monkeypatch.setattr(mlx_medya, "modeller", lambda: MODELLER)


def test_ayar_yoksa_ilk_hazir_model(monkeypatch):
    _ayar(monkeypatch)
    assert mlx_medya.model_sec("image") == "a/image-hazir"


def test_kullanici_secimi_hazir_modelden_once_gelir(monkeypatch):
    _ayar(monkeypatch, modeller={"image": "b/image-secili"})
    assert mlx_medya.model_sec("image") == "b/image-secili"
    assert mlx_medya.model_sec("image", zorla="x/y") == "x/y"


def test_kurulu_olmayan_secim_sessizce_geri_duser(monkeypatch):
    _ayar(monkeypatch, modeller={"image": "yok/model"})
    assert mlx_medya.model_sec("image") == "a/image-hazir"


def test_dry_run_secimi_gosterir(monkeypatch):
    _ayar(monkeypatch, modeller={"music": "c/muzik"})
    assert mlx_medya.model_sec("music", dry=True) == "c/muzik"
    assert "image" in mlx_medya.model_sec("image", dry=True)


def test_varsayilan_motor_ayardan_gelir(monkeypatch):
    _ayar(monkeypatch)
    assert _ortak.varsayilan_motor() == "h3"
    _ayar(monkeypatch, video_motoru="ltx-mlx")
    assert _ortak.varsayilan_motor() == "ltx-mlx"

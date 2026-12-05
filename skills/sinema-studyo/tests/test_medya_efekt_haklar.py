"""medya efekt --film: uretim basarili olunca kullanilan model rights.json other_models'e yazilir (dudak senkronuyla ayni
yardimci). Gercek model cagrisi yok: istek/model secimi sahte."""
import json
import types

import pytest

import mlx_medya


@pytest.fixture
def sahte_sunucu(monkeypatch):
    monkeypatch.setattr(mlx_medya, "model_sec", lambda yetenek, zorla=None, dry=False: "stable-audio-open-small")
    monkeypatch.setattr(mlx_medya, "istek", lambda yol, govde, dry, timeout=1800: (b"RIFFwav", "audio/wav"))


def _ns(film, out, **ek):
    return types.SimpleNamespace(prompt="door slam. TrackType: SFX", sure=1.5, seed=42, steps=None, model=None,
                                 dry_run=False, yeniden=False, out=str(out), film=str(film) if film else None, **ek)


def _haklar(film):
    return json.loads((film / "08_teslim" / "rights.json").read_text(encoding="utf-8"))


def test_efekt_film_ile_modeli_rights_json_a_yazar(tmp_path, sahte_sunucu):
    out = tmp_path / "06_ses" / "sfx" / "sfx01.wav"
    mlx_medya.k_efekt(_ns(tmp_path, out))
    assert out.read_bytes() == b"RIFFwav"
    assert _haklar(tmp_path)["other_models"] == [
        {"name": "stable-audio-open-small", "license": "Stability AI Community License", "kullanim": "ses efekti"}]
    mlx_medya.k_efekt(_ns(tmp_path, tmp_path / "06_ses" / "sfx" / "sfx02.wav"))
    assert len(_haklar(tmp_path)["other_models"]) == 1  # ayni model tekrar yazilmaz


def test_efekt_filmsiz_rights_yazmaz(tmp_path, sahte_sunucu):
    mlx_medya.k_efekt(_ns(None, tmp_path / "x.wav"))
    assert not (tmp_path / "08_teslim" / "rights.json").exists()


def test_efekt_basarisizsa_rights_yazmaz(tmp_path, monkeypatch):
    monkeypatch.setattr(mlx_medya, "model_sec", lambda *a, **k: "stable-audio-open-small")
    monkeypatch.setattr(mlx_medya, "istek", lambda *a, **k: None)
    mlx_medya.k_efekt(_ns(tmp_path, tmp_path / "06_ses" / "sfx" / "a.wav"))
    assert not (tmp_path / "08_teslim" / "rights.json").exists()


def test_bilinmeyen_modelde_lisans_kontrol_notu():
    assert mlx_medya.efekt_model_kaydi("ozel-sfx")["license"].startswith("bilinmiyor")

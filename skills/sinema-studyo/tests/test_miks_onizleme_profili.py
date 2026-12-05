"""Dinleme profili: yalniz onizleme dosyasi (06_ses/onizleme/<profil>.wav) uretir; master ve mix-vN degismez."""
import json

import pytest

import mix


def test_profil_filtre_eslemesi():
    assert mix.onizleme_filtre("studyo") == "anull"
    assert mix.onizleme_filtre("kulaklik").startswith("crossfeed=")
    tel = mix.onizleme_filtre("telefon")
    assert "highpass=f=300" in tel and "lowpass=f=3400" in tel and "pan=mono" in tel
    tv = mix.onizleme_filtre("tv")
    assert "highpass=f=80" in tv and "acompressor" in tv


def test_bilinmeyen_profil_hata():
    with pytest.raises(ValueError):
        mix.onizleme_filtre("arac")


def test_onizleme_komutu_kaynagi_degistirmez_ayri_dosyaya_yazar(tmp_path):
    kaynak = tmp_path / "06_ses" / "mix" / "mix-v2.wav"
    cikti = tmp_path / "06_ses" / "onizleme" / "telefon.wav"
    argv = mix.onizleme_komutu(str(kaynak), str(cikti), "telefon")
    assert argv[argv.index("-i") + 1] == str(kaynak)
    assert argv[-1] == str(cikti)
    assert argv[argv.index("-af") + 1] == mix.onizleme_filtre("telefon")


def test_onizleme_kaynagi_en_yuksek_surum_sayisal_sirayla(tmp_path):
    d = tmp_path / "06_ses" / "mix"
    d.mkdir(parents=True)
    for ad in ("mix-v2.wav", "mix-v10.wav", "mix-v9.wav", "mix_youtube_14lufs.wav"):
        (d / ad).write_bytes(b"x")
    assert mix.onizleme_kaynagi(str(tmp_path)).endswith("mix-v10.wav")


def test_onizleme_kaynagi_yoksa_none(tmp_path):
    assert mix.onizleme_kaynagi(str(tmp_path)) is None


def test_varsayilan_profil_plandan(tmp_path):
    d = tmp_path / "06_ses" / "mix"
    d.mkdir(parents=True)
    assert mix.plan_dinleme_profili(str(tmp_path)) == "studyo"
    (d / "mix.json").write_text(json.dumps({"katmanlar": [], "dinleme_profili": "tv"}), encoding="utf-8")
    assert mix.plan_dinleme_profili(str(tmp_path)) == "tv"
    (d / "mix.json").write_text(json.dumps({"dinleme_profili": "bozuk"}), encoding="utf-8")
    assert mix.plan_dinleme_profili(str(tmp_path)) == "studyo"

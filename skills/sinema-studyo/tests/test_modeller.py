"""Kurulu modeller ve rol bazli secim (_modeller, ayar.py): GUI ve ajanlar ayni kodu kullanir. MLX-Serve taklit edilir."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _modeller  # noqa: E402
import ayar  # noqa: E402

SERVER = [
    {"id": "m/gemma", "capabilities": ["chat", "vision"], "bytes_on_disk": 5_100_000_000, "state": "ready"},
    {"id": "r/flux", "capabilities": ["image"], "bytes_on_disk": 4_600_000_000, "state": "unloaded"},
    {"id": "d/ace", "capabilities": ["audio", "music"], "bytes_on_disk": 3_000_000_000, "state": "unloaded"},
]


@pytest.fixture
def cfg(tmp_path, monkeypatch):
    yol = tmp_path / "config.json"
    monkeypatch.setenv("SINEMA_CONFIG", str(yol))
    monkeypatch.setattr(_modeller, "fetch_server_models", lambda: (SERVER, {"free_mib": 20480}))
    monkeypatch.setattr(_modeller, "hf_cache_names", lambda: ["mlx-community/whisper-large-v3-turbo"])
    return yol


def _kart(d, rol):
    return next(c for c in d["roles"] if c["role"] == rol)


def test_tarama_rollere_esler(cfg):
    d = _modeller.scan()
    assert [o["id"] for o in _kart(d, "metin")["options"] if not o.get("bulut")] == ["m/gemma"] and [o["id"] for o in _kart(d, "muzik")["options"] if not o.get("bulut")] == ["d/ace"]
    assert d["server_online"] is True and d["free_gb"] == 20.0 and _kart(d, "video")["current"] == "h3"


def test_kaydet_izinli_anahtar_ve_yedek(cfg):
    cfg.write_text(json.dumps({"film_kok": "/x", "tts": {"ingilizce": "kokoro"}}), encoding="utf-8")
    _modeller.kaydet({"metin": "m/gemma", "gorsel": "r/flux", "konusma": "kokoro"})
    c = json.loads(cfg.read_text(encoding="utf-8"))
    assert c["niyet_modeli"] == "m/gemma" and c["modeller"]["image"] == "r/flux" and c["tts"]["varsayilan"] == "kokoro" and c["film_kok"] == "/x"
    assert cfg.with_name("config.json.bak").exists()
    with pytest.raises(_modeller.ModelHatasi):
        _modeller.kaydet({"rm": "x"})
    with pytest.raises(_modeller.ModelHatasi):
        _modeller.kaydet({"gorsel": "yok/model"})


def test_ayar_komutu_json_ve_secim(cfg, capsys):
    ayar.main(["modeller", "--json"])
    assert json.loads(capsys.readouterr().out)["roles"][0]["role"] == "metin"
    ayar.main(["modeller", "--sec", "gorsel=r/flux", "--json"])
    assert json.loads(cfg.read_text(encoding="utf-8"))["modeller"]["image"] == "r/flux"
    with pytest.raises(SystemExit):
        ayar.main(["modeller", "--sec", "gorsel=yok/model"])

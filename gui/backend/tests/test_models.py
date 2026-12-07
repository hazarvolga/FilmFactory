"""Modeller karti: tarama rollere dogru eslenir, secim yalniz kurulu seceneklerden kaydedilir. MLX-Serve taklit edilir."""
import json

import pytest
from fastapi.testclient import TestClient

from gui.backend import models_scan
from gui.backend.app import app
from gui.backend.tests.film_root import ROOT

client = TestClient(app)
SERVER = [
    {"id": "m/gemma-4b", "capabilities": ["chat", "vision"], "bytes_on_disk": 5_100_000_000, "state": "ready"},
    {"id": "m/qwen-30b", "capabilities": ["chat"], "bytes_on_disk": 17_000_000_000, "state": "unloaded"},
    {"id": "r/flux-klein", "capabilities": ["image"], "bytes_on_disk": 4_600_000_000, "state": "unloaded"},
    {"id": "d/ace-step", "capabilities": ["audio", "music"], "bytes_on_disk": 3_000_000_000, "state": "unloaded"},
    {"id": "d/stable-audio", "capabilities": ["audio", "sound"], "bytes_on_disk": 2_000_000_000, "state": "unloaded"},
]
CONFIG = ROOT / "yok.json"


@pytest.fixture(autouse=True)
def sahte(monkeypatch):
    monkeypatch.setattr(models_scan._modeller, "fetch_server_models", lambda: (SERVER, {"free_mib": 20480}))
    monkeypatch.setattr(models_scan._modeller, "hf_cache_names", lambda: ["mlx-community/whisper-large-v3-turbo", "x/baska"])
    CONFIG.unlink(missing_ok=True)
    yield
    CONFIG.unlink(missing_ok=True)


def _card(data, role):
    return next(c for c in data["roles"] if c["role"] == role)


def test_scan_maps_models_to_roles_and_marks_fit():
    d = client.get("/api/models").json()
    # BL-1a: metin rollerine Google ("bulut": True) secenekleri eklendi; yerel liste degismez
    assert [o["id"] for o in _card(d, "metin")["options"] if not o.get("bulut")] == ["m/gemma-4b", "m/qwen-30b"]
    # BL-1b: gorsel ve duzenleme rollerine de Google ("bulut": True) secenekleri eklendi; yerel liste degismez
    assert [o["id"] for o in _card(d, "gorsel")["options"] if not o.get("bulut")] == ["r/flux-klein"]
    # BL-1c: muzik rolune Lyria ("bulut": True) eklendi; yerel liste degismez
    assert [o["id"] for o in _card(d, "muzik")["options"] if not o.get("bulut")] == ["d/ace-step"]
    assert [o["id"] for o in _card(d, "sfx")["options"]] == ["d/stable-audio"]
    assert [o["id"] for o in _card(d, "transkripsiyon")["options"]] == ["mlx-community/whisper-large-v3-turbo"]
    qwen = next(o for o in _card(d, "metin")["options"] if o["id"] == "m/qwen-30b")
    assert qwen["fits"] is True and d["free_gb"] == 20.0 and d["server_online"] is True
    assert _card(d, "video")["current"] == "h3" and _card(d, "duzenleme")["current"] == "mlx-serve"


def test_save_writes_whitelisted_keys_and_a_backup():
    CONFIG.write_text(json.dumps({"film_kok": "/x", "tts": {"ingilizce": "kokoro"}}), encoding="utf-8")
    d = client.put("/api/settings/models", json={"secimler": {"metin": "m/qwen-30b", "gorsel": "r/flux-klein", "konusma": "kokoro"}}).json()
    cfg = json.loads(CONFIG.read_text(encoding="utf-8"))
    assert cfg["niyet_modeli"] == "m/qwen-30b" and cfg["modeller"]["image"] == "r/flux-klein"
    assert cfg["tts"] == {"ingilizce": "kokoro", "varsayilan": "kokoro"} and cfg["film_kok"] == "/x"
    assert CONFIG.with_name(CONFIG.name + ".bak").exists() and _card(d, "metin")["current"] == "m/qwen-30b"


def test_save_refuses_unknown_roles_and_models_that_are_not_installed():
    assert client.put("/api/settings/models", json={"secimler": {"rm": "x"}}).status_code == 422
    r = client.put("/api/settings/models", json={"secimler": {"gorsel": "yok/model"}})
    assert r.status_code == 422 and "kurulu" in r.json()["detail"]
    assert not CONFIG.exists()


def test_hikaye_role_local_and_byok_via_api(monkeypatch):
    d = client.get("/api/models").json()
    hikaye = _card(d, "hikaye")
    assert [o["id"] for o in hikaye["options"] if not o.get("bulut")] == ["m/gemma-4b", "m/qwen-30b"]
    d2 = client.put("/api/settings/models", json={"secimler": {"hikaye": "m/qwen-30b"}}).json()
    assert _card(d2, "hikaye")["current"] == "m/qwen-30b"
    assert json.loads(CONFIG.read_text(encoding="utf-8"))["hikaye_modeli"] == "m/qwen-30b"

    monkeypatch.setenv("FF_PROMPT_BASE_URL", "https://ornek.invalid/v1")
    monkeypatch.setenv("FF_PROMPT_API_KEY", "sahte-gizli-anahtar")
    monkeypatch.setenv("FF_PROMPT_MODEL", "ornek/buyuk")
    d3 = client.get("/api/models").json()
    assert "openai_uyumlu" in [o["id"] for o in _card(d3, "hikaye")["options"]]
    assert "sahte-gizli-anahtar" not in json.dumps(d3)
    d4 = client.put("/api/settings/models", json={"secimler": {"hikaye": "openai_uyumlu"}}).json()
    assert _card(d4, "hikaye")["current"] == "openai_uyumlu"
    assert json.loads(CONFIG.read_text(encoding="utf-8"))["hikaye_modeli"] == "openai_uyumlu"

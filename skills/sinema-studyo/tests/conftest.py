"""Ortak test kurulumu: iskelet hatti varsayilan KAPALI (testler gercek Chrome render'i ya da model cagirmasin).
Gercek hazirlik/render deneyen testler `@pytest.mark.iskelet_gercek` ile isaretlenir."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))


def pytest_configure(config):
    config.addinivalue_line("markers", "iskelet_gercek: gercek iskelet render'i / hazir() denetimi (varsayilan kapali fixture'i atlar)")


@pytest.fixture(autouse=True)
def _iskelet_kapali(request, monkeypatch):
    if request.node.get_closest_marker("iskelet_gercek"):
        return
    import _iskelet
    monkeypatch.setattr(_iskelet, "hazir", lambda: (False, "test: iskelet kapali"))


@pytest.fixture
def tam_otomatik(tmp_path, monkeypatch):
    """Pilotu referans durağı olmadan tam otomatik calistirir (referans durağı kendi testinde olculur)."""
    ayar = tmp_path / "tam_otomatik_config.json"
    ayar.write_text('{"referans_duraklat": false}', encoding="utf-8")
    monkeypatch.setenv("SINEMA_CONFIG", str(ayar))


@pytest.fixture(autouse=True)
def _kart_modeli_kapali(monkeypatch):
    """Kart tarifi profili testlerde gercek dil modelini cagirmasin (MLX-Serve gelistirici makinesinde acik olabilir).
    Profili sinayan test `_kart_oner.yerel_llm`i kendi sahtesiyle degistirir."""
    import _kart_oner

    def kapali(*_a, **_k):
        raise OSError("test: dil modeli kapali")
    monkeypatch.setattr(_kart_oner, "yerel_llm", kapali, raising=False)

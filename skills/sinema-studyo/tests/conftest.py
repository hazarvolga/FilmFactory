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

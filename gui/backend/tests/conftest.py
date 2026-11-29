"""Loads the throwaway film root before `gui.backend` is imported (see film_root.py)."""
import pytest

import gui.backend.tests.film_root  # noqa: F401


@pytest.fixture(autouse=True)
def _kart_modeli_kapali(monkeypatch):
    """Kart tarifi profili testlerde gercek dil modelini cagirmasin (MLX-Serve gelistirici makinesinde acik olabilir)."""
    import _kart_oner

    def kapali(*_a, **_k):
        raise OSError("test: dil modeli kapali")
    monkeypatch.setattr(_kart_oner, "yerel_llm", kapali, raising=False)

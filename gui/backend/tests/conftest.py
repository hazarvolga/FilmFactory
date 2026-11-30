"""Loads the throwaway film root before `gui.backend` is imported (see film_root.py)."""
import pytest

import gui.backend.tests.film_root  # noqa: F401


def pytest_configure(config):
    config.addinivalue_line("markers", "gpu_algilama_gercek: gercek GPU_PROCESS_PATTERNS desenlerini sinar (varsayilan izolasyon fixture'ini atlar)")


@pytest.fixture(autouse=True)
def _dis_gpu_sureci_yok(request, monkeypatch):
    """`detect_external_gpu_process` makinedeki gercek sureclere bakar (`pgrep -f sd-cli` komut satirinda bu kelime gecen HER sureci
    yakalar). Testler makinenin o anki durumuna bagli kalip `oto/start` icin sahte 409 vermesin: desenleri hicbir surecte gecmeyecek
    bir desenle degistirir, gercek pgrep yolu aynen calisir."""
    if request.node.get_closest_marker("gpu_algilama_gercek"):
        return
    from gui.backend import guards
    monkeypatch.setattr(guards, "GPU_PROCESS_PATTERNS", (("test", "ff-test-asla-eslesmez-7c1e9"),))


@pytest.fixture(autouse=True)
def _kart_modeli_kapali(monkeypatch):
    """Kart tarifi profili testlerde gercek dil modelini cagirmasin (MLX-Serve gelistirici makinesinde acik olabilir)."""
    import _kart_oner

    def kapali(*_a, **_k):
        raise OSError("test: dil modeli kapali")
    monkeypatch.setattr(_kart_oner, "yerel_llm", kapali, raising=False)

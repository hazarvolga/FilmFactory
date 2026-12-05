"""Faz 1.1 inceleme I3: tek "frozen" sozcugu (frozen pier) hareketsizlik sayiliyordu; bakis/bekleme fiilleri eylem
sayilmiyordu. frozen yalniz ozneye baglaninca hareketsizliktir."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _prompt_denetim as pd  # noqa: E402


def _hatalar(ozne):
    return [h["kural"] for h in pd._hareket_hatalari({"subject_action": ozne})]


@pytest.mark.parametrize("ozne", [
    "A fisherman waits on the frozen pier, gazing at the dark water.",
    "The keeper stands still for a beat, then looks toward the sea.",
    "An old man watches the frozen harbour.",
    "She sits on the frozen steps and waits.",
])
def test_canli_ozne_sert_hata_almaz(ozne):
    assert "hareketsiz_ozne" not in _hatalar(ozne)


@pytest.mark.parametrize("ozne", [
    "The keeper stands frozen on the quay.",
    "The man is frozen in place.",
    "The fisherman remains frozen at the rail.",
    "A woman sits frozen by the window.",
    "The keeper is motionless.",
])
def test_donmus_ozne_sert_hata_alir(ozne):
    assert "hareketsiz_ozne" in _hatalar(ozne)


@pytest.mark.parametrize("metin,beklenen", [
    ("the frozen pier", False),
    ("stands frozen", True),
    ("frozen in place", True),
    ("is frozen", True),
])
def test_frozen_yalniz_ozneye_bagliysa(metin, beklenen):
    assert pd.hareketsiz_mi(metin) is beklenen

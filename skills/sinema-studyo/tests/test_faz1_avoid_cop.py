"""Faz 1.5e (Gece Limani): Avoid listesinde "v, j," gibi 1-2 harfli ya da harfsiz cop maddeler kaliyordu."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _prompt_zengin as pz  # noqa: E402


def test_avoid_kurtar_cop_maddeleri_atar():
    assert pz.avoid_kurtar("no modern boats, v, j, 12, no neon signs, no text, ab") == \
        "no modern boats, no neon signs, no text."


def test_normal_avoid_yolu_cop_maddeleri_atar():
    girdi = {"kacinilacaklar": []}
    metin = pz._avoid("no modern lighthouse automation, no other people, j, v., --, no plastic materials", girdi)
    maddeler = [m.strip(" .") for m in metin.split(",")]
    assert "j" not in maddeler and "v" not in maddeler and "--" not in maddeler
    assert "no plastic materials" in maddeler and "no watermark" in maddeler


def test_avoid_maddesi_cop_mu():
    for cop in ("j", "v.", "ab", "12", "--", " ", "x,"):
        assert pz.cop_madde_mi(cop), cop
    for iyi in ("no text", "no CGI", "no blur", "fog"):
        assert not pz.cop_madde_mi(iyi), iyi

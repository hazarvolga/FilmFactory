"""Anlatim girdi turu tanima (modelsiz)."""
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _girdi_turu  # noqa: E402
from _ornek_anlatim import ORNEK_ANLATIM  # noqa: E402


def test_amat_plan_listesi_17_satir():
    r = _girdi_turu.girdi_turu(ORNEK_ANLATIM)
    assert r["tur"] == "plan_listesi"
    assert r["kanit"]["pik_satir"] == 17
    assert r["kanit"]["kimlikli"] == 17


def test_tam_senaryo_slugline():
    metin = "INT. EV - GECE\nAyse kapiyi acar.\n\nEXT. SOKAK - GUN\nKosar.\n\nIC. OFIS - GUN\nBekler.\n"
    r = _girdi_turu.girdi_turu(metin)
    assert r["tur"] == "tam_senaryo" and r["kanit"]["slugline"] == 3


def test_turkce_slugline_ve_sahne_no():
    metin = "SAHNE 1\nEv.\nİÇ. EV - GÜN\nx\nDIŞ. SOKAK - GECE\ny\n"
    assert _girdi_turu.girdi_turu(metin)["kanit"]["slugline"] == 3


def test_sinopsis_uzun_duz_metin():
    metin = " ".join(["bir gemi yola cikar ve denizde bir sir bulur."] * 20)
    assert _girdi_turu.girdi_turu(metin)["tur"] == "sinopsis"


def test_fikir_kisa_ve_maddeli():
    assert _girdi_turu.girdi_turu("Bir tanitim filmi: urun sahada calisiyor.")["tur"] == "fikir"
    maddeli = "\n".join(f"- madde {i} " + "kelime " * 40 for i in range(4))
    assert _girdi_turu.girdi_turu(maddeli)["tur"] == "fikir"


def test_iki_pik_satiri_plan_listesi_degil():
    metin = "1. sc01_sh01 · A: aciklama\n2. sc01_sh02 · B: aciklama\n"
    assert _girdi_turu.girdi_turu(metin)["tur"] == "fikir"


def test_bos_metin():
    assert _girdi_turu.girdi_turu("")["tur"] == "fikir"

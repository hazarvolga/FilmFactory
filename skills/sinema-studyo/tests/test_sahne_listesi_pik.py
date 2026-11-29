"""Anlatimda numarali pik satirlari (`N. scXX_shYY · Baslik: aciklama`) varsa sahne listesi BIREBIR bunlardan kurulur; model yalniz
satir yoksa liste yazar (amat-v2, 29.11.2026: 17 maddelik anlatimdan 15 sahne ve uydurma basliklar cikti)."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _senaryo  # noqa: E402

ANLATIM = """AMAT, spoiler-free 17 hikaye pik noktasi

Perde 1

1. sc01_sh01 · 1670 Galata ve Haliç Dolunayı: Gümüş dolunay altında Galata Kulesi.
2. sc01_sh02 · Deli Marangoz'un Gece Yürüyüşü: Islak sokaklarda yalınayak yürüyüş.

Perde 3

3. sc03_sh01b (Yeni Pik) · Tavlon Top Güvertesi: Top başında kor gibi parlayan fitiller.
"""


def _model_cagrilmaz(*a, **k):
    raise AssertionError("model cagrilmamali: anlatimda pik satirlari var")


def test_pik_satirlari_varsa_sahne_listesi_birebir_onlardan_kurulur():
    liste, model = _senaryo.sahne_listesi_uret("sinopsis", ANLATIM, "", gonder=_model_cagrilmaz)
    assert [x["baslik"] for x in liste] == ["1670 Galata ve Haliç Dolunayı", "Deli Marangoz'un Gece Yürüyüşü", "Tavlon Top Güvertesi"]
    assert liste[0]["ozet"].startswith("Gümüş dolunay")
    assert model == "anlatim"


def test_pik_satiri_yoksa_model_yazar():
    cagrildi = []

    def gonder(govde):
        cagrildi.append(1)
        import json
        return {"choices": [{"message": {"content": json.dumps({"sahneler": [{"baslik": "A", "ozet": "a"}]})}}]}

    liste, model = _senaryo.sahne_listesi_uret("sinopsis", "Bir cumlelik hikaye.", "", gonder=gonder)
    assert cagrildi and [x["baslik"] for x in liste] == ["A"] and model != "anlatim"


@pytest.mark.parametrize("anlatim", ["", "tek satir\n1. sc01_sh01 · Baslik: aciklama\n"])
def test_tek_pik_satiri_ya_da_bos_anlatim_modele_birakilir(anlatim):
    import json
    gonder = lambda g: {"choices": [{"message": {"content": json.dumps({"sahneler": [{"baslik": "X", "ozet": "x"}]})}}]}  # noqa: E731
    liste, model = _senaryo.sahne_listesi_uret("sinopsis", anlatim, "", gonder=gonder)
    assert model != "anlatim" and liste[0]["baslik"] == "X"

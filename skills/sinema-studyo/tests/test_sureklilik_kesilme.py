"""F25: oner() plan sayisina gore butce ayirir, kesilen (finish_reason=length) yaniti kurtarir ya da durustce bildirir."""
import json
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _sureklilik as su  # noqa: E402

HAM = {
    "characters": [{"id": "Deli Marangoz", "tarif": "gaunt man in a tattered black cloak", "tr": "x", "tur": "insan"}],
    "locations": [{"id": "Galata", "tarif": "wet stone streets of Galata at night", "tr": "x"}],
    "objects": [], "time_of_day": [{"id": "gece", "tarif": "deep night with fog", "tr": "x"}],
    "capture_lock": "35mm lens, handheld", "grade_lock": "neutral colour", "kacinilacaklar": "", "kacinilacaklar_en": "",
    "donem": "", "gorsel_kurallar": {"bakis_yonu": "side profile", "anatomi": "upright", "fizik": "grounded"},
    "kurallar_tr": {k: "x" for k in su.KURALLAR_TR_ALANLARI},
    "plan_baglari": [{"shot": f"sc01_sh0{i}", "location": "galata", "time": "gece", "characters": ["deli_marangoz"]} for i in range(1, 4)],
}
SHOTS = [{"id": f"sc01_sh0{i}"} for i in range(1, 4)]


def _yanit(metin, bitis="stop"):
    return {"choices": [{"message": {"content": metin}, "finish_reason": bitis}]}


def _kes(ham, anahtar="plan_baglari"):
    tam = json.dumps(ham, ensure_ascii=False)
    return tam[: tam.index(f'"{anahtar}"') + len(anahtar) + 30]


def test_butce_plan_sayisiyla_buyur_ve_ustten_sinirli():
    assert su.cikti_butcesi(3) >= 2400
    assert su.cikti_butcesi(17) > su.cikti_butcesi(6) > 0
    assert su.cikti_butcesi(10_000) <= su.MAX_CIKTI_TOKEN


def test_oner_istege_plan_sayisina_gore_max_tokens_koyar():
    govdeler = []

    def g(govde):
        govdeler.append(govde)
        return _yanit(json.dumps(HAM))
    su.oner("Amac: film", [{"id": f"p{i}"} for i in range(17)], gonder=g)
    assert govdeler[0]["max_tokens"] == su.cikti_butcesi(17)


def test_kesik_yanit_kimlikler_tamsa_planbaglari_atilarak_kurtarilir():
    sonuc = su.oner("Amac: film", SHOTS, gonder=lambda _g: _yanit(_kes(HAM), "length"))
    assert "deli_marangoz" in sonuc["oneri"]["characters"]
    assert sonuc["oneri"]["plan_baglari"] == []
    assert any("kesildi" in u for u in sonuc["uyarilar"])


def test_kesik_yanit_kimlikler_eksikse_butceyi_artirip_yeniden_dener():
    cagrilar = []

    def g(govde):
        cagrilar.append(govde["max_tokens"])
        return _yanit('{"characters": [{"id": "Del', "length") if len(cagrilar) == 1 else _yanit(json.dumps(HAM))
    sonuc = su.oner("Amac: film", SHOTS, gonder=g)
    assert len(cagrilar) == 2 and cagrilar[1] > cagrilar[0]
    assert "deli_marangoz" in sonuc["oneri"]["characters"]


def test_surekli_kesilirse_durust_mesajla_502():
    with pytest.raises(su.OneriHatasi) as hata:
        su.oner("Amac: film", SHOTS, gonder=lambda _g: _yanit('{"characters": [{"id": "Del', "length"))
    assert hata.value.kod == 502
    assert "kesildi" in hata.value.mesaj and "tekrar deneyin" not in hata.value.mesaj

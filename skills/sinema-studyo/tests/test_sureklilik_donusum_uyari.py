"""Dönüşüm uyarısı: Türkçe, öneri niteliğinde ve nereden düzeltileceğini söyler."""
import json

import _sureklilik as su


def _gonder(ham):
    return lambda _g: {"choices": [{"message": {"content": json.dumps(ham)}}]}


def test_donusum_uyarisi_oneridir_ve_karakter_ekle_yolunu_gosterir():
    ham = {
        "characters": [{"id": "adam", "tarif": "tired middle-aged man in grey coat", "tur": "insan"}],
        "locations": [], "objects": [], "time_of_day": [],
        "capture_lock": "35mm", "grade_lock": "neutral", "plan_baglari": [],
    }
    r = su.oner("# Brief\n- Amac: kisa film", [], gonder=_gonder(ham),
                anlatim="Adam geceleyin bir kurda donusur.")
    uyari = [u for u in r["uyarilar"] if u.startswith("Dönüşüm:")]
    assert uyari == [
        "Dönüşüm: hikâyede bir dönüşüm geçiyor ama 2'den az karakter kayıtlı. "
        "Dönüşüm sonrası biçimi ayrı bir karakter olarak ekleyin "
        "(Kadro ve mekânlar > Karakter ekle). Zorunlu değil, öneridir."
    ]

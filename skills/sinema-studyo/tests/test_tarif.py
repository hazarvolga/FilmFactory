"""sinema-studyo tarif defteri testleri (_tarif.py)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _niyet  # noqa: E402
import _tarif  # noqa: E402
from yardimci import _film26, _kart, _kartla, _shot  # noqa: E402


def test_her_plan_turunun_tarifi_var():
    assert all(_tarif.tarif(t)["tuzaklar"] is not None for t in _niyet.PLAN_TURLERI)


def test_duragan_plana_soru_sorulmaz():
    assert _tarif.eksik_soru(_kart(plan_turu="duragan", asil_an="", ses_olayi="")) == ""


def test_darbe_planinda_ses_eksikse_tek_soru_gelir():
    assert "ses" in _tarif.eksik_soru(_kart(plan_turu="darbe", ses_olayi="")).lower()


def test_darbe_karti_iki_kare_kalibini_ingilizce_doldurur():
    kart = _kart(plan_turu="darbe", en={"ozne": "the hammer", "hedef": "the iron nail",
                                        "baslangic": "heavy iron hammer poised above the nail head",
                                        "bitis": "iron hammer head striking flat against the driven nail"})
    p = _tarif.plana_uygula({"id": "a"}, kart)
    assert "heavy iron hammer poised above the nail head" in p["start_state"]
    assert "iron hammer head striking flat against the driven nail" in p["end_prompt"]


def test_yonetmenin_elle_yazdigi_action_ezilmez():
    p = _tarif.plana_uygula({"id": "a", "action": "hand written"}, _kart(plan_turu="takip"))
    assert p["action"] == "hand written"
    assert "action" not in p["niyet_urettigi"]


def test_tarifin_urettigi_alan_yeniden_uygulamada_guncellenir():
    p1 = _tarif.plana_uygula({"id": "a"}, _kart(plan_turu="takip", en={"eylem": "walks"}))
    p2 = _tarif.plana_uygula(p1, _kart(plan_turu="takip", en={"eylem": "runs"}))
    assert "runs" in p2["action"] and "walks" not in p2["action"]


def test_kesilemez_penceresi_an_cevresinde():
    kart = _kart(plan_turu="zirve", kesilemez=True, an={"sn": 2.0})
    assert _tarif.kesilemez_penceresi(kart) == (1.25, 2.75)


def test_ani_isaretlenmemis_kartin_penceresi_yok():
    assert _tarif.kesilemez_penceresi(_kart(plan_turu="zirve", kesilemez=True)) is None


def test_uretilen_istem_grain_ya_da_negatif_icermez():
    for t in _niyet.PLAN_TURLERI:
        metin = json.dumps(_tarif.tarif(t)).lower()
        assert "grain" not in metin and "no music" not in metin


def test_plana_uygula_girdiyi_degistirmez():
    shot = {"id": "a"}
    p = _tarif.plana_uygula(shot, _kart(plan_turu="takip"))
    assert shot == {"id": "a"} and p is not shot
    assert "action" in p["niyet_urettigi"]


def test_eksik_en_anahtari_hata_vermez():
    p = _tarif.plana_uygula({"id": "a"}, _kart(plan_turu="darbe", en={}))
    assert "KeyError" not in json.dumps(p) and "{" not in p.get("start_state", "")


def test_pinlenen_tarif_degerleri():
    assert _tarif.tarif("darbe")["iki_kare"] is True
    assert _tarif.tarif("darbe")["zorunlu"] == ["asil_an", "ses_olayi"]
    assert _tarif.tarif("acilis")["zorunlu"] == ["baslangic", "bitis"]
    assert (_tarif.tarif("zirve")["pencere_sn"], _tarif.tarif("zirve")["jcut_kare"]) == (0.75, 6)
    assert _tarif.tarif("kalabalik")["iki_kare"] is False


def test_kamera_hareketleri_ilk_dokuz_grup_korunur():
    eski = (("dolly", "push"), ("truck", "track"), ("pan",), ("tilt",), ("orbit", "arc"),
            ("cran",), ("rack focus",), ("handheld",), ("zoom",))
    assert all(yeni[:len(e)] == e for e, yeni in zip(eski, _tarif.KAMERA_HAREKETLERI))   # 2.8: katalogdan gelir


def test_kartla_karti_ve_plan_alanlarini_yazar(tmp_path):
    film = _film26(tmp_path, ["a"])
    alanlar = {"plan_turu": "takip", "en": {"ozne": "the man", "eylem": "walks"},
               "an": {"sn": 1.5}, "ses_kaynagi": "model"}
    _kartla(film, "a", alanlar)
    shot = _shot(film, "a")
    assert shot["niyet"]["soz"] == "yönetmenin sözü"
    assert shot["niyet"]["an"] == {"sn": 1.5} and shot["niyet"]["ses_kaynagi"] == "model"
    assert "walks" in shot["action"] and "action" in shot["niyet_urettigi"]


# ---- son gozden gecirme duzeltmeleri ----
def test_bilinmeyen_tur_soru_olur_cikis_olmaz():
    kart = _kart(plan_turu="uydurma")
    assert "taninmiyor" in _tarif.eksik_soru(kart) and "darbe" in _tarif.eksik_soru(kart)
    assert _tarif.kesilemez_penceresi({**kart, "an": {"sn": 1.0}}) is None


def test_darbe_hedefsizken_askida_sozcuk_kalmaz():
    kart = _kart(plan_turu="darbe", en={"ozne": "the hammer", "eylem": "strikes down", "hedef": "",
                                        "baslangic": "hammer poised above timber", "bitis": ""})
    p = _tarif.plana_uygula({"id": "a"}, kart)
    assert "onto" not in p["action"] and "not yet touching" not in p["start_state"]
    assert "end_prompt" not in p           # bitis bossa bitis karesi uretilmez


def test_yaklasma_hedefsizken_toward_kalmaz():
    kart = _kart(plan_turu="yaklasma", en={"ozne": "the man", "eylem": "waits", "hedef": ""})
    assert "toward" not in _tarif.plana_uygula({"id": "a"}, kart)["action"]


def test_hedef_doluysa_secmeli_parca_kalir():
    kart = _kart(plan_turu="darbe", en={"ozne": "the hammer", "eylem": "strikes", "hedef": "the nail",
                                        "baslangic": "hammer held high above the timber"})
    p = _tarif.plana_uygula({"id": "a"}, kart)
    assert "strikes onto the nail" in p["action"] and "[" not in p["action"]
    assert "hammer held high above the timber" in p["start_state"]


def test_tur_duzeltmesinde_eski_tarifin_alanlari_silinir():
    darbe = _kart(plan_turu="darbe", en={"ozne": "the hammer", "eylem": "strikes", "hedef": "the nail",
                                         "baslangic": "hammer held high", "bitis": "hammer resting on nail"})
    p = _tarif.plana_uygula({"id": "a"}, darbe)
    takip = _kart(plan_turu="takip", en={"ozne": "the man", "eylem": "walks", "hedef": "", "baslangic": ""})
    p2 = _tarif.plana_uygula(p, takip)
    assert "start_state" not in p2 and "end_prompt" not in p2
    assert set(p2["niyet_urettigi"]) == {"action"} and "tracks alongside" in p2["action"]


def test_hedef_silinince_bitis_istemi_kalkar_yonetmen_alani_kalir():
    tam = _kart(plan_turu="darbe", en={"ozne": "the hammer", "eylem": "strikes", "hedef": "the nail",
                                       "baslangic": "hammer held high", "bitis": "hammer resting on nail"})
    p = {**_tarif.plana_uygula({"id": "a"}, tam), "light": "candle"}
    p2 = _tarif.plana_uygula(p, _kart(plan_turu="darbe", en={"ozne": "the hammer", "eylem": "strikes", "hedef": "", "bitis": ""}))
    assert "end_prompt" not in p2 and "end_prompt" not in p2["niyet_urettigi"] and p2["light"] == "candle"


def test_yonetmenin_elle_yazdigi_end_prompt_silinmez():
    elle = {"id": "a", "end_prompt": "hand written end"}
    p = _tarif.plana_uygula(elle, _kart(plan_turu="takip", en={"ozne": "the man", "eylem": "walks"}))
    assert p["end_prompt"] == "hand written end"

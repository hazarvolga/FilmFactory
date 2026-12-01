"""Efekt yerlesimi: surekli kamera hareketinde (rampa, kenarda tepe) efektler kesmenin yanina kumelenmez; belirgin tepeye oturur."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import oto  # noqa: E402
from _ses_zaman import belirgin_tepe, hareket_tepesi  # noqa: E402

FPS = 12


def _egri(sure_sn, tepe_sn=None, tepe=10.0, taban=1.0):
    n = int(sure_sn * FPS)
    e = [taban] * n
    if tepe_sn is not None:
        e[int(tepe_sn * FPS)] = tepe
    return e


def test_rampa_sonda_en_yuksek_oldugu_icin_belirgin_tepe_sayilmaz():
    rampa = [0.6 + i * 0.02 for i in range(60)]                 # 5 sn, duzgun hizlanan kamera
    assert hareket_tepesi(rampa, FPS, 0.0, 5.0) is not None      # eski olcut: tepe = son an
    assert belirgin_tepe(rampa, FPS, 0.0, 5.0) is None


def test_baslangicta_en_yuksek_azalan_hiz_belirgin_tepe_sayilmaz():
    azalan = [3.0 - i * 0.02 for i in range(60)]
    assert belirgin_tepe(azalan, FPS, 0.0, 5.0) is None


def test_ortada_ayrik_darbe_belirgin_tepedir():
    assert abs(belirgin_tepe(_egri(5.0, tepe_sn=2.5), FPS, 0.0, 5.0) - 2.5) < 1 / FPS


def test_kenara_yakin_darbe_belirgin_tepe_sayilmaz():
    assert belirgin_tepe(_egri(5.0, tepe_sn=0.2), FPS, 0.0, 5.0) is None
    assert belirgin_tepe(_egri(5.0, tepe_sn=4.8), FPS, 0.0, 5.0) is None


def test_ortalamaya_yakin_zayif_tepe_belirgin_degil():
    assert belirgin_tepe(_egri(5.0, tepe_sn=2.5, tepe=1.5), FPS, 0.0, 5.0) is None


def test_kisa_pencerede_eski_davranis_korunur():
    egri = [0.0, 0.0, 5.0, 0.0, 0.0, 0.0, 0.0, 7.0 / 1, 0.0, 0.0, 0.0, 0.0]
    assert belirgin_tepe(egri, FPS, 0.0, 1.0) == hareket_tepesi(egri, FPS, 0.0, 1.0)


def test_oto_klip_tepesi_surekli_hareketli_klipte_tepe_vermez_efektler_oransal_kalir(tmp_path):
    rampa = [0.6 + i * 0.02 for i in range(60)]
    hareket = {"04_cekim/takes/a.mp4": {"egri": rampa, "analiz_fps": FPS}}
    klip = {"shot": "s1", "take": "04_cekim/takes/a.mp4", "giris": 0, "cikis": 120}
    sure, tepe = oto._klip_sure_ve_tepe(tmp_path, klip, hareket, 24)
    assert sure == 5.0 and tepe is None


def test_iki_planli_surekli_hareket_efektleri_kendi_planinda_oransal_yerlesir(tmp_path):
    from _ses_zaman import ses_yeniden_yerlestir
    ses = [{"rol": "effects", "at": 0.3, "sure": 2.0}, {"rol": "effects", "at": 5.3, "sure": 2.0}]
    sonuc = ses_yeniden_yerlestir(ses, [5.0, 5.0], [5.0, 5.0], tepeler=[None, None])
    assert [x["at"] for x in sonuc] == [0.3, 5.3]

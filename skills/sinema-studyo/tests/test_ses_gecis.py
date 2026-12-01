"""Gecise duyarli ses yerlesimi: dissolve ust uste binmesi sonraki plan seslerini onceye cekmeli (yoksa goruntuden gec kalir);
kesmeden sonra gelen ilk efekt kesmeye KOPRU_SN kadar onden baslar (J-cut), muzik/ortam/elle ses dokunulmaz."""
import _ses_gecis as sg


def _efekt(at, sure=3.0, **ek):
    return {"dosya": "e.wav", "at": at, "sure": sure, "rol": "effects", "gain_db": -6, "kaynak": "otomatik", "fade_in": 0.25, "fade_out": 0.25, **ek}


KLIP = [{"shot": "a"}, {"shot": "b", "gecis": "dissolve", "gecis_sn": 0.25}]


def test_klip_zaman_cizelgesi_dissolve_ortusmesini_hesaplar():
    bas, g = sg.klip_baslari([5.0, 5.0], KLIP, 24)
    assert bas == [0.0, 4.75] and g == [0.0, 0.25]
    bas, g = sg.klip_baslari([5.0, 5.0], [{"shot": "a"}, {"shot": "b"}], 24)
    assert bas == [0.0, 5.0] and g == [0.0, 0.0]


def test_dissolve_sonrasi_efektler_ortusme_kadar_one_cekilir_oncekiler_degismez():
    ses = [_efekt(0.3), _efekt(5.3, kopru=False)]
    yeni = sg.hizala(ses, KLIP, [5.0, 5.0], 24, kopru_sn=0.0)
    assert yeni[0]["at"] == 0.3 and yeni[1]["at"] == 5.05


def test_kesmeden_sonra_ilk_efekt_koprusu_one_baslar_ve_yumusak_girer():
    klip = [{"shot": "a"}, {"shot": "b"}]
    yeni = sg.hizala([_efekt(0.3), _efekt(5.3)], klip, [5.0, 5.0], 24)
    e = yeni[1]
    assert e["at"] == round(5.3 - sg.KOPRU_SN, 3) and e["sure"] == round(3.0 + sg.KOPRU_SN, 3)
    assert e["fade_in"] >= 0.3 and e["kopru"] is True
    assert "kopru" not in yeni[0]


def test_kopru_yalniz_kesme_yakinindaki_ilk_efekte_uygulanir():
    klip = [{"shot": "a"}, {"shot": "b"}]
    ses = [_efekt(6.8), _efekt(5.6)]                      # sirasiz: kesmeye (5.0) en yakin ilk efekt 5.6; 6.8 cok sonra
    yeni = sg.hizala(ses, klip, [5.0, 5.0], 24)
    assert yeni[1].get("kopru") is True and yeni[0].get("kopru") is None
    assert sg.hizala([_efekt(8.0)], klip, [5.0, 5.0], 24)[0].get("kopru") is None      # kesmeden 3 sn sonra: kopru yok


def test_muzik_ortam_ve_elle_eklenen_ses_dokunulmaz_ve_girdi_degismez():
    muzik = {"dosya": "m.wav", "at": 0.0, "rol": "music", "gain_db": 0}
    ortam = {"dosya": "a.wav", "at": 0.0, "sure": 10.0, "rol": "ambience", "kaynak": "otomatik"}
    elle = {"dosya": "x.wav", "at": 5.3, "rol": "effects"}                      # kaynak yok: yonetmenin elle yerlestirmesi
    ses = [muzik, ortam, elle, _efekt(5.3)]
    yeni = sg.hizala(ses, KLIP, [5.0, 5.0], 24)
    assert yeni[:3] == [muzik, ortam, elle]
    assert ses[3]["at"] == 5.3                                                    # girdi degismedi


def test_ilk_efekt_sifirin_altina_inmez_ve_tek_klipte_degisiklik_yok():
    klip = [{"shot": "a"}, {"shot": "b"}]
    yeni = sg.hizala([_efekt(5.05)], klip, [5.0, 5.0], 24)
    assert yeni[0]["at"] >= 0.0
    tek = sg.hizala([_efekt(0.3)], [{"shot": "a"}], [5.0], 24)
    assert tek == [_efekt(0.3)]


def test_sessizlik_bitisi_ffmpeg_ciktisindan_okunur():
    cikti = "[silencedetect @ 0x1] silence_start: 0\n[silencedetect @ 0x1] silence_end: 0.7521 | silence_duration: 0.7521\n"
    assert sg.sessizlik_bitisi(cikti) == 0.7521
    assert sg.sessizlik_bitisi("[silencedetect @ 0x1] silence_start: 3.2\n[silencedetect] silence_end: 4.0 | d") is None   # basta degil
    assert sg.sessizlik_bitisi("") is None
    assert sg.bas_kirpma_sn(0.7521) == 0.7 and sg.bas_kirpma_sn(0.1) is None and sg.bas_kirpma_sn(4.0) is None

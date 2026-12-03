"""sinema-studyo 2.4.0 kapi testleri (GPU, model ve ag gerektirmez). Calistirma: pytest

Kapsam: onay kaydi (storyboard, tema, keyframe), bayat onay, RED take secimi, Rec.709 denetimi,
teslim kapisi, MLX bellek esigi, brief zorunlu alanlari, kapi uygulama (engelle / uyar / atla),
11 asamali durum ve yeni filmde hat surumu.
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))

import _kapi  # noqa: E402
import _niyet  # noqa: E402
import _ortak  # noqa: E402
import durum  # noqa: E402
import onay  # noqa: E402
from yardimci import DARBE, DURAGAN  # noqa: E402
from yardimci import _film as _film_y  # noqa: E402
from yardimci import _film26, _kartla  # noqa: E402

TEMA = {"motif": "D4:1 F4:0.5", "akorlar": "Dm | Bb"}
DOLU_BRIEF = ("# Brief\n\n- Amaç (bu film ne işe yarayacak): fragman\n- Süre hedefi: 60 sn\n"
              "- Platform ve en-boy oranı: YouTube 16:9\n- **Gösterim bölgesi (ülkeler, ISO kodu):** TR\n"
              "- Ton / duygu: karanlık\n- GPU bütçesi (en fazla kaç saat üretim): 4\n")


@pytest.fixture(autouse=True)
def bos_ayar(tmp_path, monkeypatch):
    monkeypatch.setenv("SINEMA_CONFIG", str(tmp_path / "yok.json"))


def _film(tmp_path, surum="2.4.0"):
    film = tmp_path / "film"
    (film / "03_previz" / "keyframes").mkdir(parents=True)
    (film / "00_brief").mkdir()
    (film / "08_teslim").mkdir()
    if surum:
        _ortak.json_yaz(film / "onaylar.json", {"hat_surumu": surum, "onaylar": {}, "atlamalar": []})
    return film


def _tahta(film, icerik=b"tahta-1"):
    (film / "03_previz" / "storyboard_p1.png").write_bytes(icerik)


def _shotlist(film, *kareler):
    shots = []
    for i, ad in enumerate(kareler, 1):
        (film / "03_previz" / "keyframes" / ad).write_bytes(ad.encode())
        shots.append({"id": f"sc01_sh0{i}", "keyframe": f"03_previz/keyframes/{ad}"})
    _ortak.json_yaz(film / "03_previz" / "shotlist.json", {"shots": shots})
    return shots


def _skor(film, tema=None):
    _ortak.json_yaz(film / "06_ses" / "score_plan.json", {"temalar": {"A": tema or TEMA}})


# ---------------------------------------------------------------- hat surumu
def test_onaylar_dosyasi_olmayan_film_eski_hat_sayilir(tmp_path):
    assert _kapi.zorunlu_mu(_film(tmp_path, surum=None)) is False


def test_hat_surumu_2_4_kapilari_zorunlu_kilar(tmp_path):
    assert _kapi.zorunlu_mu(_film(tmp_path)) is True


# ---------------------------------------------------------------- A4 keyframe goz kapisi
def test_denetimsiz_keyframe_raporlanir(tmp_path):
    film = _film(tmp_path)
    _shotlist(film, "a.png")
    assert "sc01_sh01" in _kapi.keyframe_sorunu(film)


def test_uc_maddesi_ok_keyframe_gecer(tmp_path):
    film = _film(tmp_path)
    _shotlist(film, "a.png")
    assert onay.ver_keyframe(film, "sc01_sh01", "ok", "ok", "ok") == ""
    assert _kapi.keyframe_sorunu(film) == ""


def test_kusurlu_madde_keyframe_onayini_reddeder(tmp_path):
    film = _film(tmp_path)
    _shotlist(film, "a.png")
    assert "anatomi" in onay.ver_keyframe(film, "sc01_sh01", "ok", "kusur", "ok")
    assert _kapi.keyframe_sorunu(film)


def test_keyframe_degisince_denetim_bayatlar(tmp_path):
    film = _film(tmp_path)
    _shotlist(film, "a.png")
    onay.ver_keyframe(film, "sc01_sh01", "ok", "ok", "ok")
    (film / "03_previz" / "keyframes" / "a.png").write_bytes(b"yeni kare")
    assert "bayat" in _kapi.keyframe_sorunu(film)


# ---------------------------------------------------------------- A1 storyboard onayi
def test_tahta_yoksa_storyboard_kapisi_kapali(tmp_path):
    assert "tahta" in _kapi.storyboard_sorunu(_film(tmp_path))


def test_onaysiz_tahta_reddedilir(tmp_path):
    film = _film(tmp_path)
    _tahta(film)
    assert "onay" in _kapi.storyboard_sorunu(film)


def test_onayli_tahta_gecer(tmp_path):
    film = _film(tmp_path)
    _tahta(film)
    _shotlist(film)
    assert onay.ver_storyboard(film, "evet budur") == ""
    assert _kapi.storyboard_sorunu(film) == ""


def test_tahta_yeniden_uretilince_onay_bayatlar(tmp_path):
    film = _film(tmp_path)
    _tahta(film)
    _shotlist(film)
    onay.ver_storyboard(film, "evet")
    _tahta(film, b"tahta-2")
    assert "bayat" in _kapi.storyboard_sorunu(film)


def test_denetimsiz_keyframe_storyboard_onayini_engellemez_uyarir(tmp_path, capsys):
    film = _film(tmp_path)
    _tahta(film)
    _shotlist(film, "a.png")
    assert onay.ver_storyboard(film, "evet") == ""
    err = capsys.readouterr().err
    assert "sc01_sh01" in err and "engel degil" in err
    assert _kapi.storyboard_sorunu(film) == ""


def test_kontrol_gerekli_kare_storyboard_onayini_reddeder(tmp_path):
    film = _film(tmp_path)
    _tahta(film)
    _shotlist(film, "a.png")
    yol = film / "03_previz" / "shotlist.json"
    veri = _ortak.json_oku(yol)
    veri["shots"][0]["keyframe_kontrol"] = "gerekli"
    _ortak.json_yaz(yol, veri)
    assert "kontrol gerekli" in onay.ver_storyboard(film, "evet") and "sc01_sh01" in onay.ver_storyboard(film, "evet")
    assert _kapi.storyboard_sorunu(film)


def test_yonetmen_sozu_olmadan_storyboard_onayi_verilmez(tmp_path):
    film = _film(tmp_path)
    _tahta(film)
    _shotlist(film)
    assert onay.ver_storyboard(film, "  ")


# ---------------------------------------------------------------- A3 tema onayi
def test_onaysiz_tema_reddedilir(tmp_path):
    film = _film(tmp_path)
    _skor(film)
    assert "onay" in _kapi.tema_sorunu(film, "A")


def test_onayli_tema_gecer(tmp_path):
    film = _film(tmp_path)
    _skor(film)
    assert onay.ver_tema(film, "A", "tema tamam") == ""
    assert _kapi.tema_sorunu(film, "A") == ""


def test_motif_degisince_tema_onayi_bayatlar(tmp_path):
    film = _film(tmp_path)
    _skor(film)
    onay.ver_tema(film, "A", "tamam")
    _skor(film, dict(TEMA, motif="E4:2"))
    assert "bayat" in _kapi.tema_sorunu(film, "A")


def test_olmayan_tema_onaylanamaz(tmp_path):
    film = _film(tmp_path)
    _skor(film)
    assert onay.ver_tema(film, "Z", "tamam")


# ---------------------------------------------------------------- A2 RED take secimi
def _satir(kapi, karar, not_=""):
    return {"shot": "sc01_sh01", "take": "t1", "katman": "taslak", "kapi": kapi, "karar": karar, "not": not_}


def test_gerekcesiz_red_secimi_raporlanir():
    assert "sc01_sh01" in _kapi.red_secim_sorunu([_satir("RED", "SECILDI")])


def test_pafta_gerekcesi_yazili_red_secimi_gecer():
    assert _kapi.red_secim_sorunu([_satir("RED", "SECILDI", "pafta temiz, gurultu grenden")]) == ""


def test_gecti_take_secimi_gecer():
    assert _kapi.red_secim_sorunu([_satir("GECTI", "SECILDI")]) == ""


def test_red_denetimi_yalniz_istenen_planlara_bakar():
    assert _kapi.red_secim_sorunu([_satir("RED", "SECILDI")], shotlar={"sc09_sh09"}) == ""


# ---------------------------------------------------------------- A5 Rec.709
REC709 = {"pix_fmt": "yuv420p10le", "color_range": "tv", "color_space": "bt709",
          "color_transfer": "bt709", "color_primaries": "bt709"}


def test_dogru_etiketli_master_gecer():
    assert _kapi.rec709_sorunu(REC709, master=True) == ""


def test_tam_aralik_bt470bg_master_reddedilir():
    v = {"pix_fmt": "yuv420p10le", "color_range": "pc", "color_space": "bt470bg"}
    sorun = _kapi.rec709_sorunu(v, master=True)
    assert "color_range" in sorun and "color_space" in sorun and "color_transfer" in sorun


def test_sekiz_bit_dosya_master_olamaz():
    assert "10-bit" in _kapi.rec709_sorunu(dict(REC709, pix_fmt="yuv420p"), master=True)


def test_sekiz_bit_onizleme_dogru_etiketle_gecer():
    assert _kapi.rec709_sorunu(dict(REC709, pix_fmt="yuv420p")) == ""


# ---------------------------------------------------------------- A6 teslim
def _teslim_hazir(film):
    _ortak.json_yaz(film / "08_teslim" / "rights.json", {"music": []})
    time.sleep(0.02)
    (film / "08_teslim" / "LICENSE_REPORT.md").write_text("rapor", encoding="utf-8")


def test_lisans_raporu_olmadan_teslim_kapali(tmp_path):
    film = _film(tmp_path)
    assert any("lisans" in s for s in _kapi.teslim_sorunlari(film))


def test_guncel_rapor_ve_kapali_notlarla_teslim_acik(tmp_path):
    film = _film(tmp_path)
    _teslim_hazir(film)
    assert _kapi.teslim_sorunlari(film) == []


def test_rights_rapordan_yeniyse_teslim_kapali(tmp_path):
    film = _film(tmp_path)
    _teslim_hazir(film)
    yeni = time.time() + 60
    os.utime(film / "08_teslim" / "rights.json", (yeni, yeni))
    assert any("eski" in s for s in _kapi.teslim_sorunlari(film))


def test_prores_mov_teslim_rec709_kapisina_girer(tmp_path, monkeypatch):
    film = _film(tmp_path)
    _teslim_hazir(film)
    (film / "08_teslim" / "masters").mkdir(parents=True, exist_ok=True)
    (film / "08_teslim" / "masters" / "x_4k_ai_prores_LOOK0.mov").write_bytes(b"x")
    goren = []
    monkeypatch.setattr(_kapi, "video_akisi", lambda m: goren.append(m.name) or dict(REC709, color_range="pc"))
    sorunlar = _kapi.teslim_sorunlari(film)
    assert goren == ["x_4k_ai_prores_LOOK0.mov"]
    assert any("x_4k_ai_prores_LOOK0.mov Rec.709 degil" in s for s in sorunlar)


def test_acik_inceleme_notu_teslimi_kapatir(tmp_path):
    film = _film(tmp_path)
    _teslim_hazir(film)
    _ortak.json_yaz(film / "05_kurgu" / "inceleme.json", {"notlar": [{"id": 1, "durum": "acik"}]})
    assert any("inceleme" in s for s in _kapi.teslim_sorunlari(film))


# ---------------------------------------------------------------- A7 bellek
def test_esik_ustu_mlx_bellegi_cekimi_durdurur():
    assert "MLX-Serve" in _kapi.mlx_bellek_sorunu(18.4, 6)


def test_esik_alti_mlx_bellegi_gecer():
    assert _kapi.mlx_bellek_sorunu(1.2, 6) == ""


# ---------------------------------------------------------------- brief zorunlu alanlari
def test_yeni_hatta_gpu_butcesi_bos_brief_reddedilir(tmp_path):
    film = _film(tmp_path)
    (film / "00_brief" / "brief.md").write_text(DOLU_BRIEF.replace("üretim): 4", "üretim):"), encoding="utf-8")
    assert "GPU" in _kapi.brief_sorunu(film)


def test_yeni_hatta_zorunlu_alanlari_dolu_brief_gecer(tmp_path):
    film = _film(tmp_path)
    (film / "00_brief" / "brief.md").write_text(DOLU_BRIEF, encoding="utf-8")
    assert _kapi.brief_sorunu(film) == ""


def test_eski_hat_filminde_bes_satir_kurali_surer(tmp_path):
    film = _film(tmp_path, surum=None)
    (film / "00_brief" / "brief.md").write_text("- A: 1\n- B: 2\n- C: 3\n- D: 4\n- E: 5\n", encoding="utf-8")
    assert _kapi.brief_sorunu(film) == ""


# ---------------------------------------------------------------- kapi uygulama
def test_yeni_hatta_sorun_cikis_3_ile_durdurur(tmp_path):
    with pytest.raises(SystemExit) as e:
        _kapi.uygula(_film(tmp_path), "TESLIM", "onay yok")
    assert e.value.code == 3


def test_eski_hat_filminde_sorun_yalniz_uyarir(tmp_path, capsys):
    _kapi.uygula(_film(tmp_path, surum=None), "TESLIM", "onay yok")
    assert "engellenmedi" in capsys.readouterr().err


def test_dry_run_engellemez(tmp_path):
    _kapi.uygula(_film(tmp_path), "TESLIM", "onay yok", dry_run=True)


def test_sorun_yoksa_sessiz_gecer(tmp_path, capsys):
    _kapi.uygula(_film(tmp_path), "STORYBOARD", "")
    assert capsys.readouterr().err == ""


def test_gerekceli_atlama_gecer_ve_kayda_yazilir(tmp_path):
    film = _film(tmp_path)
    _kapi.uygula(film, "TESLIM", "onay yok", atla="yonetmen: tahtayi atla dedi", komut="cekim")
    kayit = _kapi.onay_oku(film)["atlamalar"]
    assert kayit[0]["kapi"] == "TESLIM" and "atla dedi" in kayit[0]["gerekce"]


# ---------------------------------------------------------------- A8/A9 durum
def test_durum_on_bir_asama_gosterir(tmp_path):
    film = _film(tmp_path)
    asamalar, _, _ = durum.tara(film)
    assert [a[0].split()[0] for a in asamalar] == [str(i) for i in range(11)]


def test_muzik_once_bitince_cekim_atlandi_sayilmaz():
    asamalar = [(f"{i} A", i <= 4 or i == 7, "") for i in range(11)]
    etiket = durum.durum_etiketleri(asamalar, serbest=(7,))
    assert etiket[5] == "SIRADAKI" and "ATLANDI" not in etiket


def test_siradaki_adim_komut_onerir(tmp_path):
    film = _film(tmp_path)
    asamalar, _, _ = durum.tara(film)
    assert "brief" in durum.siradaki_adim(asamalar, durum.durum_etiketleri(asamalar, serbest=durum.SERBEST)).lower()


# ---------------------------------------------------------------- baslat
def _baslat(kok, slug):
    return subprocess.run([sys.executable, str(SCRIPTS / "film_baslat.py"), slug, "--kok", str(kok)],
                          capture_output=True, text=True, env=dict(os.environ))


def test_yeni_film_hat_surumuyle_acilir(tmp_path):
    assert _baslat(tmp_path, "yeni-film").returncode == 0
    assert _kapi.zorunlu_mu(tmp_path / "yeni-film") is True


def test_var_olan_eski_film_baslat_ile_zorunlu_hale_gelmez(tmp_path):
    (tmp_path / "eski-film" / "04_cekim").mkdir(parents=True)
    assert _baslat(tmp_path, "eski-film").returncode == 0
    assert _kapi.zorunlu_mu(tmp_path / "eski-film") is False


# ---------------------------------------------------------------- 2.5.1: GUI icin ozet ve geri alma
def test_keyframe_durumlari_ok_eksik_bayat_ayirir(tmp_path):
    film = _film(tmp_path)
    _shotlist(film, "a.png", "b.png", "c.png")
    onay.ver_keyframe(film, "sc01_sh01", "ok", "ok", "ok")
    onay.ver_keyframe(film, "sc01_sh03", "ok", "ok", "ok")
    (film / "03_previz" / "keyframes" / "c.png").write_bytes(b"degisti")
    assert _kapi.keyframe_durumlari(film) == {"sc01_sh01": "ok", "sc01_sh02": "eksik", "sc01_sh03": "bayat"}


def test_durum_ozeti_kapilari_ve_gramer_uyarilarini_tasir(tmp_path):
    film = _film(tmp_path)
    _tahta(film)
    _shotlist(film, "a.png")
    _skor(film)
    ozet = onay.durum_ozeti(film)
    assert ozet["zorunlu"] is True and ozet["keyframe"] == {"sc01_sh01": "eksik"}
    assert {k["ad"] for k in ozet["kapilar"]} == {"keyframe kontrol", "keyframe", "storyboard", "tema A"}
    assert all(k["sorun"] for k in ozet["kapilar"] if k["ad"] != "keyframe kontrol") and isinstance(ozet["gramer"], list)


def test_keyframe_onayi_geri_alinir(tmp_path):
    film = _film(tmp_path)
    _shotlist(film, "a.png")
    onay.ver_keyframe(film, "sc01_sh01", "ok", "ok", "ok")
    assert onay.geri_al(film, "keyframe", "sc01_sh01") == ""
    assert _kapi.keyframe_durumlari(film) == {"sc01_sh01": "eksik"}


def test_storyboard_onayi_geri_alinir(tmp_path):
    film = _film(tmp_path)
    _tahta(film)
    _shotlist(film)
    onay.ver_storyboard(film, "evet")
    assert onay.geri_al(film, "storyboard") == ""
    assert _kapi.storyboard_sorunu(film)


def test_olmayan_onay_geri_alinamaz(tmp_path):
    assert onay.geri_al(_film(tmp_path), "tema", "A")


def test_mlx_bellek_esigi_dort_gb():
    assert _kapi.MLX_RSS_GB_MAX == 4 and _ortak.VARSAYILAN["h3_mlx_rss_gb_max"] == 4


# ---------------------------------------------------------------- 2.6.0 niyet kapisi
def test_karti_olmayan_plan_yok_sayilir(tmp_path):
    assert _kapi.niyet_durumlari(_film26(tmp_path, shots=["a"])) == {"a": "yok"}


def test_onayli_kart_ok_olur_ve_icerik_degisince_bayatlar(tmp_path):
    film = _film26(tmp_path, shots=["a"])
    _kartla(film, "a", DARBE)
    assert onay.ver_niyet(film, "a", "evet") == ""
    assert _kapi.niyet_durumlari(film)["a"] == "ok"
    _kartla(film, "a", {**DARBE, "asil_an": "başka an"})
    assert _kapi.niyet_durumlari(film)["a"] == "bayat"


def test_onaysiz_tam_kart_onaysiz_durumundadir(tmp_path):
    film = _film26(tmp_path, shots=["a"])
    _kartla(film, "a", DARBE)
    assert _kapi.niyet_durumlari(film)["a"] == "onaysiz"


def test_yalniz_ses_kaynagi_notu_degisince_onay_bayatlamaz(tmp_path):
    film = _film26(tmp_path, shots=["a"])
    _kartla(film, "a", DARBE)
    onay.ver_niyet(film, "a", "evet")
    _kartla(film, "a", {**DARBE, "duzeltmeler": [{"soz": "not"}]})
    assert _kapi.niyet_durumlari(film)["a"] == "ok"


def test_eksik_kart_onaylanamaz(tmp_path):
    film = _film26(tmp_path, shots=["a"])
    _kartla(film, "a", {**DARBE, "ses_olayi": ""})
    assert _kapi.niyet_durumlari(film)["a"] == "eksik"
    assert onay.ver_niyet(film, "a", "evet")


def test_sozsuz_niyet_onayi_verilmez(tmp_path):
    film = _film26(tmp_path, shots=["a"])
    _kartla(film, "a", DARBE)
    assert onay.ver_niyet(film, "a", " ")


def test_karti_olmayan_plan_onaylanamaz(tmp_path):
    assert onay.ver_niyet(_film26(tmp_path, shots=["a"]), "a", "evet")


def test_niyet_sorunu_durumlari_gruplar_ve_komut_ipucu_verir(tmp_path):
    film = _film26(tmp_path, shots=["a", "b", "c"])
    _kartla(film, "b", DARBE)
    _kartla(film, "c", {**DARBE, "ses_olayi": ""})
    sorun = _kapi.niyet_sorunu(film)
    assert all(x in sorun for x in ("a", "b", "c", "niyet yaz", "niyet duzelt", "onay ver --kapi niyet"))
    assert _kapi.niyet_sorunu(film, {"x"}) == ""


def test_niyet_sorunu_tum_planlar_okeyse_bos(tmp_path):
    film = _film26(tmp_path, shots=["a"])
    _kartla(film, "a", DARBE)
    onay.ver_niyet(film, "a", "evet")
    assert _kapi.niyet_sorunu(film) == ""


def test_iki_kare_planinda_bitis_karesi_yoksa_sorun(tmp_path):
    film = _film26(tmp_path, shots=["a"])
    _kartla(film, "a", DARBE)
    sorun = _kapi.bitis_karesi_sorunu(film)
    assert "a" in sorun and "gorsel kare --hangi bitis" in sorun


def test_bitis_karesi_dosyasi_varsa_sorun_yok(tmp_path):
    film = _film26(tmp_path, shots=["a"])
    _kartla(film, "a", DARBE)
    (film / "03_previz" / "keyframes").mkdir()
    (film / "03_previz" / "keyframes" / "a_end.png").write_bytes(b"x")
    yol = _niyet.shotlist_yolu(film)
    veri = _ortak.json_oku(yol)
    veri["shots"][0]["end_keyframe"] = "03_previz/keyframes/a_end.png"
    _ortak.json_yaz(yol, veri)
    assert _kapi.bitis_karesi_sorunu(film) == ""


def test_duragan_planda_bitis_karesi_aranmaz(tmp_path):
    film = _film26(tmp_path, shots=["a"])
    _kartla(film, "a", DURAGAN)
    assert _kapi.bitis_karesi_sorunu(film) == ""


def test_niyet_onaysizken_storyboard_onayi_uyarir_ama_kaydeder(tmp_path, capsys):
    film = _film26(tmp_path, shots=["a"])
    _tahta(film)
    _kartla(film, "a", DARBE)
    assert onay.ver_storyboard(film, "evet") == ""
    err = capsys.readouterr().err
    assert "niyet" in err and "engel degil" in err
    assert _kapi.storyboard_sorunu(film) == ""


def test_eski_filmde_storyboard_onayi_niyete_bakmaz(tmp_path):
    film = _film(tmp_path)
    _tahta(film)
    assert onay.ver_storyboard(film, "evet") == ""


def test_2_5_filminde_niyet_kapisi_zorunlu_degil(tmp_path):
    assert _kapi.zorunlu_mu(_film_y(tmp_path, surum="2.5.1"), en_az=_kapi.NIYET_SURUM) is False
    assert _kapi.zorunlu_mu(_film_y(tmp_path, surum="2.5.1")) is True


def test_niyet_alani_olmayan_eski_shotlist_hata_vermez(tmp_path):
    assert _kapi.niyet_durumlari(_film_y(tmp_path, surum=None)) == {}


def test_2_5_filminde_niyet_sorunu_uyarir_2_6_filminde_de_uyarir(tmp_path, capsys):
    eski = _film_y(tmp_path / "e", shots=["a"], surum="2.5.1")
    yeni = _film26(tmp_path / "y", shots=["a"])
    _kapi.uygula(eski, "NIYET", "sorun", False, None, "cekim", en_az=_kapi.NIYET_SURUM)
    assert "engellenmedi" in capsys.readouterr().err
    _kapi.uygula(yeni, "NIYET", "sorun", False, None, "cekim", en_az=_kapi.NIYET_SURUM)
    err = capsys.readouterr().err
    assert "NIYET KAPISI: sorun." in err and "engel degil" in err


def test_niyet_onayi_geri_alinir(tmp_path):
    film = _film26(tmp_path, shots=["a"])
    _kartla(film, "a", DARBE)
    onay.ver_niyet(film, "a", "evet")
    assert onay.geri_al(film, "niyet", "a") == ""
    assert _kapi.niyet_durumlari(film)["a"] == "onaysiz"
    assert onay.geri_al(film, "niyet", "a")


def test_kapi_satiri_ve_ozet_yalniz_2_6_filminde_niyet_tasir(tmp_path):
    film = _film26(tmp_path / "y", shots=["a"])
    ozet = onay.durum_ozeti(film)
    assert ozet["kapilar"][0]["ad"] == "niyet" and ozet["niyet"] == {"a": "yok"}
    eski = _film(tmp_path / "e")
    assert "niyet" not in [k["ad"] for k in onay.durum_ozeti(eski)["kapilar"]]
    assert onay.durum_ozeti(eski)["niyet"] == {}


def test_onay_cli_niyet_ver_ve_geri_al(tmp_path):
    film = _film26(tmp_path, shots=["a"])
    _kartla(film, "a", DARBE)
    komut = [sys.executable, str(SCRIPTS / "onay.py")]
    r = subprocess.run([*komut, "ver", str(film), "--kapi", "niyet", "--shot", "a", "--not", "tamam"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert _kapi.niyet_durumlari(film)["a"] == "ok"
    r = subprocess.run([*komut, "geri-al", str(film), "--kapi", "niyet", "--shot", "a"],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert _kapi.niyet_durumlari(film)["a"] == "onaysiz"


# ---------------------------------------------------------------- kurgu kapisi: kesilemez an
def _zirve_filmi(tmp_path, an):
    """2.6 film, tek plan 'a': kesilemez zirve karti; `an` kartta olduğu gibi yazılır (None = işaretsiz)."""
    film = _film26(tmp_path, shots=["a"])
    alanlar = {"plan_turu": "zirve", "asil_an": "dalga kayanın üstünde kırılır", "kesilemez": True}
    if an is not None:
        alanlar["an"] = an
    _kartla(film, "a", alanlar)
    return film


def _duragan_filmi(tmp_path):
    film = _film26(tmp_path, shots=["a"])
    _kartla(film, "a", DURAGAN)
    return film


def _klip(take="t1", giris=0, cikis=96, shot="a"):
    return {"shot": shot, "take": take, "giris": giris, "cikis": cikis}


AN = {"take": "t1", "kare": 48, "sn": 2.0}


def test_penceresi_klibin_icindeyse_sorun_yok(tmp_path):
    film = _zirve_filmi(tmp_path, an=AN)
    assert _kapi.kesilemez_sorunu(film, [_klip()], 24) == ""


def test_asil_ani_kesen_kurgu_raporlanir(tmp_path):
    film = _zirve_filmi(tmp_path, an=AN)
    sorun = _kapi.kesilemez_sorunu(film, [_klip(cikis=40)], 24)
    assert "a" in sorun and "kurgu dışında" in sorun


def test_baska_take_uzerindeki_an_bayat_sayilir(tmp_path):
    film = _zirve_filmi(tmp_path, an=AN)
    assert "bayat" in _kapi.kesilemez_sorunu(film, [_klip(take="t2_kilit")], 24)


def test_ani_isaretlenmemis_kesilemez_plan_raporlanir(tmp_path):
    sorun = _kapi.kesilemez_sorunu(_zirve_filmi(tmp_path, an=None), [_klip()], 24)
    assert "işaretlenmemiş" in sorun and "niyet an" in sorun and "--take t1" in sorun


def test_kesilemez_olmayan_plan_atlanir(tmp_path):
    assert _kapi.kesilemez_sorunu(_duragan_filmi(tmp_path), [_klip(cikis=5)], 24) == ""


def test_planin_bir_klibi_pencereyi_kapsiyorsa_gecer(tmp_path):
    film = _zirve_filmi(tmp_path, an=AN)
    klipler = [_klip(cikis=10), _klip(giris=24, cikis=96)]
    assert _kapi.kesilemez_sorunu(film, klipler, 24) == ""


def test_kartsiz_plan_ve_bilinmeyen_plan_atlanir(tmp_path):
    film = _film26(tmp_path, shots=["a"])
    assert _kapi.kesilemez_sorunu(film, [_klip(), _klip(shot="baslik")], 24) == ""


def test_bilinmeyen_plan_turu_cokmez_ve_isaretlenmemis_sayilir(tmp_path):
    film = _zirve_filmi(tmp_path, an=AN)
    kart = {**_niyet.kart_oku(film, "a"), "plan_turu": "uydurma"}
    _niyet.kart_yaz(film, "a", kart)
    assert "işaretlenmemiş" in _kapi.kesilemez_sorunu(film, [_klip()], 24)


def _kurgu_filmi(tmp_path, cikis):
    """Gerçek 4 sn'lik bir klip, 2,0 sn'de işaretli kesilemez an ve verilen çıkış karesiyle edit.json."""
    film = _zirve_filmi(tmp_path, an=AN)
    takes = film / "04_cekim" / "takes"
    takes.mkdir(parents=True)
    env = {**os.environ, "PATH": "/opt/homebrew/bin:" + os.environ.get("PATH", "")}
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc2=s=320x192:r=24:d=4",
                    "-c:v", "libx264", "-pix_fmt", "yuv420p", str(takes / "t1.mp4")], check=True, env=env)
    (film / "05_kurgu").mkdir()
    edit = {"fps": 24, "klipler": [{"shot": "a", "take": "04_cekim/takes/t1.mp4", "giris": 0, "cikis": cikis}],
            "ses": []}
    (film / "05_kurgu" / "edit.json").write_text(json.dumps(edit), encoding="utf-8")
    return film, env


def _kurgu_kos(film, env):
    return subprocess.run([sys.executable, str(SCRIPTS / "kurgu_cikar.py"), str(film), "--render-yok"],
                          capture_output=True, text=True, env=env)


def test_kurgu_cikar_asil_ani_kesen_kurguyu_uyarir_genisleyince_uyarisiz_gecer(tmp_path):
    film, env = _kurgu_filmi(tmp_path, cikis=40)
    r = _kurgu_kos(film, env)
    assert r.returncode == 0, r.stderr
    assert "KESILEMEZ AN" in r.stderr and "engel degil" in r.stderr
    (film / "05_kurgu" / "edit.json").write_text(json.dumps(
        {"fps": 24, "klipler": [{"shot": "a", "take": "04_cekim/takes/t1.mp4", "giris": 0, "cikis": 96}],
         "ses": []}), encoding="utf-8")
    r = _kurgu_kos(film, env)
    assert r.returncode == 0, r.stderr


def test_bilinmeyen_plan_turlu_kart_kapilari_cokertmez(tmp_path):
    film = _film26(tmp_path, shots=["a"])
    yol = film / "03_previz" / "shotlist.json"
    veri = json.loads(yol.read_text(encoding="utf-8"))
    veri["shots"][0]["niyet"] = {"soz": "elle yazildi", "plan_turu": "uydurma", "an": {"sn": 1.0}, "kesilemez": True}
    yol.write_text(json.dumps(veri), encoding="utf-8")
    assert _kapi.niyet_durumlari(film) == {"a": "eksik"}
    assert _kapi.bitis_karesi_sorunu(film) == ""
    assert "işaretlenmemiş" in _kapi.kesilemez_sorunu(film, [{"shot": "a", "take": "t1", "giris": 0, "cikis": 24}], 24)


# ---------------------------------------------------------------- istege bagli niyet onayi (Blender/kod planlari)
def _blender_plani(film, shot_id):
    yol = _niyet.shotlist_yolu(film)
    veri = _ortak.json_oku(yol)
    veri["shots"] = [{**s, "engine": "blender"} if s.get("id") == shot_id else s for s in veri["shots"]]
    _ortak.json_yaz(yol, veri)


def test_blender_plani_niyet_kapisinda_yok_sayilir_ama_istege_bagli_durumu_vardir(tmp_path):
    film = _film26(tmp_path, shots=["a", "b"])
    _kartla(film, "a", DARBE)
    _blender_plani(film, "a")
    assert "a" not in _kapi.niyet_durumlari(film) and "b" in _kapi.niyet_durumlari(film)
    assert _kapi.niyet_istege_bagli_durumlari(film) == {"a": "onaysiz"}


def test_blender_plani_niyeti_yonetmen_sozuyle_istege_bagli_onaylanir_kapi_degismez(tmp_path):
    film = _film26(tmp_path, shots=["a"])
    _kartla(film, "a", DARBE)
    _blender_plani(film, "a")
    assert _kapi.niyet_sorunu(film) == ""
    assert onay.ver_niyet(film, "a", "Plan niyetlerini de onaylıyorum.") == ""
    kayit = _kapi.onay_oku(film)["onaylar"]["niyet"]["a"]
    assert kayit["not"] == "Plan niyetlerini de onaylıyorum." and kayit["kaynak"] == "yonetmen"
    assert _kapi.niyet_istege_bagli_durumlari(film)["a"] == "ok"
    assert _kapi.niyet_sorunu(film) == "" and _kapi.niyet_durumlari(film) == {}
    _kartla(film, "a", {**DARBE, "asil_an": "başka an"})
    assert _kapi.niyet_istege_bagli_durumlari(film)["a"] == "bayat"
    assert _kapi.niyet_sorunu(film) == ""


def test_blender_plani_istege_bagli_onay_sozsuz_ve_kartsiz_reddedilir(tmp_path):
    film = _film26(tmp_path, shots=["a", "b"])
    _kartla(film, "a", DARBE)
    _blender_plani(film, "a")
    _blender_plani(film, "b")
    assert onay.ver_niyet(film, "a", " ")
    assert onay.ver_niyet(film, "b", "evet")
    assert "niyet" not in _kapi.onay_oku(film)["onaylar"]


def test_h3_plani_niyet_kapisi_ayni_kalir(tmp_path):
    film = _film26(tmp_path, shots=["a"])
    _kartla(film, "a", DARBE)
    assert _kapi.niyet_istege_bagli_durumlari(film) == {}
    assert _kapi.niyet_durumlari(film) == {"a": "onaysiz"} and _kapi.niyet_sorunu(film)

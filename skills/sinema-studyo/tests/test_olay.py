"""Goruntuden olay cikarimi: takelerdeki gorsel olaylar ses efektinin kaynagi olur."""
import json
import sys
from pathlib import Path

import numpy as np

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _olay  # noqa: E402


def test_hareket_pencereleri_esigi_asan_bolgeleri_zamana_gore_verir():
    egri = [0.1] * 6 + [5, 6, 6, 5] + [0.1] * 4 + [4, 4, 4] + [0.1] * 3     # 12 fps: 0.5-0.83 sn ve 1.17-1.42 sn bolgeleri
    w = _olay.hareket_pencereleri(egri, 12, min_sn=0.2)
    assert w == [(0.5, 0.83), (1.17, 1.42)]
    assert _olay.hareket_pencereleri([0.1, 0.2, 0.1], 12) == []          # duragan klip
    assert _olay.hareket_pencereleri([], 12) == []
    # kisa bosluk (< 0.25 sn) birlestirir
    assert _olay.hareket_pencereleri([5, 5, 0.1, 5, 5], 12, min_sn=0.2) == [(0.0, 0.42)]


def test_temizle_kisa_turkce_duragan_ve_bos_istemleri_eler():
    iyi = {"gozlem": "a line sweeps down", "ne_tr": "cizgi iniyor", "ses": "soft curtain wipe whoosh from top to bottom, wide dark space"}
    assert _olay.temizle(iyi)["ses"].endswith("TrackType: SFX")
    for kotu in ("rise", "", "tel kafes oluşurken çıkan ses burada", "silent sustained presence of the structure holding still"):
        assert _olay.temizle({**iyi, "ses": kotu}) is None


def test_temizle_modelin_kendi_gozlemi_degisim_yok_diyorsa_eler():
    ham = {"gozlem": "The camera slowly drifts upwards, the skyscraper remains largely static.", "ne_tr": "x",
           "ses": "low frequency hum of a massive digital engine powering up in a vast chamber"}
    assert _olay.temizle(ham) is None


def test_olaylari_cikar_pencere_basina_model_cagirir_hatayi_yalitir(tmp_path):
    import cv2
    for ad in ("a", "b"):
        w = cv2.VideoWriter(str(tmp_path / f"{ad}.mp4"), cv2.VideoWriter_fourcc(*"mp4v"), 24, (128, 72))
        for i in range(48):
            w.write(np.full((72, 128, 3), i * 4, dtype=np.uint8))
        w.release()
    cagri = []

    def gonder(govde):
        cagri.append(govde)
        if len(cagri) == 2:
            raise OSError("model yok")
        return {"choices": [{"message": {"content": json.dumps({"gozlem": "light rises", "ne_tr": "isik artiyor",
                                                                 "ses": "rising light hum in an empty dark room"})}}]}

    hareket = {"a.mp4": {"egri": [0.1] * 4 + [5] * 8 + [0.1] * 4, "analiz_fps": 12}, "b.mp4": {"egri": [5] * 12, "analiz_fps": 12}}
    veri = _olay.olaylari_cikar(tmp_path, [{"shot": "a", "take": "a.mp4"}, {"shot": "b", "take": "b.mp4"}, {"shot": "c", "take": "c.mp4"}],
                                hareket, gonder=gonder)
    assert veri["a.mp4"]["olaylar"][0]["bas"] == 0.33 and veri["a.mp4"]["olaylar"][0]["ne_tr"] == "isik artiyor"
    assert veri["b.mp4"]["olaylar"] == [] and "hata" in veri["b.mp4"]
    assert "hata" in veri["c.mp4"]                                        # hareket analizi yok
    icerik = cagri[0]["messages"][0]["content"]
    assert sum(1 for p in icerik if p["type"] == "image_url") >= 3 and any("t=" in p.get("text", "") for p in icerik)


def test_efekt_ogeleri_olaydan_sound_json_ogesi_uretir():
    veri = {"a.mp4": {"shot": "sc01_sh02", "sure": 2.33, "olaylar": [
        {"bas": 0.4, "bit": 2.1, "ne_tr": "tel kafes olusuyor", "ses": "glowing wireframe materializing. TrackType: SFX"}]}}
    items = _olay.efekt_ogeleri(veri)
    assert items[0]["id"] == "olay01" and items[0]["kaynak"] == "olay" and items[0]["rol"] == "effects"
    assert items[0]["sure"] == 1.7 and items[0]["olay"] == {"take": "a.mp4", "shot": "sc01_sh02", "bas": 0.4, "bit": 2.1}
    assert items[0]["out"] == "06_ses/sfx/olay01.wav" and items[0]["yerlesim"] == [] and items[0]["not_tr"] == "tel kafes olusuyor"


def _film_olay(tmp_path):
    import cv2
    (tmp_path / "05_kurgu").mkdir()
    (tmp_path / "06_ses" / "sfx").mkdir(parents=True)
    (tmp_path / "04_cekim" / "takes").mkdir(parents=True)
    w = cv2.VideoWriter(str(tmp_path / "04_cekim" / "takes" / "t1.mp4"), cv2.VideoWriter_fourcc(*"mp4v"), 24, (128, 72))
    for i in range(48):
        w.write(np.full((72, 128, 3), i * 4, dtype=np.uint8))
    w.release()
    (tmp_path / "05_kurgu" / "hareket.json").write_text(json.dumps({"04_cekim/takes/t1.mp4": {
        "egri": [0.1] * 4 + [5] * 8 + [0.1] * 4, "analiz_fps": 12}}), encoding="utf-8")
    (tmp_path / "05_kurgu" / "edit.json").write_text(json.dumps({"fps": 24, "klipler": [
        {"shot": "s1", "take": "04_cekim/takes/t1.mp4"}], "ses": []}), encoding="utf-8")
    (tmp_path / "06_ses" / "sound.json").write_text(json.dumps({"items": [
        {"id": "sfx01", "rol": "effects", "kaynak": "otomatik", "out": "06_ses/sfx/sfx01.wav", "prompt": "x", "sure": 3, "yerlesim": [{"at": 0.3, "sure": 3}]},
        {"id": "sfx02", "rol": "ambience", "kaynak": "otomatik", "out": "06_ses/sfx/sfx02.wav", "prompt": "y", "sure": 9, "yerlesim": [{"at": 0, "sure": 9}]},
        {"id": "elle1", "rol": "effects", "kaynak": "elle", "out": "06_ses/sfx/elle1.wav", "prompt": "z", "sure": 1}]}), encoding="utf-8")
    for ad in ("sfx01", "sfx02", "elle1"):
        (tmp_path / "06_ses" / "sfx" / f"{ad}.wav").write_bytes(b"RIFF")
    return tmp_path


def _gonder_olay(govde):
    return {"choices": [{"message": {"content": json.dumps({"gozlem": "light rises", "ne_tr": "isik artiyor",
                                                             "ses": "rising light hum in an empty dark room"})}}]}


def test_olay_sfx_notlu_efektleri_olaylarla_degistirir_ortami_ve_elle_olani_korur(tmp_path):
    import argparse

    import hikaye
    film = _film_olay(tmp_path)
    hikaye.k_olay_sfx(argparse.Namespace(film=str(film), yaz=True, json=True), gonder=_gonder_olay)
    items = {i["id"]: i for i in json.loads((film / "06_ses" / "sound.json").read_text(encoding="utf-8"))["items"]}
    assert set(items) == {"sfx02", "elle1", "olay01"}                       # not tabanli efekt gitti, ortam ve elle kaldi
    assert items["olay01"]["kaynak"] == "olay" and items["olay01"]["olay"]["shot"] == "s1"
    assert not (film / "06_ses" / "sfx" / "sfx01.wav").exists()             # yetim wav silinir
    assert (film / "06_ses" / "sfx" / "elle1.wav").exists()
    assert json.loads((film / "05_kurgu" / "olaylar.json").read_text(encoding="utf-8"))


def test_olay_sfx_model_hatasinda_dokunmaz(tmp_path):
    import argparse

    import hikaye

    def bozuk(govde):
        raise OSError("model yok")
    film = _film_olay(tmp_path)
    onceki = (film / "06_ses" / "sound.json").read_text(encoding="utf-8")
    try:
        hikaye.k_olay_sfx(argparse.Namespace(film=str(film), yaz=True, json=True), gonder=bozuk)
    except SystemExit as e:
        assert e.code == 3
    assert (film / "06_ses" / "sound.json").read_text(encoding="utf-8") == onceki
    assert (film / "06_ses" / "sfx" / "sfx01.wav").exists()


def test_olay_efekti_klibin_tutulan_araligina_yerlesir_kesilen_basa_gore_trim(tmp_path):
    import oto
    (tmp_path / "06_ses" / "sfx").mkdir(parents=True)
    for ad in ("olay01", "olay02", "olay03"):
        (tmp_path / "06_ses" / "sfx" / f"{ad}.wav").write_bytes(b"RIFF")
    mk = lambda i, bas, bit: {"id": f"olay0{i}", "kaynak": "olay", "rol": "effects", "gain_db": -6.0, "out": f"06_ses/sfx/olay0{i}.wav",  # noqa: E731
                              "not_tr": "x", "olay": {"take": "t2.mp4", "shot": "s2", "bas": bas, "bit": bit}}
    (tmp_path / "06_ses" / "sound.json").write_text(json.dumps({"items": [mk(1, 0.5, 2.0), mk(2, 0.0, 0.4), mk(3, 3.0, 4.0)]}), encoding="utf-8")
    ed = {"fps": 24, "klipler": [{"shot": "s1", "take": "t1.mp4", "giris": 0, "cikis": 48},        # 2 sn
                                 {"shot": "s2", "take": "t2.mp4", "giris": 24, "cikis": 72}]}      # t2'den 1.0-3.0 sn tutulur
    sonuc = {s["ad"]: s for s in oto._olay_sfx_yerlestir(tmp_path, ed)}
    assert set(sonuc) == {"olay01"}                       # olay02 (0-0.4) klip disi, olay03 (3-4) tutulan aralik disi
    assert sonuc["olay01"]["at"] == 2.0 and sonuc["olay01"]["sure"] == 1.0   # 0.5-2.0 olayi 1.0'dan itibaren: 1.0-2.0
    assert sonuc["olay01"]["trim"] == 0.5 and sonuc["olay01"]["kaynak"] == "otomatik"


def test_cikissiz_klipte_sure_takenin_sonuna_kadardir_giris_cikarilir(tmp_path, monkeypatch):
    import oto
    (tmp_path / "06_ses" / "sfx").mkdir(parents=True)
    (tmp_path / "06_ses" / "sfx" / "olay01.wav").write_bytes(b"RIFF")
    (tmp_path / "06_ses" / "sound.json").write_text(json.dumps({"items": [
        {"id": "olay01", "kaynak": "olay", "rol": "effects", "out": "06_ses/sfx/olay01.wav", "not_tr": "x",
         "olay": {"take": "t2.mp4", "shot": "s2", "bas": 1.0, "bit": 1.8}}]}), encoding="utf-8")
    monkeypatch.setattr(oto._ortak, "ffprobe_sure", lambda p: 2.0)       # her take 2 sn
    ed = {"fps": 24, "klipler": [{"shot": "s1", "take": "t1.mp4", "giris": 12},   # 12 kare = 0.5 sn atlanir -> 1.5 sn tutulur
                                 {"shot": "s2", "take": "t2.mp4"}]}
    (olay,) = oto._olay_sfx_yerlestir(tmp_path, ed)
    assert olay["at"] == 2.5          # 1.5 (1. klip) + 1.0


def test_ritimde_olay_efekti_yeni_pencereye_gore_yerlesir():
    from _ses_zaman import olay_yeniden_yerlestir
    ses = [{"dosya": "o1.wav", "rol": "effects", "at": 0.42, "sure": 1.83, "kaynak": "otomatik", "olay": {"take": "t1.mp4", "bas": 0.42, "bit": 2.25}},
           {"dosya": "o2.wav", "rol": "effects", "at": 8.2, "sure": 0.66, "kaynak": "otomatik", "olay": {"take": "t5.mp4", "bas": 0.17, "bit": 0.83}}]
    harita = {"t1.mp4": (0.0, 1.0, 2.0),      # yeni pencere klibin 1.0-2.0 sn'si, kurgunun 0. sn'sinden basliyor
              "t5.mp4": (3.0, 0.0, 1.0)}      # t5 penceresi 0-1 sn, kurgunun 3.0. sn'sinde
    sonuc = {s["dosya"]: s for s in olay_yeniden_yerlestir(ses, harita)}
    assert sonuc["o1.wav"]["at"] == 0.0 and sonuc["o1.wav"]["sure"] == 1.0 and sonuc["o1.wav"]["trim"] == 0.58   # basi kesildi
    assert sonuc["o2.wav"]["at"] == 3.17 and sonuc["o2.wav"]["sure"] == 0.66 and "trim" not in sonuc["o2.wav"]
    assert olay_yeniden_yerlestir(ses, {"t1.mp4": (0.0, 2.5, 3.0)}) == []                 # pencere olayin disinda: dusurulur


def _gonder_olay_yok(govde):
    return {"choices": [{"message": {"content": json.dumps({"gozlem": "no change", "ne_tr": "degisim yok", "ses": "no change"})}}]}


def test_olay_sfx_goruntuden_olay_cikmazsa_senaryo_efektlerini_silmez(tmp_path):
    """Goru modeli hicbir olay bulmazsa (sade Blender kamera planlari) not tabanli efektler korunur: ses sessizce kaybolmaz."""
    import argparse

    import hikaye
    film = _film_olay(tmp_path)
    onceki = json.loads((film / "06_ses" / "sound.json").read_text(encoding="utf-8"))
    try:
        hikaye.k_olay_sfx(argparse.Namespace(film=str(film), yaz=True, json=True), gonder=_gonder_olay_yok)
    except SystemExit:
        pass
    sonra = json.loads((film / "06_ses" / "sound.json").read_text(encoding="utf-8"))
    assert {i["id"] for i in sonra["items"]} == {i["id"] for i in onceki["items"]}
    assert (film / "06_ses" / "sfx" / "sfx01.wav").exists()

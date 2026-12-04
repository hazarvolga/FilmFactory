"""Omurga A2: dogrulayicilar. 'Dosya var' degil, 'icerik dogru mu' sorusunu sorarlar; hicbiri dosya yazmaz.

Sonuc durumu: gecti | kaldi | uygulanmaz | eksik (olculecek bir sey henuz yok).
"""
import csv
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _dogrulayici  # noqa: E402

FFMPEG = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"
TAKE_ALANLARI = ["zaman", "shot", "katman", "take", "karar", "kapi"]


def _film(tmp_path, shots=None, objects=None, locations=None):
    film = tmp_path / "film"
    for d in ("03_previz", "04_cekim/takes", "05_kurgu", "08_teslim/masters"):
        (film / d).mkdir(parents=True, exist_ok=True)
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": shots or []}), encoding="utf-8")
    cont = {"objects": objects or {}, "locations": locations or {}}
    (film / "continuity.json").write_text(json.dumps(cont, ensure_ascii=False), encoding="utf-8")
    return film


def _take_ekle(film, shot, take, karar="SECILDI"):
    yol = film / "04_cekim" / "take-log.csv"
    yeni = not yol.exists()
    with yol.open("a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=TAKE_ALANLARI)
        if yeni:
            w.writeheader()
        w.writerow({"zaman": "2026-12-02T10:00:00", "shot": shot, "katman": "blender", "take": take, "karar": karar, "kapi": "GECTI"})
    video = film / "04_cekim" / "takes" / f"{take}.mp4"
    video.write_bytes(b"x")
    return video


def _kare(ort, std):
    return lambda _video: {"ort": ort, "std": std}


# ---------------------------------------------------------------- take_gorunur (K32)

def test_take_yoksa_eksik(tmp_path):
    film = _film(tmp_path, shots=[{"id": "sh01"}])
    assert _dogrulayici.take_gorunur(film, olc=_kare(100, 30))["durum"] == "eksik"


def test_siyah_take_kalir_ve_duzeltme_onerir(tmp_path):
    film = _film(tmp_path, shots=[{"id": "sh01"}])
    _take_ekle(film, "sh01", "sh01__blender__1")
    r = _dogrulayici.take_gorunur(film, olc=_kare(3.0, 0.5))
    assert r["durum"] == "kaldi"
    assert "sh01" in r["neden"] and "siyah" in r["neden"].lower()
    assert r["oneri"]["hedef_adim"] == "cekim"
    assert r["olcum"]["sh01"]["ort"] == 3.0


def test_gorunur_take_gecer(tmp_path):
    film = _film(tmp_path, shots=[{"id": "sh01"}])
    _take_ekle(film, "sh01", "sh01__blender__1")
    assert _dogrulayici.take_gorunur(film, olc=_kare(90, 25))["durum"] == "gecti"


def test_duz_renk_take_de_kalir(tmp_path):
    """Parlak ama tek renk kare (bos gok, bos sahne) de gorunur icerik sayilmaz."""
    film = _film(tmp_path, shots=[{"id": "sh01"}])
    _take_ekle(film, "sh01", "sh01__blender__1")
    assert _dogrulayici.take_gorunur(film, olc=_kare(120, 1.0))["durum"] == "kaldi"


def test_yalniz_secili_take_olculur(tmp_path):
    film = _film(tmp_path, shots=[{"id": "sh01"}])
    _take_ekle(film, "sh01", "sh01__eski", karar="RED")
    _take_ekle(film, "sh01", "sh01__yeni")
    gorulen = []
    _dogrulayici.take_gorunur(film, olc=lambda v: gorulen.append(Path(v).stem) or {"ort": 90, "std": 20})
    assert gorulen == ["sh01__yeni"]


@pytest.mark.skipif(not Path(FFMPEG).exists(), reason="ffmpeg yok")
def test_gercek_olcum_siyahi_ve_desenli_ayirir(tmp_path):
    siyah, desen = tmp_path / "siyah.mp4", tmp_path / "desen.mp4"
    for yol, kaynak in ((siyah, "color=c=black:s=128x72:d=1"), (desen, "testsrc=s=128x72:d=1")):
        subprocess.run([FFMPEG, "-v", "error", "-f", "lavfi", "-i", kaynak, "-pix_fmt", "yuv420p", str(yol)], check=True)
    s, d = _dogrulayici.kare_olc(siyah), _dogrulayici.kare_olc(desen)
    assert s["ort"] < 24 and d["ort"] >= 24 and d["std"] >= 4


# ---------------------------------------------------------------- master_olcum (K40, K41, K44)

def _master(film, ad="film_1080p_LOOK0.mp4"):
    yol = film / "08_teslim" / "masters" / ad
    yol.write_bytes(b"x")
    return yol


def test_master_yoksa_eksik(tmp_path):
    film = _film(tmp_path)
    assert _dogrulayici.master_olcum(film, olc=_kare(90, 20), lufs=lambda _: -14.0, sure=lambda _: 10.0)["durum"] == "eksik"


def test_siyah_master_kalir(tmp_path):
    film = _film(tmp_path, shots=[{"id": "a", "duration_s": 10}])
    _master(film)
    r = _dogrulayici.master_olcum(film, olc=_kare(2, 0.3), lufs=lambda _: -14.0, sure=lambda _: 10.0)
    assert r["durum"] == "kaldi" and "siyah" in r["neden"].lower()


def test_master_lufs_yarim_lu_disinda_kalir(tmp_path):
    film = _film(tmp_path, shots=[{"id": "a", "duration_s": 10}])
    _master(film)
    r = _dogrulayici.master_olcum(film, olc=_kare(90, 20), lufs=lambda _: -13.3, sure=lambda _: 10.0)
    assert r["durum"] == "kaldi" and "-13.3" in r["neden"]
    assert r["oneri"]["hedef_adim"] == "miks"


def test_master_suresi_kurgudan_farkliysa_kalir(tmp_path):
    film = _film(tmp_path, shots=[{"id": "a", "duration_s": 10}])
    _master(film)
    r = _dogrulayici.master_olcum(film, olc=_kare(90, 20), lufs=lambda _: -14.0, sure=lambda _: 7.0)
    assert r["durum"] == "kaldi" and "süre" in r["neden"].lower()


def test_dogru_master_gecer_ve_4k_yoksa_soyler(tmp_path):
    film = _film(tmp_path, shots=[{"id": "a", "duration_s": 10}])
    _master(film)
    r = _dogrulayici.master_olcum(film, olc=_kare(90, 20), lufs=lambda _: -14.2, sure=lambda _: 10.0)
    assert r["durum"] == "gecti"
    assert r["olcum"]["4k"] is False and "4K" in r["neden"]


# ---------------------------------------------------------------- gercek_boy (K33)

def test_glbli_nesnenin_boyu_ne_kayitta_ne_tarifte_varsa_kalir(tmp_path):
    film = _film(tmp_path, objects={"artefakt": {"tr": "parlayan gizemli nesne", "glb": "x.glb"}})
    r = _dogrulayici.gercek_boy(film)
    assert r["durum"] == "kaldi" and "artefakt" in r["neden"]
    assert r["oneri"]["hedef_adim"] == "gercek_boy"


def test_tip_tablosundan_gelen_boy_kontrol_notuyla_gecer(tmp_path):
    film = _film(tmp_path, objects={"kalyon": {"tr": "kalyon", "glb": "x.glb"}})
    r = _dogrulayici.gercek_boy(film)
    assert r["durum"] == "gecti" and "kalyon" in r["neden"] and "50" in r["neden"]
    assert r["olcum"]["kalyon"]["boy_kaynagi"] == "tip_tablosu"


def test_tarif_kaynakli_boy_gecer_model_kaynakli_uyariyla_gecer(tmp_path):
    film = _film(tmp_path, objects={
        "kalyon": {"glb": "x.glb", "gercek_boy_m": 50, "boy_kaynagi": "tip_tablosu"},
        "sandal": {"glb": "y.glb", "gercek_boy_m": 4, "boy_kaynagi": "model"}})
    r = _dogrulayici.gercek_boy(film)
    assert r["durum"] == "gecti"
    assert "sandal" in r["neden"] and "kontrol" in r["neden"].lower()


def test_glbsiz_filmde_gercek_boy_uygulanmaz(tmp_path):
    film = _film(tmp_path, objects={"mektup": {"tr": "mektup"}})
    assert _dogrulayici.gercek_boy(film)["durum"] == "uygulanmaz"


# ---------------------------------------------------------------- tek_kimlik (K8, K12)

def test_ayni_varligin_iki_kaydi_kalir(tmp_path):
    film = _film(tmp_path, objects={
        "amat_kalyonu": {"tr": "17. yüzyıl Osmanlı kalyonu AMAT", "glb": "a.glb"},
        "amat": {"tr": "AMAT", "glb": "b.glb"}})
    r = _dogrulayici.tek_kimlik(film)
    assert r["durum"] == "kaldi"
    assert "amat" in r["neden"] and "amat_kalyonu" in r["neden"]
    assert r["oneri"]["hedef_adim"] == "sureklilik"


def test_ayri_nesneler_gecer(tmp_path):
    film = _film(tmp_path, objects={"kalyon": {"tr": "kalyon"}, "sandal": {"tr": "sandal"}})
    assert _dogrulayici.tek_kimlik(film)["durum"] == "gecti"


def test_ayni_adli_iki_mekan_kalir(tmp_path):
    film = _film(tmp_path, locations={"liman": {"tr": "Eski liman"}, "eski_liman": {"tr": "eski liman"}})
    assert _dogrulayici.tek_kimlik(film)["durum"] == "kaldi"


# ---------------------------------------------------------------- kesilemez_an (K34, K36)

def _plan(sid, sn, kesilemez=False, sure=5.0, plan_turu="darbe"):
    return {"id": sid, "duration_s": sure,
            "niyet": {"plan_turu": plan_turu, "kesilemez": kesilemez, "an": {"take": f"{sid}__t", "sn": sn}}}


def test_klip_sonuna_konan_an_kalir(tmp_path):
    film = _film(tmp_path, shots=[_plan("sh01", 4.917)])
    _take_ekle(film, "sh01", "sh01__t")
    r = _dogrulayici.kesilemez_an(film, sure=lambda _: 5.0)
    assert r["durum"] == "kaldi" and "sh01" in r["neden"] and "son" in r["neden"].lower()
    assert r["oneri"]["hedef_adim"] == "kesilemez_an"


def test_penceresi_klipten_tasan_kesilemez_an_kalir(tmp_path):
    film = _film(tmp_path, shots=[_plan("sh01", 4.6, kesilemez=True)])
    _take_ekle(film, "sh01", "sh01__t")
    assert _dogrulayici.kesilemez_an(film, sure=lambda _: 5.0)["durum"] == "kaldi"


def test_klip_icindeki_an_gecer(tmp_path):
    film = _film(tmp_path, shots=[_plan("sh01", 2.0, kesilemez=True)])
    _take_ekle(film, "sh01", "sh01__t")
    assert _dogrulayici.kesilemez_an(film, sure=lambda _: 5.0)["durum"] == "gecti"


def test_isaretsiz_kesilemez_plan_kalir(tmp_path):
    plan = _plan("sh01", None, kesilemez=True)
    plan["niyet"]["an"] = {}
    film = _film(tmp_path, shots=[plan])
    _take_ekle(film, "sh01", "sh01__t")
    r = _dogrulayici.kesilemez_an(film, sure=lambda _: 5.0)
    assert r["durum"] == "kaldi" and "işaret" in r["neden"]


def test_ansiz_ve_kesilemezsiz_film_uygulanmaz(tmp_path):
    film = _film(tmp_path, shots=[{"id": "sh01", "niyet": {"plan_turu": "darbe", "kesilemez": False}}])
    _take_ekle(film, "sh01", "sh01__t")
    assert _dogrulayici.kesilemez_an(film, sure=lambda _: 5.0)["durum"] == "uygulanmaz"


# ---------------------------------------------------------------- genel

def test_calistir_cokeni_kaldi_degil_hata_olarak_dondurur(tmp_path, monkeypatch):
    film = _film(tmp_path)
    monkeypatch.setitem(_dogrulayici.DOGRULAYICILAR, "patlak", lambda f: 1 / 0)
    r = _dogrulayici.calistir(film, ["patlak", "gercek_boy"])
    assert r["patlak"]["durum"] == "hata" and "division" in r["patlak"]["neden"]
    assert r["gercek_boy"]["durum"] == "uygulanmaz"


def test_dogrulayicilar_dosya_yazmaz(tmp_path):
    film = _film(tmp_path, shots=[_plan("sh01", 2.0)], objects={"k": {"glb": "x.glb"}})
    _take_ekle(film, "sh01", "sh01__t")
    once = {p: p.stat().st_mtime_ns for p in film.rglob("*")}
    _dogrulayici.calistir(film, ["gercek_boy", "tek_kimlik"])
    _dogrulayici.kesilemez_an(film, sure=lambda _: 5.0)
    _dogrulayici.take_gorunur(film, olc=_kare(90, 20))
    assert {p: p.stat().st_mtime_ns for p in film.rglob("*")} == once

"""Faz 3: teknik kartlarin kodla uygulanmasi. Kart kavramlari kodla denetlenir (kart_eksik, yumusak kural) ve ikinci
turda da eksikse kartin istem parcasi ilgili bolume kodla eklenir. Varsayilan kapali (FF_TEKNIK_KART_KOD)."""
import copy
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _prompt_denetim as pd  # noqa: E402
import _prompt_zengin as pz  # noqa: E402
import _teknik_kart as tk  # noqa: E402
from test_prompt_zengin import BOLUMLER, _film, _plan, _yanit  # noqa: E402

BOLUMLER_SECIM = {"camera_motion", "lighting_atmosphere", "kadraj"}


def test_kontrol_dosyasi_tutarli():
    kontroller = tk.kontrolleri_yukle()
    kartlar = {k["id"]: k for k in tk.kartlari_yukle()}
    assert len(kontroller) >= 30
    for kimlik, liste in kontroller.items():
        assert kimlik in kartlar, kimlik
        assert liste
        for k in liste:
            assert k["bolum"] in BOLUMLER_SECIM
            re.compile(k["desen"])
            assert len(k["mesaj"]) >= 40 and "—" not in k["mesaj"]


def test_her_kartin_kendi_istem_parcasi_kendi_kontrolunu_gecer():
    kartlar = {k["id"]: k for k in tk.kartlari_yukle()}
    for kimlik, liste in tk.kontrolleri_yukle().items():
        parca = kartlar[kimlik]["istem_parcasi"]
        for k in liste:
            assert re.search(k["desen"], parca, re.IGNORECASE), f"{kimlik}: parca kendi kontrolunu gecmiyor"


def test_kod_kimlikleri_ortam_degerleri(monkeypatch):
    plan = {"move": "slow push-in", "size": "Close-up", "angle": "low angle", "lighting": "low-key, rim light"}
    monkeypatch.delenv("FF_TEKNIK_KART_KOD", raising=False)
    assert tk.kod_kimlikleri(plan, None) == []
    assert tk.kod_kimlikleri(plan, None, "0") == []
    assert tk.kod_kimlikleri(plan, None, "2") == tk.sec(plan, None, 2)
    monkeypatch.setenv("FF_TEKNIK_KART_KOD", "5")
    assert tk.kod_kimlikleri(plan, None) == tk.sec(plan, None, 5)


def test_eksik_kontroller_dusen_kavrami_bildirir():
    bol = {"camera_motion": "The camera moves toward the subject.", "lighting_atmosphere": "Dim."}
    hatalar = tk.eksik_kontroller(bol, ["kamera-dolly-yaklasma"])
    assert [h["kural"] for h in hatalar] == ["kart_eksik"]
    assert "parallax" in hatalar[0]["mesaj"] and "camera_motion" in hatalar[0]["mesaj"]


def test_eksik_kontroller_kavram_varsa_bos():
    bol = {"camera_motion": "A slow dolly with strong parallax between the foreground crates and the far wall."}
    assert tk.eksik_kontroller(bol, ["kamera-dolly-yaklasma"]) == []


def test_eksik_kontroller_kontrolsuz_ya_da_bilinmeyen_kart_sessiz():
    assert tk.eksik_kontroller({"camera_motion": "x"}, ["tur-film-noir", "yok-boyle-kart"]) == []


def test_kart_eksik_yumusak_kuraldir():
    assert pd.yalniz_yumusak([{"kural": "kart_eksik", "mesaj": "x"}])
    assert "kart" in pd.tr_ozet([{"kural": "kart_eksik", "mesaj": "x"}]).lower()


def test_tamamla_eksik_parcayi_dogru_bolume_ekler_ve_girdiyi_degistirmez():
    bol = {"camera_motion": "The camera moves toward the subject.", "lighting_atmosphere": "Dim lantern light."}
    kopya = copy.deepcopy(bol)
    yeni, eklenen = tk.tamamla(bol, ["kamera-dolly-yaklasma"])
    assert bol == kopya
    assert eklenen == ["kamera-dolly-yaklasma"]
    assert yeni["camera_motion"].startswith("The camera moves toward the subject.")
    assert "parallax" in yeni["camera_motion"] and yeni["lighting_atmosphere"] == bol["lighting_atmosphere"]


def test_tamamla_kavram_varsa_dokunmaz():
    bol = {"camera_motion": "A dolly with clear parallax between foreground and wall."}
    yeni, eklenen = tk.tamamla(bol, ["kamera-dolly-yaklasma"])
    assert yeni == bol and eklenen == []


def test_tamamla_denetim_korumasi_yeni_sert_hata_cikarsa_geri_alir():
    bol = {"camera_motion": "The camera moves toward the subject."}
    yeni, eklenen = tk.tamamla(bol, ["kamera-dolly-yaklasma"], denetle=lambda b: {"kamera_celiski"} if "parallax" in b["camera_motion"] else set())
    assert yeni == bol and eklenen == []


def test_tamamla_ayni_bolume_birden_cok_parca_ve_isik_bolumu():
    bol = {"camera_motion": "Camera moves.", "lighting_atmosphere": "Dim room."}
    yeni, eklenen = tk.tamamla(bol, ["kamera-dolly-yaklasma", "isik-arka-isik"])
    assert set(eklenen) == {"kamera-dolly-yaklasma", "isik-arka-isik"}
    assert "parallax" in yeni["camera_motion"] and "behind" in yeni["lighting_atmosphere"].lower()


# ---------------------------------------------------------------- _prompt_zengin baglantisi

def test_kapaliyken_girdide_teknik_kod_yok_ve_imza_ayni(tmp_path, monkeypatch):
    film = _film(tmp_path)
    plan = _plan(film)
    monkeypatch.delenv("FF_TEKNIK_KART_KOD", raising=False)
    monkeypatch.delenv("FF_TEKNIK_KART", raising=False)
    kapali = pz.girdi_kur(film, plan)
    assert "teknik_kod" not in kapali
    monkeypatch.setenv("FF_TEKNIK_KART_KOD", "2")
    acik = pz.girdi_kur(film, plan)
    assert acik["teknik_kod"] and pz.girdi_imzasi(acik) != pz.girdi_imzasi(kapali)


def test_uret_eksik_kavrami_koda_ekler_ve_uyari_yazar(tmp_path, monkeypatch):
    film = _film(tmp_path)
    monkeypatch.delenv("FF_TEKNIK_KART", raising=False)
    monkeypatch.setenv("FF_TEKNIK_KART_KOD", "2")
    cagrilar = []

    def gonder(govde):
        cagrilar.append(govde)
        return _yanit()

    kayit = pz.uret(film, "sc01_sh01", gonder=gonder)
    assert "parallax" in kayit["metin"].lower()
    assert any("kart" in u.lower() for u in kayit["uyarilar"])
    assert len(cagrilar) == 2  # kart_eksik ilk turda geri bildirim verdi


def test_uret_kapaliyken_metin_degismez(tmp_path, monkeypatch):
    film = _film(tmp_path)
    monkeypatch.delenv("FF_TEKNIK_KART_KOD", raising=False)
    monkeypatch.delenv("FF_TEKNIK_KART", raising=False)
    kayit = pz.uret(film, "sc01_sh01", gonder=lambda g: _yanit())
    assert "parallax" not in kayit["metin"].lower()

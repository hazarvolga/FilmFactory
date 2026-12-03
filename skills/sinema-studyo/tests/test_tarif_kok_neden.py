"""Omurga A2b: kalyon denemesinde gorulen istem kok nedenleri (_tarif.varsayilan_niyet_karti).

K21/K14: 'Simsegin Isiginda ... gemiyi aydinlatmakta' fener sablonunu tetiklemez.
K20: ayni varligin iki kaydi (amat_kalyonu, amat) ozne ile hedef olamaz.
K19: niyet alanlari sozcuk ortasinda kesilmez.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _tarif  # noqa: E402

KALYON_SOZ = ("17. yüzyıl Osmanlı kalyonu AMAT, üç direkli ve kara katranlı meşe gövdeli yapısıyla, fırtınalı açık "
              "denizlerde devasa dalgaların arasında dimdik ayakta durmaya çalışarak ilerlemektedir. Şimşekler ara sıra "
              "çakarak gemiyi aydınlatmakta ve köpüklü dalgalar güverteye çarpmaktadır.")
CONT = {
    "objects": {
        "amat_kalyonu": {"description": "Three-masted galleon, oak hull tarred, 58-gun warship"},
        "amat": {"description": "AMAT"},
    },
    "locations": {"firtinali_acik_deniz": {"description": "Stormy open sea with towering waves"}},
}


def _kart(soz=KALYON_SOZ, props=("amat_kalyonu", "amat"), baslik="Şimşeğin Işığında"):
    shot = {"id": "sc01_sh01", "size": "Wide shot", "location": "firtinali_acik_deniz", "props": list(props)}
    return _tarif.varsayilan_niyet_karti(shot, sahne={"baslik": baslik}, cont=CONT, soz=soz)


def test_simsek_isigi_fener_sablonunu_tetiklemez():
    eylem = _kart()["en"]["eylem"].lower()
    assert "beam" not in eylem and "foggy" not in eylem
    assert "lightning" in eylem or "waves" in eylem


def test_gercek_fener_sablonu_korunur():
    eylem = _tarif._fiziksel_eylem_coz("Taş deniz fenerinin sarı ışığı ağır ağır dönerek dalgaları aydınlatıyor.", "duragan")
    assert "beam" in eylem and "rotates" in eylem


def test_isik_huzmesi_kelimesi_tek_basina_fener_degildir():
    assert "beam" not in _tarif._fiziksel_eylem_coz("Gün ışığı odayı yavaşça aydınlatıyor.", "duragan")


def test_ayni_varligin_iki_kaydi_ozne_ve_hedef_olamaz():
    en = _kart()["en"]
    assert en["hedef"] == ""
    assert "spatial tension" not in en["baslangic"]
    assert en["baslangic"].count("AMAT") <= 1


def test_ayri_iki_nesne_hedef_kalir():
    cont = {**CONT, "objects": {**CONT["objects"], "sandal": {"description": "small wooden rowboat"}}}
    shot = {"id": "s", "location": "firtinali_acik_deniz", "props": ["amat_kalyonu", "sandal"]}
    en = _tarif.varsayilan_niyet_karti(shot, sahne={}, cont=cont, soz="Kalyon sandala yaklaşır.")["en"]
    assert en["hedef"] == "small wooden rowboat"


def test_niyet_alanlari_sozcuk_ortasinda_kesilmez():
    kart = _kart()
    for alan in ("ne", "baslangic"):
        metin = kart[alan]
        assert len(metin) <= 160
        assert KALYON_SOZ.startswith(metin.rstrip(" .…"))
        sonraki = KALYON_SOZ[len(metin.rstrip(" .…")):][:1]
        assert sonraki in ("", " ", ",", "."), (alan, metin)


# ---------------------------------------------------------------- K10: mekan plakasi nesnesiz

import argparse  # noqa: E402
import json  # noqa: E402

import gorsel  # noqa: E402

MEKAN_CONT = {
    "locations": {"acik_deniz": {"description": "endless stormy sea horizon, dark churning water"},
                  "guverte": {"description": "open main deck of a wooden galleon with masts and ropes"}},
    "objects": {"amat_kalyonu": {"description": "Three-masted galleon, oak hull tarred, 58-gun warship"},
                "fener": {"description": "old stone lighthouse"}},
}


def _mekan_istemi(tmp_path, monkeypatch, ad):
    film = tmp_path / "film"
    (film / "03_previz").mkdir(parents=True)
    (film / "00_brief").mkdir()
    (film / "continuity.json").write_text(json.dumps(MEKAN_CONT), encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": []}), encoding="utf-8")
    monkeypatch.setattr(gorsel._ortak, "film_yolu", lambda f: film)
    monkeypatch.setattr(gorsel._ortak, "ayarlar", lambda: {})
    yakala = []
    monkeypatch.setattr(gorsel, "calistir_motor", lambda islem, prompt, *a, **kw: yakala.append((prompt, a[-1])))
    gorsel.k_mekan(argparse.Namespace(film=str(film), ad=ad, tarif=None, kaynak=None, aday=1, seed=42,
                                      dry_run=False, negatif="", yol="otomatik"))
    return yakala[0]


def test_mekan_plakasi_hikayenin_nesnelerini_dislar(tmp_path, monkeypatch):
    prompt, neg = _mekan_istemi(tmp_path, monkeypatch, "acik_deniz")
    assert "galleon" in neg and "ship" in neg and "lighthouse" in neg
    assert "composited" in prompt and "galleon" in prompt.split("Empty establishing plate of")[1]


def test_mekanin_kendi_tarifindeki_nesne_dislanmaz(tmp_path, monkeypatch):
    """Guverte bir kalyonun ustundedir: 'galleon' bu mekanin parcasi, negatife girmez."""
    prompt, neg = _mekan_istemi(tmp_path, monkeypatch, "guverte")
    assert "galleon" not in neg and "lighthouse" in neg


# ---------------------------------------------------------------- K13: plan olcegi anlatimdan

import _senaryo  # noqa: E402

SAHNE_METNI = ("Kalyon fırtınada ilerler, köpüklü dalgalar güverteye çarpmaktadır. Bu mücadele önce uzaktan geniş bir "
               "perspektifle, ardından pruvaya yakın detaylarla gösterilir.")


def test_acik_olcek_sozcugu_darbe_tahminini_ezer():
    sahne = {"baslik": "Fırtına", "olay": "Dalgalar gövdeye çarpar; uzaktan geniş bir planla görülür."}
    assert _senaryo.sahne_kapsama(sahne, 0, 2)["size"] == "Wide shot"


def test_once_genis_ardindan_yakin_sirasi_planlara_dagitilir():
    s1, s2 = {"baslik": "A", "olay": SAHNE_METNI}, {"baslik": "B", "olay": SAHNE_METNI}
    k1 = _senaryo.sahne_kapsama(s1, 0, 2, olcek_sirasi=0)
    k2 = _senaryo.sahne_kapsama(s2, 1, 2, onceki_size=k1["size"], olcek_sirasi=1)
    assert k1["size"] == "Wide shot"
    assert k2["size"] == "Close-up"


def test_acik_olcek_yoksa_eski_davranis_surer():
    sahne = {"baslik": "Saldırı", "olay": "Kurt avına saldırır."}
    assert _senaryo.sahne_kapsama(sahne, 0, 2)["size"] == "Close-up"

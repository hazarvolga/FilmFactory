"""Kilitli karakter sayfasi asagi akisi (Faz C3): kare, glb ve blender_kopru birlesik sayfayi degil on/yuz panelini alir;
onayla sayfayi dogrular. `__kart__` davranisi degismez. Gercek model calismaz."""
import argparse
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _karakter_sayfa as ks  # noqa: E402
import _referans  # noqa: E402
import blender_kopru  # noqa: E402
import gorsel  # noqa: E402

SAYFA_REL = "01_bible/referans/karakter/ayse__sayfa__s42.png"


def _sayfa_kur(film, kimlik="ayse", eksik=None):
    kok = film / "01_bible" / "referans" / "karakter"
    kl = kok / "ayse__sayfa__s42"
    kl.mkdir(parents=True)
    paneller = {}
    for p in ks.PANELLER:
        if p == eksik:
            continue
        (kl / f"{p}.png").write_bytes(f"panel-{p}".encode())
        paneller[p] = {"dosya": f"{p}.png", "kaynak": "edit", "seed": 1, "girdiler": []}
    veri = ks.sayfa_json_kur(kimlik=kimlik, tur="insan", seed=42, yol="flux", yol_neden="t", tarif="a woman",
                             paneller=paneller, prop_kaynak="kostum")
    (kl / "sayfa.json").write_text(json.dumps(veri), encoding="utf-8")
    (kok / "ayse__sayfa__s42.png").write_bytes(b"birlesik")
    return kl, kok / "ayse__sayfa__s42.png"


def test_pano_mi():
    assert _referans.pano_mi("ayse__sayfa__s42.png") and _referans.pano_mi("ayse__kart__s42.png")
    assert _referans.pano_mi("tablet__gorunum__s1.png") and not _referans.pano_mi("ayse__foto__1.png")


def test_tek_gorunum_sayfada_on_paneli(tmp_path):
    kl, png = _sayfa_kur(tmp_path)
    tek = _referans.tek_gorunum(png)
    assert tek == kl / "ayse__sayfa__s42__tek.png" and tek.read_bytes() == b"panel-on"
    assert _referans.tek_gorunum(png) == tek                     # onbellek
    assert _referans.tek_gorunum(tek) == tek
    (kl / "on.png").write_bytes(b"panel-on-2")
    import os
    os.utime(kl / "on.png", (tek.stat().st_mtime + 5,) * 2)
    assert _referans.tek_gorunum(png).read_bytes() == b"panel-on-2"


def test_yuz_kirp_sayfada_yuz_paneli(tmp_path):
    kl, png = _sayfa_kur(tmp_path)
    yuz = _referans.yuz_kirp(png)
    assert yuz == kl / "ayse__sayfa__s42__yuz.png" and yuz.read_bytes() == b"panel-yuz_on"


def _kare_filmi(tmp_path, size="MS"):
    film = tmp_path / "f"
    (film / "03_previz").mkdir(parents=True)
    _sayfa_kur(film)
    (film / "continuity.json").write_text(json.dumps({
        "characters": {"ayse": {"description": "a woman", "ref": SAYFA_REL}}}), encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": [
        {"id": "sc01_sh01", "characters": ["ayse"], "size": size, "action": "stands"}]}), encoding="utf-8")
    return film


@pytest.mark.parametrize("size,sonek,rol", [("MS", "__tek", "identity reference"),
                                            ("CU", "__yuz", "close-up face identity reference")])
def test_k_kare_sayfa_referansi_tek_goruntu(tmp_path, monkeypatch, size, sonek, rol):
    film = _kare_filmi(tmp_path, size)
    gorulen = []
    monkeypatch.setattr(gorsel, "_kare_uret", lambda a, out, sahne, seed, ref, *r, **k: gorulen.append((ref, k)))
    ns = argparse.Namespace(film=str(film), shot="sc01_sh01", aday=1, seed=42, mod="foto", hangi="baslangic", dry_run=False)
    gorsel.k_kare(ns)
    (refler, adlar, *_), kw = gorulen[0]
    assert len(refler) == 1 and Path(refler[0]).stem.endswith(sonek)
    assert Path(refler[0]).name != "ayse__sayfa__s42.png"
    assert kw["coklu_pano"] is False and rol in adlar[0]


def test_blender_kopru_sayfa_kirpilir_kart_aynen(tmp_path):
    film = tmp_path
    kl, png = _sayfa_kur(film)
    kart = film / "01_bible" / "referans" / "karakter" / "bob__kart__s42.png"
    kart.write_bytes(b"kart")
    cont = {"characters": {"ayse": {"ref": SAYFA_REL}, "bob": {"ref": str(kart.relative_to(film))}}}
    refs = blender_kopru._sureklilik_refleri(film, {"characters": ["ayse", "bob"]}, cont)
    assert refs[0] == (kl / "ayse__sayfa__s42__tek.png").resolve()
    assert refs[1] == kart.resolve()


def _onayla(film, dosya):
    return argparse.Namespace(film=str(film), karakter="ayse", mekan=None, nesne=None, saat=None, dosya=dosya,
                              kaynak="yonetmen", stres=None)


@pytest.mark.parametrize("bozuk", [{"eksik": "goz"}, {"kimlik": "bob"}])
def test_onayla_bozuk_sayfa_reddedilir(tmp_path, monkeypatch, bozuk):
    film = tmp_path / "f"
    film.mkdir()
    _sayfa_kur(film, **bozuk)
    once = json.dumps({"characters": {"ayse": {"description": "a woman"}}})
    (film / "continuity.json").write_text(once, encoding="utf-8")
    monkeypatch.setattr(gorsel._ortak, "film_yolu", lambda f: film)
    with pytest.raises(SystemExit):
        gorsel.k_onayla(_onayla(film, SAYFA_REL))
    assert (film / "continuity.json").read_text(encoding="utf-8") == once


def test_onayla_sayfa_ref_yazar_yeni_alan_yok(tmp_path, monkeypatch):
    film = tmp_path / "f"
    film.mkdir()
    _sayfa_kur(film)
    (film / "continuity.json").write_text(json.dumps({"characters": {"ayse": {"description": "a woman"}}}), encoding="utf-8")
    monkeypatch.setattr(gorsel._ortak, "film_yolu", lambda f: film)
    gorsel.k_onayla(_onayla(film, SAYFA_REL))
    kayit = json.loads((film / "continuity.json").read_text(encoding="utf-8"))["characters"]["ayse"]
    assert kayit == {"description": "a woman", "ref": SAYFA_REL, "kaynak": "yonetmen"}


def test_onayla_sayfa_yalniz_karakterde(tmp_path, monkeypatch):
    film = tmp_path / "f"
    film.mkdir()
    _sayfa_kur(film)
    (film / "continuity.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(gorsel._ortak, "film_yolu", lambda f: film)
    ns = _onayla(film, SAYFA_REL)
    ns.karakter, ns.mekan = None, "oda"
    with pytest.raises(SystemExit):
        gorsel.k_onayla(ns)


def test_revize_sayfa_reddedilir(tmp_path, monkeypatch):
    """I2: birlesik sayfa butun halde edit'e gitmez; panel duzeltmesi `sayfa-panel` ile yapilir."""
    film = tmp_path / "f"
    film.mkdir()
    _, png = _sayfa_kur(film)
    (film / "continuity.json").write_text(json.dumps({"characters": {"ayse": {"description": "a woman"}}}), encoding="utf-8")
    monkeypatch.setattr(gorsel._ortak, "film_yolu", lambda f: film)
    cagri = []
    monkeypatch.setattr(gorsel, "calistir_motor", lambda *x, **k: cagri.append(x))
    ns = argparse.Namespace(film=str(film), karakter="ayse", mekan=None, nesne=None, saat=None, dosya=str(png),
                            talimat="make it red", seed=1, dry_run=False, foto=False, cerrahi=False)
    with pytest.raises(SystemExit):
        gorsel.k_revize(ns)
    assert cagri == []


def test_meshy_sayfada_onden_panel_gider(tmp_path, monkeypatch):
    """I3: Meshy bulut 3B yolu kilitli sayfayi butun halde gondermez; kart da ilk gorunumuyle gider."""
    import bulut_motor
    film = tmp_path / "f"
    film.mkdir()
    kl, _ = _sayfa_kur(film)
    (film / "continuity.json").write_text(json.dumps({"characters": {"ayse": {"ref": SAYFA_REL}}}), encoding="utf-8")
    giden = []
    monkeypatch.setattr(bulut_motor, "anahtar_oku", lambda p: "k")
    monkeypatch.setattr(bulut_motor, "_gorsel_base64", lambda yol: (giden.append(Path(yol)), ("image/png", "eA=="))[1])
    monkeypatch.setattr(bulut_motor, "_http_json", lambda *a, **k: (500, {}))
    with pytest.raises(RuntimeError):
        bulut_motor.glb_uret_meshy(film, "ayse", grup="characters")
    assert giden == [kl / "ayse__sayfa__s42__tek.png"]


def test_bozuk_sayfa_yedek_kirpmasi_klasor_icinde(tmp_path, monkeypatch):
    """M1: on.png yoksa yedek kirpma sayfa klasorunun icine yazilir (aday listesine dusmez)."""
    import numpy as np
    kl, png = _sayfa_kur(tmp_path)
    (kl / "on.png").unlink()
    yazilan = []
    monkeypatch.setattr(gorsel, "oku", lambda yol: np.zeros((1488, 2048, 3), dtype=np.uint8))
    monkeypatch.setattr(gorsel, "yaz", lambda d, yol: (yazilan.append((Path(yol), d.shape)), Path(yol).write_bytes(b"k")))
    tek = _referans.tek_gorunum(png)
    assert tek == kl / "ayse__sayfa__s42__tek.png" and yazilan[0][1] == (968, 484, 3)

"""Cevrimdisi calisma: nesne referans hatti (tur tespiti, tarif zenginlestirme, sahne karesi istemi, pilot) ag acmaz.
Soket ve urllib kapatilir; hat ag cagirirsa test duser. Model cagrilari (MLX-Serve) sahte gonderici ile taklit edilir."""
import argparse
import json
import socket
import sys
import urllib.request
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _muhendislik  # noqa: E402
import _sureklilik as su  # noqa: E402
import gorsel  # noqa: E402


@pytest.fixture(autouse=True)
def ag_kapali(monkeypatch):
    def yasak(*a, **k):
        raise AssertionError("cevrimdisi hat ag cagirdi")
    monkeypatch.setattr(socket.socket, "connect", yasak)
    monkeypatch.setattr(socket, "getaddrinfo", yasak)
    monkeypatch.setattr(urllib.request, "urlopen", yasak)


def test_tablo_ve_tur_tespiti_agsiz():
    t = _muhendislik.yukle()
    assert _muhendislik.alt_tur(t, "tasit", "Ottoman galleon")["id"] == "gemi_yelkenli"
    assert su.tur_cikar("", "a black galleon") == "tasit"


def test_zenginlestirme_yalniz_verilen_gondericiyi_kullanir():
    govde = {}

    def gonder(g):
        govde.update(g)
        return {"choices": [{"message": {"content": json.dumps({"tarif": "a long flintlock musket with a blued steel barrel and a walnut stock, a brass lock with hammer and trigger guard, engraved silver inlay and a leather sling"})}}]}

    assert su.zenginlestir("silah", "flintlock musket", tur="silah", gonder=gonder)
    assert govde["messages"]


def test_nesne_referansi_istemi_agsiz(tmp_path, monkeypatch):
    film = tmp_path / "film"
    (film / "03_previz").mkdir(parents=True)
    (film / "continuity.json").write_text(json.dumps({"objects": {"gemi": {"description": "a black galleon", "tur": "tasit"}}}), encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": []}), encoding="utf-8")
    monkeypatch.setattr(gorsel._ortak, "film_yolu", lambda f: film)
    monkeypatch.setattr(gorsel._ortak, "ayarlar", lambda: {})
    yakala = []
    monkeypatch.setattr(gorsel, "calistir_motor", lambda islem, prompt, *a, **k: yakala.append(prompt))
    gorsel.k_nesne(argparse.Namespace(film=str(film), ad="gemi", tarif=None, aday=1, seed=42, dry_run=True, negatif=""))
    assert yakala and yakala[0].startswith("Cinematic film frame of a black galleon")

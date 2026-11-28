"""Yapi karti: secili kaynaktan (gorsel + kunye) 3-8 maddelik Ingilizce, duzenlenebilir yapi karti; istemlere girer."""
import json
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _yapi  # noqa: E402
import gorsel  # noqa: E402

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32


def _gonder(ogeler):
    def gonder(govde):
        icerik = govde["messages"][-1]["content"]
        assert any(p.get("type") == "image_url" for p in icerik)           # kart gorselden okunur
        return {"choices": [{"message": {"content": json.dumps({"ogeler": ogeler})}}]}

    return gonder


OGELER = [{"ad": "masts", "deger": "three masts, square-rigged"},
          {"ad": "hull", "deger": "high stern castle, narrow waterline"},
          {"ad": "guns", "deger": "gun ports along the side"}]


def test_kart_uret_gorselden_ve_kunyeden(tmp_path):
    p = tmp_path / "g.png"
    p.write_bytes(PNG)
    govdeler = []

    def gonder(govde):
        govdeler.append(govde)
        return _gonder(OGELER)(govde)

    kart = _yapi.kart_uret("galyon", "ottoman galleon", {"baslik": "Turkish galleon 1650.jpg", "aciklama": "A galleon"}, p, gonder=gonder)
    assert kart == OGELER
    metin = json.dumps(govdeler[0]["messages"])
    assert "Turkish galleon 1650.jpg" in metin and "ottoman galleon" in metin


def test_kart_dogrula_temizler_ve_sinirlar():
    ham = [{"ad": " Masts ", "deger": "three masts"}, {"ad": "masts", "deger": "dup"}, {"ad": "", "deger": "x"},
           {"ad": "sails", "deger": "üç direk ve yelken"},               # Turkce: istemlere girmez
           {"ad": "a", "deger": "x" * 300}]
    temiz = _yapi.kart_dogrula(ham)
    assert [o["ad"] for o in temiz] == ["masts", "a"]
    assert len(temiz[1]["deger"]) <= _yapi.MAKS_DEGER
    with pytest.raises(ValueError):
        _yapi.kart_dogrula([{"ad": f"k{i}", "deger": "v"} for i in range(_yapi.MAKS_OGE + 1)])
    with pytest.raises(ValueError):
        _yapi.kart_dogrula([])


def test_kart_uret_modelin_bozuk_yanitinda_hata(tmp_path):
    p = tmp_path / "g.png"
    p.write_bytes(PNG)
    with pytest.raises(ValueError):
        _yapi.kart_uret("g", "t", {}, p, gonder=lambda g: {"choices": [{"message": {"content": "not json"}}]})


def test_kart_metni_kisa_ve_sirali():
    m = _yapi.kart_metni(OGELER)
    assert m == "masts: three masts, square-rigged; hull: high stern castle, narrow waterline; guns: gun ports along the side"
    assert len(_yapi.kart_metni([{"ad": f"k{i}", "deger": "v" * 100} for i in range(8)])) <= _yapi.MAKS_METIN


def test_kart_yaz_ve_oku(tmp_path):
    (tmp_path / "continuity.json").write_text(json.dumps({"objects": {"galyon": {"description": "d"}}}), encoding="utf-8")
    _yapi.kart_yaz(tmp_path, "galyon", OGELER, "kaynak")
    c = json.loads((tmp_path / "continuity.json").read_text(encoding="utf-8"))["objects"]["galyon"]
    assert c["yapi_karti"] == {"ogeler": OGELER, "kaynak": "kaynak"} and c["description"] == "d"
    assert _yapi.kart_oku(c) == OGELER and _yapi.kart_oku({}) == []
    with pytest.raises(ValueError):
        _yapi.kart_yaz(tmp_path, "yok", OGELER, "yonetmen")
    with pytest.raises(ValueError):
        _yapi.kart_yaz(tmp_path, "galyon", OGELER, "baska")


def test_keyframe_istemi_yapi_kartini_nesne_adina_ekler(tmp_path, monkeypatch):
    film = tmp_path / "f"
    (film / "03_previz").mkdir(parents=True)
    (film / "01_bible").mkdir()
    (film / "01_bible" / "g.png").write_bytes(PNG)
    (film / "continuity.json").write_text(json.dumps({"objects": {"galyon": {
        "description": "ottoman galleon", "ref": "01_bible/g.png", "yapi_karti": {"ogeler": OGELER, "kaynak": "kaynak"}}}}), encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": [
        {"id": "sc01_sh01", "props": ["galyon"], "action": "sails in a storm"}]}), encoding="utf-8")
    gorulen = []
    monkeypatch.setattr(gorsel, "_kare_uret", lambda a, out, sahne, seed, ref, *r, **k: gorulen.append(ref[1]))
    ns = type("A", (), {"film": str(film), "shot": "sc01_sh01", "aday": 1, "seed": 42, "mod": "foto",
                        "hangi": "baslangic", "dry_run": False})()
    gorsel.k_kare(ns)
    assert "structure: masts: three masts" in gorulen[0][0] and gorulen[0][0].startswith("the object from image 1 (galyon;")

"""Faz D2: kisi kapisinin belirsiz durumu ve plan izi (keyframe_kisi).

Kanit (p3-kuyruk-testi, 2026-12-04): insansiz iskele karesinde tek tamsayi semasi iki seed boyunca "1 kisi" dedi.
Yapilandirilmis tespitte emin olunmayan figur `belirsiz` sayilir; kapi yine kontrol gerekli isaretler ama ek seed denenmez.
"""
import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import _kapi  # noqa: E402
import _referans  # noqa: E402
import gorsel  # noqa: E402
import oto  # noqa: E402
from test_oto_safety_fixes import _make_film  # noqa: E402


@pytest.mark.parametrize("kesin,belirsiz,beklenen,durum", [
    (0, 0, 0, "gecti"), (0, 1, 0, "belirsiz"), (1, 0, 0, "uyusmuyor"), (1, 1, 2, "belirsiz"), (3, 0, 2, "uyusmuyor"),
    (2, 0, 2, "gecti"), (2, 1, 2, "belirsiz"), (0, 1, 2, "uyusmuyor"),
])
def test_kisi_durumu_tablosu(kesin, belirsiz, beklenen, durum):
    assert oto.kisi_durumu(kesin, belirsiz, beklenen) == durum


def _runner(film, denetim_yaniti, rc=0):
    """kare: seed'e gore dosya yazar; denetle: verilen JSON (eski ya da yeni bicim)."""
    kareler = []

    def run(komut, args):
        if komut == "gorsel" and args[0] == "kare":
            seed = args[args.index("--seed") + 1]
            p = film / "03_previz" / "keyframes" / f"{args[args.index('--shot') + 1]}__ref__s{seed}.png"
            p.write_bytes(b"png")
            kareler.append(seed)
            return 0, f"keyframe adayi: {p}\n", ""
        if komut == "gorsel" and args[0] == "denetle":
            return (rc, json.dumps(denetim_yaniti), "") if rc == 0 else (rc, "", "offline")
        return 0, "", ""

    return run, kareler


def _plan(film):
    return json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))["shots"][0]


def test_belirsiz_kare_tek_seed_ve_kontrol_gerekli(tmp_path):
    film = _make_film(tmp_path)
    run, kareler = _runner(film, {"kisi": 0, "belirsiz": 1, "beklenen": 0, "gecti": False})
    uyarilar = []
    assert oto._flux_kare(film, _plan(film), run, [], uyarilar) is True
    assert len(kareler) == 1
    sh = _plan(film)
    assert sh["keyframe_kontrol"] == "gerekli"
    assert sh["keyframe_kisi"] == {"durum": "belirsiz", "bulunan": 0, "belirsiz": 1, "beklenen": 0}
    assert any("kişi sayımı belirsiz (1 net olmayan figür, beklenen 0); kontrol gerekli." in u for u in uyarilar)


def test_uyusmazlik_iki_seed_dener(tmp_path):
    film = _make_film(tmp_path)
    run, kareler = _runner(film, {"kisi": 1})          # eski bicim: belirsiz alani yok
    uyarilar = []
    oto._flux_kare(film, _plan(film), run, [], uyarilar)
    assert len(kareler) == 2
    sh = _plan(film)
    assert sh["keyframe_kontrol"] == "gerekli"
    assert sh["keyframe_kisi"] == {"durum": "uyusmuyor", "bulunan": 1, "belirsiz": 0, "beklenen": 0}
    assert any("1 kisi var, beklenen 0" in u for u in uyarilar)


def test_vlm_yoksa_kisi_izi_vlm_yok(tmp_path):
    film = _make_film(tmp_path)
    run, kareler = _runner(film, None, rc=3)
    oto._flux_kare(film, _plan(film), run, [], [])
    sh = _plan(film)
    assert len(kareler) == 1 and sh["keyframe_kontrol"] == "gerekli"
    assert sh["keyframe_kisi"]["durum"] == "vlm_yok"


def test_gecen_karede_kisi_izi_yok(tmp_path):
    film = _make_film(tmp_path)
    run, _ = _runner(film, {"kisi": 0, "belirsiz": 0})
    oto._flux_kare(film, _plan(film), run, [], [])
    sh = _plan(film)
    assert "keyframe_kontrol" not in sh and "keyframe_kisi" not in sh


def test_kare_bagla_kisi_izini_siler(tmp_path):
    film = _make_film(tmp_path)
    yol = film / "03_previz" / "shotlist.json"
    sl = json.loads(yol.read_text(encoding="utf-8"))
    sl["shots"][0].update(keyframe_kontrol="gerekli", keyframe_denetim={"x": {}},
                          keyframe_kisi={"durum": "uyusmuyor", "bulunan": 1, "belirsiz": 0, "beklenen": 0})
    yol.write_text(json.dumps(sl), encoding="utf-8")
    oto._kare_bagla(film, "sc01_sh01", {"keyframe": "03_previz/keyframes/yeni.png", "keyframe_kaynak": "otomatik"})
    sh = _plan(film)
    assert sh["keyframe"] == "03_previz/keyframes/yeni.png"
    assert not any(k in sh for k in _kapi.KARE_DENETIM_IZLERI)


def test_kare_denetim_izleri_sabiti():
    assert _kapi.KARE_DENETIM_IZLERI == ("keyframe_kontrol", "keyframe_denetim", "keyframe_kisi")


def test_k_denetle_json_belirsiz(tmp_path, monkeypatch, capsys):
    png = tmp_path / "k.png"
    png.write_bytes(b"png")
    kisiler = [{"konum": "sol", "boyut": "orta", "net": False}]
    monkeypatch.setattr(_referans, "kisi_tespit", lambda yol, gonder=None: {"kesin": 0, "belirsiz": 1, "kisiler": kisiler})
    monkeypatch.setattr(gorsel, "_vlm_bosalt", lambda: None)
    ns = type("A", (), {"goruntu": str(png), "kisi": 0, "json": True})()
    gorsel.k_denetle(ns)
    j = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert j == {"goruntu": str(png), "kisi": 0, "belirsiz": 1, "kisiler": kisiler, "beklenen": 0, "gecti": False}


def test_k_denetle_json_beklenensiz_gecer(tmp_path, monkeypatch, capsys):
    png = tmp_path / "k.png"
    png.write_bytes(b"png")
    monkeypatch.setattr(_referans, "kisi_tespit", lambda yol, gonder=None: {"kesin": 2, "belirsiz": 1, "kisiler": []})
    monkeypatch.setattr(gorsel, "_vlm_bosalt", lambda: None)
    gorsel.k_denetle(type("A", (), {"goruntu": str(png), "kisi": None, "json": True})())
    assert json.loads(capsys.readouterr().out.strip().splitlines()[-1])["gecti"] is True


# ---------------------------------------------------------------- review M1: kesik (kalabalik) yanit

def test_kisi_durumu_kesik_alt_sinir():
    """Kesik yanitta kesin sayi alt sinirdir: beklenenden fazlaysa uyusmazlik kesin, degilse belirsiz."""
    assert oto.kisi_durumu(0, 1, 2, kesik=True) == "belirsiz"
    assert oto.kisi_durumu(2, 1, 2, kesik=True) == "belirsiz"
    assert oto.kisi_durumu(3, 1, 2, kesik=True) == "uyusmuyor"


def test_kesik_yanit_vlm_yok_degil_belirsiz(tmp_path):
    film = _make_film(tmp_path)
    run, kareler = _runner(film, {"kisi": 0, "belirsiz": 1, "kesik": True, "beklenen": 0, "gecti": False})
    uyarilar = []
    oto._flux_kare(film, _plan(film), run, [], uyarilar)
    sh = _plan(film)
    assert len(kareler) == 1 and sh["keyframe_kontrol"] == "gerekli"
    assert sh["keyframe_kisi"] == {"durum": "belirsiz", "bulunan": 0, "belirsiz": 1, "beklenen": 0, "kesik": True}
    assert not any("Görü modeli yanıt vermedi" in u for u in uyarilar)
    assert any("kalabalık" in u for u in uyarilar)


def test_k_denetle_json_kesik(tmp_path, monkeypatch, capsys):
    png = tmp_path / "k.png"
    png.write_bytes(b"png")
    monkeypatch.setattr(_referans, "kisi_tespit",
                        lambda yol, gonder=None: {"kesin": 2, "belirsiz": 1, "kisiler": [], "kesik": True})
    monkeypatch.setattr(gorsel, "_vlm_bosalt", lambda: None)
    gorsel.k_denetle(type("A", (), {"goruntu": str(png), "kisi": None, "json": True})())
    j = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert j["kesik"] is True and j["gecti"] is False


def test_kesik_kisi_nedeni_metni():
    import _pilot_kare
    shot = {"keyframe_kontrol": "gerekli",
            "keyframe_kisi": {"durum": "belirsiz", "bulunan": 3, "belirsiz": 1, "beklenen": 5, "kesik": True}}
    n = _pilot_kare.kare_nedenleri(shot)
    assert n == [{"tur": "belirsiz", "metin": "Kişi sayımı belirsiz: kare kalabalık, sayım tamamlanamadı (en az 3 net kişi)."}]
    shot["keyframe_kisi"] = {"durum": "uyusmuyor", "bulunan": 9, "belirsiz": 1, "beklenen": 2, "kesik": True}
    assert _pilot_kare.kare_nedenleri(shot)[0] == {"tur": "kisi", "metin": "Karede en az 9 kişi görüldü, plan 2 bekliyor."}

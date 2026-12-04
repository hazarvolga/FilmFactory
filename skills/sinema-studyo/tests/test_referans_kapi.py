"""Keyframe yapisal cozumu: tek acili referans + yerel goru modeliyle kisi kapisi (Faz A.2 sonrasi).

Kanit: 3 gorunumlu karakter panosu referans verilince 8/8 karede ayni kisi ikilendi; istem duzeltmeleri tutarsizdi.
Yerel gemma-4 (vision) 11/11 etiketli karede kisi sayisini dogru verdi [olculdu 2026-11-27].
"""
import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _referans  # noqa: E402
import gorsel  # noqa: E402
import oto  # noqa: E402
from test_oto import _seed_film  # noqa: E402
from test_oto_faz_a import _faz_a_runner, _sl, _yaz_sl  # noqa: E402


def _pano(yol, w=900, h=300, kutular=((100, 200), (400, 500), (700, 800))):
    """Acik gri zemin uzerinde 3 koyu figur (karakter panosu taklidi)."""
    filtre = ",".join(f"drawbox=x={a}:y=40:w={b - a}:h=220:color=0x202020:t=fill" for a, b in kutular)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=0xd0d0d0:s={w}x{h}",
                    "-vf", filtre, "-frames:v", "1", str(yol)], check=True)
    return yol


def test_tek_gorunum_panonun_ilk_figurunu_kirpar(tmp_path):
    pano = _pano(tmp_path / "mimar__kart__s42.png")
    tek = _referans.tek_gorunum(pano)
    assert tek.name == "mimar__kart__s42__tek.png" and tek.exists()
    img = gorsel.oku(tek)
    h, w = img.shape[:2]
    assert h == 300 and 100 <= w < 300                     # ilk figur + pay, ikinci figur yok
    assert (img[:, :, 0] < 80).any()                        # figur kirpilan parcada


def test_tek_gorunum_pano_olmayani_degistirmez(tmp_path):
    foto = _pano(tmp_path / "mimar__foto__1.png")
    assert _referans.tek_gorunum(foto) == foto
    dar = _pano(tmp_path / "x__kart__s1.png", w=300, h=300, kutular=((100, 200),))
    assert _referans.tek_gorunum(dar) == dar               # tek gorunumlu (dar) gorsel kirpilmaz


def test_kare_karakter_ve_nesne_icin_tek_gorunum_verir(tmp_path, monkeypatch):
    film = tmp_path / "f"
    (film / "03_previz").mkdir(parents=True)
    _pano(film / "mimar__kart__s42.png")
    _pano(film / "tablet__gorunum__s42.png")
    _pano(film / "santiye__plaka__s42.png")
    (film / "continuity.json").write_text(json.dumps({
        "characters": {"mimar": {"description": "architect", "ref": "mimar__kart__s42.png"}},
        "objects": {"tablet": {"description": "tablet", "ref": "tablet__gorunum__s42.png"}},
        "locations": {"santiye": {"description": "site", "ref": "santiye__plaka__s42.png"}}}), encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": [
        {"id": "sc01_sh01", "characters": ["mimar"], "props": ["tablet"], "location": "santiye", "action": "walks"}]}),
        encoding="utf-8")
    gorulen = []
    monkeypatch.setattr(gorsel, "_kare_uret", lambda a, out, sahne, seed, ref, *r, **k: gorulen.append(ref[0]))
    ns = type("A", (), {"film": str(film), "shot": "sc01_sh01", "aday": 1, "seed": 42, "mod": "foto",
                        "hangi": "baslangic", "dry_run": False})()
    gorsel.k_kare(ns)
    adlar = [Path(p).name for p in gorulen[0]]
    assert adlar == ["mimar__kart__s42__tek.png", "tablet__gorunum__s42__tek.png", "santiye__plaka__s42.png"]


def _yanit(veri):
    return {"choices": [{"message": {"content": json.dumps(veri)}}]}


def _kisi(boyut, net, konum="merkez"):
    return {"konum": konum, "boyut": boyut, "net": net}


def test_kisi_tespit_bos_liste_sifir(tmp_path):
    png = _pano(tmp_path / "k.png")
    r = _referans.kisi_tespit(png, gonder=lambda g: _yanit({"kisiler": []}))
    assert r == {"kesin": 0, "belirsiz": 0, "kisiler": []}


def test_kisi_tespit_net_olmayan_belirsiz(tmp_path):
    png = _pano(tmp_path / "k.png")
    kisiler = [_kisi("orta", False), _kisi("cok_kucuk", True, "uzak sol")]
    r = _referans.kisi_tespit(png, gonder=lambda g: _yanit({"kisiler": kisiler}))
    assert r["kesin"] == 0 and r["belirsiz"] == 2 and len(r["kisiler"]) == 2


def test_kisi_tespit_net_orta_kesin(tmp_path):
    png = _pano(tmp_path / "k.png")
    r = _referans.kisi_tespit(png, gonder=lambda g: _yanit({"kisiler": [_kisi("orta", True)]}))
    assert r["kesin"] == 1 and r["belirsiz"] == 0


def test_kisi_say_geriye_uyumlu(tmp_path):
    png = _pano(tmp_path / "k.png")
    kisiler = [_kisi("buyuk", True), _kisi("kucuk", True), _kisi("orta", False)]
    sayi = _referans.kisi_say(png, gonder=lambda g: _yanit({"kisiler": kisiler}))
    assert isinstance(sayi, int) and sayi == 2


def test_kisi_istemi_sifiri_ve_dislamayi_soyler(tmp_path):
    png = _pano(tmp_path / "k.png")
    gorulen = {}

    def gonder(govde):
        gorulen.update(govde)
        return _yanit({"kisiler": []})

    _referans.kisi_tespit(png, gonder=gonder)
    istem = _referans.KISI_ISTEM.lower()
    assert "empty list" in istem and "statue" in istem and "reflection" in istem
    js = gorulen["response_format"]["json_schema"]
    assert js["name"] == "kisi_tespit" and js["strict"] is True
    assert gorulen["max_tokens"] == _referans.KISI_MAX_TOKENS >= 600   # review M1: 200 kalabalik karede kesiliyordu
    oge = js["schema"]["properties"]["kisiler"]["items"]
    assert oge["properties"]["boyut"]["enum"] == ["buyuk", "orta", "kucuk", "cok_kucuk"]


def _kesik_yanit(n, kes=30):
    """n kisilik gecerli JSON'u sondan `kes` karakter kirpar (max_tokens dolunca model yaniti yarida kalir)."""
    metin = json.dumps({"kisiler": [_kisi("orta", True, f"konum {i}") for i in range(n)]})
    return {"choices": [{"message": {"content": metin[:-kes]}, "finish_reason": "length"}]}


def test_kisi_tespit_kesik_yanit_belirsiz_sayilir(tmp_path):
    """Review M1: 9 kisilik yanit yarida kesilir -> vlm_yok degil; tam ogeler sayilir, kalan belirsiz, kesik isaretli."""
    png = _pano(tmp_path / "k.png")
    r = _referans.kisi_tespit(png, gonder=lambda g: _kesik_yanit(9))
    assert r["kesik"] is True
    assert r["kesin"] == 8 and r["belirsiz"] == 1 and len(r["kisiler"]) == 8


def test_kisi_tespit_cozulemeyen_yanit_belirsiz(tmp_path):
    png = _pano(tmp_path / "k.png")
    r = _referans.kisi_tespit(png, gonder=lambda g: {"choices": [{"message": {"content": "{\"kisiler\": [{\"konum"}}]})
    assert r == {"kesin": 0, "belirsiz": 1, "kisiler": [], "kesik": True}


def test_kisi_tespit_tam_yanit_kesik_alani_tasimaz(tmp_path):
    png = _pano(tmp_path / "k.png")
    r = _referans.kisi_tespit(png, gonder=lambda g: _yanit({"kisiler": [_kisi("orta", True)] * 9}))
    assert r["kesin"] == 9 and "kesik" not in r


def test_kisi_tespit_bozuk_yanit(tmp_path):
    png = _pano(tmp_path / "k.png")
    with pytest.raises(ValueError):
        _referans.kisi_tespit(png, gonder=lambda g: _yanit({"kisiler": "x"}))
    with pytest.raises(ValueError):
        _referans.kisi_tespit(png, gonder=lambda g: _yanit({"kisiler": [{"konum": "x", "boyut": "dev", "net": True}]}))


def test_kisi_say_yerel_goru_modeli(tmp_path):
    png = _pano(tmp_path / "k.png")
    gorulen = {}

    def gonder(govde):
        gorulen.update(govde)
        return _yanit({"kisiler": [_kisi("orta", True), _kisi("buyuk", True)]})

    assert _referans.kisi_say(png, gonder=gonder) == 2
    icerik = gorulen["messages"][0]["content"]
    assert any(p.get("type") == "image_url" and p["image_url"]["url"].startswith("data:image/png;base64,") for p in icerik)


def test_denetle_komutu_json(tmp_path, monkeypatch, capsys):
    png = _pano(tmp_path / "k.png")
    monkeypatch.setattr(_referans, "kisi_tespit", lambda yol, gonder=None: {"kesin": 2, "belirsiz": 0, "kisiler": []})
    monkeypatch.setattr(gorsel, "_vlm_bosalt", lambda: None)
    ns = type("A", (), {"goruntu": str(png), "kisi": 1, "json": True})()
    gorsel.k_denetle(ns)
    j = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert j == {"goruntu": str(png), "kisi": 2, "belirsiz": 0, "kisiler": [], "beklenen": 1, "gecti": False}


def _kapi_runner(film, sayimlar):
    """kare: seed'e gore dosya; denetle: sirayla verilen kisi sayilari."""
    temel, calls, _ = _faz_a_runner(film)
    sira = list(sayimlar)

    def run(komut, args):
        if komut == "gorsel" and args[0] == "kare":
            calls.append((komut, list(args)))
            sid, seed = args[args.index("--shot") + 1], args[args.index("--seed") + 1] if "--seed" in args else "42"
            p = film / "03_previz" / "keyframes" / f"{sid}__ref__s{seed}.png"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b"png")
            return 0, f"keyframe adayi: {p}", ""
        if komut == "gorsel" and args[0] == "denetle":
            calls.append((komut, list(args)))
            k = sira.pop(0)
            beklenen = int(args[args.index("--kisi") + 1])
            return 0, json.dumps({"goruntu": args[1], "kisi": k, "beklenen": beklenen, "gecti": k == beklenen}), ""
        return temel(komut, args)

    return run, calls


PLAN = [{"id": "sc01_sh01", "engine": "h3", "taslak": True, "characters": ["mimar"], "notes_tr": "x", "niyet": {"soz": "x"}}]


def test_pilot_kisi_kapisi_ikilenen_kareyi_yeniden_uretir(tmp_path):
    film = _seed_film(tmp_path)
    _yaz_sl(film, PLAN)
    run, calls = _kapi_runner(film, [2, 1])
    uyarilar = []
    assert oto._durak1_adim_yurut(film, "keyframes", "bekliyor", run, [], uyarilar) is None
    s1, s2 = oto._plan_seedleri(film, "sc01_sh01")
    kareler = [a for k, a in calls if k == "gorsel" and a[0] == "kare"]
    assert len(kareler) == 2 and kareler[1][kareler[1].index("--seed") + 1] == s2
    sh = _sl(film)["shots"][0]
    assert sh["keyframe"] == f"03_previz/keyframes/sc01_sh01__ref__s{s2}.png"
    assert "keyframe_kontrol" not in sh and not uyarilar


def test_pilot_kisi_kapisi_iki_kez_gecemezse_uyarir(tmp_path):
    film = _seed_film(tmp_path)
    _yaz_sl(film, PLAN)
    run, _ = _kapi_runner(film, [2, 3])
    uyarilar = []
    oto._durak1_adim_yurut(film, "keyframes", "bekliyor", run, [], uyarilar)
    s1, _ = oto._plan_seedleri(film, "sc01_sh01")
    sh = _sl(film)["shots"][0]
    assert sh["keyframe"] == f"03_previz/keyframes/sc01_sh01__ref__s{s1}.png"   # en yakin sayim (2) secildi
    assert sh["keyframe_kontrol"] == "gerekli"
    assert any("sc01_sh01" in u and "2 kisi" in u and "beklenen 1" in u for u in uyarilar)


def test_pilot_karaktersiz_planda_sifir_insan_kapisi_calisir(tmp_path):
    film = _seed_film(tmp_path)
    _yaz_sl(film, [{**PLAN[0], "characters": []}])
    run, calls = _kapi_runner(film, [0])
    uyarilar = []
    oto._durak1_adim_yurut(film, "keyframes", "bekliyor", run, [], uyarilar)
    denetle = [a for k, a in calls if k == "gorsel" and a[0] == "denetle"]
    assert len(denetle) == 1 and denetle[0][denetle[0].index("--kisi") + 1] == "0"
    assert not uyarilar and "keyframe_kontrol" not in _sl(film)["shots"][0]

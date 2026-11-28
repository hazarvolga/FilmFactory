"""Faz A.2: otomatik onerilerin gorsel kalitesi (gercek deneme bulgulari).

- 5 keyframe ayni cikiyordu: plan taslagi yalniz Turkce not yaziyor, keyframe istemi Ingilizce alanlardan kuruluyor
  -> plan taslagindan sonra her AI plani icin otomatik niyet karti (niyet yaz, kaynak=model).
- Isik referansi deniz kiyisi terasi cikiyordu -> mekan referansi varsa ayni mekan yeniden isiklandirilir.
- Tablet dev kutu, kolon sahnede ayri nesne -> sureklilik onerisinde olcek ve yapi elemani kurali.
"""
import json
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _sureklilik  # noqa: E402
import gorsel  # noqa: E402
import oto  # noqa: E402
from test_oto import _seed_film  # noqa: E402
from test_oto_faz_a import _faz_a_runner, _sl, _yaz_sl  # noqa: E402

PLANLAR = [
    {"id": "sc01_sh01", "engine": "h3", "taslak": True, "notes_tr": "Mimar kolonlarin arasinda yurur."},
    {"id": "sc01_sh02", "engine": "kod", "taslak": True, "notes_tr": "Metraj tablosu."},
    {"id": "sc01_sh03", "engine": "h3", "taslak": True, "notes_tr": "Mimar tableti gosterir.", "niyet": {"soz": "elle"}},
]


def _adim(rapor, aid):
    return next(x for x in rapor["adimlar"] if x["id"] == aid)


def _niyet_runner(film, eksik=False):
    temel, calls, _ = _faz_a_runner(film)

    def run(komut, args):
        if komut == "niyet" and args[0] == "yaz":
            calls.append((komut, list(args)))
            sid = args[2]
            sl = _sl(film)
            sl["shots"] = [{**s, "niyet": {"soz": args[3], "kaynak": "model"}, "start_state": f"state {sid}",
                            "action": f"action {sid}", "size": "medium shot"} if s["id"] == sid else s for s in sl["shots"]]
            (film / "03_previz" / "shotlist.json").write_text(json.dumps(sl), encoding="utf-8")
            return 0, json.dumps({"durum": "eksik" if eksik else "tamam", "soru": "Kamera nereye bakiyor?" if eksik else ""}), ""
        return temel(komut, args)

    return run, calls


def test_sira_niyet_plan_taslagindan_sonra_gorsellerden_once():
    s = list(oto.DURAK1_ADIMLAR)
    assert s.index("plan_taslagi") < s.index("niyet") < s.index("referanslar") < s.index("keyframes")


def test_niyet_durumu_ai_planlarina_bakar(tmp_path):
    film = _seed_film(tmp_path)
    _yaz_sl(film, PLANLAR)
    assert _adim(oto.durum_hesapla(film), "niyet")["durum"] == "bekliyor"
    _yaz_sl(film, [{**p, "niyet": {"soz": "x"}} if p["engine"] == "h3" else p for p in PLANLAR])
    assert _adim(oto.durum_hesapla(film), "niyet")["durum"] == "tamam"


def test_niyet_adimi_karti_olmayan_ai_planlarina_notla_yazar(tmp_path):
    film = _seed_film(tmp_path)
    _yaz_sl(film, PLANLAR)
    run, calls = _niyet_runner(film, eksik=True)
    uyarilar, calistirilan = [], []
    assert oto._durak1_adim_yurut(film, "niyet", "bekliyor", run, calistirilan, uyarilar) is None
    yaz = [a for k, a in calls if k == "niyet"]
    assert [a[2] for a in yaz] == ["sc01_sh01"]               # kod plani ve karti olan plan atlandi
    assert yaz[0][3] == "Mimar kolonlarin arasinda yurur." and "--json" in yaz[0]
    assert any("sc01_sh01" in u and "Kamera" in u for u in uyarilar)   # eksik kartin sorusu kullaniciya gider
    assert _sl(film)["shots"][0]["action"] == "action sc01_sh01"


def test_isik_referansi_mekan_referansindan_turetilir(tmp_path):
    film = _seed_film(tmp_path)
    run, calls, _ = _faz_a_runner(film)
    c = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    c["locations"] = {"santiye": {"description": "construction site"}}
    c["time_of_day"] = {"sabah": {"description": "early morning sun"}}
    (film / "continuity.json").write_text(json.dumps(c), encoding="utf-8")
    _yaz_sl(film, PLANLAR)

    def run_ve_onayla(komut, args):
        rc, out, err = run(komut, args)
        if komut == "gorsel" and args[0] == "onayla" and "--mekan" in args:
            cc = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
            cc["locations"]["santiye"]["ref"] = "01_bible/santiye.png"
            (film / "continuity.json").write_text(json.dumps(cc), encoding="utf-8")
        return rc, out, err

    oto._durak1_adim_yurut(film, "referanslar", "bekliyor", run_ve_onayla, [], [])
    isik = next(a for k, a in calls if k == "gorsel" and a[0] == "isik")
    assert isik[isik.index("--mekan") + 1] == "santiye"


def test_gorsel_isik_mekan_plakasini_yeniden_isiklandirir(tmp_path, monkeypatch):
    film = tmp_path / "f"
    film.mkdir()
    (film / "plaka.png").write_bytes(b"png")
    (film / "continuity.json").write_text(json.dumps({
        "locations": {"santiye": {"description": "construction site", "ref": "plaka.png"}},
        "time_of_day": {"sabah": {"description": "early morning sun"}}}), encoding="utf-8")
    gorulen = []
    monkeypatch.setattr(gorsel, "calistir_motor", lambda islem, prompt, out, *r, **k: gorulen.append((islem, prompt, r)))
    ns = type("A", (), {"film": str(film), "ad": "sabah", "tarif": None, "aday": 1, "seed": 42, "dry_run": False,
                        "negatif": "", "mekan": "santiye"})()
    gorsel.k_isik(ns)
    islem, prompt, r = gorulen[0]
    assert islem == "edit" and "same place" in prompt and "early morning sun" in prompt
    assert any(Path(x).name == "plaka.png" for x in r[3])


def test_sureklilik_istemi_olcek_ve_yapi_elemani_kurali():
    assert "real-world size" in _sureklilik.SISTEM
    assert "columns" in _sureklilik.SISTEM and "belong to the location" in _sureklilik.SISTEM


def test_keyframe_istemi_kisi_sayisini_sabitler(tmp_path, monkeypatch):
    # gercek deneme: 3 gorunumlu karakter panosu referans olunca 8/8 karede ayni kisi iki kez cizildi
    gorulen = []
    monkeypatch.setattr(gorsel, "calistir_motor", lambda islem, prompt, *r, **k: gorulen.append(prompt))
    ns = type("A", (), {"dry_run": False})()
    ref = ([tmp_path / "kart.png"], ["the person from image 1 (mimar; identity reference)"], {}, "", None)
    gorsel._kare_uret(ns, tmp_path / "o.png", "Architect walks", 42, ref, (1344, 768, "photographic film still"), coklu_pano=True)
    assert "Exactly one person" in gorulen[0] and "several angles" in gorulen[0]
    gorulen.clear()
    gorsel._kare_uret(ns, tmp_path / "o.png", "Architect walks", 42, ref, (1344, 768, "photographic film still"))
    assert "Exactly one person" in gorulen[0] and "several angles" not in gorulen[0]
    gorulen.clear()
    ref2 = ([tmp_path / "a.png", tmp_path / "b.png"], ["the person from image 1 (a; x)", "the person from image 2 (b; y)"], {}, "", None)
    gorsel._kare_uret(ns, tmp_path / "o.png", "Two talk", 42, ref2, (1344, 768, "still"))
    assert "Exactly 2 people" in gorulen[0]


def test_keyframe_istemi_nesneyi_gercek_olcekte_ister(tmp_path, monkeypatch):
    # gercek deneme: nesne panosu referans olunca tablet insan boyunda kutu olarak kareye kondu
    gorulen = []
    monkeypatch.setattr(gorsel, "calistir_motor", lambda islem, prompt, *r, **k: gorulen.append(prompt))
    ns = type("A", (), {"dry_run": False})()
    ref = ([tmp_path / "k.png", tmp_path / "t.png"],
           ["the person from image 1 (mimar; identity reference)", "the object from image 2 (tablet; exact shape reference)"],
           {}, "", None)
    gorsel._kare_uret(ns, tmp_path / "o.png", "Architect checks the tablet", 42, ref, (1344, 768, "still"))
    assert "real-world size" in gorulen[0] and "never enlarged" in gorulen[0]

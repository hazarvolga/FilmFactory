"""Faz A: pilot Durak 1 on-produksiyon onerileri (debug raporu kok nedenleri 1-4, 11).

1 sureklilik onerisi senaryodan ONCE; 2 referans onizleme + otomatik on-kilit, keyframe; 3 sablon plan plan sayilmaz;
4 baglanti denetimi gercekten calisir (kayitsiz oge pilotu durdurmaz); 11 anlatim yoksa brief'ten turetilir.
"""
import json
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import oto  # noqa: E402
from test_oto import _mock_runner_for, _seed_film  # noqa: E402

SABLON_PLAN = {"id": "sc01_sh01", "scene": 1, "engine": "h3", "duration_s": 6, "action": "", "purpose": "establish"}


def _adim(rapor, aid):
    return next(x for x in rapor["adimlar"] if x["id"] == aid)


def _sl(film):
    return json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))


def _yaz_sl(film, shots):
    sl = _sl(film)
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({**sl, "shots": shots}), encoding="utf-8")


def _cont(film):
    return json.loads((film / "continuity.json").read_text(encoding="utf-8"))


def _faz_a_runner(film, yeni_oneri_ilk=False):
    """test_oto mock'u + sureklilik / gorsel komutlari."""
    temel, calls = _mock_runner_for(film)
    sayac = {"baglanti": 0}

    def run(komut, args):
        if komut == "hikaye" and args[0] == "sureklilik":
            calls.append((komut, list(args)))
            c = _cont(film)
            c = {**c, "characters": {**(c.get("characters") or {}), "mimar": {"description": "young female architect", "kaynak": "otomatik"}},
                 "objects": {**(c.get("objects") or {}), "tablet": {"description": "rugged tablet", "kaynak": "otomatik"}}}
            (film / "continuity.json").write_text(json.dumps(c), encoding="utf-8")
            return 0, json.dumps({"yazildi": True}), ""
        if komut == "hikaye" and args[0] == "baglanti":
            calls.append((komut, list(args)))
            sayac["baglanti"] += 1
            if yeni_oneri_ilk:
                return 0, json.dumps({"temiz": True, "sorunlar": [], "yeni_oneriler": [{"tur": "nesne", "ad": "kolon"}]}), ""
            return 0, json.dumps({"temiz": True, "sorunlar": [], "yeni_oneriler": []}), ""
        if komut == "hikaye" and args[0] == "plan-taslagi":
            calls.append((komut, list(args)))
            sl = _sl(film)
            sl["shots"] = list(sl["shots"]) + [{"id": "sc01_sh02", "engine": "h3", "duration_s": 3.0, "taslak": True,
                                                "notes_tr": "Mimar tablet ile yurur", "characters": ["mimar"], "props": ["tablet"]}]
            (film / "03_previz" / "shotlist.json").write_text(json.dumps(sl), encoding="utf-8")
            return 0, "ok", ""
        if komut == "gorsel" and args[0] in ("karakter", "mekan", "nesne", "isik"):
            calls.append((komut, list(args)))
            ad = args[args.index("--ad") + 1]
            p = film / "03_previz" / "keyframes" / "_ref" / f"{ad}__aday1.png"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b"png")
            return 0, f"aday: {p}\nSiradaki: ...", ""
        if komut == "gorsel" and args[0] == "onayla":
            calls.append((komut, list(args)))
            c = _cont(film)
            dosya = args[args.index("--dosya") + 1]
            for flag, grp in (("--karakter", "characters"), ("--mekan", "locations"), ("--nesne", "objects"), ("--saat", "time_of_day")):
                if flag in args:
                    kid = args[args.index(flag) + 1]
                    c.setdefault(grp, {}).setdefault(kid, {})["ref"] = dosya
            (film / "continuity.json").write_text(json.dumps(c), encoding="utf-8")
            return 0, "ok", ""
        if komut == "gorsel" and args[0] == "kare":
            calls.append((komut, list(args)))
            sid = args[args.index("--shot") + 1]
            p = film / "03_previz" / "keyframes" / f"{sid}__ref__s42.png"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b"png")
            return 0, f"keyframe adayi: {p}\nAjan kurali: ...", ""
        return temel(komut, args)

    return run, calls, sayac


# ------------------------------------------------------------------ durum olcutleri

def test_sablon_plan_plan_sayilmaz(tmp_path):
    film = _seed_film(tmp_path)
    _yaz_sl(film, [SABLON_PLAN])
    assert _adim(oto.durum_hesapla(film), "plan_taslagi")["durum"] == "bekliyor"
    _yaz_sl(film, [{**SABLON_PLAN, "action": "architect scans columns"}])
    assert _adim(oto.durum_hesapla(film), "plan_taslagi")["durum"] == "tamam"


def test_brief_anlatimsiz_tamam_sayilmaz(tmp_path):
    film = _seed_film(tmp_path)
    (film / "00_brief" / "anlatim.md").unlink(missing_ok=True)
    assert _adim(oto.durum_hesapla(film), "brief")["durum"] == "bekliyor"


def test_baglanti_kisayolu_yok_ama_cekilmis_film_korunur(tmp_path):
    film = _seed_film(tmp_path)
    (film / "02_senaryo" / "senaryo.json").write_text(json.dumps({"sahneler": [{"no": 1, "metin": "x"}]}), encoding="utf-8")
    (film / "02_senaryo" / "hikaye.json").write_text(json.dumps({"senaryo": {"durum": "onayli"}}), encoding="utf-8")
    _yaz_sl(film, [{**SABLON_PLAN, "action": "x"}])
    assert _adim(oto.durum_hesapla(film), "baglanti")["durum"] == "bekliyor"
    (film / "04_cekim").mkdir(parents=True, exist_ok=True)
    (film / "04_cekim" / "take-log.csv").write_text("shot,katman,take,karar\nsc01_sh01,orta,t1,SECILDI\n", encoding="utf-8")
    assert _adim(oto.durum_hesapla(film), "baglanti")["durum"] == "tamam"


def test_durak1_sirasi_sureklilik_senaryo_gecisleri_arasinda_gorseller_tahtadan_once():
    s = list(oto.DURAK1_ADIMLAR)
    assert s.index("sahneler") < s.index("senaryo") < s.index("sureklilik") < s.index("baglanti")
    assert s.index("plan_taslagi") < s.index("referanslar") < s.index("keyframes") < s.index("storyboard_tahta")


def test_anlatim_brieften_turetilir(tmp_path):
    film = _seed_film(tmp_path)
    (film / "00_brief" / "anlatim.md").unlink(missing_ok=True)
    metin = oto._anlatim_turet(film)
    assert "tanitim" in metin
    assert (film / "00_brief" / "anlatim.md").read_text(encoding="utf-8") == metin
    # var olan anlatim ezilmez
    (film / "00_brief" / "anlatim.md").write_text("yonetmenin sozleri", encoding="utf-8")
    assert oto._anlatim_turet(film) == "yonetmenin sozleri"


# ------------------------------------------------------------------ uctan uca Durak 1 (mock)

def test_durak1_oneri_zinciri_onizleme_ve_keyframe(tmp_path, tam_otomatik):
    film = _seed_film(tmp_path)
    _yaz_sl(film, [SABLON_PLAN])
    run, calls, _ = _faz_a_runner(film)

    rc, rapor = oto.baslat(film, durak=1, dry_run=False, calistir=run)
    assert rc == 0, rapor.get("son_hata")
    sira = [(k, a[0]) for k, a in calls]
    assert sira.index(("hikaye", "sahneler")) < sira.index(("hikaye", "sureklilik")) < sira.index(("hikaye", "baglanti"))
    sur = next(a for k, a in calls if k == "hikaye" and a[0] == "sureklilik")
    assert "--yaz" in sur and sur[sur.index("--kaynak") + 1] == "otomatik"

    # sablon plan plan-taslagi'ndan once temizlendi; uretilen plan kaldi
    ids = [s["id"] for s in _sl(film)["shots"]]
    assert ids == ["sc01_sh02"]

    # her kimlik icin 1 aday onizleme + otomatik on-kilit
    gorsel = [a for k, a in calls if k == "gorsel"]
    assert ["karakter", "nesne"] == sorted(a[0] for a in gorsel if a[0] in ("karakter", "nesne", "mekan", "isik"))
    assert all(a[a.index("--aday") + 1] == "1" for a in gorsel if a[0] in ("karakter", "nesne"))
    onay = [a for a in gorsel if a[0] == "onayla"]
    assert {a[a.index("--kaynak") + 1] for a in onay} == {"otomatik"}
    assert any("--karakter" in a and "mimar" in a and "mimar__aday1.png" in a[a.index("--dosya") + 1] for a in onay)

    # keyframe uretildi ve shotlist'e yazildi; storyboard tahtasi keyframe'den sonra
    assert ("gorsel", "kare") in sira and sira.index(("gorsel", "kare")) < sira.index(("storyboard", "tahta"))
    sh = _sl(film)["shots"][0]
    assert sh["keyframe"] == "03_previz/keyframes/sc01_sh02__ref__s42.png"
    assert sh.get("keyframe_kaynak") == "otomatik"
    assert all(x["durum"] == "tamam" for x in rapor["adimlar"] if x["durak"] == 1)


def test_baglanti_kayitsiz_oge_pilotu_durdurmaz(tmp_path, tam_otomatik):
    film = _seed_film(tmp_path)
    run, calls, sayac = _faz_a_runner(film, yeni_oneri_ilk=True)
    rc, rapor = oto.baslat(film, durak=1, dry_run=False, calistir=run)
    assert rc == 0, rapor.get("son_hata")
    # kayitsiz oge icin sureklilik onerisi senaryo baglamiyla bir kez daha calisti
    assert sum(1 for k, a in calls if k == "hikaye" and a[0] == "sureklilik") == 2
    assert any("kayitsiz" in u for u in rapor["uyarilar"])
    assert _adim(rapor, "baglanti")["durum"] == "bekliyor"


def test_adim_tek_adim_yeni_adimlari_da_yurutur(tmp_path):
    film = _seed_film(tmp_path)
    run, calls, _ = _faz_a_runner(film)
    for _ in range(30):
        rc, r = oto.adim(film, onayla=True, otomatik_onay=True, calistir=run)    # acik izin: tek tus otomatik mod
        assert rc == 0, r.get("son_hata")
        if all(x["durum"] == "tamam" for x in r["adimlar"] if x["durak"] == 1):
            break
    assert all(x["durum"] == "tamam" for x in r["adimlar"] if x["durak"] == 1)
    assert any(k == "gorsel" and a[0] == "kare" for k, a in calls)

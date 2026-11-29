"""Gerceklik kritik nesne hatti: tur siniflamasi, pilot kaynak adimi, kaynaktan referans, nesne denetimi, kamera basa.

Kalyon denemesi (27.11): gemi referansi sifirdan cizildigi icin karikatur kopyalandi; kamera cumlesi istemin ortasinda kayboldu.
"""
import argparse
import json
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _referans  # noqa: E402
import _sureklilik  # noqa: E402
import gorsel  # noqa: E402
import oto  # noqa: E402
from test_oto import _seed_film  # noqa: E402
from test_oto_faz_a import _faz_a_runner, _sl, _yaz_sl  # noqa: E402

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32
OGELER = [{"ad": "masts", "deger": "three masts"}, {"ad": "hull", "deger": "high stern castle"}, {"ad": "guns", "deger": "side gun ports"}]
KAYNAK = "01_bible/referans/nesne/galyon__foto__1.jpg"


# ------------------------------------------------------------------ 1. kritik isaretleme
HAM = {"characters": [], "locations": [{"id": "sea", "tarif": "stormy open sea at night"}],
       "objects": [{"id": "galyon", "tarif": "17th century Ottoman galleon", "tur": "tasit"},
                   {"id": "tablet", "tarif": "hand-held rugged tablet", "tur": "urun"},
                   {"id": "x", "tarif": "some odd thing", "tur": "uzayli"},
                   {"id": "eski", "tarif": "old style entry"}],
       "time_of_day": [], "capture_lock": "35mm lens", "grade_lock": "neutral", "plan_baglari": []}


def test_sema_nesne_turu_enumu_ve_istem():
    tur = _sureklilik.SEMA["properties"]["objects"]["items"]["properties"]["tur"]["enum"]
    assert {"tasit", "yapi", "silah", "donem_esya", "urun", "arac_gerec", "diger"} <= set(tur)
    assert _sureklilik.KRITIK_TURLER == {"tasit", "yapi", "silah", "donem_esya"}
    assert "tur" in _sureklilik.SISTEM and "tasit" in _sureklilik.SISTEM


def test_temizle_nesne_turlerini_dogrular():
    r = _sureklilik.temizle(HAM, "brief", set())
    assert r["oneri"]["nesne_turleri"] == {"galyon": "tasit", "tablet": "urun", "x": "diger"}   # tursuz eski kayit eklenmez
    assert set(r["oneri"]["objects"]) == {"galyon", "tablet", "x", "eski"}


def test_yaz_tur_ve_kritik_isaretini_kaydeder_mevcudu_ezmez(tmp_path):
    (tmp_path / "continuity.json").write_text(json.dumps({"objects": {"tablet": {"description": "elle", "tur": "arac_gerec"}}}), encoding="utf-8")
    oneri = _sureklilik.temizle(HAM, "brief", set())["oneri"]
    _sureklilik.yaz(tmp_path, oneri, kaynak="otomatik")
    o = json.loads((tmp_path / "continuity.json").read_text(encoding="utf-8"))["objects"]
    assert o["galyon"] == {"description": "17th century Ottoman galleon", "kaynak": "otomatik", "tur": "tasit",
                           "kritik": True, "kritik_kaynak": "model"}
    assert o["x"]["kritik"] is False and o["x"]["tur"] == "diger"
    assert o["tablet"] == {"description": "elle", "tur": "arac_gerec"}                   # yonetmen kaydi korunur
    assert "tur" not in o["eski"] and "kritik" not in o["eski"]                          # tursuz model ciktisina dokunulmaz


# ------------------------------------------------------------------ kaynak adimi (pilot)
def _kritik_film(tmp_path, **nesne):
    film = _seed_film(tmp_path)
    cont = {"objects": {"galyon": {"description": "ottoman galleon", "kritik": True, "tur": "tasit", **nesne},
                        "tablet": {"description": "tablet", "kritik": False, "tur": "urun"}}}
    (film / "continuity.json").write_text(json.dumps(cont), encoding="utf-8")
    return film


def _cont(film):
    return json.loads((film / "continuity.json").read_text(encoding="utf-8"))["objects"]


def test_adim_sirasi_kaynaklar_niyetten_sonra_referanslardan_once():
    s = list(oto.DURAK1_ADIMLAR)
    assert s.index("niyet") < s.index("kaynaklar") < s.index("referanslar")


def test_kaynaklar_durumu(tmp_path, monkeypatch):
    monkeypatch.setattr(oto._oto_kritik, "kaynak_arama_acik", lambda: True)
    film = _kritik_film(tmp_path)
    ad = lambda f: next(x for x in oto.durum_hesapla(f)["adimlar"] if x["id"] == "kaynaklar")  # noqa: E731
    assert ad(film)["durum"] == "bekliyor"
    c = _cont(film)
    c["galyon"]["kaynak_secili"] = KAYNAK
    (film / "continuity.json").write_text(json.dumps({"objects": c}), encoding="utf-8")
    assert ad(film)["durum"] == "tamam"
    c["galyon"].pop("kaynak_secili")
    c["galyon"]["kaynak_yok"] = "uygun aday bulunamadi"
    (film / "continuity.json").write_text(json.dumps({"objects": c}), encoding="utf-8")
    assert ad(film)["durum"] == "tamam"
    (film / "continuity.json").write_text(json.dumps({"objects": {"tablet": {"description": "t", "kritik": False}}}), encoding="utf-8")
    assert ad(film)["durum"] == "tamam" and "kritik nesne yok" in ad(film)["ozet"].lower()


def _kritik_runner(film, adaylar=True, ag_hata=False, denetim=None):
    temel, calls, _ = _faz_a_runner(film)
    denetim = list(denetim or [])

    def run(komut, args):
        if komut == "gorsel" and args[0] == "kaynak":
            calls.append((komut, list(args)))
            if ag_hata:
                return 3, "", "Commons erisilemedi: offline"
            if not adaylar:
                return 0, json.dumps({"adaylar": [], "en_iyi": None}), ""
            return 0, json.dumps({"adaylar": [{"dosya": KAYNAK, "puan": 8}], "en_iyi": KAYNAK}), ""
        if komut == "gorsel" and args[0] == "kaynak-sec":
            calls.append((komut, list(args)))
            c = _cont(film)
            c["galyon"].update(kaynak_secili=args[args.index("--dosya") + 1], kaynak_secim=args[args.index("--kaynak") + 1],
                               yapi_karti={"ogeler": OGELER, "kaynak": "kaynak"})
            (film / "continuity.json").write_text(json.dumps({"objects": c}), encoding="utf-8")
            return 0, "{}", ""
        if komut == "gorsel" and args[0] == "kare":
            calls.append((komut, list(args)))
            seed = args[args.index("--seed") + 1] if "--seed" in args else "42"
            kare = film / "03_previz" / "keyframes" / f"{args[args.index('--shot') + 1]}__ref__s{seed}.png"
            kare.parent.mkdir(parents=True, exist_ok=True)
            kare.write_bytes(PNG)
            return 0, f"keyframe adayi: {kare}", ""
        if komut == "gorsel" and args[0] == "revize":
            calls.append((komut, list(args)))
            p = film / "01_bible" / "referans" / "nesne" / "galyon__gorunum__f1.png"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(PNG)
            return 0, f"aday: {p}", ""
        if komut == "gorsel" and args[0] == "denetle" and "--kart" in args:
            calls.append((komut, list(args)))
            if denetim is None or not denetim:
                return 0, json.dumps({"nesne": "galyon", "gecti": True, "uyum": 1.0, "maddeler": []}), ""
            g = denetim.pop(0)
            if g is None:
                return 3, "", "goru modeli yok"
            return 0, json.dumps({"nesne": "galyon", "gecti": g, "uyum": 1.0 if g else 0.33,
                                  "maddeler": [] if g else [{"ad": "masts", "uygun": False, "gozlem": "one mast"}]}), ""
        return temel(komut, args)

    return run, calls


def test_kaynaklar_yurut_arar_secer_kaynak_otomatik(tmp_path, monkeypatch):
    monkeypatch.setattr(oto._oto_kritik, "kaynak_arama_acik", lambda: True)     # ag aramasi varsayilan KAPALI; bu test acik yolu dener
    film = _kritik_film(tmp_path)
    run, calls = _kritik_runner(film)
    uyarilar = []
    assert oto._durak1_adim_yurut(film, "kaynaklar", "bekliyor", run, [], uyarilar) is None
    kaynak = [a for k, a in calls if k == "gorsel" and a[0] == "kaynak"]
    sec = [a for k, a in calls if k == "gorsel" and a[0] == "kaynak-sec"]
    assert len(kaynak) == 1 and kaynak[0][kaynak[0].index("--nesne") + 1] == "galyon"        # tablet (sicradan) aranmaz
    assert sec[0][sec[0].index("--dosya") + 1] == KAYNAK and sec[0][sec[0].index("--kaynak") + 1] == "otomatik"
    assert not uyarilar


def test_kaynaklar_yurut_aday_yoksa_durmaz_uyarir(tmp_path, monkeypatch):
    monkeypatch.setattr(oto._oto_kritik, "kaynak_arama_acik", lambda: True)     # ag aramasi varsayilan KAPALI; bu test acik yolu dener
    film = _kritik_film(tmp_path)
    run, calls = _kritik_runner(film, adaylar=False)
    uyarilar = []
    assert oto._durak1_adim_yurut(film, "kaynaklar", "bekliyor", run, [], uyarilar) is None
    assert not any(a[0] == "kaynak-sec" for k, a in calls if k == "gorsel")
    assert any("galyon" in u and "kaynak bulunamadi" in u.lower() and "foto" in u.lower() for u in uyarilar)
    assert _cont(film)["galyon"]["kaynak_yok"]
    assert next(x for x in oto.durum_hesapla(film)["adimlar"] if x["id"] == "kaynaklar")["durum"] == "tamam"


def test_kaynaklar_yurut_ag_hatasi_durmaz_ve_neden_yazar(tmp_path, monkeypatch):
    monkeypatch.setattr(oto._oto_kritik, "kaynak_arama_acik", lambda: True)     # ag aramasi varsayilan KAPALI; bu test acik yolu dener
    film = _kritik_film(tmp_path)
    run, _ = _kritik_runner(film, ag_hata=True)
    uyarilar = []
    assert oto._durak1_adim_yurut(film, "kaynaklar", "bekliyor", run, [], uyarilar) is None
    assert _cont(film)["galyon"]["kaynak_yok"].startswith("ag")
    assert any("Commons" in u for u in uyarilar)


def test_kaynak_arama_varsayilan_kapali_pilot_aga_cikmaz(tmp_path):
    """Hat cevrimdisi calisir: kullanici istemedikce Commons'a gidilmez, adim bekletmez, uyari uretmez."""
    film = _kritik_film(tmp_path)
    run, calls = _kritik_runner(film)
    uyarilar = []
    assert oto._durak1_adim_yurut(film, "kaynaklar", "bekliyor", run, [], uyarilar) is None
    assert not [1 for k, a in calls if k == "gorsel"] and not uyarilar
    assert "kaynak_yok" not in _cont(film)["galyon"]
    assert next(x for x in oto.durum_hesapla(film)["adimlar"] if x["id"] == "kaynaklar")["durum"] == "tamam"


# ------------------------------------------------------------------ referans: kaynaktan turetme
def test_referanslar_kritik_nesneyi_kaynaktan_turetir(tmp_path):
    film = _kritik_film(tmp_path, kaynak_secili=KAYNAK, yapi_karti={"ogeler": OGELER, "kaynak": "kaynak"})
    run, calls = _kritik_runner(film)
    uyarilar = []
    oto._durak1_adim_yurut(film, "referanslar", "bekliyor", run, [], uyarilar)
    gorsel_calls = [a for k, a in calls if k == "gorsel"]
    revize = next(a for a in gorsel_calls if a[0] == "revize")
    assert "--foto" in revize and revize[revize.index("--nesne") + 1] == "galyon"
    assert revize[revize.index("--dosya") + 1] == KAYNAK
    talimat = revize[revize.index("--talimat") + 1]
    assert "ottoman galleon" in talimat and "masts: three masts" in talimat
    onay = [a for a in gorsel_calls if a[0] == "onayla" and "--nesne" in a and "galyon" in a]
    assert onay and onay[0][onay[0].index("--kaynak") + 1] == "otomatik" and "galyon__gorunum__f1.png" in onay[0][onay[0].index("--dosya") + 1]
    assert not any(a[0] == "nesne" and a[a.index("--ad") + 1] == "galyon" for a in gorsel_calls)   # sifirdan cizim yok
    assert any(a[0] == "nesne" and a[a.index("--ad") + 1] == "tablet" for a in gorsel_calls)       # sicradan: eski yol


def test_referanslar_kaynaksiz_kritik_nesne_eski_yola_duser(tmp_path):
    film = _kritik_film(tmp_path, kaynak_yok="uygun aday bulunamadi")
    run, calls = _kritik_runner(film)
    oto._durak1_adim_yurut(film, "referanslar", "bekliyor", run, [], [])
    assert not any(a[0] == "revize" for k, a in calls if k == "gorsel")
    assert any(a[0] == "nesne" and a[a.index("--ad") + 1] == "galyon" for k, a in calls if k == "gorsel")


# ------------------------------------------------------------------ 5. nesne denetimi
def _gonder_denetim(maddeler):
    return lambda g: {"choices": [{"message": {"content": json.dumps({"maddeler": maddeler})}}]}


def test_nesne_denetle_uyum_orani(tmp_path):
    p = tmp_path / "k.png"
    p.write_bytes(PNG)
    iyi = [{"ad": o["ad"], "uygun": True, "gozlem": "ok"} for o in OGELER]
    r = _referans.nesne_denetle(p, OGELER, gonder=_gonder_denetim(iyi))
    assert r["gecti"] is True and r["uyum"] == 1.0
    kotu = [{"ad": "masts", "uygun": True, "gozlem": "ok"}, {"ad": "hull", "uygun": False, "gozlem": "modern hull"},
            {"ad": "guns", "uygun": False, "gozlem": "none"}]
    r = _referans.nesne_denetle(p, OGELER, gonder=_gonder_denetim(kotu))
    assert r["gecti"] is False and r["uyum"] == pytest.approx(0.33, abs=0.01)
    assert [m["ad"] for m in r["maddeler"] if not m["uygun"]] == ["hull", "guns"]
    eksik = [{"ad": "masts", "uygun": True, "gozlem": "ok"}, {"ad": "hull", "uygun": True, "gozlem": "ok"}]   # guns hic yanitlanmadi
    r = _referans.nesne_denetle(p, OGELER, gonder=_gonder_denetim(eksik))
    assert r["uyum"] == pytest.approx(0.67, abs=0.01) and r["gecti"] is True                              # esik 0,6


def test_denetle_komutu_kart_ve_film(tmp_path, monkeypatch, capsys):
    film = tmp_path / "f"
    film.mkdir()
    (film / "continuity.json").write_text(json.dumps({"objects": {"galyon": {"yapi_karti": {"ogeler": OGELER, "kaynak": "kaynak"}}}}), encoding="utf-8")
    png = tmp_path / "k.png"
    png.write_bytes(PNG)
    monkeypatch.setattr(gorsel._ortak, "film_yolu", lambda f: film)
    monkeypatch.setattr(_referans, "nesne_denetle", lambda yol, ogeler, gonder=None: {"gecti": False, "uyum": 0.33, "maddeler": []})
    ns = argparse.Namespace(goruntu=str(png), kisi=None, film=str(film), kart="galyon", json=True)
    gorsel.k_denetle(ns)
    j = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert j["nesne"] == "galyon" and j["gecti"] is False
    with pytest.raises(SystemExit):
        gorsel.k_denetle(argparse.Namespace(goruntu=str(png), kisi=None, film=str(film), kart="yok", json=True))


KAPI_PLAN = {"id": "sc01_sh01", "engine": "h3", "taslak": True, "notes_tr": "x", "niyet": {"soz": "x"}, "props": ["galyon"], "characters": []}


def _kapi_film(tmp_path):
    film = _kritik_film(tmp_path, kaynak_secili=KAYNAK, yapi_karti={"ogeler": OGELER, "kaynak": "kaynak"})
    _yaz_sl(film, [KAPI_PLAN])
    return film


def test_keyframe_nesne_kapisi_gecmezse_yeni_seed(tmp_path):
    film = _kapi_film(tmp_path)
    run, calls = _kritik_runner(film, denetim=[False, True])
    uyarilar = []
    oto._durak1_adim_yurut(film, "keyframes", "bekliyor", run, [], uyarilar)
    kareler = [a for k, a in calls if k == "gorsel" and a[0] == "kare"]
    s1, s2 = oto._plan_seedleri(film, "sc01_sh01")
    assert [a[a.index("--seed") + 1] for a in kareler] == [s1, s2]
    sh = _sl(film)["shots"][0]
    assert sh["keyframe"].endswith(f"s{s2}.png") and "keyframe_kontrol" not in sh and not uyarilar


def test_keyframe_nesne_kapisi_iki_kez_gecemezse_gerekli_ve_neden(tmp_path):
    film = _kapi_film(tmp_path)
    run, _ = _kritik_runner(film, denetim=[False, False])
    uyarilar = []
    oto._durak1_adim_yurut(film, "keyframes", "bekliyor", run, [], uyarilar)
    sh = _sl(film)["shots"][0]
    assert sh["keyframe_kontrol"] == "gerekli"
    assert any("galyon" in u and "masts" in u and "kontrol gerekli" in u for u in uyarilar)
    assert sh["keyframe_denetim"]["galyon"]["maddeler"][0]["ad"] == "masts"                 # GUI'de neden gosterilir


def test_keyframe_nesne_kapisi_model_yoksa_kontrol_gerekli(tmp_path):
    film = _kapi_film(tmp_path)
    run, calls = _kritik_runner(film, denetim=[None])
    uyarilar = []
    oto._durak1_adim_yurut(film, "keyframes", "bekliyor", run, [], uyarilar)
    assert sum(1 for k, a in calls if k == "gorsel" and a[0] == "kare") == 1
    assert any("yanıt vermedi" in u for u in uyarilar) and _sl(film)["shots"][0].get("keyframe_kontrol") == "gerekli"


def test_keyframe_kapisi_yapi_kartsiz_veya_sicradan_nesnede_calismaz(tmp_path):
    film = _kritik_film(tmp_path)                 # kritik ama kart yok
    _yaz_sl(film, [{**KAPI_PLAN, "props": ["galyon", "tablet"]}])
    run, calls = _kritik_runner(film)
    oto._durak1_adim_yurut(film, "keyframes", "bekliyor", run, [], [])
    assert not any(a[0] == "denetle" and "--kart" in a for k, a in calls if k == "gorsel")


# ------------------------------------------------------------------ 6. kamera basa, __f adlandirma
def test_kamera_cumlesi_istemin_basinda(tmp_path, monkeypatch):
    gorulen = []
    monkeypatch.setattr(gorsel, "calistir_motor", lambda islem, prompt, *r, **k: gorulen.append(prompt))
    ns = argparse.Namespace(dry_run=False)
    ref = ([tmp_path / "g.png"], ["the object from image 1 (galyon; exact shape reference)"], {}, "", None)
    gorsel._kare_uret(ns, tmp_path / "o.png", "extreme wide shot, low angle, slow dolly in, galleon in a storm", 42, ref,
                      (1344, 768, "photographic film still"), insansiz=True)
    assert gorulen[0].startswith("extreme wide shot, low angle, slow dolly in")
    assert gorulen[0].count("Compose a single film frame") == 1


def test_tek_gorunum_foto_turevini_kirpmaz(tmp_path):
    import subprocess
    p = tmp_path / "galyon__gorunum__f1.png"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=0xd0d0d0:s=900x300",
                    "-vf", "drawbox=x=100:y=40:w=100:h=220:color=0x202020:t=fill,drawbox=x=400:y=40:w=100:h=220:color=0x202020:t=fill",
                    "-frames:v", "1", str(p)], check=True)
    assert _referans.tek_gorunum(p) == p


def test_revize_foto_f_adiyla_yazar(tmp_path, monkeypatch):
    film = tmp_path / "film"
    ref = film / "01_bible" / "referans" / "nesne"
    ref.mkdir(parents=True)
    foto = ref / "galyon__foto__1.jpg"
    foto.write_bytes(b"\xff\xd8\xff\xe0" + b"0" * 16)
    monkeypatch.setattr(gorsel._ortak, "film_yolu", lambda f: film)
    monkeypatch.setattr(gorsel, "calistir_motor", lambda islem, prompt, cikti, *r, **k: Path(cikti).write_bytes(b"png"))
    ns = argparse.Namespace(film=str(film), karakter=None, mekan=None, nesne="galyon", saat=None, dosya=str(foto),
                            talimat="ottoman galleon", seed=7, dry_run=False, foto=True)
    gorsel.k_revize(ns)
    assert (ref / "galyon__gorunum__f1.png").exists() and not (ref / "galyon__gorunum__r1.png").exists()

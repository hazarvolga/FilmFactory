"""Faz B: muzik ve ses efektleri onerileri (debug raporu kok nedenleri 5-6).

5 senaryo efekt/ortam notlari (ses_taslagi.json) hic ses uretimine donusmuyordu: sound.json bos, 06_ses/sfx bos.
6 pilot yalniz ilk cue (1M1) icin tek aday uretiyordu; 4 cue'dan 3'u muziksiz kaliyordu.
"""
import json
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _ses_oner  # noqa: E402
import hikaye  # noqa: E402
import oto  # noqa: E402
from test_oto import _seed_film  # noqa: E402

TASLAK = {"toplam_sn": 25.0, "sahneler": [
    {"sahne": 1, "giris": 0.0, "cikis": 5.0, "ortam": "Şantiye uğultusu", "efekt": "Tablet bip sesi"},
    {"sahne": 2, "giris": 5.0, "cikis": 10.0, "ortam": "Şantiye uğultusu", "efekt": "Tablet bip sesi"},
    {"sahne": 3, "giris": 10.0, "cikis": 14.0, "ortam": "Şantiye uğultusu", "efekt": "_yok"},
    {"sahne": 4, "giris": 14.0, "cikis": 25.0, "ortam": "", "efekt": "Kapı çarpması"},
]}


def test_oneriler_ardisik_notlari_birlestirir_ve_bos_notu_atlar():
    oneriler = _ses_oner.oneriler(TASLAK)
    efekt = [o for o in oneriler if o["rol"] == "effects"]
    ortam = [o for o in oneriler if o["rol"] == "ambience"]
    assert [(o["not_tr"], o["at"]) for o in efekt] == [("Tablet bip sesi", 0.3), ("Kapı çarpması", 14.3)]
    assert all(o["sure"] <= _ses_oner.EFEKT_MAKS_SN for o in efekt)
    # ortam 0-14 sn: model en fazla 10 sn uretir -> ayni dosya 0 ve 10. saniyeye iki kez yerlesir
    assert {o["not_tr"] for o in ortam} == {"Şantiye uğultusu"}
    assert sorted(y["at"] for o in ortam for y in o["yerlesim"]) == [0.0, 10.0]
    assert ortam[0]["sure"] == _ses_oner.ORTAM_MAKS_SN


def test_cevir_notlari_ingilizce_sfx_istemine():
    gorulen = {}

    def gonder(govde):
        gorulen.update(govde)
        return {"choices": [{"message": {"content": json.dumps({"istemler": [
            {"not_tr": "Tablet bip sesi", "prompt": "short tablet confirmation beep, close, dry room"}]})}}]}

    m = _ses_oner.cevir(["Tablet bip sesi"], gonder=gonder)
    assert m["Tablet bip sesi"].endswith("TrackType: SFX")
    assert "Tablet bip sesi" in gorulen["messages"][1]["content"]


def test_yaz_sound_json_otomatikleri_yeniler_elle_ekleneni_korur(tmp_path):
    (tmp_path / "06_ses").mkdir()
    (tmp_path / "06_ses" / "sound.json").write_text(json.dumps({"items": [
        {"id": "elle1", "tur": "efekt", "prompt": "x", "out": "06_ses/sfx/elle1.wav"},
        {"id": "sfx01", "tur": "efekt", "prompt": "eski", "out": "06_ses/sfx/sfx01.wav", "kaynak": "otomatik"}]}),
        encoding="utf-8")
    oneriler = _ses_oner.oneriler(TASLAK)
    istemler = {o["not_tr"]: f"{o['not_tr']} en. TrackType: SFX" for o in oneriler}
    items = _ses_oner.yaz(tmp_path, oneriler, istemler)
    kayit = json.loads((tmp_path / "06_ses" / "sound.json").read_text(encoding="utf-8"))["items"]
    assert kayit[0]["id"] == "elle1"
    oto_items = [i for i in kayit if i.get("kaynak") == "otomatik"]
    assert len(oto_items) == len(items) == 3 and all(i["tur"] == "efekt" for i in oto_items)
    assert all(i["out"].startswith("06_ses/sfx/") and i["prompt"].endswith("TrackType: SFX") for i in oto_items)


def test_hikaye_sfx_oner_komutu(tmp_path):
    film = _seed_film(tmp_path)
    (film / "06_ses" / "ses_taslagi.json").write_text(json.dumps(TASLAK), encoding="utf-8")

    def gonder(govde):
        notlar = json.loads(govde["messages"][1]["content"].split("NOTES:\n", 1)[1])
        return {"choices": [{"message": {"content": json.dumps({"istemler": [
            {"not_tr": n, "prompt": f"english {i}"} for i, n in enumerate(notlar)]})}}]}

    ns = type("A", (), {"film": str(film), "yaz": True, "json": True})()
    hikaye.k_sfx_oner(ns, gonder=gonder)
    items = json.loads((film / "06_ses" / "sound.json").read_text(encoding="utf-8"))["items"]
    assert len(items) == 3


def _durak2_film(tmp_path, cues):
    film = _seed_film(tmp_path, h3_ok=True)
    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    sl["shots"] = [{"id": "sc01_sh01", "engine": "h3", "duration_s": 4.0, "taslak": True}]
    (film / "03_previz" / "shotlist.json").write_text(json.dumps(sl), encoding="utf-8")
    (film / "06_ses" / "cue_sheet.json").write_text(json.dumps({"cues": cues}), encoding="utf-8")
    (film / "06_ses" / "ses_taslagi.json").write_text(json.dumps(TASLAK), encoding="utf-8")
    return film


def _durak2_runner(film, sfx_hata=False):
    calls = []

    def run(komut, args):
        calls.append((komut, list(args)))
        if komut == "besteci" and args[0] == "uret":
            cid = args[args.index("--cue") + 1]
            d = film / "06_ses" / "muzik" / "cues" / cid
            d.mkdir(parents=True, exist_ok=True)
            for s in ("42", "43"):
                (d / f"aday_s{s}.wav").write_bytes(b"RIFF")
        elif komut == "besteci" and args[0] == "qc":
            cid = args[args.index("--cue") + 1]
            (film / "06_ses" / "muzik" / "cues" / cid / "qc.json").write_text(json.dumps([
                {"dosya": f"06_ses/muzik/cues/{cid}/aday_s42.wav", "puan": 60},
                {"dosya": f"06_ses/muzik/cues/{cid}/aday_s43.wav", "puan": 90}]), encoding="utf-8")
        elif komut == "besteci" and args[0] == "sec":
            cs = json.loads((film / "06_ses" / "cue_sheet.json").read_text(encoding="utf-8"))
            cid = args[args.index("--cue") + 1]
            cs["cues"] = [{**c, "secili": args[args.index("--dosya") + 1]} if c["id"] == cid else c for c in cs["cues"]]
            (film / "06_ses" / "cue_sheet.json").write_text(json.dumps(cs), encoding="utf-8")
        elif komut == "besteci" and args[0] == "birlestir":
            (film / "06_ses" / "muzik" / "MX_tam.wav").write_bytes(b"RIFF")
        elif komut == "hikaye" and args[0] == "sfx-oner":
            if sfx_hata:
                return 3, "", "MLX-Serve kapali"
            oneriler = _ses_oner.oneriler(TASLAK)
            _ses_oner.yaz(film, oneriler, {o["not_tr"]: "p. TrackType: SFX" for o in oneriler})
        elif komut == "medya" and args[0] == "toplu":
            for it in json.loads((film / "06_ses" / "sound.json").read_text(encoding="utf-8"))["items"]:
                p = film / it["out"]
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(b"RIFF")
        elif komut == "cekim":
            (film / "04_cekim" / "takes").mkdir(parents=True, exist_ok=True)
            (film / "04_cekim" / "takes" / "sc01_sh01__taslak__s42.mp4").write_bytes(__import__("yardimci").gecerli_minik_mp4())
            (film / "04_cekim" / "take-log.csv").write_text(
                "shot,katman,kapi,gurultu,take,karar,not\nsc01_sh01,taslak,GECTI,0.1,sc01_sh01__taslak__s42,,\n", encoding="utf-8")
        elif komut == "kurgu":
            (film / "05_kurgu" / "rough").mkdir(parents=True, exist_ok=True)
            __import__("yardimci").imzali_kaba_kurgu(film, "oto-deneme_rough_v1.mp4")   # gercek kurgu_cikar: bagli dosyalar + imza
        return 0, "ok", ""

    return run, calls


CUES = [{"id": "1M1", "tema": "A", "giris": 0, "cikis": 10}, {"id": "1M2", "tema": "A", "giris": 10, "cikis": 25},
        {"id": "1M3", "tema": "A", "giris": 25, "cikis": 30, "secili": "06_ses/muzik/cues/1M3/elle.wav"}]


def test_durak2_her_secilmemis_cue_icin_iki_aday_ve_en_iyisi(tmp_path):
    film = _durak2_film(tmp_path, CUES)
    run, calls = _durak2_runner(film)
    rc, rapor = oto.baslat(film, durak=2, calistir=run, mlx_bosalt_fn=lambda: None)
    assert rc == 0, rapor.get("son_hata")
    uret = [a for k, a in calls if k == "besteci" and a[0] == "uret"]
    assert [a[a.index("--cue") + 1] for a in uret] == ["1M1", "1M2"]          # 1M3 yonetmen secimi korunur
    assert all(a[a.index("--aday") + 1] == "2" for a in uret)
    sec = [a for k, a in calls if k == "besteci" and a[0] == "sec"]
    assert [a[a.index("--dosya") + 1] for a in sec] == ["06_ses/muzik/cues/1M1/aday_s43.wav", "06_ses/muzik/cues/1M2/aday_s43.wav"]
    assert sum(1 for k, a in calls if k == "besteci" and a[0] == "birlestir") == 1
    assert sum(1 for k, a in calls if k == "onay" and "tema" in a) == 1


def test_durak2_sfx_uretir_ve_kurguya_yerlestirir(tmp_path):
    film = _durak2_film(tmp_path, CUES[:1])
    run, calls = _durak2_runner(film)
    rc, rapor = oto.baslat(film, durak=2, calistir=run, mlx_bosalt_fn=lambda: None)
    assert rc == 0, rapor.get("son_hata")
    sira = [(k, a[0]) for k, a in calls]
    assert sira.index(("hikaye", "sfx-oner")) < sira.index(("medya", "toplu")) < sira.index(("kurgu", str(film)))
    ed = json.loads((film / "05_kurgu" / "edit.json").read_text(encoding="utf-8"))
    sfx = [s for s in ed["ses"] if s.get("rol") in ("effects", "ambience")]
    assert {(s["rol"], s["at"]) for s in sfx} == {("effects", 0.3), ("effects", 14.3), ("ambience", 0.0), ("ambience", 10.0)}
    assert all(s.get("kaynak") == "otomatik" and s["gain_db"] < 0 for s in sfx)
    assert ed["ses"][0]["rol"] == "music"
    durum = {x["id"]: x["durum"] for x in rapor["adimlar"]}
    assert durum["muzik"] == "tamam" and durum["sfx"] == "tamam"


def test_durak2_sfx_hatasi_pilotu_durdurmaz(tmp_path):
    film = _durak2_film(tmp_path, CUES[:1])
    run, _ = _durak2_runner(film, sfx_hata=True)
    rc, rapor = oto.baslat(film, durak=2, calistir=run, mlx_bosalt_fn=lambda: None)
    assert rc == 0
    assert any("efekt" in u.lower() for u in rapor["uyarilar"])


def test_norm_ses_yok_ifadelerini_bos_sayar_ama_sakin_ortami_korur():
    for bos in ("Ortam sesi yok", "ortam yok.", "Efekt yok", "Yok", "Sessizlik", "no ambience", "_yok"):
        assert _ses_oner._norm(bos) == "", bos
    for dolu in ("Sakin, odaklanmış çalışma ortamı", "Sessiz bir oda uğultusu", "Kapı çarpması"):
        assert _ses_oner._norm(dolu) == dolu


def _brief_stil(film, deger):
    (film / "00_brief").mkdir(exist_ok=True)
    (film / "00_brief" / "brief.md").write_text(f"# Brief\n\n- Ton / duygu: hizli\n- Kurgu / yönetmen tarzı: {deger}\n", encoding="utf-8")


def test_durak2_stil_secilince_ritim_kurgusu_ayri_etiketle_calisir(tmp_path):
    film = _durak2_film(tmp_path, CUES[:1])
    _brief_stil(film, "otomatik")
    run, calls = _durak2_runner(film)
    rc, rapor = oto.baslat(film, durak=2, calistir=run, mlx_bosalt_fn=lambda: None)
    assert rc == 0, rapor.get("son_hata")
    ritim = [a for k, a in calls if k == "dinamik" and a[0] == "ritim"]
    assert len(ritim) == 1 and ritim[0][0] == "ritim" and ritim[0][ritim[0].index("--stil") + 1] == "sixel"
    assert "--muzik" in ritim[0]
    kurgular = [a for k, a in calls if k == "kurgu"]
    assert kurgular[0] == [str(film)]                                  # duz kaba kurgu korunur
    assert kurgular[1][-4:] == ["--edit", "05_kurgu/edit_ritim.json", "--etiket", "ritim"]


def test_durak2_stil_yoksa_ritim_calismaz(tmp_path):
    film = _durak2_film(tmp_path, CUES[:1])
    run, calls = _durak2_runner(film)
    rc, _ = oto.baslat(film, durak=2, calistir=run, mlx_bosalt_fn=lambda: None)
    assert rc == 0
    assert not [1 for k, a in calls if k == "dinamik" and a[0] == "ritim"]
    assert len([1 for k, _a in calls if k == "kurgu"]) == 1


def test_durak2_ritim_hatasi_pilotu_durdurmaz(tmp_path):
    film = _durak2_film(tmp_path, CUES[:1])
    _brief_stil(film, "murch")
    run, _ = _durak2_runner(film)

    def bozuk(komut, args):
        return (4, "", "beats hatasi") if komut == "dinamik" else run(komut, args)

    rc, rapor = oto.baslat(film, durak=2, calistir=bozuk, mlx_bosalt_fn=lambda: None)
    assert rc == 0
    assert any("ritim" in u.lower() for u in rapor["uyarilar"])


def test_durak2_olay_sfx_dailies_sonrasi_kurgudan_once_calisir_ve_hata_uyari_olur(tmp_path):
    film = _durak2_film(tmp_path, CUES[:1])
    run, calls = _durak2_runner(film)

    def olay_hatali(komut, args):
        if komut == "hikaye" and args[0] == "olay-sfx":
            calls.append((komut, list(args)))
            return 3, "", "vision modeli yok"
        return run(komut, args)

    rc, rapor = oto.baslat(film, durak=2, calistir=olay_hatali, mlx_bosalt_fn=lambda: None)
    assert rc == 0, rapor.get("son_hata")
    sira = [(k, a[0]) for k, a in calls]
    assert sira.index(("hikaye", "sfx-oner")) < sira.index(("hikaye", "olay-sfx")) < sira.index(("kurgu", str(film)))
    assert any("olay" in u.lower() and "notlu" in u.lower() for u in rapor["uyarilar"])

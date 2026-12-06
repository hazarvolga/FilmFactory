"""Pilot ve Blender plani: engine=blender planlari icin sahne-kur + cekim (--onay kapisi), hata ve bitis durumu."""
import json
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _miks_kaynak  # noqa: E402
import oto  # noqa: E402
from test_oto import _seed_film  # noqa: E402

LOG_BASLIK = "shot,katman,kapi,gurultu,take,karar,not\n"


def _blender_film(tmp_path, motorlar=("blender", "blender")):
    film = _seed_film(tmp_path, h3_ok=False)   # H3 lisansi KABUL EDILMEDI: Blender yolu bunu gerektirmemeli
    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    sl["shots"] = [{"id": f"sc01_sh{i + 1:02d}", "engine": m, "duration_s": 5.0, "purpose": f"Plan {i + 1}"}
                   for i, m in enumerate(motorlar)]
    (film / "03_previz" / "shotlist.json").write_text(json.dumps(sl), encoding="utf-8")
    (film / "continuity.json").write_text(json.dumps({"characters": {}, "locations": {}}), encoding="utf-8")
    (film / "06_ses" / "cue_sheet.json").write_text(json.dumps({"cues": []}), encoding="utf-8")
    return film


def _runner(film, rc_cekim=0, rc_sahne=0):
    calls = []

    def run(komut, args):
        calls.append((komut, list(args)))
        if komut == "blender" and args[0] == "sahne-kur":
            return rc_sahne, "", "sahne yok" if rc_sahne else ""
        if komut == "blender" and args[0] == "cekim":
            if rc_cekim:
                return rc_cekim, "", "Blender cikis 1: kamera yok"
            sid = args[args.index("--shot") + 1]
            log = film / "04_cekim" / "take-log.csv"
            (film / "04_cekim").mkdir(exist_ok=True)
            onceki = log.read_text(encoding="utf-8") if log.exists() else LOG_BASLIK
            log.write_text(onceki + f"{sid},blender,,,{sid}__blender,,blender-eevee\n", encoding="utf-8")
            (film / "04_cekim" / "takes").mkdir(exist_ok=True)
            (film / "04_cekim" / "takes" / f"{sid}__blender.mp4").write_bytes(__import__("yardimci").gecerli_minik_mp4())
        elif komut == "kurgu":
            (film / "05_kurgu" / "rough").mkdir(parents=True, exist_ok=True)
            (film / "05_kurgu" / "rough" / "r.mp4").write_bytes(b"mp4")
            _miks_kaynak.yaz(film / "05_kurgu" / "rough" / "r.mp4", film)       # gercek kurgu_cikar imzayi yazar
        return 0, "ok", ""

    return run, calls


def _kos(film, run, **kw):
    return oto.baslat(film, durak=2, calistir=run, mlx_bosalt_fn=lambda: None, **kw)


def _oto_json(film):
    return json.loads((film / "oto.json").read_text(encoding="utf-8"))


def test_blender_planinda_h3_lisansi_istenmez_ve_h3_cekim_cagrilmaz(tmp_path):
    film = _blender_film(tmp_path)
    assert oto.durum_hesapla(film)["h3_lisans_gerekli"] is False
    run, calls = _runner(film)
    _kos(film, run)
    assert not any(k == "cekim" for k, _ in calls)


def test_dry_run_blender_sahne_kur_ve_cekim_kalemlerini_ve_gpu_tahminini_listeler(tmp_path):
    film = _blender_film(tmp_path)
    rc, r = oto.baslat(film, durak=2, dry_run=True)
    assert rc == 0
    adimlar = [(x["adim"], x["komut"][1]) for x in r["calistirilan"] if x["komut"][0] == "blender"]
    assert adimlar == [("blender_sahne", "sahne-kur"), ("blender_cekim", "cekim"), ("blender_sahne", "sahne-kur"), ("blender_cekim", "cekim")]
    assert any("Blender" in k for k in r["gpu_kalemleri"]) and r["gpu_tahmin_dk"] > 0


def test_ilk_kosu_onay_icin_durur_sure_tahminini_soyler_ve_blender_cagirmaz(tmp_path):
    film = _blender_film(tmp_path)
    run, calls = _runner(film)
    rc, r = _kos(film, run)
    assert rc == 0 and r["durum"] == "duraklatildi"
    assert not any(k == "blender" for k, _ in calls)
    assert _oto_json(film)["blender_cekim_bekliyor"] is True
    mesaj = " ".join(_oto_json(film)["uyarilar"])
    assert "Blender" in mesaj and "dk" in mesaj and "--blender-onay" in mesaj and "yeniden baslatin" not in mesaj


def test_acik_onayla_her_plan_icin_sahne_kur_sonra_cekim_ve_kurguya_gecer(tmp_path):
    film = _blender_film(tmp_path)
    run, calls = _runner(film)
    _kos(film, run)
    rc, r = _kos(film, run, blender_onay=True)
    assert rc == 0, r.get("son_hata")
    sirali = [(a[0], a[a.index("--plan") + 1] if a[0] == "sahne-kur" else a[a.index("--shot") + 1]) for k, a in calls if k == "blender"]
    assert sirali == [("sahne-kur", "sc01_sh01"), ("cekim", "sc01_sh01"), ("sahne-kur", "sc01_sh02"), ("cekim", "sc01_sh02")]
    cekim = next(a for k, a in calls if k == "blender" and a[0] == "cekim")
    assert "--onay" in cekim and cekim[cekim.index("--motor") + 1] == "eevee"
    assert any(k == "kurgu" for k, _ in calls)
    assert r["durum"] == "tamam"
    assert "blender_cekim_onay" not in _oto_json(film)        # basariyla bitince tuketilir: yeni is yeni onay ister
    assert "blender_cekim_bekliyor" not in _oto_json(film)


def test_cekim_hatasi_gui_icin_hata_durumu_ve_mesaj_birakir_kurguya_gecmez(tmp_path):
    film = _blender_film(tmp_path)
    run, calls = _runner(film, rc_cekim=1)
    _kos(film, run)
    rc, r = _kos(film, run, blender_onay=True)
    assert rc == 1 and r["durum"] == "hata"
    assert "blender_cekim" in r["son_hata"] and "kamera yok" in r["son_hata"]
    assert not any(k == "kurgu" for k, _ in calls)
    assert _oto_json(film)["durum"] == "hata"


def test_hatadan_sonra_ayni_plan_icin_yeniden_baslatma_onayi_tekrar_istemez(tmp_path):
    film = _blender_film(tmp_path)
    run, _ = _runner(film, rc_cekim=1)
    _kos(film, run, blender_onay=True)
    run2, calls2 = _runner(film)
    rc, r = _kos(film, run2)
    assert rc == 0 and r["durum"] == "tamam"
    assert any(k == "blender" and a[0] == "cekim" for k, a in calls2)


def _satir(film, sid, take=None, kapi="OK", hata="", dosya=True):
    """take-log satiri (basliktaki sirayla) ve istenirse take dosyasi."""
    take = take or f"{sid}__blender"
    (film / "04_cekim" / "takes").mkdir(parents=True, exist_ok=True)
    if dosya:
        (film / "04_cekim" / "takes" / f"{take}.mp4").write_bytes(__import__("yardimci").gecerli_minik_mp4())
    return f"{sid},blender,{kapi},,{take},,blender-eevee\n" if not hata else f"{sid},blender,{kapi},,{take},,{hata}\n"


def _log(film, *satirlar):
    (film / "04_cekim").mkdir(exist_ok=True)
    (film / "04_cekim" / "take-log.csv").write_text(LOG_BASLIK + "".join(satirlar), encoding="utf-8")


def _cekim(film):
    return next(a for a in oto.durum_hesapla(film)["adimlar"] if a["id"] == "cekim")


def test_cekim_adimi_blender_planlarinin_hepsi_cekilince_tamam_olur(tmp_path):
    film = _blender_film(tmp_path)
    assert _cekim(film)["durum"] == "bekliyor"
    _log(film, _satir(film, "sc01_sh01"))
    assert _cekim(film)["durum"] == "bekliyor" and "1/2" in _cekim(film)["ozet"] and "Blender" in _cekim(film)["ozet"]
    _log(film, _satir(film, "sc01_sh01"), _satir(film, "sc01_sh02"))
    assert _cekim(film)["durum"] == "tamam"


def test_take_dosyasi_yoksa_satir_sahte_tamam_sayilmaz(tmp_path):
    film = _blender_film(tmp_path)
    _log(film, _satir(film, "sc01_sh01"), _satir(film, "sc01_sh02", dosya=False))
    assert _cekim(film)["durum"] == "bekliyor" and "1/2" in _cekim(film)["ozet"]


def test_bos_take_dosyasi_ve_red_kapisi_tamam_sayilmaz(tmp_path):
    film = _blender_film(tmp_path)
    _log(film, _satir(film, "sc01_sh01"), _satir(film, "sc01_sh02", kapi="RED"))
    assert _cekim(film)["durum"] == "bekliyor"
    _log(film, _satir(film, "sc01_sh01"), _satir(film, "sc01_sh02"))
    (film / "04_cekim" / "takes" / "sc01_sh02__blender.mp4").write_bytes(b"")
    assert _cekim(film)["durum"] == "bekliyor"


def test_eksik_dosyali_plan_yeniden_cekilir(tmp_path):
    film = _blender_film(tmp_path)
    _log(film, _satir(film, "sc01_sh01"), _satir(film, "sc01_sh02", dosya=False))
    run, calls = _runner(film)
    rc, _ = _kos(film, run, blender_onay=True)
    assert rc == 0
    cekilen = [a[a.index("--shot") + 1] for k, a in calls if k == "blender" and a[0] == "cekim"]
    assert cekilen == ["sc01_sh02"]


def test_blender_ve_h3_karisik_filmde_h3_kapisi_korunur(tmp_path):
    film = _blender_film(tmp_path, motorlar=("blender", "h3"))
    assert oto.durum_hesapla(film)["h3_lisans_gerekli"] is True


def test_blender_onay_parametresi_ilk_kosuda_bekletmeden_calistirir(tmp_path):
    film = _blender_film(tmp_path)
    run, calls = _runner(film)
    rc, r = _kos(film, run, blender_onay=True)
    assert rc == 0 and r["durum"] == "tamam", r.get("son_hata")
    assert sum(1 for k, a in calls if k == "blender" and a[0] == "cekim") == 2


def test_cli_blender_onay_bayragi_taninir():
    import subprocess
    cikti = subprocess.run([sys.executable, str(SCRIPTS_DIR / "oto.py"), "baslat", "--help"], capture_output=True, text=True).stdout
    assert "--blender-onay" in cikti


def test_ikinci_duz_baslatma_onay_sayilmaz_bekleme_surer(tmp_path):
    film = _blender_film(tmp_path)
    run, calls = _runner(film)
    _kos(film, run)
    rc, r = _kos(film, run)           # acik parametre yok: onay degil
    assert rc == 0 and r["durum"] == "duraklatildi"
    assert not any(k == "blender" for k, _ in calls)


def test_onay_plan_degisince_bayatlar(tmp_path):
    film = _blender_film(tmp_path)
    run, _ = _runner(film, rc_cekim=1)
    _kos(film, run, blender_onay=True)          # hata: onay ozeti kalir
    sl_yol = film / "03_previz" / "shotlist.json"
    sl = json.loads(sl_yol.read_text(encoding="utf-8"))
    sl["shots"][0]["duration_s"] = 9.0           # plan degisti
    sl_yol.write_text(json.dumps(sl), encoding="utf-8")
    run2, calls2 = _runner(film)
    rc, r = _kos(film, run2)
    assert r["durum"] == "duraklatildi" and not any(k == "blender" for k, _ in calls2)


def test_yeni_plan_eklenince_eski_onay_gecmez(tmp_path):
    film = _blender_film(tmp_path)
    run, _ = _runner(film, rc_cekim=1)
    _kos(film, run, blender_onay=True)
    sl_yol = film / "03_previz" / "shotlist.json"
    sl = json.loads(sl_yol.read_text(encoding="utf-8"))
    sl["shots"].append({"id": "sc01_sh03", "engine": "blender", "duration_s": 5.0})
    sl_yol.write_text(json.dumps(sl), encoding="utf-8")
    run2, calls2 = _runner(film)
    rc, r = _kos(film, run2)
    assert r["durum"] == "duraklatildi" and not any(k == "blender" for k, _ in calls2)


def test_basarili_kosudan_sonra_eklenen_plan_yeniden_onay_ister(tmp_path):
    film = _blender_film(tmp_path)
    run, _ = _runner(film)
    rc, _ = _kos(film, run, blender_onay=True)
    assert rc == 0
    sl_yol = film / "03_previz" / "shotlist.json"
    sl = json.loads(sl_yol.read_text(encoding="utf-8"))
    sl["shots"].append({"id": "sc01_sh03", "engine": "blender", "duration_s": 5.0})
    sl_yol.write_text(json.dumps(sl), encoding="utf-8")
    run2, calls2 = _runner(film)
    _, r = _kos(film, run2)
    assert r["durum"] == "duraklatildi" and not any(k == "blender" for k, _ in calls2)


def test_dry_run_bekleyen_durumu_ve_onay_yazmaz(tmp_path):
    film = _blender_film(tmp_path)
    rc, _ = oto.baslat(film, durak=2, dry_run=True, blender_onay=True)
    assert rc == 0
    assert not (film / "oto.json").exists() or "blender_cekim_onay" not in _oto_json(film)


def test_durum_h3_plani_var_alani_arayuzun_H3_ifadelerini_surer(tmp_path):
    assert oto.durum_hesapla(_blender_film(tmp_path / "a"))["h3_plani_var"] is False
    assert oto.durum_hesapla(_blender_film(tmp_path / "b", motorlar=("blender", "h3")))["h3_plani_var"] is True
    assert oto.durum_hesapla(_blender_film(tmp_path / "c", motorlar=("kod", "blender")))["h3_plani_var"] is False
    sade = _blender_film(tmp_path / "d")
    sl = json.loads((sade / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    sl["shots"] = []
    (sade / "03_previz" / "shotlist.json").write_text(json.dumps(sl), encoding="utf-8")
    assert oto.durum_hesapla(sade)["h3_plani_var"] is True      # plan yokken muhafazakar: H3 sayilir


def _gecis_sert_rapor(monkeypatch):
    klip = lambda: [{"shot": "sc01_sh01", "take": "t1.mp4"}, {"shot": "sc01_sh02", "take": "t2.mp4"}]  # noqa: E731

    def sahte(film, klipler, fps, elle=None):
        kayit = {"kimden": "sc01_sh01", "kime": "sc01_sh02", "skor": 0.08, "onceki_skor": 0.08, "uygulandi": False, "sert": True}
        if (elle or {}).get("sc01_sh02"):          # gercek davranis: acik tercihte eslestirme atlanir, sert isareti yazilmaz
            kayit = {**kayit, "sert": False, "skor": 0.0, "onceki_skor": 0.0, "elle": elle["sc01_sh02"]}
        return klipler, [kayit]

    monkeypatch.setattr(oto._gecis, "planla_ve_uygula", sahte)
    return klip


def test_gorunum_atlamasinda_varsayilan_yumusak_dissolve_eklenir(tmp_path, monkeypatch):
    film = _blender_film(tmp_path)
    klip = _gecis_sert_rapor(monkeypatch)
    sonuc = oto._gecisleri_esle(film, klip(), 24)
    assert sonuc[1].get("gecis") == "dissolve"


def test_plan_gecisi_kesme_ise_dissolve_eklenmez_gercek_kesme_kalir(tmp_path, monkeypatch):
    film = _blender_film(tmp_path)
    sl_yol = film / "03_previz" / "shotlist.json"
    sl = json.loads(sl_yol.read_text(encoding="utf-8"))
    sl["shots"][1]["gecis"] = "kesme"
    sl_yol.write_text(json.dumps(sl), encoding="utf-8")
    klip = _gecis_sert_rapor(monkeypatch)
    sonuc = oto._gecisleri_esle(film, klip(), 24)
    assert "gecis" not in sonuc[1]


def _miks_cagrilari(calls):
    return [a for k, a in calls if k == "miks"]


def test_durak2_kurgudan_sonra_14_lufs_miks_cikti_uretir(tmp_path):
    film = _blender_film(tmp_path)
    run, calls = _runner(film)
    rc, r = _kos(film, run, blender_onay=True)
    assert rc == 0, r.get("son_hata")
    miks = _miks_cagrilari(calls)
    assert len(miks) == 1 and miks[0][0] == "master"
    assert miks[0][miks[0].index("--target") + 1] == "youtube"          # -14 LUFS profili, 4K/AI upscale yok
    cikti = miks[0][miks[0].index("-o") + 1]
    assert cikti.endswith("_14LUFS.mp4") and "rough" in cikti
    assert [k for k, _ in calls].index("miks") > [k for k, _ in calls].index("kurgu")


def test_miks_hatasi_pilotu_HATA_durumuna_getirir_tamam_demez(tmp_path):
    film = _blender_film(tmp_path)
    run, calls = _runner(film)

    def run_miks_hata(komut, args):
        if komut == "miks":
            calls.append((komut, list(args)))
            return 1, "", "loudnorm hata"
        return run(komut, args)

    rc, r = _kos(film, run_miks_hata, blender_onay=True)
    assert rc == 1 and r["durum"] == "hata"
    assert "miks" in r["son_hata"] and "loudnorm hata" in r["son_hata"]
    assert _oto_json(film)["durum"] == "hata"
    assert not any(x.name.endswith("_14LUFS.mp4") for x in (film / "05_kurgu" / "rough").glob("*.mp4"))


def test_miks_hatasindan_sonra_yeniden_baslatma_miksi_tekrar_dener_ve_tamamlar(tmp_path):
    film = _blender_film(tmp_path)
    run, _ = _runner(film)

    def hatali(komut, args):
        return (1, "", "gecici hata") if komut == "miks" else run(komut, args)

    assert _kos(film, hatali, blender_onay=True)[0] == 1
    calls2 = []

    def duzgun(komut, args):
        calls2.append((komut, list(args)))
        return run(komut, args)

    rc, r = _kos(film, duzgun)
    assert rc == 0 and r["durum"] == "tamam"
    assert any(k == "miks" for k, _ in calls2)


def test_adim_yolunda_kurgu_miks_hatasi_da_hata_verir(tmp_path):
    film = _blender_film(tmp_path)
    (film / "04_cekim").mkdir(exist_ok=True)
    for sid in ("sc01_sh01", "sc01_sh02"):
        (film / "04_cekim" / "takes").mkdir(exist_ok=True)
        (film / "04_cekim" / "takes" / f"{sid}__blender.mp4").write_bytes(b"mp4")
    (film / "04_cekim" / "take-log.csv").write_text(
        LOG_BASLIK + "sc01_sh01,blender,OK,,sc01_sh01__blender,SECILDI,\nsc01_sh02,blender,OK,,sc01_sh02__blender,SECILDI,\n", encoding="utf-8")
    run, calls = _runner(film)

    def run_hata(komut, args):
        return (1, "", "miks yok") if komut == "miks" else run(komut, args)

    hata = oto._miks_yurut(film, run_hata, [], [])        # kurgu sonrasi alt adim: dogrudan hata metni doner
    assert hata is None or "miks" in hata.lower()
    (film / "05_kurgu" / "rough").mkdir(parents=True, exist_ok=True)
    (film / "05_kurgu" / "rough" / "r.mp4").write_bytes(b"mp4")
    _miks_kaynak.yaz(film / "05_kurgu" / "rough" / "r.mp4", film)         # kurgu imzali: miks denenir ve hata verir
    hata = oto._miks_yurut(film, run_hata, [], [])
    assert hata and "miks yok" in hata


def test_miks_imzasiz_veya_bayat_kaba_kurguyu_miksleyip_tamam_demez(tmp_path):
    film = _blender_film(tmp_path)
    rough = film / "05_kurgu" / "rough" / "r_v1.mp4"
    rough.parent.mkdir(parents=True, exist_ok=True)
    rough.write_bytes(b"mp4")
    calls = []

    def run(komut, args):
        calls.append(komut)
        return 0, "", ""

    hata = oto._miks_yurut(film, run, [], [])                      # imzasiz
    assert hata and "mevcut kurguya ait degil" in hata and calls == []
    ed = film / "05_kurgu" / "edit.json"
    ed.parent.mkdir(parents=True, exist_ok=True)
    ed.write_text(json.dumps({"fps": 24, "klipler": [], "ses": []}), encoding="utf-8")
    _miks_kaynak.yaz(rough, film)
    ed.write_text(json.dumps({"fps": 24, "klipler": [], "ses": [{"dosya": "x.wav", "rol": "music"}]}), encoding="utf-8")   # kurgu sonradan degisti
    hata = oto._miks_yurut(film, run, [], [])
    assert hata and "mevcut kurguya ait degil" in hata and calls == []


def test_miks_imzali_kurgudan_14lufs_uretir_ve_miks_imzasini_yazar(tmp_path):
    film = _blender_film(tmp_path)
    rough = film / "05_kurgu" / "rough" / "r_v1.mp4"
    rough.parent.mkdir(parents=True, exist_ok=True)
    rough.write_bytes(b"mp4")
    _miks_kaynak.yaz(rough, film)

    def run(komut, args):
        (rough.parent / "r_v1_14LUFS.mp4").write_bytes(b"loud")
        return 0, "", ""

    assert oto._miks_yurut(film, run, [], []) is None
    assert _miks_kaynak.denetle(film, rough.parent / "r_v1_14LUFS.mp4")[0] == "tamam"


def test_miks_14lufs_ciktiyi_yeniden_miksleme_dongusune_sokmaz(tmp_path):
    film = _blender_film(tmp_path)
    (film / "05_kurgu" / "rough").mkdir(parents=True, exist_ok=True)
    (film / "05_kurgu" / "rough" / "x_14LUFS.mp4").write_bytes(b"mp4")
    calls = []
    sonuc = oto._miks_yurut(film, lambda k, a: (calls.append((k, a)) or (0, "", "")), [], [])
    assert sonuc is None and calls == []


def _dna_ve_blend(film, dna_zamani, blend_zamani, master=False):
    import os
    (film / "01_bible").mkdir(exist_ok=True)
    dna = film / "01_bible" / "look_dna.json"
    dna.write_text("{}", encoding="utf-8")
    os.utime(dna, (dna_zamani, dna_zamani))
    for yol in ([film / "03_previz" / "blender" / "sc01_sh01.blend"] + ([film / "01_bible" / "referans" / "mekan" / "m.blend"] if master else [])):
        yol.parent.mkdir(parents=True, exist_ok=True)
        yol.write_bytes(b"BLENDER")
        os.utime(yol, (blend_zamani, blend_zamani))


def test_look_dna_sahneden_yeniyse_eskimis_sahne_uyarisi_verir_ama_dosyayi_ezmez(tmp_path):
    film = _blender_film(tmp_path)
    _dna_ve_blend(film, dna_zamani=2000, blend_zamani=1000)
    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    uyarilar = []
    oto._blender_eskimis_uyari(film, sl["shots"], uyarilar)
    assert len(uyarilar) == 1 and "Look DNA" in uyarilar[0] and "sc01_sh01" in uyarilar[0]
    assert (film / "03_previz" / "blender" / "sc01_sh01.blend").read_bytes() == b"BLENDER"      # eski .blend korunur


def test_sahne_look_dna_dan_yeniyse_uyari_yok(tmp_path):
    film = _blender_film(tmp_path)
    _dna_ve_blend(film, dna_zamani=1000, blend_zamani=2000)
    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    uyarilar = []
    oto._blender_eskimis_uyari(film, sl["shots"], uyarilar)
    assert uyarilar == []


def test_look_dna_dosyasi_yoksa_uyari_yok(tmp_path):
    film = _blender_film(tmp_path)
    uyarilar = []
    oto._blender_eskimis_uyari(film, [{"id": "sc01_sh01", "engine": "blender"}], uyarilar)
    assert uyarilar == []


def _devam_sahnesi(film, sid, camera):
    d = film / "03_previz" / "blender"
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{sid}__scene_job.json").write_text(json.dumps({"camera": camera}), encoding="utf-8")


def test_devam_uyarilari_zincir_yoksa_sessiz_sahne_yoksa_sessiz(tmp_path):
    film = _blender_film(tmp_path)
    shots = [{"id": "a", "engine": "blender"}, {"id": "b", "engine": "blender", "chain_from": "a"}]
    uyarilar = []
    oto._blender_devam_uyarilari(film, shots, uyarilar)           # sahne henuz kurulmadi
    assert uyarilar == []


def test_devam_uyarisi_uygulanamayan_ve_zincirden_once_kurulan_sahnede_verilir(tmp_path):
    film = _blender_film(tmp_path)
    shots = [{"id": "a", "engine": "blender"}, {"id": "b", "engine": "blender", "chain_from": "a"},
             {"id": "c", "engine": "blender", "chain_from": "b"}, {"id": "d", "engine": "blender", "chain_from": "c"}]
    _devam_sahnesi(film, "b", {"devam_kaynak": "a"})                                   # uygulanmis: sessiz
    _devam_sahnesi(film, "c", {"devam_uyari": "chain_from=b: farkli mekan (x / y); kamera devami uygulanmadi."})
    _devam_sahnesi(film, "d", {"lens_mm": 24.0})                                       # zincirden once kurulmus
    uyarilar = []
    oto._blender_devam_uyarilari(film, shots, uyarilar)
    assert len(uyarilar) == 2
    assert any(u.startswith("c:") and "farkli mekan" in u for u in uyarilar)
    assert any(u.startswith("d:") and "once kurulmus" in u for u in uyarilar)


def test_edit_json_dissolve_efekt_zamani_kopru_ve_muzik_basi_kirpma(tmp_path, monkeypatch):
    film = _blender_film(tmp_path)
    (film / "04_cekim" / "takes").mkdir(parents=True, exist_ok=True)
    for sid in ("sc01_sh01", "sc01_sh02"):
        (film / "04_cekim" / "takes" / f"{sid}__blender.mp4").write_bytes(b"mp4")
    (film / "04_cekim" / "take-log.csv").write_text(
        LOG_BASLIK + "sc01_sh01,blender,OK,,sc01_sh01__blender,SECILDI,\nsc01_sh02,blender,OK,,sc01_sh02__blender,SECILDI,\n",
        encoding="utf-8")
    (film / "06_ses" / "muzik").mkdir(parents=True, exist_ok=True)
    (film / "06_ses" / "muzik" / "MX_tam.wav").write_bytes(b"w")
    monkeypatch.setattr(oto, "_muzik_bas_sessizligi", lambda y: 0.75)
    monkeypatch.setattr(oto, "_klip_sureleri", lambda f, e: [5.0, 5.0])
    monkeypatch.setattr(oto, "_gecisleri_esle", lambda f, k, fps: [k[0], {**k[1], "gecis": "dissolve", "gecis_sn": 0.25}])
    monkeypatch.setattr(oto, "_sfx_ogeleri", lambda f: [{"id": "e1", "out": "06_ses/sfx/e1.wav", "rol": "effects", "gain_db": -6,
                                                         "yerlesim": [{"at": 5.3, "sure": 3.0}]}])
    (film / "06_ses" / "sfx").mkdir(parents=True, exist_ok=True)
    (film / "06_ses" / "sfx" / "e1.wav").write_bytes(b"w")
    monkeypatch.setattr(oto, "_sfx_gercek_sureye_esle", lambda f, e, s: s)
    monkeypatch.setattr(oto, "_olay_sfx_yerlestir", lambda f, e: [])
    ed = oto._edit_json_hazirla(film)
    muzik = next(x for x in ed["ses"] if x["rol"] == "music")
    assert muzik["trim"] == 0.7 and muzik["fade_in"] == 0.05
    efekt = next(x for x in ed["ses"] if x["rol"] == "effects")
    assert efekt["kopru"] is True and efekt["at"] == round(5.3 - 0.25 - 0.25, 3)       # dissolve -0.25, kopru -0.25
    assert efekt["gain_db"] == -3.0                                                      # -6 + EFEKT_KAZANC_ARTIS_DB

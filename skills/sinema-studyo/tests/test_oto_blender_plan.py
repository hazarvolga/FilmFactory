"""Pilot ve Blender plani: engine=blender planlari icin sahne-kur + cekim (--onay kapisi), hata ve bitis durumu."""
import json
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
sys.path.insert(0, str(Path(__file__).resolve().parent))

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
            (film / "04_cekim" / "takes" / f"{sid}__blender.mp4").write_bytes(b"mp4")
        elif komut == "kurgu":
            (film / "05_kurgu" / "rough").mkdir(parents=True, exist_ok=True)
            (film / "05_kurgu" / "rough" / "r.mp4").write_bytes(b"mp4")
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
    assert "Blender" in mesaj and "dk" in mesaj and "yeniden baslatin" in mesaj


def test_ikinci_kosu_onaylar_her_plan_icin_sahne_kur_sonra_cekim_ve_kurguya_gecer(tmp_path):
    film = _blender_film(tmp_path)
    run, calls = _runner(film)
    _kos(film, run)
    rc, r = _kos(film, run)
    assert rc == 0, r.get("son_hata")
    sirali = [(a[0], a[a.index("--plan") + 1] if a[0] == "sahne-kur" else a[a.index("--shot") + 1]) for k, a in calls if k == "blender"]
    assert sirali == [("sahne-kur", "sc01_sh01"), ("cekim", "sc01_sh01"), ("sahne-kur", "sc01_sh02"), ("cekim", "sc01_sh02")]
    cekim = next(a for k, a in calls if k == "blender" and a[0] == "cekim")
    assert "--onay" in cekim and cekim[cekim.index("--motor") + 1] == "eevee"
    assert any(k == "kurgu" for k, _ in calls)
    assert r["durum"] == "tamam"
    onay = _oto_json(film)["blender_cekim_onay"]
    assert onay["kaynak"] == "yonetmen" and "blender_cekim_bekliyor" not in _oto_json(film)


def test_cekim_hatasi_gui_icin_hata_durumu_ve_mesaj_birakir_kurguya_gecmez(tmp_path):
    film = _blender_film(tmp_path)
    run, calls = _runner(film, rc_cekim=1)
    _kos(film, run)
    rc, r = _kos(film, run)
    assert rc == 1 and r["durum"] == "hata"
    assert "blender_cekim" in r["son_hata"] and "kamera yok" in r["son_hata"]
    assert not any(k == "kurgu" for k, _ in calls)
    assert _oto_json(film)["durum"] == "hata"


def test_hatadan_sonra_yeniden_baslatma_onayi_tekrar_istemez(tmp_path):
    film = _blender_film(tmp_path)
    run, _ = _runner(film, rc_cekim=1)
    _kos(film, run)
    _kos(film, run)
    run2, calls2 = _runner(film)
    rc, r = _kos(film, run2)
    assert rc == 0 and r["durum"] == "tamam"
    assert any(k == "blender" and a[0] == "cekim" for k, a in calls2)


def test_cekim_adimi_blender_planlarinin_hepsi_cekilince_tamam_olur(tmp_path):
    film = _blender_film(tmp_path)
    cekim = lambda: next(a for a in oto.durum_hesapla(film)["adimlar"] if a["id"] == "cekim")  # noqa: E731
    assert cekim()["durum"] == "bekliyor"
    (film / "04_cekim").mkdir(exist_ok=True)
    (film / "04_cekim" / "take-log.csv").write_text(LOG_BASLIK + "sc01_sh01,blender,,,sc01_sh01__blender,,\n", encoding="utf-8")
    assert cekim()["durum"] == "bekliyor" and "1/2" in cekim()["ozet"] and "Blender" in cekim()["ozet"]
    (film / "04_cekim" / "take-log.csv").write_text(
        LOG_BASLIK + "sc01_sh01,blender,,,a,,\nsc01_sh02,blender,,,b,,\n", encoding="utf-8")
    assert cekim()["durum"] == "tamam"


def test_blender_ve_h3_karisik_filmde_h3_kapisi_korunur(tmp_path):
    film = _blender_film(tmp_path, motorlar=("blender", "h3"))
    assert oto.durum_hesapla(film)["h3_lisans_gerekli"] is True


def test_blender_onay_parametresi_ilk_kosuda_bekletmeden_calistirir_ve_onayi_kaydeder(tmp_path):
    film = _blender_film(tmp_path)
    run, calls = _runner(film)
    rc, r = _kos(film, run, blender_onay=True)
    assert rc == 0 and r["durum"] == "tamam", r.get("son_hata")
    assert sum(1 for k, a in calls if k == "blender" and a[0] == "cekim") == 2
    assert _oto_json(film)["blender_cekim_onay"]["kaynak"] == "yonetmen"


def test_blender_onay_dry_run_onay_kaydetmez(tmp_path):
    film = _blender_film(tmp_path)
    rc, _ = oto.baslat(film, durak=2, dry_run=True, blender_onay=True)
    assert rc == 0
    assert not (film / "oto.json").exists() or "blender_cekim_onay" not in _oto_json(film)


def test_cli_blender_onay_bayragi_taninir():
    import subprocess
    cikti = subprocess.run([sys.executable, str(SCRIPTS_DIR / "oto.py"), "baslat", "--help"], capture_output=True, text=True).stdout
    assert "--blender-onay" in cikti

"""Dalga B13: oto'ya uretim kapilari, opsiyonel Blender sahne-kur ve pickup/kurtarma dongusu."""
import json
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _pickup  # noqa: E402
import _kurtarma  # noqa: E402
import oto  # noqa: E402
from test_oto import _seed_film  # noqa: E402


def _durak2_film(tmp_path, h3_ok=True):
    film = _seed_film(tmp_path, h3_ok=h3_ok)
    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    sl["shots"] = [{"id": "sc01_sh02", "engine": "h3", "duration_s": 4.0}]
    (film / "03_previz" / "shotlist.json").write_text(json.dumps(sl), encoding="utf-8")
    (film / "continuity.json").write_text(json.dumps({"characters": {}, "locations": {"ofis": {}, "sahil": {}}}), encoding="utf-8")
    (film / "06_ses" / "cue_sheet.json").write_text(json.dumps({"cues": []}), encoding="utf-8")
    return film


def _runner(film, rc_blender=0):
    calls = []

    def run(komut, args):
        calls.append((komut, list(args)))
        if komut == "cekim":
            (film / "04_cekim" / "takes").mkdir(parents=True, exist_ok=True)
            (film / "04_cekim" / "takes" / "sc01_sh02__taslak__s42.mp4").write_bytes(__import__("yardimci").gecerli_minik_mp4())
            (film / "04_cekim" / "take-log.csv").write_text(
                "shot,katman,kapi,gurultu,take,karar,not\nsc01_sh02,taslak,GECTI,0.1,sc01_sh02__taslak__s42,,\n", encoding="utf-8")
        elif komut == "kurgu":
            (film / "05_kurgu" / "rough").mkdir(parents=True, exist_ok=True)
            __import__("yardimci").imzali_kaba_kurgu(film, "r.mp4")   # gercek kurgu_cikar: bagli dosyalar + imza
        elif komut == "blender":
            return rc_blender, "", "blender yok" if rc_blender else ""
        return 0, "ok", ""

    return run, calls


def _kos(film, run, **kw):
    return oto.baslat(film, durak=2, calistir=run, mlx_bosalt_fn=lambda: None, **kw)


def test_cekim_yeniden_dene_gecer_ve_varsayilan_max(tmp_path):
    film = _durak2_film(tmp_path)
    run, calls = _runner(film)
    rc, rapor = _kos(film, run)
    assert rc == 0, rapor.get("son_hata")
    args = next(a for k, a in calls if k == "cekim")
    assert args[args.index("--yeniden-dene") + 1] == str(_kurtarma.MAX_DENEME)
    run2, calls2 = _runner(_durak2_film(tmp_path / "b"))
    film2 = next(iter((tmp_path / "b").iterdir()))
    _kos(film2, run2, yeniden_dene=0)
    a2 = next(a for k, a in calls2 if k == "cekim")
    assert a2[a2.index("--yeniden-dene") + 1] == "0"


def test_blender_varsayilan_kapali(tmp_path):
    film = _durak2_film(tmp_path)
    run, calls = _runner(film)
    rc, _ = _kos(film, run)
    assert rc == 0
    assert not any(k == "blender" for k, _ in calls)
    _, dry = oto.baslat(film, durak=2, dry_run=True)
    assert not any(x["adim"] == "blender_sahne" for x in dry["calistirilan"])


def test_blender_bayrakli_ilk_kosu_onay_icin_durur_ikincisi_calistirir(tmp_path):
    film = _durak2_film(tmp_path)
    run, calls = _runner(film)
    rc, r1 = _kos(film, run, blender_sahne=True)
    assert rc == 0 and r1["durum"] == "duraklatildi"
    assert not any(k == "blender" for k, _ in calls)
    assert not any(k == "cekim" for k, _ in calls)          # GPU cekim baslamadi
    assert _json(film / "oto.json")["blender_sahne_bekliyor"] is True

    rc, r2 = _kos(film, run, blender_sahne=True)
    assert rc == 0, r2.get("son_hata")
    bl = [a for k, a in calls if k == "blender"]
    assert [a[0] for a in bl] == ["set-kur", "set-kur", "sahne-kur"]
    assert {a[a.index("--mekan") + 1] for a in bl if a[0] == "set-kur"} == {"ofis", "sahil"}
    assert "--tumu" in bl[-1]
    # tek seferlik: ucuncu kosuda yeniden calismaz
    n = len(bl)
    _kos(film, run, blender_sahne=True)
    assert len([1 for k, _ in calls if k == "blender"]) == n


def test_blender_hatasi_uyaridir_pilotu_durdurmaz(tmp_path):
    film = _durak2_film(tmp_path)
    run, calls = _runner(film, rc_blender=1)
    _kos(film, run, blender_sahne=True)
    rc, rapor = _kos(film, run, blender_sahne=True)
    assert rc == 0
    assert any(u.startswith("[blender]") for u in rapor["uyarilar"])
    assert any(k == "cekim" for k, _ in calls)


def test_blender_dry_run_planlar_yalniz_bayrakla(tmp_path):
    film = _durak2_film(tmp_path)
    _, dry = oto.baslat(film, durak=2, dry_run=True, blender_sahne=True)
    assert [x["komut"][1] for x in dry["calistirilan"] if x["adim"] == "blender_sahne"] == ["set-kur", "set-kur", "sahne-kur"]


def test_kapilar_uyari_olarak_yuzeylenir_engellemez(tmp_path, monkeypatch):
    film = _durak2_film(tmp_path)
    sahte = {"durum": "blok", "hazir": False, "script_gate": {"durum": "ok", "maddeler": []},
             "look_gate": {"durum": "ok", "maddeler": []},
             "production_gate": {"durum": "blok", "maddeler": [{"id": "x", "ad": "X", "durum": "blok", "detay": "eksik"}]},
             "editorial_gate": {"durum": "uyari", "maddeler": [{"id": "y", "ad": "Y", "durum": "uyari", "detay": "master yok"}]}}
    monkeypatch.setattr(oto._uretim_kapilari, "dort_kapi_raporu", lambda f: sahte)
    run, calls = _runner(film)
    rc, rapor = _kos(film, run)
    assert rc == 0                                    # blok bile pilotu durdurmaz
    assert any("production_gate/x (blok)" in u for u in rapor["uyarilar"])
    assert {k["asama"] for k in rapor["kapilar"]} == {"durak2_cekim_oncesi", "durak2_kurgu_sonrasi"}
    assert all("--kapi-atla" not in a for _, a in calls)
    sl = _json(film / "03_previz" / "shotlist.json")
    assert sl["h3_lisans_kabul"] is True              # dokunulmadi (seed degeri)


def test_kapi_raporu_hatasi_pilotu_dusurmez(tmp_path, monkeypatch):
    film = _durak2_film(tmp_path)

    def patla(f):
        raise RuntimeError("bozuk")

    monkeypatch.setattr(oto._uretim_kapilari, "dort_kapi_raporu", patla)
    run, _ = _runner(film)
    rc, rapor = _kos(film, run)
    assert rc == 0
    assert any("rapor uretilemedi" in u for u in rapor["uyarilar"])


def test_bekleyen_pickup_cekim_sonrasi_raporlanir_otomatik_cekilmez(tmp_path):
    film = _durak2_film(tmp_path)
    _pickup.pickup_ekle(film, "sc01_sh02", "insert", "yakin plan eksik", hedef_sure_s=2.0)
    run, calls = _runner(film)
    rc, rapor = _kos(film, run)
    assert rc == 0
    assert len(rapor["bekleyen_pickuplar"]) == 1
    assert rapor["bekleyen_pickuplar"][0]["kaynak_shot"] == "sc01_sh02"
    assert any(u.startswith("[pickup]") for u in rapor["uyarilar"])
    assert sum(1 for k, _ in calls if k == "cekim") == 1   # pickup icin ek cekim yok


def test_durak1_kapi_ozeti_ve_sira_korunur(tmp_path, tam_otomatik):
    from test_oto import _mock_runner_for
    film = _seed_film(tmp_path)
    run, calls = _mock_runner_for(film)
    rc, rapor = oto.baslat(film, durak=1, calistir=run)
    assert rc == 0
    assert [k["asama"] for k in rapor["kapilar"]] == ["durak1"]
    assert [a[0] for k, a in calls if k == "hikaye"][:4] == ["sinopsis", "onayla", "sahneler", "senaryo"]


def _json(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))

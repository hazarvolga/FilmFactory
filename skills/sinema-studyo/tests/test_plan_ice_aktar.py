"""hikaye plan-ice-aktar / anlatim-tur ve oto Durak 1 dogrudan yol (plan listesi)."""
import json
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import hikaye  # noqa: E402
import oto  # noqa: E402
from _ornek_anlatim import ORNEK_ANLATIM  # noqa: E402
from test_oto import _mock_runner_for, _seed_film  # noqa: E402

SABLON = {"id": "sc01_sh01", "scene": 1, "priority": "HERO", "size": "Extreme wide shot", "duration_s": 6, "action": "",
          "start_state": "", "purpose": "Establish the place and the scale", "characters": [], "location": "", "time": ""}


def _film(tmp_path, anlatim=ORNEK_ANLATIM, shots=None):
    film = _seed_film(tmp_path)
    (film / "00_brief" / "anlatim.md").write_text(anlatim, encoding="utf-8")
    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    sl["shots"] = [dict(SABLON)] if shots is None else shots
    (film / "03_previz" / "shotlist.json").write_text(json.dumps(sl), encoding="utf-8")
    return film


def _kos(capsys, *args):
    capsys.readouterr()
    hikaye.main(list(args) + ["--json"])
    return json.loads(capsys.readouterr().out.strip().splitlines()[-1])


def _shots(film):
    return json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))["shots"]


def test_dry_run_hicbir_sey_yazmaz(tmp_path, capsys):
    film = _film(tmp_path)
    once = (film / "03_previz" / "shotlist.json").read_bytes()
    r = _kos(capsys, "plan-ice-aktar", str(film))
    assert r["yazildi"] is False and len(r["planlar"]) == 17 and r["sahneler"] == 17
    assert (film / "03_previz" / "shotlist.json").read_bytes() == once
    assert not (film / "02_senaryo" / "senaryo.json").exists()
    assert not list((film / "03_previz").glob("*.bak"))


def test_yaz_sablonu_degistirir_harf_ekli_kimlik_ve_sure(tmp_path, capsys):
    film = _film(tmp_path)
    r = _kos(capsys, "plan-ice-aktar", str(film), "--yaz")
    assert r["yazildi"] is True and len(r["planlar"]) == 17 and r["sahneler"] == 17 and r["yedek"]
    assert Path(r["yedek"]).exists()
    planlar = {p["id"]: p for p in _shots(film)}
    assert len(planlar) == 17 and "sc03_sh01b" in planlar
    assert planlar["sc03_sh01"]["duration_s"] == 3.75
    assert planlar["sc03_sh01"]["continuity_note"] == "Revize · Uzun 3.75 sn"
    assert planlar["sc01_sh01"]["action"].startswith("Sabaha karsi sise gomulu")       # sablon degisti
    assert planlar["sc01_sh01"]["kaynak_satir"].startswith("1. sc01_sh01")
    assert planlar["sc03_sh01b"]["continuity_note"] == "Yeni Pik"
    assert planlar["sc03_sh01b"]["scene"] == 3
    sen = json.loads((film / "02_senaryo" / "senaryo.json").read_text(encoding="utf-8"))
    assert len(sen["sahneler"]) == 17 and sen["sahneler"][10]["planlar"] == ["sc03_sh01b"]
    assert sen["sahneler"][0]["ozet"] == planlar["sc01_sh01"]["action"]
    assert sen["sahneler"][0]["kaynak"] == "plan_listesi"


def test_onay_yazmaz_sahneler_taslak(tmp_path, capsys):
    film = _film(tmp_path)
    _kos(capsys, "plan-ice-aktar", str(film), "--yaz")
    d = hikaye.durum_hesapla(film)
    assert d["senaryo"]["durum"] == "taslak" and d["senaryo"]["onay"] is None
    h = json.loads((film / "02_senaryo" / "hikaye.json").read_text(encoding="utf-8"))
    assert "onay" not in (h.get("senaryo") or {})


def test_idempotent(tmp_path, capsys):
    film = _film(tmp_path)
    _kos(capsys, "plan-ice-aktar", str(film), "--yaz")
    once = ((film / "03_previz" / "shotlist.json").read_bytes(), (film / "02_senaryo" / "senaryo.json").read_bytes())
    yedekler = len(list((film / "03_previz").glob("*.bak")))
    r = _kos(capsys, "plan-ice-aktar", str(film), "--yaz")
    assert r["yazildi"] is False and r["planlar"] == [] and r["sahneler"] == 0 and len(r["atlanan"]) == 17
    assert ((film / "03_previz" / "shotlist.json").read_bytes(), (film / "02_senaryo" / "senaryo.json").read_bytes()) == once
    assert len(list((film / "03_previz").glob("*.bak"))) == yedekler


def test_uretilmis_plana_dokunmaz(tmp_path, capsys):
    uretilmis = {"id": "sc01_sh02", "scene": 1, "action": "Yonetmenin elle yazdigi", "keyframe": "03_previz/keyframes/a.png",
                 "niyet": {"soz": "x"}}
    film = _film(tmp_path, shots=[dict(SABLON), uretilmis])
    r = _kos(capsys, "plan-ice-aktar", str(film), "--yaz")
    assert {"id": "sc01_sh02", "neden": "dolu plan (icerik, keyframe, niyet ya da take var); dokunulmadi"} in r["atlanan"]
    assert "sc01_sh02" not in r["planlar"] and len(r["planlar"]) == 16
    assert next(p for p in _shots(film) if p["id"] == "sc01_sh02") == uretilmis


def test_takeli_sablon_korunur(tmp_path, capsys):
    film = _film(tmp_path)
    (film / "04_cekim").mkdir()
    (film / "04_cekim" / "take-log.csv").write_text("shot,take,karar\nsc01_sh01,1,SECILDI\n", encoding="utf-8")
    r = _kos(capsys, "plan-ice-aktar", str(film), "--yaz")
    assert "sc01_sh01" not in r["planlar"]
    assert any(a["id"] == "sc01_sh01" for a in r["atlanan"])
    assert next(p for p in _shots(film) if p["id"] == "sc01_sh01")["action"] == ""


def test_mevcut_baska_sahne_varsa_yeniden_ister(tmp_path, capsys):
    film = _film(tmp_path)
    (film / "02_senaryo" / "senaryo.json").write_text(json.dumps({"sahneler": [{"id": "s01", "no": 1, "baslik": "x"}]}), encoding="utf-8")
    with pytest.raises(SystemExit) as e:
        hikaye.main(["plan-ice-aktar", str(film), "--yaz"])
    assert e.value.code == 5
    r = _kos(capsys, "plan-ice-aktar", str(film), "--yaz", "--yeniden")
    assert r["sahneler"] == 17
    assert list((film / "02_senaryo").glob("senaryo.json.*.v1.bak"))


def test_plan_satiri_yoksa_hata(tmp_path):
    film = _film(tmp_path, anlatim="Bir film.")
    with pytest.raises(SystemExit) as e:
        hikaye.main(["plan-ice-aktar", str(film)])
    assert e.value.code == 2


def test_anlatim_kaydi_turu_saklar_ve_elle_tur_korunur(tmp_path, capsys):
    film = _seed_film(tmp_path)
    hikaye.main(["anlatim", str(film), "--metin", ORNEK_ANLATIM, "--json"])
    capsys.readouterr()
    k = hikaye.anlatim_tur_kaydi(film)
    assert k["tur"] == "plan_listesi" and k["otomatik"] is True and k["kanit"]["pik_satir"] == 17
    r = _kos(capsys, "anlatim-tur", str(film), "--tur", "fikir")
    assert r["anlatim_tur"]["tur"] == "fikir" and r["anlatim_tur"]["otomatik"] is False
    hikaye.main(["anlatim", str(film), "--metin", ORNEK_ANLATIM + "\n", "--json"])
    capsys.readouterr()
    assert hikaye.anlatim_tur_kaydi(film)["tur"] == "fikir"          # elle secim yenilemede ezilmez
    r = _kos(capsys, "anlatim-tur", str(film))
    assert r["anlatim_tur"]["tur"] == "plan_listesi" and r["anlatim_tur"]["otomatik"] is True
    with pytest.raises(SystemExit) as e:
        hikaye.main(["anlatim-tur", str(film), "--tur", "roman"])
    assert e.value.code == 2


def test_eski_film_alansiz_fikir_yolu(tmp_path):
    film = _film(tmp_path)          # anlatim plan listesi ama tur kayitli degil
    assert hikaye.anlatim_tur_kaydi(film) is None
    assert hikaye.dogrudan_mi(film) is False
    d = hikaye.durum_hesapla(film)
    assert d["sinopsis"]["durum"] == "yok" and d["anlatim_tur_kayitli"] is False
    assert d["anlatim_tur"]["tur"] == "plan_listesi"        # GUI'de gosterim icin anlik algi, yazilmaz
    assert not (film / "02_senaryo" / "hikaye.json").exists()


def test_durum_sinopsis_atlandi_ve_senaryo_bayat(tmp_path, capsys):
    film = _film(tmp_path)
    hikaye.anlatim_tur_yaz(film)
    _kos(capsys, "plan-ice-aktar", str(film), "--yaz")
    d = hikaye.durum_hesapla(film)
    assert d["sinopsis"]["durum"] == "atlandi (plan_listesi)" and d["sinopsis"]["ham_durum"] == "yok"
    assert d["senaryo"]["durum"] == "taslak"
    (film / "00_brief" / "anlatim.md").write_text(ORNEK_ANLATIM + "\n18. sc05_sh01 · Ek: yeni.\n", encoding="utf-8")
    assert hikaye.durum_hesapla(film)["senaryo"]["durum"] == "bayat"


def test_turetilmis_sinopsis_isaretlenir(tmp_path):
    film = _film(tmp_path)
    hikaye.anlatim_tur_yaz(film)
    istekler = []

    def sahte(govde):
        istekler.append(govde)
        return {"choices": [{"message": {"content": "Kisa ozet."}}]}

    a = type("A", (), {"film": str(film), "yeniden": False, "json": True})()
    hikaye.k_sinopsis(a, gonder=sahte)
    assert "TURETILMIS" in istekler[0]["messages"][0]["content"]
    d = hikaye.durum_hesapla(film)["sinopsis"]
    assert d["turetilmis"] is True and d["ham_durum"] == "taslak"


def test_oto_durak1_plan_listesi_dalı(tmp_path):
    film = _film(tmp_path)
    hikaye.anlatim_tur_yaz(film)
    run, calls = _mock_runner_for(film)
    rc, rapor = oto.baslat(film, durak=1, dry_run=True)
    assert rc == 0
    alt = [x["komut"][1] for x in rapor["calistirilan"] if x["komut"][0] == "hikaye"]
    assert "sinopsis" not in alt and "sahneler" not in alt
    assert "plan-ice-aktar" in alt


def test_oto_durak1_gercek_kosu_sinopsis_sahneler_llm_yok(tmp_path, tam_otomatik):
    film = _film(tmp_path)
    hikaye.anlatim_tur_yaz(film)
    run, calls = _mock_runner_for(film)

    def runner(komut, args):
        if komut == "hikaye" and args[0] == "plan-ice-aktar":
            calls.append((komut, list(args)))
            hikaye.main(["plan-ice-aktar", args[1], "--yaz", "--json"])
            return 0, "ok", ""
        return run(komut, args)

    rc, rapor = oto.baslat(film, durak=1, dry_run=False, calistir=runner)
    assert rc == 0, rapor.get("son_hata")
    hik = [a[0] for k, a in calls if k == "hikaye"]
    assert hik[0] == "plan-ice-aktar"
    assert "sinopsis" not in hik and "sahneler" not in hik
    assert len(_shots(film)) == 17

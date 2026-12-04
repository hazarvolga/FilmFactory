"""Faz B / B6: `sinema.py blender qa|atmosfer|hava|turntable` alt komutlari. Gercek Blender yok."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _blender_atmosfer_renk as ar  # noqa: E402
import _blender_paket as bp  # noqa: E402
import blender_kopru as bko  # noqa: E402

SINEMA = Path(__file__).resolve().parent.parent / "scripts" / "sinema.py"


def _film(tmp_path):
    film = tmp_path / "cli-film"
    (film / "03_previz" / "blender").mkdir(parents=True)
    (film / "01_bible" / "referans" / "mekan").mkdir(parents=True)
    (film / "01_bible" / "referans" / "nesne").mkdir(parents=True)
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": [{"id": "sh01", "scene": 2}]}), encoding="utf-8")
    (film / "continuity.json").write_text(json.dumps({"objects": {"fener": {"glb": "01_bible/referans/nesne/fener.glb"}}}),
                                          encoding="utf-8")
    (film / "03_previz" / "blender" / "sh01.blend").write_bytes(b"B")
    (film / "01_bible" / "referans" / "mekan" / "liman.blend").write_bytes(b"B")
    (film / "01_bible" / "referans" / "nesne" / "fener.glb").write_bytes(b"glTF")
    return film.resolve()


@pytest.fixture
def sahte(monkeypatch):
    planlar = []

    def calistir_plan(plan, **_):
        planlar.append(plan)
        return {"ok": True, "islem": plan["islem"], "cikti_blend": plan["cikti_blend"], "sonuc": {"ok": True}}

    monkeypatch.setattr(bp, "calistir_plan", calistir_plan)
    return planlar


def _cikti(capsys):
    return json.loads(capsys.readouterr().out.strip().splitlines()[-1])


def test_dort_alt_komut_argparse(tmp_path, sahte, capsys):
    film = str(_film(tmp_path))
    bko.main(["qa", film, "--plan", "sh01", "--profil", "game", "--gorsel", "--json"])
    assert _cikti(capsys)["islem"] == "qa"
    bko.main(["atmosfer", film, "--plan", "sh01", "--zaman", "golden", "--bulut", "0.3", "--gorus-m", "400",
              "--yon", "90", "--json"])
    sonuc = _cikti(capsys)
    assert sonuc["renk_onerisi"]["yazildi"] is True and sonuc["renk_onerisi"]["sahne"] == "2"
    bko.main(["hava", film, "--plan", "sh01", "--tur", "kar", "--siddet", "heavy", "--kar-kati", "0.6", "--simsek", "1",
              "--json"])
    assert _cikti(capsys)["islem"] == "hava"
    bko.main(["turntable", film, "--grup", "nesne", "--ad", "fener", "--boyut", "256x256", "--fon", "--onay", "--json"])
    assert _cikti(capsys)["islem"] == "turntable"
    assert [p["islem"] for p in sahte] == ["qa", "atmosfer", "hava", "turntable"]
    qa, atm, hava, tt = sahte
    assert [a["betik"] for a in qa["adimlar"]] == ["qa_check", "review_shots"] and qa["adimlar"][0]["kw"]["profile"] == "game"
    assert atm["adimlar"][0]["kw"]["fog_visibility"] == 400.0 and atm["adimlar"][0]["kw"]["heading"] == 90.0
    assert [a["betik"] for a in hava["adimlar"]] == ["precipitation", "surface_weather", "lightning"]
    assert hava["adimlar"][0]["kw"]["type"] == "snow" and hava["adimlar"][1]["kw"] == {"snow": 0.6}
    assert tt["job_veri"]["render"]["boyut"] == [256, 256] and tt["adimlar"][0]["kw"]["backdrop"] is True


def test_sadece_plan_calistirmaz_ve_renk_onizler(tmp_path, sahte, capsys):
    film = _film(tmp_path)
    bko.main(["atmosfer", str(film), "--plan", "sh01", "--zaman", "night", "--sadece-plan", "--json"])
    plan = _cikti(capsys)
    assert sahte == [] and plan["renk"]["yazilir"] is True and plan["renk"]["extra"] == plan["renk_onerisi"]
    assert not (film / "07_renk").exists() and not (film / "04_cekim").exists()
    bko.main(["atmosfer", str(film), "--plan", "sh01", "--zaman", "night", "--renk-yazma", "--sadece-plan", "--json"])
    assert _cikti(capsys)["renk"]["yazilir"] is False


def test_renk_yazma_bayragi_gercek_iste(tmp_path, sahte, capsys):
    film = _film(tmp_path)
    bko.main(["atmosfer", str(film), "--plan", "sh01", "--zaman", "golden", "--renk-yazma", "--json"])
    assert _cikti(capsys)["renk_onerisi"]["yazildi"] is False
    assert not (film / "07_renk" / "grade.json").exists()
    assert (film / ar.YAN_REL).is_file()


@pytest.mark.parametrize("argv", [
    ["atmosfer", "{f}", "--plan", "sh01", "--zaman", "dusk"],
    ["hava", "{f}", "--plan", "sh01", "--tur", "dolu"],
    ["hava", "{f}", "--plan", "sh01", "--tur", "kar", "--siddet", "asiri"],
    ["turntable", "{f}", "--grup", "mekan", "--ad", "liman"],
])
def test_gecersiz_zaman_tur_siddet_reddi(tmp_path, sahte, argv):
    film = str(_film(tmp_path))
    with pytest.raises(SystemExit) as exc:
        bko.main([a.replace("{f}", film) for a in argv])
    assert exc.value.code == 2 and sahte == []


@pytest.mark.parametrize("argv", [
    ["atmosfer", "{f}", "--plan", "sh01", "--zaman", "golden", "--bulut", "1.2"],
    ["atmosfer", "{f}", "--plan", "sh01", "--zaman", "golden", "--bulut", "-0.1"],
    ["hava", "{f}", "--plan", "sh01", "--tur", "yagmur", "--islaklik", "1.5"],
    ["hava", "{f}", "--plan", "sh01", "--tur", "yagmur", "--birikinti", "-1"],
])
def test_bulut_ve_islaklik_sinir_disi(tmp_path, sahte, argv, capsys):
    film = str(_film(tmp_path))
    with pytest.raises(SystemExit) as exc:
        bko.main([a.replace("{f}", film) for a in argv])
    assert exc.value.code == 1 and sahte == []
    assert "arasinda" in capsys.readouterr().err


def test_max_parcacik_ust_sinir(tmp_path, sahte, capsys):
    film = str(_film(tmp_path))
    with pytest.raises(SystemExit):
        bko.main(["hava", film, "--plan", "sh01", "--tur", "yagmur", "--max-parcacik", "400001"])
    bko.main(["hava", film, "--plan", "sh01", "--tur", "yagmur", "--max-parcacik", "400000", "--sadece-plan", "--json"])
    assert _cikti(capsys)["adimlar"][0]["kw"]["max_count"] == 400000


def test_hava_turu_kaldir_disinda_zorunlu(tmp_path, sahte):
    film = _film(tmp_path)
    with pytest.raises(SystemExit):
        bko.main(["hava", str(film), "--plan", "sh01"])
    (film / "03_previz" / "blender" / "sh01.hava.blend").write_bytes(b"B")
    bko.main(["hava", str(film), "--plan", "sh01", "--kaldir", "--json"])
    assert sahte[-1]["adimlar"] == [{"betik": "surface_weather", "kw": {"remove": True}}]
    assert sahte[-1]["cikti_blend"] == "03_previz/blender/sh01.havasiz.blend"


def test_qa_hedef_tam_bir_tane(tmp_path, sahte):
    film = str(_film(tmp_path))
    for argv in (["qa", film], ["qa", film, "--plan", "sh01", "--mekan", "liman"], ["qa", film, "--grup", "nesne"]):
        with pytest.raises(SystemExit):
            bko.main(argv)
    assert sahte == []


def test_turntable_onaysiz_tahmin_verir_calistirmaz(tmp_path, sahte, capsys):
    film = str(_film(tmp_path))
    with pytest.raises(SystemExit) as exc:
        bko.main(["turntable", film, "--grup", "nesne", "--ad", "fener"])
    assert exc.value.code == 1 and sahte == []
    assert "onay gerekli" in capsys.readouterr().err


def test_durum_surum_uygun_alani(monkeypatch):
    monkeypatch.setattr(bko, "blender_bul", lambda app_glob=None: ("/x/Blender", ["/x/Blender"]))
    monkeypatch.setattr(bko, "_surum", lambda b: "Blender 5.2.1")
    assert bko.durum()["surum_uygun"] is True
    monkeypatch.setattr(bko, "_surum", lambda b: "Blender 4.5.0")
    assert bko.durum()["surum_uygun"] is False
    monkeypatch.setattr(bko, "blender_bul", lambda app_glob=None: (None, []))
    assert bko.durum()["surum_uygun"] is False


def test_sinema_py_blender_yonlendirmesi(tmp_path):
    film = _film(tmp_path)
    r = subprocess.run([sys.executable, str(SINEMA), "blender", "qa", str(film), "--plan", "sh01", "--audit",
                        "--sadece-plan", "--json"], capture_output=True, text=True, timeout=60)
    assert r.returncode == 0, r.stderr
    plan = json.loads(r.stdout.strip().splitlines()[-1])
    assert plan["islem"] == "qa" and [a["betik"] for a in plan["adimlar"]] == ["qa_check", "scene_audit"]
    assert not (film / "04_cekim").exists()

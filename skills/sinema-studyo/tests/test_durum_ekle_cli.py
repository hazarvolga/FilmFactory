"""sinema.py durum-ekle alt komutu (_asset_state.durum_ekle CLI'si) testleri."""
import json
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
SINEMA = SCRIPTS / "sinema.py"


def _calistir(*args):
    return subprocess.run(
        [sys.executable, str(SINEMA), "durum-ekle", *map(str, args)],
        capture_output=True, text=True, timeout=60,
    )


def _film(tmp_path: Path) -> Path:
    film = tmp_path / "film"
    film.mkdir()
    return film


def test_durum_ekle_yazar_ve_json_basar(tmp_path):
    film = _film(tmp_path)
    r = _calistir(film, "kaptan", "3", "islak", "--tarif-en", "soaked coat, dripping hair", "--not-tr", "yagmur sonrasi")
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout)["durum"] == "islak"
    cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    kayit = cont["asset_states"]["kaptan"][0]
    assert kayit["sahne_no"] == 3
    assert kayit["tarif_en"] == "soaked coat, dripping hair"
    assert kayit["not_tr"] == "yagmur sonrasi"


def test_durum_ekle_ayni_sahneyi_gunceller_ve_siralar(tmp_path):
    film = _film(tmp_path)
    assert _calistir(film, "kaptan", "5", "yarali", "--tarif-en", "bandaged arm").returncode == 0
    assert _calistir(film, "kaptan", "2", "temiz", "--tarif-en", "clean uniform").returncode == 0
    assert _calistir(film, "kaptan", "5", "yanik", "--tarif-en", "burnt sleeve").returncode == 0
    liste = json.loads((film / "continuity.json").read_text(encoding="utf-8"))["asset_states"]["kaptan"]
    assert [(k["sahne_no"], k["durum"]) for k in liste] == [(2, "temiz"), (5, "yanik")]


def test_durum_ekle_gecersiz_girdi_hata_kodu(tmp_path):
    film = _film(tmp_path)
    r = _calistir(film, "kaptan", "abc", "islak", "--tarif-en", "x")
    assert r.returncode != 0
    assert not (film / "continuity.json").exists()
    r2 = _calistir(film, "kaptan", "1", "islak", "--tarif-en", "  ")
    assert r2.returncode != 0

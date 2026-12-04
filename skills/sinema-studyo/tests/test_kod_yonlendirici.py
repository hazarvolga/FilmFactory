"""Motor yonlendirici (_kod_yonlendirici): 2B/3B sablon/serbest ve Blender onerisi; salt okunur."""
import json
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _kod_tarif  # noqa: E402
import _kod_yonlendirici  # noqa: E402
import kod  # noqa: E402

SAHTE_KOK = Path(__file__).resolve().parent / "fixtures" / "kod_runtime_kok"


@pytest.fixture
def katalog(monkeypatch):
    monkeypatch.setenv("FF_KOD_RUNTIME_KOK", str(SAHTE_KOK))
    return _kod_tarif.katalog_yukle()


def _yon(metin, katalog, **ek):
    return _kod_yonlendirici.yonlendir({"id": "p1", "purpose": metin, "duration_s": 3.0, **ek}, {}, katalog)


def test_katmanlar_sabit():
    assert _kod_yonlendirici.KATMANLAR == ("2b_sablon", "2b_serbest", "3b_sablon", "3b_serbest", "blender")


def test_baslik_karti_2b_sablon(katalog):
    r = _yon("Açılış başlık kartı", katalog)
    assert r["katman"] == "2b_sablon"
    assert r["shot_id"] == "p1" and r["oneri_tarif"] is None
    assert 0 < r["guven"] <= 1 and r["gerekce"]


def test_fotogercekci_ic_mekan_blender(katalog):
    r = _yon("Fotogerçekçi iç mekân, hareket yok, masa üstünde ürün", katalog)
    assert r["katman"] == "blender"


def test_kar_firtinasi_3b_sablon_tarif_onerir(katalog):
    r = _yon("Karlı vadide kar fırtınası, heykel ortada", katalog)
    assert r["katman"] == "3b_sablon"
    t = r["oneri_tarif"]
    assert t["atmosfer"]["ad"] == "kar_firtinasi"
    assert t["ozne"]["ad"] == "heykel"
    assert t["sure_s"] == 3.0
    assert _kod_tarif.tarif_dogrula(t, katalog)[1] == []


def test_karakter_sozcugu_kar_sanilmaz(katalog):
    r = _yon("Karakter karanlık koridorda yürüyor, fotogerçekçi", katalog)
    assert r["katman"] == "blender"


def test_patlayan_kupler_donusum_ve_stil(katalog):
    r = _yon("Manga stilinde patlayan küpler", katalog)
    assert r["katman"] == "3b_sablon"
    assert r["oneri_tarif"]["donusum"]["ad"] == "patlama_toplanma"
    assert r["oneri_tarif"]["stil"] == "manga"
    assert r["oneri_tarif"]["ozne"]["ad"] == "kup_izgara"


def test_manga_ark_3b_serbest(katalog):
    r = _yon("Manga stilinde kahramanın kılıç arkı, hız çizgileri", katalog)
    assert r["katman"] == "3b_serbest"
    assert r["oneri_tarif"] is None


def test_yazi_agirlikli_2b_serbest(katalog):
    r = _yon("Ekranda kinetik tipografi ile akan şiir dizeleri", katalog)
    assert r["katman"] == "2b_serbest"


def test_katalogsuz_3b_sablon_onerilmez():
    r = _kod_yonlendirici.yonlendir({"id": "p1", "purpose": "Kar fırtınası"}, {}, {})
    assert r["katman"] != "3b_sablon"


def test_yonlendir_dosya_yazmaz(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("FF_KOD_RUNTIME_KOK", str(SAHTE_KOK))
    film = tmp_path / "film"
    (film / "03_previz").mkdir(parents=True)
    shots = [{"id": "a", "purpose": "Başlık kartı"}, {"id": "b", "purpose": "Uzayda nokta bulutu"}]
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": shots}), encoding="utf-8")
    once = {p: p.stat().st_mtime_ns for p in film.rglob("*")}
    assert kod.calistir(["yonlendir", str(film), "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert [p["katman"] for p in out["planlar"]] == ["2b_sablon", "3b_sablon"]
    assert kod.calistir(["yonlendir", str(film), "--plan", "b", "--json"]) == 0
    assert [p["shot_id"] for p in json.loads(capsys.readouterr().out)["planlar"]] == ["b"]
    assert {p: p.stat().st_mtime_ns for p in film.rglob("*")} == once

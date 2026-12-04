"""Faz 5.1: Code ile Üret tarif, katalog, yönlendirici ve denetim uçları (sinema.py çağrısı mock)."""
from __future__ import annotations

import json
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.routes import kod_uret
from gui.backend.tests.film_root import ROOT

client = TestClient(app)
SLUG = "kod-uret-film"
FILM = (ROOT / SLUG).resolve()
PLAN = "sc01_sh01"
TARIF = {"surum": 1, "katman": "3b", "sure_s": 4.0, "seed": 42,
         "atmosfer": {"ad": "kar_firtinasi", "yogunluk": 0.7}}


@pytest.fixture(scope="module", autouse=True)
def kod_filmi():
    """Yalnız geçici test kökünde, uç testlerine ayrılmış küçük bir film."""
    (FILM / "03_previz").mkdir(parents=True, exist_ok=True)
    sl = {"fps": 24, "aspect": "16:9", "shots": [{"id": PLAN, "duration_s": 4.0}, {"id": "sc01_sh02"}]}
    (FILM / "03_previz" / "shotlist.json").write_text(json.dumps(sl), encoding="utf-8")
    return FILM


@pytest.fixture
def cli(monkeypatch):
    capture = AsyncMock(return_value=(0, json.dumps({"durum": "tamam"}), ""))
    monkeypatch.setattr(kod_uret.runner, "run_capture", capture)
    start = AsyncMock(side_effect=AssertionError("bu uçlar iş başlatmaz"))
    monkeypatch.setattr(kod_uret.runner, "start_job", start)
    return capture


# --- katalog ------------------------------------------------------------------

def test_katalog_cli_cikti_gecer(cli):
    veri = {"katalog": {"atmosfer": {"sis": {"ad_tr": "Sis"}}}, "stiller": [{"id": "manga", "ad_tr": "Manga"}],
            "rendererler": ["webgpu", "webgpu-forcewebgl", "webgl"], "renderer_varsayilan": "webgpu-forcewebgl"}
    cli.return_value = (0, json.dumps(veri), "")
    r = client.get("/api/kod/katalog")
    assert r.status_code == 200, r.text
    assert r.json() == veri
    assert cli.call_args.args[0] == "kod"
    assert cli.call_args.args[1] == ["katalog", "--json"]


def test_katalog_cli_hatasi_503(cli):
    cli.return_value = (2, json.dumps({"durum": "hata", "mesaj": "katalog.json bulunamadı"}), "")
    r = client.get("/api/kod/katalog")
    assert r.status_code == 503
    assert "katalog.json" in r.json()["detail"]


# --- yönlendirici -------------------------------------------------------------

def test_yonlendir_argv(cli):
    planlar = [{"shot_id": PLAN, "katman": "3b_sablon", "gerekce": "kar", "guven": 0.8, "oneri_tarif": None}]
    cli.return_value = (0, json.dumps({"durum": "tamam", "planlar": planlar, "uyarilar": []}), "")
    r = client.get(f"/api/projects/{SLUG}/kod/yonlendir", params={"plan": PLAN})
    assert r.status_code == 200, r.text
    assert r.json()["planlar"] == planlar
    assert cli.call_args.args[1] == ["yonlendir", str(FILM), "--plan", PLAN, "--json"]


def test_yonlendir_plansiz_butun_planlar(cli):
    cli.return_value = (0, json.dumps({"durum": "tamam", "planlar": [], "uyarilar": []}), "")
    assert client.get(f"/api/projects/{SLUG}/kod/yonlendir").status_code == 200
    assert cli.call_args.args[1] == ["yonlendir", str(FILM), "--json"]


# --- tarif --------------------------------------------------------------------

def test_kod_tarif_bilinmeyen_anahtar_422(cli):
    r = client.put(f"/api/projects/{SLUG}/shots/{PLAN}/kod-tarif", json={"mod": "sablon", "renk": "kirmizi"})
    assert r.status_code == 422
    cli.assert_not_called()


def test_kod_tarif_argv_kanonik(cli):
    cli.return_value = (0, json.dumps({"durum": "yazildi", "plan": PLAN, "alanlar": {}, "tarif": TARIF}), "")
    govde = {"mod": "sablon", "tarif": TARIF, "set_id": "vadi", "stil": "manga"}
    r = client.put(f"/api/projects/{SLUG}/shots/{PLAN}/kod-tarif", json=govde)
    assert r.status_code == 200, r.text
    assert r.json()["durum"] == "yazildi"
    kanonik = json.dumps(TARIF, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    assert cli.call_args.args[1] == ["tarif", str(FILM), "--plan", PLAN, "--mod", "sablon",
                                     "--tarif-json", kanonik, "--set", "vadi", "--stil", "manga", "--json"]


def test_kod_tarif_yalniz_mod(cli):
    cli.return_value = (0, json.dumps({"durum": "yazildi"}), "")
    r = client.put(f"/api/projects/{SLUG}/shots/{PLAN}/kod-tarif", json={"mod": "serbest"})
    assert r.status_code == 200
    assert cli.call_args.args[1] == ["tarif", str(FILM), "--plan", PLAN, "--mod", "serbest", "--json"]


def test_kod_tarif_uzunluk_siniri_422(cli):
    buyuk = {**TARIF, "not": "x" * 17000}
    r = client.put(f"/api/projects/{SLUG}/shots/{PLAN}/kod-tarif", json={"mod": "sablon", "tarif": buyuk})
    assert r.status_code == 422
    cli.assert_not_called()


@pytest.mark.parametrize("govde", [{"mod": "baska"}, {"mod": "sablon", "stil": "pastel"},
                                   {"mod": "sablon", "set_id": "Vadi!"}, {"mod": "sablon", "set_id": "a" * 40}])
def test_kod_tarif_gecersiz_alan_422(cli, govde):
    assert client.put(f"/api/projects/{SLUG}/shots/{PLAN}/kod-tarif", json=govde).status_code == 422
    cli.assert_not_called()


def test_kod_tarif_cli_gecersiz_422_hatalar(cli):
    cli.return_value = (2, json.dumps({"durum": "gecersiz", "plan": PLAN, "hatalar": ["lens_mm 12 ile 200"]}), "")
    r = client.put(f"/api/projects/{SLUG}/shots/{PLAN}/kod-tarif", json={"mod": "sablon", "tarif": TARIF})
    assert r.status_code == 422
    assert "lens_mm" in r.json()["detail"]


# --- plan kimliği ve film -----------------------------------------------------

@pytest.mark.parametrize("istek", [
    ("put", f"/api/projects/{SLUG}/shots/sc01..sh01/kod-tarif", {"mod": "sablon"}),
    ("get", f"/api/projects/{SLUG}/kod/denetim/-kotu", None),
    ("get", f"/api/projects/{SLUG}/kod/yonlendir?plan=a%20b", None),
])
def test_plan_kimligi_deseni_400(cli, istek):
    metot, url, govde = istek
    r = client.request(metot.upper(), url, json=govde)
    assert r.status_code == 400, r.text
    cli.assert_not_called()


def test_olmayan_film_404(cli):
    assert client.get("/api/projects/olmayan-film/kod/yonlendir").status_code == 404
    cli.assert_not_called()


# --- denetim özeti ------------------------------------------------------------

def test_denetim_dosyasi_yoksa_404(cli):
    r = client.get(f"/api/projects/{SLUG}/kod/denetim/sc01_sh02")
    assert r.status_code == 404
    cli.assert_not_called()


def test_denetim_ozeti_okur_yazmaz(cli):
    yol = FILM / "03_previz" / "kod" / "serbest" / f"{PLAN}.json"
    yol.parent.mkdir(parents=True, exist_ok=True)
    ihlal = {"kural": "math_random", "satir": 3, "sutun": 1, "mesaj": "Math.random yasak"}
    koken = {"surum": 1, "model": "qwen", "stil": "manga", "seed": 42,
             "turlar": [{"tur": 1, "durum": "kaldi", "ihlaller": [ihlal], "elestiri": None},
                        {"tur": 2, "durum": "gecti", "ihlaller": [], "elestiri": {"karar": "uygun"}}],
             "denetim": {"durum": "gecti", "modul_sha256": "y", "runtime_surum": "r", "zaman": "t"}}
    yol.write_text(json.dumps(koken), encoding="utf-8")
    once = yol.read_bytes()
    r = client.get(f"/api/projects/{SLUG}/kod/denetim/{PLAN}")
    assert r.status_code == 200, r.text
    veri = r.json()
    assert veri["plan"] == PLAN and veri["durum"] == "gecti"
    assert veri["turlar"] == [{"tur": 1, "durum": "kaldi", "ihlaller": [ihlal]},
                              {"tur": 2, "durum": "gecti", "ihlaller": []}]
    assert veri["ihlaller"] == []
    assert veri["gecerli"] is False and veri["neden"]  # modül yok: denetim bayat sayılır
    assert veri["model"] == "qwen" and veri["stil"] == "manga"
    assert yol.read_bytes() == once
    cli.assert_not_called()


def test_denetim_bozuk_json_422(cli):
    yol = FILM / "03_previz" / "kod" / "serbest" / "sc01_sh02.json"
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text("{bozuk", encoding="utf-8")
    try:
        assert client.get(f"/api/projects/{SLUG}/kod/denetim/sc01_sh02").status_code == 422
    finally:
        yol.unlink()

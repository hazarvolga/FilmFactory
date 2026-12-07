"""PAKET KR-1 (Backend) TDD testleri: GET /api/system/cloud-usage, PUT /api/system/cloud-credits ve colab_a100 gercek durumu."""
from __future__ import annotations

import json
import stat
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.routes import system as sys_routes


def _izole_ortam(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    ev = tmp_path / "home"
    ev.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(ev))
    cfg = ev / ".filmfactory"
    monkeypatch.setattr(sys_routes, "_USER_CFG_DIR", cfg)
    monkeypatch.setattr(sys_routes, "_CLOUD_APIS_PATH", cfg / "cloud_apis.json")
    return cfg


def test_kr1_cloud_apis_sabit_ultra_metni_yok_ve_colab_gercek_durumu(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    _izole_ortam(tmp_path, monkeypatch)
    bk = sys_routes._import_bulut_kullanim()

    # 1. CLI yok / bilinmiyor
    monkeypatch.setattr(bk, "colab_kullanim_sorgula", lambda **_kw: {"durum": "bilinmiyor", "ozet": "bilinmiyor", "ham": ""})
    monkeypatch.setattr(sys_routes.shutil, "which", lambda _cmd: None)

    client = TestClient(app)
    r0 = client.get("/api/system/cloud-apis")
    assert r0.status_code == 200
    assert "Ultra 2.000 birim/ay" not in r0.text
    assert "2.000 birim" not in r0.text

    colab = next(p for p in r0.json()["providers"] if p["id"] == "colab_a100")
    assert colab["configured"] is False
    assert "bilinmiyor" in colab["pricing_hint"].lower()

    # 2. Yalniz CLI kurulu ama oturum yok (colab usage bilinmiyor) -> sahte "kayitli" donmez
    monkeypatch.setattr(sys_routes.shutil, "which", lambda cmd: "/fake/bin/colab" if cmd == "colab" else None)
    r1 = client.get("/api/system/cloud-apis")
    assert r1.status_code == 200
    colab_cli_only = next(p for p in r1.json()["providers"] if p["id"] == "colab_a100")
    assert colab_cli_only["configured"] is False
    assert "bilinmiyor" in colab_cli_only["pricing_hint"].lower()

    # 3. Gercek colab usage sonucu gelince durust ozet yansir
    monkeypatch.setattr(
        bk,
        "colab_kullanim_sorgula",
        lambda **_kw: {"durum": "hazir", "ozet": "Compute units remaining: 88.4", "ham": "Compute units remaining: 88.4"},
    )
    r2 = client.get("/api/system/cloud-apis")
    assert r2.status_code == 200
    colab_ok = next(p for p in r2.json()["providers"] if p["id"] == "colab_a100")
    assert colab_ok["configured"] is True
    assert "88.4" in colab_ok["masked_key"]
    assert "88.4" in colab_ok["pricing_hint"]
    assert "Ultra 2.000 birim/ay" not in r2.text


def test_kr1_get_cloud_usage_bos_ve_dolu_sozlesmesi(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    cfg = _izole_ortam(tmp_path, monkeypatch)
    bk = sys_routes._import_bulut_kullanim()
    monkeypatch.setattr(bk, "colab_kullanim_sorgula", lambda **_kw: {"durum": "bilinmiyor", "ozet": "bilinmiyor", "ham": ""})

    client = TestClient(app)

    # Bos durum + Cache-Control: no-store
    r_bos = client.get("/api/system/cloud-usage")
    assert r_bos.status_code == 200
    assert r_bos.headers.get("cache-control") == "no-store"
    body = r_bos.json()
    beklenen_anahtarlar = {
        "bos",
        "tahmini_notu",
        "toplam_kayit",
        "bu_ay_etiket",
        "saglayicilar",
        "colab_durum",
        "film_kirilimi",
        "is_kirilimi",
        "son_kayitlar",
        "krediler",
        "fiyatlar",
        "konsol_baglantilari",
    }
    assert beklenen_anahtarlar <= set(body.keys())
    assert body["bos"] is True
    assert body["toplam_kayit"] == 0
    assert body["krediler"] == {}
    assert body["fiyatlar"] == {}
    assert body["colab_durum"]["durum"] == "bilinmiyor"
    linkler = {x["url"] for x in body["konsol_baglantilari"]}
    assert "https://aistudio.google.com/usage" in linkler
    assert "https://console.cloud.google.com/billing" in linkler
    assert "https://modal.com/settings/usage" in linkler

    # PUT ile kredi ve fiyat tanimla, sonra deftere harcama kaydet
    r_put = client.put(
        "/api/system/cloud-credits",
        json={
            "krediler": {
                "google_ai": {"baslangic_kredisi": 10.0, "para_birimi": "USD", "donem": "tek_sefer"},
            },
            "fiyatlar": {
                "google_ai": {
                    "para_birimi": "USD",
                    "saniye": 0.5,
                    "modeller": {"gemini-omni-1.2-flash": {"saniye": 1.0}},
                }
            },
        },
    )
    assert r_put.status_code == 200
    assert r_put.headers.get("cache-control") == "no-store"
    assert (cfg / "krediler.json").is_file()
    assert (cfg / "fiyatlar.json").is_file()
    assert stat.S_IMODE((cfg / "krediler.json").stat().st_mode) == 0o600
    assert stat.S_IMODE((cfg / "fiyatlar.json").stat().st_mode) == 0o600

    # 9 saniye -> 9.0 USD -> kalan 1.0 USD (%10 < %20 -> esik_uyari True)
    bk.kaydet(
        saglayici="google_ai",
        model="gemini-omni-1.2-flash",
        is_turu="video",
        film="ornek-film",
        birim={"saniye": 9.0, "adet": 1},
        kaynak="tahmin",
        basarili=True,
    )

    r_dolu = client.get("/api/system/cloud-usage")
    assert r_dolu.status_code == 200
    assert r_dolu.headers.get("cache-control") == "no-store"
    d = r_dolu.json()
    assert d["bos"] is False
    assert d["toplam_kayit"] == 1
    g = next(s for s in d["saglayicilar"] if s["id"] == "google_ai")
    assert g["baslangic_kredisi"] == pytest.approx(10.0)
    assert g["harcanan_tahmini"] == pytest.approx(9.0)
    assert g["kalan_tahmini"] == pytest.approx(1.0)
    assert g["kalan_oran"] == pytest.approx(0.10)
    assert g["esik_uyari"] is True
    assert d["film_kirilimi"][0]["film"] == "ornek-film"
    assert d["is_kirilimi"][0]["is"] == "video"
    assert len(d["son_kayitlar"]) == 1


@pytest.mark.parametrize(
    "payload",
    [
        {},  # hic alan yok
        {"krediler": {}},  # bos kredi sozlugu
        {"krediler": {}, "fiyatlar": {}},  # her ikisi bos
        {"extra_alan": 1},  # extra="forbid"
        {"krediler": {"google_ai": {"baslangic_kredisi": -1, "para_birimi": "USD", "donem": "aylik"}}},  # negatif
        {"krediler": {"google_ai": {"baslangic_kredisi": True, "para_birimi": "USD", "donem": "aylik"}}},  # bool sayi degil
        {"krediler": {"google_ai": {"baslangic_kredisi": 10, "para_birimi": "USD", "donem": "haftalik"}}},  # gecersiz donem
        {"krediler": {"bilinmeyen_saglayici": {"baslangic_kredisi": 10, "para_birimi": "USD", "donem": "aylik"}}},  # gecersiz saglayici
        {"krediler": {"google_ai": {"baslangic_kredisi": 10, "para_birimi": "USD", "donem": "aylik", "api_key": "sk-1234567890"}}},  # ekstra/gizli anahtar
        {"krediler": {"google_ai": {"baslangic_kredisi": 10, "para_birimi": "", "donem": "aylik"}}},  # bos para birimi
        {"krediler": {"google_ai": {"baslangic_kredisi": 10, "para_birimi": "COK_UZUN_PARA_BIRIMI", "donem": "aylik"}}},  # 12+ char
        {"fiyatlar": {"google_ai": {"saniye": -0.1}}},  # negatif fiyat
        {"fiyatlar": {"google_ai": {"token_girdi_1m": "NaN"}}},  # NaN
        {"fiyatlar": {"google_ai": {"token_cikti_1m": "Infinity"}}},  # Inf
        {"fiyatlar": {"google_ai": {"modeller": {"AIzaSySecretKey12345678": {"saniye": 0.1}}}}},  # model adinda gizli anahtar
        {"fiyatlar": {"google_ai": {"modeller": {"ok-model": {"saniye": -5}}}}},  # modelde negatif fiyat
        {"fiyatlar": {"__proto__": {"saniye": 0.1}}},  # prototip/gecersiz saglayici
    ],
)
def test_kr1_put_cloud_credits_gecersiz_govdeleri_422_ile_reddeder(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, payload: dict
):
    cfg = _izole_ortam(tmp_path, monkeypatch)
    bk = sys_routes._import_bulut_kullanim()
    monkeypatch.setattr(bk, "colab_kullanim_sorgula", lambda **_kw: {"durum": "bilinmiyor", "ozet": "bilinmiyor", "ham": ""})

    client = TestClient(app)
    r = client.put("/api/system/cloud-credits", json=payload)
    assert r.status_code == 422
    assert not (cfg / "krediler.json").exists()
    assert not (cfg / "fiyatlar.json").exists()


def test_kr1_put_cloud_credits_ham_nan_inf_reddeder_ve_gizli_anahtar_sizdirmaz(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    cfg = _izole_ortam(tmp_path, monkeypatch)
    bk = sys_routes._import_bulut_kullanim()
    monkeypatch.setattr(bk, "colab_kullanim_sorgula", lambda **_kw: {"durum": "bilinmiyor", "ozet": "bilinmiyor", "ham": ""})

    # Kayitli gizli API anahtari cloud-usage yanitina ASLA sizmaz
    secret_key = "AIzaSyDoNotLeakInCloudUsage_999999"
    cfg.mkdir(parents=True, exist_ok=True)
    (cfg / "cloud_apis.json").write_text(json.dumps({"google_ai": secret_key}), encoding="utf-8")

    client = TestClient(app)
    for raw_bad in (
        '{"krediler": {"google_ai": {"baslangic_kredisi": NaN, "para_birimi": "USD", "donem": "aylik"}}}',
        '{"krediler": {"google_ai": {"baslangic_kredisi": Infinity, "para_birimi": "USD", "donem": "aylik"}}}',
        '["liste-degil"]',
    ):
        r_bad = client.put("/api/system/cloud-credits", content=raw_bad, headers={"Content-Type": "application/json"})
        assert r_bad.status_code == 422
        assert r_bad.headers.get("cache-control") == "no-store"

    # Sorgu parametresi reddi
    r_q = client.put(
        "/api/system/cloud-credits?foo=bar",
        json={"krediler": {"google_ai": {"baslangic_kredisi": 5, "para_birimi": "USD", "donem": "aylik"}}},
    )
    assert r_q.status_code == 422

    # 422 yaniti reddedilen gizli anahtari geri yankilamaz
    r_leak_model = client.put(
        "/api/system/cloud-credits",
        json={"fiyatlar": {"google_ai": {"modeller": {secret_key: {"saniye": 0.1}}}}},
    )
    assert r_leak_model.status_code == 422
    assert secret_key not in r_leak_model.text

    r_leak_prov = client.put(
        "/api/system/cloud-credits",
        json={"krediler": {secret_key: {"baslangic_kredisi": 10, "para_birimi": "USD", "donem": "aylik"}}},
    )
    assert r_leak_prov.status_code == 422
    assert secret_key not in r_leak_prov.text

    r_usage = client.get("/api/system/cloud-usage")
    assert r_usage.status_code == 200
    assert secret_key not in r_usage.text


# --- PAKET KR-1 EK-1 (Codex [46] P2-1, P2-2, P3-1 backend testleri) ---


def test_kr1_ek1_backend_colab_ve_hata_eposta_billing_ham_sizdirmaz(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    cfg = _izole_ortam(tmp_path, monkeypatch)
    bk = sys_routes._import_bulut_kullanim()

    fatura_no = "billingAccounts/012345-6789AB-CDEF01"
    proje_no = "projects/gizli-proje-99"
    eposta = "hesap@ornek.example"
    colab_eposta = "kullanici@ornek.example"

    # Eski/ham serbest metinli bir hata satiri diskte olsa bile cloud-usage son_kayitlar sizdirmamali
    cfg.mkdir(parents=True, exist_ok=True)
    (cfg / "kullanim.jsonl").write_text(
        json.dumps(
            {
                "zaman": "2026-12-07T01:00:00Z",
                "saglayici": "google_ai",
                "model": "gemini-omni-1.2-flash",
                "is": "video",
                "film": "film-gizli",
                "birim": {"adet": 0},
                "tahmini_maliyet": 0.0,
                "para_birimi": "USD",
                "kaynak": "tahmin",
                "basarili": False,
                "hata": f"HTTP 400: {fatura_no} {proje_no} {eposta}",
            }
        )
        + "\n",
        encoding="utf-8",
    )

    monkeypatch.setattr(bk.shutil, "which", lambda cmd: "/fake/bin/colab" if cmd == "colab" else None)
    monkeypatch.setattr(sys_routes.shutil, "which", lambda cmd: "/fake/bin/colab" if cmd == "colab" else None)
    monkeypatch.setattr(
        bk.subprocess,
        "run",
        lambda *_a, **_kw: type(
            "P",
            (),
            {
                "returncode": 0,
                "stdout": (
                    f"Account: {colab_eposta}\n"
                    "Compute units balance: 150.0\n"
                    "Consumption rate: 2.0/hr\n"
                    "Active sessions: 1\n"
                ),
                "stderr": "",
            },
        )(),
    )

    client = TestClient(app)
    r_usage = client.get("/api/system/cloud-usage")
    r_put = client.put(
        "/api/system/cloud-credits",
        json={"krediler": {"google_ai": {"baslangic_kredisi": 100.0, "para_birimi": "USD", "donem": "tek_sefer"}}},
    )
    r_apis = client.get("/api/system/cloud-apis")

    for resp in (r_usage, r_put, r_apis):
        assert resp.status_code == 200
        for yasak in (fatura_no, proje_no, eposta, colab_eposta):
            assert yasak not in resp.text

    usage_data = r_usage.json()
    assert "ham" not in usage_data["colab_durum"]
    assert usage_data["colab_durum"]["durum"] == "hazir"
    assert "150" in usage_data["colab_durum"]["ozet"]
    assert "2.0/hr" in usage_data["colab_durum"]["ozet"]
    assert usage_data["son_kayitlar"][0]["hata"] == "http_400"

    colab_api = next(p for p in r_apis.json()["providers"] if p["id"] == "colab_a100")
    assert "ham" not in colab_api.get("colab_durum", {})
    assert "150" in colab_api["pricing_hint"]


def test_kr1_ek1_backend_400_basamakli_tamsayi_422_doner_500_atmaz(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    _izole_ortam(tmp_path, monkeypatch)
    bk = sys_routes._import_bulut_kullanim()
    monkeypatch.setattr(bk, "colab_kullanim_sorgula", lambda **_kw: {"durum": "bilinmiyor", "ozet": "bilinmiyor"})

    dev_sayi = "1" + "0" * 400
    client = TestClient(app)
    for raw in (
        f'{{"krediler": {{"google_ai": {{"baslangic_kredisi": {dev_sayi}, "para_birimi": "USD", "donem": "aylik"}}}}}}',
        f'{{"fiyatlar": {{"google_ai": {{"saniye": {dev_sayi}}}}}}}',
    ):
        r = client.put("/api/system/cloud-credits", content=raw, headers={"Content-Type": "application/json"})
        assert r.status_code == 422
        assert r.headers.get("cache-control") == "no-store"


def test_kr1_ek1_backend_karisik_para_birimi_eslesmeyen_harcama_doner(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    _izole_ortam(tmp_path, monkeypatch)
    bk = sys_routes._import_bulut_kullanim()
    monkeypatch.setattr(bk, "colab_kullanim_sorgula", lambda **_kw: {"durum": "bilinmiyor", "ozet": "bilinmiyor"})

    client = TestClient(app)
    assert client.put(
        "/api/system/cloud-credits",
        json={"krediler": {"google_ai": {"baslangic_kredisi": 100.0, "para_birimi": "USD", "donem": "tek_sefer"}}},
    ).status_code == 200
    bk.kaydet(
        saglayici="google_ai",
        model="gemini-omni-1.2-flash",
        is_turu="video",
        film="kur-test",
        birim={"adet": 1},
        tahmini_maliyet=5.0,
        para_birimi="USD",
        kaynak="tahmin",
        basarili=True,
    )
    bk.kaydet(
        saglayici="google_ai",
        model="gemini-omni-1.2-flash",
        is_turu="video",
        film="kur-test",
        birim={"adet": 1},
        tahmini_maliyet=80.0,
        para_birimi="TRY",
        kaynak="tahmin",
        basarili=True,
    )

    r = client.get("/api/system/cloud-usage")
    assert r.status_code == 200
    g = next(s for s in r.json()["saglayicilar"] if s["id"] == "google_ai")
    assert g["harcanan_tahmini"] == pytest.approx(5.0)
    assert g["kalan_tahmini"] == pytest.approx(95.0)
    assert g["kalan_oran"] == pytest.approx(0.95)
    assert g["esik_uyari"] is False
    assert g["eslesmeyen_harcama"] == {"TRY": 80.0}


# --- PAKET KR-1 EK-2 (Codex [49] P2-1 + P3-2 backend testleri) ---


def test_kr1_ek2_backend_farkli_para_birimli_model_tarifesi_422_tek_ve_ikinci_put(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    cfg = _izole_ortam(tmp_path, monkeypatch)
    bk = sys_routes._import_bulut_kullanim()
    monkeypatch.setattr(bk, "colab_kullanim_sorgula", lambda **_kw: {"durum": "bilinmiyor", "ozet": "bilinmiyor"})

    client = TestClient(app)

    # 1. Tek PUT'ta USD saglayici + TRY model -> 422 ve diske hicbir sey yazilmaz
    r_tek = client.put(
        "/api/system/cloud-credits",
        json={
            "krediler": {"google_ai": {"baslangic_kredisi": 50.0, "para_birimi": "USD", "donem": "tek_sefer"}},
            "fiyatlar": {
                "google_ai": {
                    "para_birimi": "USD",
                    "token_cikti_1m": 50.0,
                    "modeller": {"m-try": {"para_birimi": "TRY", "token_girdi_1m": 2.0}},
                }
            },
        },
    )
    assert r_tek.status_code == 422
    assert "tarife kalemleri aynı para biriminde olmalı" in r_tek.text
    assert not (cfg / "fiyatlar.json").exists()
    assert not (cfg / "krediler.json").exists()

    # 2. Once USD saglayici kaydet -> 200; sonra TRY model ekle -> 422 ve onceki USD tarife korunur
    r_usd = client.put(
        "/api/system/cloud-credits",
        json={"fiyatlar": {"google_ai": {"para_birimi": "USD", "token_cikti_1m": 50.0}}},
    )
    assert r_usd.status_code == 200

    r_try = client.put(
        "/api/system/cloud-credits",
        json={"fiyatlar": {"google_ai": {"modeller": {"m-try": {"para_birimi": "TRY", "token_girdi_1m": 2.0}}}}},
    )
    assert r_try.status_code == 422
    assert "tarife kalemleri aynı para biriminde olmalı" in r_try.text
    assert bk.fiyatlar_oku()["google_ai"]["para_birimi"] == "USD"
    assert "modeller" not in bk.fiyatlar_oku()["google_ai"]


def test_kr1_ek2_backend_runner_env_ve_iki_film_kirilimi(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    from gui.backend.runner import SinemaRunner

    _izole_ortam(tmp_path, monkeypatch)
    bk = sys_routes._import_bulut_kullanim()
    monkeypatch.setattr(bk, "colab_kullanim_sorgula", lambda **_kw: {"durum": "bilinmiyor", "ozet": "bilinmiyor"})

    env_alfa = SinemaRunner._build_env("film-alfa")
    assert env_alfa["FF_AKTIF_FILM"] == "film-alfa"

    with bk.film_baglami("film-alfa"):
        bk.kaydet(
            saglayici="openai_uyumlu",
            model="bulut/m",
            is_turu="hikaye",
            birim={"token_girdi": 1000, "token_cikti": 500, "adet": 1},
            tahmini_maliyet=1.25,
            para_birimi="USD",
            kaynak="gercek_usage",
            basarili=True,
        )
    with bk.film_baglami("film-beta"):
        bk.kaydet(
            saglayici="openai_uyumlu",
            model="bulut/m",
            is_turu="prompt",
            birim={"token_girdi": 2000, "token_cikti": 1000, "adet": 1},
            tahmini_maliyet=2.50,
            para_birimi="USD",
            kaynak="gercek_usage",
            basarili=True,
        )

    client = TestClient(app)
    r = client.get("/api/system/cloud-usage")
    assert r.status_code == 200
    kirilim = {x["film"]: x for x in r.json()["film_kirilimi"]}
    assert "(genel)" not in kirilim
    assert kirilim["film-alfa"]["harcanan_tahmini"] == pytest.approx(1.25)
    assert kirilim["film-beta"]["harcanan_tahmini"] == pytest.approx(2.50)


def test_kr1_ek2_sureklilik_draft_fix_ve_cli_iki_film_baglami(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    import argparse

    import _prompt_saglayici as ps
    import _sureklilik
    import _yorumcu
    import sureklilik as sureklilik_cli

    from gui.backend import continuity_draft
    from gui.backend.routes import projects as projects_routes
    from gui.backend.tests.film_root import NEW_FILM, ORDER_FILM, ROOT

    _izole_ortam(tmp_path, monkeypatch)
    bk = sys_routes._import_bulut_kullanim()
    monkeypatch.setattr(bk, "colab_kullanim_sorgula", lambda **_kw: {"durum": "bilinmiyor", "ozet": "bilinmiyor"})
    bk.fiyatlar_yaz(
        {
            "openai_uyumlu": {
                "para_birimi": "USD",
                "token_girdi_1m": 1000.0,
                "token_cikti_1m": 2000.0,
            }
        }
    )

    cfg = tmp_path / "sinema_cfg.json"
    cfg.write_text(json.dumps({"niyet_modeli": "m/gemma-4b", "hikaye_modeli": ps.BYOK_ID}), encoding="utf-8")
    monkeypatch.setenv("SINEMA_CONFIG", str(cfg))
    monkeypatch.setenv("FF_PROMPT_BASE_URL", "https://ornek.invalid/v1")
    monkeypatch.setenv("FF_PROMPT_API_KEY", "sk-test-kr1-gizli")
    monkeypatch.setenv("FF_PROMPT_MODEL", "ornek/buyuk")
    monkeypatch.setattr(projects_routes, "unload_model", lambda: None)
    monkeypatch.setattr(projects_routes, "enrich_draft", lambda _film, sonuc: sonuc)

    ham_taslak = {
        "characters": [],
        "locations": [{"id": "wet_alley", "tarif": "narrow cobblestone alley under drizzle", "tr": "Islak sokak"}],
        "objects": [],
        "time_of_day": [{"id": "dawn_mist", "tarif": "cool pale dawn light", "tr": "Şafak"}],
        "donem": "",
        "capture_lock": "35mm natural lens",
        "grade_lock": "neutral film contrast",
        "gorsel_kurallar": {"bakis_yonu": "", "anatomi": "", "fizik": ""},
        "kurallar_tr": {
            "capture_lock": "",
            "grade_lock": "",
            "audio_default": "",
            "bakis_yonu": "",
            "anatomi": "",
            "fizik": "",
        },
        "kacinilacaklar": "",
        "kacinilacaklar_en": "",
        "plan_baglari": [],
    }

    class _SahteYanit:
        def __init__(self, body: bytes):
            self._body = body

        def __enter__(self):
            return self

        def __exit__(self, *_a):
            return False

        def read(self) -> bytes:
            return self._body

    def _sahte_ac(_req, _t):
        govde = {
            "choices": [{"message": {"content": json.dumps(ham_taslak)}}],
            "usage": {"prompt_tokens": 1000, "completion_tokens": 500},
        }
        return _SahteYanit(json.dumps(govde).encode("utf-8"))

    monkeypatch.setattr(ps, "_ac", _sahte_ac)

    client = TestClient(app)

    # 1. GUI POST /projects/{slug}/continuity/draft -> iki ayri film slug'iyla yazilir
    r_draft_a = client.post(f"/api/projects/{NEW_FILM}/continuity/draft")
    assert r_draft_a.status_code == 200
    r_draft_b = client.post(f"/api/projects/{ORDER_FILM}/continuity/draft")
    assert r_draft_b.status_code == 200

    # 2. GUI POST /projects/{slug}/continuity/fix + dogrudan continuity_draft.fix_continuity + CLI sureklilik.py
    gorulen_filmler: list[str] = []

    def _sahte_fix(film, kimlik, **_kw):
        gorulen_filmler.append(bk.aktif_film())
        _yorumcu.hikaye_sohbet({"messages": [{"role": "user", "content": f"fix {kimlik}"}]})
        return {
            "grup": "locations",
            "kimlik": kimlik,
            "onizleme": True,
            "yazildi": False,
            "degisti": False,
            "onceki_imza": "a" * 64,
            "aday_token": "",
            "duzeltmeler": [],
            "_llm_kullanildi": True,
        }

    monkeypatch.setattr(_sureklilik, "kimlik_tarif_duzelt", _sahte_fix)

    r_fix_a = client.post(
        f"/api/projects/{NEW_FILM}/continuity/fix",
        json={"kimlik": "wet_alley", "grup": "locations", "onizle": True},
    )
    assert r_fix_a.status_code == 200

    continuity_draft.fix_continuity(ROOT / ORDER_FILM, "wet_alley", grup="locations", onizle=True)

    sureklilik_cli.k_duzelt(
        argparse.Namespace(
            film=str(ROOT / ORDER_FILM),
            id="wet_alley",
            grup="locations",
            onizle=True,
            if_match=None,
            aday_token=None,
            json=True,
        )
    )

    assert gorulen_filmler == [NEW_FILM, ORDER_FILM, ORDER_FILM]
    assert bk.aktif_film() == ""

    r_usage = client.get("/api/system/cloud-usage")
    assert r_usage.status_code == 200
    kirilim = {x["film"]: x for x in r_usage.json()["film_kirilimi"]}
    assert "(genel)" not in kirilim
    assert kirilim[NEW_FILM]["kayit_sayisi"] == 2
    assert kirilim[ORDER_FILM]["kayit_sayisi"] == 3
    assert kirilim[NEW_FILM]["harcanan_tahmini"] == pytest.approx(4.0)
    assert kirilim[ORDER_FILM]["harcanan_tahmini"] == pytest.approx(6.0)


def test_kr1_ek3_reddedilen_put_krediyi_diske_birakmaz_yaris_penceresi(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Codex [53] P2: on dogrulama gectikten sonra tarife baska PUT ile TRY'ye donerse, 422 alan istek krediyi birakmamali."""
    cfg = _izole_ortam(tmp_path, monkeypatch)
    bk = sys_routes._import_bulut_kullanim()
    monkeypatch.setattr(bk, "colab_kullanim_sorgula", lambda **_kw: {"durum": "bilinmiyor", "ozet": "bilinmiyor"})
    client = TestClient(app)

    # B isteginin sonucu: saglayici TRY, model TRY
    r_b = client.put(
        "/api/system/cloud-credits",
        json={"fiyatlar": {"google_ai": {"para_birimi": "TRY", "token_cikti_1m": 10.0}}},
    )
    assert r_b.status_code == 200

    # A istegi on dogrulamayi gecmis sayilir (yaris penceresi taklidi): on dogrulama no-op
    monkeypatch.setattr(bk, "fiyat_tarife_dogrula", lambda *_a, **_kw: None)
    r_a = client.put(
        "/api/system/cloud-credits",
        json={
            "krediler": {"google_ai": {"baslangic_kredisi": 91.0, "para_birimi": "USD", "donem": "tek_sefer"}},
            "fiyatlar": {"google_ai": {"modeller": {"m-usd": {"para_birimi": "USD", "token_girdi_1m": 2.0}}}},
        },
    )
    assert r_a.status_code == 422
    assert not (cfg / "krediler.json").exists() or bk.krediler_oku() == {}
    assert "modeller" not in bk.fiyatlar_oku()["google_ai"]


def test_kr1_ek3_kredi_fiyat_birlikte_yaz_ortak_kilit_ve_tum_veya_hic(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    _izole_ortam(tmp_path, monkeypatch)
    bk = sys_routes._import_bulut_kullanim()

    bk.fiyatlar_yaz({"google_ai": {"para_birimi": "TRY", "token_cikti_1m": 10.0}})
    with pytest.raises(ValueError):
        bk.kredi_fiyat_birlikte_yaz(
            {"google_ai": {"baslangic_kredisi": 91.0, "para_birimi": "USD", "donem": "tek_sefer"}},
            {"google_ai": {"modeller": {"m-usd": {"para_birimi": "USD", "token_girdi_1m": 2.0}}}},
        )
    assert bk.krediler_oku() == {}

    kt, ft = bk.kredi_fiyat_birlikte_yaz(
        {"google_ai": {"baslangic_kredisi": 5.0, "para_birimi": "TRY", "donem": "tek_sefer"}},
        {"google_ai": {"token_girdi_1m": 1.0}},
    )
    assert bk.krediler_oku()["google_ai"]["baslangic_kredisi"] == 5.0
    assert bk.fiyatlar_oku()["google_ai"]["token_girdi_1m"] == 1.0
    assert kt["google_ai"]["baslangic_kredisi"] == 5.0 and ft["google_ai"]["token_girdi_1m"] == 1.0


def _ilk_kredi_fiyat(client: TestClient, cfg: Path) -> tuple[bytes, bytes]:
    r = client.put(
        "/api/system/cloud-credits",
        json={
            "krediler": {"google_ai": {"baslangic_kredisi": 17.0, "para_birimi": "USD", "donem": "tek_sefer"}},
            "fiyatlar": {"google_ai": {"para_birimi": "USD", "token_cikti_1m": 3.0}},
        },
    )
    assert r.status_code == 200
    return (cfg / "krediler.json").read_bytes(), (cfg / "fiyatlar.json").read_bytes()


def test_kr1_ek5_hazirlik_asamasi_hatasi_hicbir_dosyaya_dokunmaz_geri_alma_gerekmez(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Codex [57] P2: ikinci dosyanin gecici yazimi/fsync'i basarisiz (ve geri alma da basarisiz olacak sekilde) olsa bile iki dosya ayni kalir."""
    import errno
    import os

    cfg = _izole_ortam(tmp_path, monkeypatch)
    bk = sys_routes._import_bulut_kullanim()
    monkeypatch.setattr(bk, "colab_kullanim_sorgula", lambda **_kw: {"durum": "bilinmiyor", "ozet": "bilinmiyor"})
    client = TestClient(app, raise_server_exceptions=False)
    kredi_once, fiyat_once = _ilk_kredi_fiyat(client, cfg)

    gercek_fsync = os.fsync
    sayac = {"n": 0}

    def _fsync(fd):
        sayac["n"] += 1
        if sayac["n"] >= 2:
            raise OSError(errno.ENOSPC, "No space left on device")
        return gercek_fsync(fd)

    monkeypatch.setattr(bk.os, "fsync", _fsync)
    r = client.put(
        "/api/system/cloud-credits",
        json={
            "krediler": {"google_ai": {"baslangic_kredisi": 91.0, "para_birimi": "USD", "donem": "tek_sefer"}},
            "fiyatlar": {"google_ai": {"para_birimi": "USD", "token_cikti_1m": 9.0}},
        },
    )
    assert r.status_code == 500
    assert (cfg / "krediler.json").read_bytes() == kredi_once
    assert (cfg / "fiyatlar.json").read_bytes() == fiyat_once
    assert not list(cfg.glob("tmp*"))


def test_kr1_ek5_basarili_replace_sonrasi_chmod_hatasi_artik_yazimi_bozmaz(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """chmod yalniz gecici dosyada, replace'ten ONCE yapilir; replace sonrasi chmod EIO yazimi yarim birakamaz."""
    import errno
    import os

    cfg = _izole_ortam(tmp_path, monkeypatch)
    bk = sys_routes._import_bulut_kullanim()
    monkeypatch.setattr(bk, "colab_kullanim_sorgula", lambda **_kw: {"durum": "bilinmiyor", "ozet": "bilinmiyor"})
    client = TestClient(app, raise_server_exceptions=False)
    _ilk_kredi_fiyat(client, cfg)

    gercek_chmod = os.chmod

    def _chmod(yol, *a, **kw):
        if Path(str(yol)).name in ("krediler.json", "fiyatlar.json"):
            raise OSError(errno.EIO, "I/O error")
        return gercek_chmod(yol, *a, **kw)

    monkeypatch.setattr(bk.os, "chmod", _chmod)
    r = client.put(
        "/api/system/cloud-credits",
        json={
            "krediler": {"google_ai": {"baslangic_kredisi": 91.0, "para_birimi": "USD", "donem": "tek_sefer"}},
            "fiyatlar": {"google_ai": {"para_birimi": "USD", "token_cikti_1m": 9.0}},
        },
    )
    assert r.status_code == 200
    assert bk.krediler_oku()["google_ai"]["baslangic_kredisi"] == 91.0
    assert bk.fiyatlar_oku()["google_ai"]["token_cikti_1m"] == 9.0


def test_kr1_ek5_okuyucu_yazim_kilidi_bitene_kadar_bekler_tamamlanmis_cifti_gorur(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    import threading
    import time

    _izole_ortam(tmp_path, monkeypatch)
    bk = sys_routes._import_bulut_kullanim()
    bk.fiyatlar_yaz({"google_ai": {"para_birimi": "USD", "token_cikti_1m": 3.0}})
    bk.krediler_yaz({"google_ai": {"baslangic_kredisi": 17.0, "para_birimi": "USD", "donem": "tek_sefer"}})

    sonuc: dict[str, object] = {}
    kilit_alindi = threading.Event()
    birak = threading.Event()

    def _yazici():
        with bk._ortak.dosya_kilidi(bk.fiyatlar_yolu()), bk._ortak.dosya_kilidi(bk.krediler_yolu()):
            kilit_alindi.set()
            birak.wait(5)

    def _okuyucu():
        sonuc["cift"] = bk.kredi_fiyat_anlik_goruntu()

    t_y = threading.Thread(target=_yazici)
    t_y.start()
    assert kilit_alindi.wait(5)
    t_o = threading.Thread(target=_okuyucu)
    t_o.start()
    time.sleep(0.4)
    assert "cift" not in sonuc  # yazim kritik bolgesi bitmeden okuyucu cevap vermez
    birak.set()
    t_y.join(5)
    t_o.join(5)
    kredi, fiyat = sonuc["cift"]
    assert kredi["google_ai"]["baslangic_kredisi"] == 17.0
    assert fiyat["google_ai"]["token_cikti_1m"] == 3.0

def _fiyat_replace_hatali(bk, monkeypatch, hata_turu, kac_kez):
    """bk.os.replace'i fiyatlar.json hedefinde `kac_kez` kez (None: hep) bozar; sayac sozlugu doner."""
    import errno
    import os

    gercek = os.replace
    durum = {"n": 0}

    def _replace(src, dst, *a, **kw):
        if Path(dst).name == "fiyatlar.json" and (kac_kez is None or durum["n"] < kac_kez):
            durum["n"] += 1
            if hata_turu == "kesinti":
                raise KeyboardInterrupt()
            raise OSError(errno.EIO, "I/O error")
        return gercek(src, dst, *a, **kw)

    monkeypatch.setattr(bk.os, "replace", _replace)
    return durum


_YENI_PUT = {
    "krediler": {"google_ai": {"baslangic_kredisi": 91.0, "para_birimi": "USD", "donem": "tek_sefer"}},
    "fiyatlar": {"google_ai": {"para_birimi": "USD", "token_cikti_1m": 9.0}},
}


def test_kr1_ek6_iki_replace_arasinda_surec_kesilirse_sonraki_okuma_cifti_tamamlar(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Codex masaustu [57] takibi: iki rename arasinda kesinti -> kismi kalicilik kalmaz (yaz-oncesi niyet kaydi, ileri sarma)."""
    cfg = _izole_ortam(tmp_path, monkeypatch)
    bk = sys_routes._import_bulut_kullanim()
    bk.kredi_fiyat_birlikte_yaz(
        {"google_ai": {"baslangic_kredisi": 17.0, "para_birimi": "USD", "donem": "tek_sefer"}},
        {"google_ai": {"para_birimi": "USD", "token_cikti_1m": 3.0}},
    )
    with monkeypatch.context() as m:
        _fiyat_replace_hatali(bk, m, "kesinti", None)
        with pytest.raises(KeyboardInterrupt):
            bk.kredi_fiyat_birlikte_yaz(_YENI_PUT["krediler"], _YENI_PUT["fiyatlar"])
    # kesinti sonrasi ilk okuma: ikisi de YENI (ya da ikisi de eski degil, karisik degil)
    assert bk.krediler_oku()["google_ai"]["baslangic_kredisi"] == 91.0
    assert bk.fiyatlar_oku()["google_ai"]["token_cikti_1m"] == 9.0
    assert not (cfg / "kredi_fiyat.txn").exists()
    assert not list(cfg.glob("tmp*"))


def test_kr1_ek6_ikinci_replace_kalici_hata_500_doner_sonraki_erisim_ileri_sarar(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    cfg = _izole_ortam(tmp_path, monkeypatch)
    bk = sys_routes._import_bulut_kullanim()
    monkeypatch.setattr(bk, "colab_kullanim_sorgula", lambda **_kw: {"durum": "bilinmiyor", "ozet": "bilinmiyor"})
    client = TestClient(app, raise_server_exceptions=False)
    _ilk_kredi_fiyat(client, cfg)

    with monkeypatch.context() as m:
        _fiyat_replace_hatali(bk, m, "hata", None)
        r = client.put("/api/system/cloud-credits", json=_YENI_PUT)
        assert r.status_code == 500
    g = client.get("/api/system/cloud-usage")
    assert g.status_code == 200
    assert bk.krediler_oku()["google_ai"]["baslangic_kredisi"] == 91.0
    assert bk.fiyatlar_oku()["google_ai"]["token_cikti_1m"] == 9.0
    assert not (cfg / "kredi_fiyat.txn").exists()


def test_kr1_ek6_gecici_rename_hatasi_ayni_istekte_yeniden_denenir_200(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    cfg = _izole_ortam(tmp_path, monkeypatch)
    bk = sys_routes._import_bulut_kullanim()
    monkeypatch.setattr(bk, "colab_kullanim_sorgula", lambda **_kw: {"durum": "bilinmiyor", "ozet": "bilinmiyor"})
    client = TestClient(app, raise_server_exceptions=False)
    _ilk_kredi_fiyat(client, cfg)

    with monkeypatch.context() as m:
        _fiyat_replace_hatali(bk, m, "hata", 1)
        r = client.put("/api/system/cloud-credits", json=_YENI_PUT)
    assert r.status_code == 200
    assert bk.krediler_oku()["google_ai"]["baslangic_kredisi"] == 91.0
    assert bk.fiyatlar_oku()["google_ai"]["token_cikti_1m"] == 9.0
    assert not (cfg / "kredi_fiyat.txn").exists()


def test_kr1_ek6_yalniz_fiyat_put_kredi_dosyasina_hic_dokunmaz(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    cfg = _izole_ortam(tmp_path, monkeypatch)
    bk = sys_routes._import_bulut_kullanim()
    monkeypatch.setattr(bk, "colab_kullanim_sorgula", lambda **_kw: {"durum": "bilinmiyor", "ozet": "bilinmiyor"})
    client = TestClient(app, raise_server_exceptions=False)
    kredi_once, _ = _ilk_kredi_fiyat(client, cfg)
    r = client.put(
        "/api/system/cloud-credits",
        json={"fiyatlar": {"google_ai": {"para_birimi": "USD", "token_cikti_1m": 2.0}}},
    )
    assert r.status_code == 200
    assert (cfg / "krediler.json").read_bytes() == kredi_once
    assert bk.fiyatlar_oku()["google_ai"]["token_cikti_1m"] == 2.0


def _bekleyen_islem_hazirla(bk, monkeypatch):
    """Iki rename arasinda kesinti birakir: txn kaydi + iki hazir gecici dosya diskte durur. (cfg, kredi_tmp, fiyat_tmp) doner."""
    bk.kredi_fiyat_birlikte_yaz(
        {"google_ai": {"baslangic_kredisi": 17.0, "para_birimi": "USD", "donem": "tek_sefer"}},
        {"google_ai": {"para_birimi": "USD", "token_cikti_1m": 3.0}},
    )
    with monkeypatch.context() as m:
        _fiyat_replace_hatali(bk, m, "kesinti", None)
        with pytest.raises(KeyboardInterrupt):
            bk.kredi_fiyat_birlikte_yaz(_YENI_PUT["krediler"], _YENI_PUT["fiyatlar"])
    txn = bk._txn_yolu()
    ham = json.loads(txn.read_text(encoding="utf-8"))
    return txn, ham


@pytest.mark.parametrize("bozma", ["kesik_json", "eksik_alan", "dizin_disi", "alakasiz_dosya"])
def test_kr1_ek7_bozuk_niyet_kaydi_silinmez_ve_karisik_cift_donmez(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, bozma: str
):
    """Codex [59] P2: dogrulanamayan kayit korunur, okuma/yazma hata verir (500), karisik cift basarili donmez."""
    _izole_ortam(tmp_path, monkeypatch)
    bk = sys_routes._import_bulut_kullanim()
    monkeypatch.setattr(bk, "colab_kullanim_sorgula", lambda **_kw: {"durum": "bilinmiyor", "ozet": "bilinmiyor"})
    txn, ham = _bekleyen_islem_hazirla(bk, monkeypatch)
    if bozma == "kesik_json":
        txn.write_text('{"kredi_tmp": "', encoding="utf-8")
    elif bozma == "eksik_alan":
        txn.write_text(json.dumps({"kredi_tmp": ham["kredi_tmp"]}), encoding="utf-8")
    elif bozma == "dizin_disi":
        txn.write_text(json.dumps({"kredi_tmp": "/etc/hosts", "fiyat_tmp": ham["fiyat_tmp"]}), encoding="utf-8")
    else:
        sahte = txn.parent / "alakasiz.json"
        sahte.write_text('{"fiyatlar": {"x": {}}}', encoding="utf-8")
        txn.write_text(json.dumps({"kredi_tmp": ham["kredi_tmp"], "fiyat_tmp": str(sahte)}), encoding="utf-8")

    client = TestClient(app, raise_server_exceptions=False)
    assert client.get("/api/system/cloud-usage").status_code == 500
    assert txn.exists()  # kayit silinmedi
    assert Path("/etc/hosts").read_text()  # dizin disi dosya dokunulmadi
    assert client.put("/api/system/cloud-credits", json=_YENI_PUT).status_code == 500


def test_kr1_ek7_niyet_kaydi_yayimlandiktan_sonra_chmod_hatasi_hazir_dosyalari_silmez(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    import errno
    import os

    cfg = _izole_ortam(tmp_path, monkeypatch)
    bk = sys_routes._import_bulut_kullanim()
    gercek = os.chmod

    def _chmod(yol, *a, **kw):
        if Path(str(yol)).name == "kredi_fiyat.txn":
            raise OSError(errno.EIO, "I/O error")
        return gercek(yol, *a, **kw)

    monkeypatch.setattr(bk.os, "chmod", _chmod)
    bk.kredi_fiyat_birlikte_yaz(_YENI_PUT["krediler"], _YENI_PUT["fiyatlar"])  # hata vermemeli
    assert bk.krediler_oku()["google_ai"]["baslangic_kredisi"] == 91.0
    assert bk.fiyatlar_oku()["google_ai"]["token_cikti_1m"] == 9.0
    assert not (cfg / "kredi_fiyat.txn").exists()


def test_kr1_ek7_tekil_yazicilar_bekleyen_islemi_once_ileri_sarar_sonra_yazar(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    """Codex [59] P3: fiyatlar_yaz/krediler_yaz bekleyen islemin onune gecip sonra ezilmemeli."""
    _izole_ortam(tmp_path, monkeypatch)
    bk = sys_routes._import_bulut_kullanim()
    _bekleyen_islem_hazirla(bk, monkeypatch)
    bk.fiyatlar_yaz({"google_ai": {"para_birimi": "USD", "token_cikti_1m": 11.0}}, birlestir=True)
    assert bk.fiyatlar_oku()["google_ai"]["token_cikti_1m"] == 11.0  # sonraki erisim 9'u 11'in uzerine yazmaz
    assert bk.krediler_oku()["google_ai"]["baslangic_kredisi"] == 91.0

    _bekleyen_islem_hazirla_2 = _bekleyen_islem_hazirla  # ayni senaryo krediler_yaz icin
    _bekleyen_islem_hazirla_2(bk, monkeypatch)
    bk.krediler_yaz({"google_ai": {"baslangic_kredisi": 42.0, "para_birimi": "USD", "donem": "tek_sefer"}}, birlestir=True)
    assert bk.krediler_oku()["google_ai"]["baslangic_kredisi"] == 42.0
    assert bk.fiyatlar_oku()["google_ai"]["token_cikti_1m"] == 9.0  # kurtarilan bekleyen tarife korunur

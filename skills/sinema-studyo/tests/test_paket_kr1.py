"""PAKET KR-1 (Skills) TDD testleri: bulut harcama defteri, fiyat/maliyet hesabi, bakiye/esik, kayit noktalari ve colab usage."""
from __future__ import annotations

import datetime as dt
import io
import json
import logging
import stat
import subprocess
import sys
import threading
import types
import urllib.error
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))


def _izole_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    ev = tmp_path / "home"
    ev.mkdir(parents=True, exist_ok=True)
    monkeypatch.setenv("HOME", str(ev))
    return ev / ".filmfactory"


def _film_hazirla(tmp_path: Path, ad: str = "demo-film") -> Path:
    film = tmp_path / "filmler" / ad
    (film / "03_previz" / "keyframes").mkdir(parents=True, exist_ok=True)
    (film / "01_bible" / "referans" / "nesne").mkdir(parents=True, exist_ok=True)
    kf = film / "03_previz" / "keyframes" / "sc01_sh01__ref__s42.png"
    kf.write_bytes(b"\x89PNG\r\n\x1a\nfake")
    obj_ref = film / "01_bible" / "referans" / "nesne" / "fener__gorunum__s42.png"
    obj_ref.write_bytes(b"\x89PNG\r\n\x1a\nfake")
    (film / "continuity.json").write_text(
        json.dumps(
            {
                "locations": {"sea": {"description": "dark foggy sea"}},
                "time_of_day": {"night": {"description": "foggy night"}},
                "objects": {
                    "fener": {
                        "description": "old stone lighthouse",
                        "ref": "01_bible/referans/nesne/fener__gorunum__s42.png",
                    }
                },
                "capture_lock": "35mm natural light",
                "grade_lock": "neutral cool tones",
            }
        ),
        encoding="utf-8",
    )
    (film / "03_previz" / "shotlist.json").write_text(
        json.dumps(
            {
                "aspect": "16:9",
                "territory": ["TR"],
                "h3_lisans_kabul": True,
                "shots": [
                    {
                        "id": "sc01_sh01",
                        "size": "Wide shot",
                        "angle": "eye level",
                        "move": "static",
                        "location": "sea",
                        "time": "night",
                        "action": "Lighthouse beam sweeps dark water",
                        "start_state": "Wide shot of coastal lighthouse",
                        "keyframe": "03_previz/keyframes/sc01_sh01__ref__s42.png",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    return film


def test_kr1_dinamik_home_append_only_kilit_ve_0600_izin(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    import _bulut_kullanim as bk
    import _ortak

    dizin1 = _izole_home(tmp_path / "ev1", monkeypatch)
    assert bk._kullanici_dizin() == dizin1

    kilit_cagrilari: list[Path] = []
    gercek_kilit = _ortak.dosya_kilidi

    def izle_kilit(yol):
        kilit_cagrilari.append(Path(yol))
        return gercek_kilit(yol)

    monkeypatch.setattr(_ortak, "dosya_kilidi", izle_kilit)

    k1 = bk.kaydet(
        saglayici="google_ai",
        model="gemini-omni-1.2-flash",
        is_turu="video",
        film="film-a",
        birim={"saniye": 6, "adet": 1},
        tahmini_maliyet=0.42,
        para_birimi="USD",
        kaynak="tahmin",
        basarili=True,
    )
    k2 = bk.kaydet(
        saglayici="google_ai",
        model="gemini-omni-1.2-flash",
        is_turu="video",
        film="film-b",
        birim={"saniye": 0, "adet": 0},
        tahmini_maliyet=0.0,
        para_birimi="USD",
        kaynak="tahmin",
        basarili=False,
        hata="HTTP 429 key=AIzaSySecretLeakToken123456",
        gizliler=("AIzaSySecretLeakToken123456",),
    )

    assert k1 is not None and k2 is not None
    defter = dizin1 / "kullanim.jsonl"
    assert defter.is_file()
    assert stat.S_IMODE(defter.stat().st_mode) == 0o600
    assert kilit_cagrilari.count(defter) == 2

    satirlar = [json.loads(s) for s in defter.read_text(encoding="utf-8").splitlines() if s.strip()]
    assert len(satirlar) == 2
    assert satirlar[0]["film"] == "film-a" and satirlar[0]["basarili"] is True
    assert satirlar[1]["film"] == "film-b" and satirlar[1]["basarili"] is False
    assert "AIzaSySecretLeakToken123456" not in defter.read_text(encoding="utf-8")

    # HOME degisince dinamik cozum yeni dizine gecer (modul yuklemesinde donmaz)
    dizin2 = _izole_home(tmp_path / "ev2", monkeypatch)
    assert bk._kullanici_dizin() == dizin2
    assert bk.kayitlari_oku() == []

    # Es zamanli append-only yazimda satir kaybi/bozulmasi olmaz
    hatalar: list[Exception] = []

    def isci(i: int) -> None:
        try:
            bk.kaydet(
                saglayici="fal_ai",
                model="fal-model",
                is_turu="video",
                film=f"film-{i}",
                birim={"saniye": 5, "adet": 1},
                tahmini_maliyet=0.25,
                para_birimi="USD",
                kaynak="tahmin",
                basarili=True,
            )
        except Exception as exc:  # noqa: BLE001
            hatalar.append(exc)

    ipler = [threading.Thread(target=isci, args=(i,)) for i in range(12)]
    for t in ipler:
        t.start()
    for t in ipler:
        t.join()

    assert hatalar == []
    assert len(bk.kayitlari_oku()) == 12


def test_kr1_defter_yazim_hatasi_asil_isi_bozmaz_ve_uyari_loglar(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
):
    import _bulut_kullanim as bk
    import _ortak

    _izole_home(tmp_path, monkeypatch)

    def bozuk_kilit(_yol):
        raise OSError("No space left on device")

    monkeypatch.setattr(_ortak, "dosya_kilidi", bozuk_kilit)

    with caplog.at_level(logging.WARNING):
        sonuc = bk.kaydet(
            saglayici="google_ai",
            model="gemini-omni-1.2-flash",
            is_turu="video",
            film="film-x",
            birim={"saniye": 6, "adet": 1},
            tahmini_maliyet=0.42,
            para_birimi="USD",
            kaynak="tahmin",
            basarili=True,
        )

    assert sonuc is None
    assert any(rec.levelno >= logging.WARNING for rec in caplog.records)


def test_kr1_maliyet_hesapla_token_saniye_adet_ve_model_onceligi(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    import _bulut_kullanim as bk

    dizin = _izole_home(tmp_path, monkeypatch)

    # Dosya yokken bos iskelet doner
    assert bk.fiyat_dosyasi_oku() == {"fiyatlar": {}}
    m_bos, pb_bos = bk.maliyet_hesapla("google_ai", "gemini-omni-1.2-flash", {"saniye": 6, "adet": 1})
    assert m_bos == 0.0 and pb_bos == "USD"

    fiyat_tablosu = {
        "google_ai": {
            "para_birimi": "USD",
            "token_girdi_1m": 1.0,
            "token_cikti_1m": 4.0,
            "saniye": 0.07,
            "adet": 0.02,
            "modeller": {
                "gemini-3.1-pro": {
                    "para_birimi": "USD",
                    "token_girdi_1m": 2.5,
                    "token_cikti_1m": 10.0,
                },
                "gemini-omni-1.2-flash": {
                    "saniye": 0.09,
                    "adet": 0.0,
                },
            },
        },
        "elevenlabs": {
            "para_birimi": "EUR",
            "adet": 0.15,
        },
    }
    bk.fiyatlar_yaz(fiyat_tablosu)
    fiyat_dosyasi = dizin / "fiyatlar.json"
    assert fiyat_dosyasi.is_file()
    assert stat.S_IMODE(fiyat_dosyasi.stat().st_mode) == 0o600

    # Token bazli + model onceligi: (500_000 / 1M)*2.5 + (200_000 / 1M)*10.0 = 1.25 + 2.0 = 3.25
    m_tok, pb_tok = bk.maliyet_hesapla(
        "google_ai",
        "gemini-3.1-pro",
        {"token_girdi": 500_000, "token_cikti": 200_000},
    )
    assert m_tok == pytest.approx(3.25) and pb_tok == "USD"

    # Model yoksa saglayici duzeyi token fiyati: (1_000_000 / 1M)*1.0 + (250_000 / 1M)*4.0 = 2.0
    m_sag, _ = bk.maliyet_hesapla(
        "google_ai",
        "bilinmeyen-model",
        {"token_girdi": 1_000_000, "token_cikti": 250_000},
    )
    assert m_sag == pytest.approx(2.0)

    # Saniye + adet model onceligi (adet=0.0 modelde ezmeli, saniye=0.09)
    m_vid, _ = bk.maliyet_hesapla(
        "google_ai",
        "gemini-omni-1.2-flash",
        {"saniye": 6, "adet": 1},
    )
    assert m_vid == pytest.approx(0.54)

    # Adet bazli baska para birimi
    m_ses, pb_ses = bk.maliyet_hesapla("elevenlabs", "eleven_multilingual_v2", {"adet": 3})
    assert m_ses == pytest.approx(0.45) and pb_ses == "EUR"


def test_kr1_ozet_bakiye_tek_sefer_aylik_esik_kirilim_son_20_ve_bos_durum(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    import _bulut_kullanim as bk

    dizin = _izole_home(tmp_path, monkeypatch)
    monkeypatch.setattr(bk, "colab_kullanim_sorgula", lambda **_kw: {"durum": "bilinmiyor", "ozet": "bilinmiyor", "ham": ""})

    simdi = dt.datetime(2026, 12, 7, 12, 0, tzinfo=dt.timezone.utc)

    # Bos durum
    bos_ozet = bk.ozet_hesapla(simdi=simdi)
    assert bos_ozet["bos"] is True
    assert bos_ozet["toplam_kayit"] == 0
    assert bos_ozet["bu_ay_etiket"] == "2026-12"
    assert bos_ozet["son_kayitlar"] == []
    assert "tahmini" in bos_ozet["tahmini_notu"].lower()
    linkler = {x["url"] for x in bos_ozet["konsol_baglantilari"]}
    assert "https://aistudio.google.com/usage" in linkler
    assert "https://console.cloud.google.com/billing" in linkler
    assert "https://modal.com/settings/usage" in linkler

    # Krediler: tek_sefer (esik alti) vs aylik (bu ay harcamasi esik ustu) vs baslangic 0 (None)
    bk.krediler_yaz(
        {
            "google_ai": {"baslangic_kredisi": 100.0, "para_birimi": "USD", "donem": "tek_sefer"},
            "minimax_h3": {"baslangic_kredisi": 50.0, "para_birimi": "USD", "donem": "aylik"},
            "fal_ai": {"baslangic_kredisi": 0.0, "para_birimi": "USD", "donem": "tek_sefer"},
        }
    )
    assert stat.S_IMODE((dizin / "krediler.json").stat().st_mode) == 0o600

    # 25 kayit yaz: onceki ay + bu ay
    bk.kaydet(
        saglayici="google_ai",
        model="gemini-omni-1.2-flash",
        is_turu="video",
        film="film-alpha",
        birim={"saniye": 10, "adet": 1},
        tahmini_maliyet=50.0,
        para_birimi="USD",
        kaynak="tahmin",
        basarili=True,
        zaman="2026-11-15T10:00:00Z",
    )
    bk.kaydet(
        saglayici="google_ai",
        model="gemini-omni-1.2-flash",
        is_turu="video",
        film="film-alpha",
        birim={"saniye": 10, "adet": 1},
        tahmini_maliyet=35.0,
        para_birimi="USD",
        kaynak="tahmin",
        basarili=True,
        zaman="2026-12-03T10:00:00Z",
    )
    # minimax_h3: gecen ay 45, bu ay 10 -> aylik donemde kalan = 50 - 10 = 40 (%80 -> esik_uyari False)
    bk.kaydet(
        saglayici="minimax_h3",
        model="MiniMax-Hailuo-02",
        is_turu="video",
        film="film-beta",
        birim={"saniye": 6, "adet": 1},
        tahmini_maliyet=45.0,
        para_birimi="USD",
        kaynak="tahmin",
        basarili=True,
        zaman="2026-11-20T10:00:00Z",
    )
    bk.kaydet(
        saglayici="minimax_h3",
        model="MiniMax-Hailuo-02",
        is_turu="video",
        film="film-beta",
        birim={"saniye": 6, "adet": 1},
        tahmini_maliyet=10.0,
        para_birimi="USD",
        kaynak="tahmin",
        basarili=True,
        zaman="2026-12-04T10:00:00Z",
    )
    # 21 ek kayit (toplam 25) -> son_kayitlar 20 ile sinirli, yeniden eskiye
    for idx in range(21):
        bk.kaydet(
            saglayici="fal_ai",
            model=f"fal-m-{idx}",
            is_turu="prompt" if idx % 2 == 0 else "gorsel",
            film="film-gamma",
            birim={"adet": 1},
            tahmini_maliyet=0.5,
            para_birimi="USD",
            kaynak="tahmin",
            basarili=True,
            zaman=f"2026-12-06T00:{idx:02d}:00Z",
        )

    ozet = bk.ozet_hesapla(simdi=simdi)
    assert ozet["bos"] is False
    assert ozet["toplam_kayit"] == 25
    assert len(ozet["son_kayitlar"]) == 20
    assert ozet["son_kayitlar"][0]["model"] == "fal-m-20"
    assert ozet["son_kayitlar"][-1]["model"] == "fal-m-1"

    sag = {s["id"]: s for s in ozet["saglayicilar"]}
    # google_ai: tek_sefer, baslangic 100, toplam harcanan 85, bu ay 35, kalan 15 (0.15 < 0.20 -> esik_uyari True)
    g = sag["google_ai"]
    assert g["harcanan_tahmini"] == pytest.approx(85.0)
    assert g["bu_ay_harcanan_tahmini"] == pytest.approx(35.0)
    assert g["kalan_tahmini"] == pytest.approx(15.0)
    assert g["kalan_oran"] == pytest.approx(0.15)
    assert g["esik_uyari"] is True

    # minimax_h3: aylik, baslangic 50, toplam harcanan 55, bu ay 10, kalan 40 (0.80 >= 0.20 -> esik_uyari False)
    m = sag["minimax_h3"]
    assert m["harcanan_tahmini"] == pytest.approx(55.0)
    assert m["bu_ay_harcanan_tahmini"] == pytest.approx(10.0)
    assert m["kalan_tahmini"] == pytest.approx(40.0)
    assert m["kalan_oran"] == pytest.approx(0.80)
    assert m["esik_uyari"] is False

    # fal_ai: baslangic 0 -> kalan None, esik_uyari False
    f = sag["fal_ai"]
    assert f["kalan_tahmini"] is None
    assert f["kalan_oran"] is None
    assert f["esik_uyari"] is False
    assert f["harcanan_tahmini"] == pytest.approx(10.5)

    # Tam %20 sinir testi: kalan 20 / 100 = 0.20 -> esik_uyari False
    bk.krediler_yaz({"google_ai": {"baslangic_kredisi": 106.25, "para_birimi": "USD", "donem": "tek_sefer"}})
    # 106.25 - 85 = 21.25 -> 21.25 / 106.25 = 0.20 tam
    ozet_sinir = bk.ozet_hesapla(simdi=simdi)
    g_sinir = next(s for s in ozet_sinir["saglayicilar"] if s["id"] == "google_ai")
    assert g_sinir["kalan_oran"] == pytest.approx(0.20)
    assert g_sinir["esik_uyari"] is False

    # Film ve is kirilimlari
    filmler = {x["film"]: x for x in ozet["film_kirilimi"]}
    assert filmler["film-alpha"]["harcanan_tahmini"] == pytest.approx(85.0)
    assert filmler["film-beta"]["harcanan_tahmini"] == pytest.approx(55.0)
    assert filmler["film-gamma"]["kayit_sayisi"] == 21
    isler = {x["is"]: x for x in ozet["is_kirilimi"]}
    assert isler["video"]["harcanan_tahmini"] == pytest.approx(140.0)
    assert isler["prompt"]["kayit_sayisi"] == 11
    assert isler["gorsel"]["kayit_sayisi"] == 10


def test_kr1_bulut_motor_basarili_ve_basarisiz_ayri_kayit_ve_hata_yalitimi(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    import _bulut_kullanim as bk
    import bulut_motor as bm

    dizin = _izole_home(tmp_path, monkeypatch)
    film = _film_hazirla(tmp_path, "bulut-defter-test")

    depo = dizin / "cloud_apis.json"
    depo.parent.mkdir(parents=True, exist_ok=True)
    gizli_anahtar = "AIzaSyTestCloudLedgerKey_987654"
    depo.write_text(
        json.dumps(
            {
                "google_ai": gizli_anahtar,
                "elevenlabs": "el_test_ledger_key_987654",
                "meshy_3d": "msy_test_ledger_key_987654",
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(bm, "CLOUD_APIS_PATH", depo)
    monkeypatch.setattr(bm, "_bekle", lambda _s: None)
    bk.fiyatlar_yaz(
        {
            "google_ai": {"para_birimi": "USD", "saniye": 0.07},
            "elevenlabs": {"para_birimi": "USD", "adet": 0.12},
            "meshy_3d": {"para_birimi": "USD", "adet": 0.50},
        }
    )

    # 1. Basarili video_cek
    monkeypatch.setattr(
        bm,
        "_http_json",
        lambda url, method="GET", headers=None, body=None, timeout=30: (
            200,
            {
                "status": "completed",
                "steps": [
                    {
                        "type": "model_output",
                        "content": [{"type": "video", "mime_type": "video/mp4", "uri": "https://dl.example/v.mp4"}],
                    }
                ],
            },
        ),
    )
    monkeypatch.setattr(
        bm,
        "_http_istek",
        lambda url, method="GET", headers=None, body=None, timeout=30: (200, b"\x00\x00\x00\x18ftypmp42"),
    )
    res_ok = bm.video_cek(film, "sc01_sh01", "google_ai", sure_sn=6, poll_aralik=0, max_poll=1)
    assert res_ok["ok"] is True

    # 2. Basarisiz video_cek (anahtar hata metninde gecse bile deftere sizmamali)
    monkeypatch.setattr(
        bm,
        "_http_json",
        lambda *a, **k: (400, {"error": {"message": f"Quota exceeded for {gizli_anahtar}"}}),
    )
    with pytest.raises(RuntimeError):
        bm.video_cek(film, "sc01_sh01", "google_ai", sure_sn=6, poll_aralik=0, max_poll=1)

    # 3. Basarili + basarisiz ElevenLabs ses
    monkeypatch.setattr(
        bm,
        "_http_istek",
        lambda url, method="GET", headers=None, body=None, timeout=30: (200, b"ID3fakeaudio"),
    )
    res_ses = bm.ses_uret_elevenlabs(film, "Merhaba sinema.", cikti_ad="vo_1")
    assert res_ses["ok"] is True

    monkeypatch.setattr(bm, "_http_istek", lambda *a, **k: (503, b""))
    with pytest.raises(RuntimeError):
        bm.ses_uret_elevenlabs(film, "Merhaba sinema.", cikti_ad="vo_2")

    # 4. Basarili Meshy GLB
    def sahte_meshy(url, method="GET", headers=None, body=None, timeout=30):
        if method == "POST":
            return 200, {"result": "t-1"}
        return 200, {"status": "SUCCEEDED", "model_urls": {"glb": "https://dl.example/m.glb"}}

    monkeypatch.setattr(bm, "_http_json", sahte_meshy)
    monkeypatch.setattr(bm, "_http_istek", lambda *a, **k: (200, b"glTFbin"))
    res_glb = bm.glb_uret_meshy(film, "fener", grup="objects", poll_aralik=0, max_poll=2)
    assert res_glb["ok"] is True

    kayitlar = bk.kayitlari_oku()
    assert len(kayitlar) == 5
    # video basarili
    assert kayitlar[0]["saglayici"] == "google_ai" and kayitlar[0]["basarili"] is True
    assert kayitlar[0]["is"] == "video" and kayitlar[0]["film"] == "bulut-defter-test"
    assert kayitlar[0]["tahmini_maliyet"] == pytest.approx(0.42)
    # video basarisiz ayri satir, maliyet 0, anahtar sizmaz
    assert kayitlar[1]["saglayici"] == "google_ai" and kayitlar[1]["basarili"] is False
    assert kayitlar[1]["tahmini_maliyet"] == 0.0 and kayitlar[1]["hata"]
    assert gizli_anahtar not in (dizin / "kullanim.jsonl").read_text(encoding="utf-8")
    # elevenlabs basarili + basarisiz
    assert kayitlar[2]["saglayici"] == "elevenlabs" and kayitlar[2]["basarili"] is True and kayitlar[2]["tahmini_maliyet"] == pytest.approx(0.12)
    assert kayitlar[3]["saglayici"] == "elevenlabs" and kayitlar[3]["basarili"] is False
    # meshy basarili
    assert kayitlar[4]["saglayici"] == "meshy_3d" and kayitlar[4]["basarili"] is True and kayitlar[4]["tahmini_maliyet"] == pytest.approx(0.50)

    # 5. Defter yazimi patlasa bile video_cek basariyla biter
    monkeypatch.setattr(
        bm,
        "_http_json",
        lambda *a, **k: (
            200,
            {
                "status": "completed",
                "steps": [{"type": "model_output", "content": [{"type": "video", "data": "AAAA"}]}],
            },
        ),
    )
    monkeypatch.setattr(bk, "kaydet", lambda *a, **k: (_ for _ in ()).throw(OSError("disk full")))
    res_izole = bm.video_cek(film, "sc01_sh01", "google_ai", sure_sn=5, poll_aralik=0, max_poll=1)
    assert res_izole["ok"] is True


def test_kr1_prompt_saglayici_sohbet_usage_hata_ve_localhost_atlama(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    import _bulut_kullanim as bk
    import _prompt_saglayici as ps

    dizin = _izole_home(tmp_path, monkeypatch)
    bk.fiyatlar_yaz(
        {
            "openai_uyumlu": {
                "para_birimi": "USD",
                "token_girdi_1m": 2.0,
                "token_cikti_1m": 8.0,
            },
            "google_ai": {
                "para_birimi": "USD",
                "token_girdi_1m": 1.0,
                "token_cikti_1m": 4.0,
            },
        }
    )

    gizli = "sk-test-super-secret-token-12345"

    # 1. Gercek usage (prompt_tokens / completion_tokens)
    uc_byok = ps.UcAyari(base_url="https://ornek.invalid/v1", model="bulut/model-a", zaman_asimi=30.0, anahtar=gizli)
    yanit_usage = json.dumps(
        {
            "choices": [{"message": {"content": "ok"}}],
            "usage": {"prompt_tokens": 100_000, "completion_tokens": 50_000},
        }
    ).encode("utf-8")
    monkeypatch.setattr(ps, "_ac", lambda _req, _to: io.BytesIO(yanit_usage))
    out1 = ps.sohbet({"messages": [{"role": "user", "content": "merhaba"}]}, uc_byok)
    assert out1["choices"][0]["message"]["content"] == "ok"

    # 2. Gercek usage (input_tokens / output_tokens) + Google endpoint
    uc_goog = ps.UcAyari(
        base_url="https://generativelanguage.googleapis.com/v1beta/openai",
        model="gemini-3.1-pro",
        zaman_asimi=30.0,
        anahtar=gizli,
    )
    yanit_io = json.dumps(
        {
            "choices": [{"message": {"content": "ok2"}}],
            "usage": {"input_tokens": 200_000, "output_tokens": 100_000},
        }
    ).encode("utf-8")
    monkeypatch.setattr(ps, "_ac", lambda _req, _to: io.BytesIO(yanit_io))
    ps.sohbet({"messages": [{"role": "user", "content": "test"}]}, uc_goog)

    # 3. Usage yoksa kaynak="tahmin"
    yanit_yok = json.dumps({"choices": [{"message": {"content": "kisa"}}]}).encode("utf-8")
    monkeypatch.setattr(ps, "_ac", lambda _req, _to: io.BytesIO(yanit_yok))
    ps.sohbet({"messages": [{"role": "user", "content": "merhaba"}]}, uc_byok)

    # 4. Basarisiz cagri -> basarili=False, anahtar sizmaz
    hata_http = urllib.error.HTTPError(
        "https://ornek.invalid/v1/chat/completions",
        401,
        "Unauthorized",
        {},
        io.BytesIO(f'{{"error": "bad key {gizli}"}}'.encode("utf-8")),
    )
    monkeypatch.setattr(ps, "_ac", lambda _req, _to: (_ for _ in ()).throw(hata_http))
    with pytest.raises(ps.SaglayiciHatasi):
        ps.sohbet({"messages": []}, uc_byok)

    # 5. Yerel localhost / 127.0.0.1 uclarinda bulut defterine YAZILMAZ
    monkeypatch.setattr(ps, "_ac", lambda _req, _to: io.BytesIO(yanit_usage))
    for yerel_url in ("http://127.0.0.1:11234/v1", "http://localhost:11234/v1", "http://[::1]:11234/v1"):
        uc_yerel = ps.UcAyari(base_url=yerel_url, model="yerel/model", zaman_asimi=30.0, anahtar="yerel-anahtar")
        ps.sohbet({"messages": []}, uc_yerel)

    kayitlar = bk.kayitlari_oku()
    assert len(kayitlar) == 4
    # Kayit 1: (100k/1M)*2 + (50k/1M)*8 = 0.2 + 0.4 = 0.6
    assert kayitlar[0]["saglayici"] == "openai_uyumlu"
    assert kayitlar[0]["kaynak"] == "gercek_usage"
    assert kayitlar[0]["birim"]["token_girdi"] == 100_000 and kayitlar[0]["birim"]["token_cikti"] == 50_000
    assert kayitlar[0]["tahmini_maliyet"] == pytest.approx(0.6)
    assert kayitlar[0]["basarili"] is True
    # Kayit 2: (200k/1M)*1 + (100k/1M)*4 = 0.2 + 0.4 = 0.6
    assert kayitlar[1]["saglayici"] == "google_ai"
    assert kayitlar[1]["kaynak"] == "gercek_usage"
    assert kayitlar[1]["birim"]["token_girdi"] == 200_000 and kayitlar[1]["birim"]["token_cikti"] == 100_000
    assert kayitlar[1]["tahmini_maliyet"] == pytest.approx(0.6)
    # Kayit 3: usage yok -> tahmin
    assert kayitlar[2]["kaynak"] == "tahmin" and kayitlar[2]["basarili"] is True
    # Kayit 4: basarisiz, anahtar sizmaz
    assert kayitlar[3]["basarili"] is False and "401" in kayitlar[3]["hata"]
    assert gizli not in (dizin / "kullanim.jsonl").read_text(encoding="utf-8")


def test_kr1_colab_kullanim_sorgula_cli_yok_hata_ve_gercek_cikti(monkeypatch: pytest.MonkeyPatch):
    import _bulut_kullanim as bk

    # 1. CLI yok -> bilinmiyor (ham alan yok)
    monkeypatch.setattr(bk.shutil, "which", lambda _cmd: None)
    bos_colab = bk.colab_kullanim_sorgula()
    assert bos_colab["durum"] == "bilinmiyor" and bos_colab["ozet"] == "bilinmiyor" and "ham" not in bos_colab

    # 2. CLI var + basarili cikti (ANSI + update banner temizlenir)
    gorulen: list[dict[str, object]] = []

    def sahte_run(cmd, **kw):
        gorulen.append({"cmd": cmd, "timeout": kw.get("timeout")})
        return types.SimpleNamespace(
            returncode=0,
            stdout=(
                "[colab] A new version of Colab CLI is available: 0.8.1\n"
                "[colab] Run 'colab update' to update.\n"
                "\x1b[32mCompute units remaining: 142.5\x1b[0m\n"
                "Burn rate: 1.96/hr\n"
            ),
            stderr="",
        )

    monkeypatch.setattr(bk.shutil, "which", lambda cmd: "/fake/bin/colab" if cmd == "colab" else None)
    monkeypatch.setattr(bk.subprocess, "run", sahte_run)
    res = bk.colab_kullanim_sorgula()
    assert res["durum"] == "hazir"
    assert "142.5" in res["ozet"] and "1.96/hr" in res["ozet"]
    assert "\x1b[" not in res["ozet"] and "A new version" not in res["ozet"]
    assert gorulen[0]["cmd"] == ["/fake/bin/colab", "usage"]
    assert float(gorulen[0]["timeout"]) <= 3.0

    # 3. CLI timeout -> sessizce bilinmiyor
    def sahte_timeout(*_a, **_kw):
        raise subprocess.TimeoutExpired(cmd=["colab", "usage"], timeout=2.5)

    monkeypatch.setattr(bk.subprocess, "run", sahte_timeout)
    to_colab = bk.colab_kullanim_sorgula()
    assert to_colab["durum"] == "bilinmiyor" and to_colab["ozet"] == "bilinmiyor" and "ham" not in to_colab

    # 4. Non-zero exit (oturum yok) -> sessizce bilinmiyor
    monkeypatch.setattr(
        bk.subprocess,
        "run",
        lambda *_a, **_kw: types.SimpleNamespace(returncode=1, stdout="", stderr="not authenticated"),
    )
    nz_colab = bk.colab_kullanim_sorgula()
    assert nz_colab["durum"] == "bilinmiyor" and nz_colab["ozet"] == "bilinmiyor" and "ham" not in nz_colab


def test_kr1_colab_sahte_betik_path_uzerinden_bulunur_ve_gecici_yol_onaylanir(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    import _bulut_kullanim as bk

    sahte_bin = tmp_path / "bin"
    sahte_bin.mkdir(parents=True, exist_ok=True)
    colab_betik = sahte_bin / "colab"
    colab_betik.write_text("#!/bin/sh\necho 'Compute units: 73.2 remaining'\n", encoding="utf-8")
    colab_betik.chmod(0o755)
    monkeypatch.setenv("PATH", str(sahte_bin))

    assert bk._gecici_yol_mu(str(colab_betik)) is True
    assert bk._gecici_yol_mu("/opt/homebrew/bin/colab") is False

    cagrilan: list[list[str]] = []

    def sahte_run(cmd, **_kw):
        cagrilan.append(list(cmd))
        return types.SimpleNamespace(returncode=0, stdout="Compute units: 73.2 remaining\n", stderr="")

    monkeypatch.setattr(bk.subprocess, "run", sahte_run)
    res = bk.colab_kullanim_sorgula()
    assert res["durum"] == "hazir"
    assert "73.2" in res["ozet"]
    assert cagrilan == [[str(colab_betik), "usage"]]


def test_kr1_krediler_ve_fiyatlar_birlestir_kilit_altinda_kayip_vermez(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    import _bulut_kullanim as bk

    _izole_home(tmp_path, monkeypatch)
    saglayicilar = ("google_ai", "minimax_h3", "fal_ai", "elevenlabs", "meshy_3d", "higgsfield")
    hatalar: list[Exception] = []

    def isci(pid: str, deger: float) -> None:
        try:
            bk.krediler_yaz({pid: {"baslangic_kredisi": deger, "para_birimi": "USD", "donem": "aylik"}}, birlestir=True)
            bk.fiyatlar_yaz({pid: {"para_birimi": "USD", "saniye": deger / 100.0}}, birlestir=True)
        except Exception as exc:  # noqa: BLE001
            hatalar.append(exc)

    ipler = [threading.Thread(target=isci, args=(pid, float(i + 1) * 10.0)) for i, pid in enumerate(saglayicilar)]
    for t in ipler:
        t.start()
    for t in ipler:
        t.join()

    assert hatalar == []
    assert set(bk.krediler_oku().keys()) == set(saglayicilar)
    assert set(bk.fiyatlar_oku().keys()) == set(saglayicilar)


# --- PAKET KR-1 EK-1 (Codex [46] P2-1, P2-2, P2-3, P3-1) ---


def test_kr1_ek1_karisik_para_birimi_ayri_toplanir_esik_yalniz_eslesen_para_birimiyle(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    import _bulut_kullanim as bk

    _izole_home(tmp_path, monkeypatch)
    monkeypatch.setattr(bk, "colab_kullanim_sorgula", lambda **_kw: {"durum": "bilinmiyor", "ozet": "bilinmiyor"})
    simdi = dt.datetime(2026, 12, 7, 12, 0, tzinfo=dt.timezone.utc)

    bk.krediler_yaz({"google_ai": {"baslangic_kredisi": 100.0, "para_birimi": "USD", "donem": "tek_sefer"}})
    bk.kaydet(
        saglayici="google_ai",
        model="gemini-omni-1.2-flash",
        is_turu="video",
        film="film-kur",
        birim={"saniye": 5, "adet": 1},
        tahmini_maliyet=5.0,
        para_birimi="USD",
        kaynak="tahmin",
        basarili=True,
        zaman="2026-12-05T10:00:00Z",
    )
    bk.kaydet(
        saglayici="google_ai",
        model="gemini-omni-1.2-flash",
        is_turu="video",
        film="film-kur",
        birim={"saniye": 8, "adet": 1},
        tahmini_maliyet=80.0,
        para_birimi="TRY",
        kaynak="tahmin",
        basarili=True,
        zaman="2026-12-06T10:00:00Z",
    )

    ozet = bk.ozet_hesapla(simdi=simdi)
    g = next(s for s in ozet["saglayicilar"] if s["id"] == "google_ai")
    assert g["para_birimi"] == "USD"
    assert g["harcanan_tahmini"] == pytest.approx(5.0)
    assert g["bu_ay_harcanan_tahmini"] == pytest.approx(5.0)
    assert g["kalan_tahmini"] == pytest.approx(95.0)
    assert g["kalan_oran"] == pytest.approx(0.95)
    assert g["esik_uyari"] is False
    assert g["eslesmeyen_harcama"] == {"TRY": 80.0}
    assert g["eslesmeyen_bu_ay"] == {"TRY": 80.0}
    assert g["harcama_para_birimleri"] == {"TRY": 80.0, "USD": 5.0}


def test_kr1_ek1_hata_ve_colab_hesap_proje_eposta_sizdirmaz(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    import _bulut_kullanim as bk
    import bulut_motor as bm

    dizin = _izole_home(tmp_path, monkeypatch)
    film = _film_hazirla(tmp_path, "sizinti-test")
    depo = dizin / "cloud_apis.json"
    depo.parent.mkdir(parents=True, exist_ok=True)
    depo.write_text(json.dumps({"google_ai": "AIzaSyFakeKeyForLeakTest_12345"}), encoding="utf-8")
    monkeypatch.setattr(bm, "CLOUD_APIS_PATH", depo)

    fatura_no = "billingAccounts/012345-6789AB-CDEF01"
    proje_no = "projects/gizli-proje-99"
    eposta = "hesap@ornek.example"
    colab_eposta = "kullanici@ornek.example"

    monkeypatch.setattr(
        bm,
        "_http_json",
        lambda *a, **k: (
            403,
            {"error": {"message": f"Denied for {fatura_no} in {proje_no} ({eposta})"}},
        ),
    )
    with pytest.raises(RuntimeError):
        bm.video_cek(film, "sc01_sh01", "google_ai", sure_sn=5, poll_aralik=0, max_poll=1)

    ham_defter = (dizin / "kullanim.jsonl").read_text(encoding="utf-8")
    for gizli in (fatura_no, proje_no, eposta):
        assert gizli not in ham_defter

    kayitlar = bk.kayitlari_oku()
    assert len(kayitlar) == 1
    assert kayitlar[0]["basarili"] is False
    assert kayitlar[0]["hata"] == "http_403"
    assert kayitlar[0]["hata_sinifi"] == "http_403"

    # Colab stdout: hesap/eposta atilir, yalniz bakiye/tuketim/oturum ozeti doner ve ham alan yoktur
    monkeypatch.setattr(bk.shutil, "which", lambda cmd: "/fake/bin/colab" if cmd == "colab" else None)
    monkeypatch.setattr(
        bk.subprocess,
        "run",
        lambda *_a, **_kw: types.SimpleNamespace(
            returncode=0,
            stdout=(
                f"Account: {colab_eposta}\n"
                "Compute units balance: 150.0\n"
                "Consumption rate: 2.0/hr\n"
                "Active sessions: 1\n"
            ),
            stderr="",
        ),
    )
    colab_res = bk.colab_kullanim_sorgula()
    assert colab_res["durum"] == "hazir"
    assert "ham" not in colab_res
    assert colab_eposta not in json.dumps(colab_res)
    assert "150" in colab_res["ozet"]
    assert "2.0/hr" in colab_res["ozet"]
    assert "1" in colab_res["ozet"]


def test_kr1_ek1_fal_sure_uydurmaz_ve_take_log_hatasinda_basarili_kayit_korunur(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    import _bulut_kullanim as bk
    import bulut_motor as bm

    dizin = _izole_home(tmp_path, monkeypatch)
    film = _film_hazirla(tmp_path, "fal-takelog-test")
    depo = dizin / "cloud_apis.json"
    depo.parent.mkdir(parents=True, exist_ok=True)
    depo.write_text(
        json.dumps({"fal_ai": "fal_test_key_123456", "google_ai": "AIzaSyTestKey_123456"}),
        encoding="utf-8",
    )
    monkeypatch.setattr(bm, "CLOUD_APIS_PATH", depo)
    monkeypatch.setattr(bm, "_bekle", lambda _s: None)

    # (a) fal.ai isteginde sure gonderilmez, yanitta da sure yok -> saniye: 9 uydurulmaz, adet: 1 yazilir
    def sahte_fal_json(url, method="GET", headers=None, body=None, timeout=30):
        if "queue.fal.run" in url and method == "POST":
            return 200, {"status_url": "https://fal.example/st", "response_url": "https://fal.example/res"}
        if "fal.example/st" in url:
            return 200, {"status": "COMPLETED"}
        if "fal.example/res" in url:
            return 200, {"video": {"url": "https://dl.example/fal.mp4"}}
        return 404, {}

    monkeypatch.setattr(bm, "_http_json", sahte_fal_json)
    monkeypatch.setattr(bm, "_http_istek", lambda *_a, **_k: (200, b"\x00\x00\x00\x18ftypmp42"))

    # (a) fal.ai yanitinda sure yok + ffprobe olcemez + sure_sn=0 -> uydurma saniye yazilmaz, adet: 1
    res_fal = bm.video_cek(film, "sc01_sh01", "fal_ai", sure_sn=0, poll_aralik=0, max_poll=2)
    assert res_fal["ok"] is True

    kayitlar_a = bk.kayitlari_oku()
    assert len(kayitlar_a) == 1
    assert kayitlar_a[0]["saglayici"] == "fal_ai"
    assert kayitlar_a[0]["basarili"] is True
    assert kayitlar_a[0]["birim"].get("adet") == 1
    assert "saniye" not in kayitlar_a[0]["birim"]

    # (b) Tamamlanan bulut cekimi sonrasi yerel take-log OSError atsa da defterde basarili=True kayitlidir
    monkeypatch.setattr(
        bm,
        "_http_json",
        lambda *_a, **_k: (
            200,
            {
                "status": "completed",
                "steps": [{"type": "model_output", "content": [{"type": "video", "data": "AAAA"}]}],
            },
        ),
    )
    monkeypatch.setattr(bm, "_take_log_ekle", lambda *_a, **_k: (_ for _ in ()).throw(OSError("take-log salt okunur")))

    with pytest.raises(OSError, match="take-log"):
        bm.video_cek(film, "sc01_sh01", "google_ai", sure_sn=6, poll_aralik=0, max_poll=1)

    kayitlar_b = bk.kayitlari_oku()
    assert len(kayitlar_b) == 2
    assert kayitlar_b[1]["saglayici"] == "google_ai"
    assert kayitlar_b[1]["basarili"] is True
    assert kayitlar_b[1]["birim"].get("saniye") == 6.0


def test_kr1_ek1_prompt_saglayici_asiri_ve_sonlu_olmayan_token_metni_bozmaz(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
):
    import _prompt_saglayici as ps

    _izole_home(tmp_path, monkeypatch)
    uc = ps.UcAyari(base_url="https://ornek.invalid/v1", model="bulut/m", zaman_asimi=30.0, anahtar="sk-test-key-12345")

    # 1. prompt_tokens: 10**400 (OverflowError riski)
    dev_json = ('{"choices": [{"message": {"content": "temiz-metin-1"}}], '
                f'"usage": {{"prompt_tokens": {10**400}, "completion_tokens": 50}}}}').encode("utf-8")
    monkeypatch.setattr(ps, "_ac", lambda _req, _to: io.BytesIO(dev_json))
    with caplog.at_level(logging.WARNING):
        yanit1 = ps.sohbet({"messages": [{"role": "user", "content": "x"}]}, uc)
    assert yanit1["choices"][0]["message"]["content"] == "temiz-metin-1"

    # 2. prompt_tokens: Infinity (json.loads float("inf"))
    inf_json = b'{"choices": [{"message": {"content": "temiz-metin-2"}}], "usage": {"prompt_tokens": Infinity, "completion_tokens": 10}}'
    monkeypatch.setattr(ps, "_ac", lambda _req, _to: io.BytesIO(inf_json))
    yanit2 = ps.sohbet({"messages": [{"role": "user", "content": "y"}]}, uc)
    assert yanit2["choices"][0]["message"]["content"] == "temiz-metin-2"


# --- PAKET KR-1 EK-2 (Codex [49] P2-1, P2-2, P3-2 + verifier P3-a/b) ---


def test_kr1_ek2_maliyet_hesapla_farkli_para_birimi_model_saglayicidan_devralmaz(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    import _bulut_kullanim as bk

    _izole_home(tmp_path, monkeypatch)

    # El ile karistirilmis tarife: saglayici USD (token_cikti_1m=50), model TRY (token_girdi_1m=2)
    karisik = {
        "google_ai": {
            "para_birimi": "USD",
            "token_cikti_1m": 50.0,
            "modeller": {
                "m-try": {"para_birimi": "TRY", "token_girdi_1m": 2.0},
            },
        }
    }
    maliyet, pb = bk.maliyet_hesapla(
        "google_ai",
        "m-try",
        {"token_girdi": 1_000_000, "token_cikti": 1_000_000},
        fiyatlar=karisik,
    )
    assert pb == "TRY"
    assert maliyet == pytest.approx(2.0)

    # fiyatlar_yaz celiskiyi ValueError ile reddeder ve dosyaya yazmaz
    with pytest.raises(ValueError, match="aynı para biriminde"):
        bk.fiyatlar_yaz(karisik)
    assert not bk.fiyatlar_yolu().exists()


def test_kr1_ek2_fal_ffprobe_gercek_2_5_sn_mp4_ve_yedek_notu(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    import shutil as _shutil

    import _bulut_kullanim as bk
    import bulut_motor as bm

    ffmpeg_bin = "/opt/homebrew/bin/ffmpeg" if Path("/opt/homebrew/bin/ffmpeg").is_file() else _shutil.which("ffmpeg")
    ffprobe_bin = "/opt/homebrew/bin/ffprobe" if Path("/opt/homebrew/bin/ffprobe").is_file() else _shutil.which("ffprobe")
    if not ffmpeg_bin or not ffprobe_bin:
        pytest.skip("ffmpeg/ffprobe bulunamadi")

    dizin = _izole_home(tmp_path, monkeypatch)
    film = _film_hazirla(tmp_path, "fal-ffprobe-test")
    depo = dizin / "cloud_apis.json"
    depo.parent.mkdir(parents=True, exist_ok=True)
    depo.write_text(json.dumps({"fal_ai": "fal_test_key_ffprobe_12345"}), encoding="utf-8")
    monkeypatch.setattr(bm, "CLOUD_APIS_PATH", depo)
    monkeypatch.setattr(bm, "_bekle", lambda _s: None)

    bk.fiyatlar_yaz({"fal_ai": {"para_birimi": "USD", "saniye": 2.0}})

    # Gercek 2.5 sn kucuk MP4 uret
    gercek_mp4 = tmp_path / "ornek_2_5s.mp4"
    proc = subprocess.run(
        [
            ffmpeg_bin, "-y", "-f", "lavfi", "-i", "color=c=black:s=64x64:d=2.5:r=10",
            "-pix_fmt", "yuv420p", "-c:v", "libx264", "-preset", "ultrafast", str(gercek_mp4),
        ],
        capture_output=True,
        text=True,
        timeout=15,
        check=True,
    )
    assert proc.returncode == 0
    mp4_bayt = gercek_mp4.read_bytes()

    def sahte_fal_json(url, method="GET", headers=None, body=None, timeout=30):
        if "queue.fal.run" in url and method == "POST":
            return 200, {"status_url": "https://fal.example/st", "response_url": "https://fal.example/res"}
        if "fal.example/st" in url:
            return 200, {"status": "COMPLETED"}
        if "fal.example/res" in url:
            return 200, {"video": {"url": "https://dl.example/fal.mp4"}}  # duration YOK!
        return 404, {}

    monkeypatch.setattr(bm, "_http_json", sahte_fal_json)
    monkeypatch.setattr(bm, "_http_istek", lambda *_a, **_k: (200, mp4_bayt))

    res = bm.video_cek(film, "sc01_sh01", "fal_ai", sure_sn=9, poll_aralik=0, max_poll=2)
    assert res["ok"] is True

    kayitlar = bk.kayitlari_oku()
    assert len(kayitlar) == 1
    assert kayitlar[0]["basarili"] is True
    assert kayitlar[0]["birim"]["saniye"] == pytest.approx(2.5, abs=0.2)
    assert kayitlar[0]["tahmini_maliyet"] == pytest.approx(5.0, abs=0.4)
    assert kayitlar[0].get("tahmini_notu", "") == ""

    # Yerel take-log OSError atsa bile ffprobe sureli basarili=True kaydi once deftere yazilmis olmali
    monkeypatch.setattr(bm, "_take_log_ekle", lambda *_a, **_k: (_ for _ in ()).throw(OSError("disk salt okunur")))
    with pytest.raises(OSError, match="salt okunur"):
        bm.video_cek(film, "sc01_sh01", "fal_ai", sure_sn=9, poll_aralik=0, max_poll=2)
    kayitlar2 = bk.kayitlari_oku()
    assert len(kayitlar2) == 2
    assert kayitlar2[1]["basarili"] is True
    assert kayitlar2[1]["birim"]["saniye"] == pytest.approx(2.5, abs=0.2)

    # ffprobe basarisiz/yokken istenen sure + tahmini_notu yedegi
    monkeypatch.setattr(bm, "_take_log_ekle", lambda *_a, **_k: None)
    monkeypatch.setattr(bm, "_mp4_sure_olc", lambda _b, **_k: None)
    bm.video_cek(film, "sc01_sh01", "fal_ai", sure_sn=7, poll_aralik=0, max_poll=2)
    kayitlar3 = bk.kayitlari_oku()
    assert len(kayitlar3) == 3
    assert kayitlar3[2]["birim"]["saniye"] == pytest.approx(7.0)
    assert kayitlar3[2]["tahmini_notu"] == "ffprobe ölçülemedi; istenen süre kullanıldı"
    assert kayitlar3[2]["tahmini_maliyet"] == pytest.approx(14.0)


def test_kr1_ek2_byok_metin_hikaye_ve_prompt_iki_ayri_film_kirilimi(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    import _bulut_kullanim as bk
    import _prompt_saglayici as ps
    import _prompt_zengin as pz
    import hikaye

    _izole_home(tmp_path, monkeypatch)
    monkeypatch.setattr(bk, "colab_kullanim_sorgula", lambda **_kw: {"durum": "bilinmiyor", "ozet": "bilinmiyor"})

    cfg_path = tmp_path / "sinema_config.json"
    cfg_path.write_text(json.dumps({"hikaye_modeli": "openai_uyumlu"}), encoding="utf-8")
    monkeypatch.setenv("SINEMA_CONFIG", str(cfg_path))
    monkeypatch.setenv("FF_PROMPT_BASE_URL", "https://ornek.invalid/v1")
    monkeypatch.setenv("FF_PROMPT_API_KEY", "sk-test-byok-film-context-12345")
    monkeypatch.setenv("FF_PROMPT_MODEL", "bulut/hikaye-v1")

    bk.fiyatlar_yaz(
        {
            "openai_uyumlu": {
                "para_birimi": "USD",
                "token_girdi_1m": 10.0,
                "token_cikti_1m": 20.0,
            }
        }
    )

    film_alfa = _film_hazirla(tmp_path, "film-alfa")
    film_beta = _film_hazirla(tmp_path, "film-beta")
    for f_dir, metin in (
        (film_alfa, "Kiyida yalniz bir fener gece sisinde parlar ve eski bir gemi yaklasir."),
        (film_beta, "Dagin zirvesinde iki gezgin firtina oncesi harita acar ve vadiye bakar."),
    ):
        (f_dir / "00_brief").mkdir(parents=True, exist_ok=True)
        (f_dir / "00_brief" / "anlatim.md").write_text(metin + "\n", encoding="utf-8")
        (f_dir / "02_senaryo").mkdir(parents=True, exist_ok=True)

    # 1. hikaye.k_sinopsis (film-alfa) -> 100k in / 50k out = 1.0 + 1.0 = 2.0 USD
    sin_yanit = json.dumps(
        {
            "choices": [{"message": {"content": "Gece sisinde kiyidaki fener yanar ve eski gemi limana yaklasir."}}],
            "usage": {"prompt_tokens": 100_000, "completion_tokens": 50_000},
        }
    ).encode("utf-8")
    monkeypatch.setattr(ps, "_ac", lambda _req, _to: io.BytesIO(sin_yanit))
    a_alfa = types.SimpleNamespace(film=str(film_alfa), yeniden=True, json=True)
    hikaye.k_sinopsis(a_alfa)

    # 2. _prompt_zengin.uret (film-beta) -> 200k in / 100k out = 2.0 + 2.0 = 4.0 USD
    from test_prompt_zengin import BOLUMLER

    pz_yanit = json.dumps(
        {
            "choices": [{"message": {"content": json.dumps(BOLUMLER)}, "finish_reason": "stop"}],
            "usage": {"prompt_tokens": 200_000, "completion_tokens": 100_000},
        }
    ).encode("utf-8")
    monkeypatch.setattr(ps, "_ac", lambda _req, _to: io.BytesIO(pz_yanit))
    pz.uret(film_beta, "sc01_sh01")

    ozet = bk.ozet_hesapla()
    filmler = {x["film"]: x for x in ozet["film_kirilimi"]}
    assert "(genel)" not in filmler
    assert filmler["film-alfa"]["harcanan_tahmini"] == pytest.approx(2.0)
    assert filmler["film-beta"]["harcanan_tahmini"] == pytest.approx(4.0)


def test_kr1_ek2_colab_hesap_satiri_rakami_atlar_ve_binlik_virgulu_dogru_okur(
    monkeypatch: pytest.MonkeyPatch,
):
    import _bulut_kullanim as bk

    monkeypatch.setattr(bk.shutil, "which", lambda cmd: "/fake/bin/colab" if cmd == "colab" else None)
    monkeypatch.setattr(
        bk.subprocess,
        "run",
        lambda *_a, **_kw: types.SimpleNamespace(
            returncode=0,
            stdout=(
                "Account: my.balance.12@ornek.example\n"
                "Compute units balance: 1,500.50\n"
                "Consumption rate: 2.5/hr\n"
            ),
            stderr="",
        ),
    )
    res = bk.colab_kullanim_sorgula()
    assert res["durum"] == "hazir"
    assert res["bakiye"] == pytest.approx(1500.5)
    assert "1500.5" in res["ozet"]
    assert "my.balance" not in res["ozet"]

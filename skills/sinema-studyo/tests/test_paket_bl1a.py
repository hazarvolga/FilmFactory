"""PAKET BL-1a TDD testleri: metin rolleri icin Google (Gemini OpenAI uyumlu uc) secenegi + `bulut_kip` yalniz-bulut kilidi.

Sahte HTTP, gecici HOME/SINEMA_CONFIG; canli anahtar ve ag yok.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import _bulut_kip  # noqa: E402
import _bulut_kullanim  # noqa: E402
import _modeller  # noqa: E402
import _prompt_saglayici  # noqa: E402
import _prompt_zengin  # noqa: E402
import _yorumcu  # noqa: E402

PRO = "google:gemini-3.1-pro-preview"
FLASH = "google:gemini-3-flash-preview"
SAHTE_ANAHTAR = "AIzaSAHTE-test-anahtari-0000"


@pytest.fixture()
def ortam(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    ev = tmp_path / "home"
    (ev / ".filmfactory").mkdir(parents=True)
    monkeypatch.setenv("HOME", str(ev))
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: ev))
    cfg = tmp_path / "config.json"
    monkeypatch.setenv("SINEMA_CONFIG", str(cfg))
    for ad in ("FF_PROMPT_BASE_URL", "FF_PROMPT_API_KEY", "FF_PROMPT_MODEL", "GEMINI_API_KEY"):
        monkeypatch.delenv(ad, raising=False)
    import bulut_motor

    monkeypatch.setattr(bulut_motor, "CLOUD_APIS_PATH", ev / ".filmfactory" / "cloud_apis.json")
    monkeypatch.setattr(bulut_motor, "_BASLANGIC_CLOUD_APIS_PATH", ev / ".filmfactory" / "cloud_apis.json")

    def anahtar_yaz(deger: str = SAHTE_ANAHTAR) -> None:
        (ev / ".filmfactory" / "cloud_apis.json").write_text(json.dumps({"google_ai": deger}), encoding="utf-8")

    def ayar_yaz(**kw) -> None:
        cfg.write_text(json.dumps(kw), encoding="utf-8")

    class O:
        pass

    o = O()
    o.ev, o.cfg, o.anahtar_yaz, o.ayar_yaz = ev, cfg, anahtar_yaz, ayar_yaz
    return o


def _sahte_gonder(monkeypatch: pytest.MonkeyPatch, icerik: str = "tamam"):
    cagrilar: list[dict] = []

    def gonder(ayar_, veri: bytes) -> bytes:
        cagrilar.append({"ayar": ayar_, "govde": json.loads(veri)})
        return json.dumps({
            "choices": [{"message": {"role": "assistant", "content": icerik}}],
            "usage": {"prompt_tokens": 100, "completion_tokens": 50},
        }).encode("utf-8")

    monkeypatch.setattr(_prompt_saglayici, "_gonder", gonder)
    return cagrilar


# ------------------------------------------------------------------ seçenekler


def test_google_secenekleri_dort_metin_rolunde_gorunur_anahtar_yoksa_devre_disi(ortam):
    kartlar = {c["role"]: c for c in _modeller.scan()["roles"]}
    for rol in ("metin", "hikaye", "prompt", "kod"):
        google = [o for o in kartlar[rol]["options"] if o["id"].startswith("google:")]
        assert {o["id"] for o in google} == {PRO, FLASH}, rol
        assert all(o["installed"] is False for o in google), rol
        assert all("Kurulum" in o["note"] for o in google), rol

    ortam.anahtar_yaz()
    kartlar = {c["role"]: c for c in _modeller.scan()["roles"]}
    google = [o for o in kartlar["hikaye"]["options"] if o["id"].startswith("google:")]
    assert all(o["installed"] is True for o in google)
    flash = next(o for o in google if o["id"] == FLASH)
    assert "Türkçe" in flash["note"]  # Flash TR harflerini bozuyor uyarisi
    pro = next(o for o in google if o["id"] == PRO)
    assert "önerilen" in pro["note"].lower()
    assert SAHTE_ANAHTAR not in json.dumps(kartlar)  # anahtar tarama ciktisina sizmaz


def test_kaydet_anahtarsiz_google_secimini_reddeder_anahtarliyi_yazar(ortam):
    with pytest.raises(_modeller.ModelHatasi):
        _modeller.kaydet({"hikaye": PRO})
    ortam.anahtar_yaz()
    _modeller.kaydet({"hikaye": PRO, "kod": PRO})
    cfg = json.loads(ortam.cfg.read_text(encoding="utf-8"))
    assert cfg["hikaye_modeli"] == PRO and cfg["kod_modeli"] == PRO


# ------------------------------------------------------------------ dispatcher


def test_yorumcu_post_google_modeli_gemini_ucuna_yonlendirir_defter_film_baglamiyla(ortam, monkeypatch):
    ortam.anahtar_yaz()
    cagrilar = _sahte_gonder(monkeypatch, "merhaba")
    with _bulut_kullanim.film_baglami("film-alfa"):
        yanit = _yorumcu._post("/v1/chat/completions", {"model": PRO, "messages": [{"role": "user", "content": "x"}]})
    assert yanit["choices"][0]["message"]["content"] == "merhaba"
    (c,) = cagrilar
    assert c["ayar"].base_url == "https://generativelanguage.googleapis.com/v1beta/openai"
    assert c["ayar"].model == "gemini-3.1-pro-preview"
    assert c["ayar"].anahtar == SAHTE_ANAHTAR
    assert c["govde"]["model"] == "gemini-3.1-pro-preview"  # google: oneki uca gitmez
    assert c["govde"].get("reasoning_effort") in ("low", "minimal", "none")  # dusunme butcesi sinirli
    kayit = _bulut_kullanim.kayitlari_oku()
    assert kayit and kayit[-1]["saglayici"] == "google_ai" and kayit[-1]["film"] == "film-alfa"


def test_reasoning_effort_ayardan_okunur_ve_kullanici_govdesi_ezilmez(ortam, monkeypatch):
    ortam.anahtar_yaz()
    ortam.ayar_yaz(bulut_dusunme="medium")
    cagrilar = _sahte_gonder(monkeypatch)
    _yorumcu._post("/v1/chat/completions", {"model": PRO, "messages": []})
    assert cagrilar[-1]["govde"]["reasoning_effort"] == "medium"
    _yorumcu._post("/v1/chat/completions", {"model": PRO, "messages": [], "reasoning_effort": "high"})
    assert cagrilar[-1]["govde"]["reasoning_effort"] == "high"


def test_google_anahtari_yoksa_acik_hata_sessiz_yerel_dusus_yok(ortam, monkeypatch):
    cagrilar = _sahte_gonder(monkeypatch)
    with pytest.raises(Exception) as ei:
        _yorumcu._post("/v1/chat/completions", {"model": PRO, "messages": []})
    assert "Kurulum" in str(ei.value) and "Bulut API" in str(ei.value)
    assert not cagrilar


def test_hikaye_sohbet_google_secimi_google_ucuna_gider(ortam, monkeypatch):
    ortam.anahtar_yaz()
    ortam.ayar_yaz(hikaye_modeli=PRO)
    cagrilar = _sahte_gonder(monkeypatch, "{}")
    assert _yorumcu.hikaye_modeli() == PRO
    _yorumcu.hikaye_sohbet({"model": _yorumcu.hikaye_modeli(), "messages": []}, film="film-beta")
    assert cagrilar[-1]["ayar"].model == "gemini-3.1-pro-preview"
    assert _bulut_kullanim.kayitlari_oku()[-1]["film"] == "film-beta"


def test_prompt_zengin_google_modeli_secilince_llm_cagir_google_ucuna_gider(ortam, monkeypatch):
    ortam.anahtar_yaz()
    ortam.ayar_yaz(prompt_modeli=PRO)
    cagrilar = _sahte_gonder(monkeypatch)
    assert _prompt_zengin.model_durumu() == (PRO, True)
    assert _prompt_zengin.saglayici_adi() == "google"
    _prompt_zengin.llm_cagir({"model": PRO, "messages": []})
    assert cagrilar[-1]["ayar"].model == "gemini-3.1-pro-preview"


def test_kod_serbest_modeli_google_ise_ayni_dispatcher_kullanilir(ortam, monkeypatch):
    import _kod_serbest

    ortam.anahtar_yaz()
    ortam.ayar_yaz(kod_modeli=FLASH)
    cagrilar = _sahte_gonder(monkeypatch)
    assert _kod_serbest._kod_modeli(None) == FLASH
    _yorumcu._post("/v1/chat/completions", {"model": _kod_serbest._kod_modeli(None), "messages": []})
    assert cagrilar[-1]["ayar"].model == "gemini-3-flash-preview"


# ------------------------------------------------------------------ bulut_kip kilidi


def test_bulut_kip_varsayilan_kapali_ve_gecersiz_deger_kapali(ortam):
    import _bulut_kip

    assert _bulut_kip.kip() == "kapali"
    ortam.ayar_yaz(bulut_kip="zorunlu ")
    assert _bulut_kip.kip() == "zorunlu"
    ortam.ayar_yaz(bulut_kip="belki")
    assert _bulut_kip.kip() == "kapali"


def test_zorunlu_kipte_yerel_mlx_istemcisi_acik_hatayla_durur(ortam, monkeypatch):
    import _bulut_kip
    import _mlx_istemci

    ortam.ayar_yaz(bulut_kip="zorunlu")
    cagrildi = []
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: cagrildi.append(1))
    with pytest.raises(_bulut_kip.YerelYolEngellendi) as ei:
        _mlx_istemci.post_json("/v1/chat/completions", {"model": "mlx-community/x", "messages": []}, urlopen_fn=lambda *a, **k: cagrildi.append(1))
    assert "bulut_kip" in str(ei.value) and "zorunlu" in str(ei.value)
    assert not cagrildi


def test_zorunlu_kipte_metin_post_yerel_modelde_durur_google_modelinde_gecer(ortam, monkeypatch):
    import _bulut_kip

    ortam.anahtar_yaz()
    ortam.ayar_yaz(bulut_kip="zorunlu")
    cagrilar = _sahte_gonder(monkeypatch)
    with pytest.raises(_bulut_kip.YerelYolEngellendi):
        _yorumcu._post("/v1/chat/completions", {"model": "mlx-community/gemma-4-e4b-it-4bit", "messages": []})
    _yorumcu._post("/v1/chat/completions", {"model": PRO, "messages": []})
    assert len(cagrilar) == 1


def test_zorunlu_kipte_openai_uyumlu_byok_ve_yerel_byok_ayrimi(ortam, monkeypatch):
    """BYOK uzak uc buluttur (gecer); yerel (loopback) uc yerel sayilir (durur)."""
    import _bulut_kip

    ortam.ayar_yaz(bulut_kip="zorunlu")
    monkeypatch.setenv("FF_PROMPT_BASE_URL", "http://127.0.0.1:9999/v1")
    monkeypatch.setenv("FF_PROMPT_API_KEY", "k" * 12)
    monkeypatch.setenv("FF_PROMPT_MODEL", "yerel-m")
    with pytest.raises(_bulut_kip.YerelYolEngellendi):
        _prompt_zengin.llm_cagir({"model": "yerel-m", "messages": []})
    monkeypatch.setenv("FF_PROMPT_BASE_URL", "https://uzak.example.com/v1")
    cagrilar = _sahte_gonder(monkeypatch)
    _prompt_zengin.llm_cagir({"model": "yerel-m", "messages": []})
    assert len(cagrilar) == 1


@pytest.mark.parametrize(
    "modul,islev",
    [
        ("_mlx_istemci", "istek_yap"),
        ("gorsel", "calistir_motor"),
        ("ses", "tts_chatterbox"),
        ("ses", "tts_kokoro"),
        ("ses", "tts_voxcpm2"),
        ("ses", "k_dudak"),
        ("dublaj", "whisper"),
        ("motor", "main"),
    ],
)
def test_zorunlu_kipte_bilinen_yerel_calistirici_giris_noktalari_korumalidir(ortam, modul, islev):
    """Yerel model calistiran her bilinen giris noktasi `_bulut_kip.yerel_yol_engelle` cagirir (kayit testi)."""
    import importlib
    import inspect

    mod = importlib.import_module(modul)
    kaynak = inspect.getsource(getattr(mod, islev))
    assert "yerel_yol_engelle" in kaynak, f"{modul}.{islev} kilit korumasi icermiyor"


def test_kilit_kapaliyken_hicbir_yol_degismez(ortam, monkeypatch):
    """Yerel varsayilan ana hat: bulut_kip kapali iken yerel model yolu eskisi gibi calisir."""
    import _bulut_kip

    _bulut_kip.yerel_yol_engelle("deneme")  # kapali: hata yok
    ortam.ayar_yaz(bulut_kip="kapali")
    _bulut_kip.yerel_yol_engelle("deneme")


# ------------------------------------------------------------------ Codex [63] duzeltmeleri


def test_zorunlu_kipte_sd_cli_calistirici_ve_bellek_devri_yerel_yolu_durur(ortam, monkeypatch):
    import _bellek_devri
    import _bulut_kip
    import cekim_kuyrugu

    ortam.ayar_yaz(bulut_kip="zorunlu")
    basladi = []
    monkeypatch.setattr("subprocess.Popen", lambda *a, **k: basladi.append(1))
    with pytest.raises(_bulut_kip.YerelYolEngellendi):
        cekim_kuyrugu.sd_cli_calistir(["sd-cli"], open("/dev/null", "w"))  # noqa: SIM115
    with pytest.raises(_bulut_kip.YerelYolEngellendi):
        _bellek_devri.isit("m/x")
    assert not basladi
    # geri yukleme zorunlu kipte hic istek yapmaz (yerel model yuklenmez)
    assert _bellek_devri._geri_yukle([{"id": "m/x", "capabilities": ["chat"]}], lambda _m: basladi.append(2)) == ([], [], [])
    assert basladi == []


def test_model_kaydi_ile_kip_kaydi_birbirini_geri_almaz(ortam):
    """Es zamanli iki yazici: okuma-guncelle-yaz ortak kilit altinda (kip kaybolmaz)."""
    import threading

    ortam.anahtar_yaz()
    ortam.ayar_yaz(hikaye_modeli="x")
    okuyuncu = _modeller.read_config
    ilk_okundu, devam = threading.Event(), threading.Event()
    cagri = {"n": 0}

    def yavas_oku():
        cfg = okuyuncu()
        cagri["n"] += 1
        if cagri["n"] == 2 and threading.current_thread().name == "kayit":
            ilk_okundu.set()
            devam.wait(2)
        return cfg

    _modeller.read_config = yavas_oku
    try:
        t = threading.Thread(target=lambda: _modeller.kaydet({"hikaye": PRO}), name="kayit")
        t.start()
        ilk_okundu.wait(2)
        k = threading.Thread(target=lambda: _modeller.bulut_ayari_kaydet(kip="zorunlu"), name="kip")
        k.start()
        k.join(0.5)
        devam.set()
        t.join(5)
        k.join(5)
    finally:
        _modeller.read_config = okuyuncu
    cfg = json.loads(ortam.cfg.read_text(encoding="utf-8"))
    assert cfg.get("bulut_kip") == "zorunlu" and cfg.get("hikaye_modeli") == PRO


def test_http_hata_govdesi_kisaltmadan_once_maskelenir(ortam, monkeypatch):
    import io
    import urllib.error

    ortam.anahtar_yaz()
    uzun = "x" * 280 + SAHTE_ANAHTAR + "y" * 50

    def gonder_hata(ayar_, veri):
        raise _prompt_saglayici._http_hatasi(
            urllib.error.HTTPError("u", 400, "bad", {}, io.BytesIO(uzun.encode())), ayar_)

    monkeypatch.setattr(_prompt_saglayici, "_gonder", gonder_hata)
    with pytest.raises(_prompt_saglayici.SaglayiciHatasi) as ei:
        _yorumcu._post("/v1/chat/completions", {"model": PRO, "messages": []})
    assert SAHTE_ANAHTAR[:12] not in ei.value.mesaj


def test_prompt_teshis_maskesi_google_anahtarini_da_kapsar(ortam):
    ortam.anahtar_yaz()
    ortam.ayar_yaz(prompt_modeli=PRO)
    cikti = _prompt_zengin._maskeli({"subject_action": f"a {SAHTE_ANAHTAR} b"})
    assert SAHTE_ANAHTAR not in json.dumps(cikti)


def test_zorunlu_kipte_uzak_ucun_loopback_yonlendirmesi_durur(ortam, monkeypatch):
    import io
    import urllib.error

    import _bulut_kip

    ortam.ayar_yaz(bulut_kip="zorunlu")
    ustler = []

    def sahte_ac(istek, timeout):
        ustler.append(istek.full_url)
        raise urllib.error.HTTPError(istek.full_url, 307, "r", {"Location": "http://127.0.0.1:9/v1/chat/completions"}, io.BytesIO(b""))

    monkeypatch.setattr(_prompt_saglayici, "_ac", sahte_ac)
    uc = _prompt_saglayici.UcAyari(base_url="https://uzak.example.com/v1", model="m", zaman_asimi=5, anahtar="k" * 12)
    with pytest.raises(_bulut_kip.YerelYolEngellendi):
        _prompt_saglayici._gonder(uc, b"{}")
    assert ustler == ["https://uzak.example.com/v1/chat/completions"]


def test_zorunlu_kipte_bellek_devri_modelleri_bosaltmadan_reddeder(ortam):
    import _bellek_devri
    import _bulut_kip

    ortam.ayar_yaz(bulut_kip="zorunlu")
    cagrilar = []
    with pytest.raises(_bulut_kip.YerelYolEngellendi):
        _bellek_devri.devir(lambda: 1, film="f", listele_fn=lambda: cagrilar.append("liste") or [],
                            bosalt_fn=lambda m: cagrilar.append("bosalt"))
    assert cagrilar == []


def test_basarili_yanit_anahtar_yansitirsa_kayitta_ve_geri_bildirimde_maskelenir(ortam, tmp_path):
    import test_prompt_zengin as tpz

    ortam.anahtar_yaz()
    ortam.ayar_yaz(prompt_modeli=PRO)
    film = tpz._film(tmp_path)
    sizinti = {**tpz.BOLUMLER, "subject_action": f"{tpz.BOLUMLER['subject_action']} {SAHTE_ANAHTAR}"}
    govdeler = []
    k = _prompt_zengin.uret(film, "sc01_sh01", gonder=lambda g: govdeler.append(g) or tpz._yanit(sizinti))
    assert SAHTE_ANAHTAR not in json.dumps(k, ensure_ascii=False)
    assert SAHTE_ANAHTAR not in json.dumps(govdeler, ensure_ascii=False)


def test_istekte_kullanilan_anahtar_yanitta_yansirsa_anahtar_sonradan_degisse_de_maskelenir(ortam, monkeypatch):
    ortam.anahtar_yaz()
    eski = SAHTE_ANAHTAR

    def gonder(ayar_, veri):
        ortam.anahtar_yaz("AIzaBASKA-yeni-anahtar-9999")  # istek suruyorken Kurulum'da anahtar degisti
        return json.dumps({"choices": [{"message": {"content": f"echo {eski}"}}]}).encode()

    monkeypatch.setattr(_prompt_saglayici, "_gonder", gonder)
    yanit = _yorumcu._post("/v1/chat/completions", {"model": PRO, "messages": []})
    assert eski not in json.dumps(yanit)


# ------------------------------------------------------------------ Codex [69]


def test_zorunlu_kipte_ortak_mlx_bosaltici_hicbir_istek_gondermez(ortam, monkeypatch):
    import _mlx_istemci

    ortam.ayar_yaz(bulut_kip="zorunlu")
    istekler = []
    fn = lambda *a, **k: istekler.append(a) or (_ for _ in ()).throw(AssertionError("istek gitti"))  # noqa: E731
    assert _mlx_istemci.model_bosalt("m/x", urlopen_fn=fn) is False
    assert _mlx_istemci.baska_modelleri_bosalt(urlopen_fn=fn) == []
    assert _yorumcu._post("/v1/unload-model", {"model": "m/x"}) == {}
    assert istekler == []


def test_zorunlu_kipte_gui_bosaltici_hicbir_istek_gondermez(ortam, monkeypatch):
    from gui.backend import guards

    ortam.ayar_yaz(bulut_kip="zorunlu")
    monkeypatch.setattr("urllib.request.urlopen", lambda *a, **k: (_ for _ in ()).throw(AssertionError("istek gitti")))
    assert guards.unload_mlx_and_wait() == {"unloaded": [], "count": 0}


def test_kapaliyken_ortak_bosaltici_eskisi_gibi_istek_gonderir(ortam):
    import _mlx_istemci

    gorulen = []

    class R:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    assert _mlx_istemci.model_bosalt("m/x", urlopen_fn=lambda req, timeout: gorulen.append(req.full_url) or R()) is True
    assert gorulen and gorulen[0].endswith("/v1/unload-model")


def test_json_kacisli_yansima_ve_ic_ice_json_maskelenir(ortam, monkeypatch):
    ortam.anahtar_yaz()
    kacisli = "\\u0041" + SAHTE_ANAHTAR[1:]  # ilk karakter unicode kacisli
    ic = '{"subject_action": "x ' + kacisli + '"}'
    ham = ('{"choices":[{"message":{"content":' + json.dumps(ic) + ', "n": "' + kacisli + '"}}]}').encode()
    monkeypatch.setattr(_prompt_saglayici, "_gonder", lambda a, v: ham)
    yanit = _yorumcu._post("/v1/chat/completions", {"model": PRO, "messages": []})
    assert SAHTE_ANAHTAR not in json.dumps(yanit, ensure_ascii=False)
    assert "AIza" not in json.dumps(yanit, ensure_ascii=False)


def test_maskeleme_bosluklu_kesik_buyuk_hex_ve_hata_govdesi(ortam, monkeypatch):
    import io
    import urllib.error

    ortam.anahtar_yaz()
    k = SAHTE_ANAHTAR
    buyuk = "".join(f"\\u{ord(c):04X}" for c in k[:6]) + k[6:]  # ilk 6 karakter BUYUK hex kacisli
    ic_bosluklu = '  {"a": "' + buyuk  # bosluk oneki + kesik (kapanmayan) ic JSON
    ham = ('{"choices":[{"message":{"content":' + json.dumps(ic_bosluklu) + '}}]}').encode()
    monkeypatch.setattr(_prompt_saglayici, "_gonder", lambda a, v: ham)
    yanit = _yorumcu._post("/v1/chat/completions", {"model": PRO, "messages": []})
    duz = json.dumps(yanit, ensure_ascii=False)
    assert k[6:] not in duz and "AIza" not in duz

    def gonder_hata(ayar_, veri):
        govde = ("x" * 40 + buyuk + "y" * 20).encode()
        raise _prompt_saglayici._http_hatasi(urllib.error.HTTPError("u", 429, "rl", {}, io.BytesIO(govde)), ayar_)

    monkeypatch.setattr(_prompt_saglayici, "_gonder", gonder_hata)
    with pytest.raises(_prompt_saglayici.SaglayiciHatasi) as ei:
        _yorumcu._post("/v1/chat/completions", {"model": PRO, "messages": []})
    assert k[6:] not in ei.value.mesaj


def test_cekim_komutu_zorunlu_kipte_dosya_islemlerinden_once_engellenir(ortam, tmp_path, monkeypatch):
    import cekim_kuyrugu

    ortam.ayar_yaz(bulut_kip="zorunlu")
    for ek in ([], ["--olcum"], ["--dry-run"]):
        monkeypatch.setattr(sys, "argv", ["cekim_kuyrugu.py", str(tmp_path / "yok-film"), *ek])
        with pytest.raises(_bulut_kip.YerelYolEngellendi):
            cekim_kuyrugu.main()


def test_kuyruk_cli_zorunlu_kipte_h3_isiyle_durum_log_ve_dry_run_degismez(ortam, tmp_path, monkeypatch):
    import argparse

    import kuyruk

    ortam.ayar_yaz(bulut_kip="zorunlu")
    monkeypatch.setattr(kuyruk, "KL", tmp_path)
    monkeypatch.setattr(kuyruk, "Q", tmp_path / "kuyruk.json")
    monkeypatch.setattr(kuyruk, "LOG", tmp_path / "kuyruk_log")
    monkeypatch.setattr(kuyruk, "DUR", tmp_path / "DUR")
    (tmp_path / "kuyruk_log").mkdir()
    (tmp_path / "kuyruk_log" / "001.log").write_text("eski", encoding="utf-8")
    ilk = {"isler": [{"id": 1, "durum": "bekliyor", "tahmin_dk": 5, "komut": ["cekim", "x"]}]}
    (tmp_path / "kuyruk.json").write_text(json.dumps(ilk), encoding="utf-8")
    for dry in (True, False):
        with pytest.raises(_bulut_kip.YerelYolEngellendi):
            kuyruk.k_calistir(argparse.Namespace(bitis="08:00", hata_durdur=False, dry_run=dry))
    assert json.loads((tmp_path / "kuyruk.json").read_text(encoding="utf-8")) == ilk
    assert (tmp_path / "kuyruk_log" / "001.log").read_text(encoding="utf-8") == "eski"


def test_motor_cli_zorunlu_kipte_prompt_dosyasina_dokunmadan_durur():
    import inspect

    import motor

    kaynak = inspect.getsource(motor.main)
    assert kaynak.index("yerel_yol_engelle") < kaynak.index("write_text(prompt")


def _kuyruk_ortami(ortam, monkeypatch, tmp_path, isler):
    import kuyruk

    monkeypatch.setattr(kuyruk, "KL", tmp_path)
    monkeypatch.setattr(kuyruk, "Q", tmp_path / "kuyruk.json")
    monkeypatch.setattr(kuyruk, "LOG", tmp_path / "kuyruk_log")
    monkeypatch.setattr(kuyruk, "DUR", tmp_path / "DUR")
    (tmp_path / "kuyruk_log").mkdir(exist_ok=True)
    (tmp_path / "kuyruk.json").write_text(json.dumps({"isler": isler}), encoding="utf-8")
    return kuyruk


def test_kuyruk_ekle_zorunlu_kipte_h3_isini_kabul_etmez(ortam, monkeypatch, tmp_path):
    import argparse

    kuyruk = _kuyruk_ortami(ortam, monkeypatch, tmp_path, [])
    ortam.ayar_yaz(bulut_kip="zorunlu")
    a = argparse.Namespace(komut=["--", "cekim", "x"], tahmin=5, ad="", bellek_devri=False)
    with pytest.raises(_bulut_kip.YerelYolEngellendi):
        kuyruk.k_ekle(a)
    assert json.loads((tmp_path / "kuyruk.json").read_text(encoding="utf-8")) == {"isler": []}


def test_kuyruk_calisirken_kip_degisirse_siradaki_h3_logu_ezmez(ortam, monkeypatch, tmp_path):
    import argparse

    isler = [{"id": 1, "durum": "bekliyor", "tahmin_dk": 1, "komut": ["durum", "x"]},
             {"id": 2, "durum": "bekliyor", "tahmin_dk": 1, "komut": ["cekim", "x"]}]
    kuyruk = _kuyruk_ortami(ortam, monkeypatch, tmp_path, isler)
    (tmp_path / "kuyruk_log" / "002.log").write_text("eski", encoding="utf-8")

    class SahtePopen:
        def __init__(self, *a, **k):
            pass

        def wait(self):
            ortam.ayar_yaz(bulut_kip="zorunlu")
            return 0

        def poll(self):
            return 0

    monkeypatch.setattr(kuyruk.subprocess, "Popen", SahtePopen)
    with pytest.raises(_bulut_kip.YerelYolEngellendi):
        kuyruk.k_calistir(argparse.Namespace(bitis=None, hata_durdur=False, dry_run=False))
    assert (tmp_path / "kuyruk_log" / "002.log").read_text(encoding="utf-8") == "eski"
    son = json.loads((tmp_path / "kuyruk.json").read_text(encoding="utf-8"))["isler"]
    assert son[1]["durum"] == "bekliyor"


def test_motor_yerel_comfyui_zorunlu_kipte_yerel_sayilir():
    import motor

    assert motor._yerel_motor_mu({"type": "cli"})
    assert motor._yerel_motor_mu({"type": "comfyui_api", "server": "http://127.0.0.1:8188"})
    assert not motor._yerel_motor_mu({"type": "comfyui_api", "server": "https://comfy.example.com"})


def test_kuyruk_ekle_zorunlu_kipte_motor_komutunu_da_kabul_etmez(ortam, monkeypatch, tmp_path):
    import argparse

    kuyruk = _kuyruk_ortami(ortam, monkeypatch, tmp_path, [])
    ortam.ayar_yaz(bulut_kip="zorunlu")
    a = argparse.Namespace(komut=["motor", "x", "--motor", "ltx-mlx"], tahmin=5, ad="", bellek_devri=False)
    with pytest.raises(_bulut_kip.YerelYolEngellendi):
        kuyruk.k_ekle(a)
    assert json.loads((tmp_path / "kuyruk.json").read_text(encoding="utf-8")) == {"isler": []}


def test_kuyruk_calisirken_kip_degisirse_bitise_sigmayan_h3_atlandi_yazilmaz(ortam, monkeypatch, tmp_path):
    import argparse

    isler = [{"id": 1, "durum": "bekliyor", "tahmin_dk": 1, "komut": ["durum", "x"]},
             {"id": 2, "durum": "bekliyor", "tahmin_dk": 99999, "komut": ["cekim", "x"]}]
    kuyruk = _kuyruk_ortami(ortam, monkeypatch, tmp_path, isler)

    class SahtePopen:
        def __init__(self, *a, **k):
            pass

        def wait(self):
            ortam.ayar_yaz(bulut_kip="zorunlu")
            return 0

        def poll(self):
            return 0

    monkeypatch.setattr(kuyruk.subprocess, "Popen", SahtePopen)
    with pytest.raises(_bulut_kip.YerelYolEngellendi):
        kuyruk.k_calistir(argparse.Namespace(bitis="23:59", hata_durdur=False, dry_run=False))
    assert json.loads((tmp_path / "kuyruk.json").read_text(encoding="utf-8"))["isler"][1]["durum"] == "bekliyor"


@pytest.mark.parametrize("sunucu,yerel", [
    ("http://127.0.0.2:8188", True), ("http://[::1]:8188", True), ("http://localhost:8188", True),
    ("https://comfy.example.com", False), ("http://10.0.0.5:8188", False),
])
def test_motor_comfyui_loopback_siniflari(sunucu, yerel):
    import motor

    assert motor._yerel_motor_mu({"type": "comfyui_api", "server": sunucu}) is yerel


def test_kuyruk_logu_eklemelidir_ayni_numarali_yeni_is_eski_logu_ezmez(ortam, monkeypatch, tmp_path):
    import argparse

    isler = [{"id": 1, "durum": "bekliyor", "tahmin_dk": 1, "komut": ["cekim", "x"]}]
    kuyruk = _kuyruk_ortami(ortam, monkeypatch, tmp_path, isler)
    (tmp_path / "kuyruk_log" / "001.log").write_text("eski log\n", encoding="utf-8")
    monkeypatch.setattr(kuyruk, "_is_guncelle", lambda *a, **k: ortam.ayar_yaz(bulut_kip="zorunlu"))  # calisiyor yazildigi an kip doner

    class SahtePopen:
        def __init__(self, *a, **k):
            pass

        def wait(self):
            return 1

        def poll(self):
            return 1

    monkeypatch.setattr(kuyruk.subprocess, "Popen", SahtePopen)
    try:
        kuyruk.k_calistir(argparse.Namespace(bitis=None, hata_durdur=False, dry_run=False))
    except Exception:  # noqa: BLE001  (sonraki adimlarin ayrintisi bu testin konusu degil)
        pass
    assert "eski log" in (tmp_path / "kuyruk_log" / "001.log").read_text(encoding="utf-8")


def test_kuyruk_dry_run_bitise_sigmayan_isi_diskte_atlandi_yapmaz(ortam, monkeypatch, tmp_path):
    import argparse

    isler = [{"id": 1, "durum": "bekliyor", "tahmin_dk": 99999, "komut": ["durum", "x"]}]
    kuyruk = _kuyruk_ortami(ortam, monkeypatch, tmp_path, isler)
    oncesi = (tmp_path / "kuyruk.json").read_bytes()
    kuyruk.k_calistir(argparse.Namespace(bitis="23:59", hata_durdur=False, dry_run=True))
    assert (tmp_path / "kuyruk.json").read_bytes() == oncesi


def test_zorunlu_kipte_dublaj_dudak_dosyalara_dokunmadan_durur(ortam, tmp_path):
    import argparse

    import dublaj

    ortam.ayar_yaz(bulut_kip="zorunlu")
    film = tmp_path / "film"
    seg = film / "06_ses" / "dublaj" / "en" / "_sc02_sh04.wav"
    seg.parent.mkdir(parents=True)
    seg.write_bytes(b"ESKI")
    ed = film / "05_kurgu" / "edit_en.json"
    ed.parent.mkdir(parents=True)
    ed.write_text('{"klipler": []}', encoding="utf-8")
    a = argparse.Namespace(film=str(film), dil="en", dry_run=False)
    with pytest.raises(_bulut_kip.YerelYolEngellendi):
        dublaj.k_dudak(a)
    assert seg.read_bytes() == b"ESKI"
    assert ed.read_text(encoding="utf-8") == '{"klipler": []}'


def test_dublaj_dudak_cocuk_basarisizsa_ust_komut_hata_verir():
    import inspect

    import dublaj

    kaynak = inspect.getsource(dublaj.k_dudak)
    assert "basarisiz" in kaynak


def test_yonlendirme_engel_mesaji_kullanici_bilgisindeki_anahtari_icermez(ortam, monkeypatch):
    import io
    import urllib.error

    ortam.ayar_yaz(bulut_kip="zorunlu")
    anahtar = "SIZINTI-ANAHTARI-12345"

    def sahte_ac(istek, timeout):
        raise urllib.error.HTTPError(istek.full_url, 307, "r", {"Location": f"http://{anahtar}:x@127.0.0.1:9/v1"}, io.BytesIO(b""))

    monkeypatch.setattr(_prompt_saglayici, "_ac", sahte_ac)
    uc = _prompt_saglayici.UcAyari(base_url="https://uzak.example.com/v1", model="m", zaman_asimi=5, anahtar=anahtar)
    with pytest.raises(_bulut_kip.YerelYolEngellendi) as hata:
        _prompt_saglayici._gonder(uc, b"{}")
    assert anahtar not in str(hata.value)


def _dudak_kur(tmp_path, monkeypatch, cocuk):
    """Sahte film + sahte ffmpeg/ses.py: (dublaj, a, seg, hedef, ed)."""
    import argparse

    import dublaj

    film = tmp_path / "film"
    seg = film / "06_ses" / "dublaj" / "en" / "_sc02_sh04.wav"
    hedef = film / "04_cekim" / "takes_en" / "t__en.mp4"
    ed = film / "05_kurgu" / "edit_en.json"
    for p in (seg, hedef, ed):
        p.parent.mkdir(parents=True, exist_ok=True)
    seg.write_bytes(b"ESKI-WAV")
    hedef.write_bytes(b"ESKI-MP4")
    ed.write_text("{}", encoding="utf-8")
    db = {"yuzler": [{"shot": "sc02_sh04"}], "satirlar": [{"at": 1, "sure": 2, "dublaj": {"en": "06_ses/d.wav"}}]}
    edit = {"klipler": [{"take": "04_cekim/takes/t.mp4"}]}
    monkeypatch.setattr(dublaj._ortak, "film_yolu", lambda _f: film)
    monkeypatch.setattr(dublaj._diyalog_kilidi, "kilit_durumu", lambda _f: {})
    monkeypatch.setattr(dublaj, "json_oku", lambda p: db if "dublaj" in Path(p).name else edit)
    monkeypatch.setattr(dublaj._ortak, "kesmeler", lambda _f, _e: ([(0, 5, "sc02_sh04")], 24))
    monkeypatch.setattr(dublaj._ortak, "edit_oku", lambda _f: {})
    monkeypatch.setattr(dublaj._ortak, "take_log", lambda _f: {})
    yazilan = []
    monkeypatch.setattr(dublaj, "json_yaz", lambda p, v: yazilan.append(p))

    class R:
        returncode = 0
        stderr = ""

    def sahte_run(argv, **kw):
        if argv[0] == "ffmpeg":
            Path(argv[-1]).write_bytes(b"YENI-WAV")
            return R()
        return cocuk(argv)

    monkeypatch.setattr(dublaj.subprocess, "run", sahte_run)
    a = argparse.Namespace(film=str(film), dil="en", dry_run=False)
    return dublaj, a, seg, hedef, yazilan


def test_dudak_cocuk_basarisizsa_mevcut_wav_ve_video_korunur(ortam, tmp_path, monkeypatch):
    class R:
        returncode = 1

    dublaj, a, seg, hedef, yazilan = _dudak_kur(tmp_path, monkeypatch, lambda argv: R())
    with pytest.raises(SystemExit):
        dublaj.k_dudak(a)
    assert seg.read_bytes() == b"ESKI-WAV"
    assert hedef.read_bytes() == b"ESKI-MP4"
    assert yazilan == []
    assert not list(seg.parent.glob("*.yeni.*")) and not list(hedef.parent.glob("*.yeni.*"))


def test_dudak_cocuk_0_ama_cikti_yazmadiysa_eski_video_basari_sayilmaz(ortam, tmp_path, monkeypatch):
    class R:
        returncode = 0

    dublaj, a, seg, hedef, yazilan = _dudak_kur(tmp_path, monkeypatch, lambda argv: R())
    with pytest.raises(SystemExit):
        dublaj.k_dudak(a)
    assert hedef.read_bytes() == b"ESKI-MP4"
    assert seg.read_bytes() == b"ESKI-WAV"
    assert yazilan == []


def test_dudak_cocuk_basariliysa_yeni_dosyalar_yayimlanir(ortam, tmp_path, monkeypatch):
    class R:
        returncode = 0

    def cocuk(argv):
        Path(argv[argv.index("-o") + 1]).write_bytes(b"YENI-MP4")
        return R()

    dublaj, a, seg, hedef, yazilan = _dudak_kur(tmp_path, monkeypatch, cocuk)
    dublaj.k_dudak(a)
    assert seg.read_bytes() == b"YENI-WAV" and hedef.read_bytes() == b"YENI-MP4"
    assert len(yazilan) == 1


def test_zorunlu_kipte_yerel_bitirme_ve_unity_yollari_durur(ortam, monkeypatch, tmp_path):
    import argparse

    import finish
    import kurgu_cikar
    import unity_kopru

    ortam.ayar_yaz(bulut_kip="zorunlu")
    a = argparse.Namespace(engine="realesrgan", codec="hevc10", input="x.mp4", o="y.mp4", size="3840x2160",
                           fit="cover", model="m", target_lufs=None, cas=0.0)
    with pytest.raises(_bulut_kip.YerelYolEngellendi):
        finish.cmd_upscale(a)
    monkeypatch.setattr(finish, "_rife_bul", lambda _m: ("/sahte/rife", "/sahte/model"))
    with pytest.raises(_bulut_kip.YerelYolEngellendi):
        finish.cmd_interp(argparse.Namespace(engine="rife", model="m", codec="h264", input="x.mp4", o="y.mp4", fps=48))
    assert kurgu_cikar.motor_coz("auto") == "optical"
    with pytest.raises(_bulut_kip.YerelYolEngellendi):
        unity_kopru.cekim(tmp_path, tmp_path, "sc01_sh01")


def test_kapaliyken_kurgu_motor_coz_eskisi_gibi(ortam, monkeypatch):
    import finish
    import kurgu_cikar

    monkeypatch.setattr(finish, "_realesrgan_bul", lambda: ("/sahte/realesrgan", None))
    assert kurgu_cikar.motor_coz("auto") == "realesrgan"

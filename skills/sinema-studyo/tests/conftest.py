"""Ortak test kurulumu: iskelet hatti varsayilan KAPALI (testler gercek Chrome render'i ya da model cagirmasin).
Gercek hazirlik/render deneyen testler `@pytest.mark.iskelet_gercek` ile isaretlenir."""
import os
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))


def pytest_configure(config):
    config.addinivalue_line("markers", "bos_ram_gercek: gercek _kapi.bos_ram_gb olcumunu sinar (varsayilan sabit-bol fixture'i atlar)")
    config.addinivalue_line("markers", "iskelet_gercek: gercek iskelet render'i / hazir() denetimi (varsayilan kapali fixture'i atlar)")
    config.addinivalue_line("markers", "zenginlestir_gercek: oto._zenginlestir_kimlik'in gercek govdesini sinar (varsayilan kapali fixture'i atlar)")
    config.addinivalue_line("markers", "karakter_ondoldur_gercek: oto._karakter_alan_on_doldur'un gercek govdesini sinar (varsayilan kapali fixture'i atlar)")
    config.addinivalue_line("markers", "prompt_zengin_gercek: oto._prompt_zengin_yurut'un gercek govdesini sinar (varsayilan kapali fixture'i atlar)")
    config.addinivalue_line("markers", "ffmpeg_gerekli: PATH'te ffmpeg yoksa atlanir")
    config.addinivalue_line("markers", "three_gerekli: kokte node_modules/three yoksa atlanir (CI'da `npm ci` kurar)")
    config.addinivalue_line("markers", "kod_render: gercek headless Chrome ile sahne3d render eder; FF_KOD_TESTS=1 ile zorunlu arac denetimi yapar")
    config.addinivalue_line("markers", "blender: gercek headless Blender calistirir; FF_BLENDER_TESTS=1 ile zorunlu arac denetimi yapar")


def _three_var_mi():
    import _kod_mimari
    return _kod_mimari.three_yolu() is not None


def _blender_eksikleri():
    """FF_BLENDER_TESTS=1 acikken eksik Blender on kosullarini dondurur (hazirsa [])."""
    import _blender_sahne_kur
    if _blender_sahne_kur.blender_bul() is None:
        return ["Blender ikilisi bulunamadi (BLENDER_PATH/PATH)"]
    return []


def _kod_render_eksikleri():
    """FF_KOD_TESTS=1 acikken eksik Chrome/kod render on kosullarini dondurur (hazirsa [])."""
    import _metin
    import kod

    eksikler = []
    if not _three_var_mi():
        eksikler.append("node_modules/three yok")
    if not kod.node_bul():
        eksikler.append("node ikilisi yok")
    if not kod.capture_bul():
        eksikler.append("capture.mjs yok (CINECODE_CAPTURE)")
    if not _metin.chrome_yolu():
        eksikler.append("Chrome/Chromium ikilisi yok (SINEMA_CHROME/PATH)")
    return eksikler


def _blender_testi_acik_mi():
    if os.environ.get("FF_BLENDER_TESTS") != "1":
        return False
    return not _blender_eksikleri()


def _kod_render_engeli():
    """Gercek sahne3d render testinin atlanma veya hata nedeni (hazirsa None)."""
    if os.environ.get("FF_KOD_TESTS") != "1":
        return "FF_KOD_TESTS=1 gerekir"
    eksikler = _kod_render_eksikleri()
    return ", ".join(eksikler) if eksikler else None


def pytest_collection_modifyitems(config, items):
    ffmpeg_yok = shutil.which("ffmpeg") is None
    durum = {
        "blender_secilen": 0,
        "blender_gecen": 0,
        "blender_atlanan": [],
        "kod_secilen": 0,
        "kod_gecen": 0,
        "kod_atlanan": [],
    }
    config._ff_real_render = durum

    blender_items = [item for item in items if item.get_closest_marker("blender")]
    if blender_items:
        if os.environ.get("FF_BLENDER_TESTS") != "1":
            for item in blender_items:
                item.add_marker(pytest.mark.skip(reason="gercek Blender testi: FF_BLENDER_TESTS=1 gerekir"))
        else:
            durum["blender_secilen"] = len(blender_items)
            eksikler = _blender_eksikleri()
            if eksikler:
                raise pytest.UsageError(
                    "FF_BLENDER_TESTS=1 acik ancak gercek Blender ortami eksik: "
                    f"{', '.join(eksikler)}. Sifir render ile yesil donulmez."
                )

    kod_items = [item for item in items if item.get_closest_marker("kod_render")]
    if kod_items:
        if os.environ.get("FF_KOD_TESTS") != "1":
            for item in kod_items:
                item.add_marker(pytest.mark.skip(reason="kod_render: FF_KOD_TESTS=1 gerekir"))
        else:
            durum["kod_secilen"] = len(kod_items)
            eksikler = _kod_render_eksikleri()
            if eksikler:
                raise pytest.UsageError(
                    "FF_KOD_TESTS=1 acik ancak gercek Chrome/kod render ortami eksik: "
                    f"{', '.join(eksikler)}. Sifir render ile yesil donulmez."
                )

    three_yok = None
    for item in items:
        if ffmpeg_yok and item.get_closest_marker("ffmpeg_gerekli"):
            item.add_marker(pytest.mark.skip(reason="ffmpeg PATH'te yok"))
        if item.get_closest_marker("three_gerekli"):
            if three_yok is None:
                three_yok = not _three_var_mi()
            if three_yok:
                item.add_marker(pytest.mark.skip(reason="node_modules/three yok (kokte `npm ci` calistirin)"))


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    rep = outcome.get_result()
    durum = getattr(item.config, "_ff_real_render", None)
    if not durum:
        return
    for isaret, onek in (("blender", "blender"), ("kod_render", "kod")):
        if not item.get_closest_marker(isaret):
            continue
        if rep.when == "call" and rep.passed:
            durum[f"{onek}_gecen"] += 1
        elif rep.skipped and rep.when in ("setup", "call"):
            neden = rep.longrepr[2] if isinstance(rep.longrepr, tuple) and len(rep.longrepr) >= 3 else str(rep.longrepr)
            durum[f"{onek}_atlanan"].append((item.nodeid, neden))


def pytest_sessionfinish(session, exitstatus):
    durum = getattr(session.config, "_ff_real_render", None)
    if not durum or exitstatus != 0:
        return
    hatalar = []
    if os.environ.get("FF_BLENDER_TESTS") == "1" and durum["blender_secilen"] > 0 and durum["blender_gecen"] == 0:
        hatalar.append(
            f"FF_BLENDER_TESTS=1: {durum['blender_secilen']} Blender testi secildi ama 0 test gecti "
            f"(atlanan: {len(durum['blender_atlanan'])}); sifir render ile yesil donulmez."
        )
    if os.environ.get("FF_KOD_TESTS") == "1" and durum["kod_secilen"] > 0 and durum["kod_gecen"] == 0:
        hatalar.append(
            f"FF_KOD_TESTS=1: {durum['kod_secilen']} kod_render testi secildi ama 0 test gecti "
            f"(atlanan: {len(durum['kod_atlanan'])}); sifir render ile yesil donulmez."
        )
    if hatalar:
        durum["sifir_render_hatalari"] = hatalar
        session.exitstatus = pytest.ExitCode.TESTS_FAILED


def pytest_terminal_summary(terminalreporter, exitstatus, config):
    durum = getattr(config, "_ff_real_render", None)
    if not durum:
        return
    satirlar = []
    if os.environ.get("FF_BLENDER_TESTS") == "1" and durum["blender_secilen"] > 0:
        satirlar.append(
            f"blender: secilen={durum['blender_secilen']} gecen={durum['blender_gecen']} "
            f"atlanan={len(durum['blender_atlanan'])}"
        )
        for nodeid, neden in durum["blender_atlanan"]:
            satirlar.append(f"  skip [blender] {nodeid}: {neden}")
    if os.environ.get("FF_KOD_TESTS") == "1" and durum["kod_secilen"] > 0:
        satirlar.append(
            f"kod_render: secilen={durum['kod_secilen']} gecen={durum['kod_gecen']} "
            f"atlanan={len(durum['kod_atlanan'])}"
        )
        for nodeid, neden in durum["kod_atlanan"]:
            satirlar.append(f"  skip [kod_render] {nodeid}: {neden}")
    for hata in durum.get("sifir_render_hatalari", []):
        satirlar.append(f"HATA: {hata}")
    if satirlar:
        terminalreporter.section("Gercek Render Ozeti (CX-7)")
        for satir in satirlar:
            terminalreporter.write_line(satir)


@pytest.fixture(autouse=True)
def _iskelet_kapali(request, monkeypatch):
    if request.node.get_closest_marker("iskelet_gercek"):
        return
    import _iskelet
    monkeypatch.setattr(_iskelet, "hazir", lambda: (False, "test: iskelet kapali"))


@pytest.fixture
def tam_otomatik(tmp_path, monkeypatch):
    """Pilotu referans durağı olmadan tam otomatik calistirir (referans durağı kendi testinde olculur)."""
    ayar = tmp_path / "tam_otomatik_config.json"
    ayar.write_text('{"referans_duraklat": false}', encoding="utf-8")
    monkeypatch.setenv("SINEMA_CONFIG", str(ayar))


@pytest.fixture(autouse=True)
def _bos_ram_bol(request, monkeypatch):
    """BELLEK kapisinin bos RAM ve bellek baskisi olcumu (`vm_stat`/`sysctl`) testleri makinenin o anki bellegine baglamasin.
    Olcumu ya da kapinin dusuk RAM/baski davranisini sinayan testler kendi sahtesini kurar ya da `bos_ram_gercek` ile isaretlenir."""
    if request.node.get_closest_marker("bos_ram_gercek"):
        return
    import _kapi
    import cekim_kuyrugu
    monkeypatch.setattr(_kapi, "bos_ram_gb", lambda: 64.0)
    monkeypatch.setattr(
        cekim_kuyrugu,
        "sistem_bellek_durumu",
        lambda: {
            "available_gb": 64.0,
            "wired_gb": 8.0,
            "compressed_gb": 0.5,
            "swap_used_gb": 0.0,
            "swap_total_gb": 2.0,
            "measured": True,
        },
    )


@pytest.fixture(autouse=True)
def _kart_modeli_kapali(monkeypatch):
    """Kart tarifi profili testlerde gercek dil modelini cagirmasin (MLX-Serve gelistirici makinesinde acik olabilir).
    Profili sinayan test `_kart_oner.yerel_llm`i kendi sahtesiyle degistirir."""
    import _kart_oner

    def kapali(*_a, **_k):
        raise OSError("test: dil modeli kapali")
    monkeypatch.setattr(_kart_oner, "yerel_llm", kapali, raising=False)


@pytest.fixture(autouse=True)
def _pilot_zenginlestirme_kapali(request, monkeypatch):
    """Otomatik pilotun tarif zenginlestirmesi testlerde canli MLX-Serve'i cagirmasin (gelistirici makinesinde acik olabilir,
    model yuklenirken test dakikalarca bekler; CI'da hizli hata verdigi icin orada fark edilmez).
    Fonksiyonun govdesini kendi sahtesiyle sinayan testler `@pytest.mark.zenginlestir_gercek` ile isaretlenir."""
    if request.node.get_closest_marker("zenginlestir_gercek"):
        return
    import oto
    monkeypatch.setattr(oto, "_zenginlestir_kimlik", lambda film, k, uyarilar: None)


@pytest.fixture(autouse=True)
def _pilot_karakter_ondoldur_kapali(request, monkeypatch):
    """Otomatik pilotun 12 alan karakter on-doldurmasi ilgisiz testlerde canli MLX-Serve'i cagirmasin.
    Fonksiyonun govdesini kendi sahtesiyle sinayan testler `@pytest.mark.karakter_ondoldur_gercek` ile isaretlenir."""
    if request.node.get_closest_marker("karakter_ondoldur_gercek"):
        return
    import oto
    monkeypatch.setattr(oto, "_karakter_alan_on_doldur", lambda *a, **k: [], raising=False)


@pytest.fixture(autouse=True)
def _pilot_prompt_zengin_kapali(request, monkeypatch):
    """Pilotun H3 prompt zenginlestirmesi testlerde runner'a ek cagri eklemesin ve canli MLX-Serve'e gitmesin.
    Adimin govdesini sinayan testler `@pytest.mark.prompt_zengin_gercek` ile isaretlenir."""
    if request.node.get_closest_marker("prompt_zengin_gercek"):
        return
    import oto
    monkeypatch.setattr(oto, "_prompt_zengin_yurut", lambda *a, **k: None, raising=False)


@pytest.fixture(autouse=True)
def _prompt_byok_ortami_temiz(monkeypatch):
    """Kullanicinin kabugundaki FF_PROMPT_* (BYOK) degiskenleri testlere sizip gercek uca istek atmasin."""
    for ad in ("FF_PROMPT_BASE_URL", "FF_PROMPT_API_KEY", "FF_PROMPT_MODEL", "FF_PROMPT_TIMEOUT_S"):
        monkeypatch.delenv(ad, raising=False)

"""CX-7 ve CX-8: istege bagli gercek Blender/Chrome CI isi, 0-render fail-closed conftest ve Ruff kapsam testleri."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO_KOK = Path(__file__).resolve().parents[3]
CI_YAML_YOLU = REPO_KOK / ".github" / "workflows" / "ci.yml"
SKILL_PYPROJECT = REPO_KOK / "skills" / "sinema-studyo" / "pyproject.toml"
SKILL_TESTS = Path(__file__).resolve().parent


def _ci_metni() -> str:
    return CI_YAML_YOLU.read_text(encoding="utf-8")


def _ci_yaml_yukle() -> dict:
    """PyYAML kuruluysa gercek YAML sozdizimini dogrular; yoksa temel bolumleri cozer."""
    metin = _ci_metni()
    try:
        import yaml  # type: ignore[import-untyped]
    except ImportError:
        return {}
    veri = yaml.safe_load(metin)
    assert isinstance(veri, dict)
    return veri


def _job_blogu(metin: str, job_adi: str) -> str:
    m = re.search(rf"(?m)^  {re.escape(job_adi)}:\n(.*?)(?=^  [a-zA-Z0-9_-]+:\n|\Z)", metin, flags=re.DOTALL)
    assert m, f"CI icinde '{job_adi}' isi bulunamadi"
    return m.group(1)


def _ruff_ikilisi() -> str | None:
    aday = Path(sys.executable).parent / "ruff"
    if aday.is_file() and os.access(aday, os.X_OK):
        return str(aday)
    return shutil.which("ruff")


# ------------------------------------------------------------------ CX-7: CI YAML yapisi


def test_ci_yaml_gecerli_ve_istek_veya_planli_real_render_isi_var():
    metin = _ci_metni()
    veri = _ci_yaml_yukle()
    if veri:
        tetikler = veri.get("on") or veri.get(True)
        assert isinstance(tetikler, dict)
        assert "push" in tetikler and "pull_request" in tetikler
        assert "workflow_dispatch" in tetikler or "schedule" in tetikler
        assert "real-render-checks" in veri["jobs"]
        assert "python-tests" in veri["jobs"]

    assert "workflow_dispatch:" in metin
    assert "real-render-checks:" in metin

    render_isi = _job_blogu(metin, "real-render-checks")
    # Normal push/PR kosularinda hizli kalmak icin yalniz workflow_dispatch veya schedule ile calismali
    assert "workflow_dispatch" in render_isi
    assert "FF_BLENDER_TESTS" in render_isi
    assert "FF_KOD_TESTS" in render_isi

    # Normal python-tests isi gercek render bayraklarini acmamali
    python_isi = _job_blogu(metin, "python-tests")
    assert "FF_BLENDER_TESTS" not in python_isi
    assert "FF_KOD_TESTS" not in python_isi


def test_ci_real_render_isi_arac_kurulumu_kapisi_ve_sifir_render_yasagi_icerir():
    render_isi = _job_blogu(_ci_metni(), "real-render-checks")
    # Blender ve Chrome/Chromium kurulum + varlik kontrolu (hata verip durmali)
    assert "blender" in render_isi.lower()
    assert "blender --version" in render_isi or '"$BLENDER_BIN" --version' in render_isi
    assert "chromium" in render_isi.lower() or "google-chrome" in render_isi.lower()
    assert "SINEMA_CHROME" in render_isi
    # En az 1 gercek testin gectiginin kaniti ve skip dokumu (-rs + JUnit/sayac kapisi)
    assert "-rs" in render_isi
    assert "junitxml" in render_isi
    # Uretim Filmler/ klasorune asla yazilmamali, yalniz tmp_path testleri
    assert "Filmler/" not in render_isi or "test ! -d Filmler" in render_isi


# ------------------------------------------------------------------ CX-7: conftest fail-closed semantigi


def _sahte_item(nodeid: str, marker_ad: str, config):
    isaretler = [marker_ad]

    class _Item:
        def __init__(self):
            self.nodeid = nodeid
            self.config = config
            self.eklenen_isaretler = []

        def get_closest_marker(self, ad: str):
            return SimpleNamespace(name=ad) if ad in isaretler else None

        def add_marker(self, marker):
            self.eklenen_isaretler.append(marker)

    return _Item()


def test_conftest_bayrak_kapaliyken_blender_ve_kod_render_sessizce_atlanir(monkeypatch):
    import conftest

    monkeypatch.delenv("FF_BLENDER_TESTS", raising=False)
    monkeypatch.delenv("FF_KOD_TESTS", raising=False)

    cfg = SimpleNamespace()
    b_item = _sahte_item("test_b.py::test_1", "blender", cfg)
    k_item = _sahte_item("test_k.py::test_1", "kod_render", cfg)
    conftest.pytest_collection_modifyitems(cfg, [b_item, k_item])

    assert any(m.name == "skip" for m in b_item.eklenen_isaretler)
    assert any(m.name == "skip" for m in k_item.eklenen_isaretler)


def test_conftest_ff_blender_acik_ama_blender_yoksa_skip_degil_acik_hata_verir(monkeypatch):
    import _blender_sahne_kur
    import conftest

    monkeypatch.setenv("FF_BLENDER_TESTS", "1")
    monkeypatch.delenv("FF_KOD_TESTS", raising=False)
    monkeypatch.setattr(_blender_sahne_kur, "blender_bul", lambda: None)

    cfg = SimpleNamespace()
    b_item = _sahte_item("test_b.py::test_1", "blender", cfg)
    with pytest.raises(pytest.UsageError, match="Blender"):
        conftest.pytest_collection_modifyitems(cfg, [b_item])
    assert b_item.eklenen_isaretler == []


def test_conftest_ff_kod_acik_ama_chrome_yoksa_skip_degil_acik_hata_verir(monkeypatch, tmp_path):
    import _metin
    import conftest
    import kod

    monkeypatch.delenv("FF_BLENDER_TESTS", raising=False)
    monkeypatch.setenv("FF_KOD_TESTS", "1")
    monkeypatch.setattr(conftest, "_three_var_mi", lambda: True)
    monkeypatch.setattr(kod, "node_bul", lambda: "/usr/bin/node")
    monkeypatch.setattr(kod, "capture_bul", lambda: tmp_path / "capture.mjs")
    monkeypatch.setattr(_metin, "chrome_yolu", lambda: None)

    cfg = SimpleNamespace()
    k_item = _sahte_item("test_k.py::test_1", "kod_render", cfg)
    with pytest.raises(pytest.UsageError, match="Chrome"):
        conftest.pytest_collection_modifyitems(cfg, [k_item])
    assert k_item.eklenen_isaretler == []


def test_conftest_ff_kod_acik_ama_capture_yoksa_skip_degil_acik_hata_verir(monkeypatch):
    import _metin
    import conftest
    import kod

    monkeypatch.delenv("FF_BLENDER_TESTS", raising=False)
    monkeypatch.setenv("FF_KOD_TESTS", "1")
    monkeypatch.setattr(conftest, "_three_var_mi", lambda: True)
    monkeypatch.setattr(kod, "node_bul", lambda: "/usr/bin/node")
    monkeypatch.setattr(kod, "capture_bul", lambda: None)
    monkeypatch.setattr(_metin, "chrome_yolu", lambda: "/usr/bin/chromium")

    cfg = SimpleNamespace()
    k_item = _sahte_item("test_k.py::test_1", "kod_render", cfg)
    with pytest.raises(pytest.UsageError, match="capture.mjs"):
        conftest.pytest_collection_modifyitems(cfg, [k_item])


def test_conftest_tum_secilen_gercek_testler_atlanirsa_sifir_render_yesil_donmez(monkeypatch):
    import conftest

    monkeypatch.setenv("FF_BLENDER_TESTS", "1")
    monkeypatch.delenv("FF_KOD_TESTS", raising=False)

    session = SimpleNamespace(
        exitstatus=0,
        config=SimpleNamespace(
            _ff_real_render={
                "blender_secilen": 5,
                "blender_gecen": 0,
                "blender_atlanan": [("test_blender_paket_gercek.py::test_a", "Blender 5.2+ gerekli")],
                "kod_secilen": 0,
                "kod_gecen": 0,
                "kod_atlanan": [],
            }
        ),
    )
    conftest.pytest_sessionfinish(session, 0)
    assert session.exitstatus == pytest.ExitCode.TESTS_FAILED
    assert session.config._ff_real_render["sifir_render_hatalari"]


def test_conftest_en_az_bir_gercek_test_gecerse_session_yesil_kalir(monkeypatch):
    import conftest

    monkeypatch.setenv("FF_BLENDER_TESTS", "1")
    monkeypatch.delenv("FF_KOD_TESTS", raising=False)

    session = SimpleNamespace(
        exitstatus=0,
        config=SimpleNamespace(
            _ff_real_render={
                "blender_secilen": 6,
                "blender_gecen": 1,
                "blender_atlanan": [("test_blender_paket_gercek.py::test_a", "Blender 5.2+ gerekli")],
                "kod_secilen": 0,
                "kod_gecen": 0,
                "kod_atlanan": [],
            }
        ),
    )
    conftest.pytest_sessionfinish(session, 0)
    assert session.exitstatus == 0


def test_subprocess_ff_kod_tests_arac_eksikken_sifir_render_yesil_donmez(tmp_path):
    """Gercek pytest alt sureci: FF_KOD_TESTS=1 + CINECODE_CAPTURE yok -> rc != 0."""
    env = {
        **os.environ,
        "FF_KOD_TESTS": "1",
        "CINECODE_CAPTURE": str(tmp_path / "yok-capture.mjs"),
    }
    env.pop("FF_BLENDER_TESTS", None)
    r = subprocess.run(
        [sys.executable, "-m", "pytest", str(SKILL_TESTS / "test_kod_sahne3d_nesne.py"), "-m", "kod_render"],
        capture_output=True,
        text=True,
        env=env,
        timeout=30,
    )
    assert r.returncode != 0, (r.stdout, r.stderr)
    birlesik = r.stdout + "\n" + r.stderr
    assert "FF_KOD_TESTS=1" in birlesik and "capture.mjs" in birlesik


# ------------------------------------------------------------------ CX-8: Ruff kapsami ve _plan_bagla


def test_ci_ruff_adimi_sinema_studyo_scripts_icerir():
    python_isi = _job_blogu(_ci_metni(), "python-tests")
    m = re.search(r"run:\s*ruff check ([^\n]+)", python_isi)
    assert m, "python-tests icinde ruff check adimi yok"
    hedefler = m.group(1).split()
    for beklenen in ("scripts", "gui/backend", "mcp", "skills/sinema-studyo/scripts"):
        assert beklenen in hedefler, f"ruff hedeflerinde eksik: {beklenen} ({hedefler})"


def test_sinema_studyo_yerel_ruff_yapilandirmasi_kullanilir_ve_scripts_temiz():
    assert SKILL_PYPROJECT.is_file()
    pyproject_metni = SKILL_PYPROJECT.read_text(encoding="utf-8")
    assert "[tool.ruff]" in pyproject_metni and '"B"' in pyproject_metni

    ruff = _ruff_ikilisi()
    if not ruff:
        pytest.skip("ruff ikilisi PATH/venv icinde yok")

    ayar = subprocess.run(
        [ruff, "check", "--show-settings", "skills/sinema-studyo/scripts/_plan_bagla.py"],
        cwd=REPO_KOK,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert ayar.returncode == 0, ayar.stderr
    assert "skills/sinema-studyo/pyproject.toml" in ayar.stdout

    kontrol = subprocess.run(
        [ruff, "check", "skills/sinema-studyo/scripts"],
        cwd=REPO_KOK,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert kontrol.returncode == 0, kontrol.stdout + "\n" + kontrol.stderr


def test_plan_bagla_ruff_temizligi_davranisi_korur():
    import _plan_bagla as pb

    assert "heavy" in pb.GENEL_SOZCUKLER
    assert "olan" in pb.GENEL_SOZCUKLER
    assert pb._ifade_geciyor([], ["kaptan"]) is False
    assert pb._ifade_geciyor(["kaptan"], ["yasli", "kaptan"]) is True
    assert pb._ifade_geciyor(["suleyman", "reis"], ["suleyman", "reis", "guvertede"]) is True
    assert pb._ifade_geciyor(["suleyman", "reis"], ["suleyman", "yasli", "reis"]) is True
    assert pb._ifade_geciyor(["suleyman", "reis"], ["suleyman", "cok", "yasli", "reis"]) is False

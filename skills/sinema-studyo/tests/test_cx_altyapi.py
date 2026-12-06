"""CX-7 ve CX-8: self-hosted render-dogrulama.yml, fail-closed render_on_kontrol.py, conftest ve Ruff testleri."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO_KOK = Path(__file__).resolve().parents[3]
CI_YAML_YOLU = REPO_KOK / ".github" / "workflows" / "ci.yml"
RENDER_YAML_YOLU = REPO_KOK / ".github" / "workflows" / "render-dogrulama.yml"
RENDER_AYAR_YOLU = REPO_KOK / "configs" / "render-dogrulama.json"
RENDER_KONTROL_YOLU = REPO_KOK / "scripts" / "render_on_kontrol.py"
SKILL_PYPROJECT = REPO_KOK / "skills" / "sinema-studyo" / "pyproject.toml"
SKILL_TESTS = Path(__file__).resolve().parent

PINLI_CAPTURE_SHA256 = "fb3afa093db8a855e8f79deabe7bf5011994a235dd39084b019f4d8b2e6540dc"


def _yaml_yukle(yol: Path) -> dict:
    metin = yol.read_text(encoding="utf-8")
    try:
        import yaml  # type: ignore[import-untyped]
    except ImportError:
        return {}
    veri = yaml.safe_load(metin)
    assert isinstance(veri, dict)
    return veri


def _ruff_ikilisi() -> str | None:
    aday = Path(sys.executable).parent / "ruff"
    if aday.is_file() and os.access(aday, os.X_OK):
        return str(aday)
    return shutil.which("ruff")


def _render_kontrol_modulu():
    assert RENDER_KONTROL_YOLU.is_file(), f"On-kontrol betigi yok: {RENDER_KONTROL_YOLU}"
    spec = importlib.util.spec_from_file_location("render_on_kontrol", RENDER_KONTROL_YOLU)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _sahte_calistirilebilir(yol: Path) -> Path:
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    yol.chmod(yol.stat().st_mode | stat.S_IXUSR)
    return yol


def _sahte_ortam_kur(tmp_path: Path, *, capture_icerik: bytes = b"sahte-capture-mjs"):
    repo = tmp_path / "repo"
    (repo / "node_modules" / "three").mkdir(parents=True)
    blender = _sahte_calistirilebilir(tmp_path / "bin" / "blender")
    chrome = _sahte_calistirilebilir(tmp_path / "bin" / "chrome")
    node = _sahte_calistirilebilir(tmp_path / "bin" / "node")
    capture = tmp_path / "cinecode" / "capture.mjs"
    capture.parent.mkdir(parents=True, exist_ok=True)
    capture.write_bytes(capture_icerik)
    sha = hashlib.sha256(capture_icerik).hexdigest()
    ayar = tmp_path / "render-dogrulama.json"
    ayar.write_text(
        json.dumps(
            {
                "blender_asgari_surum": [5, 2],
                "node_asgari_ana": 22,
                "capture_mjs_sha256": sha,
            }
        ),
        encoding="utf-8",
    )
    return {
        "repo": repo,
        "blender": str(blender),
        "chrome": str(chrome),
        "node": str(node),
        "capture": capture,
        "ayar": ayar,
        "sha": sha,
    }


def _sahte_calistir(blender_cikti="Blender 5.2.1", chrome_cikti="Google Chrome 134.0.0.0", node_cikti="v22.14.0"):
    def _calistir(cmd, zaman_asimi=15.0):
        arac = Path(cmd[0]).name.lower()
        if "blender" in arac:
            return (0, blender_cikti) if blender_cikti is not None else (1, "blender hata")
        if "chrome" in arac or "chromium" in arac:
            return (0, chrome_cikti) if chrome_cikti is not None else (1, "chrome hata")
        if "node" in arac:
            return (0, node_cikti) if node_cikti is not None else (1, "node hata")
        return (1, "bilinmeyen arac")

    return _calistir


# ------------------------------------------------------------------ CX-7: Pinli ayar & workflow yapisi


def test_pinli_render_dogrulama_ayari_gecerli_ve_capture_sha256_pinli():
    assert RENDER_AYAR_YOLU.is_file(), f"Eksik yapilandirma: {RENDER_AYAR_YOLU}"
    veri = json.loads(RENDER_AYAR_YOLU.read_text(encoding="utf-8"))
    assert veri["capture_mjs_sha256"] == PINLI_CAPTURE_SHA256
    assert isinstance(veri["blender_asgari_surum"], list) and len(veri["blender_asgari_surum"]) >= 2
    assert tuple(veri["blender_asgari_surum"][:2]) >= (5, 2)
    assert isinstance(veri["node_asgari_ana"], int) and veri["node_asgari_ana"] >= 22
    # capture.mjs repoya kopyalanmamis olmali
    assert not list(REPO_KOK.glob("scripts/capture.mjs"))
    assert not list((REPO_KOK / "skills" / "sinema-studyo").rglob("capture.mjs"))


def test_ci_yaml_hizli_kalir_ve_yalniz_cx8_ruff_kapsamini_icerir():
    metin = CI_YAML_YOLU.read_text(encoding="utf-8")
    veri = _yaml_yukle(CI_YAML_YOLU)
    if veri:
        tetikler = veri.get("on") or veri.get(True)
        assert set(tetikler.keys()) == {"push", "pull_request"}
        assert "real-render-checks" not in veri["jobs"]
        assert set(veri["jobs"].keys()) == {"python-tests", "frontend-tests"}
    assert "FF_BLENDER_TESTS" not in metin
    assert "FF_KOD_TESTS" not in metin
    assert "real-render-checks" not in metin


def test_render_dogrulama_workflow_self_hosted_macos_ve_yalniz_workflow_dispatch():
    assert RENDER_YAML_YOLU.is_file(), f"Eksik workflow: {RENDER_YAML_YOLU}"
    metin = RENDER_YAML_YOLU.read_text(encoding="utf-8")
    veri = _yaml_yukle(RENDER_YAML_YOLU)
    if veri:
        tetikler = veri.get("on") or veri.get(True)
        assert isinstance(tetikler, dict) and set(tetikler.keys()) == {"workflow_dispatch"}
        isler = veri["jobs"]
        assert len(isler) >= 1
        ilk_is = next(iter(isler.values()))
        assert ilk_is["runs-on"] == ["self-hosted", "macOS", "filmfactory-render"]

    assert "workflow_dispatch" in metin
    assert "self-hosted" in metin and "macOS" in metin and "filmfactory-render" in metin
    assert "ubuntu-latest" not in metin and "apt-get" not in metin
    assert "scripts/render_on_kontrol.py" in metin
    assert "FF_BLENDER_TESTS" in metin
    assert "FF_KOD_TESTS" in metin
    assert "-rs" in metin
    assert "junit" in metin.lower()
    assert "upload-artifact" in metin
    assert "test ! -d Filmler" in metin


# ------------------------------------------------------------------ CX-7: render_on_kontrol.py birim testleri


def test_on_kontrol_tum_araclar_ve_pinli_sha256_uygunsa_yesil(tmp_path):
    mod = _render_kontrol_modulu()
    ort = _sahte_ortam_kur(tmp_path)
    sonuc = mod.on_kontrol(
        ayar_yolu=ort["ayar"],
        env={"CINECODE_CAPTURE": str(ort["capture"])},
        repo_kok=ort["repo"],
        blender_yolu=ort["blender"],
        chrome_yolu=ort["chrome"],
        node_yolu=ort["node"],
        calistir=_sahte_calistir(),
    )
    assert sonuc["ok"] is True, sonuc
    assert sonuc["hatalar"] == []
    assert sonuc["araclar"]["capture_sha256"] == ort["sha"]


def test_on_kontrol_eksik_blender_kirmizi(tmp_path):
    mod = _render_kontrol_modulu()
    ort = _sahte_ortam_kur(tmp_path)
    sonuc = mod.on_kontrol(
        ayar_yolu=ort["ayar"],
        env={"CINECODE_CAPTURE": str(ort["capture"])},
        repo_kok=ort["repo"],
        blender_yolu="",
        chrome_yolu=ort["chrome"],
        node_yolu=ort["node"],
        calistir=_sahte_calistir(),
    )
    assert sonuc["ok"] is False
    assert any("Blender" in h for h in sonuc["hatalar"])


def test_on_kontrol_eksik_chrome_kirmizi(tmp_path):
    mod = _render_kontrol_modulu()
    ort = _sahte_ortam_kur(tmp_path)
    sonuc = mod.on_kontrol(
        ayar_yolu=ort["ayar"],
        env={"CINECODE_CAPTURE": str(ort["capture"])},
        repo_kok=ort["repo"],
        blender_yolu=ort["blender"],
        chrome_yolu="",
        node_yolu=ort["node"],
        calistir=_sahte_calistir(),
    )
    assert sonuc["ok"] is False
    assert any("Chrome" in h for h in sonuc["hatalar"])


def test_on_kontrol_eksik_cinecode_capture_kirmizi(tmp_path):
    mod = _render_kontrol_modulu()
    ort = _sahte_ortam_kur(tmp_path)
    sonuc = mod.on_kontrol(
        ayar_yolu=ort["ayar"],
        env={},
        repo_kok=ort["repo"],
        blender_yolu=ort["blender"],
        chrome_yolu=ort["chrome"],
        node_yolu=ort["node"],
        calistir=_sahte_calistir(),
    )
    assert sonuc["ok"] is False
    assert any("CINECODE_CAPTURE" in h for h in sonuc["hatalar"])


def test_on_kontrol_yanlis_capture_sha256_kirmizi(tmp_path):
    mod = _render_kontrol_modulu()
    ort = _sahte_ortam_kur(tmp_path, capture_icerik=b"beklenen-icerik")
    ort["capture"].write_bytes(b"degistirilmis-icerik")
    sonuc = mod.on_kontrol(
        ayar_yolu=ort["ayar"],
        env={"CINECODE_CAPTURE": str(ort["capture"])},
        repo_kok=ort["repo"],
        blender_yolu=ort["blender"],
        chrome_yolu=ort["chrome"],
        node_yolu=ort["node"],
        calistir=_sahte_calistir(),
    )
    assert sonuc["ok"] is False
    assert any("sha256" in h.lower() for h in sonuc["hatalar"])


def test_on_kontrol_eski_blender_surumu_kirmizi(tmp_path):
    mod = _render_kontrol_modulu()
    ort = _sahte_ortam_kur(tmp_path)
    sonuc = mod.on_kontrol(
        ayar_yolu=ort["ayar"],
        env={"CINECODE_CAPTURE": str(ort["capture"])},
        repo_kok=ort["repo"],
        blender_yolu=ort["blender"],
        chrome_yolu=ort["chrome"],
        node_yolu=ort["node"],
        calistir=_sahte_calistir(blender_cikti="Blender 4.2.3"),
    )
    assert sonuc["ok"] is False
    assert any("5.2" in h and "Blender" in h for h in sonuc["hatalar"])


def test_on_kontrol_eski_node_surumu_kirmizi(tmp_path):
    mod = _render_kontrol_modulu()
    ort = _sahte_ortam_kur(tmp_path)
    sonuc = mod.on_kontrol(
        ayar_yolu=ort["ayar"],
        env={"CINECODE_CAPTURE": str(ort["capture"])},
        repo_kok=ort["repo"],
        blender_yolu=ort["blender"],
        chrome_yolu=ort["chrome"],
        node_yolu=ort["node"],
        calistir=_sahte_calistir(node_cikti="v20.11.0"),
    )
    assert sonuc["ok"] is False
    assert any("Node" in h and "22" in h for h in sonuc["hatalar"])


def test_junit_ozet_sifir_gecen_yalniz_skip_kirmizi_en_az_bir_gecen_yesil_ve_skip_dokumlu(tmp_path):
    mod = _render_kontrol_modulu()
    yalniz_skip = tmp_path / "skip_only.xml"
    yalniz_skip.write_text(
        '<testsuite tests="2" skipped="2" failures="0" errors="0">'
        '<testcase classname="t" name="a"><skipped message="Blender 5.2+ gerekli"/></testcase>'
        '<testcase classname="t" name="b"><skipped message="Blender 5.2+ gerekli"/></testcase>'
        "</testsuite>",
        encoding="utf-8",
    )
    red = mod.junit_ozet_dogrula(yalniz_skip, etiket="blender")
    assert red["ok"] is False
    assert red["gecen"] == 0 and red["atlanan"] == 2
    assert len(red["atlananlar"]) == 2
    assert mod.main(["--junit", str(yalniz_skip), "--etiket", "blender"]) == 1

    karisik = tmp_path / "mixed.xml"
    karisik.write_text(
        '<testsuite tests="3" skipped="1" failures="0" errors="0">'
        '<testcase classname="t" name="smoke"/>'
        '<testcase classname="t" name="render"/>'
        '<testcase classname="t" name="opt"><skipped message="opsiyonel kisit"/></testcase>'
        "</testsuite>",
        encoding="utf-8",
    )
    ozet_dosya = tmp_path / "ozet.json"
    yesil = mod.junit_ozet_dogrula(karisik, etiket="blender")
    assert yesil["ok"] is True
    assert yesil["gecen"] == 2 and yesil["atlanan"] == 1
    assert yesil["atlananlar"] == [{"test": "t.opt", "neden": "opsiyonel kisit"}]
    assert mod.main(["--junit", str(karisik), "--etiket", "blender", "--ozet-cikti", str(ozet_dosya)]) == 0
    kayitli = json.loads(ozet_dosya.read_text(encoding="utf-8"))
    assert kayitli["ok"] is True and kayitli["gecen"] == 2 and len(kayitli["atlananlar"]) == 1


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


# ------------------------------------------------------------------ CX-8: Ruff kapsami, yeni betik ve _plan_bagla


def test_ci_ruff_adimi_sinema_studyo_scripts_icerir():
    metin = CI_YAML_YOLU.read_text(encoding="utf-8")
    m = re.search(r"run:\s*ruff check ([^\n]+)", metin)
    assert m, "ci.yml icinde ruff check adimi yok"
    hedefler = m.group(1).split()
    for beklenen in ("scripts", "gui/backend", "mcp", "skills/sinema-studyo/scripts"):
        assert beklenen in hedefler, f"ruff hedeflerinde eksik: {beklenen} ({hedefler})"


def test_sinema_studyo_yerel_ruff_yapilandirmasi_ve_yeni_betik_temiz():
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
        [ruff, "check", "skills/sinema-studyo/scripts", "scripts/render_on_kontrol.py"],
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

"""C-01: yazi katmanli serbest plan da Three.js modulunden kurulur (kod.py `three_is = ... or serbest_kayit`), GPU kilidi alir."""
from __future__ import annotations

import asyncio
import json
from unittest.mock import AsyncMock

import pytest

from gui.backend import guards, kod_sablon
from gui.backend.routes import shoot as shoot_route
from gui.backend.routes.shoot import KodRenderRequest, _kod_render_needs_gpu
from gui.backend.runner import JobRecord


def _film(tmp_path, monkeypatch, shots):
    film = tmp_path / "demo"
    (film / "03_previz").mkdir(parents=True, exist_ok=True)
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": shots}), encoding="utf-8")
    monkeypatch.setattr(guards, "FILMLER_DIR", tmp_path)
    monkeypatch.setattr("gui.backend.routes.shoot.get_project_dir", lambda _s: film)
    return film


def test_yazi_katmanli_serbest_plan_gpu_kilidi_alir(tmp_path, monkeypatch):
    _film(tmp_path, monkeypatch, [{"id": "sh01", "engine": "kod", "kod_mod": "serbest", "yazi": {"baslik": "Gece"}}])
    assert _kod_render_needs_gpu("demo", KodRenderRequest(plan="sh01", yazi=True)) is True
    assert _kod_render_needs_gpu("demo", KodRenderRequest(yazi=True)) is True


@pytest.mark.parametrize("kaynak", ["json", "mjs", "kod_mod"])
def test_serbest_uc_kaynak_da_yazi_true_iken_gpu_ister(tmp_path, monkeypatch, kaynak):
    """Yalniz serbest/<sid>.json, yalniz serbest/<sid>.mjs veya yalniz kod_mod='serbest' (html olmadan) -> GPU gerekli."""
    shot = {"id": "sh01", "engine": "kod", "yazi": {"baslik": "Gece"}}
    if kaynak == "kod_mod":
        shot["kod_mod"] = "serbest"
    film = _film(tmp_path, monkeypatch, [shot])
    serbest_dir = film / "03_previz" / "kod" / "serbest"
    if kaynak == "json":
        serbest_dir.mkdir(parents=True)
        (serbest_dir / "sh01.json").write_text('{"motor": "three"}', encoding="utf-8")
    elif kaynak == "mjs":
        serbest_dir.mkdir(parents=True)
        (serbest_dir / "sh01.mjs").write_text("export default function() {}\n", encoding="utf-8")

    # sh01.html yokken bile kod.py serbest_plani_mi True doner ve GPU kilidi alinir
    assert not (film / "03_previz" / "kod" / "sh01.html").exists()
    assert _kod_render_needs_gpu("demo", KodRenderRequest(plan="sh01", yazi=True)) is True
    assert _kod_render_needs_gpu("demo", KodRenderRequest(yazi=True)) is True

    # Gercek kod_render ucu da is_gpu=True ile is baslatir
    monkeypatch.setattr(shoot_route, "validate_slug", lambda _s: None)
    monkeypatch.setattr(shoot_route.dry_run_store, "verify", lambda *_a, **_k: None)
    monkeypatch.setattr(shoot_route.dry_run_store, "consume", lambda *_a, **_k: None)
    fake_job = JobRecord(job_id="k1", subcommand="kod", command_label="kod", argv=["kod"], is_gpu=True, slug="demo")
    mock_start = AsyncMock(return_value=fake_job)
    monkeypatch.setattr(shoot_route.runner, "start_job", mock_start)
    asyncio.run(shoot_route.kod_render("demo", KodRenderRequest(plan="sh01", yazi=True, confirm_token="tok")))
    assert mock_start.await_args.kwargs["is_gpu"] is True


def test_kod_serbest_plan_var_kod_py_serbest_plani_mi_kullanir(tmp_path, monkeypatch):
    """Tek kaynak: _kod_serbest_plan_var mantigi kopyalamaz, kod_sablon._kod.serbest_plani_mi cagirir."""
    _film(tmp_path, monkeypatch, [{"id": "sh01", "engine": "kod", "yazi": {"baslik": "Gece"}}])
    calls: list[tuple[str, str]] = []

    def sahte_serbest(kod_dir, shot):
        calls.append((str(kod_dir), str(shot.get("id"))))
        return True

    monkeypatch.setattr(kod_sablon._kod, "serbest_plani_mi", sahte_serbest)
    assert _kod_render_needs_gpu("demo", KodRenderRequest(plan="sh01", yazi=True)) is True
    assert len(calls) == 1 and calls[0][1] == "sh01"


def test_yazi_katmanli_sablon_plani_gpu_kilidi_almaz(tmp_path, monkeypatch):
    _film(tmp_path, monkeypatch, [{"id": "sh01", "engine": "kod", "kod_sablon": "sahne3d", "yazi": {"baslik": "Gece"}}])
    assert _kod_render_needs_gpu("demo", KodRenderRequest(plan="sh01", yazi=True)) is False

"""Task 1: shoot.py kod render GPU kilidi karar matrisi testleri."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from gui.backend.routes.shoot import KodRenderRequest, _kod_render_needs_gpu


def test_kod_render_needs_gpu_explicit_templates():
    assert _kod_render_needs_gpu("demo", KodRenderRequest(sablon="sahne3d")) is True
    assert _kod_render_needs_gpu("demo", KodRenderRequest(sablon="mimari")) is True
    assert _kod_render_needs_gpu("demo", KodRenderRequest(sablon="sahne3d", yazi=True)) is False
    assert _kod_render_needs_gpu("demo", KodRenderRequest(sablon="mimari", yazi=True)) is False
    assert _kod_render_needs_gpu("demo", KodRenderRequest(sablon="pafta")) is False
    assert _kod_render_needs_gpu("demo", KodRenderRequest(sablon="veri")) is False


def _shotlist_film(tmp_path, monkeypatch, shots):
    import json

    film = tmp_path / "demo"
    (film / "03_previz").mkdir(parents=True, exist_ok=True)
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": shots}), encoding="utf-8")
    monkeypatch.setattr("gui.backend.routes.shoot.get_project_dir", lambda _s: film)


def test_kod_render_needs_gpu_auto_and_batch_reads_effective_template(tmp_path, monkeypatch):
    _shotlist_film(tmp_path, monkeypatch, [
        {"id": "sh01", "engine": "kod", "kod_sablon": "sahne3d"},
        {"id": "sh02", "engine": "kod", "kod_sablon": "pafta"},
        {"id": "sh03", "engine": "kod", "kod_sablon": "mimari"},
        {"id": "sh04", "engine": "h3", "kod_sablon": "sahne3d"},
    ])

    # Tekil plan + sablon=None -> sh01 sahne3d => True; sh02 pafta => False
    assert _kod_render_needs_gpu("demo", KodRenderRequest(plan="sh01")) is True
    assert _kod_render_needs_gpu("demo", KodRenderRequest(plan="sh02")) is False
    assert _kod_render_needs_gpu("demo", KodRenderRequest(plan="sh02,sh03")) is True
    # Toplu (plan=None, sablon=None) -> en az bir kod plani 3B => True
    assert _kod_render_needs_gpu("demo", KodRenderRequest()) is True
    # Shotlist'te olmayan plan: kod.py hata verir, GPU gerekmez
    assert _kod_render_needs_gpu("demo", KodRenderRequest(plan="yok99")) is False

    # Yalniz 2D kod planlari (sh04 h3 oldugu icin toplu seciminde sayilmaz) => False
    _shotlist_film(tmp_path, monkeypatch, [
        {"id": "sh02", "engine": "kod", "kod_sablon": "pafta"},
        {"id": "sh04", "engine": "h3", "kod_sablon": "sahne3d"},
    ])
    assert _kod_render_needs_gpu("demo", KodRenderRequest()) is False


def test_kod_onizleme_returns_html_and_404_for_missing_shot(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from gui.backend.app import app

    film = tmp_path / "demo"
    (film / "03_previz").mkdir(parents=True)
    (film / "03_previz" / "shotlist.json").write_text(
        '{"shots": [{"id": "sh01", "engine": "kod", "kod_sablon": "pafta", "duration_s": 2.0}]}',
        encoding="utf-8",
    )
    monkeypatch.setattr("gui.backend.routes.shoot.get_project_dir", lambda _s: film)
    monkeypatch.setattr("gui.backend.routes.shoot.validate_slug", lambda _s: None)

    c = TestClient(app)
    r = c.get("/api/projects/demo/shots/sh01/kod-onizleme")
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]
    assert "window.captureFrame" in r.text

    r404 = c.get("/api/projects/demo/shots/yok99/kod-onizleme")
    assert r404.status_code == 404

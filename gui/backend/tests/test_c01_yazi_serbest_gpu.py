"""C-01: yazi katmanli serbest plan da Three.js modulunden kurulur (kod.py `three_is = ... or serbest_kayit`), GPU kilidi alir."""
from __future__ import annotations

import json

from gui.backend.routes.shoot import KodRenderRequest, _kod_render_needs_gpu


def _film(tmp_path, monkeypatch, shots):
    film = tmp_path / "demo"
    (film / "03_previz").mkdir(parents=True, exist_ok=True)
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": shots}), encoding="utf-8")
    monkeypatch.setattr("gui.backend.routes.shoot.get_project_dir", lambda _s: film)


def test_yazi_katmanli_serbest_plan_gpu_kilidi_alir(tmp_path, monkeypatch):
    _film(tmp_path, monkeypatch, [{"id": "sh01", "engine": "kod", "kod_mod": "serbest", "yazi": {"baslik": "Gece"}}])
    assert _kod_render_needs_gpu("demo", KodRenderRequest(plan="sh01", yazi=True)) is True
    assert _kod_render_needs_gpu("demo", KodRenderRequest(yazi=True)) is True


def test_yazi_katmanli_sablon_plani_gpu_kilidi_almaz(tmp_path, monkeypatch):
    _film(tmp_path, monkeypatch, [{"id": "sh01", "engine": "kod", "kod_sablon": "sahne3d", "yazi": {"baslik": "Gece"}}])
    assert _kod_render_needs_gpu("demo", KodRenderRequest(plan="sh01", yazi=True)) is False

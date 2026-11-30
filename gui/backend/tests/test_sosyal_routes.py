"""Sosyal Merkez rotalari: sahte MCP sunucusuyla; gercek uygulama asla cagrilmaz."""
from __future__ import annotations

import json
import stat
import subprocess
import sys

import pytest
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.tests.film_root import BRIEF, ROOT, SCRIPTS

client = TestClient(app)
FAKE = SCRIPTS.parent / "tests" / "fake_sosyal_merkez_mcp.py"
AI = {"ai_kullanimi": True, "ai_etiket_onay": True, "telif_onay": True}


@pytest.fixture()
def sahte(tmp_path, monkeypatch):
    sh = tmp_path / "sahte-mcp"
    sh.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{FAKE}"\n')
    sh.chmod(sh.stat().st_mode | stat.S_IXUSR)
    monkeypatch.setenv("SOSYAL_MERKEZ_MCP", str(sh))
    monkeypatch.setenv("FAKE_LOG", str(tmp_path / "log.jsonl"))
    return tmp_path


@pytest.fixture()
def slug(request):
    ad = "sosyal-" + request.node.name.replace("_", "-")[:30]
    subprocess.run([sys.executable, str(SCRIPTS / "film_baslat.py"), ad, "--kok", str(ROOT)], check=True, capture_output=True)
    f = ROOT / ad
    (f / "00_brief" / "brief.md").write_text(BRIEF, encoding="utf-8")
    return ad


def _hazir(slug, ai=AI, lisans="- Kritik lisans engeli gorulmedi.\n"):
    f = ROOT / slug
    (f / "08_teslim" / "masters").mkdir(parents=True, exist_ok=True)
    (f / "08_teslim" / "masters" / "m.mp4").write_bytes(b"x")
    (f / "08_teslim" / "LICENSE_REPORT.md").write_text("# R\n" + lisans)
    p = f / "02_senaryo" / "senaryo.json"
    p.parent.mkdir(exist_ok=True)
    p.write_text(json.dumps({"dramaturji_ayar": ai} if ai else {}))


def _log(tmp):
    p = tmp / "log.jsonl"
    return [json.loads(s) for s in p.read_text().splitlines()] if p.exists() else []


def test_durum_ve_hesaplar(sahte):
    assert client.get("/api/sosyal/durum").json() == {"kurulu": True, "surum": "9.9.9"}
    assert client.get("/api/sosyal/hesaplar").json() == {"hesaplar": [{"id": 3, "platform": "youtube", "ad": "Kanal"}]}


def test_uygulama_yok(monkeypatch, tmp_path):
    monkeypatch.setenv("SOSYAL_MERKEZ_MCP", str(tmp_path / "yok"))
    d = client.get("/api/sosyal/durum").json()
    assert d["kurulu"] is False and d["hata"]
    r = client.get("/api/sosyal/hesaplar")
    assert r.status_code == 503 and "Sosyal Merkez" in r.json()["detail"]


def test_hazirlik(slug, sahte):
    _hazir(slug)
    d = client.get(f"/api/projects/{slug}/sosyal/hazirlik").json()
    assert d["on_kosullar"] == [] and d["master"] == "08_teslim/masters/m.mp4" and d["onerilen_kind"] == "video"
    assert "yapay zeka" in d["govde"] and _log(sahte) == []


def test_hazirlik_engeller(slug):
    d = client.get(f"/api/projects/{slug}/sosyal/hazirlik").json()
    assert d["master"] is None and len(d["on_kosullar"]) >= 3


def test_taslak_dry_run_varsayilan(slug, sahte):
    _hazir(slug)
    r = client.post(f"/api/projects/{slug}/sosyal/taslak", json={"hesap_id": 3, "kind": "video", "govde": "Merhaba"})
    assert r.status_code == 200 and r.json()["dry_run"] is True and r.json()["plan"]["dry_run"] is True
    assert [c["args"]["dry_run"] for c in _log(sahte) if c["ad"] == "create_draft"] == [True]


def test_gercek_taslak_onaysiz_400(slug, sahte):
    _hazir(slug)
    r = client.post(f"/api/projects/{slug}/sosyal/taslak", json={"hesap_id": 3, "kind": "video", "govde": "x", "dry_run": False})
    assert r.status_code == 400 and _log(sahte) == []


def test_gercek_taslak_onayli(slug, sahte):
    _hazir(slug)
    r = client.post(f"/api/projects/{slug}/sosyal/taslak",
                    json={"hesap_id": 3, "kind": "video", "govde": "x", "dry_run": False, "onay": True})
    assert r.status_code == 200 and r.json()["taslak"]["id"] == 41 and "plan" not in r.json()


def test_on_kosul_412(slug, sahte):
    _hazir(slug, ai=None)
    r = client.post(f"/api/projects/{slug}/sosyal/taslak", json={"hesap_id": 3, "kind": "video", "govde": "x"})
    assert r.status_code == 412 and any("AI" in b for b in r.json()["detail"]["on_kosullar"]) and _log(sahte) == []


def test_slug_guvenligi(sahte):
    assert client.get("/api/projects/..%2Fx/sosyal/hazirlik").status_code in (400, 404)
    assert client.post("/api/projects/BAD SLUG/sosyal/taslak", json={"hesap_id": 1, "kind": "video", "govde": "x"}).status_code in (400, 404)

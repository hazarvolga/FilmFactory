"""Salt okunur denetimde dogrulanan bulgularin gerileme testleri (P0/P1/P2)."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from gui.backend import guards
from gui.backend.app import app
from gui.backend.routes import master as master_route
from gui.backend.routes import queue as queue_route
from gui.backend.routes import shoot as shoot_route
from gui.backend.runner import JobRecord

client = TestClient(app)


# ---------------------------------------------------------------- P0-2 kuyruk: bitisik --bayrak=deger
@pytest.mark.parametrize("komut", [
    ["bitir", "export", "Filmler/amat/x.mp4", "-o=/etc/passwd"],
    ["bitir", "export", "Filmler/amat/x.mp4", "-o", "/etc/passwd"],
    ["besteci", "uret", "amat", "--dosya=/etc/passwd"],
    ["besteci", "uret", "amat", "--dosya=../../disari.wav"],
])
def test_kuyruk_yol_bayragi_bitisik_ve_ayri_bicimde_proje_disina_cikamaz(komut):
    with pytest.raises(HTTPException) as e:
        queue_route._validate_queue_command(komut)
    assert e.value.status_code == 400


def test_kuyruk_bitisik_bayrak_proje_icindeyse_gecer():
    hedef = str(queue_route.FILMLER_DIR / "amat" / "08_teslim" / "y.mp4")
    kaynak = str(queue_route.FILMLER_DIR / "amat" / "x.mp4")
    temiz = queue_route._validate_queue_command(["bitir", "export", kaynak, f"-o={hedef}"])
    assert temiz[-1] == f"-o={hedef}"


# ---------------------------------------------------------------- P0-1 + P1-9 cekim: kapali kapi 403, belirtec harcanmaz
def _film(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, slug: str = "kapi-film") -> str:
    film = tmp_path / slug
    (film / "03_previz").mkdir(parents=True)
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": [{"id": "sc01_sh01"}]}), encoding="utf-8")
    monkeypatch.setattr(guards, "FILMLER_DIR", tmp_path)
    return slug


def test_cekim_kapisi_kapaliyken_403_doner_ve_onay_belirteci_harcanmaz_kontrol_gerekli_keyframe(tmp_path, monkeypatch):
    slug = _film(tmp_path, monkeypatch)
    monkeypatch.setattr(shoot_route, "read_project_state", lambda _s: {"brief_gate_error": "", "h3_gate_error": ""})
    kapi = shoot_route.SHOOT_GATES[0]
    assert kapi == "keyframe kontrol"

    async def _onaylar(_s):
        return {"closed_gates": [{"ad": kapi, "sorun": "kontrol gerekli: sc01_sh01"}]}

    monkeypatch.setattr(shoot_route, "read_approvals", _onaylar)
    body = shoot_route.ShootRequest()
    argv = shoot_route._build_shoot_argv(slug, body)
    token = guards.dry_run_store.issue(["cekim", *argv])
    body = shoot_route.ShootRequest(confirm_token=token)
    with pytest.raises(HTTPException) as e:
        asyncio.run(shoot_route.shoot_start(slug, body))
    assert e.value.status_code == 403 and kapi in e.value.detail
    guards.dry_run_store.verify(token, ["cekim", *argv])  # hala gecerli: yeniden denemede 428 yok


def test_bayat_storyboard_ve_eksik_brief_cekimi_403_ile_durdurmaz(tmp_path, monkeypatch):
    slug = _film(tmp_path, monkeypatch)
    monkeypatch.setattr(shoot_route, "read_project_state",
                        lambda _s: {"brief_gate_error": "brief eksik", "h3_gate_error": ""})

    async def _onaylar(_s):
        return {"closed_gates": [], "warnings": [{"ad": "storyboard", "sorun": "onay bayat"},
                                                 {"ad": "brief", "sorun": "brief eksik"}]}

    monkeypatch.setattr(shoot_route, "read_approvals", _onaylar)

    class _Gecildi(Exception):
        pass

    def _durdur(*_a, **_k):
        raise _Gecildi()

    monkeypatch.setattr(shoot_route, "_unload_loaded_mlx_models", _durdur)
    body = shoot_route.ShootRequest()
    argv = shoot_route._build_shoot_argv(slug, body)
    token = guards.dry_run_store.issue(["cekim", *argv])
    try:
        asyncio.run(shoot_route.shoot_start(slug, shoot_route.ShootRequest(confirm_token=token)))
    except HTTPException as e:
        assert e.status_code != 403, e.detail
    except _Gecildi:
        pass


def test_h3_kapisi_hala_403(tmp_path, monkeypatch):
    slug = _film(tmp_path, monkeypatch)
    monkeypatch.setattr(shoot_route, "read_project_state",
                        lambda _s: {"brief_gate_error": "", "h3_gate_error": "H3 lisansi kabul edilmedi"})
    body = shoot_route.ShootRequest()
    argv = shoot_route._build_shoot_argv(slug, body)
    token = guards.dry_run_store.issue(["cekim", *argv])
    with pytest.raises(HTTPException) as e:
        asyncio.run(shoot_route.shoot_start(slug, shoot_route.ShootRequest(confirm_token=token)))
    assert e.value.status_code == 403 and "H3" in e.value.detail


def test_belirtec_verify_harcamaz_consume_harcar():
    t = guards.dry_run_store.issue(["x", "1"])
    guards.dry_run_store.verify(t, ["x", "1"])
    guards.dry_run_store.verify(t, ["x", "1"])
    guards.dry_run_store.consume(t)
    with pytest.raises(HTTPException) as e:
        guards.dry_run_store.verify(t, ["x", "1"])
    assert e.value.status_code == 428


# ---------------------------------------------------------------- P1-11 SSE: bitis olayi kuyruk doluyken dusmez
def test_kuyruk_doluyken_bitis_olayi_dusmez():
    job = JobRecord(job_id="j1", subcommand="kurgu", command_label="t", argv=[], is_gpu=False, slug=None)
    q: asyncio.Queue = asyncio.Queue(maxsize=2)
    job.subscribers.add(q)
    for i in range(5):
        job.emit({"type": "log", "line": f"satir {i}"})
    job.emit({"type": "done", "status": "done", "exit_code": 0, "line": "[bitti]"})
    olaylar = [q.get_nowait() for _ in range(q.qsize())]
    assert olaylar[-1]["type"] == "done"


# ---------------------------------------------------------------- P1-12 master etiketi uzun kenara gore
@pytest.mark.parametrize("boyut,etiket", [("3840x2160", "4k"), ("3840x1608", "4k"), ("2160x3840", "4k"),
                                          ("2560x1440", "1440p"), ("2560x1072", "1440p"), ("1920x1080", "1080p"),
                                          ("1080x1920", "1080p")])
def test_master_etiketi_uzun_kenara_gore(boyut, etiket):
    assert master_route._master_etiket(boyut) == etiket


# ---------------------------------------------------------------- P1-13 Range son-bayt istegi
def test_range_son_bayt_istegi_son_n_bayti_doner(tmp_path, monkeypatch):
    slug = _film(tmp_path, monkeypatch, "aralik-film")
    veri = bytes(range(256)) * 8  # 2048 bayt
    (tmp_path / slug / "05_kurgu").mkdir()
    (tmp_path / slug / "05_kurgu" / "v.mp4").write_bytes(veri)
    r = client.get(f"/api/media/{slug}/05_kurgu/v.mp4", headers={"Range": "bytes=-500"})
    assert r.status_code == 206, r.text
    assert r.content == veri[-500:]
    assert r.headers["content-range"] == f"bytes {len(veri) - 500}-{len(veri) - 1}/{len(veri)}"


# ---------------------------------------------------------------- GAP 9: Look DNA kilidi gerekceyle acilir
def test_look_dna_kilidi_gerekceyle_acilir_gecmis_tutulur(tmp_path, monkeypatch):
    slug = _film(tmp_path, monkeypatch, "dna-film")
    (tmp_path / slug / "01_bible").mkdir()
    assert client.post(f"/api/projects/{slug}/look-dna/lock", json={"not_": "ton tamam"}).json()["kilitli"] is True
    bos = client.post(f"/api/projects/{slug}/look-dna/unlock", json={"neden": "  "})
    assert bos.status_code == 422
    r = client.post(f"/api/projects/{slug}/look-dna/unlock", json={"neden": "renk sicakligini degistirecegim"})
    assert r.status_code == 200 and r.json()["kilitli"] is False
    gecmis = r.json()["dna"]["kilit_gecmisi"]
    assert gecmis[-1]["kilit_notu"] == "ton tamam" and gecmis[-1]["acma_nedeni"] == "renk sicakligini degistirecegim"


# ---------------------------------------------------------------- GAP 9: K2 kesim ozeti
def test_kesim_ozeti_sure_ve_son_cikti(tmp_path):
    import _uretim_durum
    film = tmp_path / "k"
    (film / "05_kurgu" / "rough").mkdir(parents=True)
    (film / "05_kurgu" / "edit.json").write_text(json.dumps({"fps": 24, "klipler": [
        {"shot": "a", "giris": 0, "cikis": 48}, {"shot": "b", "giris": 24, "cikis": 96}]}), encoding="utf-8")
    (film / "05_kurgu" / "rough" / "kaba_v1.mp4").write_bytes(b"x")
    assert _uretim_durum._kesim_ozeti(film) == {"sure_sn": 5.0, "cikti": "kaba_v1.mp4"}
    (film / "05_kurgu" / "edit.json").write_text(json.dumps({"klipler": [{"shot": "a"}]}), encoding="utf-8")
    assert _uretim_durum._kesim_ozeti(film)["sure_sn"] is None

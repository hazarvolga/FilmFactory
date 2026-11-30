"""Pilot Durak 2: engine=blender filmi hafif RAM kuralina tabidir ve `blender_onay` yalniz acikca verilince argv'ye gecer."""
import json
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.routes import oto as oto_route
from gui.backend.tests.film_root import NEW_FILM, ROOT

client = TestClient(app)


def _baslat(monkeypatch, govde):
    sl_path = ROOT / NEW_FILM / "03_previz" / "shotlist.json"
    orig = sl_path.read_text(encoding="utf-8")
    sl = json.loads(orig)
    sl["shots"] = [{"id": "sc01_sh01", "engine": "blender", "duration_s": 5}]
    sl_path.write_text(json.dumps(sl), encoding="utf-8")
    gorulen, argvler = [], []
    monkeypatch.setattr(oto_route, "unload_mlx_and_wait", lambda: {"unloaded": [], "count": 0})
    monkeypatch.setattr(oto_route, "collect_telemetry", AsyncMock(return_value={"ram": {"available_gb": 22.7, "mlx_serve_rss_gb": 0.5}}))
    gercek = oto_route.check_ram_preflight

    def casus(tel, **kw):
        gorulen.append(kw.get("h3", True))
        return gercek(tel, **kw)

    monkeypatch.setattr(oto_route, "check_ram_preflight", casus)

    async def sahte_baslat(_cmd, argv, **kw):
        argvler.append(list(argv))
        if kw.get("pre_start"):
            await kw["pre_start"]()
        return type("J", (), {"job_id": "j1"})()

    monkeypatch.setattr(oto_route.runner, "start_job", sahte_baslat)
    try:
        return client.post(f"/api/projects/{NEW_FILM}/oto/start", json=govde), gorulen, argvler
    finally:
        sl_path.write_text(orig, encoding="utf-8")


def test_blender_filmi_hafif_kurala_tabi_ve_onay_yoksa_bayrak_gecmez(monkeypatch):
    r, gorulen, argvler = _baslat(monkeypatch, {"durak": 2, "dry_run": False})
    assert r.status_code == 200 and gorulen == [False]
    assert "--blender-onay" not in argvler[0]


def test_blender_onay_acikca_verilince_argv_e_gecer(monkeypatch):
    r, _, argvler = _baslat(monkeypatch, {"durak": 2, "dry_run": False, "blender_onay": True})
    assert r.status_code == 200 and "--blender-onay" in argvler[0]


def test_blender_onay_durak1de_gecmez(monkeypatch):
    _, _, argvler = _baslat(monkeypatch, {"durak": 1, "dry_run": False, "blender_onay": True})
    assert "--blender-onay" not in " ".join(argvler[0] if argvler else [])


# ---- Pilot "Otomatik ilerle": onay tuzagi ve rehber karari ----
def _adim_argvleri(monkeypatch, govde):
    argvler = []

    async def sahte(_cmd, argv, **_kw):
        argvler.append(list(argv))
        return type("J", (), {"job_id": "j1"})()

    monkeypatch.setattr(oto_route.runner, "start_job", sahte)
    monkeypatch.setattr(oto_route, "brief_autofill", lambda _s: [])
    r = client.post(f"/api/projects/{NEW_FILM}/oto/step", json=govde)
    return r, argvler


def test_oto_step_varsayilan_onay_vermez(monkeypatch):
    r, argvler = _adim_argvleri(monkeypatch, {})
    assert r.status_code == 200
    assert "--onayla" not in argvler[0] and "--otomatik-onay" not in argvler[0]


def test_oto_step_onayla_tek_basina_otomatik_onay_izni_degildir(monkeypatch):
    _, argvler = _adim_argvleri(monkeypatch, {"onayla": True})
    assert "--onayla" in argvler[0] and "--otomatik-onay" not in argvler[0]


def test_oto_step_otomatik_onay_yalniz_acik_izinle_gecer(monkeypatch):
    _, argvler = _adim_argvleri(monkeypatch, {"onayla": True, "otomatik_onay": True})
    assert "--otomatik-onay" in argvler[0]


def test_oto_durum_rehberin_yonetmen_kararini_bildirir(monkeypatch):
    akis = {"simdi": "gorsel_kurallar", "adimlar": [{"id": "gorsel_kurallar", "ad": "Ton ve stil", "ozet": "onay bekliyor",
            "onay": True, "onay_eylem": "Ton ve stili onayla", "hedef": {"sekme": "mimari", "alt": "rules"}}]}
    monkeypatch.setattr(oto_route._akis, "hesapla", lambda _f: akis)
    obj = client.get(f"/api/projects/{NEW_FILM}/oto").json()
    assert obj["rehber_karar"]["adim"] == "gorsel_kurallar" and obj["rehber_karar"]["hedef"]["sekme"] == "mimari"


def test_oto_durum_rehber_karar_gerektirmiyorsa_alan_yoktur(monkeypatch):
    akis = {"simdi": "sahneler", "adimlar": [{"id": "sahneler", "ad": "Sahneler", "ozet": "", "onay": False, "onay_eylem": "", "hedef": {}}]}
    monkeypatch.setattr(oto_route._akis, "hesapla", lambda _f: akis)
    assert "rehber_karar" not in client.get(f"/api/projects/{NEW_FILM}/oto").json()

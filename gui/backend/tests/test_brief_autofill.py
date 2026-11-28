"""Pilot Durak 1 baslarken bos brief, filmin anlatimindan otomatik doldurulur (yalniz bos alanlar; bolge ve H3 lisansi yonetmenin).
Dil modeli taklit edilir. 28.11.2026 uctan uca test: anlatim yazilip pilota basilinca 'brief zorunlu alanlari eksik' hatasi."""
import json
from pathlib import Path
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from gui.backend import brief_autofill
from gui.backend.app import app
from gui.backend.routes import oto as oto_route
from gui.backend.runner import JobRecord
from gui.backend.tests.film_root import ROOT

client = TestClient(app)
SABLON = (Path(__file__).resolve().parents[3] / "skills" / "sinema-studyo" / "templates" / "brief.md").read_text(encoding="utf-8")
TASLAK = {"amac": "Doga icinde bir kovalamaca gostermek", "izleyici": "", "sure": "30 sn", "platform": "YouTube 16:9", "ton": "gergin",
          "yasaklar": "", "ses": "", "muzik": "", "teslim": "", "gpu": "1 saat"}


def _film(slug, brief=SABLON, anlatim="Yavru kedi fareyi kovalar."):
    film = ROOT / slug
    (film / "00_brief").mkdir(parents=True, exist_ok=True)
    (film / "03_previz").mkdir(parents=True, exist_ok=True)
    (film / "00_brief" / "brief.md").write_text(brief, encoding="utf-8")
    if anlatim is not None:
        (film / "00_brief" / "anlatim.md").write_text(anlatim, encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"film": slug, "territory": [], "h3_lisans_kabul": False, "shots": []}), encoding="utf-8")
    return film


def test_doldur_yalniz_bos_satirlari_doldurur_bolgeye_dokunmaz():
    md, doldurulan = brief_autofill.doldur(SABLON, TASLAK)
    assert set(doldurulan) == {"amac", "sure", "platform", "ton", "gpu"}
    assert "- Amaç (bu film ne işe yarayacak): Doga icinde bir kovalamaca gostermek" in md and "YouTube 16:9" in md
    assert "Gösterim bölgesi" in md and "(aynısını" in md                       # bolge satiri bos sablon haliyle kaldi
    dolu = SABLON.replace("- Amaç (bu film ne işe yarayacak):", "- Amaç (bu film ne işe yarayacak): benim amacim")
    md2, d2 = brief_autofill.doldur(dolu, TASLAK)
    assert "benim amacim" in md2 and "amac" not in d2 and "Doga icinde" not in md2


def test_autofill_yeterli_brief_ya_da_anlatim_yoksa_modele_gitmez(monkeypatch):
    cagri = []
    monkeypatch.setattr(brief_autofill, "draft_brief", lambda c: cagri.append(c) or TASLAK)
    _film("af-dolu", brief="# Brief\n- Amaç: a\n- Süre hedefi: 10 sn\n- Platform: YouTube 16:9\n- Ton: x\n- GPU bütçesi: 1 saat\n")
    assert brief_autofill.autofill("af-dolu") == []
    _film("af-anlatimsiz", anlatim=None)
    assert brief_autofill.autofill("af-anlatimsiz") == [] and cagri == []


def test_autofill_briefi_yazar_bolge_ve_lisans_degismez(monkeypatch):
    monkeypatch.setattr(brief_autofill, "draft_brief", lambda c: TASLAK)
    film = _film("af-bos")
    doldurulan = brief_autofill.autofill("af-bos")
    assert set(doldurulan) == {"amac", "sure", "platform", "ton", "gpu"}
    assert "Doga icinde" in (film / "00_brief" / "brief.md").read_text(encoding="utf-8")
    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    assert sl["territory"] == [] and sl["h3_lisans_kabul"] is False


def test_oto_start_durak1_briefi_doldurur_ve_yanita_yazar(monkeypatch):
    monkeypatch.setattr(brief_autofill, "draft_brief", lambda c: TASLAK)
    monkeypatch.setattr(oto_route, "unload_model", lambda: None)
    film = _film("af-rota")
    fake = JobRecord(job_id="o1", subcommand="oto", command_label="oto", argv=["oto"], is_gpu=False, slug="af-rota")
    monkeypatch.setattr(oto_route.runner, "start_job", AsyncMock(return_value=fake))
    r = client.post("/api/projects/af-rota/oto/start", json={"durak": 1})
    assert r.status_code == 200 and r.json()["job_id"] == "o1" and set(r.json()["brief_doldurulan"]) == {"amac", "sure", "platform", "ton", "gpu"}
    assert "Doga icinde" in (film / "00_brief" / "brief.md").read_text(encoding="utf-8")


def test_oto_start_dil_modeli_kapaliysa_eski_yola_duser(monkeypatch):
    from fastapi import HTTPException

    def kapali(_c):
        raise HTTPException(status_code=503, detail="model yok")
    monkeypatch.setattr(brief_autofill, "draft_brief", kapali)
    _film("af-kapali")
    fake = JobRecord(job_id="o2", subcommand="oto", command_label="oto", argv=["oto"], is_gpu=False, slug="af-kapali")
    monkeypatch.setattr(oto_route.runner, "start_job", AsyncMock(return_value=fake))
    r = client.post("/api/projects/af-kapali/oto/start", json={"durak": 1})
    assert r.status_code == 200 and r.json()["brief_doldurulan"] == []                     # pilot eski mesajla durur, istek bozulmaz


def test_oto_durumu_brief_dolunca_eski_brief_hatasini_temizler(monkeypatch):
    _film("af-eski-hata", brief="# Brief\n- Amaç: a\n- Süre hedefi: 10 sn\n- Platform: YouTube 16:9\n- Ton: x\n- GPU bütçesi: 1 saat\n")
    durum = {"durum": "hata", "son_hata": "brief: brief zorunlu alanlari eksik (amac, sure, platform, bolge, GPU butcesi); once Brief'i doldurun.", "adimlar": []}
    monkeypatch.setattr(oto_route.runner, "run_capture", AsyncMock(return_value=(0, json.dumps(durum), "")))
    j = client.get("/api/projects/af-eski-hata/oto").json()
    assert j["son_hata"] is None and j["durum"] == "hazir"

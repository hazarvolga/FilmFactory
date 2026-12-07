"""PAKET SK-10 arka uc sozlesmesi TDD testleri.

Kapsam:
- GUI taslak ucu (`POST /api/projects/{slug}/continuity/draft`): V04 bos kadro uyarisi, ornek sizintisi temizligi ve yeni_oneriler.
- Tekil kart onerisi (`POST /api/projects/{slug}/continuity/suggest`): mevcut sozlesme uyumlulugu.
- `POST /api/projects/{slug}/story/senaryo`: `sureklilik_oner=True` sonrasi bos kadro kapisi (409).
- `GET /api/projects/{slug}/kayitsiz-oneriler`: unvanli karakter adlari (`Diyavol Paşa`, `Deli Marangoz`, `Kırbaç Süleyman Reis`, `Kaptan Ali`), tekillestirme, kayitli/reddedilmis suzme.

Tum testler izole gecici proje kokunde ve sahte LLM ile calisir; canli Filmler/ veya MLX-Serve cagrisi yoktur.
"""
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from gui.backend import guards
from gui.backend.app import app
from gui.backend.routes import projects as projects_route
from gui.backend.routes import story as story_route
from gui.backend.tests.film_root import ROOT, SCRIPTS

SCRIPTS_DIR = Path(__file__).resolve().parents[3] / "skills" / "sinema-studyo" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _kart_oner
import _yorumcu

client = TestClient(app)

V04_BRIEF = (
    "# Brief: SK10 Backend Test\n"
    "- Tür: Fragman\n"
    "- Amaç: 1670 Osmanlı İstanbul denizcilik gerilim filmi fragmanı\n"
    "- Süre hedefi: 1 dk\n"
    "- Platform ve en-boy oranı: Sinema 21:9\n"
    "- Gösterim bölgesi (ülkeler, ISO kodu): TR\n"
    "- Yasaklar:\n"
    "- GPU bütçesi: 4 saat\n"
)

V04_ANLATIM = (
    "1. sc01_sh01 · Plan 1 · Galata: Kaptan Kamarası önünde Deli Marangoz'un gece yürüyüşü.\n"
    "2. sc01_sh02 · Kırbaç Süleyman Reis güverteye çıkar; Süleyman Reis haritayı inceler.\n"
    "3. sc02_sh01 · Diyavol Paşa ve Kaptan Ali kamara masasında konuşur.\n"
)

V04_HAM = {
    "characters": [],
    "locations": [{"id": "galata_sokak", "tarif": "wet 17th-century Ottoman cobblestone street in Galata", "tr": "Galata sokağı"}],
    "objects": [],
    "time_of_day": [{"id": "dolunay_gece", "tarif": "silver full moonlight over cold night sea mist", "tr": "Dolunay gecesi"}],
    "donem": "1670 Ottoman Istanbul, period-accurate costumes, architecture and objects, no modern elements",
    "capture_lock": "sea-level handheld swell, no whip pan",
    "grade_lock": "neutral natural color, soft contrast, no stylized color grade",
    "kacinilacaklar": "insan, hizli cevirme, muzik",
    "kacinilacaklar_en": "no people, no humans, no crew, no whip pan",
    "gorsel_kurallar": {"bakis_yonu": "direct eye contact", "anatomi": "", "fizik": ""},
    "kurallar_tr": {
        "capture_lock": "sea-level handheld swell, no whip pan",
        "grade_lock": "",
        "audio_default": "no music",
        "bakis_yonu": "direct eye contact",
        "anatomi": "",
        "fizik": "",
    },
    "plan_baglari": [],
}


@pytest.fixture()
def slug(request):
    ozet = hashlib.sha1(request.node.name.encode("utf-8")).hexdigest()[:8]
    ad = f"sk10-{request.node.name.replace('_', '-')[:18]}-{ozet}"
    subprocess.run([sys.executable, str(SCRIPTS / "film_baslat.py"), ad, "--kok", str(ROOT)], check=True, capture_output=True)
    film = ROOT / ad
    (film / "00_brief" / "brief.md").write_text(V04_BRIEF, encoding="utf-8")
    (film / "00_brief" / "anlatim.md").write_text(V04_ANLATIM, encoding="utf-8")
    (film / "continuity.json").write_text(
        json.dumps({"characters": {}, "locations": {}, "objects": {}, "time_of_day": {}}, ensure_ascii=False),
        encoding="utf-8",
    )
    (film / "03_previz" / "shotlist.json").write_text(
        json.dumps(
            {
                "film": ad,
                "fps": 24,
                "shots": [
                    {"id": "sc01_sh01", "purpose": "Deli Marangoz gece yuruyusu", "location": "", "time": "", "characters": [], "props": []},
                    {"id": "sc01_sh02", "purpose": "Kırbaç Süleyman Reis guverte", "location": "", "time": "", "characters": [], "props": []},
                    {"id": "sc02_sh01", "purpose": "Diyavol Paşa ve Kaptan Ali", "location": "", "time": "", "characters": [], "props": []},
                ],
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return ad


def test_sk10_backend_continuity_draft_bos_kadro_uyarisi_ve_ornek_temizligi(slug, monkeypatch):
    cagrilar = []

    def sahte_sohbet(govde):
        cagrilar.append(govde)
        return {"choices": [{"message": {"content": json.dumps(V04_HAM, ensure_ascii=False)}, "finish_reason": "stop"}]}

    monkeypatch.setattr(_yorumcu, "hikaye_sohbet", sahte_sohbet)
    monkeypatch.setattr(projects_route, "unload_model", lambda: None)
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)
    monkeypatch.setattr(_kart_oner, "yerel_llm", lambda *_a, **_kw: [])

    r = client.post(f"/api/projects/{slug}/continuity/draft")
    assert r.status_code == 200, r.text
    veri = r.json()
    oneri = veri["oneri"]
    uyarilar = veri["uyarilar"]

    assert len(cagrilar) == 2  # Bos kadroda 1 kez yeniden denendi
    assert oneri["kacinilacaklar"] == ""
    assert "no people" not in (oneri.get("kacinilacaklar_en") or "").lower()
    assert (oneri.get("gorsel_kurallar") or {}).get("bakis_yonu", "") != "direct eye contact"
    assert (oneri.get("kurallar_tr") or {}).get("audio_default", "") != "no music"
    assert any("Boş kadro" in u for u in uyarilar)
    assert any("kacinilacaklar_en" in u for u in uyarilar)

    yeni_kar = {y["ad"] for y in (veri.get("yeni_oneriler") or []) if y.get("tur") == "karakter"}
    assert {"Diyavol Paşa", "Deli Marangoz", "Kırbaç Süleyman Reis", "Kaptan Ali"} <= yeni_kar
    assert "Süleyman Reis" not in yeni_kar


def test_sk10_backend_kayitsiz_oneriler_unvanli_adlar_tekil_ve_yoksay_kayit_suzer(slug):
    r = client.get(f"/api/projects/{slug}/kayitsiz-oneriler")
    assert r.status_code == 200, r.text
    oneriler = r.json()["oneriler"]
    kar_adlar = [o["ad"] for o in oneriler if o.get("tur") == "karakter"]

    for beklenen in ("Diyavol Paşa", "Deli Marangoz", "Kırbaç Süleyman Reis", "Kaptan Ali"):
        assert beklenen in kar_adlar, f"{beklenen} yok: {kar_adlar}"
    assert "Süleyman Reis" not in kar_adlar
    assert "Kaptan Kamarası" not in kar_adlar
    assert "Plan 1" not in kar_adlar

    # Kaptan Ali yok sayilir, Diyavol Pasa continuity.json'a kaydedilir -> ikisi de listeden duser
    r_ys = client.post(f"/api/projects/{slug}/kayitsiz-oneriler/yok-say", json={"ad": "Kaptan Ali", "tur": "karakter"})
    assert r_ys.status_code == 200, r_ys.text

    film = ROOT / slug
    cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    cont["characters"]["diyavol_pasa"] = {"description": "pale Ottoman pasha", "tr": "Diyavol Paşa", "tur": "insan"}
    (film / "continuity.json").write_text(json.dumps(cont, ensure_ascii=False), encoding="utf-8")

    r2 = client.get(f"/api/projects/{slug}/kayitsiz-oneriler")
    assert r2.status_code == 200, r2.text
    kalan = {o["ad"] for o in r2.json()["oneriler"] if o.get("tur") == "karakter"}
    assert "Kaptan Ali" not in kalan
    assert "Diyavol Paşa" not in kalan
    assert {"Deli Marangoz", "Kırbaç Süleyman Reis"} <= kalan


def test_sk10_backend_story_senaryo_bos_kadro_engeli(slug, monkeypatch):
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)
    cagrilar: list[list[str]] = []

    async def sahte_hikaye(args: list[str], **_: Any) -> dict[str, Any]:
        cagrilar.append(list(args))
        if args[0] == "durum":
            return {"sinopsis": {"durum": "onayli"}}
        if args[0] == "sureklilik":
            # Sureklilik calisti ama characters hala bos kaldi
            return {"oneri": {"characters": {}}, "uyarilar": ["Boş kadro uyarısı"]}
        return {}

    monkeypatch.setattr(story_route, "_hikaye", sahte_hikaye)
    r = client.post(f"/api/projects/{slug}/story/senaryo", json={"sureklilik_oner": True})
    assert r.status_code == 409, r.text
    assert "kadro" in r.json()["detail"].lower() or "karakter" in r.json()["detail"].lower()
    assert [c[0] for c in cagrilar] == ["durum", "sureklilik"]


def test_sk10_backend_story_senaryo_sinopsis_onaysizsa_sahte_bos_kadro_409_atmaz(slug, monkeypatch):
    """P3-3: _ensure_continuity sinopsis onaysiz diye hic calismadiysa sahte 409 Bos kadro engeli atilmaz."""
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)
    cagrilar: list[list[str]] = []

    async def sahte_hikaye(args: list[str], **_: Any) -> dict[str, Any]:
        cagrilar.append(list(args))
        if args[0] == "durum":
            return {"sinopsis": {"durum": "taslak"}}
        return {}

    async def sahte_state(_slug: str) -> dict[str, Any]:
        return {"ok": True}

    monkeypatch.setattr(story_route, "_hikaye", sahte_hikaye)
    monkeypatch.setattr(story_route, "_state", sahte_state)
    r = client.post(f"/api/projects/{slug}/story/senaryo", json={"sureklilik_oner": True})
    assert r.status_code == 200, r.text
    assert [c[0] for c in cagrilar] == ["durum", "senaryo"]


def test_sk10_backend_continuity_suggest_unvanli_kopyayi_kayitli_sayar(slug, monkeypatch):
    film = ROOT / slug
    cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    cont["characters"]["suleyman_reis"] = {
        "description": "Resolute Ottoman captain wearing dark wool kaftan and woven waist sash",
        "tr": "Süleyman Reis",
        "tur": "insan",
    }
    (film / "continuity.json").write_text(json.dumps(cont, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)

    r = client.post(
        f"/api/projects/{slug}/continuity/suggest",
        json={"group": "characters", "item_id": "kirbac_suleyman_reis", "current_text": "Kırbaç Süleyman Reis"},
    )
    assert r.status_code == 200, r.text
    veri = r.json()
    assert veri["ok"] is True
    assert veri.get("zaten_kayitli") is True
    assert veri.get("kimlik") == "suleyman_reis"


def test_sk10_ek1_backend_story_senaryo_ikinci_istekte_yan_kimlik_varken_yine_409_karakter_eklenince_200(
    slug, monkeypatch
):
    """EK-1 P1: 1. POST yalniz locations yazar (characters={}) -> 409; AYNI 2. POST -> yine 409;
    continuity.json'a karakter eklenince 3. POST -> 200."""
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)
    film = ROOT / slug
    cagrilar: list[list[str]] = []

    async def sahte_hikaye(args: list[str], **_: Any) -> dict[str, Any]:
        cagrilar.append(list(args))
        if args[0] == "durum":
            return {"sinopsis": {"durum": "onayli"}}
        if args[0] == "sureklilik":
            cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
            cont["locations"] = {
                "galata": {"description": "wet 17th-century Ottoman cobblestone street in Galata", "kaynak": "otomatik"}
            }
            cont["characters"] = {}
            (film / "continuity.json").write_text(json.dumps(cont, ensure_ascii=False), encoding="utf-8")
            return {"oneri": {"characters": {}, "locations": {"galata": "wet street"}}, "uyarilar": ["Boş kadro uyarısı"]}
        return {}

    async def sahte_state(_slug: str) -> dict[str, Any]:
        return {"ok": True}

    monkeypatch.setattr(story_route, "_hikaye", sahte_hikaye)
    monkeypatch.setattr(story_route, "_state", sahte_state)

    # 1. istek: sureklilik yalniz galata mekanini yazar, characters={} -> 409
    r1 = client.post(f"/api/projects/{slug}/story/senaryo", json={"sureklilik_oner": True})
    assert r1.status_code == 409, r1.text
    assert "kadro" in r1.json()["detail"].lower() or "karakter" in r1.json()["detail"].lower()
    assert not any(c[0] == "senaryo" for c in cagrilar)
    cont1 = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    assert "galata" in (cont1.get("locations") or {})
    assert cont1.get("characters") == {}

    # 2. AYNI istek: continuity artik bos degil (galata var) ama characters hala {} -> yine 409!
    cagrilar.clear()
    r2 = client.post(f"/api/projects/{slug}/story/senaryo", json={"sureklilik_oner": True})
    assert r2.status_code == 409, r2.text
    assert "kadro" in r2.json()["detail"].lower() or "karakter" in r2.json()["detail"].lower()
    assert not any(c[0] == "senaryo" for c in cagrilar)

    # 2b. sureklilik_oner olmadan gecis=2 istegi de ayni bos kadro kapisinda durur -> 409
    cagrilar.clear()
    r2b = client.post(f"/api/projects/{slug}/story/senaryo", json={"gecis": 2})
    assert r2b.status_code == 409, r2b.text
    assert not any(c[0] == "senaryo" for c in cagrilar)

    # 3. istek: continuity.json'a karakter eklenince artik 200 ve senaryo calisir
    cont1["characters"] = {
        "diyavol_pasa": {"description": "pale Ottoman pasha in dark wool kaftan", "tr": "Diyavol Paşa", "tur": "insan"}
    }
    (film / "continuity.json").write_text(json.dumps(cont1, ensure_ascii=False), encoding="utf-8")
    cagrilar.clear()
    r3 = client.post(f"/api/projects/{slug}/story/senaryo", json={"sureklilik_oner": True})
    assert r3.status_code == 200, r3.text
    assert [c[0] for c in cagrilar] == ["senaryo"]


def test_sk10_ek1_backend_story_senaryo_yan_kimlikli_sinopsis_onaysizsa_sahte_409_atmaz(slug, monkeypatch):
    """EK-1 P1: continuity.json'da yalniz yan kimlik varken sinopsis onaysizsa sahte bos kadro 409 atilmaz."""
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)
    film = ROOT / slug
    cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    cont["locations"] = {"galata": {"description": "wet Galata street", "kaynak": "otomatik"}}
    cont["characters"] = {}
    (film / "continuity.json").write_text(json.dumps(cont, ensure_ascii=False), encoding="utf-8")

    cagrilar: list[list[str]] = []

    async def sahte_hikaye(args: list[str], **_: Any) -> dict[str, Any]:
        cagrilar.append(list(args))
        if args[0] == "durum":
            return {"sinopsis": {"durum": "taslak"}}
        return {}

    async def sahte_state(_slug: str) -> dict[str, Any]:
        return {"ok": True}

    monkeypatch.setattr(story_route, "_hikaye", sahte_hikaye)
    monkeypatch.setattr(story_route, "_state", sahte_state)

    r = client.post(f"/api/projects/{slug}/story/senaryo", json={"sureklilik_oner": True})
    assert r.status_code == 200, r.text
    assert [c[0] for c in cagrilar] == ["durum", "senaryo"]


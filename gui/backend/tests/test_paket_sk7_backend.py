"""PAKET SK-7 arka uc sozlesmesi TDD testleri (`POST /continuity/fix`, `POST /continuity/draft`, `POST /continuity/suggest`).

Tum testler izole gecici proje kokunde ve mock LLM ile calisir; canli Filmler/ veya MLX-Serve cagrisi yoktur.
"""
from __future__ import annotations

import base64
import json
import shutil
import sys
import threading
import time
import urllib.error
from pathlib import Path

from fastapi.testclient import TestClient

from gui.backend import guards
from gui.backend.app import app
from gui.backend.editors import save_continuity
from gui.backend.routes import cast as cast_route
from gui.backend.routes import projects as projects_route
from gui.backend.tests.film_root import LEGACY_FILM, ROOT

SCRIPTS_DIR = Path(__file__).resolve().parents[3] / "skills" / "sinema-studyo" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _ortak
import _plan_bagla as pb
import _yorumcu

client = TestClient(app)
FILM = ROOT / LEGACY_FILM

_TINY_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aRX0AAAAASUVORK5CYII="
)


def _yaz_json(yol: Path, veri: object) -> None:
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(json.dumps(veri, ensure_ascii=False, indent=2), encoding="utf-8")


def _yaz_png(yol: Path) -> None:
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_bytes(_TINY_PNG)


def _yedekle(yollar: list[Path]) -> dict[Path, bytes | None]:
    return {p: (p.read_bytes() if p.exists() else None) for p in yollar}


def _geri_yukle(yedek: dict[Path, bytes | None], onceki_baklar: set[Path]) -> None:
    for p, eski in yedek.items():
        if eski is None:
            p.unlink(missing_ok=True)
        else:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(eski)
    for bak in set(FILM.glob("continuity.json.*.v1.bak")) - onceki_baklar:
        bak.unlink(missing_ok=True)
    aday_dir = FILM / "01_bible" / ".duzeltme_adaylari"
    if aday_dir.exists():
        shutil.rmtree(aday_dir, ignore_errors=True)


def _fixture_kur(cont: dict, shots: list[dict] | None = None, onaylar: dict | None = None) -> None:
    (FILM / "00_brief" / "brief.md").write_text(
        "# Brief: SK-7 Backend Test\n"
        "- Amaç: 1670 Osmanlı İstanbul denizcilik filmi\n"
        "- Süre hedefi: 60 sn\n"
        "- Platform ve en-boy oranı: 21:9\n"
        "- Gösterim bölgesi: TR\n"
        "- GPU bütçesi: 2 saat\n",
        encoding="utf-8",
    )
    (FILM / "00_brief" / "anlatim.md").write_text(
        "1. sc01_sh01 · 1670 Galata ve Haliç Dolunayı: Galata Kulesi ve Osmanlı silüeti.\n"
        "2. sc01_sh02 · Deli Marangoz: Yalınayak, yırtık kara abasıyla Deli Marangoz.\n"
        "3. sc01_sh04 · Süleyman Reis: Kararlı adımlarla güverteye çıkar.\n",
        encoding="utf-8",
    )
    _yaz_json(
        FILM / "02_senaryo" / "senaryo.json",
        {
            "sahneler": [
                {
                    "id": "s01",
                    "no": 1,
                    "baslik": "Galata ve Haliç",
                    "mekan": "galata_streets",
                    "ozet": "Galata Kulesi ve Haliç silüeti.",
                    "karakterler": ["deli_marangoz"],
                    "planlar": ["sc01_sh01"],
                },
                {
                    "id": "s02",
                    "no": 2,
                    "baslik": "Güverte",
                    "mekan": "galleon_deck",
                    "ozet": "Süleyman Reis güverteye çıkar.",
                    "karakterler": ["suleyman_reis"],
                    "planlar": ["sc01_sh04"],
                },
            ]
        },
    )
    _yaz_json(FILM / "continuity.json", cont)
    if shots is not None:
        _yaz_json(FILM / "03_previz" / "shotlist.json", {"shots": shots})
    if onaylar is not None:
        _yaz_json(FILM / "onaylar.json", onaylar)


def test_sk7_post_continuity_fix_onizle_uygula_kilit_bayat_409_ve_noop(monkeypatch):
    cont_yol = FILM / "continuity.json"
    sl_yol = FILM / "03_previz" / "shotlist.json"
    sen_yol = FILM / "02_senaryo" / "senaryo.json"
    brief_yol = FILM / "00_brief" / "brief.md"
    anlatim_yol = FILM / "00_brief" / "anlatim.md"
    onay_yol = FILM / "onaylar.json"
    ref_rel = "01_bible/referans/karakter/suleyman_reis__sayfa__s42.png"
    kf1_rel = "03_previz/keyframes/sc01_sh04__ref__s42.png"
    kf2_rel = "03_previz/keyframes/sc02_sh09__ref__s42.png"
    kf3_rel = "03_previz/keyframes/sc99_sh01__ref__s42.png"
    yollar = [
        cont_yol, sl_yol, sen_yol, brief_yol, anlatim_yol, onay_yol,
        FILM / ref_rel, FILM / kf1_rel, FILM / kf2_rel, FILM / kf3_rel,
    ]
    yedek = _yedekle(yollar)
    onceki_baklar = set(FILM.glob("continuity.json.*.v1.bak"))

    try:
        _yaz_png(FILM / ref_rel)
        for kf in (kf1_rel, kf2_rel, kf3_rel):
            _yaz_png(FILM / kf)
        cont = {
            "donem": "1670 Ottoman Istanbul, period-accurate costumes, architecture and objects",
            "characters": {
                "suleyman_reis": {
                    "description": "Man, sturdy build, wearing heavy dark wool coat, fitted breeches, ornate brass buttons",
                    "tr": "Süleyman Reis",
                    "tur": "insan",
                    "ref": ref_rel,
                    "glb": "01_bible/referans/karakter/_glb/suleyman_reis.glb",
                    "alanlar": {
                        "yas": "man",
                        "yapi": "sturdy build",
                        "kiyafet": "heavy dark wool coat, fitted breeches",
                        "ayirt": "ornate brass buttons",
                    },
                },
                "deli_marangoz": {
                    "description": "Man in his middle years, lean frame, wearing torn black aba, bare feet",
                    "tr": "Deli Marangoz",
                    "tur": "insan",
                },
            },
            "locations": {
                "galata_streets": {
                    "description": "Wet stone streets of Galata, featuring the silhouette of the Galata Tower and the Bosphorus.",
                    "tr": "Galata Kulesi ve Haliç silüetine sahip ıslak Galata taş sokakları.",
                },
                "galleon_deck": {
                    "description": "Tarred oak open ship deck, no people.",
                    "tr": "Kalyon güvertesi",
                },
            },
            "objects": {},
            "time_of_day": {},
        }
        sh1 = {
            "id": "sc01_sh04",
            "location": "galleon_deck",
            "characters": ["suleyman_reis"],
            "props": [],
            "keyframe": kf1_rel,
            "keyframe_kaynak": "yonetmen",
            "keyframe_kilitli": True,
        }
        sh1["keyframe_girdi_imzasi"] = pb.keyframe_girdi_imzasi(sh1, cont)
        # Yalniz end_characters icinde suleyman_reis (ve imzasiz eski kare!)
        sh2 = {
            "id": "sc02_sh09",
            "location": "galleon_deck",
            "characters": ["deli_marangoz"],
            "start_characters": ["deli_marangoz"],
            "end_characters": ["suleyman_reis"],
            "props": [],
            "keyframe": kf2_rel,
        }
        # Ilgisiz plan
        sh3 = {
            "id": "sc99_sh01",
            "location": "galata_streets",
            "characters": ["deli_marangoz"],
            "props": [],
            "keyframe": kf3_rel,
        }
        sh3["keyframe_girdi_imzasi"] = pb.keyframe_girdi_imzasi(sh3, cont)

        _fixture_kur(
            cont,
            shots=[sh1, sh2, sh3],
            onaylar={
                "hat_surumu": "2.6",
                "onaylar": {
                    "keyframe": {"sc01_sh04": {"ozet": "k1", "kaynak": "yonetmen", "bakis": "ok", "anatomi": "ok", "fizik": "ok"}}
                },
                "atlamalar": [],
            },
        )

        # LLM offline -> deterministik Osmanli duzeltme yolu calisir, canli MLX yok ve unload_model atilmaz (P3)
        bosalt_cagri: list[int] = []
        monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)
        monkeypatch.setattr(projects_route, "unload_model", lambda: bosalt_cagri.append(1))
        monkeypatch.setattr(_yorumcu, "hikaye_sohbet", lambda _g: (_ for _ in ()).throw(urllib.error.URLError("offline")))

        cont_once = cont_yol.read_bytes()
        sl_once = sl_yol.read_bytes()

        # 1) Onizleme (varsayilan onizle=True) -> salt okunur, onceki_imza + kilit + 2 etkilenen kare
        r_pre = client.post(
            f"/api/projects/{LEGACY_FILM}/continuity/fix",
            json={"kimlik": "suleyman_reis", "grup": "characters"},
        )
        assert r_pre.status_code == 200, r_pre.text
        d_pre = r_pre.json()
        assert d_pre["kimlik"] == "suleyman_reis"
        assert d_pre["grup"] == "characters"
        assert d_pre["onizleme"] is True
        assert d_pre["yazildi"] is False
        assert d_pre["degisti"] is True
        assert d_pre["yedek"] == ""
        assert d_pre["kilitli"] is True
        assert d_pre["etkilenen_kare_sayisi"] == 2
        assert set(d_pre["etkilenen_kareler"]) == {"sc01_sh04", "sc02_sh09"}
        assert "Uygularsan kilit ve 2 kare bayat olur." in d_pre["uyari"]
        assert len(d_pre["onceki_imza"]) == 64
        assert "wool coat" not in d_pre["yeni"]["description"].lower()
        assert "breeches" not in d_pre["yeni"]["description"].lower()
        assert cont_yol.read_bytes() == cont_once
        assert sl_yol.read_bytes() == sl_once

        # 2) Araya elle duzenleme -> eski if_match ile 409 Conflict ve diske dokunmaz
        elle_cont = json.loads(cont_yol.read_text(encoding="utf-8"))
        elle_cont["characters"]["suleyman_reis"]["tr"] = "Süleyman Reis (elle not)"
        _yaz_json(cont_yol, elle_cont)
        elle_bytes = cont_yol.read_bytes()

        r_409 = client.post(
            f"/api/projects/{LEGACY_FILM}/continuity/fix",
            json={
                "kimlik": "suleyman_reis",
                "grup": "characters",
                "onizle": False,
                "aday_token": d_pre["aday_token"],
                "if_match": d_pre["onceki_imza"],
            },
        )
        assert r_409.status_code == 409, r_409.text
        assert cont_yol.read_bytes() == elle_bytes
        assert set(FILM.glob("continuity.json.*.v1.bak")) == onceki_baklar

        # 3) Yeniden onizle -> guncel aday_token + imza ile uygula (onizle=False)
        r_pre2 = client.post(
            f"/api/projects/{LEGACY_FILM}/continuity/fix",
            json={"kimlik": "suleyman_reis", "grup": "characters", "onizle": True},
        )
        assert r_pre2.status_code == 200
        d_pre2 = r_pre2.json()
        yeni_imza = d_pre2["onceki_imza"]
        assert yeni_imza != d_pre["onceki_imza"]

        r_app = client.post(
            f"/api/projects/{LEGACY_FILM}/continuity/fix",
            json={
                "kimlik": "suleyman_reis",
                "grup": "characters",
                "onizle": False,
                "aday_token": d_pre2["aday_token"],
                "if_match": yeni_imza,
            },
        )
        assert r_app.status_code == 200, r_app.text
        d_app = r_app.json()
        assert d_app["yazildi"] is True
        assert d_app["onizleme"] is False
        assert d_app["degisti"] is True
        assert d_app["yedek"] and Path(d_app["yedek"]).is_file()
        assert isinstance(d_app.get("donem_uyarilari"), list)
        assert not any(u["kimlik"] == "suleyman_reis" for u in d_app["donem_uyarilari"])

        # Diskte ref/glb/onay korunur, ref_bayat + sc01_sh04/sc02_sh09 bayat, sc99_sh01 dokunulmaz
        cont_son = json.loads(cont_yol.read_text(encoding="utf-8"))
        sr = cont_son["characters"]["suleyman_reis"]
        assert sr["ref"] == ref_rel
        assert sr["glb"] == "01_bible/referans/karakter/_glb/suleyman_reis.glb"
        assert sr["ref_bayat"] is True and sr["ref_bayat_neden"] == "tarif duzeltildi"
        assert sr["kaynak"] == "duzeltme" and sr["tarif_kaynak"] == "duzeltme"
        sl_son = {x["id"]: x for x in json.loads(sl_yol.read_text(encoding="utf-8"))["shots"]}
        assert sl_son["sc01_sh04"]["keyframe_bayat"] is True and sl_son["sc01_sh04"]["keyframe_kaynak"] == "yonetmen"
        assert sl_son["sc02_sh09"]["keyframe_bayat"] is True
        assert not sl_son["sc99_sh01"].get("keyframe_bayat")
        assert json.loads(onay_yol.read_text(encoding="utf-8"))["onaylar"]["keyframe"]["sc01_sh04"]["kaynak"] == "yonetmen"

        # 4) Temiz kartta yeniden onizle + uygula -> NO-OP (yedek ve degisiklik yok)
        bak_sayisi = len(list(FILM.glob("continuity.json.*.v1.bak")))
        r_pre_clean = client.post(
            f"/api/projects/{LEGACY_FILM}/continuity/fix",
            json={"kimlik": "suleyman_reis", "grup": "characters", "onizle": True},
        )
        assert r_pre_clean.status_code == 200
        d_pre_clean = r_pre_clean.json()
        assert d_pre_clean["degisti"] is False
        r_noop = client.post(
            f"/api/projects/{LEGACY_FILM}/continuity/fix",
            json={
                "kimlik": "suleyman_reis",
                "grup": "characters",
                "onizle": False,
                "aday_token": d_pre_clean["aday_token"],
                "if_match": d_pre_clean["onceki_imza"],
            },
        )
        assert r_noop.status_code == 200, r_noop.text
        d_noop = r_noop.json()
        assert d_noop["yazildi"] is False
        assert d_noop["degisti"] is False
        assert d_noop["yedek"] == ""
        assert len(list(FILM.glob("continuity.json.*.v1.bak"))) == bak_sayisi

        # 5) Gecersiz kimlik / bilinmeyen ekstra anahtar -> 422; kayitsiz kimlik -> 404
        assert client.post(
            f"/api/projects/{LEGACY_FILM}/continuity/fix",
            json={"kimlik": "../etc", "onizle": True},
        ).status_code == 422
        assert client.post(
            f"/api/projects/{LEGACY_FILM}/continuity/fix",
            json={"kimlik": "suleyman_reis", "ekstra": 1},
        ).status_code == 422
        assert client.post(
            f"/api/projects/{LEGACY_FILM}/continuity/fix",
            json={"kimlik": "olmayan_kimlik", "onizle": True},
        ).status_code == 404
        assert bosalt_cagri == []
    finally:
        _geri_yukle(yedek, onceki_baklar)


def test_sk7b_continuity_draft_ve_suggest_tr_en_kopya_engeli(monkeypatch):
    cont_yol = FILM / "continuity.json"
    brief_yol = FILM / "00_brief" / "brief.md"
    anlatim_yol = FILM / "00_brief" / "anlatim.md"
    sen_yol = FILM / "02_senaryo" / "senaryo.json"
    yollar = [cont_yol, brief_yol, anlatim_yol, sen_yol]
    yedek = _yedekle(yollar)
    onceki_baklar = set(FILM.glob("continuity.json.*.v1.bak"))

    try:
        cont = {
            "donem": "1670 Ottoman Istanbul, period-accurate costumes, architecture and objects",
            "characters": {},
            "locations": {},
            "objects": {
                "pirinc_boru": {
                    "description": "Hand-held hammered 17th-century valveless conical brass naval horn",
                    "tr": "pirinç boru",
                    "tur": "donem_esya",
                },
                "bronz_toplar": {
                    "description": "Row of heavy cast-bronze 17th-century Ottoman naval cannons",
                    "tr": "bronz toplar",
                    "tur": "silah",
                },
            },
            "time_of_day": {},
        }
        _fixture_kur(cont)
        monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)
        monkeypatch.setattr(projects_route, "unload_model", lambda: None)
        monkeypatch.setattr(projects_route, "enrich_draft", lambda _f, s: s)
        monkeypatch.setattr(cast_route, "unload_model", lambda: None)

        # 1) POST /continuity/draft: model ringing_trumpet ve cannon_barrels onerse bile cikarilir (zaten kayitli)
        sahte_taslak = {
            "oneri": {
                "characters": {},
                "locations": {},
                "objects": {
                    "ringing_trumpet": "brass trumpet sounding over waves",
                    "cannon_barrels": "heavy bronze naval cannon barrels",
                    "brass_hourglass": "antique brass-and-glass hourglass with golden sand",
                },
                "time_of_day": {},
                "tr_etiketler": {
                    "objects": {
                        "ringing_trumpet": "çalan boru",
                        "cannon_barrels": "top namluları",
                        "brass_hourglass": "pirinç kum saati",
                    }
                },
            },
            "uyarilar": [],
            "yeni_oneriler": [
                {"tur": "nesne", "ad": "brass trumpet", "neden": "Metinde gecer"},
                {"tur": "nesne", "ad": "kara sancak", "neden": "Metinde gecer"},
            ],
        }
        monkeypatch.setattr(projects_route, "draft_continuity", lambda *_a, **_kw: sahte_taslak)

        r_draft = client.post(f"/api/projects/{LEGACY_FILM}/continuity/draft")
        assert r_draft.status_code == 200, r_draft.text
        d_draft = r_draft.json()
        assert "ringing_trumpet" not in d_draft["oneri"]["objects"]
        assert "cannon_barrels" not in d_draft["oneri"]["objects"]
        assert "brass_hourglass" in d_draft["oneri"]["objects"]
        zaten = {(z["aday"], z["kimlik"]) for z in d_draft.get("zaten_kayitli") or []}
        assert ("ringing_trumpet", "pirinc_boru") in zaten
        assert ("cannon_barrels", "bronz_toplar") in zaten
        assert all(y["ad"] != "brass trumpet" for y in d_draft.get("yeni_oneriler") or [])

        # 2) POST /continuity/suggest: kayitsiz kopya aday (ringing_trumpet) -> LLM'e gitmeden zaten kayitli doner
        monkeypatch.setattr(
            cast_route, "_llm_cagri", lambda *_a, **_kw: (_ for _ in ()).throw(AssertionError("LLM cagrilmamali"))
        )
        r_sug = client.post(
            f"/api/projects/{LEGACY_FILM}/continuity/suggest",
            json={"group": "objects", "item_id": "ringing_trumpet", "current_text": "brass trumpet"},
        )
        assert r_sug.status_code == 200, r_sug.text
        d_sug = r_sug.json()
        assert d_sug["ok"] is True
        assert d_sug["suggestions"] == []
        assert d_sug["zaten_kayitli"] is True
        assert d_sug["kimlik"] == "pirinc_boru"
    finally:
        _geri_yukle(yedek, onceki_baklar)


def test_sk7_p2_1_continuity_fix_gpu_lease_ve_secici_unload(monkeypatch, tmp_path):
    cont_yol = FILM / "continuity.json"
    sl_yol = FILM / "03_previz" / "shotlist.json"
    sen_yol = FILM / "02_senaryo" / "senaryo.json"
    brief_yol = FILM / "00_brief" / "brief.md"
    anlatim_yol = FILM / "00_brief" / "anlatim.md"
    yollar = [cont_yol, sl_yol, sen_yol, brief_yol, anlatim_yol]
    yedek = _yedekle(yollar)
    onceki_baklar = set(FILM.glob("continuity.json.*.v1.bak"))

    try:
        cont = {
            "donem": "1670 Ottoman Istanbul, period-accurate costumes, architecture and objects",
            "characters": {
                "suleyman_reis": {
                    "description": "Man, sturdy build, wearing heavy dark wool coat, fitted breeches, ornate brass buttons",
                    "tr": "Süleyman Reis",
                    "tur": "insan",
                }
            },
            "locations": {
                "galata_streets": {
                    "description": "Wet stone streets of Galata, featuring the silhouette of the Galata Tower and the Bosphorus.",
                    "tr": "Galata Kulesi ve Haliç silüetine sahip ıslak Galata taş sokakları.",
                }
            },
            "objects": {},
            "time_of_day": {},
        }
        _fixture_kur(cont, shots=[])

        bosalt_cagri: list[int] = []
        monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)
        monkeypatch.setattr(projects_route, "unload_model", lambda: bosalt_cagri.append(1))

        # 1) GPU/H3 kilidi doluyken POST /continuity/fix 409 doner ve fix_continuity/unload_model cagirmaz
        coord = projects_route.gpu_coordinator
        onceki_durum = (coord._held, coord.active_job_id, coord.active_job_label, coord.active_kind)
        coord._held = True
        coord.active_job_id = "gpu-test-lock"
        coord.active_job_label = "H3 cekim testi"
        coord.active_kind = "gpu"
        try:
            r_busy = client.post(
                f"/api/projects/{LEGACY_FILM}/continuity/fix",
                json={"kimlik": "galata_streets", "grup": "locations", "onizle": True},
            )
            assert r_busy.status_code == 409, r_busy.text
            assert bosalt_cagri == []
        finally:
            coord._held, coord.active_job_id, coord.active_job_label, coord.active_kind = onceki_durum

        # 2) Deterministik mekan duzeltmesi -> lease alir, 200 doner, unload_model cagirmaz
        r_loc = client.post(
            f"/api/projects/{LEGACY_FILM}/continuity/fix",
            json={"kimlik": "galata_streets", "grup": "locations", "onizle": True},
        )
        assert r_loc.status_code == 200, r_loc.text
        assert bosalt_cagri == []

        # 3) LLM cevrimdisi (URLError) -> deterministik yedek, unload_model cagirmaz
        monkeypatch.setattr(_yorumcu, "hikaye_sohbet", lambda _g: (_ for _ in ()).throw(urllib.error.URLError("offline")))
        r_off = client.post(
            f"/api/projects/{LEGACY_FILM}/continuity/fix",
            json={"kimlik": "suleyman_reis", "grup": "characters", "onizle": True},
        )
        assert r_off.status_code == 200, r_off.text
        assert bosalt_cagri == []

        # 4) Yerel MLX gercekten yanit verdiginde -> unload_model tam 1 kez cagrilir
        osmanli_yanit = {
            "choices": [{
                "message": {
                    "content": json.dumps({
                        "description": "Adult man, sturdy build, wearing dark wool Ottoman kaftan over coarse linen entari, wide crimson sash, loose dark salvar",
                        "tr": "Süleyman Reis",
                        "alanlar": {
                            "yas": "adult man",
                            "yapi": "sturdy build",
                            "kiyafet": "dark wool Ottoman kaftan over coarse linen entari, wide crimson sash, loose dark salvar",
                            "ayakkabi": "worn curved-toe leather boots",
                            "ayirt": "braided cord fastenings",
                        },
                    })
                }
            }]
        }
        monkeypatch.delenv("SINEMA_CONFIG", raising=False)
        monkeypatch.setattr(_yorumcu, "hikaye_uc", lambda: None)
        monkeypatch.setattr(_yorumcu, "hikaye_sohbet", lambda _g: osmanli_yanit)
        r_mlx = client.post(
            f"/api/projects/{LEGACY_FILM}/continuity/fix",
            json={"kimlik": "suleyman_reis", "grup": "characters", "onizle": True},
        )
        assert r_mlx.status_code == 200, r_mlx.text
        assert bosalt_cagri == [1]

        # 5) BYOK seciliyken -> unload_model tekrar cagrilmaz
        cfg = tmp_path / "byok_cfg.json"
        cfg.write_text(json.dumps({"hikaye_modeli": "openai_uyumlu"}), encoding="utf-8")
        monkeypatch.setenv("SINEMA_CONFIG", str(cfg))
        monkeypatch.setenv("FF_PROMPT_BASE_URL", "https://ornek.invalid/v1")
        monkeypatch.setenv("FF_PROMPT_API_KEY", "sk-test-dummy-key")
        monkeypatch.setenv("FF_PROMPT_MODEL", "bulut/sk7-model")
        monkeypatch.setattr(_yorumcu, "hikaye_uc", lambda: object())
        r_byok = client.post(
            f"/api/projects/{LEGACY_FILM}/continuity/fix",
            json={"kimlik": "suleyman_reis", "grup": "characters", "onizle": True},
        )
        assert r_byok.status_code == 200, r_byok.text
        assert bosalt_cagri == [1]
    finally:
        _geri_yukle(yedek, onceki_baklar)


def test_sk7_p2_2_save_continuity_unlock_ve_fix_ortak_kilit_yarissiz(monkeypatch):
    cont_yol = FILM / "continuity.json"
    sl_yol = FILM / "03_previz" / "shotlist.json"
    sen_yol = FILM / "02_senaryo" / "senaryo.json"
    brief_yol = FILM / "00_brief" / "brief.md"
    anlatim_yol = FILM / "00_brief" / "anlatim.md"
    yollar = [cont_yol, sl_yol, sen_yol, brief_yol, anlatim_yol]
    yedek = _yedekle(yollar)
    onceki_baklar = set(FILM.glob("continuity.json.*.v1.bak"))

    try:
        cont = {
            "donem": "1670 Ottoman Istanbul, period-accurate costumes, architecture and objects",
            "characters": {
                "suleyman_reis": {
                    "description": "Man, sturdy build, wearing dark wool Ottoman kaftan",
                    "tr": "Süleyman Reis",
                    "tur": "insan",
                    "ref": "01_bible/referans/karakter/suleyman_reis__kart__s42.png",
                }
            },
            "locations": {
                "galata_streets": {
                    "description": "Wet stone streets of Galata, featuring the silhouette of the Galata Tower and the Bosphorus.",
                    "tr": "Galata Kulesi ve Haliç silüetine sahip ıslak Galata taş sokakları.",
                }
            },
            "objects": {},
            "time_of_day": {},
        }
        _fixture_kur(cont, shots=[])
        monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)
        monkeypatch.setattr(projects_route, "unload_model", lambda: None)

        # 1) Onizle -> eski imza ve aday_token al
        r_pre = client.post(
            f"/api/projects/{LEGACY_FILM}/continuity/fix",
            json={"kimlik": "galata_streets", "grup": "locations", "onizle": True},
        )
        assert r_pre.status_code == 200
        d_pre = r_pre.json()
        eski_imza = d_pre["onceki_imza"]
        eski_token = d_pre["aday_token"]

        # 2) Ortak _ortak.dosya_kilidi(continuity.json) tutulurken kilit sahibi glb/ref_bayat yazar;
        #    ayni anda baslayan save_continuity kilit oncesi bayat okuma yapmaz ve bu sunucu alanlarini kaybetmez!
        kilit_alindi = threading.Event()
        birak = threading.Event()
        olaylar: list[str] = []

        def _kilit_tut():
            with _ortak.dosya_kilidi(cont_yol):
                olaylar.append("tutucu_aldi")
                kilit_alindi.set()
                birak.wait(timeout=2.0)
                disk = json.loads(cont_yol.read_text(encoding="utf-8"))
                disk["characters"]["suleyman_reis"]["glb"] = "01_bible/referans/karakter/_glb/suleyman_reis.glb"
                disk["characters"]["suleyman_reis"]["ref_bayat"] = True
                disk["characters"]["suleyman_reis"]["ref_bayat_neden"] = "tarif duzeltildi"
                _ortak.json_yaz(cont_yol, disk)
                olaylar.append("tutucu_birakti")

        t_tut = threading.Thread(target=_kilit_tut)
        t_tut.start()
        assert kilit_alindi.wait(timeout=2.0)

        def _kaydet():
            yeni_cont = {
                **cont,
                "locations": {
                    "galata_streets": {
                        "description": "Wet stone streets of Galata, featuring the silhouette of the Galata Tower and the Bosphorus.",
                        "tr": "Galata Kulesi ve Haliç (elle kaydedildi).",
                    }
                },
            }
            save_continuity(LEGACY_FILM, yeni_cont)
            olaylar.append("save_bitti")

        t_save = threading.Thread(target=_kaydet)
        t_save.start()
        time.sleep(0.08)
        assert "save_bitti" not in olaylar
        birak.set()
        t_tut.join(timeout=2.0)
        t_save.join(timeout=2.0)
        assert olaylar == ["tutucu_aldi", "tutucu_birakti", "save_bitti"]
        # Lost-update kontrolu: kilit icinde yazilan glb + ref_bayat korunmus olmalidir!
        son_save = json.loads(cont_yol.read_text(encoding="utf-8"))
        assert son_save["characters"]["suleyman_reis"].get("glb") == "01_bible/referans/karakter/_glb/suleyman_reis.glb"
        assert son_save["characters"]["suleyman_reis"].get("ref_bayat") is True
        assert son_save["characters"]["suleyman_reis"].get("ref_bayat_neden") == "tarif duzeltildi"

        # 3) save_continuity ortak kilitle yazdiktan sonra eski token+if_match ile POST /continuity/fix 409 doner (ezmez)
        r_409 = client.post(
            f"/api/projects/{LEGACY_FILM}/continuity/fix",
            json={
                "kimlik": "galata_streets",
                "grup": "locations",
                "onizle": False,
                "aday_token": eski_token,
                "if_match": eski_imza,
            },
        )
        assert r_409.status_code == 409, r_409.text

        # 4) POST /cast/{group}/{ad}/unlock ortak kilit altinda calisir: kilit sahibi baska karti guncelleyince
        #    unlock bayat okuma yapip o guncellemeyi EZMEZ ve deadlock olmadan ref + ref_bayat'i kaldirir
        kilit_alindi2 = threading.Event()
        birak2 = threading.Event()
        olaylar2: list[str] = []

        def _kilit_tut2():
            with _ortak.dosya_kilidi(cont_yol):
                olaylar2.append("tutucu2_aldi")
                kilit_alindi2.set()
                birak2.wait(timeout=2.0)
                disk = json.loads(cont_yol.read_text(encoding="utf-8"))
                disk["locations"]["galata_streets"]["description"] = (
                    "Wet stone streets of Galata overlooking the Golden Horn and Ottoman domes."
                )
                _ortak.json_yaz(cont_yol, disk)
                olaylar2.append("tutucu2_birakti")

        t_tut2 = threading.Thread(target=_kilit_tut2)
        t_tut2.start()
        assert kilit_alindi2.wait(timeout=2.0)

        unlock_sonuc: dict[str, object] = {}

        def _unlock():
            resp = client.post(f"/api/projects/{LEGACY_FILM}/cast/characters/suleyman_reis/unlock")
            unlock_sonuc["status"] = resp.status_code
            unlock_sonuc["body"] = resp.json()
            olaylar2.append("unlock_bitti")

        t_unlock = threading.Thread(target=_unlock)
        t_unlock.start()
        time.sleep(0.08)
        assert "unlock_bitti" not in olaylar2
        birak2.set()
        t_tut2.join(timeout=2.0)
        t_unlock.join(timeout=2.0)
        assert olaylar2 == ["tutucu2_aldi", "tutucu2_birakti", "unlock_bitti"]
        assert unlock_sonuc["status"] == 200 and unlock_sonuc["body"] == {"ref": None}
        son_cont = json.loads(cont_yol.read_text(encoding="utf-8"))
        assert "ref" not in son_cont["characters"]["suleyman_reis"]
        assert "ref_bayat" not in son_cont["characters"]["suleyman_reis"]
        assert "Golden Horn" in son_cont["locations"]["galata_streets"]["description"]
        assert son_cont["locations"]["galata_streets"]["tr"] == "Galata Kulesi ve Haliç (elle kaydedildi)."
    finally:
        _geri_yukle(yedek, onceki_baklar)


def test_sk7_p1_http_tek_llm_crimson_indigo_ve_aday_token_sozlesmesi(monkeypatch):
    cont_yol = FILM / "continuity.json"
    sl_yol = FILM / "03_previz" / "shotlist.json"
    sen_yol = FILM / "02_senaryo" / "senaryo.json"
    brief_yol = FILM / "00_brief" / "brief.md"
    anlatim_yol = FILM / "00_brief" / "anlatim.md"
    yollar = [cont_yol, sl_yol, sen_yol, brief_yol, anlatim_yol]
    yedek = _yedekle(yollar)
    onceki_baklar = set(FILM.glob("continuity.json.*.v1.bak"))

    try:
        cont = {
            "donem": "1670 Ottoman Istanbul, period-accurate costumes, architecture and objects",
            "characters": {
                "suleyman_reis": {
                    "description": "Man, sturdy build, wearing heavy dark wool coat, fitted breeches, ornate brass buttons",
                    "tr": "Süleyman Reis",
                    "tur": "insan",
                }
            },
            "locations": {
                "galata_streets": {
                    "description": "Wet stone streets of Galata, featuring the silhouette of the Galata Tower and the Bosphorus.",
                    "tr": "Galata Kulesi ve Haliç silüetine sahip ıslak Galata taş sokakları.",
                }
            },
            "objects": {},
            "time_of_day": {},
        }
        _fixture_kur(cont, shots=[])
        cont_once = cont_yol.read_bytes()

        llm_cagri: list[dict] = []
        bosalt_cagri: list[int] = []
        monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)
        monkeypatch.setattr(projects_route, "unload_model", lambda: bosalt_cagri.append(1))
        monkeypatch.setattr(_yorumcu, "hikaye_uc", lambda: None)

        def iki_renkli_llm(govde):
            llm_cagri.append(govde)
            renk = "crimson" if len(llm_cagri) == 1 else "indigo"
            return {
                "choices": [
                    {
                        "message": {
                            "content": json.dumps(
                                {
                                    "description": f"Man, sturdy build, wearing dark Ottoman wool kaftan, {renk} woven sash, loose shalwar, leather boots",
                                    "tr": "Süleyman Reis",
                                    "alanlar": {
                                        "yas": "man",
                                        "yapi": "sturdy build",
                                        "kiyafet": f"dark Ottoman wool kaftan, {renk} woven sash, loose shalwar",
                                        "ayakkabi": "leather boots",
                                        "ayirt": "weathered sailor hands",
                                    },
                                }
                            )
                        }
                    }
                ]
            }

        monkeypatch.setattr(_yorumcu, "hikaye_sohbet", iki_renkli_llm)

        # 1) Onizleme: LLM 1 kez cagrilir (crimson), aday_token doner, continuity.json bayt birebir korunur
        r_pre = client.post(
            f"/api/projects/{LEGACY_FILM}/continuity/fix",
            json={"kimlik": "suleyman_reis", "grup": "characters", "onizle": True},
        )
        assert r_pre.status_code == 200, r_pre.text
        d_pre = r_pre.json()
        assert len(llm_cagri) == 1
        assert bosalt_cagri == [1]
        assert "crimson" in d_pre["yeni"]["description"].lower()
        assert isinstance(d_pre.get("aday_token"), str) and len(d_pre["aday_token"]) == 64
        assert cont_yol.read_bytes() == cont_once
        assert set(FILM.glob("continuity.json.*.v1.bak")) == onceki_baklar

        # Ayri bir kimlik de onizlenir (baska kimlik tokeni testi icin)
        r_pre_g = client.post(
            f"/api/projects/{LEGACY_FILM}/continuity/fix",
            json={"kimlik": "galata_streets", "grup": "locations", "onizle": True},
        )
        assert r_pre_g.status_code == 200
        d_pre_g = r_pre_g.json()

        # 2) Tokensiz veya bos tokenli uygulama (if_match verilse bile) -> HTTP 422, yazma/yedek yok, LLM hala 1
        r_notok = client.post(
            f"/api/projects/{LEGACY_FILM}/continuity/fix",
            json={
                "kimlik": "suleyman_reis",
                "grup": "characters",
                "onizle": False,
                "if_match": d_pre["onceki_imza"],
            },
        )
        assert r_notok.status_code == 422, r_notok.text
        r_empty = client.post(
            f"/api/projects/{LEGACY_FILM}/continuity/fix",
            json={
                "kimlik": "suleyman_reis",
                "grup": "characters",
                "onizle": False,
                "aday_token": "",
                "if_match": d_pre["onceki_imza"],
            },
        )
        assert r_empty.status_code == 422, r_empty.text
        assert len(llm_cagri) == 1
        assert cont_yol.read_bytes() == cont_once

        # 3) Baska kimligin tokeni -> HTTP 409, yazma/yedek yok, LLM hala 1
        r_wrong = client.post(
            f"/api/projects/{LEGACY_FILM}/continuity/fix",
            json={
                "kimlik": "suleyman_reis",
                "grup": "characters",
                "onizle": False,
                "aday_token": d_pre_g["aday_token"],
            },
        )
        assert r_wrong.status_code == 409, r_wrong.text
        assert len(llm_cagri) == 1
        assert cont_yol.read_bytes() == cont_once
        assert set(FILM.glob("continuity.json.*.v1.bak")) == onceki_baklar

        # 4) Gecerli aday_token ile uygula -> diske crimson yazilir, ikinci LLM cagrisi YOK (len == 1), aday tuketilir!
        r_apply = client.post(
            f"/api/projects/{LEGACY_FILM}/continuity/fix",
            json={
                "kimlik": "suleyman_reis",
                "grup": "characters",
                "onizle": False,
                "aday_token": d_pre["aday_token"],
                "if_match": d_pre["onceki_imza"],
            },
        )
        assert r_apply.status_code == 200, r_apply.text
        d_apply = r_apply.json()
        assert d_apply["yazildi"] is True
        assert len(llm_cagri) == 1
        assert bosalt_cagri == [1]
        disk_desc = json.loads(cont_yol.read_text(encoding="utf-8"))["characters"]["suleyman_reis"]["description"].lower()
        assert "crimson" in disk_desc and "indigo" not in disk_desc
        assert not (FILM / "01_bible" / ".duzeltme_adaylari" / "characters__suleyman_reis.json").exists()

        # 5) Ayni tokenla ikinci uygulama -> 409, yeni yedek olusmaz, LLM hala 1
        bak_sonra = set(FILM.glob("continuity.json.*.v1.bak"))
        r_replay = client.post(
            f"/api/projects/{LEGACY_FILM}/continuity/fix",
            json={
                "kimlik": "suleyman_reis",
                "grup": "characters",
                "onizle": False,
                "aday_token": d_pre["aday_token"],
            },
        )
        assert r_replay.status_code == 409, r_replay.text
        assert set(FILM.glob("continuity.json.*.v1.bak")) == bak_sonra
        assert len(llm_cagri) == 1

        # 6) Araya elle duzenleme -> galata_streets eski tokeni ile 409, yazma ve yeni yedek yok
        cont_elle = json.loads(cont_yol.read_text(encoding="utf-8"))
        cont_elle["locations"]["galata_streets"]["tr"] = "Elle degistirilmis Galata"
        _yaz_json(cont_yol, cont_elle)
        elle_bytes = cont_yol.read_bytes()
        r_stale = client.post(
            f"/api/projects/{LEGACY_FILM}/continuity/fix",
            json={
                "kimlik": "galata_streets",
                "grup": "locations",
                "onizle": False,
                "aday_token": d_pre_g["aday_token"],
            },
        )
        assert r_stale.status_code == 409, r_stale.text
        assert cont_yol.read_bytes() == elle_bytes
        assert set(FILM.glob("continuity.json.*.v1.bak")) == bak_sonra
    finally:
        _geri_yukle(yedek, onceki_baklar)

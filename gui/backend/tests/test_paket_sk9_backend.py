"""PAKET SK-9 arka uc sozlesmesi TDD testleri (`GET /continuity`, `POST /continuity/fix`).

Tum testler izole gecici proje kokunde ve mock LLM ile calisir; canli Filmler/ veya MLX-Serve cagrisi yoktur.
"""
from __future__ import annotations

import json
import shutil
import sys
import urllib.error
from pathlib import Path

from fastapi.testclient import TestClient

from gui.backend import guards
from gui.backend.app import app
from gui.backend.routes import projects as projects_route
from gui.backend.tests.film_root import LEGACY_FILM, ROOT

SCRIPTS_DIR = Path(__file__).resolve().parents[3] / "skills" / "sinema-studyo" / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _yorumcu

client = TestClient(app)
FILM = ROOT / LEGACY_FILM

MICO_DESC = (
    "Young cabin boy wearing coarse dark linen entari tunic, woven woolen waist sash, "
    "loose dark salvar, weathered bare feet or worn leather yemeni"
)


def _yaz_json(yol: Path, veri: object) -> None:
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(json.dumps(veri, ensure_ascii=False, indent=2), encoding="utf-8")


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


def test_sk9_backend_mico_plan_eylem_reddi_dolgu_temizligi_ve_tr_tutarliligi(monkeypatch):
    cont_yol = FILM / "continuity.json"
    sl_yol = FILM / "03_previz" / "shotlist.json"
    sen_yol = FILM / "02_senaryo" / "senaryo.json"
    brief_yol = FILM / "00_brief" / "brief.md"
    anlatim_yol = FILM / "00_brief" / "anlatim.md"
    yollar = [cont_yol, sl_yol, sen_yol, brief_yol, anlatim_yol]
    yedek = _yedekle(yollar)
    onceki_baklar = set(FILM.glob("continuity.json.*.v1.bak"))

    try:
        brief_yol.parent.mkdir(parents=True, exist_ok=True)
        brief_yol.write_text(
            "# Brief: SK-9 Backend Test\n"
            "- Amaç: 1670 Osmanlı İstanbul denizcilik filmi\n"
            "- Süre hedefi: 60 sn\n"
            "- Platform ve en-boy oranı: 21:9\n"
            "- Gösterim bölgesi: TR\n"
            "- GPU bütçesi: 2 saat\n",
            encoding="utf-8",
        )
        anlatim_yol.write_text(
            "1. sc01_sh02 · Deli Marangoz: Islak Galata sokaklarında yalınayak, yırtık kara abasıyla Deli Marangoz.\n"
            "2. sc02_sh01 · Kaptan Diyavol Paşa: Loş gaz lambası altında solgun kaptan haritada rota çizer.\n"
            "3. sc03_sh06 · Alacakaranlık Sisinde Boru: Genç çocuk pirinç boruyu dudaklarına götürür.\n",
            encoding="utf-8",
        )
        _yaz_json(
            sen_yol,
            {
                "yeni_oneriler": [{"tur": "karakter", "ad": "Miço", "neden": "Pirinç boruyu çalan genç miço."}],
                "sahneler": [
                    {
                        "id": "s02", "no": 2, "baslik": "Deli Marangoz", "mekan": "galata_streets",
                        "ozet": "Yalınayak, yırtık kara abasıyla Deli Marangoz.",
                        "olay": "Yalınayak, yırtık kara abasıyla Deli Marangoz.",
                        "karakterler": ["deli_marangoz"], "planlar": ["sc01_sh02"],
                    },
                    {
                        "id": "s05", "no": 5, "baslik": "Kaptan Diyavol Paşa", "mekan": "captain_cabin",
                        "ozet": "Loş gaz lambası altında solgun kaptan haritada rota çizer.",
                        "olay": "Loş gaz lambası altında solgun kaptan haritada rota çizer.",
                        "karakterler": ["diyavol_pasa"], "planlar": ["sc02_sh01"],
                    },
                    {
                        "id": "s06", "no": 6, "baslik": "Alacakaranlık Borusu", "mekan": "ship_deck",
                        "ozet": "Genç çocuk pirinç boruyu dudaklarına götürür.",
                        "olay": "Genç çocuk pirinç boruyu dudaklarına götürür.",
                        "karakterler": ["mico"], "planlar": ["sc03_sh06"],
                    },
                ],
            },
        )
        _yaz_json(
            cont_yol,
            {
                "donem": "17th Century Ottoman setting, period-accurate costumes, architecture, and objects.",
                "characters": {
                    "deli_marangoz": {
                        "description": "Adult man, wearing torn black wool aba, barefoot",
                        "tr": "Deli Marangoz",
                        "kaynak": "otomatik",
                        "tur": "insan",
                    },
                    "diyavol_pasa": {
                        "description": "Captain's age, slender, worn frame, wearing dark heavy wool coat, fitted breeches, leather boots",
                        "tr": "Solgun kaptan, orta yaşlı, loş kamarasında haritada rota çiziyor.",
                        "kaynak": "otomatik",
                        "tur": "insan",
                        "alanlar": {
                            "yas": "captain's age",
                            "yapi": "slender, worn frame",
                            "kiyafet": "dark heavy wool coat, fitted breeches",
                            "ayakkabi": "worn leather boots",
                            "tasinan": "none",
                        },
                        "alanlar_tr": {
                            "yas": "orta yaşlı kaptanın yaşı",
                            "yapi": "ince yıpranmış yapı",
                            "kiyafet": "koyu ağır yün ceket, vücuda oturan pantolonlar",
                            "ayakkabi": "yıpranmış deri botlar",
                            "tasinan": "(boş)",
                        },
                    },
                    "mico": {
                        "description": MICO_DESC,
                        "tr": "Miço",
                        "kaynak": "senaryo_terfi",
                        "not": "Pirinç boruyu çalan genç miço.",
                        "tur": "insan",
                    },
                },
                "locations": {
                    "captain_cabin": {"description": "Dark oak captain cabin, no people", "tr": "Kaptan kamarası"},
                    "ship_deck": {"description": "Open wooden ship deck, no people", "tr": "Ana güverte"},
                },
                "objects": {},
                "time_of_day": {},
            },
        )
        _yaz_json(
            sl_yol,
            {
                "shots": [
                    {"id": "sc01_sh02", "location": "ship_deck", "characters": ["deli_marangoz"], "props": []},
                    {"id": "sc02_sh01", "location": "captain_cabin", "characters": ["diyavol_pasa"], "props": []},
                    {
                        "id": "sc03_sh06", "location": "ship_deck", "characters": ["mico"], "props": [],
                        "purpose": "Genç çocuk pirinç boruyu dudaklarına götürür.",
                    },
                ]
            },
        )

        monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)
        monkeypatch.setattr(projects_route, "unload_model", lambda: None)
        monkeypatch.setattr(_yorumcu, "hikaye_uc", lambda: None)

        # 1) GET /continuity -> mico icin karakter_sizintisi uyarisi YOK!
        r_cont = client.get(f"/api/projects/{LEGACY_FILM}/continuity")
        assert r_cont.status_code == 200, r_cont.text
        mico_uy = [u for u in (r_cont.json().get("donem_uyarilari") or []) if u.get("kimlik") == "mico"]
        assert mico_uy == [], mico_uy

        # 2) POST /continuity/fix diyavol_pasa (offline) -> kaynaksiz "orta yaşlı" TR ve alanlar_tr'den kalkar, dolgu "" olur
        monkeypatch.setattr(_yorumcu, "hikaye_sohbet", lambda _g: (_ for _ in ()).throw(urllib.error.URLError("offline")))
        r_pasa = client.post(
            f"/api/projects/{LEGACY_FILM}/continuity/fix",
            json={"kimlik": "diyavol_pasa", "grup": "characters", "onizle": True},
        )
        assert r_pasa.status_code == 200, r_pasa.text
        d_pasa = r_pasa.json()
        assert "orta yaşlı" not in d_pasa["yeni"]["tr"].lower(), d_pasa["yeni"]["tr"]
        assert "orta yaşlı" not in d_pasa["yeni"]["alanlar_tr"]["yas"].lower(), d_pasa["yeni"]["alanlar_tr"]
        assert d_pasa["yeni"]["alanlar"]["tasinan"] == ""
        assert d_pasa["yeni"]["alanlar_tr"]["tasinan"] == ""

        # 3) Mico'da anakronizm varken LLM sahtesi plan/eylem + dolgu + kaftan dondurur -> HTTP 200 ile guvenli yedege/temize doner
        cont_m = json.loads(cont_yol.read_text(encoding="utf-8"))
        cont_m["characters"]["mico"]["description"] = (
            "Young cabin boy wearing modern shirt, coarse dark linen entari tunic, "
            "woven woolen waist sash, loose dark salvar, weathered bare feet or worn leather yemeni"
        )
        _yaz_json(cont_yol, cont_m)

        bozuk = {
            "description": "Young boy profile against twilight mist, holding the brass horn to his lips",
            "tr": "Genç çocuk, koyu yün Osmanlı kaftanı ve bol şalvar.",
            "alanlar": {
                "yas": "young boy",
                "yapi": "Not specified",
                "kiyafet": "coarse dark linen entari tunic, woven woolen waist sash, loose dark salvar",
                "ayakkabi": "Not visible",
                "ayirt": "(boş)",
            },
        }
        cagrilar: list[dict] = []
        monkeypatch.setattr(
            _yorumcu,
            "hikaye_sohbet",
            lambda g: (cagrilar.append(g), {"choices": [{"message": {"content": json.dumps(bozuk, ensure_ascii=False)}}]})[1],
        )
        r_mico = client.post(
            f"/api/projects/{LEGACY_FILM}/continuity/fix",
            json={"kimlik": "mico", "grup": "characters", "onizle": True},
        )
        assert r_mico.status_code == 200, r_mico.text
        d_mico = r_mico.json()
        assert len(cagrilar) == 2
        desc_low = d_mico["yeni"]["description"].lower()
        assert "profile" not in desc_low and "twilight mist" not in desc_low and "holding the brass horn" not in desc_low
        assert "cabin boy" in desc_low and "entari" in desc_low and "salvar" in desc_low
        assert "kaftan" not in d_mico["yeni"]["tr"].lower()
    finally:
        _geri_yukle(yedek, onceki_baklar)


def test_sk9_ek_backend_bayat_zincir_meta_links_storyboard_ve_keyframe_engeli(monkeypatch):
    from unittest.mock import AsyncMock

    import _plan_bagla as pb

    from gui.backend.routes import intent as intent_route
    from gui.backend.routes import storyboard as sb_route

    cont_yol = FILM / "continuity.json"
    sl_yol = FILM / "03_previz" / "shotlist.json"
    sen_yol = FILM / "02_senaryo" / "senaryo.json"
    yollar = [cont_yol, sl_yol, sen_yol]
    yedek = _yedekle(yollar)
    onceki_baklar = set(FILM.glob("continuity.json.*.v1.bak"))

    try:
        cont = {
            "donem": "17th Century Ottoman setting",
            "characters": {
                "diyavol_pasa": {
                    "description": "Adult man, dark wool Ottoman kaftan over coarse linen entari",
                    "tr": "Diyavol Paşa",
                    "tur": "insan",
                },
                "mico": {
                    "description": MICO_DESC,
                    "tr": "Miço",
                    "tur": "insan",
                },
            },
            "locations": {
                "captain_cabin": {"description": "Dark oak captain cabin, no people", "tr": "Kaptan kamarası"},
                "ship_deck": {"description": "Open wooden ship deck, no people", "tr": "Ana güverte"},
            },
            "objects": {},
            "time_of_day": {
                "gece": {"description": "Cold moonlight over dark sea", "tr": "Gece"},
            },
        }
        sh1 = {
            "id": "sc01_sh01",
            "engine": "h3",
            "location": "captain_cabin",
            "time": "gece",
            "characters": ["diyavol_pasa"],
            "props": [],
            "action": "Captain examines sea chart",
            "start_state": "Captain at map table",
        }
        sh2 = {
            "id": "sc01_sh02",
            "engine": "h3",
            "location": "ship_deck",
            "time": "gece",
            "characters": ["mico"],
            "props": [],
            "action": "Cabin boy sounds horn",
            "start_state": "Cabin boy at bow",
        }
        imza1 = pb.prompt_zengin_girdi_imzasi(sh1, cont)
        imza2 = pb.prompt_zengin_girdi_imzasi(sh2, cont)
        sh1["prompt_zengin"] = {"metin": "Rich prompt 1", "girdi_imzasi": imza1, "plan_girdi_imzasi": imza1, "bayat": False, "bayat_neden": ""}
        sh2["prompt_zengin"] = {"metin": "Rich prompt 2", "girdi_imzasi": imza2, "plan_girdi_imzasi": imza2, "bayat": False, "bayat_neden": ""}
        _yaz_json(cont_yol, cont)
        _yaz_json(sl_yol, {"shots": [sh1, sh2]})
        _yaz_json(sen_yol, {"sahneler": []})

        # 1) Imza esit + ref_bayat=False: GET /storyboard ikisi de temiz, keyframes/generate dry-run ok=True
        r_sb0 = client.get(f"/api/projects/{LEGACY_FILM}/storyboard")
        assert r_sb0.status_code == 200, r_sb0.text
        sb_by_id = {s["id"]: s for s in r_sb0.json()["shots"]}
        assert sb_by_id["sc01_sh01"]["prompt_bayat"] is False
        assert sb_by_id["sc01_sh01"]["ref_bayat"] is False
        assert sb_by_id["sc01_sh01"]["bayat_refler"] == []

        orig_capture = sb_route.runner.run_capture

        async def _fake_capture(subcmd: str, args: list[str], *a, **kw):
            if subcmd in ("gorsel", "medya"):
                return (0, "dry ok", "")
            return await orig_capture(subcmd, args, *a, **kw)

        mock_capture = AsyncMock(side_effect=_fake_capture)
        mock_start = AsyncMock(return_value=type("J", (), {"job_id": "job-sk9"})())
        monkeypatch.setattr(sb_route.runner, "run_capture", mock_capture)
        monkeypatch.setattr(sb_route.runner, "start_job", mock_start)
        monkeypatch.setattr(intent_route.runner, "run_capture", mock_capture)
        monkeypatch.setattr(intent_route.runner, "start_job", mock_start)

        r_ok = client.post(
            f"/api/projects/{LEGACY_FILM}/keyframes/generate",
            json={"shot_id": "sc01_sh01", "katman": "taslak", "dry_run": True},
        )
        assert r_ok.status_code == 200 and r_ok.json()["ok"] is True and r_ok.json()["confirm_token"]
        taze_token_zorlasiz = r_ok.json()["confirm_token"]

        # 2) PATCH /shots/sc01_sh02/meta ilgisiz/degismeyen guncelleme -> sc01_sh02 bayatlamaz!
        r_meta_noop = client.patch(
            f"/api/projects/{LEGACY_FILM}/shots/sc01_sh02/meta",
            json={"engine": "h3"},
        )
        assert r_meta_noop.status_code == 200, r_meta_noop.text
        sb_noop = {s["id"]: s for s in r_meta_noop.json()["storyboard"]["shots"]}
        assert sb_noop["sc01_sh02"]["prompt_bayat"] is False

        # 2b) PATCH /shots/sc01_sh01/meta bag degistirir -> sc01_sh01 prompt_zengin bayat, sc01_sh02 etkilenmez!
        r_meta = client.patch(
            f"/api/projects/{LEGACY_FILM}/shots/sc01_sh01/meta",
            json={"location": "ship_deck"},
        )
        assert r_meta.status_code == 200, r_meta.text
        sb_meta = {s["id"]: s for s in r_meta.json()["storyboard"]["shots"]}
        assert sb_meta["sc01_sh01"]["prompt_bayat"] is True
        assert sb_meta["sc01_sh01"]["prompt_bayat_neden"]
        assert sb_meta["sc01_sh02"]["prompt_bayat"] is False

        # 3) Bayat prompt ile keyframes/generate: dry_run=True -> ok=False, confirm_token=None, bayat_engeli=True
        mock_capture.reset_mock()
        mock_start.reset_mock()
        r_dry_bayat = client.post(
            f"/api/projects/{LEGACY_FILM}/keyframes/generate",
            json={"shot_id": "sc01_sh01", "katman": "taslak", "dry_run": True},
        )
        assert r_dry_bayat.status_code == 200, r_dry_bayat.text
        d_db = r_dry_bayat.json()
        assert d_db["ok"] is False
        assert d_db["confirm_token"] is None
        assert d_db["bayat_engeli"] is True
        assert d_db["prompt_bayat"] is True
        assert "Prompt bayat: önce zengin promptu yenile" in d_db["stderr"]

        # Gercek uretim (dry_run=False, zorla=False) -> HTTP 409 + net Turkce detail, GPU isi ASLA baslamaz!
        r_409_p = client.post(
            f"/api/projects/{LEGACY_FILM}/keyframes/generate",
            json={"shot_id": "sc01_sh01", "katman": "taslak", "dry_run": False, "confirm_token": taze_token_zorlasiz},
        )
        assert r_409_p.status_code == 409, r_409_p.text
        assert "Prompt bayat: önce zengin promptu yenile" in r_409_p.json()["detail"]
        assert mock_start.await_count == 0

        # Zorlasiz alinan eski token zorla=True ile kullanilamaz (token zorla parametresine bagli)!
        r_token_uyumsuz = client.post(
            f"/api/projects/{LEGACY_FILM}/keyframes/generate",
            json={
                "shot_id": "sc01_sh01",
                "katman": "taslak",
                "dry_run": False,
                "zorla": True,
                "confirm_token": taze_token_zorlasiz,
            },
        )
        assert r_token_uyumsuz.status_code == 428, r_token_uyumsuz.text
        assert mock_start.await_count == 0

        # 4) PUT /shots/links bag degistirir -> sc01_sh02 prompt_zengin bayat!
        r_links = client.put(
            f"/api/projects/{LEGACY_FILM}/shots/links",
            json={"links": [{"shot": "sc01_sh02", "location": "captain_cabin"}]},
        )
        assert r_links.status_code == 200, r_links.text
        sl_after_links = json.loads(sl_yol.read_text(encoding="utf-8"))
        s2_after = next(x for x in sl_after_links["shots"] if x["id"] == "sc01_sh02")
        assert s2_after["prompt_zengin"]["bayat"] is True

        # 5) Prompt tazelenip ref_bayat=True yapilirsa -> keyframes/generate 409 + Karakter sayfasi bayat mesaji!
        imza1_yeni = pb.prompt_zengin_girdi_imzasi(
            next(x for x in sl_after_links["shots"] if x["id"] == "sc01_sh01"), cont
        )
        for x in sl_after_links["shots"]:
            if x["id"] == "sc01_sh01":
                x["prompt_zengin"] = {"metin": "Updated rich 1", "girdi_imzasi": imza1_yeni, "plan_girdi_imzasi": imza1_yeni, "bayat": False, "bayat_neden": ""}
        _yaz_json(sl_yol, sl_after_links)
        cont["characters"]["diyavol_pasa"]["ref_bayat"] = True
        cont["characters"]["diyavol_pasa"]["ref_bayat_neden"] = "tarif duzeltildi"
        _yaz_json(cont_yol, cont)

        r_sb_ref = client.get(f"/api/projects/{LEGACY_FILM}/storyboard")
        s1_sb = next(s for s in r_sb_ref.json()["shots"] if s["id"] == "sc01_sh01")
        assert s1_sb["prompt_bayat"] is False
        assert s1_sb["ref_bayat"] is True
        assert any(b["grup"] == "characters" and b["kimlik"] == "diyavol_pasa" for b in s1_sb["bayat_refler"])

        r_409_r = client.post(
            f"/api/projects/{LEGACY_FILM}/keyframes/generate",
            json={"shot_id": "sc01_sh01", "katman": "taslak", "dry_run": False, "confirm_token": "sahte"},
        )
        assert r_409_r.status_code == 409, r_409_r.text
        assert "Karakter sayfası bayat: önce kadro sayfasını yeniden üret ve kilitle" in r_409_r.json()["detail"]
        assert mock_start.await_count == 0

        # 6) zorla=True: dry-run ok=True + confirm_token + bayat_uyarilar; sonra gecerli token + zorla=True ile uretim baslar!
        r_zorla_dry = client.post(
            f"/api/projects/{LEGACY_FILM}/keyframes/generate",
            json={"shot_id": "sc01_sh01", "katman": "taslak", "dry_run": True, "zorla": True},
        )
        assert r_zorla_dry.status_code == 200, r_zorla_dry.text
        dz = r_zorla_dry.json()
        assert dz["ok"] is True
        assert dz["confirm_token"]
        assert dz.get("bayat_uyarilar"), dz

        r_zorla_run = client.post(
            f"/api/projects/{LEGACY_FILM}/keyframes/generate",
            json={
                "shot_id": "sc01_sh01",
                "katman": "taslak",
                "dry_run": False,
                "zorla": True,
                "confirm_token": dz["confirm_token"],
            },
        )
        assert r_zorla_run.status_code == 200, r_zorla_run.text
        assert r_zorla_run.json()["ok"] is True
        assert mock_start.await_count == 1

        # 7) end-keyframe/generate de bayat referansta dry-run bayat_engeli=True ve gercek 409 verir, zorla=True ile gecer
        r_end_dry_bayat = client.post(
            f"/api/projects/{LEGACY_FILM}/shots/sc01_sh01/end-keyframe/generate",
            json={"aday": 1, "seed": 42, "dry_run": True},
        )
        assert r_end_dry_bayat.status_code == 200, r_end_dry_bayat.text
        ed = r_end_dry_bayat.json()
        assert ed["ok"] is False and ed["confirm_token"] is None and ed["bayat_engeli"] is True
        assert ed["ref_bayat"] is True

        r_end_409 = client.post(
            f"/api/projects/{LEGACY_FILM}/shots/sc01_sh01/end-keyframe/generate",
            json={"aday": 1, "seed": 42, "dry_run": False, "confirm_token": "sahte"},
        )
        assert r_end_409.status_code == 409, r_end_409.text
        assert "Karakter sayfası bayat: önce kadro sayfasını yeniden üret ve kilitle" in r_end_409.json()["detail"]

        r_end_z = client.post(
            f"/api/projects/{LEGACY_FILM}/shots/sc01_sh01/end-keyframe/generate",
            json={"aday": 1, "seed": 42, "dry_run": True, "zorla": True},
        )
        assert r_end_z.status_code == 200 and r_end_z.json()["confirm_token"]
        r_end_run = client.post(
            f"/api/projects/{LEGACY_FILM}/shots/sc01_sh01/end-keyframe/generate",
            json={
                "aday": 1,
                "seed": 42,
                "dry_run": False,
                "zorla": True,
                "confirm_token": r_end_z.json()["confirm_token"],
            },
        )
        assert r_end_run.status_code == 200 and r_end_run.json()["ok"] is True
        assert mock_start.await_count == 2
    finally:
        _geri_yukle(yedek, onceki_baklar)


def test_sk9_fix_p1_cast_lock_ref_bayat_temizler_ve_keyframe_engeli_kalkar(monkeypatch):
    from unittest.mock import AsyncMock

    import _plan_bagla as pb

    from gui.backend.routes import storyboard as sb_route

    cont_yol = FILM / "continuity.json"
    sl_yol = FILM / "03_previz" / "shotlist.json"
    sen_yol = FILM / "02_senaryo" / "senaryo.json"
    ref_dir = FILM / "01_bible" / "referans" / "karakter"
    yeni_ref = ref_dir / "diyavol_pasa__kart__s99.png"
    yedek = _yedekle([cont_yol, sl_yol, sen_yol])
    onceki_baklar = set(FILM.glob("continuity.json.*.v1.bak"))

    try:
        ref_dir.mkdir(parents=True, exist_ok=True)
        yeni_ref.write_bytes(b"\x89PNG\r\n\x1a\n")
        cont = {
            "donem": "17th Century Ottoman setting",
            "characters": {
                "diyavol_pasa": {
                    "description": "Adult man, dark wool Ottoman kaftan over coarse linen entari",
                    "tr": "Diyavol Paşa",
                    "tur": "insan",
                    "ref": "01_bible/referans/karakter/diyavol_pasa__kart__s42.png",
                    "ref_bayat": True,
                    "ref_bayat_neden": "tarif duzeltildi",
                },
            },
            "locations": {
                "captain_cabin": {"description": "Dark oak captain cabin, no people", "tr": "Kaptan kamarası"},
            },
            "objects": {},
            "time_of_day": {
                "gece": {"description": "Cold moonlight over dark sea", "tr": "Gece"},
            },
        }
        sh1 = {
            "id": "sc01_sh01",
            "engine": "h3",
            "location": "captain_cabin",
            "time": "gece",
            "characters": ["diyavol_pasa"],
            "props": [],
            "action": "Captain examines sea chart",
            "start_state": "Captain at map table",
        }
        imza1 = pb.prompt_zengin_girdi_imzasi(sh1, cont)
        sh1["prompt_zengin"] = {
            "metin": "Rich prompt 1",
            "girdi_imzasi": imza1,
            "plan_girdi_imzasi": imza1,
            "bayat": False,
            "bayat_neden": "",
        }
        _yaz_json(cont_yol, cont)
        _yaz_json(sl_yol, {"shots": [sh1]})
        _yaz_json(sen_yol, {"sahneler": []})

        orig_capture = sb_route.runner.run_capture

        async def _fake_capture(subcmd: str, args: list[str], *a, **kw):
            # "gorsel onayla" ve "onay" gercekten calissin; yalniz kare/medya dry-run sahte olsun!
            if subcmd == "medya" or (subcmd == "gorsel" and args and args[0] == "kare"):
                return (0, "dry ok", "")
            return await orig_capture(subcmd, args, *a, **kw)

        mock_capture = AsyncMock(side_effect=_fake_capture)
        mock_start = AsyncMock(return_value=type("J", (), {"job_id": "job-sk9-lock"})())
        monkeypatch.setattr(sb_route.runner, "run_capture", mock_capture)
        monkeypatch.setattr(sb_route.runner, "start_job", mock_start)

        # 1) Kilit yenilenmeden once: GET /storyboard ref_bayat=True, keyframes/generate engellenir
        r_sb_once = client.get(f"/api/projects/{LEGACY_FILM}/storyboard")
        assert r_sb_once.status_code == 200
        s1_once = next(s for s in r_sb_once.json()["shots"] if s["id"] == "sc01_sh01")
        assert s1_once["ref_bayat"] is True

        r_dry_once = client.post(
            f"/api/projects/{LEGACY_FILM}/keyframes/generate",
            json={"shot_id": "sc01_sh01", "katman": "taslak", "dry_run": True},
        )
        assert r_dry_once.status_code == 200 and r_dry_once.json()["bayat_engeli"] is True

        # 2) SPA "Kilitle" yolu: POST /cast/characters/diyavol_pasa/lock -> gorsel.py onayla calisir ve ref_bayat temizlenir!
        r_lock = client.post(
            f"/api/projects/{LEGACY_FILM}/cast/characters/diyavol_pasa/lock",
            json={"dosya": "01_bible/referans/karakter/diyavol_pasa__kart__s99.png"},
        )
        assert r_lock.status_code == 200, r_lock.text
        assert r_lock.json()["ref"] == "01_bible/referans/karakter/diyavol_pasa__kart__s99.png"
        assert r_lock.json().get("ref_bayat") is False

        disk_pasa = json.loads(cont_yol.read_text(encoding="utf-8"))["characters"]["diyavol_pasa"]
        assert "ref_bayat" not in disk_pasa
        assert "ref_bayat_neden" not in disk_pasa

        # 3) Kilit sonrasi: GET /storyboard ref_bayat=False ve keyframes/generate zorla OLMADAN gecer!
        r_sb_sonra = client.get(f"/api/projects/{LEGACY_FILM}/storyboard")
        s1_sonra = next(s for s in r_sb_sonra.json()["shots"] if s["id"] == "sc01_sh01")
        assert s1_sonra["ref_bayat"] is False
        assert s1_sonra["bayat_refler"] == []

        r_dry_sonra = client.post(
            f"/api/projects/{LEGACY_FILM}/keyframes/generate",
            json={"shot_id": "sc01_sh01", "katman": "taslak", "dry_run": True},
        )
        assert r_dry_sonra.status_code == 200, r_dry_sonra.text
        d_s = r_dry_sonra.json()
        assert d_s["ok"] is True and d_s["confirm_token"] and not d_s.get("bayat_engeli")

        r_run_sonra = client.post(
            f"/api/projects/{LEGACY_FILM}/keyframes/generate",
            json={
                "shot_id": "sc01_sh01",
                "katman": "taslak",
                "dry_run": False,
                "confirm_token": d_s["confirm_token"],
            },
        )
        assert r_run_sonra.status_code == 200 and r_run_sonra.json()["ok"] is True
        assert mock_start.await_count == 1
    finally:
        yeni_ref.unlink(missing_ok=True)
        _geri_yukle(yedek, onceki_baklar)


def test_sk9_ek2_backend_continuity_fix_byte_esit_alanlar_tr_ve_serbest_tr_tutarliligi(monkeypatch):
    cont_yol = FILM / "continuity.json"
    brief_yol = FILM / "00_brief" / "brief.md"
    anlatim_yol = FILM / "00_brief" / "anlatim.md"
    sen_yol = FILM / "02_senaryo" / "senaryo.json"
    sl_yol = FILM / "03_previz" / "shotlist.json"
    yollar = [cont_yol, brief_yol, anlatim_yol, sen_yol, sl_yol]
    yedek = _yedekle(yollar)
    onceki_baklar = set(FILM.glob("continuity.json.*.v1.bak"))

    eski_palet_tr = "derin kahveler, soluk siyahlar, okra"
    eski_ten_tr = "rüzgârda yıpranmış ten"

    try:
        brief_yol.parent.mkdir(parents=True, exist_ok=True)
        brief_yol.write_text("# 17. Yüzyıl Osmanlı Kalyonu\n", encoding="utf-8")
        anlatim_yol.write_text(
            "Solgun kaptan Diyavol Paşa haritada rota çizer.\n"
            "Deli Marangoz yalınayak, yırtık kara yün aba giyer.\n",
            encoding="utf-8",
        )
        _yaz_json(sen_yol, {"sahneler": []})
        _yaz_json(sl_yol, {"shots": []})
        _yaz_json(
            cont_yol,
            {
                "donem": "17th Century Ottoman setting, period-accurate costumes, architecture, and objects.",
                "characters": {
                    "diyavol_pasa": {
                        "description": (
                            "Adult man, slight stoop, gaunt features, weathered wind-beaten skin, "
                            "wearing dark heavy wool coat, fitted breeches, worn leather boots, "
                            "deep browns, faded blacks, ochre, captain's ring on left hand"
                        ),
                        "tr": (
                            "Solgun kaptan, orta yaşlı, loş odasında titrek gaz lambası altında "
                            "parşömen haritaya karanlık rotayı çiziyor."
                        ),
                        "tur": "insan",
                        "alanlar": {
                            "yas": "adult man",
                            "yapi": "slight stoop",
                            "ten": "weathered, wind-beaten skin",
                            "kiyafet": "dark heavy wool coat, fitted breeches",
                            "ayakkabi": "worn leather boots",
                            "palet": "deep browns, faded blacks, ochre",
                            "ayirt": "captain's ring on left hand",
                        },
                        "alanlar_tr": {
                            "yas": "yetişkin erkek",
                            "yapi": "hafif kamburluk",
                            "ten": eski_ten_tr,
                            "kiyafet": "ağır koyu yün ceket, vücuda oturan pantolon",
                            "ayakkabi": "eski deri çizmeler",
                            "palet": eski_palet_tr,
                            "ayirt": "sol elde kaptan yüzüğü",
                        },
                    },
                    "deli_marangoz": {
                        "description": (
                            "Adult man, slight stoop, weathered features, wearing torn black wool aba "
                            "over coarse linen entari, bare feet, calloused hands"
                        ),
                        "tr": "Yetişkin adam, kaba keten entari üzerine yırtık kara yün aba giyen usta marangoz.",
                        "tur": "insan",
                        "alanlar": {
                            "yas": "adult man",
                            "yapi": "slight stoop",
                            "kiyafet": "torn black wool aba over coarse linen entari",
                            "ayakkabi": "bare feet",
                        },
                        "alanlar_tr": {
                            "yas": "yetişkin adam",
                            "yapi": "hafif kamburluk",
                            "kiyafet": "kaba keten entari üzerine yırtık kara yün aba",
                            "ayakkabi": "yalınayak",
                        },
                    },
                },
                "locations": {},
                "objects": {},
                "time_of_day": {},
            },
        )

        # 1) diyavol_pasa: LLM EN palet/ten ayni birakip TR'lerini bozsa bile byte-esit korunur,
        #    serbest tr'den "orta yaşlı" ve "çiziyor" kalkar; uygula diske temiz yazar!
        llm_bozan = {
            "description": (
                "Adult man, slight stoop, gaunt features, weathered wind-beaten skin, "
                "wearing dark wool Ottoman kaftan over coarse linen entari, loose dark salvar, "
                "woven waist sash, worn leather boots, deep browns, faded blacks, ochre, captain's ring on left hand"
            ),
            "tr": (
                "Yetişkin erkek, hafif kamburluk, kaba keten entari üzerine koyu yün Osmanlı kaftanı, "
                "bol koyu şalvar, eski deri çizmeler, sol elde kaptan yüzüğü."
            ),
            "alanlar": {
                "yas": "adult man",
                "yapi": "slight stoop",
                "ten": "weathered, wind-beaten skin",
                "kiyafet": "dark wool Ottoman kaftan over coarse linen entari, loose dark salvar, woven waist sash",
                "ayakkabi": "worn leather boots",
                "palet": "deep browns, faded blacks, ochre",
                "ayirt": "captain's ring on left hand",
            },
            "alanlar_tr": {
                "yas": "yetişkin erkek",
                "yapi": "hafif kamburluk",
                "ten": "rüzgârlara dayanmış cilt",
                "kiyafet": "kaba keten entari üzerine koyu yün Osmanlı kaftanı, bol koyu şalvar, dokuma bel kuşağı",
                "ayakkabi": "eski deri çizmeler",
                "palet": "derin kahilidler, solmuş siyahlar, okra",
                "ayirt": "sol elde kaptan yüzüğü",
            },
        }
        monkeypatch.setattr(
            _yorumcu,
            "hikaye_sohbet",
            lambda _g: {"choices": [{"message": {"content": json.dumps(llm_bozan, ensure_ascii=False)}}]},
        )

        r_pasa_pre = client.post(
            f"/api/projects/{LEGACY_FILM}/continuity/fix",
            json={"kimlik": "diyavol_pasa", "grup": "characters", "onizle": True},
        )
        assert r_pasa_pre.status_code == 200, r_pasa_pre.text
        dp = r_pasa_pre.json()
        assert dp["degisti"] is True
        assert dp.get("tr_uyarilari"), dp
        assert dp["yeni"]["alanlar_tr"]["palet"] == eski_palet_tr
        assert dp["yeni"]["alanlar_tr"]["ten"] == eski_ten_tr
        assert "orta yaşlı" not in dp["yeni"]["tr"].lower()
        assert "çiziyor" not in dp["yeni"]["tr"].lower()

        r_pasa_app = client.post(
            f"/api/projects/{LEGACY_FILM}/continuity/fix",
            json={
                "kimlik": "diyavol_pasa",
                "grup": "characters",
                "onizle": False,
                "aday_token": dp["aday_token"],
                "if_match": dp["onceki_imza"],
            },
        )
        assert r_pasa_app.status_code == 200, r_pasa_app.text
        pasa_disk = json.loads(cont_yol.read_text(encoding="utf-8"))["characters"]["diyavol_pasa"]
        assert pasa_disk["alanlar_tr"]["palet"] == eski_palet_tr
        assert pasa_disk["alanlar_tr"]["ten"] == eski_ten_tr
        assert "orta yaşlı" not in pasa_disk["tr"].lower()
        assert "çiziyor" not in pasa_disk["tr"].lower()

        # 2) deli_marangoz (offline): EN bare feet var, serbest tr'de yalinayak eksik -> onizle uyari + yalinayak ekler, uygula yazar!
        monkeypatch.setattr(
            _yorumcu,
            "hikaye_sohbet",
            lambda _g: (_ for _ in ()).throw(urllib.error.URLError("offline")),
        )
        r_mar_pre = client.post(
            f"/api/projects/{LEGACY_FILM}/continuity/fix",
            json={"kimlik": "deli_marangoz", "grup": "characters", "onizle": True},
        )
        assert r_mar_pre.status_code == 200, r_mar_pre.text
        dm = r_mar_pre.json()
        assert dm["degisti"] is True
        assert dm.get("tr_uyarilari"), dm
        assert "yalınayak" in dm["yeni"]["tr"].lower() or "çıplak ayak" in dm["yeni"]["tr"].lower(), dm["yeni"]["tr"]

        r_mar_app = client.post(
            f"/api/projects/{LEGACY_FILM}/continuity/fix",
            json={
                "kimlik": "deli_marangoz",
                "grup": "characters",
                "onizle": False,
                "aday_token": dm["aday_token"],
                "if_match": dm["onceki_imza"],
            },
        )
        assert r_mar_app.status_code == 200, r_mar_app.text
        mar_disk = json.loads(cont_yol.read_text(encoding="utf-8"))["characters"]["deli_marangoz"]
        assert "yalınayak" in mar_disk["tr"].lower() or "çıplak ayak" in mar_disk["tr"].lower(), mar_disk["tr"]
    finally:
        _geri_yukle(yedek, onceki_baklar)


def test_sk9_ek2_fix_backend_get_continuity_ek2_uyarilari_ve_409_mesaj_temizligi(monkeypatch):
    import _sureklilik as su

    cont_yol = FILM / "continuity.json"
    brief_yol = FILM / "00_brief" / "brief.md"
    anlatim_yol = FILM / "00_brief" / "anlatim.md"
    sen_yol = FILM / "02_senaryo" / "senaryo.json"
    sl_yol = FILM / "03_previz" / "shotlist.json"
    yollar = [cont_yol, brief_yol, anlatim_yol, sen_yol, sl_yol]
    yedek = _yedekle(yollar)
    onceki_baklar = set(FILM.glob("continuity.json.*.v1.bak"))

    try:
        brief_yol.parent.mkdir(parents=True, exist_ok=True)
        brief_yol.write_text("# 17. Yüzyıl Osmanlı Kalyonu\n", encoding="utf-8")
        anlatim_yol.write_text(
            "Solgun kaptan Diyavol Paşa haritada rota çizer.\n"
            "Deli Marangoz yalınayak, yırtık kara yün aba giyer.\n",
            encoding="utf-8",
        )
        _yaz_json(sen_yol, {"sahneler": []})
        _yaz_json(sl_yol, {"shots": []})
        cont_veri = {
            "donem": "17th Century Ottoman setting, period-accurate costumes, architecture, and objects.",
            "characters": {
                "diyavol_pasa": {
                    "description": (
                        "Adult man, slight stoop, wearing dark wool Ottoman kaftan over coarse linen entari, "
                        "loose dark salvar, worn leather boots"
                    ),
                    "tr": "Solgun kaptan, orta yaşlı, loş kamarasında parşömen haritaya karanlık rotayı çiziyor.",
                    "tur": "insan",
                    "alanlar": {
                        "yas": "adult man",
                        "yapi": "slight stoop",
                        "kiyafet": "dark wool Ottoman kaftan over coarse linen entari, loose dark salvar",
                        "ayakkabi": "worn leather boots",
                        "palet": "deep browns, faded blacks, ochre",
                    },
                    "alanlar_tr": {
                        "yas": "yetişkin erkek",
                        "yapi": "hafif kamburluk",
                        "kiyafet": "kaba keten entari üzerine koyu yün Osmanlı kaftanı, bol koyu şalvar",
                        "ayakkabi": "eski deri çizmeler",
                        "palet": "derin kahilidler, solmuş siyahlar, okra",
                    },
                },
                "deli_marangoz": {
                    "description": "Adult man, slight stoop, wearing torn black wool aba over coarse linen entari, bare feet",
                    "tr": "Yetişkin adam, kaba keten entari üzerine yırtık kara yün aba giyen usta marangoz.",
                    "tur": "insan",
                    "alanlar": {
                        "yas": "adult man",
                        "yapi": "slight stoop",
                        "kiyafet": "torn black wool aba over coarse linen entari",
                        "ayakkabi": "bare feet",
                    },
                    "alanlar_tr": {
                        "yas": "yetişkin adam",
                        "yapi": "hafif kamburluk",
                        "kiyafet": "kaba keten entari üzerine yırtık kara yün aba",
                        "ayakkabi": "yalınayak",
                    },
                },
            },
            "locations": {},
            "objects": {},
            "time_of_day": {},
        }
        _yaz_json(cont_yol, cont_veri)

        # 1) GET /continuity -> donem_uyarilari 4 EK-2 kuralini raporlar!
        r_cont = client.get(f"/api/projects/{LEGACY_FILM}/continuity")
        assert r_cont.status_code == 200, r_cont.text
        uy = r_cont.json().get("donem_uyarilari") or []
        pasa_k = {u["kod"] for u in uy if u.get("kimlik") == "diyavol_pasa"}
        mar_k = {u["kod"] for u in uy if u.get("kimlik") == "deli_marangoz"}
        assert {"tr_bozuk_sozcuk", "tr_yas_uyumsuzlugu", "tr_plan_eylemi"} <= pasa_k, pasa_k
        assert "tr_yalinayak_eksik" in mar_k, mar_k

        # 2) POST /continuity/fix (onizle=False) bozuk TR token ile 409 doner ve detail "aday"/"token"/"belirteç" icermez!
        pasa_disk = cont_veri["characters"]["diyavol_pasa"]
        imza = su.kimlik_imzasi("characters", "diyavol_pasa", pasa_disk)
        eski_g = su._kayit_gorunumu(pasa_disk)
        kotu_yeni = {
            **eski_g,
            "tr": "Yetişkin erkek, derin kahilidler giyiyor.",
        }
        tok = su._aday_token_hesapla("characters", "diyavol_pasa", imza, kotu_yeni)
        su._aday_kaydet(
            FILM,
            "characters",
            "diyavol_pasa",
            onceki_imza=imza,
            aday_token=tok,
            degisti=True,
            eski=eski_g,
            yeni_gorunum=kotu_yeni,
            duzeltmeler=["test"],
        )
        r_409 = client.post(
            f"/api/projects/{LEGACY_FILM}/continuity/fix",
            json={
                "kimlik": "diyavol_pasa",
                "grup": "characters",
                "onizle": False,
                "aday_token": tok,
                "if_match": imza,
            },
        )
        assert r_409.status_code == 409, r_409.text
        det = r_409.json()["detail"].lower()
        assert "aday" not in det and "token" not in det and "belirteç" not in det, det
    finally:
        _geri_yukle(yedek, onceki_baklar)

"""PAKET SK-8 arka uc sozlesmesi TDD testleri (`GET /continuity`, `POST /continuity/fix`).

Tum testler izole gecici proje kokunde ve mock LLM ile calisir; canli Filmler/ veya MLX-Serve cagrisi yoktur.
"""
from __future__ import annotations

import base64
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


def _sk8_fixture_kur(cont: dict, shots: list[dict], anlatim: str | None = None, sahneler: list[dict] | None = None) -> None:
    (FILM / "00_brief" / "brief.md").write_text(
        "# Brief: SK-8 Backend Test\n"
        "- Amaç: 1670 Osmanlı İstanbul denizcilik filmi\n"
        "- Süre hedefi: 60 sn\n"
        "- Platform ve en-boy oranı: 21:9\n"
        "- Gösterim bölgesi: TR\n"
        "- GPU bütçesi: 2 saat\n",
        encoding="utf-8",
    )
    (FILM / "00_brief" / "anlatim.md").write_text(
        anlatim
        if anlatim is not None
        else (
            "1. sc01_sh01 · 1670 Galata ve Haliç Dolunayı: Galata Kulesi ve Osmanlı silüeti.\n"
            "2. sc01_sh02 · Deli Marangoz: Islak Galata taş sokaklarında yalınayak, yırtık kara abasıyla Deli Marangoz.\n"
            "3. sc01_sh04 · Süleyman Reis: Kararlı adımlarla güverteye çıkar.\n"
            "4. sc02_sh01 · Kaptan Diyavol Paşa: Loş gaz lambası altında solgun kaptan haritada karanlık rotayı çizer.\n"
        ),
        encoding="utf-8",
    )
    _yaz_json(
        FILM / "02_senaryo" / "senaryo.json",
        {
            "sahneler": (
                sahneler
                if sahneler is not None
                else [
                    {
                        "id": "s01",
                        "no": 1,
                        "baslik": "1670 Galata ve Haliç Dolunayı",
                        "mekan": "galata_streets",
                        "ozet": "Galata Kulesi ve Haliç silüeti.",
                        "olay": "Galata Kulesi ve Haliç silüeti.",
                        "karakterler": [],
                        "planlar": ["sc01_sh01"],
                    },
                    {
                        "id": "s02",
                        "no": 2,
                        "baslik": "Deli Marangoz",
                        "mekan": "galata_streets",
                        "ozet": "Islak Galata taş sokaklarında yalınayak, yırtık kara abasıyla Deli Marangoz.",
                        "olay": "Islak Galata taş sokaklarında yalınayak, yırtık kara abasıyla Deli Marangoz.",
                        "karakterler": ["deli_marangoz"],
                        "planlar": ["sc01_sh02"],
                    },
                    {
                        "id": "s04",
                        "no": 4,
                        "baslik": "Süleyman Reis",
                        "mekan": "ship_deck",
                        "ozet": "Süleyman Reis kararlı adımlarla güverteye çıkar.",
                        "olay": "Süleyman Reis kararlı adımlarla güverteye çıkar.",
                        "karakterler": ["suleyman_reis"],
                        "planlar": ["sc01_sh04"],
                    },
                    {
                        "id": "s05",
                        "no": 5,
                        "baslik": "Kaptan Diyavol Paşa",
                        "mekan": "captain_quarters",
                        "ozet": "Loş gaz lambası altında solgun kaptan parşömen haritada karanlık rotayı çizer.",
                        "olay": "Loş gaz lambası altında solgun kaptan parşömen haritada karanlık rotayı çizer.",
                        "karakterler": ["diyavol_pasa"],
                        "planlar": ["sc02_sh01"],
                    },
                ]
            )
        },
    )
    _yaz_json(FILM / "continuity.json", cont)
    _yaz_json(FILM / "03_previz" / "shotlist.json", {"shots": shots})


def test_sk8_backend_p1b_ve_p2_noop_uygula_kilitli_kimlik_bayatlik_korumasi(monkeypatch):
    cont_yol = FILM / "continuity.json"
    sl_yol = FILM / "03_previz" / "shotlist.json"
    sen_yol = FILM / "02_senaryo" / "senaryo.json"
    brief_yol = FILM / "00_brief" / "brief.md"
    anlatim_yol = FILM / "00_brief" / "anlatim.md"
    ref_m = "01_bible/referans/karakter/deli_marangoz__sayfa__s42.png"
    ref_t = "01_bible/referans/karakter/temiz_kaptan__sayfa__s42.png"
    kf_t = "03_previz/keyframes/sc09_sh01__ref__s42.png"
    yollar = [cont_yol, sl_yol, sen_yol, brief_yol, anlatim_yol, FILM / ref_m, FILM / ref_t, FILM / kf_t]
    yedek = _yedekle(yollar)
    onceki_baklar = set(FILM.glob("continuity.json.*.v1.bak"))

    try:
        for p in (ref_m, ref_t, kf_t):
            _yaz_png(FILM / p)
        cont = {
            "donem": "17th Century Ottoman setting, period-accurate costumes, architecture, and objects.",
            "characters": {
                "deli_marangoz": {
                    "description": "Man in his middle years, lean frame, slight stoop, wearing torn black aba, bare feet",
                    "kaynak": "otomatik",
                    "tarif_kaynak": "otomatik",
                    "tr": "Orta yaşlı, ince yapılı, yırtık siyah abasıyla ıslak Galata sokaklarından süzülen Usta Marangoz.",
                    "tur": "insan",
                    "ref": ref_m,
                },
                "temiz_kaptan": {
                    "description": (
                        "Adult man, sturdy build, weathered face, wearing dark wool Ottoman kaftan over coarse linen entari, "
                        "woven waist sash, loose dark salvar, worn curved-toe leather boots"
                    ),
                    "kaynak": "yonetmen",
                    "tr": "Temiz Kaptan",
                    "tur": "insan",
                    "kilitli": True,
                    "ref": ref_t,
                },
            },
            "locations": {
                "sahil_yolu": {
                    "description": "Galata streets above the Bosphorus, no people.",
                    "tr": "Taş sahil sokakları.",
                    "kilitli": True,
                    "ref": "01_bible/referans/mekan/sahil_yolu__plaka__s42.png",
                }
            },
            "objects": {},
            "time_of_day": {},
        }
        sh_t = {
            "id": "sc09_sh01",
            "location": "sahil_yolu",
            "characters": ["temiz_kaptan"],
            "props": [],
            "keyframe": kf_t,
            "keyframe_kilitli": True,
        }
        sh_t["keyframe_girdi_imzasi"] = pb.keyframe_girdi_imzasi(sh_t, cont)
        _sk8_fixture_kur(
            cont,
            shots=[sh_t],
            anlatim=(
                "1. sc01_sh01 · Galata ve Haliç kıyısı.\n"
                "2. sc01_sh02 · Deli Marangoz: Yalınayak, yırtık kara abasıyla Deli Marangoz.\n"
                "3. sc01_sh03 · Boğaz açıklarında karanlık dalgalar.\n"
            ),
        )

        monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)
        monkeypatch.setattr(projects_route, "unload_model", lambda: None)
        monkeypatch.setattr(_yorumcu, "hikaye_sohbet", lambda _g: (_ for _ in ()).throw(urllib.error.URLError("offline")))

        # 1) GET /continuity -> deli_marangoz uyarisi ve POST /continuity/fix ayni kaynakla tutarli
        r_cont = client.get(f"/api/projects/{LEGACY_FILM}/continuity")
        assert r_cont.status_code == 200
        uy_m = [u for u in r_cont.json()["donem_uyarilari"] if u["kimlik"] == "deli_marangoz"]
        assert uy_m and all(u["kod"] == "uydurma_nitelik" for u in uy_m)

        r_pre_m = client.post(
            f"/api/projects/{LEGACY_FILM}/continuity/fix",
            json={"kimlik": "deli_marangoz", "grup": "characters", "onizle": True},
        )
        assert r_pre_m.status_code == 200, r_pre_m.text
        d_m = r_pre_m.json()
        assert d_m["degisti"] is True
        assert d_m["otomatik_duzeltilemedi"] is False
        assert d_m["elle_duzenle_mesaji"] == ""
        assert "middle years" not in d_m["yeni"]["description"].lower()
        assert "lean" not in d_m["yeni"]["description"].lower()

        # 2) Kilitli temiz kartta NO-OP onizleme + uygulama: uyari "", 0 kare, disk/bayatlik/yedek dokunulmaz
        cont_once = cont_yol.read_bytes()
        sl_once = sl_yol.read_bytes()
        r_noop_pre = client.post(
            f"/api/projects/{LEGACY_FILM}/continuity/fix",
            json={"kimlik": "temiz_kaptan", "grup": "characters", "onizle": True},
        )
        assert r_noop_pre.status_code == 200, r_noop_pre.text
        d_np = r_noop_pre.json()
        assert d_np["degisti"] is False
        assert d_np["kilitli"] is True
        assert d_np["uyari"] == ""
        assert d_np["etkilenen_kare_sayisi"] == 0
        assert d_np["etkilenen_kareler"] == []
        assert d_np["otomatik_duzeltilemedi"] is False
        assert d_np["elle_duzenle_mesaji"] == ""

        r_noop_app = client.post(
            f"/api/projects/{LEGACY_FILM}/continuity/fix",
            json={
                "kimlik": "temiz_kaptan",
                "grup": "characters",
                "onizle": False,
                "aday_token": d_np["aday_token"],
                "if_match": d_np["onceki_imza"],
            },
        )
        assert r_noop_app.status_code == 200, r_noop_app.text
        d_na = r_noop_app.json()
        assert d_na["yazildi"] is False
        assert d_na["degisti"] is False
        assert d_na["yedek"] == ""
        assert d_na["uyari"] == ""
        assert cont_yol.read_bytes() == cont_once
        assert sl_yol.read_bytes() == sl_once
        assert set(FILM.glob("continuity.json.*.v1.bak")) == onceki_baklar
        assert not json.loads(cont_yol.read_text(encoding="utf-8"))["characters"]["temiz_kaptan"].get("ref_bayat")
        assert not json.loads(sl_yol.read_text(encoding="utf-8"))["shots"][0].get("keyframe_bayat")

        # 3) Aktif uyari varken otomatik duzeltilemeyen kilitli kart (sahil_yolu): otomatik_duzeltilemedi=True + uyari=""
        r_unfix = client.post(
            f"/api/projects/{LEGACY_FILM}/continuity/fix",
            json={"kimlik": "sahil_yolu", "grup": "locations", "onizle": True},
        )
        assert r_unfix.status_code == 200, r_unfix.text
        d_unfix = r_unfix.json()
        assert d_unfix["degisti"] is False
        assert d_unfix["otomatik_duzeltilemedi"] is True
        assert d_unfix["elle_duzenle_mesaji"] == "Otomatik düzeltilemedi, elle düzenle."
        assert d_unfix["uyari"] == ""
        assert d_unfix["etkilenen_kare_sayisi"] == 0
        assert d_unfix["etkilenen_kareler"] == []
    finally:
        _geri_yukle(yedek, onceki_baklar)


def test_sk8_backend_p1a_ve_p3_http_sozlesmesi(monkeypatch):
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
            "donem": "17th Century Ottoman setting, period-accurate costumes, architecture, and objects.",
            "characters": {
                "deli_marangoz": {
                    "description": "Man, wearing torn black aba, bare feet",
                    "kaynak": "otomatik",
                    "tr": "Deli Marangoz",
                    "tur": "insan",
                },
                "diyavol_pasa": {
                    "description": "Captain's age, slender, worn frame, slight stoop, wearing dark, heavy wool coat, fitted breeches, leather boots",
                    "kaynak": "otomatik",
                    "tr": "Solgun kaptan Diyavol Paşa",
                    "tur": "insan",
                    "alanlar": {
                        "yas": "captain's age",
                        "yapi": "slender, worn frame, slight stoop",
                        "kiyafet": "dark, heavy wool coat, fitted breeches, leather boots",
                        "ayakkabi": "simple worn leather boots",
                        "ayirt": "captain's ring on left hand",
                    },
                    "alanlar_tr": {
                        "yas": "kaptanın yaşı",
                        "yapi": "ince, yıpranmış yapı, hafif kamburluk",
                        "kiyafet": "koyu, ağır yün cübbe, vücuda oturan pantolonlar, deri botlar",
                        "ayakkabi": "basit yıpranmış deri botlar",
                        "ayirt": "sol elde kaptan yüzüğü",
                    },
                },
                "suleyman_reis": {
                    "description": "Man, sturdy build, wearing heavy dark wool coat, fitted breeches, ornate brass buttons",
                    "kaynak": "otomatik",
                    "tr": "Orta yaşlı, kararlı adam, döneme uygun kıyafetlerle iskele tahtasından gemiye biniyor.",
                    "tur": "insan",
                    "alanlar": {
                        "yas": "man",
                        "yapi": "sturdy build",
                        "kiyafet": "heavy dark wool coat, fitted breeches, leather belt",
                        "ayakkabi": "sturdy dark leather boots",
                        "ayirt": "ornate brass buttons on coat cuffs",
                    },
                    "alanlar_tr": {
                        "yas": "adam",
                        "yapi": "sağlam yapı",
                        "kiyafet": "ağır koyu yün ceket, vücuda oturan pantolonlar, deri kemer",
                        "ayakkabi": "sağlam koyu deri botlar",
                        "ayirt": "kolyelerde özenli pirinç düğmeler",
                    },
                },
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
        _sk8_fixture_kur(cont, shots=[])

        monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)
        monkeypatch.setattr(projects_route, "unload_model", lambda: None)
        monkeypatch.setattr(_yorumcu, "hikaye_uc", lambda: None)

        # 1) diyavol_pasa: ilk denemede sizinti (tattered black aba, barefoot, scars/beard/build), 2. denemede temiz
        kuyruk = iter([
            {
                "description": "Adult man, slight stoop, wearing tattered black aba, barefoot, scars, beard, build",
                "tr": "Solgun kaptan, yırtık siyah aba, çıplak ayak.",
                "alanlar": {
                    "yas": "adult man",
                    "yapi": "slight stoop",
                    "kiyafet": "tattered black aba",
                    "ayakkabi": "barefoot",
                    "ayirt": "scars, beard, build",
                },
            },
            {
                "description": (
                    "Adult man, slight stoop, wearing dark wool Ottoman kaftan over coarse linen entari, "
                    "loose dark salvar, woven waist sash, worn curved-toe leather boots, captain's ring on left hand"
                ),
                "tr": "Solgun kaptan, hafif kambur, koyu yün Osmanlı kaftanı, bol koyu şalvar, sol elde kaptan yüzüğü.",
                "alanlar": {
                    "yas": "adult man",
                    "yapi": "slight stoop",
                    "kiyafet": "dark wool Ottoman kaftan over coarse linen entari, loose dark salvar, woven waist sash",
                    "ayakkabi": "worn curved-toe leather boots",
                    "ayirt": "captain's ring on left hand",
                },
            },
        ])
        cagri_pasa: list[dict] = []

        def sahte_pasa(govde: dict) -> dict:
            cagri_pasa.append(govde)
            return {"choices": [{"message": {"content": json.dumps(next(kuyruk), ensure_ascii=False)}}]}

        monkeypatch.setattr(_yorumcu, "hikaye_sohbet", sahte_pasa)
        r_pasa = client.post(
            f"/api/projects/{LEGACY_FILM}/continuity/fix",
            json={"kimlik": "diyavol_pasa", "grup": "characters", "onizle": True},
        )
        assert r_pasa.status_code == 200, r_pasa.text
        d_pasa = r_pasa.json()
        assert len(cagri_pasa) == 2
        assert "tattered black aba" not in d_pasa["yeni"]["description"].lower()
        assert "barefoot" not in d_pasa["yeni"]["description"].lower()
        assert "worn frame" not in d_pasa["yeni"]["description"].lower()
        assert "pantolon" not in d_pasa["yeni"]["alanlar_tr"]["kiyafet"].lower()

        # 2) suleyman_reis: offline deterministik -> Orta yasli korunur, alanlar_tr'de Avrupa kalintisi yok
        monkeypatch.setattr(_yorumcu, "hikaye_sohbet", lambda _g: (_ for _ in ()).throw(urllib.error.URLError("offline")))
        r_sul = client.post(
            f"/api/projects/{LEGACY_FILM}/continuity/fix",
            json={"kimlik": "suleyman_reis", "grup": "characters", "onizle": True},
        )
        assert r_sul.status_code == 200, r_sul.text
        d_sul = r_sul.json()
        assert "orta yaşlı" in d_sul["yeni"]["tr"].lower()
        assert "yün ceket" not in d_sul["yeni"]["alanlar_tr"]["kiyafet"].lower()
        assert "pantolon" not in d_sul["yeni"]["alanlar_tr"]["kiyafet"].lower()
        assert "pirinç düğme" not in d_sul["yeni"]["alanlar_tr"]["ayirt"].lower()

        # 3) galata_streets: TR siluet eklenir + duzeltmeler "eklendi" der
        r_gal = client.post(
            f"/api/projects/{LEGACY_FILM}/continuity/fix",
            json={"kimlik": "galata_streets", "grup": "locations", "onizle": True},
        )
        assert r_gal.status_code == 200, r_gal.text
        d_gal = r_gal.json()
        assert "kubbe" in d_gal["yeni"]["tr"].lower() and "minare" in d_gal["yeni"]["tr"].lower()
        assert any("silüet" in n.lower() and "eklendi" in n.lower() for n in d_gal["duzeltmeler"])
        assert not any("silüet" in n.lower() and "korundu" in n.lower() for n in d_gal["duzeltmeler"])
    finally:
        _geri_yukle(yedek, onceki_baklar)


def test_sk8_backend_byok_gecersiz_url_gpu_mesgulken_bile_422_doner(tmp_path, monkeypatch):
    import _prompt_saglayici as ps

    cfg = tmp_path / "byok_bad.json"
    cfg.write_text(json.dumps({"niyet_modeli": "m/gemma-4b", "hikaye_modeli": ps.BYOK_ID}), encoding="utf-8")
    monkeypatch.setenv("SINEMA_CONFIG", str(cfg))
    monkeypatch.setenv("FF_PROMPT_BASE_URL", "ftp://ornek.invalid/v1")
    monkeypatch.setenv("FF_PROMPT_API_KEY", "sahte-anahtar-gizli")
    monkeypatch.setenv("FF_PROMPT_MODEL", "ornek/buyuk")
    monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)

    coord = projects_route.gpu_coordinator
    onceki = (coord._held, coord.active_job_id, coord.active_job_label, coord.active_kind)
    coord._held = True
    coord.active_job_id = "busy-gpu"
    coord.active_job_label = "Sinopsis: mesgul-test"
    coord.active_kind = "mlx"
    try:
        r = client.post(f"/api/projects/{LEGACY_FILM}/story/sahne-zenginlestir", json={"yaz": False})
        assert r.status_code == 422, r.text
        assert "http" in r.json()["detail"].lower()
        assert "sahte-anahtar-gizli" not in r.text
    finally:
        coord._held, coord.active_job_id, coord.active_job_label, coord.active_kind = onceki


def test_sk8_backend_p1a_tr_ve_alanlar_tr_sizintisi_onizleme_ve_uygula_reddi(monkeypatch):
    import _sureklilik as su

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
            "donem": "17th Century Ottoman setting, period-accurate costumes, architecture, and objects.",
            "characters": {
                "deli_marangoz": {
                    "description": "Man, wearing torn black aba, bare feet",
                    "kaynak": "otomatik",
                    "tr": "Deli Marangoz",
                    "tur": "insan",
                },
                "diyavol_pasa": {
                    "description": "Captain's age, slender, worn frame, slight stoop, wearing dark, heavy wool coat, fitted breeches, leather boots",
                    "kaynak": "otomatik",
                    "tr": "Solgun kaptan Diyavol Paşa",
                    "tur": "insan",
                    "alanlar": {
                        "yas": "captain's age",
                        "yapi": "slender, worn frame, slight stoop",
                        "kiyafet": "dark, heavy wool coat, fitted breeches, leather boots",
                        "ayakkabi": "simple worn leather boots",
                        "ayirt": "captain's ring on left hand",
                    },
                    "alanlar_tr": {
                        "yas": "kaptanın yaşı",
                        "yapi": "ince, yıpranmış yapı, hafif kamburluk",
                        "kiyafet": "koyu, ağır yün cübbe, vücuda oturan pantolonlar, deri botlar",
                        "ayakkabi": "basit yıpranmış deri botlar",
                        "ayirt": "sol elde kaptan yüzüğü",
                    },
                },
            },
            "locations": {},
            "objects": {},
            "time_of_day": {},
        }
        _sk8_fixture_kur(cont, shots=[])

        monkeypatch.setattr(guards, "detect_external_gpu_process", lambda: None)
        monkeypatch.setattr(projects_route, "unload_model", lambda: None)
        monkeypatch.setattr(_yorumcu, "hikaye_uc", lambda: None)

        temiz_yanit = {
            "description": (
                "Adult man, slight stoop, wearing dark wool Ottoman kaftan over coarse linen entari, "
                "loose dark salvar, woven waist sash, worn curved-toe leather boots, captain's ring on left hand"
            ),
            "tr": "Solgun kaptan, hafif kambur, koyu yün Osmanlı kaftanı, bol koyu şalvar, sol elde kaptan yüzüğü.",
            "alanlar": {
                "yas": "adult man",
                "yapi": "slight stoop",
                "kiyafet": "dark wool Ottoman kaftan over coarse linen entari, loose dark salvar, woven waist sash",
                "ayakkabi": "worn curved-toe leather boots",
                "ayirt": "captain's ring on left hand",
            },
            "alanlar_tr": {
                "yas": "yetişkin adam",
                "yapi": "hafif kamburluk",
                "kiyafet": "kaba keten entari üzerine koyu yün Osmanlı kaftanı, bol koyu şalvar, dokuma bel kuşağı",
                "ayakkabi": "aşınmış kıvrık burunlu deri çizmeler",
                "ayirt": "sol elde kaptan yüzüğü",
            },
        }
        varyant_b = {
            **temiz_yanit,
            "alanlar_tr": {
                **temiz_yanit["alanlar_tr"],
                "ayakkabi": "yalınayak",
                "kiyafet": "yırtık kara aba",
            },
        }

        # 1) Onizleme: 1. denemede yalniz alanlar_tr sizintili (Varyant b) -> oz-denetim reddeder, 2. deneme temiz doner
        cagrilar: list[dict] = []
        kuyruk = iter([varyant_b, temiz_yanit])

        def sahte(govde: dict) -> dict:
            cagrilar.append(govde)
            return {"choices": [{"message": {"content": json.dumps(next(kuyruk), ensure_ascii=False)}}]}

        monkeypatch.setattr(_yorumcu, "hikaye_sohbet", sahte)
        r_pre = client.post(
            f"/api/projects/{LEGACY_FILM}/continuity/fix",
            json={"kimlik": "diyavol_pasa", "grup": "characters", "onizle": True},
        )
        assert r_pre.status_code == 200, r_pre.text
        d_pre = r_pre.json()
        assert len(cagrilar) == 2
        assert "yalınayak" not in d_pre["yeni"]["alanlar_tr"]["ayakkabi"].lower()
        assert "yırtık kara aba" not in d_pre["yeni"]["alanlar_tr"]["kiyafet"].lower()

        # 2) HTTP Uygula savunma derinligi: saklanmis sizintili aday (Varyant b) gecerli tokenla bile 409/422 doner, disk degismez
        cont_once = cont_yol.read_bytes()
        imza = su.kimlik_imzasi("characters", "diyavol_pasa", cont["characters"]["diyavol_pasa"])
        tok_b = su._aday_token_hesapla("characters", "diyavol_pasa", imza, varyant_b)
        su._aday_kaydet(
            FILM,
            "characters",
            "diyavol_pasa",
            onceki_imza=imza,
            aday_token=tok_b,
            degisti=True,
            eski=su._kayit_gorunumu(cont["characters"]["diyavol_pasa"]),
            yeni_gorunum=varyant_b,
            duzeltmeler=["test"],
        )
        r_app = client.post(
            f"/api/projects/{LEGACY_FILM}/continuity/fix",
            json={
                "kimlik": "diyavol_pasa",
                "grup": "characters",
                "onizle": False,
                "aday_token": tok_b,
                "if_match": imza,
            },
        )
        assert r_app.status_code in (409, 422), r_app.text
        assert cont_yol.read_bytes() == cont_once
        assert set(FILM.glob("continuity.json.*.v1.bak")) == onceki_baklar
    finally:
        _geri_yukle(yedek, onceki_baklar)

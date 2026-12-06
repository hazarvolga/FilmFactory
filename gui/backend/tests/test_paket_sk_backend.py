"""PAKET SK-6 arka uc sozlesmesi TDD testleri (`GET /story` ve `GET /continuity`).

Tum testler yalniz gecici tmp_path / izole proje kokunde calisir; canli Filmler/ veya MLX-Serve cagrisi yoktur.
"""
from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.tests.film_root import LEGACY_FILM, ROOT

client = TestClient(app)
FILM = ROOT / LEGACY_FILM


def _yaz_json(yol: Path, veri: object) -> None:
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(json.dumps(veri, ensure_ascii=False, indent=2), encoding="utf-8")


def test_sk6_story_ve_continuity_get_tekillestirilmis_yeni_oneriler_ve_donem_uyarilari_doner():
    cont_yol = FILM / "continuity.json"
    sen_yol = FILM / "02_senaryo" / "senaryo.json"
    brief_yol = FILM / "00_brief" / "brief.md"
    anlatim_yol = FILM / "00_brief" / "anlatim.md"

    yedek = {
        p: (p.read_text(encoding="utf-8") if p.exists() else None)
        for p in (cont_yol, sen_yol, brief_yol, anlatim_yol)
    }
    try:
        brief_yol.parent.mkdir(parents=True, exist_ok=True)
        brief_yol.write_text(
            "# Brief: SK-6 Test\n"
            "- Amaç: 1670 Osmanlı İstanbul denizcilik filmi\n"
            "- Süre hedefi: 60 sn\n"
            "- Platform ve en-boy oranı: 21:9\n"
            "- Gösterim bölgesi: TR\n"
            "- GPU bütçesi: 2 saat\n",
            encoding="utf-8",
        )
        anlatim_yol.write_text(
            "1. sc01_sh01 · 1670 Galata ve Haliç Dolunayı: Galata Kulesi ve Osmanlı silüeti.\n"
            "2. sc01_sh02 · Deli Marangoz: Yalınayak, yırtık kara abasıyla Deli Marangoz.\n"
            "3. sc02_sh01 · Diyavol Paşa: Solgun kaptan haritada rota çizer.\n",
            encoding="utf-8",
        )
        _yaz_json(
            cont_yol,
            {
                "donem": "1670 Ottoman Istanbul, period-accurate costumes, architecture and objects",
                "characters": {
                    "suleyman_reis": {
                        "description": "Man, sturdy build, wearing heavy dark wool coat, fitted breeches, ornate brass buttons",
                        "tr": "Süleyman Reis",
                        "tur": "insan",
                        "alanlar": {
                            "yas": "man",
                            "kiyafet": "heavy dark wool coat, fitted breeches",
                            "ayirt": "ornate brass buttons",
                        },
                    },
                    "diyavol_pasa": {
                        "description": "Captain's age, slender, worn frame, wearing dark, heavy wool coat, fitted breeches",
                        "tr": "Solgun kaptan Diyavol Paşa",
                        "tur": "insan",
                        "alanlar": {
                            "yas": "captain's age",
                            "yapi": "slender, worn frame",
                            "kiyafet": "dark, heavy wool coat, fitted breeches",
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
                    }
                },
                "objects": {},
                "time_of_day": {},
            },
        )
        _yaz_json(
            sen_yol,
            {
                "model": "plan_listesi",
                "sahneler": [
                    {
                        "id": "s01",
                        "no": 1,
                        "baslik": "Pirinç Boru",
                        "olay": "Miço pirinç boruyu kaldırır.",
                        "detay": True,
                        "planlar": ["sc03_sh06"],
                        "yeni_oneriler": [
                            {"tur": "karakter", "ad": "Miço", "neden": "Sahnede geçer."},
                            {"tur": "nesne", "ad": "pirinç boru", "neden": "Sahnede geçer."},
                        ],
                    },
                    {
                        "id": "s02",
                        "no": 2,
                        "baslik": "Kara Sancak",
                        "olay": "Kara sancak direğe çakılır.",
                        "detay": True,
                        "planlar": ["sc02_sh03"],
                        "yeni_oneriler": [
                            {"tur": "nesne", "ad": "kara sancak", "neden": "Sahnede geçer."},
                        ],
                    },
                ],
                "yeni_oneriler": [
                    {"tur": "karakter", "ad": "Miço", "neden": "Üst düzey tekrar."},
                    {"tur": "nesne", "ad": "hayalet kalyon", "neden": "Üst düzey öneri."},
                ],
            },
        )

        r_story = client.get(f"/api/projects/{LEGACY_FILM}/story")
        assert r_story.status_code == 200, r_story.text
        d_story = r_story.json()

        r_cont = client.get(f"/api/projects/{LEGACY_FILM}/continuity")
        assert r_cont.status_code == 200, r_cont.text
        d_cont = r_cont.json()

        for etiket, veri in (("story", d_story), ("continuity", d_cont)):
            assert isinstance(veri.get("yeni_oneriler"), list), etiket
            assert isinstance(veri.get("donem_uyarilari"), list), etiket

            # Tekillestirilmis ust + sahne duzeyi yeni_oneriler (Mico bir kez, sahne_id korunur)
            adlar = [o["ad"] for o in veri["yeni_oneriler"]]
            assert adlar.count("Miço") == 1, (etiket, veri["yeni_oneriler"])
            assert {"Miço", "pirinç boru", "kara sancak", "hayalet kalyon"} <= set(adlar), (etiket, adlar)
            mico_rec = next(o for o in veri["yeni_oneriler"] if o["ad"] == "Miço")
            assert mico_rec.get("sahne_id") == "s01", (etiket, mico_rec)
            sancak_rec = next(o for o in veri["yeni_oneriler"] if o["ad"] == "kara sancak")
            assert sancak_rec.get("sahne_id") == "s02", (etiket, sancak_rec)

            # donem_uyarilari sozlesme alanlari: grup, kimlik, kod, mesaj
            uy = veri["donem_uyarilari"]
            assert uy, etiket
            for item in uy:
                assert {"grup", "kimlik", "kod", "mesaj"} <= set(item.keys()), item
                assert "—" not in item["mesaj"]
                assert "adeta" not in item["mesaj"].lower()
                assert "büyüleyici" not in item["mesaj"].lower()

            ciftler = {(u["grup"], u["kimlik"], u["kod"]) for u in uy}
            assert ("characters", "suleyman_reis", "donem_celiskisi") in ciftler, ciftler
            assert ("characters", "diyavol_pasa", "uydurma_nitelik") in ciftler, ciftler
            assert ("characters", "deli_marangoz", "uydurma_nitelik") in ciftler, ciftler
            assert ("locations", "galata_streets", "yer_adi_celiskisi") in ciftler, ciftler
    finally:
        for p, eski in yedek.items():
            if eski is None:
                p.unlink(missing_ok=True)
            else:
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(eski, encoding="utf-8")


def test_sk6_p2_kayitsiz_oneriler_tek_kaynak_yoksay_ve_terfi_sonrasi_tutarli_suzme():
    """#241 + #243: GET /kayitsiz-oneriler SK-4 eksik ogeleri gorur; yok-say ve promote-suggestions sonrasi tutarli suzer."""
    cont_yol = FILM / "continuity.json"
    sen_yol = FILM / "02_senaryo" / "senaryo.json"
    sl_yol = FILM / "03_previz" / "shotlist.json"
    yok_yol = FILM / "02_senaryo" / "yok_sayilan_oneriler.json"

    yedek = {
        p: (p.read_text(encoding="utf-8") if p.exists() else None)
        for p in (cont_yol, sen_yol, sl_yol, yok_yol)
    }
    onceki_baklar = set(FILM.glob("continuity.json.*.v1.bak"))
    try:
        yok_yol.unlink(missing_ok=True)
        _yaz_json(
            cont_yol,
            {
                "donem": "1670 Ottoman Istanbul, period-accurate costumes, architecture and objects",
                "characters": {},
                "locations": {},
                "objects": {},
                "time_of_day": {},
            },
        )
        _yaz_json(
            sen_yol,
            {
                "model": "plan_listesi",
                "sahneler": [
                    {
                        "id": "s06",
                        "no": 6,
                        "baslik": "Direğe Çivilenen Kara Sancak",
                        "olay": "Demir çivi ile kara sancak ana direğe çakılır.",
                        "detay": True,
                        "planlar": ["sc02_sh03"],
                        "yeni_oneriler": [
                            {"tur": "nesne", "ad": "Kara sancak", "neden": "Sahnede geçer."},
                        ],
                    }
                ],
                "yeni_oneriler": [
                    {"tur": "nesne", "ad": "Hayalet kalyon", "neden": "Üst düzey öneri."},
                ],
            },
        )
        _yaz_json(
            sl_yol,
            {
                "shots": [
                    {
                        "id": "sc02_sh03",
                        "engine": "h3",
                        "purpose": "Direğe Çivilenen Kara Sancak",
                        "notes_tr": "Demir çivi ile kara sancak ana direğe çakılır.",
                        "characters": [],
                        "location": "",
                        "time": "",
                        "props": [],
                    }
                ]
            },
        )

        # 1) GET /kayitsiz-oneriler hem ust duzey (Hayalet kalyon), hem sahne duzeyi (Kara sancak), hem plan bagla eksigi (Demir civi) doner
        r0 = client.get(f"/api/projects/{LEGACY_FILM}/kayitsiz-oneriler")
        assert r0.status_code == 200, r0.text
        adlar0 = {o["ad"].casefold() for o in r0.json()["oneriler"]}
        assert "kara sancak" in adlar0
        assert "hayalet kalyon" in adlar0
        assert "demir çivi" in adlar0

        # 2) POST /kayitsiz-oneriler/yok-say -> Kara sancak kayitsiz-oneriler'den duser
        r_yok = client.post(
            f"/api/projects/{LEGACY_FILM}/kayitsiz-oneriler/yok-say",
            json={"ad": "Kara sancak", "tur": "nesne"},
        )
        assert r_yok.status_code == 200, r_yok.text
        assert "kara sancak" not in {o["ad"].casefold() for o in r_yok.json()["oneriler"]}

        # 3) Toplu terfi (tumu=True) -> yok sayilan Kara sancak'i eklemez, Hayalet kalyon'u ekler
        r_toplu = client.post(
            f"/api/projects/{LEGACY_FILM}/story/promote-suggestions",
            json={"tumu": True},
        )
        assert r_toplu.status_code == 200, r_toplu.text
        cont_mid = json.loads(cont_yol.read_text(encoding="utf-8"))
        assert "kara_sancak" not in (cont_mid.get("objects") or {})
        assert "hayalet_kalyon" in (cont_mid.get("objects") or {})

        # 4) GET /kayitsiz-oneriler -> ne Kara sancak (yok sayildi) ne Hayalet kalyon (terfi etti) gorunur
        r1 = client.get(f"/api/projects/{LEGACY_FILM}/kayitsiz-oneriler")
        assert r1.status_code == 200, r1.text
        adlar1 = {o["ad"].casefold() for o in r1.json()["oneriler"]}
        assert "kara sancak" not in adlar1
        assert "hayalet kalyon" not in adlar1

        # 5) Yonetmenin acik tekil terfisi (adlar=["Kara sancak"], tumu=False) -> ekler ve yok_sayilan'dan cikarir
        r_tek = client.post(
            f"/api/projects/{LEGACY_FILM}/story/promote-suggestions",
            json={"adlar": ["Kara sancak"], "tumu": False},
        )
        assert r_tek.status_code == 200, r_tek.text
        cont_son = json.loads(cont_yol.read_text(encoding="utf-8"))
        assert "kara_sancak" in (cont_son.get("objects") or {})
        yok_veri = json.loads(yok_yol.read_text(encoding="utf-8")) if yok_yol.exists() else {"oneriler": []}
        assert not any(o["ad"].casefold() == "kara sancak" for o in yok_veri.get("oneriler") or [])
    finally:
        for p, eski in yedek.items():
            if eski is None:
                p.unlink(missing_ok=True)
            else:
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_text(eski, encoding="utf-8")
        for bak in set(FILM.glob("continuity.json.*.v1.bak")) - onceki_baklar:
            bak.unlink(missing_ok=True)

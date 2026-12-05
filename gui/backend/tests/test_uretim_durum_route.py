"""GET /uretim-durum, PUT /muzik-modu, POST/DELETE /approvals/picture-lock, DELETE /approvals/storyboard."""
from __future__ import annotations

import json
import subprocess
import sys

import pytest
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.tests.film_root import ROOT, SCRIPTS

client = TestClient(app)
ANAHTARLAR = {"muzik_modu", "muzik_modu_kayitli", "kilit_1", "kilit_2", "look_dna", "niyet_bayat", "tahta_sayisi",
              "animatik_sayisi", "maketli_cue_sayisi", "take_sayisi", "klip_sayisi", "tema_bayat", "miks", "lisans",
              "hatalar"}


@pytest.fixture()
def slug(request):
    ad = "uretim-" + request.node.name.replace("_", "-")[:30]
    subprocess.run([sys.executable, str(SCRIPTS / "film_baslat.py"), ad, "--kok", str(ROOT)], check=True, capture_output=True)
    return ad


def _durum(slug):
    r = client.get(f"/api/projects/{slug}/uretim-durum")
    assert r.status_code == 200
    return r.json()


def _kurgu(slug):
    film = ROOT / slug
    (film / "04_cekim" / "takes").mkdir(parents=True, exist_ok=True)
    (film / "04_cekim" / "takes" / "t1.mp4").write_bytes(b"take")
    (film / "05_kurgu").mkdir(exist_ok=True)
    (film / "05_kurgu" / "edit.json").write_text(
        json.dumps({"fps": 24, "klipler": [{"take": "04_cekim/takes/t1.mp4"}]}), encoding="utf-8")


def test_get_sema(slug):
    d = _durum(slug)
    assert ANAHTARLAR <= set(d)
    assert d["kilit_1"]["durum"] == "yok" and d["kilit_2"]["durum"] == "yok"


def test_bilinmeyen_film_404():
    assert client.get("/api/projects/yok-boyle-film/uretim-durum").status_code == 404


def test_muzik_modu_yazilir(slug):
    r = client.put(f"/api/projects/{slug}/muzik-modu", json={"mod": "picture_first"})
    assert r.status_code == 200
    assert r.json()["muzik_modu"] == "picture_first"
    kayit = json.loads((ROOT / slug / "00_brief" / "muzik_modu.json").read_text(encoding="utf-8"))
    assert kayit["mod"] == "picture_first" and kayit["kaynak"] == "yonetmen"


def test_muzik_modu_gecersiz_422(slug):
    assert client.put(f"/api/projects/{slug}/muzik-modu", json={"mod": "x"}).status_code == 422
    assert not (ROOT / slug / "00_brief" / "muzik_modu.json").exists()


def test_picture_lock_bos_not_ekran_notuyla_onaylanir(slug):
    _kurgu(slug)
    assert client.post(f"/api/projects/{slug}/approvals/picture-lock", json={"note": " "}).status_code == 200


def test_picture_lock_klipsiz_409(slug):
    assert client.post(f"/api/projects/{slug}/approvals/picture-lock", json={"note": "kilit"}).status_code == 409


def test_picture_lock_ver_ve_kaldir(slug):
    _kurgu(slug)
    r = client.post(f"/api/projects/{slug}/approvals/picture-lock", json={"note": "kurgu kilitli"})
    assert r.status_code == 200
    d = _durum(slug)
    assert d["kilit_2"]["durum"] == "ok" and d["kilit_2"]["not"] == "kurgu kilitli"
    assert client.delete(f"/api/projects/{slug}/approvals/picture-lock").status_code == 200
    assert _durum(slug)["kilit_2"]["durum"] == "kaldirildi"
    assert client.post(f"/api/projects/{slug}/approvals/picture-lock", json={"note": "yeniden"}).status_code == 200
    assert _durum(slug)["kilit_2"]["durum"] == "ok"


def test_picture_lock_kayitsiz_kaldirma_409(slug):
    assert client.delete(f"/api/projects/{slug}/approvals/picture-lock").status_code == 409
    assert _durum(slug)["kilit_2"]["durum"] == "yok"


def test_storyboard_onayi_geri_alinir(slug):
    film = ROOT / slug
    yol = film / "onaylar.json"
    veri = json.loads(yol.read_text(encoding="utf-8"))
    veri["onaylar"]["storyboard"] = {"ozet": "x", "sayfa": 1, "not": "tamam", "kaynak": "yonetmen", "zaman": "t"}
    yol.write_text(json.dumps(veri), encoding="utf-8")
    assert client.delete(f"/api/projects/{slug}/approvals/storyboard").status_code == 200
    assert "storyboard" not in json.loads(yol.read_text(encoding="utf-8"))["onaylar"]
    assert _durum(slug)["kilit_1"]["durum"] == "kaldirildi"


# ---------------------------------------------------------------- I1: bicimi bozuk JSON ucu dusurmez
@pytest.mark.parametrize(("rel", "veri", "alan"), [
    ("onaylar.json", [], "kilit_1"),
    ("06_ses/cue_sheet.json", [1], "maketli_cue_sayisi"),
    ("05_kurgu/edit.json", [], "klip_sayisi"),
    ("05_kurgu/edit.json", {"klipler": "ab"}, "klip_sayisi"),
])
def test_bicimi_bozuk_json_get_200(slug, rel, veri, alan):
    yol = ROOT / slug / rel
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(json.dumps(veri), encoding="utf-8")
    d = _durum(slug)
    assert d[alan] is None and d["hatalar"]
    assert d["look_dna"] is not None and d["lisans"] == "yok"


def test_take_sayi_olan_edit_get_200(slug):
    _kurgu(slug)
    assert client.post(f"/api/projects/{slug}/approvals/picture-lock", json={"note": "k"}).status_code == 200
    (ROOT / slug / "05_kurgu" / "edit.json").write_text(json.dumps({"klipler": [{"take": 5}]}), encoding="utf-8")
    d = _durum(slug)
    assert d["kilit_2"] is None and d["kilit_1"]["durum"] == "yok"


# ---------------------------------------------------------------- M8: Turkce 422
def test_muzik_modu_gecersiz_turkce_mesaj(slug):
    r = client.put(f"/api/projects/{slug}/muzik-modu", json={"mod": "x"})
    assert r.status_code == 422 and "Geçersiz müzik modu" in r.json()["detail"]


# ---------------------------------------------------------------- M1: gecmis yazimi en iyi gayret
def test_gecmis_yazimi_basarisizsa_onay_yine_200(slug, monkeypatch):
    from gui.backend.routes import approvals as rota

    def patla(*_a, **_k):
        raise OSError("disk dolu")
    monkeypatch.setattr(rota._uretim_durum, "kilit_gecmisi_yaz", patla)
    _kurgu(slug)
    assert client.post(f"/api/projects/{slug}/approvals/picture-lock", json={"note": "k"}).status_code == 200
    assert client.delete(f"/api/projects/{slug}/approvals/picture-lock").status_code == 200


# ---------------------------------------------------------------- M9: POST storyboard gecmisi temizler; picture lock danisma
def test_storyboard_onayi_kilit_1_gecmisini_temizler(slug, monkeypatch):
    from gui.backend.routes import approvals as rota

    async def sahte_onay(_slug, gate, note, tema=None):
        assert gate == "storyboard" and note == "tahta dogru"
        return {}
    monkeypatch.setattr(rota, "approve", sahte_onay)
    rota._uretim_durum.kilit_gecmisi_yaz(ROOT / slug, "kilit_1", True)
    assert client.post(f"/api/projects/{slug}/approvals/storyboard", json={"note": "tahta dogru"}).status_code == 200
    gecmis = json.loads((ROOT / slug / "00_brief" / "kilit_gecmisi.json").read_text(encoding="utf-8"))
    assert "kilit_1" not in gecmis


def test_picture_lock_yoklugu_kapilari_etkilemez(slug):
    _kurgu(slug)
    j = client.get(f"/api/projects/{slug}/approvals").json()
    adlar = [g["ad"] for g in j["kapilar"]] + [g["ad"] for g in j["closed_gates"]]
    assert not [a for a in adlar if "picture" in a]


# ---------------------------------------------------------------- tur 2: KILIT 1 kaldirma gecmisi once ve zorunlu
def _storyboard_kaydi(slug):
    yol = ROOT / slug / "onaylar.json"
    veri = json.loads(yol.read_text(encoding="utf-8"))
    veri["onaylar"]["storyboard"] = {"ozet": "x", "sayfa": 1, "not": "tamam", "kaynak": "yonetmen", "zaman": "t"}
    yol.write_text(json.dumps(veri), encoding="utf-8")
    return yol


def test_storyboard_kaldirma_gecmis_yazilamazsa_onay_kalir(slug, monkeypatch):
    from gui.backend.routes import approvals as rota

    def patla(*_a, **_k):
        raise OSError("disk dolu")
    monkeypatch.setattr(rota._uretim_durum, "kilit_kaldir", patla)
    yol = _storyboard_kaydi(slug)
    r = client.delete(f"/api/projects/{slug}/approvals/storyboard")
    assert r.status_code == 500 and "kilit geçmişi" in r.json()["detail"].lower()
    assert "storyboard" in json.loads(yol.read_text(encoding="utf-8"))["onaylar"]


def test_storyboard_kaldirma_basarisizsa_gecmis_geri_alinir(slug):
    gecmis = ROOT / slug / "00_brief" / "kilit_gecmisi.json"
    gecmis.write_text(json.dumps({"kilit_1": {"kaldirildi": "eski"}}), encoding="utf-8")
    assert client.delete(f"/api/projects/{slug}/approvals/storyboard").status_code == 409     # kayit yok
    assert json.loads(gecmis.read_text(encoding="utf-8")) == {"kilit_1": {"kaldirildi": "eski"}}


def test_sb_geri_alma_hatasinda_yeni_gecmis_silinir(slug):
    assert client.delete(f"/api/projects/{slug}/approvals/storyboard").status_code == 409
    gecmis = ROOT / slug / "00_brief" / "kilit_gecmisi.json"
    assert not gecmis.exists() or "kilit_1" not in json.loads(gecmis.read_text(encoding="utf-8"))
    assert _durum(slug)["kilit_1"]["durum"] == "yok"


def test_storyboard_onayi_gecmis_temizlenemezse_uyari_doner(slug, monkeypatch):
    from gui.backend.routes import approvals as rota

    async def sahte_onay(_slug, gate, note, tema=None):
        return {}

    def patla(*_a, **_k):
        raise OSError("disk dolu")
    monkeypatch.setattr(rota, "approve", sahte_onay)
    monkeypatch.setattr(rota._uretim_durum, "kilit_gecmisi_yaz", patla)
    r = client.post(f"/api/projects/{slug}/approvals/storyboard", json={"note": "tahta dogru"})
    assert r.status_code == 200 and r.json()["kilit_uyarisi"]


# ---------------------------------------------------------------- tur 3: basarili geri almadan sonra gecmis silinmez
def test_sb_geri_al_sonrasi_okuma_hatasi_gecmisi_silmez(slug, monkeypatch):
    from fastapi import HTTPException

    from gui.backend.routes import approvals as rota

    async def okunamadi(_slug):
        raise HTTPException(status_code=502, detail="Onay durumu okunamadi")
    monkeypatch.setattr(rota, "read_approvals", okunamadi)
    yol = _storyboard_kaydi(slug)
    r = client.delete(f"/api/projects/{slug}/approvals/storyboard")
    assert r.status_code == 200 and r.json()["geri_alindi"] == "storyboard"
    assert "storyboard" not in json.loads(yol.read_text(encoding="utf-8"))["onaylar"]
    gecmis = json.loads((ROOT / slug / "00_brief" / "kilit_gecmisi.json").read_text(encoding="utf-8"))
    assert gecmis["kilit_1"]["kaldirildi"]


def test_kilit_uyarisi_yanitta(slug, monkeypatch):
    from gui.backend.routes import approvals as rota

    def patla(*_a, **_k):
        raise OSError("disk dolu")
    monkeypatch.setattr(rota._uretim_durum, "kilit_gecmisi_yaz", patla)
    _kurgu(slug)
    r = client.post(f"/api/projects/{slug}/approvals/picture-lock", json={"note": "k"})
    assert r.status_code == 200 and r.json()["kilit_uyarisi"]


def test_approvals_picture_lock_durumunu_gecirir(slug):
    assert client.get(f"/api/projects/{slug}/approvals").json()["picture_lock"] == "yok"
    _kurgu(slug)
    assert client.post(f"/api/projects/{slug}/approvals/picture-lock", json={"note": "kilit"}).status_code == 200
    assert client.get(f"/api/projects/{slug}/approvals").json()["picture_lock"] == "ok"
    (ROOT / slug / "04_cekim" / "takes" / "t1.mp4").write_bytes(b"take-degisti")
    assert client.get(f"/api/projects/{slug}/approvals").json()["picture_lock"] == "bayat"


def test_kapi_denetimi_yapan_read_approvals_kurgu_kilidi_hesaplamaz(slug, monkeypatch):
    import asyncio

    import _kapi
    from gui.backend.approvals import read_approvals

    sayac = []
    monkeypatch.setattr(_kapi, "picture_lock_durumu", lambda film: sayac.append(film) or "yok")
    veri = asyncio.run(read_approvals(slug))
    assert "picture_lock" not in veri and sayac == []
    assert client.get(f"/api/projects/{slug}/approvals").json()["picture_lock"] == "yok"
    assert len(sayac) == 1


def test_approvals_kurgu_kilidi_hesabi_hata_verirse_alan_yok(slug, monkeypatch):
    import _kapi

    def bozuk(_film):
        raise OSError("okunamadi")
    monkeypatch.setattr(_kapi, "picture_lock_durumu", bozuk)
    r = client.get(f"/api/projects/{slug}/approvals")
    assert r.status_code == 200
    assert "picture_lock" not in r.json()

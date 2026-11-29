"""Dailies sahne bolme: harici klip parcalara ayrilir, yonetmen parcalari planlara atar (otomatik atama yok)."""
import csv
import json
import shutil

import pytest
from fastapi.testclient import TestClient

from gui.backend.app import app
from gui.backend.routes import take_split as split_route
from gui.backend.tests.film_root import ORDER_FILM, ROOT

client = TestClient(app)
BASE = f"/api/projects/{ORDER_FILM}/dailies"
FILM = (ROOT / ORDER_FILM).resolve()
BOLME = FILM / "04_cekim" / "harici_bolme"
TAKES = FILM / "04_cekim" / "takes"
CSV = FILM / "04_cekim" / "take-log.csv"
VIDEO = b"\x00" * 512


@pytest.fixture(autouse=True)
def _temiz(tmp_path, monkeypatch):
    monkeypatch.setenv("SINEMA_TRASH_DIR", str(tmp_path / "cop"))
    yedek = CSV.read_bytes() if CSV.exists() else None
    onceki = {p.name for p in TAKES.iterdir()} if TAKES.exists() else set()
    shutil.rmtree(BOLME, ignore_errors=True)
    CSV.unlink(missing_ok=True)                    # baska testlerin biraktigi gunluk bu testleri etkilemesin
    yield
    shutil.rmtree(BOLME, ignore_errors=True)
    if TAKES.exists():
        for p in TAKES.iterdir():
            if p.name not in onceki:
                p.unlink()
    if yedek is None:
        CSV.unlink(missing_ok=True)
    else:
        CSV.write_bytes(yedek)


def _sahte_bolme(monkeypatch, parca_sayisi=3, kod=0):
    """`sinema.py kare split` yerine: cikti klasorune parca dosyalarini ve parcalar.json'u yazar."""
    cagrilar = []

    async def run_capture(subcommand, args, timeout=120.0):
        cagrilar.append((subcommand, list(args)))
        if subcommand != "kare":
            return 0, "", ""
        if kod:
            return kod, "", "split failed: video suresi okunamadi"
        klasor = split_route.Path(args[args.index("-o") + 1])
        klasor.mkdir(parents=True, exist_ok=True)
        parcalar = []
        for n in range(1, parca_sayisi + 1):
            (klasor / f"parca_{n:02d}.mp4").write_bytes(VIDEO)
            parcalar.append({"sira": n, "bas": (n - 1) * 4.0, "son": n * 4.0, "sure": 4.0, "dosya": f"parca_{n:02d}.mp4"})
        (klasor / "parcalar.json").write_text(json.dumps({"kaynak": "kaynak.mp4", "parcalar": parcalar}), encoding="utf-8")
        return 0, json.dumps({"parcalar": parcalar}), ""
    monkeypatch.setattr(split_route.runner, "run_capture", run_capture)
    return cagrilar


def _bol(monkeypatch, **kw):
    cagrilar = _sahte_bolme(monkeypatch, **kw)
    r = client.post(f"{BASE}/split-take?source=higgsfield", content=VIDEO,
                    headers={"Content-Type": "application/octet-stream"})
    return r, cagrilar


def _satirlar():
    with CSV.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def test_bolme_parcalari_bekleme_klasorune_yazar_ve_take_eklemez(monkeypatch):
    onceki = len(_satirlar()) if CSV.exists() else 0
    r, cagrilar = _bol(monkeypatch)
    assert r.status_code == 200
    parti = r.json()["parti"]
    assert parti["source"] == "higgsfield" and len(parti["parcalar"]) == 3
    assert cagrilar[0][0] == "kare" and cagrilar[0][1][0] == "split"
    p1 = parti["parcalar"][0]
    assert p1["rel_path"] == f"04_cekim/harici_bolme/{parti['parti']}/parca_01.mp4" and (FILM / p1["rel_path"]).exists()
    assert (len(_satirlar()) if CSV.exists() else 0) == onceki            # atama yonetmenin: hicbir take eklenmedi
    assert client.get(f"{BASE}/split-batches").json()["partiler"][0]["parti"] == parti["parti"]


def test_bolme_basarisizsa_bekleme_klasoru_birakmaz(monkeypatch):
    r, _ = _bol(monkeypatch, kod=1)
    assert r.status_code == 400 and "okunamadi" in r.json()["detail"]
    assert not BOLME.exists() or not any(BOLME.iterdir())


def test_bos_ya_da_gecersiz_yukleme_reddedilir(monkeypatch):
    cagrilar = _sahte_bolme(monkeypatch)
    r = client.post(f"{BASE}/split-take", content=b"x", headers={"Content-Type": "application/octet-stream"})
    assert r.status_code == 422 and cagrilar == []


def test_atama_parcayi_plana_yedek_take_olarak_ekler(monkeypatch):
    r, _ = _bol(monkeypatch)
    parti = r.json()["parti"]["parti"]
    r = client.post(f"{BASE}/split-batches/{parti}/assign",
                    json={"atamalar": [{"dosya": "parca_01.mp4", "shot_id": "sc01_sh01"},
                                       {"dosya": "parca_03.mp4", "shot_id": "sc01_sh02"}]})
    assert r.status_code == 200
    body = r.json()
    assert len(body["eklenen"]) == 2 and "dailies" in body
    yeni = [s for s in _satirlar() if s["take"] in body["eklenen"]]
    assert [(s["shot"], s["katman"], s["karar"], s["prompt_hash"]) for s in yeni] == [
        ("sc01_sh01", "harici", "YEDEK", "higgsfield"), ("sc01_sh02", "harici", "YEDEK", "higgsfield")]
    assert all((TAKES / f"{t}.mp4").exists() for t in body["eklenen"])
    kalan = body["partiler"][0]["parcalar"]
    assert [p["dosya"] for p in kalan] == ["parca_02.mp4"]                 # atanmayan parca bekliyor


def test_son_parca_da_atayinca_parti_kapanir(monkeypatch):
    r, _ = _bol(monkeypatch, parca_sayisi=1)
    parti = r.json()["parti"]["parti"]
    r = client.post(f"{BASE}/split-batches/{parti}/assign", json={"atamalar": [{"dosya": "parca_01.mp4", "shot_id": "sc01_sh01"}]})
    assert r.status_code == 200 and r.json()["partiler"] == []
    assert not (BOLME / parti).exists()


@pytest.mark.parametrize("atama", [
    {"dosya": "../../take-log.csv", "shot_id": "sc01_sh01"},
    {"dosya": "kaynak.mp4", "shot_id": "sc01_sh01"},
    {"dosya": "parca_01.mp4", "shot_id": "../x"},
    {"dosya": "parca_09.mp4", "shot_id": "sc01_sh01"},
])
def test_gecersiz_atama_hicbir_seyi_tasimaz(monkeypatch, atama):
    r, _ = _bol(monkeypatch)
    parti = r.json()["parti"]["parti"]
    r = client.post(f"{BASE}/split-batches/{parti}/assign",
                    json={"atamalar": [{"dosya": "parca_02.mp4", "shot_id": "sc01_sh01"}, atama]})
    assert r.status_code in (404, 422)
    assert (BOLME / parti / "parca_02.mp4").exists()                       # gecerli atama da uygulanmadi: ya hep ya hic


def test_ayni_parca_iki_kez_atanamaz(monkeypatch):
    r, _ = _bol(monkeypatch)
    parti = r.json()["parti"]["parti"]
    r = client.post(f"{BASE}/split-batches/{parti}/assign",
                    json={"atamalar": [{"dosya": "parca_01.mp4", "shot_id": "sc01_sh01"},
                                       {"dosya": "parca_01.mp4", "shot_id": "sc01_sh02"}]})
    assert r.status_code == 422


def test_parti_silme_cop_sepetine_tasir(monkeypatch, tmp_path):
    r, _ = _bol(monkeypatch)
    parti = r.json()["parti"]["parti"]
    r = client.delete(f"{BASE}/split-batches/{parti}")
    assert r.status_code == 200 and r.json()["partiler"] == []
    assert not (BOLME / parti).exists()
    tasinan = list((tmp_path / "cop").iterdir())
    assert len(tasinan) == 1 and (tasinan[0] / "parca_01.mp4").exists()    # kalici silme yok


@pytest.mark.parametrize("parti", ["2026112a_101010", "20261129_1", "x" * 15])
def test_gecersiz_parti_kimligi_reddedilir(parti):
    assert client.delete(f"{BASE}/split-batches/{parti}").status_code in (404, 422)


def test_atama_var_olan_gunlugun_kendi_sutun_sirasina_yazar(monkeypatch):
    # Eski filmlerin take-log.csv basligi farkli: sabit sutun sirasiyla yazilirsa butun degerler kayar.
    CSV.parent.mkdir(parents=True, exist_ok=True)
    CSV.write_text("take,shot,katman,karar,not\neski_take,sc01_sh01,final,SECILDI,\n", encoding="utf-8")
    r, _ = _bol(monkeypatch, parca_sayisi=1)
    parti = r.json()["parti"]["parti"]
    r = client.post(f"{BASE}/split-batches/{parti}/assign", json={"atamalar": [{"dosya": "parca_01.mp4", "shot_id": "sc01_sh02"}]})
    assert r.status_code == 200
    satirlar = _satirlar()
    assert list(satirlar[0].keys()) == ["take", "shot", "katman", "karar", "not"]
    assert (satirlar[1]["take"], satirlar[1]["shot"], satirlar[1]["katman"], satirlar[1]["karar"]) == (
        r.json()["eklenen"][0], "sc01_sh02", "harici", "YEDEK")

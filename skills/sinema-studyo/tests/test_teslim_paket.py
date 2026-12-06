"""teslim paket: secilen ogeler 08_teslim/paket-<tarih>/ altina KOPYALANIR + manifest.json (sha256, boyut, kaynak).
Zorunlu ogeler (master, lisans raporu) eksikse ya da lisans kapisi gecilmemisse paket kurulmaz."""
import hashlib
import json

import pytest

import teslim


def _film(tmp_path, h3=False, kabul=True, kritik=False):
    f = tmp_path / "film"
    (f / "03_previz").mkdir(parents=True)
    (f / "08_teslim" / "masters").mkdir(parents=True)
    (f / "08_teslim" / "altyazi").mkdir(parents=True)
    (f / "06_ses" / "stems").mkdir(parents=True)
    sl = {"film": "film", "territory": ["TR"], "h3_lisans_kabul": kabul,
          "shots": [{"id": "sc01_sh01", "engine": "h3" if h3 else "kod"}]}
    (f / "03_previz" / "shotlist.json").write_text(json.dumps(sl), encoding="utf-8")
    (f / "08_teslim" / "masters" / "film_1080p_LOOK0.mp4").write_bytes(b"master-video")
    (f / "08_teslim" / "LICENSE_REPORT.md").write_text(
        "# Lisans\n## 2. Uyarilar\n" + ("- KRITIK: ses klonlama izni yok\n" if kritik else "- Kritik lisans engeli gorulmedi.\n"),
        encoding="utf-8")
    (f / "08_teslim" / "rights.json").write_text("{}", encoding="utf-8")
    (f / "08_teslim" / "altyazi" / "film.tr.srt").write_text("1\n00:00:00,000 --> 00:00:01,000\nMerhaba\n", encoding="utf-8")
    (f / "06_ses" / "stems" / "DX.wav").write_bytes(b"RIFFdx")
    return f


@pytest.fixture(autouse=True)
def kapilar_sahte(monkeypatch):
    monkeypatch.setattr(teslim, "_kapilar_raporu", lambda film: {"hazir": True, "durum": "ok"})
    monkeypatch.setattr(teslim, "_master_medya_sorunu", lambda film, master: None)


def test_liste_ogeleri_var_yok_ve_zorunlu(tmp_path):
    film = _film(tmp_path)
    durum = teslim.liste(film)
    ogeler = {o["id"]: o for o in durum["ogeler"]}
    assert ogeler["master"]["zorunlu"] is True and ogeler["master"]["var"] is True
    assert ogeler["master"]["dosyalar"] == ["08_teslim/masters/film_1080p_LOOK0.mp4"]
    assert ogeler["lisans_raporu"]["zorunlu"] is True and ogeler["lisans_raporu"]["var"] is True
    assert ogeler["afis"]["var"] is False and ogeler["afis"]["zorunlu"] is False
    assert ogeler["kapilar_raporu"]["var"] is True  # paket aninda uretilir
    assert durum["hazir"] is True and durum["engeller"] == []


def test_paket_kopyalar_manifest_yazar_kaynagi_tasimaz(tmp_path):
    film = _film(tmp_path)
    sonuc = teslim.paket(film, ["altyazilar", "stemler", "kapilar_raporu"], tarih="2026-12-05")
    paket = film / "08_teslim" / "paket-2026-12-05"
    assert sonuc["paket"] == "08_teslim/paket-2026-12-05"
    assert (film / "08_teslim" / "masters" / "film_1080p_LOOK0.mp4").read_bytes() == b"master-video"
    assert (paket / "master" / "film_1080p_LOOK0.mp4").read_bytes() == b"master-video"
    assert (paket / "stemler" / "DX.wav").is_file() and (paket / "altyazilar" / "film.tr.srt").is_file()
    assert json.loads((paket / "kapilar_raporu" / "kapilar_raporu.json").read_text(encoding="utf-8"))["hazir"] is True
    manifest = json.loads((paket / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["ogeler"] == ["master", "lisans_raporu", "altyazilar", "stemler", "kapilar_raporu"]
    kayit = next(d for d in manifest["dosyalar"] if d["yol"] == "master/film_1080p_LOOK0.mp4")
    assert kayit == {"oge": "master", "yol": "master/film_1080p_LOOK0.mp4", "kaynak": "08_teslim/masters/film_1080p_LOOK0.mp4",
                     "boyut": len(b"master-video"), "sha256": hashlib.sha256(b"master-video").hexdigest()}
    assert {d["yol"] for d in manifest["dosyalar"]} >= {"lisans_raporu/LICENSE_REPORT.md", "lisans_raporu/rights.json"}
    kapi = next(d for d in manifest["dosyalar"] if d["oge"] == "kapilar_raporu")
    assert kapi["kaynak"] is None and len(kapi["sha256"]) == 64


def test_ayni_gun_ikinci_paket_ayri_klasor(tmp_path):
    film = _film(tmp_path)
    teslim.paket(film, [], tarih="2026-12-05")
    assert teslim.paket(film, [], tarih="2026-12-05")["paket"] == "08_teslim/paket-2026-12-05-2"


def test_secili_ama_bos_oge_uyari_olur(tmp_path):
    film = _film(tmp_path)
    sonuc = teslim.paket(film, ["afis"], tarih="2026-12-05")
    assert any("afis" in u for u in sonuc["uyarilar"])


def test_eksik_master_hata_kodu_ve_paket_yok(tmp_path, capsys):
    film = _film(tmp_path)
    (film / "08_teslim" / "masters" / "film_1080p_LOOK0.mp4").unlink()
    with pytest.raises(SystemExit) as e:
        teslim.paket(film, [], tarih="2026-12-05")
    assert e.value.code == teslim.KOD_EKSIK_ZORUNLU
    assert "master" in capsys.readouterr().err
    assert not (film / "08_teslim" / "paket-2026-12-05").exists()


def test_eksik_lisans_raporu_hata(tmp_path):
    film = _film(tmp_path)
    (film / "08_teslim" / "LICENSE_REPORT.md").unlink()
    with pytest.raises(SystemExit) as e:
        teslim.paket(film, [], tarih="2026-12-05")
    assert e.value.code == teslim.KOD_EKSIK_ZORUNLU


def test_h3_lisans_kabul_yoksa_paket_kurulmaz(tmp_path, capsys):
    film = _film(tmp_path, h3=True, kabul=False)
    assert teslim.liste(film)["hazir"] is False
    with pytest.raises(SystemExit) as e:
        teslim.paket(film, [], tarih="2026-12-05")
    assert e.value.code == teslim.KOD_LISANS
    assert "h3_lisans_kabul" in capsys.readouterr().err
    assert not (film / "08_teslim" / "paket-2026-12-05").exists()


def test_h3_kullanilmiyorsa_kabul_aranmaz(tmp_path):
    film = _film(tmp_path, h3=False, kabul=False)
    assert teslim.liste(film)["hazir"] is True


def test_lisans_raporunda_kritik_varsa_paket_kurulmaz(tmp_path):
    film = _film(tmp_path, kritik=True)
    with pytest.raises(SystemExit) as e:
        teslim.paket(film, [], tarih="2026-12-05")
    assert e.value.code == teslim.KOD_LISANS


def test_bilinmeyen_oge_hata(tmp_path):
    film = _film(tmp_path)
    with pytest.raises(SystemExit):
        teslim.paket(film, ["yok"], tarih="2026-12-05")

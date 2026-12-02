"""Faz 2 / Task 1: dinamik kod sablon manifest kayit defteri testleri."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _kod_manifest


def test_yerlesik_sablonlar_eksiksiz_ve_gpu_bayrakli():
    liste = _kod_manifest.sablonlari_listele()
    by_id = {x["id"]: x for x in liste}
    assert set(by_id) == {"pafta", "baslik", "veri", "jenerik", "mimari", "sahne3d"}
    assert by_id["mimari"]["gpu"] is True and by_id["mimari"]["kategori"] == "3d"
    assert by_id["sahne3d"]["gpu"] is True and by_id["sahne3d"]["kategori"] == "3d"
    for k in ("pafta", "baslik", "veri", "jenerik"):
        assert by_id[k]["gpu"] is False and by_id[k]["kategori"] == "2d"
        assert by_id[k]["kaynak"] == "yerlesik"


def test_proje_ozel_manifest_kesfi_ve_bozuk_manifest_atlama(tmp_path):
    film = tmp_path / "f"
    tdir = film / "03_previz" / "kod" / "templates"
    (tdir / "harita").mkdir(parents=True)
    (tdir / "harita" / "manifest.json").write_text(json.dumps({
        "id": "harita",
        "ad": "Uydu Harita",
        "kategori": "2d",
        "gpu": False,
        "aciklama": "Lokasyon ve rota bindirmesi",
    }), encoding="utf-8")
    (tdir / "bozuk").mkdir(parents=True)
    (tdir / "bozuk" / "manifest.json").write_text("{bozuk json", encoding="utf-8")
    (tdir / "eksik").mkdir(parents=True)
    (tdir / "eksik" / "manifest.json").write_text(json.dumps({"ad": "Id yok"}), encoding="utf-8")

    liste = _kod_manifest.sablonlari_listele(film)
    by_id = {x["id"]: x for x in liste}
    assert "harita" in by_id
    assert by_id["harita"]["kaynak"] == "proje"
    assert by_id["harita"]["ad"] == "Uydu Harita"
    assert "bozuk" not in by_id and "eksik" not in by_id
    assert len(by_id) == 7

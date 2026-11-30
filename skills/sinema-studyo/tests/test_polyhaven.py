"""sinema-studyo _polyhaven.py (Poly Haven CC0 API istemcisi) birim testleri.

Hicbir test canli ag cagrisi yapmaz; tum HTTP ve indirme islemleri mock/stub ile calisir.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
import urllib.request

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _ortak  # noqa: E402
import _polyhaven  # noqa: E402


ORNEK_HDRI_KATALOG = {
    "kloofendal_48d_partly_cloudy": {
        "name": "Kloofendal 48d Partly Cloudy",
        "download_count": 420000,
        "categories": ["skies", "outdoor", "partly cloudy"],
        "tags": ["sky", "clouds", "afternoon"],
    },
    "venice_sunset": {
        "name": "Venice Sunset Harbor",
        "download_count": 510000,
        "categories": ["outdoor", "sunset", "urban"],
        "tags": ["water", "golden hour", "harbor"],
    },
    "studio_small_09": {
        "name": "Studio Small 09",
        "download_count": 510000,
        "categories": ["studio", "indoor"],
        "tags": ["softbox", "neutral", "product"],
    },
    "moonless_golf": {
        "name": "Moonless Golf Course",
        "download_count": 85000,
        "categories": ["night", "outdoor"],
        "tags": ["stars", "dark", "moonless"],
    },
}


# ---- arama (ara) ----
def test_ara_endpoint_siralama_ve_sema():
    istenen_urller = []

    def sahte_fetch(url):
        istenen_urller.append(url)
        return ORNEK_HDRI_KATALOG

    sonuc = _polyhaven.ara(tur="hdri", limit=10, fetch=sahte_fetch)
    assert istenen_urller == ["https://api.polyhaven.com/assets?t=hdris"]
    assert len(sonuc) == 4
    # indirme_sayisi azalan, esitlikte id artan: studio_small_09 (510k) < venice_sunset (510k)
    assert [x["id"] for x in sonuc] == [
        "studio_small_09",
        "venice_sunset",
        "kloofendal_48d_partly_cloudy",
        "moonless_golf",
    ]
    ilk = sonuc[0]
    assert set(ilk.keys()) == {"id", "ad", "tur", "kategoriler", "etiketler", "indirme_sayisi", "url"}
    assert ilk["tur"] == "hdri"
    assert ilk["ad"] == "Studio Small 09"
    assert ilk["indirme_sayisi"] == 510000
    assert ilk["url"] == "https://polyhaven.com/a/studio_small_09"


def test_ara_tur_esleme_texture_ve_model():
    urller = []

    def sahte_fetch(url):
        urller.append(url)
        return {"brick_wall_01": {"name": "Brick Wall", "download_count": 100, "categories": ["brick"], "tags": ["wall"]}}

    r_tex = _polyhaven.ara(tur="texture", fetch=sahte_fetch)
    r_mod = _polyhaven.ara(tur="models", fetch=sahte_fetch)
    assert urller == [
        "https://api.polyhaven.com/assets?t=textures",
        "https://api.polyhaven.com/assets?t=models",
    ]
    assert r_tex[0]["tur"] == "texture"
    assert r_mod[0]["tur"] == "model"


def test_ara_sorgu_ve_kategori_suzgeci_ve_limit():
    # id eslesmesi
    r1 = _polyhaven.ara(tur="hdri", sorgu="kloofendal", fetch=lambda _u: ORNEK_HDRI_KATALOG)
    assert [x["id"] for x in r1] == ["kloofendal_48d_partly_cloudy"]

    # ad eslesmesi (buyuk/kucuk harf duyarsiz)
    r2 = _polyhaven.ara(tur="hdri", sorgu="HARBOR", fetch=lambda _u: ORNEK_HDRI_KATALOG)
    assert [x["id"] for x in r2] == ["venice_sunset"]

    # etiket eslesmesi
    r3 = _polyhaven.ara(tur="hdri", sorgu="softbox", fetch=lambda _u: ORNEK_HDRI_KATALOG)
    assert [x["id"] for x in r3] == ["studio_small_09"]

    # kategori eslesmesi (sorgu ile)
    r4 = _polyhaven.ara(tur="hdri", sorgu="partly", fetch=lambda _u: ORNEK_HDRI_KATALOG)
    assert [x["id"] for x in r4] == ["kloofendal_48d_partly_cloudy"]

    # kategori parametresi + limit
    r5 = _polyhaven.ara(tur="hdri", kategori="OUTDOOR", limit=2, fetch=lambda _u: ORNEK_HDRI_KATALOG)
    assert [x["id"] for x in r5] == ["venice_sunset", "kloofendal_48d_partly_cloudy"]

    # kategori + sorgu birlikte
    r6 = _polyhaven.ara(tur="hdri", sorgu="stars", kategori="outdoor", fetch=lambda _u: ORNEK_HDRI_KATALOG)
    assert [x["id"] for x in r6] == ["moonless_golf"]


def test_ara_bytes_ve_str_fetch_destegi():
    payload = json.dumps(ORNEK_HDRI_KATALOG)
    assert len(_polyhaven.ara(tur="hdri", fetch=lambda _u: payload.encode("utf-8"))) == 4
    assert len(_polyhaven.ara(tur="hdri", fetch=lambda _u: payload)) == 4


def test_ara_user_agent_basligi_gonderilir(monkeypatch):
    yakalanan = {}

    class _SahteResp:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def read(self):
            return json.dumps(ORNEK_HDRI_KATALOG).encode("utf-8")

    def sahte_urlopen(req, timeout=None):
        yakalanan["url"] = req.full_url
        yakalanan["ua"] = req.get_header("User-agent")
        yakalanan["timeout"] = timeout
        return _SahteResp()

    monkeypatch.setattr(urllib.request, "urlopen", sahte_urlopen)
    sonuc = _polyhaven.ara(tur="hdri", limit=1)
    assert len(sonuc) == 1
    assert yakalanan["url"] == "https://api.polyhaven.com/assets?t=hdris"
    assert yakalanan["ua"] == "FilmFactory/3.0"


def test_ara_gecersiz_tur_ve_bozuk_json():
    with pytest.raises(ValueError):
        _polyhaven.ara(tur="video", fetch=lambda _u: {})

    with pytest.raises(_polyhaven.PolyHavenHatasi):
        _polyhaven.ara(tur="hdri", fetch=lambda _u: "{bozuk")


# ---- dosya URL cozumleme (dosya_url_bul) ----
def test_dosya_url_bul_hdri_exr_onceligi_ve_hdr_yedegi():
    files_exr_ve_hdr = {
        "hdri": {
            "2k": {
                "exr": {"url": "https://dl.polyhaven.org/file/ph-assets/HDRIs/exr/2k/venice_2k.exr", "size": 9000, "md5": "abc"},
                "hdr": {"url": "https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/2k/venice_2k.hdr", "size": 4500, "md5": "def"},
            }
        }
    }
    bilgi = _polyhaven.dosya_url_bul("venice_sunset", tur="hdri", cozunurluk="2k", fetch=lambda _u: files_exr_ve_hdr)
    assert bilgi["format"] == "exr"
    assert bilgi["cozunurluk"] == "2k"
    assert bilgi["dosya_adi"] == "venice_2k.exr"
    assert bilgi["url"].endswith("venice_2k.exr")
    assert bilgi["boyut"] == 9000

    # exr yoksa hdr secilir
    files_sadece_hdr = {
        "hdri": {
            "1k": {
                "hdr": {"url": "https://dl.polyhaven.org/file/ph-assets/HDRIs/hdr/1k/venice_1k.hdr", "size": 2100},
            }
        }
    }
    bilgi2 = _polyhaven.dosya_url_bul("venice_sunset", tur="hdri", cozunurluk="2k", fetch=lambda _u: files_sadece_hdr)
    assert bilgi2["format"] == "hdr"
    assert bilgi2["cozunurluk"] == "1k"
    assert bilgi2["dosya_adi"] == "venice_1k.hdr"


def test_dosya_url_bul_model_gltf_ve_glb():
    files_gltf = {
        "gltf": {
            "2k": {
                "gltf": {"url": "https://dl.polyhaven.org/file/ph-assets/Models/gltf/2k/chair_01/chair_01_2k.gltf", "size": 12000}
            }
        }
    }
    r1 = _polyhaven.dosya_url_bul("chair_01", tur="model", cozunurluk="2k", fetch=lambda _u: files_gltf)
    assert r1["format"] == "gltf"
    assert r1["dosya_adi"] == "chair_01_2k.gltf"

    files_glb = {
        "gltf": {
            "2k": {
                "glb": {"url": "https://dl.polyhaven.org/file/ph-assets/Models/gltf/2k/chair_01/chair_01_2k.glb", "size": 15000}
            }
        }
    }
    r2 = _polyhaven.dosya_url_bul("chair_01", tur="model", cozunurluk="2k", fetch=lambda _u: files_glb)
    assert r2["format"] == "glb"
    assert r2["dosya_adi"] == "chair_01_2k.glb"


def test_dosya_url_bul_texture_diffuse_blend_gltf():
    files_diff = {
        "Diffuse": {
            "2k": {
                "jpg": {"url": "https://dl.polyhaven.org/file/ph-assets/Textures/jpg/2k/brick/brick_diff_2k.jpg", "size": 3000},
                "png": {"url": "https://dl.polyhaven.org/file/ph-assets/Textures/png/2k/brick/brick_diff_2k.png", "size": 7000},
            }
        }
    }
    r1 = _polyhaven.dosya_url_bul("brick_01", tur="texture", cozunurluk="2k", fetch=lambda _u: files_diff)
    assert r1["format"] == "png"
    assert r1["dosya_adi"] == "brick_diff_2k.png"

    files_blend = {
        "blend": {
            "2k": {
                "blend": {"url": "https://dl.polyhaven.org/file/ph-assets/Textures/blend/2k/brick/brick_2k.blend", "size": 8000}
            }
        }
    }
    r2 = _polyhaven.dosya_url_bul("brick_01", tur="texture", cozunurluk="2k", fetch=lambda _u: files_blend)
    assert r2["format"] == "blend"
    assert r2["dosya_adi"] == "brick_2k.blend"

    files_gltf = {
        "gltf": {
            "2k": {
                "gltf": {"url": "https://dl.polyhaven.org/file/ph-assets/Textures/gltf/2k/brick/brick_2k.gltf", "size": 6000}
            }
        }
    }
    r3 = _polyhaven.dosya_url_bul("brick_01", tur="texture", cozunurluk="2k", fetch=lambda _u: files_gltf)
    assert r3["format"] == "gltf"
    assert r3["dosya_adi"] == "brick_2k.gltf"


def test_dosya_url_bul_dosya_yoksa_hata():
    with pytest.raises(_polyhaven.PolyHavenHatasi):
        _polyhaven.dosya_url_bul("bos_varlik", tur="hdri", cozunurluk="2k", fetch=lambda _u: {})


# ---- indirme, path traversal korumasi ve rights.json CC0 kaydi ----
@pytest.mark.parametrize(
    "kotu_id",
    [
        "../gizli",
        "../../etc/passwd",
        "a/b",
        "a\\b",
        "..",
        ".",
        "foo..bar",
        "foo\x00bar",
        "",
        "   ",
        " venice_sunset ",
        "-baslangic_tire",
    ],
)
def test_path_traversal_ve_gecersiz_asset_id_engellenir(tmp_path, kotu_id):
    film = tmp_path / "ornek-film"
    film.mkdir()
    cagrildi = []

    def patlayan_fetch(url):
        cagrildi.append(url)
        return {}

    with pytest.raises(ValueError):
        _polyhaven.dosya_url_bul(kotu_id, tur="hdri", fetch=patlayan_fetch)

    with pytest.raises(ValueError):
        _polyhaven.indir(film, kotu_id, tur="hdri", fetch=patlayan_fetch, indirici=patlayan_fetch)

    assert cagrildi == []
    assert not (film / "08_teslim" / "rights.json").exists()
    assert not (film / "rights.json").exists()


def test_indir_dosyayi_kaydeder_ve_rights_json_cc0_islenir(tmp_path):
    film = tmp_path / "kalyon-film"
    film.mkdir()

    # Mevcut rights.json icindeki diger alanlarin korundugunu dogrula
    (film / "08_teslim").mkdir()
    _ortak.json_yaz(film / "08_teslim" / "rights.json", {"music": [{"file": "tema.wav"}], "stock": []})

    files_yanit = {
        "hdri": {
            "2k": {
                "exr": {
                    "url": "https://dl.polyhaven.org/file/ph-assets/HDRIs/exr/2k/venice_sunset_2k.exr",
                    "size": 12,
                }
            }
        }
    }
    indirilen_urller = []

    def sahte_indirici(url):
        indirilen_urller.append(url)
        return b"EXR_BINARY_1"

    sonuc = _polyhaven.indir(
        film,
        "venice_sunset",
        tur="hdri",
        cozunurluk="2k",
        fetch=lambda _u: files_yanit,
        indirici=sahte_indirici,
    )

    beklenen_yol = film / "01_bible" / "referans" / "polyhaven" / "hdri" / "venice_sunset" / "venice_sunset_2k.exr"
    assert beklenen_yol.exists()
    assert beklenen_yol.read_bytes() == b"EXR_BINARY_1"
    assert indirilen_urller == ["https://dl.polyhaven.org/file/ph-assets/HDRIs/exr/2k/venice_sunset_2k.exr"]
    assert sonuc["local_path"] == "01_bible/referans/polyhaven/hdri/venice_sunset/venice_sunset_2k.exr"
    assert sonuc["license"] == "CC0 1.0"
    assert sonuc["commercial_ok"] is True

    rights = _ortak.json_oku(film / "08_teslim" / "rights.json")
    assert rights["music"] == [{"file": "tema.wav"}]
    assert len(rights["stock"]) == 1
    kayit = rights["stock"][0]
    assert kayit["id"] == "venice_sunset"
    assert kayit["source"] == "Poly Haven"
    assert kayit["license"] == "CC0 1.0"
    assert kayit["url"] == "https://polyhaven.com/a/venice_sunset"
    assert kayit["local_path"] == "01_bible/referans/polyhaven/hdri/venice_sunset/venice_sunset_2k.exr"
    assert kayit["commercial_ok"] is True
    assert kayit["downloaded_at"].endswith("Z")
    assert kayit["file"] == kayit["local_path"]
    assert not (film / "rights.json").exists()  # eski konum (film koku) artik yazilmaz

    # Ayni asset tekrar indirildiginde cift kayit acmaz, mevcut kaydi gunceller
    _polyhaven.indir(
        film,
        "venice_sunset",
        tur="hdri",
        cozunurluk="2k",
        fetch=lambda _u: files_yanit,
        indirici=lambda _u: b"EXR_BINARY_V2",
    )
    assert beklenen_yol.read_bytes() == b"EXR_BINARY_V2"
    rights2 = _ortak.json_oku(film / "08_teslim" / "rights.json")
    assert len(rights2["stock"]) == 1

    # Farkli bir model indirildiginde listeye eklenir
    model_files = {
        "gltf": {
            "2k": {
                "glb": {
                    "url": "https://dl.polyhaven.org/file/ph-assets/Models/gltf/2k/lantern_01/lantern_01_2k.glb",
                    "size": 8,
                }
            }
        }
    }
    sonuc_m = _polyhaven.indir(
        film,
        "lantern_01",
        tur="model",
        cozunurluk="2k",
        fetch=lambda _u: model_files,
        indirici=lambda _u: b"GLB_DATA",
    )
    model_yol = film / "01_bible" / "referans" / "polyhaven" / "model" / "lantern_01" / "lantern_01_2k.glb"
    assert model_yol.exists()
    assert sonuc_m["local_path"] == "01_bible/referans/polyhaven/model/lantern_01/lantern_01_2k.glb"
    rights3 = _ortak.json_oku(film / "08_teslim" / "rights.json")
    assert [a["id"] for a in rights3["stock"]] == ["venice_sunset", "lantern_01"]

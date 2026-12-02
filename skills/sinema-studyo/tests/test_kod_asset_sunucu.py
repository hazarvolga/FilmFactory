"""Faz 3 / Task 1: yerel loopback HTTP GLB asset stream sunucusu testleri."""
import sys
import urllib.error
import urllib.request
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _kod_asset_sunucu
import _kod_sahne3d


def test_asset_sunucu_serves_whitelisted_file_and_blocks_traversal(tmp_path):
    glb = tmp_path / "gemi.glb"
    glb.write_bytes(b"glTF\x02\x00\x00\x00FAKE")
    gizli = tmp_path / "gizli.txt"
    gizli.write_text("secret", encoding="utf-8")

    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with _kod_asset_sunucu.YerelAssetSunucu() as srv:
        url = srv.kaydet(glb)
        assert url.startswith("http://127.0.0.1:")
        with opener.open(url, timeout=3) as r:
            assert r.status == 200
            assert r.read() == b"glTF\x02\x00\x00\x00FAKE"
            assert r.headers.get("Access-Control-Allow-Origin") == "*"

        # Kayitli olmayan dosya veya path traversal -> 404
        base = url.rsplit("/", 1)[0]
        with pytest.raises(urllib.error.HTTPError) as exc:
            opener.open(f"{base}/../gizli.txt", timeout=3)
        assert exc.value.code == 404


def test_sahne3d_uses_asset_url_when_server_provided(tmp_path):
    film = tmp_path / "f"
    glb_dir = film / "01_bible" / "referans" / "nesne" / "_glb"
    glb_dir.mkdir(parents=True)
    glb = glb_dir / "kalyon.glb"
    glb.write_bytes(b"glTF\x02\x00\x00\x00STREAMDATA")

    with _kod_asset_sunucu.YerelAssetSunucu() as srv:
        html = _kod_sahne3d.html_uret(
            {"id": "sh01", "duration_s": 2.0, "purpose": "kalyon"},
            film, 1280, 720, 24, asset_sunucu=srv,
        )
        assert "http://127.0.0.1:" in html
        assert '"glb_b64": ""' in html or '"glb_b64": null' in html
        assert "loader.load(" in html

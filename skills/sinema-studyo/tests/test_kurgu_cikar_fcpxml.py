"""Task 6: kurgu_cikar.fcpxml_yaz lane=1 overlay katmani testleri."""
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import kurgu_cikar


def _ornek_olay(tmp_path: Path, giris: int = 12, cikis: int = 60, overlay: dict | None = None):
    vid = tmp_path / "sh01__kod__s1.mp4"
    vid.write_bytes(b"fake")
    o = {
        "yol": vid,
        "giris": giris,
        "cikis": cikis,
        "meta": {"w": 1920, "h": 1080, "kare": 120, "ses": False, "kanal": 0},
    }
    if overlay is not None:
        o["overlay"] = overlay
    return o


def test_fcpxml_yaz_emits_overlay_on_lane_1_with_trimmed_offset(tmp_path):
    ov_path = tmp_path / "000001.png"
    ov_path.write_bytes(b"png")
    olaylar = [_ornek_olay(tmp_path, giris=12, cikis=60)]
    out = tmp_path / "out.fcpxml"

    kurgu_cikar.fcpxml_yaz(
        out,
        "Demo",
        24,
        (1920, 1080),
        olaylar,
        overlays=[{"olay_index": 0, "yol": ov_path, "ad": "sh01_overlay", "kare": 48}],
    )
    root = ET.fromstring(out.read_text(encoding="utf-8"))
    spine_clip = root.find(".//spine/asset-clip")
    assert spine_clip is not None
    ov_clip = spine_clip.find("asset-clip[@lane='1']")
    assert ov_clip is not None
    assert ov_clip.attrib["offset"] == "12/24s"
    assert ov_clip.attrib["duration"] == "48/24s"
    assert ov_clip.attrib["name"] == "sh01_overlay"
    ref_id = ov_clip.attrib["ref"]
    asset = root.find(f".//resources/asset[@id='{ref_id}']")
    assert asset is not None and asset.attrib["hasVideo"] == "1"


def test_fcpxml_yaz_reads_inline_olay_overlay_and_stays_backwards_compatible(tmp_path):
    ov_path = tmp_path / "sh01_ov.png"
    ov_path.write_bytes(b"png")

    out_plain = tmp_path / "plain.fcpxml"
    kurgu_cikar.fcpxml_yaz(out_plain, "Demo", 24, (1920, 1080), [_ornek_olay(tmp_path)])
    root_plain = ET.fromstring(out_plain.read_text(encoding="utf-8"))
    assert root_plain.find(".//asset-clip[@lane='1']") is None

    out_inline = tmp_path / "inline.fcpxml"
    kurgu_cikar.fcpxml_yaz(
        out_inline,
        "Demo",
        24,
        (1920, 1080),
        [_ornek_olay(tmp_path, giris=6, cikis=30, overlay={"yol": ov_path, "kare": 24})],
    )
    root_inline = ET.fromstring(out_inline.read_text(encoding="utf-8"))
    ov_clip = root_inline.find(".//spine/asset-clip/asset-clip[@lane='1']")
    assert ov_clip is not None
    assert ov_clip.attrib["offset"] == "6/24s"
    assert ov_clip.attrib["duration"] == "24/24s"


def test_fcpxml_yaz_resolves_overlay_directory_to_file_uri_and_reads_kare_sayisi(tmp_path):
    ov_dir = tmp_path / "sh01"
    ov_dir.mkdir()
    first_png = ov_dir / "000001.png"
    first_png.write_bytes(b"png")

    out = tmp_path / "dir_ov.fcpxml"
    kurgu_cikar.fcpxml_yaz(
        out,
        "Demo",
        24,
        (1920, 1080),
        [_ornek_olay(tmp_path, giris=0, cikis=48, overlay={"tur": "sekans", "yol": ov_dir, "kare_sayisi": 36})],
    )
    root = ET.fromstring(out.read_text(encoding="utf-8"))
    ov_clip = root.find(".//spine/asset-clip/asset-clip[@lane='1']")
    assert ov_clip is not None
    assert ov_clip.attrib["duration"] == "36/24s"
    asset = root.find(f".//resources/asset[@id='{ov_clip.attrib['ref']}']")
    assert asset is not None
    assert asset.attrib["src"].endswith("000001.png")

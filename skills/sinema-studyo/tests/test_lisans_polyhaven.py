"""lisans_raporu.py: Poly Haven (stock) kayitlari 08_teslim/rights.json'dan rapora girer (P0-5)."""
import json
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))

import _ortak  # noqa: E402
import _polyhaven  # noqa: E402


def _film(tmp_path):
    film = tmp_path / "lisans-film"
    (film / "03_previz").mkdir(parents=True)
    (film / "03_previz" / "shotlist.json").write_text(
        json.dumps({"film": "Lisans", "territory": "TR", "shots": []}), encoding="utf-8")
    return film


def test_polyhaven_import_lisans_raporunda_gorunur(tmp_path):
    film = _film(tmp_path)
    files = {"hdri": {"2k": {"exr": {"url": "https://dl.polyhaven.org/x/venice_sunset_2k.exr", "size": 3}}}}
    _polyhaven.indir(film, "venice_sunset", tur="hdri", cozunurluk="2k",
                     fetch=lambda _u: files, indirici=lambda _u: b"EXR")
    sonuc = subprocess.run(
        [sys.executable, str(SCRIPTS / "lisans_raporu.py"), str(film)],
        capture_output=True, text=True)
    assert sonuc.returncode == 0, sonuc.stderr
    rapor = (film / "08_teslim" / "LICENSE_REPORT.md").read_text(encoding="utf-8")
    assert "Stok Medya (Poly Haven CC0 dahil) (1)" in rapor
    assert "venice_sunset" in rapor and "CC0 1.0" in rapor and "Poly Haven" in rapor


def test_sema_tek_kaynak_sabitleri():
    assert _ortak.HAKLAR_STOK_ALANI in _ortak.HAKLAR_ALANLARI
    assert _ortak.HAKLAR_YOLU == ("08_teslim", "rights.json")

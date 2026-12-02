"""P0-4/A3 + A5: kapilar gercek film yerlesimini (amat-v2) bulur; Poly Haven haklari lisans maddesinde sayilir."""
import json
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from test_uretim_kapilari import _master_uret, _wav_uret  # noqa: E402
import mix  # noqa: E402
import _ortak  # noqa: E402
import _polyhaven  # noqa: E402
import _uretim_kapilari  # noqa: E402


def _amat_benzeri(tmp_path: Path) -> Path:
    """amat-v2 yerlesimi: continuity kokte, mix 06_ses/mix/, teslim masters/ + 4k/ alt klasorlerinde."""
    film = tmp_path / "amat"
    for d in ("01_bible", "04_cekim", "05_kurgu", "06_ses/mix", "08_teslim/masters", "08_teslim/4k", "08_teslim/sosyal"):
        (film / d).mkdir(parents=True)
    (film / "continuity.json").write_text(json.dumps({"characters": {"a": {}}}), encoding="utf-8")
    (film / "06_ses" / "mix" / "mix.json").write_text(
        json.dumps({"sure": None, "katmanlar": []}), encoding="utf-8")
    (film / "08_teslim" / "rights.json").write_text(
        json.dumps({k: [] for k in _ortak.HAKLAR_ALANLARI}), encoding="utf-8")
    return film


def _madde(rapor, kapi, madde_id):
    return next(m for m in rapor[kapi]["maddeler"] if m["id"] == madde_id)


def test_gercek_yerlesim_continuity_mix_ok(tmp_path):
    film = _amat_benzeri(tmp_path)
    wav = film / "06_ses/mix/mix-v1.wav"
    _wav_uret(wav)
    mix.cmd_measure(SimpleNamespace(file=str(wav)))
    rapor = _uretim_kapilari.dort_kapi_raporu(film)
    assert _madde(rapor, "production_gate", "sureklilik")["durum"] == "ok"
    assert _madde(rapor, "editorial_gate", "ses_miks")["durum"] == "ok"


def test_eski_yanlis_yerler_uyari_verir(tmp_path):
    film = _amat_benzeri(tmp_path)
    (film / "continuity.json").rename(film / "01_bible" / "continuity.json")
    (film / "06_ses" / "mix" / "mix.json").rename(film / "06_ses" / "mix.json")
    (film / "06_ses" / "mix").rmdir()
    rapor = _uretim_kapilari.dort_kapi_raporu(film)
    assert _madde(rapor, "production_gate", "sureklilik")["durum"] == "uyari"
    assert _madde(rapor, "editorial_gate", "ses_miks")["durum"] == "uyari"


def test_teslim_alt_klasorlerde_rglob(tmp_path):
    film = _amat_benzeri(tmp_path)
    assert _madde(_uretim_kapilari.dort_kapi_raporu(film), "editorial_gate", "teslim_master")["durum"] == "uyari"
    wav = film / "06_ses/mix/mix-v1.wav"
    _wav_uret(wav)
    _master_uret(film / "08_teslim/4k/amat_4k.mov", wav)
    _master_uret(film / "08_teslim/masters/amat.mp4", wav)
    m = _madde(_uretim_kapilari.dort_kapi_raporu(film), "editorial_gate", "teslim_master")
    assert m["durum"] == "ok" and "2" in m["detay"]


def test_polyhaven_varligi_lisans_maddesinde_sayilir(tmp_path):
    film = _amat_benzeri(tmp_path)
    files = {"hdri": {"2k": {"exr": {"url": "https://dl.polyhaven.org/x/venice_sunset_2k.exr", "size": 3}}}}
    _polyhaven.indir(film, "venice_sunset", tur="hdri", cozunurluk="2k",
                     fetch=lambda _u: files, indirici=lambda _u: b"EXR")
    m = _madde(_uretim_kapilari.dort_kapi_raporu(film), "editorial_gate", "lisans_raporu")
    assert m["durum"] == "ok"
    assert "Poly Haven" in m["detay"] and "1" in m["detay"]

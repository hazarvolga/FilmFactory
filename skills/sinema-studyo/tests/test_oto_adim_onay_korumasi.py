"""Pilot `adim --onayla` tuzagi: yonetmen sozu (--not) ya da acik `otomatik_onay` olmadan sinopsis/senaryo ONAYLANMAZ.
GUI'nin "Otomatik ilerle" dugmesi `onayla: true` gonderse bile yonetmen onayi uydurulmaz."""
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import oto  # noqa: E402
from test_oto import _mock_runner_for, _seed_film  # noqa: E402


def _onay_cagrilari(calls):
    return [a for k, a in calls if k == "hikaye" and a and a[0] == "onayla"]


def _sinopsis_hazir_film(tmp_path):
    film = _seed_film(tmp_path)
    run, calls = _mock_runner_for(film)
    oto.adim(film, onayla=False, calistir=run)        # yalniz taslak
    calls.clear()
    return film, run, calls


def test_hazir_sinopsis_onayla_true_tek_basina_onaylamaz(tmp_path):
    film, run, calls = _sinopsis_hazir_film(tmp_path)
    rc, r = oto.adim(film, onayla=True, calistir=run)           # --not yok, otomatik_onay yok
    assert rc == 0
    assert _onay_cagrilari(calls) == []
    sin = next(x for x in r["adimlar"] if x["id"] == "sinopsis")
    assert sin["durum"] == "hazir" and sin["kaynak"] != "otomatik"
    assert any("yonetmen" in u.lower() for u in r["uyarilar"])


def test_yonetmen_sozu_varsa_onay_yonetmen_kaynakli_kaydedilir(tmp_path):
    film, run, calls = _sinopsis_hazir_film(tmp_path)
    rc, r = oto.adim(film, onayla=True, not_="Evet, sinopsisi onaylıyorum.", calistir=run)
    assert rc == 0
    onay = _onay_cagrilari(calls)[0]
    assert onay[onay.index("--kaynak") + 1] == "yonetmen"
    assert next(x for x in r["adimlar"] if x["id"] == "sinopsis")["kaynak"] == "yonetmen"


def test_acik_otomatik_onay_izni_eski_davranisi_korur(tmp_path):
    film, run, calls = _sinopsis_hazir_film(tmp_path)
    rc, _ = oto.adim(film, onayla=True, otomatik_onay=True, calistir=run)
    assert rc == 0
    onay = _onay_cagrilari(calls)[0]
    assert onay[onay.index("--kaynak") + 1] == "otomatik"


def test_senaryo_bekliyorken_onayla_true_taslak_uretir_ama_onaylamaz(tmp_path):
    film = _seed_film(tmp_path)
    run, calls = _mock_runner_for(film)
    oto.adim(film, onayla=False, calistir=run)            # sinopsis taslak
    oto.adim(film, onayla=True, not_="onay", calistir=run)  # sinopsis + sahneler
    calls.clear()
    hedef = next(x for x in oto.durum_hesapla(film)["adimlar"] if x["durum"] != "tamam")
    assert hedef["id"] == "senaryo"
    oto.adim(film, onayla=True, calistir=run)
    assert not [a for a in _onay_cagrilari(calls) if a[2] == "senaryo"]


def test_dry_run_da_onay_komutu_planlamaz(tmp_path):
    film, run, _ = _sinopsis_hazir_film(tmp_path)
    rc, r = oto.adim(film, onayla=True, dry_run=True, calistir=run)
    assert rc == 0
    assert not [x for x in r.get("calistirilan", []) if x["komut"][:2] == ["hikaye", "onayla"]]


def test_cli_otomatik_onay_bayragi_taninir():
    import subprocess
    cikti = subprocess.run([sys.executable, str(SCRIPTS_DIR / "oto.py"), "adim", "--help"], capture_output=True, text=True).stdout
    assert "--otomatik-onay" in cikti

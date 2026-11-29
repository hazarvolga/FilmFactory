"""Pilot Durak 1: referans onizlemelerinden sonra yonetmen gozden gecirene kadar durur (amat-v2, 29.11.2026: yanlis referanslarla
keyframe uretimine GPU harcandi). Ikinci baslatma = yonetmenin 'devam' demesi. Kapatmak icin config oto.referans_duraklat=false."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import oto  # noqa: E402
from test_oto import _mock_runner_for, _seed_film  # noqa: E402


def _kare_komutlari(calls):
    return [c for c in calls if c[0] == "gorsel" and c[1][0] == "kare"]


def test_referanslardan_sonra_keyframe_oncesi_durur(tmp_path):
    film = _seed_film(tmp_path)
    run, calls = _mock_runner_for(film)
    rc, rapor = oto.baslat(film, durak=1, calistir=run)
    assert rc == 0
    assert rapor["durum"] == "duraklatildi"
    assert _kare_komutlari(calls) == []
    kimlik = next(x for x in rapor["adimlar"] if x["id"] == "referanslar")
    assert kimlik["durum"] == "tamam"
    assert "referans" in " ".join(rapor.get("uyarilar") or []).lower()
    assert json.loads((film / "oto.json").read_text(encoding="utf-8")).get("referans_bekliyor") is True


def test_ikinci_baslatma_yonetmen_devam_dedi_keyframe_uretir(tmp_path):
    film = _seed_film(tmp_path)
    run, calls = _mock_runner_for(film)
    oto.baslat(film, durak=1, calistir=run)
    rc, rapor = oto.baslat(film, durak=1, calistir=run)
    assert rc == 0 and rapor["durum"] == "tamam"
    assert len(_kare_komutlari(calls)) == 1
    kayit = json.loads((film / "oto.json").read_text(encoding="utf-8"))
    assert kayit["referans_onay"]["kaynak"] == "yonetmen"
    assert "referans_bekliyor" not in kayit


def test_onay_verildikten_sonra_tekrar_durmaz(tmp_path):
    film = _seed_film(tmp_path)
    run, calls = _mock_runner_for(film)
    oto.baslat(film, durak=1, calistir=run)
    oto.baslat(film, durak=1, calistir=run)
    rc, rapor = oto.baslat(film, durak=1, calistir=run)
    assert rc == 0 and rapor["durum"] == "tamam"


def test_config_ile_kapatilirsa_eski_tam_otomatik_akis_kalir(tmp_path):
    film = _seed_film(tmp_path)
    run, calls = _mock_runner_for(film)
    rc, rapor = oto.baslat(film, durak=1, calistir=run, referans_duraklat=False)
    assert rc == 0 and rapor["durum"] == "tamam"
    assert len(_kare_komutlari(calls)) == 1


def test_varsayilan_ayar_duraklatmayi_acik_tutar():
    import _ortak
    assert _ortak.VARSAYILAN["referans_duraklat"] is True

"""2.6 gorunumleri: storyboard hucresi, durum asamasi 4 kaniti (GPU, model ve ag gerektirmez)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import durum  # noqa: E402
import onay  # noqa: E402
import storyboard  # noqa: E402
from yardimci import DARBE, _film26, _kartla  # noqa: E402


def test_storyboard_hucresi_kartin_asil_an_cumlesini_tasir():
    metin = storyboard.hucre_metni({"id": "a", "size": "CU", "niyet": {"asil_an": "çekiç çiviye iner"}})
    assert "çekiç çiviye iner" in metin


def test_karti_olmayan_plan_hucresi_eski_metni_korur():
    plan = {"id": "a", "size": "CU", "purpose": "amaç"}
    assert storyboard.hucre_metni(plan) == storyboard.hucre_metni({**plan, "niyet": None})
    assert storyboard.hucre_metni(plan) == "CU\namaç"


def test_durum_previz_kaniti_niyet_sayisini_gosterir(tmp_path):
    film = _film26(tmp_path, shots=["a", "b"])
    _kartla(film, "a", DARBE)
    assert onay.ver_niyet(film, "a", "evet") == ""
    kanit = dict((a[0], a[2]) for a in durum.tara(film)[0])["4 Previz"]
    assert "niyet 1/2" in kanit


def test_onay_liste_insan_okur_cikti_niyet_satirini_gosterir(tmp_path, capsys):
    import argparse
    film = _film26(tmp_path, shots=["a"])
    onay.k_liste(argparse.Namespace(film=str(film), json=False))
    cikti = capsys.readouterr().out
    assert "UYARI (engel degil) niyet" in cikti and "niyet karti yok: a" in cikti


def test_kapinin_niyet_komut_ipucu_gercek_ayristiriciyla_ayrisir(tmp_path):
    import re
    import _kapi
    import niyet
    sorun = _kapi.kesilemez_sorunu(_darbe_filmi_isaretsiz(tmp_path), [
        {"shot": "a", "take": "t1", "giris": 0, "cikis": 24}], 24)
    ipucu = re.search(r"'niyet ([^']+)'", sorun).group(1)
    argv = ipucu.replace("<film>", "film").replace("N", "5").split()
    assert argv[0] == "an" and niyet._parser().parse_args(argv).shot == "a"


def _darbe_filmi_isaretsiz(tmp_path):
    film = _film26(tmp_path, shots=["a"])
    _kartla(film, "a", DARBE)
    return film

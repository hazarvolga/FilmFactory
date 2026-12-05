"""Faz 1.3 inceleme minor: YEDEK isaretli gurultu RED'leri cekim cikis kodu 5 sayimina girmez; oto/pilot bunu hata
degil uyariyla gecer ve dailies'e varir."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import cekim_kuyrugu as ck  # noqa: E402
import oto  # noqa: E402


def test_yalniz_yedekli_red_cikis_0_uyari():
    kod, mesaj = ck.kosu_sonu(red=0, yedek=2)
    assert kod == 0 and "YEDEK" in mesaj and "2" in mesaj


def test_gercek_red_cikis_5():
    assert ck.kosu_sonu(red=1, yedek=3)[0] == 5
    assert ck.kosu_sonu(red=0, yedek=0) == (0, "")


def _log(tmp_path, govde):
    f = tmp_path / "film"
    (f / "04_cekim").mkdir(parents=True)
    (f / "04_cekim" / "take-log.csv").write_text("shot,katman,kapi,gurultu,take,karar,not,hata_sinifi\n" + govde,
                                                encoding="utf-8")
    return f


def test_oto_yedek_uyarisi_secilmemis_planlar_icin(tmp_path):
    film = _log(tmp_path, "sc01_sh01,taslak,RED,2.1,sc01_sh01__a,YEDEK,,gurultu\n"
                          "sc01_sh02,taslak,RED,2.0,sc01_sh02__a,YEDEK,,gurultu\n"
                          "sc01_sh02,taslak,GECTI,0.4,sc01_sh02__b,SECILDI,,\n")
    uyarilar = oto._yedek_uyarilari(film)
    assert len(uyarilar) == 1 and "sc01_sh01" in uyarilar[0] and "sc01_sh02" not in uyarilar[0]


def test_oto_yedek_yoksa_uyari_yok(tmp_path):
    assert oto._yedek_uyarilari(_log(tmp_path, "sc01_sh01,taslak,GECTI,0.4,sc01_sh01__a,,,\n")) == []

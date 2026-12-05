"""Faz 1 inceleme minor: dailies oto-secim HATA ve durduruldu (yarim take) satirlarini aday saymaz."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import oto  # noqa: E402

BASLIK = "shot,katman,kapi,gurultu,take,karar,not,hata_sinifi\n"


def _log(tmp_path, satirlar):
    f = tmp_path / "film"
    (f / "04_cekim").mkdir(parents=True)
    (f / "04_cekim" / "take-log.csv").write_text(BASLIK + "".join(satirlar), encoding="utf-8")
    return f


def _kararlar(film):
    import csv
    with (film / "04_cekim" / "take-log.csv").open(newline="", encoding="utf-8") as fh:
        return {r["take"]: r["karar"] for r in csv.DictReader(fh)}


def test_hata_ve_durduruldu_satirlari_secilmez(tmp_path):
    film = _log(tmp_path, [
        "sc01_sh01,taslak,HATA,0.1,sc01_sh01__a,,durduruldu,durduruldu\n",
        "sc01_sh01,taslak,GECTI,0.9,sc01_sh01__b,,,\n",
        "sc01_sh02,taslak,HATA,0.0,sc01_sh02__a,,,\n",
        "sc01_sh03,taslak,GECTI,0.0,sc01_sh03__a,,durduruldu,durduruldu\n",
    ])
    assert oto._dailies_oto_sec(film) == 1
    k = _kararlar(film)
    assert k["sc01_sh01__b"] == "SECILDI" and k["sc01_sh01__a"] == ""
    assert k["sc01_sh02__a"] == "" and k["sc01_sh03__a"] == ""

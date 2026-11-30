"""F23: planlara baglanan kimlikler senaryo sahne kartlarinin bos alanlarina yayilir (plan listesi girdisi)."""
import json
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _senaryo  # noqa: E402


def _film(tmp_path, sahneler, hikaye=None):
    (tmp_path / "02_senaryo").mkdir()
    (tmp_path / "02_senaryo" / "senaryo.json").write_text(json.dumps({"sahneler": sahneler}), encoding="utf-8")
    if hikaye is not None:
        (tmp_path / "02_senaryo" / "hikaye.json").write_text(json.dumps(hikaye), encoding="utf-8")
    return tmp_path


def _sahne(i, planlar, **alanlar):
    return {"id": f"s{i:02d}", "mekan": "", "saat": "", "karakterler": [], "planlar": planlar, **alanlar}


BAGLAR = [{"shot": "sc01_sh01", "location": "galata", "time": "gece", "characters": ["marangoz"]},
          {"shot": "sc01_sh02", "location": "", "time": "", "characters": ["marangoz", "reis"]}]


def test_bos_alanlar_planlardan_doldurulur(tmp_path):
    film = _film(tmp_path, [_sahne(1, ["sc01_sh01", "sc01_sh02"])])
    assert _senaryo.kimlikleri_sahnelere_yay(film, BAGLAR) == ["s01"]
    s = _senaryo.yukle(film)["sahneler"][0]
    assert (s["mekan"], s["saat"], s["karakterler"]) == ("galata", "gece", ["marangoz", "reis"])


def test_yonetmenin_dolu_alanina_dokunmaz(tmp_path):
    film = _film(tmp_path, [_sahne(1, ["sc01_sh01"], mekan="elle_mekan", karakterler=["elle"])])
    _senaryo.kimlikleri_sahnelere_yay(film, BAGLAR)
    s = _senaryo.yukle(film)["sahneler"][0]
    assert s["mekan"] == "elle_mekan" and s["karakterler"] == ["elle"] and s["saat"] == "gece"


def test_onayli_senaryoya_dokunmaz(tmp_path):
    film = _film(tmp_path, [_sahne(1, ["sc01_sh01"])], hikaye={"senaryo": {"onay": {"not": "tamam"}}})
    assert _senaryo.kimlikleri_sahnelere_yay(film, BAGLAR) == []
    assert _senaryo.yukle(film)["sahneler"][0]["mekan"] == ""


def test_baglanmayan_sahne_degismez_ve_yedek_alinir(tmp_path):
    film = _film(tmp_path, [_sahne(1, ["sc01_sh01"]), _sahne(2, ["sc09_sh01"])])
    assert _senaryo.kimlikleri_sahnelere_yay(film, BAGLAR) == ["s01"]
    assert _senaryo.yukle(film)["sahneler"][1]["mekan"] == ""
    assert _senaryo.yedekler(_senaryo.yol(film))

"""gorsel kare: kareleri niyet kartindan uretme (sahne kurulumu ve varsayilan secim). GPU yok."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import gorsel  # noqa: E402


def test_baslangic_sahnesi_start_state_ile_kurulur():
    s = {"size": "Close-up", "start_state": "the hammer raised at the peak of the swing", "action": "x"}
    assert "raised at the peak" in gorsel.kare_sahnesi(s, "baslangic")


def test_baslangic_sahnesi_hareket_ve_eylem_icermez():
    s = {"size": "Close-up", "move": "push-in", "start_state": "a raised hammer", "action": "swings"}
    sahne = gorsel.kare_sahnesi(s, "baslangic")
    assert "camera" not in sahne and "swings" not in sahne


def test_bitis_sahnesi_end_prompt_ile_kurulur():
    assert "firm contact" in gorsel.kare_sahnesi({"size": "Close-up", "end_prompt": "the hammer in firm contact"}, "bitis")


def test_karti_olmayan_planda_sahne_eski_bicimde_kalir():
    s = {"size": "Wide shot", "angle": "low", "action": "a slow walk"}
    assert gorsel.kare_sahnesi(s, "baslangic") == "Wide shot, low, a slow walk"


def test_end_prompt_olmayan_planda_bitis_istenirse_hata():
    with pytest.raises(SystemExit):
        gorsel.kare_sahnesi({"id": "a", "size": "Wide shot"}, "bitis")


def test_varsayilan_hangi_darbe_kartinda_ikisi():
    assert gorsel.varsayilan_hangi({"niyet": {"plan_turu": "darbe"}}) == "ikisi"


def test_varsayilan_hangi_duragan_kartinda_baslangic():
    assert gorsel.varsayilan_hangi({"niyet": {"plan_turu": "duragan"}}) == "baslangic"


def test_varsayilan_hangi_kartsiz_planda_baslangic():
    assert gorsel.varsayilan_hangi({"id": "a"}) == "baslangic"


def test_kare_dry_run_ikisi_baslangic_ve_bitis_adaylarini_yazar(tmp_path, capsys):
    from yardimci import _film
    film = _film(tmp_path, shots=["sc01_sh01"])
    plan = {"id": "sc01_sh01", "size": "Close-up", "start_state": "a raised hammer",
            "end_prompt": "the hammer on the nail", "niyet": {"plan_turu": "darbe"}}
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": [plan]}), encoding="utf-8")
    a = gorsel.argparse.Namespace(film=str(film), shot="sc01_sh01", aday=1, seed=7, mod="foto", dry_run=True, hangi="ikisi")
    gorsel.k_kare(a)
    cikti = capsys.readouterr().out
    assert "sc01_sh01__ref__s7.png" in cikti and "sc01_sh01__ref__s7__bitis.png" in cikti
    assert "end_keyframe" in cikti


def test_ikisi_bitis_istemi_yoksa_hic_kare_uretmeden_durur(tmp_path, capsys):
    from yardimci import _film
    film = _film(tmp_path, shots=["sc01_sh01"])
    plan = {"id": "sc01_sh01", "size": "Close-up", "start_state": "a raised hammer", "niyet": {"plan_turu": "darbe"}}
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": [plan]}), encoding="utf-8")
    a = gorsel.argparse.Namespace(film=str(film), shot="sc01_sh01", aday=3, seed=7, mod="foto", dry_run=True, hangi="ikisi")
    with pytest.raises(SystemExit):
        gorsel.k_kare(a)
    assert "keyframe adayi" not in capsys.readouterr().out


def test_varsayilan_hangi_bilinmeyen_turde_baslangic():
    assert gorsel.varsayilan_hangi({"niyet": {"plan_turu": "uydurma"}}) == "baslangic"


def test_kartli_planda_bitis_istemi_yoksa_niyet_duzelt_onerilir(capsys):
    with pytest.raises(SystemExit):
        gorsel.kare_sahnesi({"id": "a", "niyet": {"plan_turu": "darbe"}}, "bitis")
    hata = capsys.readouterr().err
    assert "niyet duzelt" in hata and "niyet yaz" not in hata


def test_bitis_karesi_isik_yer_zaman_ve_atmosferi_tasir():
    s = {"size": "Medium shot", "end_prompt": "the city skyline", "location": "kitchen by the window",
         "time": "early morning", "lighting": "soft grey overcast daylight", "mood": "quiet, rainy morning"}
    sahne = gorsel.kare_sahnesi(s, "bitis")
    for parca in ("the city skyline", "kitchen by the window", "early morning", "soft grey overcast", "rainy morning"):
        assert parca in sahne


def test_baslangic_ve_bitis_ayni_baglami_paylasir():
    ortak = {"size": "Medium shot", "lighting": "soft grey light", "time": "dawn"}
    bas = gorsel.kare_sahnesi({**ortak, "start_state": "foggy glass"}, "baslangic")
    bit = gorsel.kare_sahnesi({**ortak, "end_prompt": "clear skyline"}, "bitis")
    assert bas.endswith("dawn, soft grey light") and bit.endswith("dawn, soft grey light")


def test_eski_light_alani_yedek_olarak_okunur():
    assert "warm lamp" in gorsel.kare_sahnesi({"end_prompt": "x", "light": "warm lamp"}, "bitis")

"""Oz-denetim ikinci turu (2026-12-05 Gece Limani bulgusu): ilk deneme semaya uyup yalniz 'ayrinti' gibi yumusak kuraldan
dustugunde model ikinci turda Avoid maddelerini donguyle tekrarlayip token sinirina carpiyordu; iyi ilk deneme atiliyor,
plan eski kurucuya dusuyordu. Model cagrisi her testte sahtedir; canli film verisine dokunulmaz."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _prompt_denetim as pd  # noqa: E402
import _prompt_zengin as pz  # noqa: E402
from test_prompt_zengin import BOLUMLER, _film, _yanit  # noqa: E402

INCE = {**BOLUMLER, "environment": "A dark hold with crates."}          # yalniz 'ayrinti' duser
ZINCIR = {**BOLUMLER, "subject_action": "The figure stands, then turns, then finally runs away."}   # sert: tek_eylem


def _kurallar(b):
    return [h["kural"] for h in pd.oz_denetim(b)]


def test_fikstur_yalniz_yumusak_ve_sert_kurali_dusurur():
    assert _kurallar(INCE) == ["ayrinti"]
    assert "tek_eylem" in _kurallar(ZINCIR)


def test_ikinci_tur_istegi_tekrar_cezasi_tasir_ilk_tur_tasimaz(tmp_path):
    film = _film(tmp_path)
    yanitlar, govdeler = [_yanit(INCE), _yanit()], []
    pz.uret(film, "sc01_sh01", gonder=lambda g: govdeler.append(g) or yanitlar.pop(0))
    assert "frequency_penalty" not in govdeler[0]
    assert govdeler[1]["frequency_penalty"] > 0


def test_ikinci_tur_kesilirse_yumusak_hatali_ilk_deneme_kullanilir(tmp_path):
    film = _film(tmp_path)
    yanitlar = [_yanit(INCE), _yanit(bitis="length"), _yanit(bitis="length")]
    k = pz.uret(film, "sc01_sh01", gonder=lambda g: yanitlar.pop(0))
    assert "A dark hold with crates." in k["metin"]
    assert k["oz_denetim"]["ilk_tur_hatalari"] == ["ayrinti"]
    assert any("ilk deneme kullanıldı" in u for u in k["uyarilar"])


def test_ikinci_turda_yalniz_yumusak_hata_kalirsa_kayit_uyariyla_yazilir(tmp_path):
    film = _film(tmp_path)
    k = pz.uret(film, "sc01_sh01", gonder=lambda g: _yanit(INCE))
    assert k["metin"] and k["kaynak"] == "model"
    assert any("ayrıntı yetersiz" in u for u in k["uyarilar"])


def test_sert_hatadan_sonra_kesilme_yine_502(tmp_path):
    film = _film(tmp_path)
    yanitlar = [_yanit(ZINCIR), _yanit(bitis="length"), _yanit(bitis="length")]
    with pytest.raises(pz.ZenginPromptHatasi) as e:
        pz.uret(film, "sc01_sh01", gonder=lambda g: yanitlar.pop(0))
    assert e.value.kod == 502


def test_sert_hata_iki_turda_da_kalirsa_422_kurucuya_doner(tmp_path):
    film = _film(tmp_path)
    with pytest.raises(pz.OzDenetimHatasi) as e:
        pz.uret(film, "sc01_sh01", gonder=lambda g: _yanit(ZINCIR))
    assert e.value.kod == 422


# ---------------------------------------------------------------- kesik yanittan kurtarma (Avoid dongusu)

def _kesik_avoid(dongu: str) -> str:
    """Tum bolumler tam, Avoid maddeleri gercek maddelerden sonra donguye girip yarida kesilmis ham yanit."""
    tam = {k: v for k, v in BOLUMLER.items() if k not in ("avoid", "subject_etiket", "environment_etiket")}
    govde = json.dumps(tam, ensure_ascii=False)[:-1]
    return govde + ', "avoid": "' + BOLUMLER["avoid"].rstrip(".") + ", " + dongu


def test_avoid_dongusunde_kesilen_yanit_kurtarilir_tekrarlar_atilir(tmp_path):
    film = _film(tmp_path)
    ham = _kesik_avoid("no file name, no file path, " * 60 + "no file na")
    k = pz.uret(film, "sc01_sh01", gonder=lambda g: _yanit(ham=ham, bitis="length"))
    avoid = k["bolumler"]["avoid"]
    assert "No glowing eyes" in avoid and avoid.count("no file name") == 1 and "no file na," not in avoid
    assert len([m for m in avoid.split(",") if m.strip()]) <= pz.AVOID_EN_FAZLA_MADDE
    assert any("kesildi" in u and "kurtarıldı" in u for u in k["uyarilar"])


def test_dejenere_tekrarli_madde_atilir(tmp_path):
    film = _film(tmp_path)
    ham = _kesik_avoid("no modern boat mechanical mechanical mechanical screen, " * 40)
    k = pz.uret(film, "sc01_sh01", gonder=lambda g: _yanit(ham=ham, bitis="length"))
    assert "mechanical mechanical" not in k["bolumler"]["avoid"]


def test_avoid_disinda_kesilen_yanit_kurtarilmaz(tmp_path):
    film = _film(tmp_path)
    ham = json.dumps({"kadraj": BOLUMLER["kadraj"]})[:-1] + ', "subject_action": "A hidden figure behind cr'
    with pytest.raises(pz.ZenginPromptHatasi) as e:
        pz.uret(film, "sc01_sh01", gonder=lambda g: _yanit(ham=ham, bitis="length"))
    assert e.value.kod == 502

"""Zengin prompt ayrinti duzeyi: iki ornek cift (few-shot), ayrinti oz-denetimi ve kilitli lens/en-boy."""
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _isik_cevirici  # noqa: E402
import _prompt_denetim as pd  # noqa: E402
import _prompt_zengin as pz  # noqa: E402
from test_prompt_zengin import BOLUMLER, PLAN, _film, _plan, _yanit  # noqa: E402

REF = Path(__file__).resolve().parent.parent / "references"
FIX = Path(__file__).resolve().parent / "fixtures"


def _ornekler():
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(REF.glob("prompt-ornek-*.json"))]


def _gemini():
    b = pz.bolumlere_ayir((FIX / "gemini_amat_prompt.md").read_text(encoding="utf-8"))
    b["end_state"] = next(c for c in re.split(r"(?<=\.)\s+", b["camera_motion"]) if "narrowing" in c)
    return b


def _kurallar(hatalar):
    return {h["kural"] for h in hatalar}


def _mesaj(hatalar, kural):
    return next(h["mesaj"] for h in hatalar if h["kural"] == kural)


# ---------------------------------------------------------------- ayrinti oz-denetimi

def test_gemini_olcut_promptu_ayrinti_kurallarini_da_gecer():
    assert pd.oz_denetim(_gemini()) == []


def test_gercek_model_ciktisi_ayrinti_ve_avoid_kuralindan_duser():
    b = json.loads((FIX / "qwen_gercek_deneme_bolumler.json").read_text(encoding="utf-8"))
    hatalar = pd.oz_denetim(b)
    assert {"ayrinti", "avoid_ozel"} <= _kurallar(hatalar)
    assert "subject_action" in _mesaj(hatalar, "ayrinti")


def test_tek_cumlelik_ozne_duser():
    b = _gemini()
    b["subject_action"] = re.sub(r"\.\s+", ", ", b["subject_action"].rstrip(".")) + "."
    hatalar = pd.oz_denetim(b)
    assert "ayrinti" in _kurallar(hatalar) and "subject_action" in _mesaj(hatalar, "ayrinti")


def test_gorunur_ayrintisi_olmayan_ozne_duser():
    b = _gemini()
    b["subject_action"] = (
        "A mysterious presence waits patiently within the deep darkness of the old ship, unseen and silent, while the "
        "long night continues around everything in the quiet hold. The presence remains unknown and threatening for a "
        "long moment as the slow ship rolls on the black sea under distant stars and nothing else happens anywhere nearby "
        "at all tonight.")
    hatalar = pd.oz_denetim(b)
    assert "ayrinti" in _kurallar(hatalar) and "visible detail" in _mesaj(hatalar, "ayrinti")


def test_kisa_bolum_hangi_bolum_oldugunu_ve_esigi_soyler():
    b = {**_gemini(), "environment": "A dark ship hold."}
    m = _mesaj(pd.oz_denetim(b), "ayrinti")
    assert "environment" in m and str(pd.AYRINTI_ESIKLERI["environment"][0]) in m


def test_avoid_alti_maddeden_azsa_duser():
    b = {**_gemini(), "avoid": "no glowing eyes, no monster face, no watermark, no text"}
    assert "avoid_ozel" in _kurallar(pd.oz_denetim(b))


def test_avoid_genel_maddelerle_dolarsa_duser():
    b = {**_gemini(), "avoid": "no watermark, no text, no subtitles, no logos, no anatomy failure, no anachronism, no wrong light"}
    hatalar = pd.oz_denetim(b)
    assert "avoid_ozel" in _kurallar(hatalar) and "specific" in _mesaj(hatalar, "avoid_ozel")


def test_ayrinti_hatasi_geri_bildirim_turunu_calistirir(tmp_path):
    film = _film(tmp_path)
    zayif = json.loads((FIX / "qwen_gercek_deneme_bolumler.json").read_text(encoding="utf-8"))
    yanitlar = iter([_yanit({k: v for k, v in zayif.items() if k != "aciklama"}), _yanit()])
    istekler = []

    def gonder(g):
        istekler.append(g)
        return next(yanitlar)

    k = pz.uret(film, "sc01_sh01", gonder=gonder)
    assert len(istekler) == 2 and k["kaynak"] == "model"
    assert "subject_action" in istekler[1]["messages"][-1]["content"]


# ---------------------------------------------------------------- ornek ciftler (few-shot)

def test_iki_farkli_turde_ornek_var():
    ornekler = _ornekler()
    assert len(ornekler) == 2
    gece, gunduz = ornekler[0]["girdi"], ornekler[1]["girdi"]
    assert gece["REGISTERED"]["characters"] and not gunduz["REGISTERED"]["characters"]
    assert gece["REGISTERED"]["location"]["id"] != gunduz["REGISTERED"]["location"]["id"]
    assert any(set("ğüşıöçİ") & set(o["girdi"]["PLAN"]["action"]) for o in ornekler)       # Turkce eylem


@pytest.mark.parametrize("sira", [0, 1])
def test_ornek_ciktisi_studyo_kurallarina_uyar(sira):
    ornek = _ornekler()[sira]
    cikti = ornek["cikti"]
    assert set(cikti) == {*pz.BOLUM_ANAHTARLARI, *pz.ETIKET_ANAHTARLARI}
    assert pd.oz_denetim(cikti) == []
    for k in pz.BOLUM_ANAHTARLARI:
        v = cikti[k]
        assert "—" not in v and "–" not in v and not re.search(r"\b\d{3,5}\s?K\b", v)
        if k != "avoid":
            assert pz.renk_temizle(v)[1] == [] and _isik_cevirici.yasakli_terim_tara(v) == []
    if not ornek["girdi"]["REGISTERED"]["characters"]:
        assert not any(pz._insan_var(cikti[k]) for k in ("kadraj", "subject_action", "environment", "camera_motion"))


def test_istem_ornekleri_kopyalama_uyarisiyla_mesaj_cifti_olarak_verir(tmp_path):
    film = _film(tmp_path)
    girdi = pz.girdi_kur(film, _plan(film))
    mesajlar = pz._govde("m", girdi)["messages"]
    assert [m["role"] for m in mesajlar] == ["system", "user", "assistant", "user", "assistant", "user"]
    ornekler = _ornekler()
    assert [json.loads(mesajlar[i]["content"]) for i in (2, 4)] == [o["cikti"] for o in ornekler]
    assert "do not copy" in mesajlar[0]["content"].lower() and "do not copy" in mesajlar[1]["content"].lower()
    assert mesajlar[-1]["content"] == pz._istem(girdi)


def test_ornekler_kod_icinde_gomulu_degil():
    kaynak = (Path(pz.__file__)).read_text(encoding="utf-8")
    assert "Lone Limestone Well" not in kaynak and "Shadowed Watcher Behind the Slit" not in kaynak


# ---------------------------------------------------------------- kilitli lens ve en-boy

def _lensli_uret(film, kadraj):
    return pz.uret(film, "sc01_sh01", gonder=lambda g: _yanit({**BOLUMLER, "kadraj": kadraj}))


KADRAJ_50 = ("Close-up pushing slowly into an extreme close-up, straight-on eye-level framing, 50mm lens, 16:9, f/1.8. "
             "Foreground cloth fibers and splintered oak edges melt into soft dark blur while razor-sharp focus locks onto "
             "a pair of unsettling human eyes deep inside the pitch-black gap between the stacked crates.")


def test_plandaki_lens_modelin_lensini_ezer(tmp_path):
    film = _film(tmp_path, plan={**PLAN, "lens_mm": 85})
    k = _lensli_uret(film, KADRAJ_50)
    assert "85mm" in k["bolumler"]["kadraj"] and "50mm" not in k["bolumler"]["kadraj"]
    assert any("lens" in u.lower() for u in k["uyarilar"])


def test_look_dna_odagi_kilitler(tmp_path):
    film = _film(tmp_path)
    (film / "01_bible").mkdir()
    (film / "01_bible" / "look_dna.json").write_text(json.dumps({"dp_lens_kilidi": {"odak_araligi_mm": [35]}}),
                                                      encoding="utf-8")
    k = _lensli_uret(film, KADRAJ_50)
    assert "35mm" in k["bolumler"]["kadraj"] and "50mm" not in k["bolumler"]["kadraj"]


def test_kilit_yoksa_modelin_lensi_kalir(tmp_path):
    k = _lensli_uret(_film(tmp_path), KADRAJ_50)
    assert "50mm" in k["bolumler"]["kadraj"]


def test_kilitli_lens_kadrajda_yoksa_eklenir(tmp_path):
    film = _film(tmp_path, plan={**PLAN, "lens": "85mm anamorphic"})
    k = _lensli_uret(film, KADRAJ_50.replace("50mm lens, ", ""))
    assert "85mm" in k["bolumler"]["kadraj"]


def test_en_boy_plandakine_duzeltilir(tmp_path):
    k = _lensli_uret(_film(tmp_path, aspect="2.39:1"), KADRAJ_50)
    assert "2.39:1" in k["bolumler"]["kadraj"] and "16:9" not in k["bolumler"]["kadraj"]


def test_look_dna_en_boyu_shotlistte_yoksa_kilitler(tmp_path):
    film = _film(tmp_path, aspect="")
    (film / "01_bible").mkdir()
    (film / "01_bible" / "look_dna.json").write_text(json.dumps({"dp_lens_kilidi": {"en_boy_orani": "2.39:1"}}),
                                                      encoding="utf-8")
    k = _lensli_uret(film, KADRAJ_50)
    assert "2.39:1" in k["bolumler"]["kadraj"] and "Aspect ratio 2.39:1" in k["metin"]


def test_kilitli_lens_istemde_ve_imzada(tmp_path):
    film = _film(tmp_path, plan={**PLAN, "lens_mm": 85})
    girdi = pz.girdi_kur(film, _plan(film))
    assert json.loads(pz._istem(girdi))["LOCKED_LENS_MM"] == 85
    film2 = _film(tmp_path / "b", plan={**PLAN, "lens_mm": 50})
    assert pz.girdi_imzasi(girdi) != pz.girdi_imzasi(pz.girdi_kur(film2, _plan(film2)))

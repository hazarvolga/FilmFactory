"""Nesne/tasit referansi (gemi gibi), --foto ile gercek yer fotografindan uretim ve keyframe'de props. Model calismaz."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import gorsel  # noqa: E402
import mlx_medya  # noqa: E402


def _film(tmp_path, monkeypatch, cont, shots=None):
    film = tmp_path / "film"
    (film / "03_previz").mkdir(parents=True)
    (film / "continuity.json").write_text(json.dumps(cont), encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"aspect": "16:9", "shots": shots or []}), encoding="utf-8")
    monkeypatch.setattr(gorsel._ortak, "film_yolu", lambda f: film)
    monkeypatch.setattr(gorsel._ortak, "ayarlar", lambda: {})
    cagrilar = []

    def sahte(islem, prompt, cikti, w, h, seed, gorseller, dry, negatif=""):
        cagrilar.append(dict(islem=islem, prompt=prompt, cikti=Path(cikti), gorseller=[Path(g) for g in gorseller], negatif=negatif))
        Path(cikti).parent.mkdir(parents=True, exist_ok=True)
        Path(cikti).write_bytes(b"png")

    monkeypatch.setattr(gorsel, "calistir_motor", sahte)
    return film, cagrilar


def _a(film, **kw):
    d = dict(film=str(film), ad="gemi", tarif=None, aday=1, seed=42, dry_run=False, negatif="", karakter=None, mekan=None,
             nesne=None, dosya="", talimat="x", foto=False, stres=None)
    d.update(kw)
    return argparse.Namespace(**d)


def test_nesne_panosu_uc_gorunum_ve_nesne_negatifi(tmp_path, monkeypatch):
    film, c = _film(tmp_path, monkeypatch, {"objects": {"tablet": "hand-held 11-inch rugged tablet"}})
    gorsel.k_nesne(_a(film, ad="tablet"))
    assert c[0]["islem"] == "t2i" and "Three views on one neutral dark grey" in c[0]["prompt"]
    assert "hand-held 11-inch rugged tablet" in c[0]["prompt"] and c[0]["negatif"]
    assert c[0]["cikti"].parent.name == "nesne" and c[0]["cikti"].name == "tablet__gorunum__s42.png"


def test_tasit_referansi_sahne_karesi_kic_gorunur(tmp_path, monkeypatch):
    """Olcum 28.11.2026: 3 gorunumlu pano gemiyi onden/arkadan ve kicsiz cizdi; tek sahne karesi 3 direk + kic fenerleri verdi."""
    film, c = _film(tmp_path, monkeypatch, {"objects": {"gemi": "a black 58-gun galleon"}})
    gorsel.k_nesne(_a(film))
    p = c[0]["prompt"]
    assert len(c) == 1 and c[0]["islem"] == "t2i"
    assert p.startswith("Cinematic film frame of a black 58-gun galleon")
    assert "stern" in p and "lanterns" in p and "Three views" not in p
    assert "front view" in c[0]["negatif"] and "extra masts" in c[0]["negatif"]
    assert c[0]["cikti"].parent.name == "nesne" and c[0]["cikti"].name == "gemi__sahne__s42.png"


def test_tasit_sahnesi_filmin_mekan_ve_saatini_kullanir(tmp_path, monkeypatch):
    cont = {"objects": {"gemi": "a black galleon"}, "locations": {"stormy_sea": {"description": "a violent stormy sea"}},
            "time_of_day": {"stormy_night": {"description": "pitch-black stormy night with lightning"}}}
    film, c = _film(tmp_path, monkeypatch, cont)
    gorsel.k_nesne(_a(film))
    assert "a violent stormy sea" in c[0]["prompt"] and "pitch-black stormy night with lightning" in c[0]["prompt"]
    assert "stormy_sea" not in c[0]["prompt"] and ".," not in c[0]["prompt"]


def test_tasit_sahnesi_tarif_sonundaki_noktayi_atar(tmp_path, monkeypatch):
    film, c = _film(tmp_path, monkeypatch, {"objects": {"gemi": "A black galleon with three masts."}})
    gorsel.k_nesne(_a(film))
    assert "three masts, seen from" in c[0]["prompt"] and ".," not in c[0]["prompt"]


def test_gemi_olmayan_tasitta_kic_sozcugu_yok_arka_aci_var(tmp_path, monkeypatch):
    film, c = _film(tmp_path, monkeypatch, {"objects": {"arac": "a matte-black armoured truck"}})
    gorsel.k_nesne(_a(film, ad="arac"))
    p = c[0]["prompt"]
    assert p.startswith("Cinematic film frame of a matte-black armoured truck") and "stern" not in p and "rear" in p
    assert c[0]["cikti"].name == "arac__sahne__s42.png"


def test_sahne_adayinin_revizesi_sahne_isaretini_korur(tmp_path, monkeypatch):
    """Revize `__gorunum__` adi alirsa genis sahne karesi keyframe'de pano gibi kirpilirdi."""
    film, c = _film(tmp_path, monkeypatch, {})
    png = film / "01_bible" / "referans" / "nesne" / "gemi__sahne__s42.png"
    png.parent.mkdir(parents=True)
    png.write_bytes(b"p")
    gorsel.k_revize(_a(film, ad="gemi", nesne="gemi", dosya=str(png), talimat="add a second row of gun ports"))
    assert c[-1]["cikti"].name == "gemi__sahne__r1.png"


def test_onayla_nesne_ref_yazar_ve_tarifi_korur(tmp_path, monkeypatch):
    film, _ = _film(tmp_path, monkeypatch, {"objects": {"gemi": {"description": "a galleon", "tr": "kalyon"}}})
    png = film / "01_bible" / "referans" / "nesne" / "gemi__gorunum__s42.png"
    png.parent.mkdir(parents=True)
    png.write_bytes(b"p")
    gorsel.k_onayla(_a(film, dosya=str(png), nesne="gemi"))
    e = json.loads((film / "continuity.json").read_text(encoding="utf-8"))["objects"]["gemi"]
    assert e["ref"].endswith("gemi__gorunum__s42.png") and e["description"] == "a galleon" and e["tr"] == "kalyon"


def test_revize_foto_modu_gercek_referans_istemi_kullanir(tmp_path, monkeypatch):
    film, c = _film(tmp_path, monkeypatch, {})
    foto = film / "01_bible" / "referans" / "mekan" / "galata__foto__1.png"
    foto.parent.mkdir(parents=True)
    foto.write_bytes(b"p")
    gorsel.k_revize(_a(film, ad="galata", mekan="galata", dosya=str(foto), talimat="Galata at night in 1670", foto=True))
    p = c[0]["prompt"]
    assert "real place or object shown in image 1" in p and "do not substitute another building" in p
    assert "Keep everything else identical" not in p and c[0]["cikti"].name == "galata__plaka__r1.png"


def test_keyframe_props_icin_referans_ve_istem(tmp_path, monkeypatch):
    shot = {"id": "a", "size": "Wide", "props": ["gemi"], "location": "", "characters": [], "start_state": "ship at sea"}
    film, c = _film(tmp_path, monkeypatch, {"objects": {"gemi": {"description": "a black galleon", "ref": "r.png"}}}, [shot])
    assert "A black galleon" in mlx_medya.still_prompt(film, "a")
    (film / "r.png").write_bytes(b"p")
    gorsel.k_kare(argparse.Namespace(film=str(film), shot="a", aday=1, seed=1, mod="foto", hangi="baslangic", dry_run=False))
    assert c and c[0]["islem"] == "edit" and c[0]["gorseller"] == [film / "r.png"] and "the object from image 1 (gemi" in c[0]["prompt"]


def test_isik_referansi_bos_dekor_ve_isik_negatifi(tmp_path, monkeypatch):
    film, c = _film(tmp_path, monkeypatch, {"time_of_day": {"gece": "cold silver moonlight through storm clouds"}})
    gorsel.k_isik(_a(film, ad="gece"))
    assert "Lighting and atmosphere reference plate" in c[0]["prompt"] and "cold silver moonlight" in c[0]["prompt"]
    assert "No people" in c[0]["prompt"] and "faces" in c[0]["negatif"]
    assert c[0]["cikti"].parent.name == "isik" and c[0]["cikti"].name == "gece__isik__s42.png"


def test_saat_onayla_ve_revize(tmp_path, monkeypatch):
    film, c = _film(tmp_path, monkeypatch, {"time_of_day": {"gece": {"description": "moonlight", "tr": "ay isigi"}}})
    png = film / "01_bible" / "referans" / "isik" / "gece__isik__s42.png"
    png.parent.mkdir(parents=True)
    png.write_bytes(b"p")
    gorsel.k_onayla(_a(film, dosya=str(png), saat="gece"))
    e = json.loads((film / "continuity.json").read_text(encoding="utf-8"))["time_of_day"]["gece"]
    assert e["ref"].endswith("gece__isik__s42.png") and e["tr"] == "ay isigi"
    gorsel.k_revize(_a(film, ad="gece", saat="gece", dosya=str(png), talimat="make the haze thicker"))
    assert c[-1]["cikti"].name == "gece__isik__r1.png"


def test_tasit_olmayan_nesnede_gorunus_sirasi_eski(tmp_path, monkeypatch):
    film, c = _film(tmp_path, monkeypatch, {"objects": {"tablet": "hand-held 11-inch rugged tablet"}})
    gorsel.k_nesne(_a(film, ad="tablet"))
    assert "left to right: three-quarter front view, side profile, three-quarter rear view" in c[0]["prompt"]

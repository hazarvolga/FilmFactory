"""Nesne referans yonlendirici: iskelet / sahne karesi / pano; guvence, denetim ve geri dusme. Model ve Chrome calismaz (taklit)."""
import argparse
import json
import sys
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _iskelet  # noqa: E402
import _referans_yolu as ry  # noqa: E402
import gorsel  # noqa: E402

GALYON = "a towering Ottoman galleon with three masts and two rows of gun ports"


def test_yol_sec_tasit_iskelet_hazirsa_iskelet(monkeypatch):
    monkeypatch.setattr(_iskelet, "hazir", lambda: (True, ""))
    k = ry.yol_sec("galyon", GALYON, "tasit", [], "otomatik")
    assert k["yol"] == "iskelet" and k["aile"]["ad"] == "sailing ship" and k["alt_tur"] == "gemi_yelkenli"


def test_yol_sec_bilesen_eksikse_sahneye_duser_nedenini_soyler():
    k = ry.yol_sec("galyon", GALYON, "tasit", [], "otomatik")
    assert k["yol"] == "sahne" and "iskelet kapali" in k["neden"]


def test_yol_sec_elle_tercih_ve_uretici_olmayan_tur(monkeypatch):
    monkeypatch.setattr(_iskelet, "hazir", lambda: (True, ""))
    assert ry.yol_sec("galyon", GALYON, "tasit", [], "sahne")["yol"] == "sahne"
    k = ry.yol_sec("kamyon", "a black armoured truck", "tasit", [], "otomatik")
    assert k["yol"] == "sahne" and "uretici yok" in k["neden"]
    assert ry.yol_sec("kamyon", "a black armoured truck", "tasit", [], "iskelet")["yol"] == "sahne"       # uretici yoksa zorlanamaz
    assert ry.yol_sec("tablet", "a rugged tablet", "", [], "otomatik")["yol"] == "pano"
    assert ry.yol_sec("galyon", GALYON, "tasit", [], "pano")["yol"] == "pano"


# ------------------------------------------------------------------ gorsel nesne ile uctan uca (taklitli)
def _film(tmp_path, monkeypatch, kart=None, plan=True):
    film = tmp_path / "film"
    (film / "03_previz").mkdir(parents=True)
    obj = {"description": GALYON, "tur": "tasit", "kritik": True}
    if kart:
        obj["yapi_karti"] = {"ogeler": kart, "kaynak": "yonetmen"}
    cont = {"objects": {"gemi": obj}, "locations": {"firtina": {"description": "a violent stormy sea"}},
            "time_of_day": {"gece": {"description": "pitch-black stormy night"}}}
    (film / "continuity.json").write_text(json.dumps(cont), encoding="utf-8")
    shots = [{"id": "a", "props": ["gemi"], "location": "firtina", "time": "gece"}] if plan else []
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": shots}), encoding="utf-8")
    monkeypatch.setattr(gorsel._ortak, "film_yolu", lambda f: film)
    monkeypatch.setattr(gorsel._ortak, "ayarlar", lambda: {})
    monkeypatch.setattr(_iskelet, "hazir", lambda: (True, ""))
    renderler = []

    def sahte_render(aile, param, cikti_dir, width=1664, height=928, kareler=(0, 1, 2)):
        renderler.append(param)
        out = {}
        for k in kareler:
            y = Path(cikti_dir) / "kareler" / f"{k:06d}.png"
            y.parent.mkdir(parents=True, exist_ok=True)
            y.write_bytes(b"iskelet" + bytes([k]))
            out[k] = y
        return out
    monkeypatch.setattr(_iskelet, "render", sahte_render)
    cagrilar = []

    def sahte_motor(islem, prompt, cikti, w, h, seed, gorseller, dry, negatif=""):
        cagrilar.append(dict(islem=islem, prompt=prompt, cikti=Path(cikti), seed=seed, gorseller=[Path(g) for g in gorseller]))
        Path(cikti).parent.mkdir(parents=True, exist_ok=True)
        Path(cikti).write_bytes(b"png")
    monkeypatch.setattr(gorsel, "calistir_motor", sahte_motor)
    return film, cagrilar, renderler


def _a(film, **kw):
    d = dict(film=str(film), ad="gemi", tarif=None, aday=2, seed=42, dry_run=False, negatif="", yol="otomatik")
    d.update(kw)
    return argparse.Namespace(**d)


def _yan(c):
    return json.loads(Path(str(c["cikti"]) + ".json").read_text(encoding="utf-8"))


def test_iskelet_yolu_her_aday_ayri_kamera_acisi_ve_yan_dosya(tmp_path, monkeypatch):
    monkeypatch.setattr(ry, "_denetle", lambda *a, **k: (_ for _ in ()).throw(OSError("model yok")))
    film, c, renderler = _film(tmp_path, monkeypatch)
    gorsel.k_nesne(_a(film))
    assert [x["islem"] for x in c] == ["edit", "edit"] and [x["cikti"].name for x in c] == ["gemi__iskelet__s42.png", "gemi__iskelet__s43.png"]
    assert c[0]["gorseller"][0].read_bytes() == b"iskelet\x00" and c[1]["gorseller"][0].read_bytes() == b"iskelet\x01"      # aci 0, aci 1
    assert c[0]["prompt"].startswith("Using the sailing ship in image 1") and "a violent stormy sea" in c[0]["prompt"]
    y = _yan(c[0])
    assert (y["yol"], y["aci"], y["guvence"]) == ("iskelet", "kic_ceyregi", "orta") and y["iskelet_param"]["direk_sayisi"] == 3
    assert renderler[0]["direk_sayisi"] == 3


def test_iskelet_parametreleri_nesne_kaydi_kart_ve_tariften(tmp_path, monkeypatch):
    monkeypatch.setattr(ry, "_denetle", lambda *a, **k: (_ for _ in ()).throw(OSError("model yok")))
    film, c, renderler = _film(tmp_path, monkeypatch, kart=[{"ad": "masts", "deger": "four masts"}])
    gorsel.k_nesne(_a(film, aday=1))
    assert renderler[0]["direk_sayisi"] == 4 and renderler[0]["top_sirasi"] == 2


def test_denetim_yalniz_sayilabilir_maddeleri_sorar_gecerse_yuksek(tmp_path, monkeypatch):
    sorulan = []

    def denetle(yol, ogeler, gonder=None):
        sorulan.append([o["ad"] for o in ogeler])
        return {"gecti": True, "uyum": 1.0, "maddeler": []}
    monkeypatch.setattr(ry, "_denetle", denetle)
    film, c, _ = _film(tmp_path, monkeypatch, kart=[{"ad": "masts", "deger": "three masts"}, {"ad": "hull", "deger": "dark wood"}])
    gorsel.k_nesne(_a(film, aday=1))
    assert sorulan == [["masts", "lanterns", "gunports"]]                                  # karttaki 1 sayilabilir madde + iskelet parametrelerinden 2 madde
    assert _yan(c[0])["guvence"] == "yuksek" and _yan(c[0])["denetim"]["gecti"] is True


def test_denetim_basarisizsa_bir_kez_farkli_tohumla_yeniden_dener(tmp_path, monkeypatch):
    sonuclar = iter([False, True])
    monkeypatch.setattr(ry, "_denetle", lambda y, o, gonder=None: {"gecti": next(sonuclar), "uyum": 0.3, "maddeler": []})
    film, c, _ = _film(tmp_path, monkeypatch, kart=[{"ad": "masts", "deger": "three masts"}])
    gorsel.k_nesne(_a(film, aday=1))
    assert [x["seed"] for x in c] == [42, 42 + ry.YENIDEN_DENEME_ARTIS]
    assert _yan(c[0])["guvence"] == "dusuk" and _yan(c[1])["guvence"] == "yuksek"


def test_yeniden_deneme_sonrasi_en_guvenli_aday_ilk_satirda_yazilir(tmp_path, monkeypatch, capsys):
    """Pilot ilk `aday:` satirini secer: kalan aday degil, denetimi gecen secilmeli."""
    sonuclar = iter([False, True])
    monkeypatch.setattr(ry, "_denetle", lambda y, o, gonder=None: {"gecti": next(sonuclar), "uyum": 0.3, "maddeler": []})
    film, c, _ = _film(tmp_path, monkeypatch, kart=[{"ad": "masts", "deger": "three masts"}])
    gorsel.k_nesne(_a(film, aday=1))
    ilk = next(s for s in capsys.readouterr().out.splitlines() if s.startswith("aday:"))
    assert ilk.endswith(f"s{42 + ry.YENIDEN_DENEME_ARTIS}.png")


def test_denetim_iki_kez_basarisizsa_kontrol_gerekli_isaretlenir(tmp_path, monkeypatch):
    monkeypatch.setattr(ry, "_denetle", lambda y, o, gonder=None: {"gecti": False, "uyum": 0.2, "maddeler": []})
    film, c, _ = _film(tmp_path, monkeypatch, kart=[{"ad": "masts", "deger": "three masts"}])
    gorsel.k_nesne(_a(film, aday=1))
    assert len(c) == 2 and all(_yan(x)["guvence"] == "dusuk" and _yan(x)["kontrol_gerekli"] is True for x in c)


def test_render_basarisizsa_sahne_karesine_duser(tmp_path, monkeypatch):
    film, c, _ = _film(tmp_path, monkeypatch)

    def bozuk(*a, **k):
        raise _iskelet.IskeletHatasi("Chrome yok")
    monkeypatch.setattr(_iskelet, "render", bozuk)
    gorsel.k_nesne(_a(film, aday=1))
    assert c[0]["islem"] == "t2i" and c[0]["cikti"].name == "gemi__sahne__s42.png" and c[0]["prompt"].startswith("Cinematic film frame")
    y = _yan(c[0])
    assert (y["yol"], y["guvence"]) == ("sahne", "dusuk") and "Chrome yok" in y["neden"]


def test_sahne_ve_pano_yolu_yan_dosyaya_yol_yazar(tmp_path, monkeypatch):
    film, c, _ = _film(tmp_path, monkeypatch)
    gorsel.k_nesne(_a(film, aday=1, yol="sahne"))
    assert _yan(c[0])["yol"] == "sahne" and _yan(c[0])["guvence"] == "dusuk"
    gorsel.k_nesne(_a(film, aday=1, yol="pano"))
    assert c[1]["cikti"].name == "gemi__gorunum__s42.png" and "Three views" in c[1]["prompt"] and "left to right: side profile" in c[1]["prompt"]


def test_iskelet_ham_kareleri_aday_listesine_girmez(tmp_path, monkeypatch):
    monkeypatch.setattr(ry, "_denetle", lambda *a, **k: (_ for _ in ()).throw(OSError("yok")))
    film, c, _ = _film(tmp_path, monkeypatch)
    gorsel.k_nesne(_a(film, aday=1))
    nesne = film / "01_bible" / "referans" / "nesne"
    assert not [p for p in nesne.glob("gemi__*") if "iskeletham" in p.name or p.is_dir()]          # ham kareler alt klasorde
    assert (nesne / "_iskelet").is_dir()

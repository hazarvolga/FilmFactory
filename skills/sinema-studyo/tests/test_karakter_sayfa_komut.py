"""gorsel sayfa / sayfa-panel (Faz C2): on'dan edit zinciri, 3B turntable yolu, birlestirme, surumlu panel duzeltmesi.
FLUX, ffmpeg ve Blender sahte; goruntuler numpy dizisi olarak .png adli dosyalara yazilir."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _karakter_sayfa as ks  # noqa: E402
import _karakter_sayfa_komut as kk  # noqa: E402
import _ortak  # noqa: E402
import gorsel  # noqa: E402

TARIF = "a woman in her 30s, dark hair in a bun, olive field jacket, carrying a leather satchel"


def _oku(yol):
    with open(yol, "rb") as f:
        return np.load(f)


def _yaz(dizi, yol):
    Path(yol).parent.mkdir(parents=True, exist_ok=True)
    with open(yol, "wb") as f:
        np.save(f, np.asarray(dizi, dtype=np.uint8))


def _boyutla(dizi, w, h):
    ys = (np.arange(h) * dizi.shape[0] // h).clip(0, dizi.shape[0] - 1)
    xs = (np.arange(w) * dizi.shape[1] // w).clip(0, dizi.shape[1] - 1)
    return dizi[ys][:, xs].copy()


def _renk(i):
    return (10 + 20 * i, 200 - 15 * i, 30 + 7 * i)


@pytest.fixture
def ortam(tmp_path, monkeypatch):
    film = tmp_path / "film"
    (film / "01_bible" / "referans" / "karakter").mkdir(parents=True)
    (film / "continuity.json").write_text(json.dumps({"characters": {"ayse": {"description": TARIF}}}), encoding="utf-8")
    monkeypatch.setattr(_ortak, "film_yolu", lambda f: film)
    monkeypatch.setattr(gorsel, "oku", _oku)
    monkeypatch.setattr(gorsel, "yaz", _yaz)
    monkeypatch.setattr(gorsel, "boyutla", _boyutla)
    monkeypatch.setattr(gorsel, "negatif_listesi", lambda tur, cont=None, ek="": "neg")
    cagrilar = []
    durum = {"hata_panel": None}

    def motor(islem, prompt, cikti, w=1344, h=768, seed=42, gorseller=(), dry=False, negatif=""):
        ad = Path(cikti).stem
        if durum["hata_panel"] == ad:
            _ortak.hata("sahte motor hatasi")
        cagrilar.append({"islem": islem, "prompt": prompt, "cikti": Path(cikti), "seed": seed,
                         "gorseller": [Path(g) for g in gorseller], "negatif": negatif, "w": w, "h": h})
        renk = _renk(ks.PANELLER.index(ad)) if ad in ks.PANELLER else (250, 0, 250)
        _yaz(np.full((h, w, 3), renk, dtype=np.uint8), cikti)
        Path(str(cikti) + ".json").write_text(json.dumps({"girdiler": [str(g) for g in gorseller]}), encoding="utf-8")
        return cikti

    monkeypatch.setattr(gorsel, "calistir_motor", motor)
    return film, cagrilar, durum


def _a(**kw):
    d = dict(film="film", ad="ayse", yol="flux", seed=None, prop="", negatif="", flux=False, dry_run=False, json=True)
    d.update(kw)
    return argparse.Namespace(**d)


def _pa(**kw):
    d = dict(film="film", ad="ayse", sayfa="ayse__sayfa__s42", panel="eller", talimat="make the gloves fingerless",
             bolge=None, temel="panel", seed=None, dry_run=False, json=True)
    d.update(kw)
    return argparse.Namespace(**d)


def _json(capsys):
    return json.loads(capsys.readouterr().out.strip().splitlines()[-1])


def _agac(kok):
    return sorted((str(p.relative_to(kok)), p.read_bytes() if p.is_file() else b"") for p in Path(kok).rglob("*"))


def _sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def test_sayfa_on_t2i_digerleri_on_dan_edit(ortam, capsys):
    film, cagrilar, _ = ortam
    kk.k_sayfa(_a())
    out = _json(capsys)
    kl = film / "01_bible" / "referans" / "karakter"
    sayfa = kl / "ayse__sayfa__s42"
    assert out["sayfa"] == "ayse__sayfa__s42" and out["yol"] == "flux"
    assert [c["islem"] for c in cagrilar] == ["t2i"] + ["edit"] * 9
    assert [c["seed"] for c in cagrilar] == list(range(42, 52))
    assert cagrilar[0]["negatif"] == "neg" and cagrilar[0]["gorseller"] == []
    for c in cagrilar[1:]:
        beklenen = "yuz_on.png" if c["cikti"].stem in ks.YAKIN_KAYNAK else "on.png"
        assert c["gorseller"][0].name == beklenen and len(c["gorseller"]) == 1
    assert (cagrilar[0]["w"], cagrilar[0]["h"]) == ks.BOYUT["tam"] and (cagrilar[5]["w"], cagrilar[5]["h"]) == ks.BOYUT["detay"]
    assert "a leather satchel" in cagrilar[8]["prompt"]
    assert sayfa.is_dir() and not (kl / "ayse__sayfa__s42.yarim").exists()
    veri = ks.sayfa_dogrula(film, sayfa, "ayse")
    assert veri["yol"] == "flux" and veri["prop_kaynak"] == "tarif" and veri["paneller"]["on"]["kaynak"] == "t2i"
    assert veri["paneller"]["on"]["kaynak_panel"] is None
    assert veri["paneller"]["goz"]["kaynak_panel"] == "yuz_on"
    assert veri["paneller"]["goz"]["girdiler"][0]["yol"] == "yuz_on.png"
    assert veri["paneller"]["goz"]["girdiler"][0]["sha256"] == _sha(sayfa / "yuz_on.png")
    assert veri["paneller"]["yuz_profil"]["kaynak_panel"] == "yuz_on"
    assert veri["paneller"]["yuz_profil"]["girdiler"][0]["yol"] == "yuz_on.png"
    assert veri["paneller"]["eller"]["kaynak_panel"] == "on"
    assert veri["paneller"]["eller"]["girdiler"][0]["yol"] == "on.png"
    assert veri["ayiklanan"] == []
    png = kl / "ayse__sayfa__s42.png"
    assert out["png"] == str(png.relative_to(film)) and _oku(png).shape == (1488, 2048, 3)
    assert json.loads((kl / "ayse__sayfa__s42.png.json").read_text())["sayfa"] == str(sayfa.relative_to(film))
    assert str(sayfa) in (sayfa / "goz.png.json").read_text() and ".yarim" not in (sayfa / "goz.png.json").read_text()


def test_sayfa_ikinci_tohum_ilerler(ortam, capsys):
    film, cagrilar, _ = ortam
    kk.k_sayfa(_a())
    kk.k_sayfa(_a())
    assert _json(capsys)["sayfa"] == "ayse__sayfa__s52"


def test_sayfa_3b_yolu_turntable_girdisi(ortam, capsys, tmp_path, monkeypatch):
    film, cagrilar, _ = ortam
    tt = tmp_path / "tt"
    tt.mkdir()
    for ad in ks.UST:
        _yaz(np.zeros((8, 8, 3)), tt / f"{ad}.png")
    plan = {"job_veri": {"girdi": str(tmp_path / "yok.glb"), "render": {"klasor": str(tt), "adlar": list(ks.UST)}}}
    monkeypatch.setattr(ks, "_varsayilan_planla", lambda film_, ad: (lambda: plan))
    kk.k_sayfa(_a(yol="otomatik"))
    assert _json(capsys)["yol"] == "3b"
    assert all(c["islem"] == "edit" for c in cagrilar)
    for c in cagrilar[:4]:
        assert c["gorseller"][0] == tt / f"{c['cikti'].stem}.png"
    assert len(cagrilar[0]["gorseller"]) == 1
    for c in cagrilar[1:4]:
        assert c["gorseller"][1].name == "on.png"
    for c in cagrilar[4:]:
        beklenen = "yuz_on.png" if c["cikti"].stem in ks.YAKIN_KAYNAK else "on.png"
        assert c["gorseller"] == [c["gorseller"][0]] and c["gorseller"][0].name == beklenen
    veri = ks.sayfa_dogrula(film, film / "01_bible/referans/karakter/ayse__sayfa__s42", "ayse")
    assert veri["yol"] == "3b" and veri["paneller"]["profil"]["kaynak"] == "3b+edit"
    assert veri["paneller"]["on"]["girdiler"][0]["sha256"] == _sha(tt / "on.png")


def test_dry_run_dosya_yazmaz(ortam, capsys):
    film, cagrilar, _ = ortam
    once = _agac(film)
    kk.k_sayfa(_a(dry_run=True))
    out = _json(capsys)
    assert _agac(film) == once and cagrilar == []
    assert out["dry_run"] is True and out["tahmin_dk"] >= 5 and len(out["paneller"]) == 10
    assert out["sayfa"] == "ayse__sayfa__s42" and out["yol_neden"]


def test_tarifsiz_hata(ortam):
    film, _, _ = ortam
    (film / "continuity.json").write_text(json.dumps({"characters": {"ayse": {}}}), encoding="utf-8")
    with pytest.raises(SystemExit):
        kk.k_sayfa(_a())


def test_panel_hatasi_yarim_kalir_png_yok(ortam):
    film, cagrilar, durum = ortam
    durum["hata_panel"] = "goz"
    with pytest.raises(SystemExit) as e:
        kk.k_sayfa(_a())
    assert e.value.code != 0
    kl = film / "01_bible" / "referans" / "karakter"
    assert (kl / "ayse__sayfa__s42.yarim" / "on.png").exists()
    assert not (kl / "ayse__sayfa__s42.png").exists() and not (kl / "ayse__sayfa__s42").exists()


def test_birlestir_hucre_piksel_yerlesimi(tmp_path):
    for i, p in enumerate(ks.PANELLER):
        boy = ks.BOYUT["tam" if p in ks.UST else "detay"]
        _yaz(np.full((boy[1], boy[0], 3), _renk(i), dtype=np.uint8), tmp_path / f"{p}.png")
    kk.birlestir(tmp_path, tmp_path / "s.png", oku=_oku, yaz=_yaz, boyutla=_boyutla)
    img = _oku(tmp_path / "s.png")
    assert img.shape == (1488, 2048, 3)
    for i, (p, (x, y, w, h)) in enumerate(ks.yerlesim()["hucreler"].items()):
        assert tuple(img[y + h // 2, x + w // 2]) == _renk(i), p
    assert tuple(img[0, 0]) == ks.FON and tuple(img[-1, -1]) == ks.FON
    x, y, w, h = ks.yerlesim()["hucreler"]["on"]
    assert tuple(img[y + h // 2, x + w + ks.ARA // 2]) == ks.FON
    x, y, w, h = ks.yerlesim()["hucreler"]["goz"]
    assert tuple(img[y + h - 1, x + w // 2]) == _renk(5) and tuple(img[y + h, x + w // 2]) == ks.FON


def _hazir_sayfa(ortam, capsys):
    film, cagrilar, _ = ortam
    kk.k_sayfa(_a())
    capsys.readouterr()
    cagrilar.clear()
    return film / "01_bible" / "referans" / "karakter"


def test_sayfa_panel_yeni_surum_kaynak_degismez(ortam, capsys):
    film, cagrilar, _ = ortam
    kl = _hazir_sayfa(ortam, capsys)
    kaynak, png = kl / "ayse__sayfa__s42", kl / "ayse__sayfa__s42.png"
    once, png_sha = _agac(kaynak), _sha(png)
    kk.k_sayfa_panel(_pa())
    out = _json(capsys)
    assert out["sayfa"] == "ayse__sayfa__s42_r1" and out["kaynak_sayfa"] == "ayse__sayfa__s42"
    assert _agac(kaynak) == once and _sha(png) == png_sha
    assert [c["islem"] for c in cagrilar] == ["edit"]
    assert cagrilar[0]["gorseller"][0].name == "eller.png" and "make the gloves fingerless" in cagrilar[0]["prompt"]
    yeni = kl / "ayse__sayfa__s42_r1"
    farkli = [p for p in ks.PANELLER if (yeni / f"{p}.png").read_bytes() != (kaynak / f"{p}.png").read_bytes()]
    assert farkli == ["eller"]
    veri = ks.sayfa_dogrula(film, yeni, "ayse")
    assert veri["kaynak_sayfa"] == "ayse__sayfa__s42" and veri["paneller"]["eller"]["kaynak"] == "revize"
    assert (kl / "ayse__sayfa__s42_r1.png").exists()
    kk.k_sayfa_panel(_pa(sayfa="ayse__sayfa__s42_r1", panel="goz", temel="on"))
    out = _json(capsys)
    assert out["sayfa"] == "ayse__sayfa__s42_r2" and cagrilar[-1]["gorseller"][0].name == "yuz_on.png"
    assert cagrilar[-1]["islem"] == "edit"
    veri_r2 = ks.sayfa_dogrula(film, kl / "ayse__sayfa__s42_r2", "ayse")
    assert veri_r2["paneller"]["goz"]["kaynak_panel"] == "yuz_on"
    assert veri_r2["paneller"]["goz"]["girdiler"][0]["yol"] == "yuz_on.png"
    kk.k_sayfa_panel(_pa(sayfa="ayse__sayfa__s42_r2", panel="eller", temel="on"))
    out_r3 = _json(capsys)
    assert out_r3["sayfa"] == "ayse__sayfa__s42_r3" and cagrilar[-1]["gorseller"][0].name == "on.png"


def test_sayfa_panel_bolge_disi_birebir(ortam, capsys):
    film, cagrilar, _ = ortam
    kl = _hazir_sayfa(ortam, capsys)
    kk.k_sayfa_panel(_pa(bolge="100,200,300,400"))
    _json(capsys)
    eski = _oku(kl / "ayse__sayfa__s42" / "eller.png")
    yeni = _oku(kl / "ayse__sayfa__s42_r1" / "eller.png")
    assert eski.shape == yeni.shape
    maske = np.zeros(eski.shape[:2], dtype=bool)
    maske[200 - 40:600 + 40, 100 - 40:400 + 40] = True        # yumusatma payi
    assert (yeni[~maske] == eski[~maske]).all()
    assert (yeni[300:500, 200:300] != eski[300:500, 200:300]).any()
    assert all(c["islem"] == "edit" for c in cagrilar)
    veri = ks.sayfa_dogrula(film, kl / "ayse__sayfa__s42_r1", "ayse")
    assert veri["paneller"]["eller"]["kaynak"] == "bolge"


def test_sayfa_panel_dry_run_yazmaz(ortam, capsys):
    film, cagrilar, _ = ortam
    _hazir_sayfa(ortam, capsys)
    once = _agac(film)
    kk.k_sayfa_panel(_pa(dry_run=True))
    assert _json(capsys)["sayfa"] == "ayse__sayfa__s42_r1" and _agac(film) == once and cagrilar == []


def test_sayfa_panel_gecersiz_panel_ve_sayfa_adi(ortam, capsys):
    _hazir_sayfa(ortam, capsys)
    for kw in ({"sayfa": "../x"}, {"sayfa": "bob__sayfa__s42"}, {"panel": "bacak"}, {"talimat": "  "},
               {"sayfa": "ayse__sayfa__s99"}, {"bolge": "1,2,3"}):
        with pytest.raises(SystemExit):
            kk.k_sayfa_panel(_pa(**kw))


def test_flux_tohum_blogu_sayfaya_uygulanmaz(ortam, monkeypatch):
    goren = []
    monkeypatch.setattr(gorsel, "_flux_model", None)
    monkeypatch.setattr(kk, "k_sayfa", lambda a: goren.append(a))
    monkeypatch.setattr(sys, "argv", ["gorsel.py", "sayfa", "film", "--ad", "ayse", "--flux", "--dry-run", "--json"])
    gorsel.main()
    assert goren[0].seed is None and goren[0].yol == "otomatik"
    assert gorsel._flux_model == "<FLUX>"


def test_sayfa_panel_bolge_ve_temel_on_birlikte_reddedilir(ortam, capsys):
    """M2: bolge verilince temel=on sessizce yok sayilmaz, acik hata."""
    film, cagrilar, _ = ortam
    kl = _hazir_sayfa(ortam, capsys)
    with pytest.raises(SystemExit):
        kk.k_sayfa_panel(_pa(bolge="10,10,50,50", temel="on"))
    assert cagrilar == [] and not list(kl.glob("*_r1*"))


def test_sayfa_panel_bolge_panel_disi_reddedilir(ortam, capsys):
    """M3: bolge panelin disina tasarsa kopya acilmadan hata."""
    film, cagrilar, _ = ortam
    kl = _hazir_sayfa(ortam, capsys)
    for bolge in ("800,10,100,100", "0,1100,10,100"):
        with pytest.raises(SystemExit):
            kk.k_sayfa_panel(_pa(bolge=bolge))
    assert cagrilar == [] and not list(kl.glob("*_r1*"))


def test_sayfa_panel_hatasi_yarim_surum_birakmaz(ortam, capsys):
    """M3: basarisiz duzeltme `_r<n>.yarim` birakmaz (kaynak saglam, yarim surumun degeri yok)."""
    film, cagrilar, durum = ortam
    kl = _hazir_sayfa(ortam, capsys)
    durum["hata_panel"] = "eller.yeni"
    with pytest.raises(SystemExit):
        kk.k_sayfa_panel(_pa())
    assert not list(kl.glob("*_r1*"))


def test_sayfa_panel_yalniz_dogrulanmis_dosyalari_kopyalar(ortam, capsys, tmp_path):
    """M5: kaynak klasordeki ek dosya ve disari bakan bag yeni surume gecmez."""
    film, cagrilar, _ = ortam
    kl = _hazir_sayfa(ortam, capsys)
    dis = tmp_path / "gizli.txt"
    dis.write_text("x")
    import os
    os.symlink(dis, kl / "ayse__sayfa__s42" / "bag.txt")
    (kl / "ayse__sayfa__s42" / "fazla.png").write_bytes(b"x")
    kk.k_sayfa_panel(_pa())
    yeni = kl / "ayse__sayfa__s42_r1"
    assert not (yeni / "bag.txt").exists() and not (yeni / "fazla.png").exists()
    assert (yeni / "sayfa.json").exists() and (yeni / "goz.png.json").exists()


def test_sayfa_continuity_alanlarini_detay_panellerine_ve_propa_iletir(ortam, capsys):
    film, cagrilar, _ = ortam
    cont = {
        "characters": {
            "ayse": {
                "description": TARIF,
                "tur": "insan",
                "alanlar": {
                    "yuz": "oval calm face",
                    "goz": "hazel irises, dark brows",
                    "sac": "dark braided hair",
                    "ten": "warm olive skin",
                    "eller": "calloused bare hands, silver ring",
                    "ayakkabi": "worn ankle leather boots",
                    "tasinan": "tarnished brass compass",
                },
            }
        }
    }
    (film / "continuity.json").write_text(json.dumps(cont), encoding="utf-8")
    kk.k_sayfa(_a())
    out = _json(capsys)
    assert out["prop"] == "tarnished brass compass" and out["prop_kaynak"] == "alanlar"
    by_panel = {c["cikti"].stem: c["prompt"] for c in cagrilar}
    assert "hazel irises, dark brows" in by_panel["goz"] and "olive field jacket" not in by_panel["goz"]
    assert "calloused bare hands, silver ring" in by_panel["eller"]
    assert "worn ankle leather boots" in by_panel["ayakkabi"]
    assert "tarnished brass compass" in by_panel["prop"]
    assert "oval calm face" in by_panel["yuz_on"] and "dark braided hair" in by_panel["yuz_on"]
    assert TARIF in by_panel["on"]


def test_sayfa_deli_marangoz_temizlik_ayiklanan_ve_yakin_kaynak_sirasi(ortam, capsys):
    import re

    film, cagrilar, _ = ortam
    deli = "Tall, bearded, aged man, worn, dark wet wool cloak, sunken ghost-like face, wet Albanian cobblestones"
    (film / "continuity.json").write_text(
        json.dumps({"donem": "17th Century Ottoman", "characters": {"deli_marangoz": {"description": deli}}}),
        encoding="utf-8",
    )
    kk.k_sayfa(_a(ad="deli_marangoz"))
    out = _json(capsys)
    sira = [c["cikti"].stem for c in cagrilar]
    assert sira.index("yuz_on") < sira.index("goz") and sira.index("yuz_on") < sira.index("yuz_profil")

    yasak = re.compile(r"cobblestone|albanian|\bwet\b|ghost", re.IGNORECASE)
    for c in cagrilar:
        assert not yasak.search(c["prompt"]), (c["cikti"].stem, c["prompt"])

    sayfa = film / "01_bible" / "referans" / "karakter" / "deli_marangoz__sayfa__s42"
    veri = ks.sayfa_dogrula(film, sayfa, "deli_marangoz")
    assert veri["tarif_sha"] == ks.tarif_sha(deli)
    assert veri["prop_kaynak"] == "kostum"
    assert "outer garment fastening and fabric texture at the chest" in veri["prop"]
    assert veri["ayiklanan"] and out["ayiklanan"] == veri["ayiklanan"]
    assert any("wet" in a.lower() for a in veri["ayiklanan"])
    assert any("ghost-like" in a.lower() for a in veri["ayiklanan"])
    assert any("cobblestone" in a.lower() for a in veri["ayiklanan"])
    for p in ks.PANELLER:
        assert veri["paneller"][p]["kaynak_panel"] == ks.kaynak_paneli(p)


def test_sayfa_panel_yuz_profil_yakin_kaynak_ve_eski_sayfa_yedegi(ortam, capsys, tmp_path):
    film, cagrilar, _ = ortam
    kl = _hazir_sayfa(ortam, capsys)
    kk.k_sayfa_panel(_pa(panel="yuz_profil", temel="on", talimat="sharpen jawline"))
    out = _json(capsys)
    assert out["sayfa"] == "ayse__sayfa__s42_r1" and out["kaynak_panel"] == "yuz_on"
    assert cagrilar[-1]["gorseller"][0].name == "yuz_on.png"
    veri = ks.sayfa_dogrula(film, kl / "ayse__sayfa__s42_r1", "ayse")
    assert veri["paneller"]["yuz_profil"]["kaynak_panel"] == "yuz_on"
    assert veri["paneller"]["yuz_profil"]["girdiler"][0]["yol"] == "yuz_on.png"

    # Eski sayfalarda yuz_on.png yoksa on.png yedegine duser
    eski = tmp_path / "eski"
    eski.mkdir()
    (eski / "on.png").write_bytes(b"on")
    assert kk._duzeltme_temeli("goz", "on", None, eski) == eski / "on.png"
    assert kk._duzeltme_temeli("yuz_profil", "on", None, eski) == eski / "on.png"
    (eski / "yuz_on.png").write_bytes(b"yuz")
    assert kk._duzeltme_temeli("goz", "on", None, eski) == eski / "yuz_on.png"
    assert kk._duzeltme_temeli("yuz_profil", "on", None, eski) == eski / "yuz_on.png"


def test_panel_plani_yuz_on_siralamasini_garantiler(monkeypatch):
    plan = kk._panel_plani(TARIF, "insan", "", "", "flux", None)
    adlar = [p["panel"] for p in plan]
    assert adlar.index("yuz_on") < adlar.index("goz") and adlar.index("yuz_on") < adlar.index("yuz_profil")
    by_p = {p["panel"]: p for p in plan}
    assert by_p["goz"]["gorseller"] == ["yuz_on"] and by_p["yuz_profil"]["gorseller"] == ["yuz_on"]
    assert by_p["eller"]["gorseller"] == ["on"] and by_p["on"]["gorseller"] == []

    # Bozuk sira (goz, yuz_on'dan once gelirse) acik hata verir
    bozuk = ("on", "uc_ceyrek", "profil", "arka", "goz", "yuz_on", "yuz_profil", "eller", "prop", "ayakkabi")
    monkeypatch.setattr(ks, "PANELLER", bozuk)
    with pytest.raises(ValueError, match="yuz_on"):
        kk._panel_plani(TARIF, "insan", "", "", "flux", None)


def test_sayfa_mekan_kartlarini_tariften_ayiklar(ortam, capsys):
    film, cagrilar, _ = ortam
    cont = {
        "locations": {"galata_gece": {"tr": "Galata Kulesi"}},
        "characters": {
            "ayse": {
                "description": "woman in her thirties, olive wool coat, dark boots, Galata stone steps",
            }
        },
    }
    (film / "continuity.json").write_text(json.dumps(cont), encoding="utf-8")
    kk.k_sayfa(_a())
    out = _json(capsys)
    assert any("galata" in a.lower() for a in out["ayiklanan"])
    for c in cagrilar:
        assert "galata" not in c["prompt"].lower(), (c["cikti"].stem, c["prompt"])
    sayfa = film / "01_bible" / "referans" / "karakter" / "ayse__sayfa__s42"
    veri = ks.sayfa_dogrula(film, sayfa, "ayse")
    assert any("galata" in a.lower() for a in veri["ayiklanan"])

    cagrilar.clear()
    kk.k_sayfa_panel(_pa(panel="profil", temel="on", talimat="straighten posture"))
    _json(capsys)
    assert "galata" not in cagrilar[-1]["prompt"].lower()

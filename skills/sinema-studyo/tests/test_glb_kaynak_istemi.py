"""3B kaynak istemi, onayli 2B karttan edit turetimi, zit fon, CIE-Lab kesim, maske sagligi, cozunurluk config ve donem dislamalari."""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _glb_kamera  # noqa: E402
import gorsel  # noqa: E402


def test_glb_atmosfer_temizle_duman_bulut_ay_atar():
    galata = (
        "1670 Constantinople Galata district at night under silver full moon breaking through heavy storm clouds, "
        "stone Galata Tower silhouette, wet narrow cobblestone alleys, drifting sea mist"
    )
    temiz = gorsel._glb_atmosfer_temizle(galata).lower()
    assert "galata tower" in temiz and "cobblestone" in temiz
    for yasak in ("moon", "cloud", "mist", "midnight", "at night"):
        assert yasak not in temiz


def test_glb_studyo_istemi_ic_mekan_kesit_ve_tas_dayatmaz():
    tavlon = (
        "cramped dark smoky lower gun deck (tavlon) of a 17th-century wooden galleon lined with heavy "
        "cast-bronze cannons, wet oak beams, glowing slow-match fuses, swirling black gunpowder smoke"
    )
    p = gorsel._glb_studyo_istemi("mekan", tavlon).lower()
    assert "cutaway set section" in p
    assert "stonework" not in p
    assert "square base" not in p
    assert "gunpowder smoke" not in p and "slow-match" not in p


def test_glb_studyo_istemi_dis_mekan_temiz_mimari():
    dis = "1670 Constantinople Galata district at night under silver full moon breaking through heavy storm clouds, stone Galata Tower"
    p = gorsel._glb_studyo_istemi("mekan", dis).lower()
    assert "environment set model" in p
    assert "cutaway set section" not in p
    assert "storm clouds" not in p and "full moon" not in p


def test_k_nesne_kilitli_glb_varsa_3b_uzerinden_edit_boyar(tmp_path, monkeypatch):
    import argparse
    import json
    import _glb_kamera

    film = tmp_path / "film"
    glb = film / "01_bible" / "referans" / "nesne" / "amat_kalyonu.glb"
    glb.parent.mkdir(parents=True, exist_ok=True)
    glb.write_bytes(b"glTF" + b"\x00" * 16)
    (film / "continuity.json").write_text(json.dumps({
        "donem": "1670 Ottoman maritime world",
        "objects": {
            "amat_kalyonu": {
                "description": "17th-century Ottoman war galleon with three masts",
                "glb": "01_bible/referans/nesne/amat_kalyonu.glb",
            }
        },
    }), encoding="utf-8")

    ham = film / "01_bible" / "referans" / "nesne" / "amat_kalyonu__glb_aday_ham" / "kareler" / "000000.png"
    ham.parent.mkdir(parents=True, exist_ok=True)
    ham.write_bytes(b"\x89PNG\r\n\x1a\n")
    monkeypatch.setattr(gorsel._ortak, "film_yolu", lambda _f: film)
    monkeypatch.setattr(_glb_kamera, "glb_acilar_render", lambda *a, **k: {0: ham})
    cagrilar = []
    monkeypatch.setattr(
        gorsel,
        "calistir_motor",
        lambda islem, prompt, cikti, w, h, seed, gorseller, dry, neg="": cagrilar.append((islem, str(cikti), list(gorseller), prompt)),
    )
    gorsel.k_nesne(argparse.Namespace(film=str(film), ad="amat_kalyonu", tarif=None, aday=1, seed=42, dry_run=True, negatif="", yol="otomatik"))
    assert len(cagrilar) == 1
    islem, cikti, gorseller, prompt = cagrilar[0]
    assert islem == "edit"
    assert "__glb_boyama__s42.png" in cikti
    assert len(gorseller) == 1
    assert "Preserve the exact 3D" in prompt



# ------------------------------------------------------------------ E: istem + donem dislamalari
def test_nesne_studyo_istemi_fonksiyonel_ad_basta_ve_architectural_yok():
    tarif = "17th-century hand-blown glass and turned oak hourglass, 28 cm tall"
    p = gorsel._glb_studyo_istemi("nesne", tarif)
    assert p.startswith(tarif)
    assert "material and construction detail" in p.lower()
    assert "architectural" not in p.lower()


def test_donem_17yy_ve_oncesi_negatif_otomatik_eklenir(monkeypatch):
    monkeypatch.setattr(gorsel._ortak, "ayarlar", lambda: {})
    for donem in ("1670 Ottoman Istanbul", "16xx maritime", "17th century Europe", "17. yy Osmanlı", "medieval castle", "ancient Rome"):
        neg = gorsel.negatif_listesi("nesne", {"donem": donem})
        assert "electric bulb" in neg
        assert "Phillips screw" in neg
        assert "modern typeface" in neg
    for donem in ("", "2026 contemporary Istanbul", "19th century London", "1985 Berlin"):
        neg = gorsel.negatif_listesi("nesne", {"donem": donem})
        assert "electric bulb" not in neg
        assert "Phillips screw" not in neg


# ------------------------------------------------------------------ B: zit fon
def test_glb_zit_fon_gorsel_parlakligina_gore_secer(tmp_path):
    acik_png = tmp_path / "acik.png"
    koyu_png = tmp_path / "koyu.png"
    cv2.imwrite(str(acik_png), np.full((120, 120, 3), 230, dtype=np.uint8))
    cv2.imwrite(str(koyu_png), np.full((120, 120, 3), 45, dtype=np.uint8))

    # Acik parlak gorsel -> orta-koyu fon
    assert gorsel._glb_zit_fon("dark wood box", acik_png) == "medium-dark neutral matte grey studio background"
    # Koyu gorsel + acik/saydam anahtar kelime (ornek: koyu fonlu 3-gorunumlu beyaz surahi karti) -> orta-koyu fon
    assert gorsel._glb_zit_fon("17th-century glazed white ceramic pitcher, white porcelain ewer", koyu_png) == (
        "medium-dark neutral matte grey studio background"
    )
    # Koyu gorsel + koyu nesne -> acik fon
    assert gorsel._glb_zit_fon("dark oiled-oak cannon carriage", koyu_png) == "light neutral matte grey studio background"


def test_glb_zit_fon_tarif_anahtar_kelime_yedegi():
    assert gorsel._glb_zit_fon("17th-century hand-blown glass hourglass") == "medium-dark neutral matte grey studio background"
    assert gorsel._glb_zit_fon("white porcelain vase with pearl glaze") == "medium-dark neutral matte grey studio background"
    assert gorsel._glb_zit_fon("dark cast-bronze naval cannon on oak carriage") == "light neutral matte grey studio background"


# ------------------------------------------------------------------ A & D: k_glb edit/t2i, bak yedek, config cozunurluk
def _sahte_glb_ortam(tmp_path, monkeypatch, cont, ayar=None):
    film = tmp_path / "film"
    (film / "01_bible" / "referans" / "nesne").mkdir(parents=True)
    (film / "01_bible" / "referans" / "karakter").mkdir(parents=True)
    (film / "continuity.json").write_text(json.dumps(cont), encoding="utf-8")
    monkeypatch.setattr(gorsel._ortak, "film_yolu", lambda f: film)
    monkeypatch.setattr(gorsel._ortak, "ayarlar", lambda: ayar if ayar is not None else {})
    monkeypatch.setattr(gorsel, "_mlx_gorsel_bosalt", lambda: None)

    motor_cagrilar = []

    def sahte_motor(islem, prompt, cikti, w, h, seed, gorseller, dry, negatif=""):
        motor_cagrilar.append(dict(islem=islem, prompt=prompt, cikti=Path(cikti), gorseller=[Path(g) for g in gorseller], negatif=negatif))
        Path(cikti).parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(cikti), np.full((64, 64, 3), 120, dtype=np.uint8))
        return cikti

    monkeypatch.setattr(gorsel, "calistir_motor", sahte_motor)

    glb_cagrilar = []

    def sahte_glb_uret(kaynak, hedef_glb, adim=30, cozunurluk=256):
        glb_cagrilar.append(dict(kaynak=Path(kaynak), hedef=Path(hedef_glb), adim=adim, cozunurluk=cozunurluk))
        Path(hedef_glb).parent.mkdir(parents=True, exist_ok=True)
        Path(hedef_glb).write_bytes(b"NEW_GLB")
        return hedef_glb

    oniz_kameralar = []

    def sahte_acilar(glb_yolu, kameralar, cikti_dir, **kw):
        oniz_kameralar.append(list(kameralar))
        return {}

    monkeypatch.setattr(_glb_kamera, "glb_uret", sahte_glb_uret)
    monkeypatch.setattr(_glb_kamera, "glb_acilar_render", sahte_acilar)
    return film, motor_cagrilar, glb_cagrilar, oniz_kameralar


def test_k_glb_onayli_2d_ref_varsa_edit_ile_turetir_ve_yedek_alir(tmp_path, monkeypatch):
    ref_rel = "01_bible/referans/nesne/kum_saati__gorunum__s42.png"
    cont = {
        "donem": "1670 Ottoman naval",
        "objects": {
            "kum_saati": {
                "description": "17th-century hand-blown glass and turned oak hourglass",
                "ref": ref_rel,
            }
        },
    }
    film, motor, glb, oniz = _sahte_glb_ortam(tmp_path, monkeypatch, cont, ayar={"glb": {"cozunurluk": 512}})
    ref_abs = film / ref_rel
    cv2.imwrite(str(ref_abs), np.full((100, 100, 3), 235, dtype=np.uint8))

    mevcut_glb = film / "01_bible" / "referans" / "nesne" / "kum_saati.glb"
    mevcut_glb.write_bytes(b"OLD_GLB_DATA")

    args = argparse.Namespace(film=str(film), nesne="kum_saati", grup="nesne", gorsel=None, adim=30, cozunurluk=None)
    gorsel.k_glb(args)

    assert len(motor) == 1
    assert motor[0]["islem"] == "edit"
    assert motor[0]["gorseller"] == [ref_abs.resolve()]
    assert motor[0]["cikti"].name == "kum_saati__3d_kaynak.png"
    assert "medium-dark neutral matte grey studio background" in motor[0]["prompt"]
    assert "image 1" in motor[0]["prompt"].lower()
    assert "electric bulb" in motor[0]["negatif"]

    assert len(glb) == 1
    assert glb[0]["cozunurluk"] == 512
    assert glb[0]["kaynak"].name == "kum_saati__3d_kaynak.png"
    assert all(c["dist"] == 2.75 for c in oniz[0])

    bak = mevcut_glb.with_name("kum_saati.glb.bak")
    assert bak.is_file() and bak.read_bytes() == b"OLD_GLB_DATA"
    assert mevcut_glb.read_bytes() == b"NEW_GLB"
    kayit = json.loads((film / "continuity.json").read_text(encoding="utf-8"))["objects"]["kum_saati"]
    assert kayit["kaynak_glb"] == "hunyuan3d-2.1"          # E14: lisans raporu bolge kisitini bu izden bilir


def test_k_glb_onayli_2d_ref_yoksa_uyari_basar_ve_t2i_duser(tmp_path, monkeypatch, capsys):
    cont = {"objects": {"top": {"description": "dark cast-bronze naval cannon"}}}
    film, motor, glb, _ = _sahte_glb_ortam(tmp_path, monkeypatch, cont, ayar={})

    args = argparse.Namespace(film=str(film), nesne="top", grup="nesne", gorsel=None, adim=30, cozunurluk=None)
    gorsel.k_glb(args)

    out = capsys.readouterr().out
    assert "UYARI: Onaylı 2B kart yok; tasarım 2D kartla eşleşmeyebilir." in out
    assert motor[0]["islem"] == "t2i"
    assert "light neutral matte grey studio background" in motor[0]["prompt"]
    assert glb[0]["cozunurluk"] == 384


def test_k_glb_karakter_kart_tek_gorunum_kirpar(tmp_path, monkeypatch):
    ref_rel = "01_bible/referans/karakter/reis__kart__s42.png"
    cont = {"characters": {"reis": {"description": "Ottoman captain", "ref": ref_rel}}}
    film, motor, _, _ = _sahte_glb_ortam(tmp_path, monkeypatch, cont, ayar={})
    ref_abs = film / ref_rel
    cv2.imwrite(str(ref_abs), np.full((100, 300, 3), 80, dtype=np.uint8))
    tek_abs = film / "01_bible" / "referans" / "karakter" / "reis__kart__s42__tek.png"
    cv2.imwrite(str(tek_abs), np.full((100, 100, 3), 80, dtype=np.uint8))
    monkeypatch.setattr(gorsel._referans, "tek_gorunum", lambda p: tek_abs)

    args = argparse.Namespace(film=str(film), nesne="reis", grup="karakter", gorsel=None, adim=30, cozunurluk=512)
    gorsel.k_glb(args)

    assert motor[0]["islem"] == "edit"
    assert motor[0]["gorseller"] == [tek_abs.resolve()]


# ------------------------------------------------------------------ C: CIE-Lab cutout + maske saglik kontrolu
def test_maske_cikar_lab_delik_doldurur_benek_atar_ve_alt_golge_budar():
    h, w = 200, 200
    img = np.full((h, w, 3), 210, dtype=np.uint8)
    # Orta koyu nesne (x=70..130, y=40..185) + icinde arka plan renginde delik (y=90..110, x=90..110)
    img[40:185, 70:130] = [40, 35, 30]
    img[90:110, 90:110] = [210, 210, 210]
    # Kucuk ayrik benek (koseye yakin)
    img[15:22, 15:22] = [30, 30, 30]
    # Alt %10 seritte genis yatay golge bandi (>%80 genislik, nesneye bagli)
    img[185:196, 10:190] = [110, 110, 110]

    fg, yontem = _glb_kamera.maske_cikar(img)
    assert yontem == "lab_4kenar"
    # Ic delik dolmus olmali
    assert bool(fg[100, 100]) is True
    # Ayrik kucuk benek atilmis olmali
    assert bool(fg[18, 18]) is False
    # Alt %10 genis golge bandinin yan kanatlari budanmis olmali
    assert bool(fg[190, 20]) is False
    assert bool(fg[190, 180]) is False

    rapor = _glb_kamera.maske_saglik_kontrol(fg)
    assert rapor["saglikli"] is True
    assert rapor["bottom_shadow_band"] is False
    assert rapor["edge_touch"] == 0


def test_maske_saglik_kontrol_uyarilari_yakalar():
    # 1) Cok kucuk maske
    kucuk = np.zeros((100, 100), dtype=bool)
    kucuk[48:52, 48:52] = True
    r1 = _glb_kamera.maske_saglik_kontrol(kucuk)
    assert r1["saglikli"] is False and any("fg_ratio" in u for u in r1["uyarilar"])

    # 2) Cok buyuk + 4 kenara degiyor
    buyuk = np.ones((100, 100), dtype=bool)
    r2 = _glb_kamera.maske_saglik_kontrol(buyuk)
    assert r2["edge_touch"] == 4 and any("fg_ratio" in u for u in r2["uyarilar"]) and any("edge_touch" in u for u in r2["uyarilar"])

    # 3) Alt %10 genis golge bandi
    golge = np.zeros((100, 100), dtype=bool)
    golge[20:90, 35:65] = True
    golge[92:98, 5:95] = True
    r3 = _glb_kamera.maske_saglik_kontrol(golge)
    assert r3["bottom_shadow_band"] is True and any("bottom_shadow_band" in u for u in r3["uyarilar"])


def test_cutout_olustur_hy3d_venv_smoke(tmp_path):
    ok, _ = _glb_kamera.hy3d_hazir()
    if not ok:
        return
    src = tmp_path / "prop.png"
    cut = tmp_path / "prop.cutout.png"
    img = np.full((160, 160, 3), 220, dtype=np.uint8)
    img[30:130, 50:110] = [50, 40, 35]
    cv2.imwrite(str(src), img)

    scripts_dir = str(Path(__file__).resolve().parent.parent / "scripts")
    r = subprocess.run(
        [
            str(_glb_kamera.HY3D_PYTHON),
            "-c",
            "import sys; sys.path.insert(0, sys.argv[1]); import _glb_kamera; _glb_kamera.cutout_olustur(sys.argv[2], sys.argv[3])",
            scripts_dir,
            str(src),
            str(cut),
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert r.returncode == 0, r.stderr
    assert cut.is_file()
    assert "CUTOUT_RAPOR:" in r.stdout
    if _glb_kamera._rembg_yerel_model_bul():
        assert '"yontem": "rembg"' in r.stdout
    out_img = cv2.imread(str(cut), cv2.IMREAD_UNCHANGED)
    assert out_img is not None and out_img.shape == (1024, 1024, 4)
    assert int(out_img[0, 0, 3]) == 0
    assert int(out_img[512, 512, 3]) == 255


def test_rembg_yerel_model_bul_iki_konumu_da_kontrol_eder(tmp_path, monkeypatch):
    rembg_home = tmp_path / "rembg_home"
    u2net_home = tmp_path / "u2net_home"
    monkeypatch.setenv("REMBG_HOME", str(rembg_home))
    monkeypatch.setenv("U2NET_HOME", str(u2net_home))
    assert _glb_kamera._rembg_yerel_model_bul() is None

    # Kucuk/yarim dosya yok sayilir
    (u2net_home).mkdir(parents=True)
    (u2net_home / "u2net.onnx").write_bytes(b"0" * 1024)
    assert _glb_kamera._rembg_yerel_model_bul() is None

    # ~/.rembg/models/<model>/*.onnx >= 50 MB taninir
    bria = rembg_home / "models" / "bria-rmbg" / "bria-rmbg.onnx"
    bria.parent.mkdir(parents=True)
    with bria.open("wb") as f:
        f.truncate(55_000_000)
    assert _glb_kamera._rembg_yerel_model_bul() == "bria-rmbg"

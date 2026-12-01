"""Miks (-14 LUFS MP4) gercekten MEVCUT kurguya mi ait? Kurgu cikti yanina `.kaynak.json` imzasi yazar (edit.json'un klip ve ses seritleri
+ bunlarin dosya icerikleri). Kurgu, ses veya take degisince imza uyusmaz: eski miks 'tamam' sayilmaz."""
import json

import _miks_kaynak as mk


def _film(tmp_path):
    film = tmp_path / "f"
    for d in ("04_cekim/takes", "05_kurgu/rough", "06_ses/muzik"):
        (film / d).mkdir(parents=True)
    (film / "04_cekim/takes/a.mp4").write_bytes(b"clip-a")
    (film / "04_cekim/takes/b.mp4").write_bytes(b"clip-b")
    (film / "06_ses/muzik/MX.wav").write_bytes(b"music")
    ed = {"fps": 24, "cozunurluk": [1920, 1080],
          "klipler": [{"shot": "a", "take": "04_cekim/takes/a.mp4"}, {"shot": "b", "take": "04_cekim/takes/b.mp4", "gecis": "dissolve", "gecis_sn": 0.25}],
          "ses": [{"dosya": "06_ses/muzik/MX.wav", "at": 0.0, "rol": "music", "gain_db": 0}], "klip_sesi_db": None}
    (film / "05_kurgu/edit.json").write_text(json.dumps(ed), encoding="utf-8")
    return film


def _rough(film, ad="f_rough_v1.mp4", icerik=b"rough"):
    p = film / "05_kurgu/rough" / ad
    p.write_bytes(icerik)
    return p


def test_kayit_yoksa_kayitsiz_ve_tamam_sayilmaz(tmp_path):
    film = _film(tmp_path)
    p = _rough(film, "f_rough_v1_14LUFS.mp4")
    assert mk.denetle(film, p)[0] == "kayitsiz"


def test_imza_eslesince_tamam(tmp_path):
    film = _film(tmp_path)
    p = _rough(film)
    mk.yaz(p, film)
    assert mk.denetle(film, p)[0] == "tamam"


def test_edit_take_veya_ses_degisince_bayat(tmp_path):
    film = _film(tmp_path)
    p = _rough(film)
    mk.yaz(p, film)
    (film / "04_cekim/takes/b.mp4").write_bytes(b"clip-b-yeni")
    d, neden = mk.denetle(film, p)
    assert d == "bayat" and "04_cekim/takes/b.mp4" in neden
    (film / "04_cekim/takes/b.mp4").write_bytes(b"clip-b")
    assert mk.denetle(film, p)[0] == "tamam"
    ed = json.loads((film / "05_kurgu/edit.json").read_text(encoding="utf-8"))
    ed["ses"][0]["gain_db"] = -3
    (film / "05_kurgu/edit.json").write_text(json.dumps(ed), encoding="utf-8")
    assert mk.denetle(film, p)[0] == "bayat"


def test_miks_14lufs_kaynak_rough_degisirse_bayat(tmp_path):
    film = _film(tmp_path)
    rough = _rough(film)
    mk.yaz(rough, film)
    miks = _rough(film, "f_rough_v1_14LUFS.mp4", b"loud")
    mk.yaz_miks(miks, rough)
    assert mk.denetle(film, miks)[0] == "tamam"
    rough.write_bytes(b"rough-yeniden-render")
    assert mk.denetle(film, miks)[0] == "bayat"


def test_miks_kaynak_roughu_kayitsizsa_miks_de_kayitsiz(tmp_path):
    film = _film(tmp_path)
    rough = _rough(film)
    miks = _rough(film, "f_rough_v1_14LUFS.mp4", b"loud")
    mk.yaz_miks(miks, rough)                      # rough imzasiz
    assert mk.denetle(film, miks)[0] == "kayitsiz"


def test_en_yeni_miks_surum_sayisina_gore_secilir(tmp_path):
    film = _film(tmp_path)
    for ad in ("f_rough_v2_14LUFS.mp4", "f_rough_v10_14LUFS.mp4", "f_rough_v9_14LUFS.mp4", "f_rough_v11.mp4"):
        _rough(film, ad)
    assert mk.en_yeni_miks(film).name == "f_rough_v10_14LUFS.mp4"
    assert mk.en_yeni_miks(tmp_path / "bos") is None


# ---- fail-closed: bagli dosya yoksa, cikti silindi/degistirildiyse, kayit eskiyse asla "tamam"
def test_bagli_dosya_hem_kayitta_hem_simdi_yoksa_tamam_degil(tmp_path):
    film = _film(tmp_path)
    (film / "06_ses/muzik/MX.wav").unlink()                     # yaz sirasinda bagli dosya zaten yok
    p = _rough(film)
    mk.yaz(p, film)
    d, neden = mk.denetle(film, p)
    assert d == "bayat" and "06_ses/muzik/MX.wav" in neden and "yok" in neden


def test_bagli_dosya_sonradan_silinirse_bayat(tmp_path):
    film = _film(tmp_path)
    p = _rough(film)
    mk.yaz(p, film)
    (film / "04_cekim/takes/a.mp4").unlink()
    d, neden = mk.denetle(film, p)
    assert d == "bayat" and "04_cekim/takes/a.mp4" in neden


def test_cikti_mp4_silinirse_yan_dosya_olsa_da_tamam_degil(tmp_path):
    film = _film(tmp_path)
    p = _rough(film)
    mk.yaz(p, film)
    p.unlink()
    d, neden = mk.denetle(film, p)
    assert d == "bayat" and "yok" in neden


def test_cikti_mp4_baska_dosyayla_degistirilirse_bayat(tmp_path):
    film = _film(tmp_path)
    p = _rough(film)
    mk.yaz(p, film)
    p.write_bytes(b"baska bir video")
    d, neden = mk.denetle(film, p)
    assert d == "bayat" and "degismis" in neden


def test_miks_mp4_silinir_veya_degisirse_bayat(tmp_path):
    film = _film(tmp_path)
    rough = _rough(film)
    mk.yaz(rough, film)
    miks = _rough(film, "f_rough_v1_14LUFS.mp4", b"loud")
    mk.yaz_miks(miks, rough)
    miks.write_bytes(b"baska-miks")
    assert mk.denetle(film, miks)[0] == "bayat"
    miks.unlink()
    assert mk.denetle(film, miks)[0] == "bayat"


def test_cikti_ozeti_olmayan_eski_kayit_guvenilmez_kayitsiz(tmp_path):
    film = _film(tmp_path)
    p = _rough(film)
    yol = mk.yaz(p, film)
    kayit = json.loads(yol.read_text(encoding="utf-8"))
    del kayit["cikti_ozet"]
    yol.write_text(json.dumps(kayit), encoding="utf-8")
    assert mk.denetle(film, p)[0] == "kayitsiz"


def _sayac(monkeypatch):
    cagri = []
    gercek = mk._hash_hesapla

    def sarmal(yol):
        cagri.append(str(yol))
        return gercek(yol)

    monkeypatch.setattr(mk, "_hash_hesapla", sarmal)
    mk._OZET_ONBELLEK.clear()
    return cagri


def test_ozet_degismeyen_dosyada_bir_kez_hesaplanir(tmp_path, monkeypatch):
    cagri = _sayac(monkeypatch)
    p = tmp_path / "a.bin"
    p.write_bytes(b"icerik")
    assert mk._dosya_ozeti(p) == mk._dosya_ozeti(p)
    assert len(cagri) == 1


def test_ozet_dosya_degisince_yeniden_hesaplanir(tmp_path, monkeypatch):
    cagri = _sayac(monkeypatch)
    p = tmp_path / "a.bin"
    p.write_bytes(b"bir")
    ilk = mk._dosya_ozeti(p)
    p.write_bytes(b"iki-daha-uzun")
    ikinci = mk._dosya_ozeti(p)
    assert ilk != ikinci
    assert len(cagri) == 2


def test_ozet_eksik_dosya_onbellege_alinmaz(tmp_path, monkeypatch):
    cagri = _sayac(monkeypatch)
    p = tmp_path / "yok.bin"
    assert mk._dosya_ozeti(p) == "yok"
    p.write_bytes(b"geldi")
    assert mk._dosya_ozeti(p) != "yok"
    assert len(cagri) == 1
    assert not any(k[0] == str(p) and k[1] == 0 for k in mk._OZET_ONBELLEK)


def test_ozet_onbellek_sinirlidir(tmp_path, monkeypatch):
    _sayac(monkeypatch)
    for i in range(mk._OZET_ONBELLEK_SINIR + 5):
        p = tmp_path / f"{i}.bin"
        p.write_bytes(b"x")
        mk._dosya_ozeti(p)
    assert len(mk._OZET_ONBELLEK) <= mk._OZET_ONBELLEK_SINIR

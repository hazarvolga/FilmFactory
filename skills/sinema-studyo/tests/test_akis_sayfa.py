"""Akis sayfa modeli: _akis ciktisini 4 gorunur duruma cevirir, kilit kaydini tutar, hicbir sey yazmaz."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _akis  # noqa: E402
import _akis_sayfa  # noqa: E402
from test_akis import _film  # noqa: E402

SIRA = ["temel", "anlatim", "gorsel_kurallar", "sahneler", "kimlikler", "senaryo", "gorsel_kimlik", "kapilar"]


def _sahte(monkeypatch, durumlar):
    """durumlar: id -> 'yapildi' | 'yapildi+bayat' | 'simdi' | 'kilitli' (sirayla _akis ciktisi)."""
    def hesapla(film):
        adimlar = []
        for i in SIRA:
            d = durumlar.get(i, "kilitli")
            adimlar.append({"id": i, "ad": i.upper(), "grup": "g", "durum": d.split("+")[0], "ozet": f"ozet-{i}",
                            "neden": f"neden-{i}", "eylem": "e", "hedef": f"#{i}", "onay": False, "onay_eylem": "",
                            "kilit_nedeni": "", "bayat": d.endswith("+bayat")})
        return {"film": "x", "adimlar": adimlar}
    monkeypatch.setattr(_akis, "hesapla", hesapla)


def _d(sonuc):
    return {a["id"]: a["durum"] for a in sonuc["adimlar"]}


def _bekleyen(sonuc):
    return [a["id"] for a in sonuc["adimlar"] if a["durum"] == "bekleniyor"]


def test_bos_film_simdi_temel(tmp_path):
    r = _akis_sayfa.hesapla_sayfa(tmp_path / "yok")
    assert r["simdi"] == "temel" and _bekleyen(r) == ["temel"]
    assert r["toplam"] == 8 and r["yapilan"] == 0


def test_gercek_film_temel_ve_anlatim_yapildi(tmp_path):
    r = _akis_sayfa.hesapla_sayfa(_film(tmp_path, sahne=2))
    assert _d(r)["temel"] == _d(r)["anlatim"] == "yapildi"
    assert r["simdi"] == "gorsel_kurallar" and r["yapilan"] == 2
    assert {"id", "ad", "aciklama", "durum", "ozet", "bagli_adimlar", "sert_kapi", "kilit", "hedef", "eylem", "onay"} <= set(r["adimlar"][0])


def test_uc_yapildi_bir_bayat_simdi_bayat_adim(tmp_path, monkeypatch):
    _sahte(monkeypatch, {"temel": "yapildi", "anlatim": "yapildi", "gorsel_kurallar": "yapildi+bayat", "sahneler": "simdi"})
    r = _akis_sayfa.hesapla_sayfa(tmp_path)
    assert r["simdi"] == "gorsel_kurallar"
    assert _d(r)["gorsel_kurallar"] == "bekleniyor"
    assert _d(r)["sahneler"] == "sirada"
    assert r["yapilan"] == 2
    assert next(a for a in r["adimlar"] if a["id"] == "anlatim")["aciklama"] == "neden-anlatim"


def test_iki_bayat_biri_bekleniyor_biri_eskimis(tmp_path, monkeypatch):
    _sahte(monkeypatch, {"temel": "yapildi+bayat", "anlatim": "yapildi+bayat", "gorsel_kurallar": "simdi"})
    r = _akis_sayfa.hesapla_sayfa(tmp_path)
    assert _d(r)["temel"] == "bekleniyor" and _d(r)["anlatim"] == "eskimis"
    assert _d(r)["gorsel_kurallar"] == "sirada"
    assert _bekleyen(r) == ["temel"] and r["simdi"] == "temel"


def test_bayat_adim_sonrasi_yapildi_eskimis_kalir(tmp_path, monkeypatch):
    _sahte(monkeypatch, {"temel": "yapildi", "anlatim": "yapildi+bayat", "gorsel_kurallar": "yapildi+bayat", "sahneler": "simdi"})
    r = _akis_sayfa.hesapla_sayfa(tmp_path)
    assert _d(r)["anlatim"] == "bekleniyor" and _d(r)["gorsel_kurallar"] == "eskimis"


def test_hepsi_yapildi_bekleyen_yok(tmp_path, monkeypatch):
    _sahte(monkeypatch, {i: "yapildi" for i in SIRA})
    r = _akis_sayfa.hesapla_sayfa(tmp_path)
    assert r["simdi"] is None and _bekleyen(r) == [] and r["yapilan"] == 8


def test_her_sonucta_tek_bekleniyor(tmp_path, monkeypatch):
    for sayi in range(0, 8):
        d = {i: "yapildi" for i in SIRA[:sayi]}
        d[SIRA[sayi]] = "simdi"
        _sahte(monkeypatch, d)
        assert len(_bekleyen(_akis_sayfa.hesapla_sayfa(tmp_path))) == 1


def test_bagli_adimlar_ve_sert_kapi_workflowdan(tmp_path):
    r = _akis_sayfa.hesapla_sayfa(tmp_path)
    kapilar = next(a for a in r["adimlar"] if a["id"] == "kapilar")
    assert kapilar["sert_kapi"] is True and kapilar["bagli_adimlar"] == ["senaryo", "gorsel_kimlik"]


def test_kilit_yaz_roundtrip_nedenle(tmp_path):
    film = _film(tmp_path, sahne=2)
    _akis_sayfa.kilit_yaz(film, "sahneler", True, "  once sahneye bakacagim  ")
    veri = json.loads((film / "00_brief" / "akis_kilit.json").read_text(encoding="utf-8"))
    assert veri["acik_adimlar"] == ["sahneler"] and veri["tumu_acik"] is False
    assert veri["kayitlar"][0]["neden"] == "once sahneye bakacagim" and veri["kayitlar"][0]["zaman"]
    r = _akis_sayfa.hesapla_sayfa(film)
    s = next(a for a in r["adimlar"] if a["id"] == "sahneler")
    assert s["kilit"] == "acik" and s["durum"] == "sirada"
    assert r["kilit"]["kayitlar"][0]["adim"] == "sahneler"
    _akis_sayfa.kilit_yaz(film, "sahneler", False, "geri kapat")
    assert next(a for a in _akis_sayfa.hesapla_sayfa(film)["adimlar"] if a["id"] == "sahneler")["kilit"] == "sirali"


@pytest.mark.parametrize("neden", ["", "   ", None])
def test_bos_neden_reddedilir(tmp_path, neden):
    with pytest.raises(ValueError):
        _akis_sayfa.kilit_yaz(_film(tmp_path), "sahneler", True, neden)
    assert not (tmp_path / "film" / "00_brief" / "akis_kilit.json").exists()


def test_bilinmeyen_ve_sert_kapi_adimi_reddedilir(tmp_path):
    film = _film(tmp_path)
    with pytest.raises(ValueError):
        _akis_sayfa.kilit_yaz(film, "yok_boyle", True, "neden")
    with pytest.raises(ValueError):
        _akis_sayfa.kilit_yaz(film, "kapilar", True, "neden")


def test_tumu_acik_sert_kapiyi_acmaz(tmp_path):
    film = _film(tmp_path, sahne=2)
    _akis_sayfa.kilit_yaz(film, None, True, "hepsini gormek istiyorum")
    r = _akis_sayfa.hesapla_sayfa(film)
    assert r["kilit"]["tumu_acik"] is True
    k = {a["id"]: a for a in r["adimlar"]}
    assert k["kapilar"]["kilit"] == "sirali" and k["kapilar"]["durum"] == "sirada"
    assert k["senaryo"]["kilit"] == "acik" and k["senaryo"]["durum"] == "sirada"


@pytest.mark.parametrize("icerik", ["{bozuk", "[]", '"x"', '{"tumu_acik": "evet", "acik_adimlar": 5, "kayitlar": {}}', ""])
def test_bozuk_kilit_dosyasi_varsayilan(tmp_path, icerik):
    film = _film(tmp_path, sahne=2)
    (film / "00_brief" / "akis_kilit.json").write_text(icerik, encoding="utf-8")
    r = _akis_sayfa.hesapla_sayfa(film)
    assert all(a["kilit"] == "sirali" for a in r["adimlar"])
    assert r["kilit"] == {"tumu_acik": False, "kayitlar": []}


def test_bozuk_kilit_uzerine_yazilabilir(tmp_path):
    film = _film(tmp_path)
    (film / "00_brief" / "akis_kilit.json").write_text("{bozuk", encoding="utf-8")
    _akis_sayfa.kilit_yaz(film, "sahneler", True, "neden")
    assert _akis_sayfa.hesapla_sayfa(film)["kilit"]["kayitlar"][0]["adim"] == "sahneler"


def test_hesapla_sayfa_dosya_yazmaz(tmp_path):
    film = _film(tmp_path, sahne=2)
    _akis_sayfa.kilit_yaz(film, "sahneler", True, "neden")

    def liste():
        return sorted((str(p.relative_to(film)), p.stat().st_mtime_ns, p.stat().st_size) for p in film.rglob("*"))
    once = liste()
    _akis_sayfa.hesapla_sayfa(film)
    assert liste() == once
    bos = tmp_path / "bos"
    _akis_sayfa.hesapla_sayfa(bos)
    assert not bos.exists()


def _kilit_dosyasi(film, **alanlar):
    veri = {"tumu_acik": False, "acik_adimlar": [], "kayitlar": [], **alanlar}
    (film / "00_brief").mkdir(parents=True, exist_ok=True)
    (film / "00_brief" / "akis_kilit.json").write_text(json.dumps(veri), encoding="utf-8")


def _k(sonuc, adim):
    return next(a for a in sonuc["adimlar"] if a["id"] == adim)


def test_kilit_temizle_yapilan_adimi_siler_ve_tekrar_sirali(tmp_path, monkeypatch):
    film = tmp_path / "film"
    film.mkdir()
    _sahte(monkeypatch, {"temel": "yapildi", "anlatim": "simdi"})
    _akis_sayfa.kilit_yaz(film, "sahneler", True, "once bakacagim")
    _sahte(monkeypatch, {i: "yapildi" for i in SIRA[:4]} | {"kimlikler": "simdi"})
    assert _akis_sayfa.kilit_temizle(film) is True
    assert _akis_sayfa.kilit_oku(film)["acik_adimlar"] == []
    assert _akis_sayfa.kilit_temizle(film) is False
    _sahte(monkeypatch, {"temel": "yapildi+bayat", "anlatim": "yapildi", "gorsel_kurallar": "yapildi", "sahneler": "yapildi", "kimlikler": "simdi"})
    assert _k(_akis_sayfa.hesapla_sayfa(film), "sahneler")["kilit"] == "sirali"
    _sahte(monkeypatch, {"temel": "simdi"})
    assert _k(_akis_sayfa.hesapla_sayfa(film), "sahneler")["kilit"] == "sirali"


def test_yapilmis_adim_dosyada_olsa_da_sirali(tmp_path, monkeypatch):
    _kilit_dosyasi(tmp_path, acik_adimlar=["anlatim", "sahneler"], tumu_acik=True)
    _sahte(monkeypatch, {"temel": "yapildi", "anlatim": "yapildi", "gorsel_kurallar": "simdi"})
    r = _akis_sayfa.hesapla_sayfa(tmp_path)
    assert _k(r, "anlatim")["kilit"] == "sirali"
    assert _k(r, "gorsel_kurallar")["kilit"] == "sirali"   # bekleniyor adima kilit gerekmez
    assert _k(r, "sahneler")["kilit"] == "acik"


def test_kilit_temizle_hepsi_yapilinca_tumu_acik_sifirlanir(tmp_path, monkeypatch):
    _kilit_dosyasi(tmp_path, tumu_acik=True)
    _sahte(monkeypatch, {i: "yapildi" for i in SIRA})
    assert _akis_sayfa.kilit_temizle(tmp_path) is True
    assert _akis_sayfa.kilit_oku(tmp_path)["tumu_acik"] is False


def test_kayitlar_son_elli_satirla_sinirli(tmp_path, monkeypatch):
    film = tmp_path / "film"
    film.mkdir()
    _sahte(monkeypatch, {"temel": "simdi"})
    for i in range(55):
        _akis_sayfa.kilit_yaz(film, "sahneler", i % 2 == 0, f"neden {i}")
    kayit = _akis_sayfa.kilit_oku(film)["kayitlar"]
    assert len(kayit) == 50 and kayit[0]["neden"] == "neden 5" and kayit[-1]["neden"] == "neden 54"


def test_kilitli_bayat_adim_eskimis(tmp_path, monkeypatch):
    _sahte(monkeypatch, {"temel": "yapildi", "anlatim": "simdi", "gorsel_kurallar": "kilitli+bayat"})
    r = _akis_sayfa.hesapla_sayfa(tmp_path)
    assert _d(r)["anlatim"] == "bekleniyor" and _d(r)["gorsel_kurallar"] == "eskimis"
    assert len(_bekleyen(r)) == 1


def test_kilit_yaz_olmayan_film_klasorunu_olusturmaz(tmp_path):
    with pytest.raises(ValueError):
        _akis_sayfa.kilit_yaz(tmp_path / "yok", "sahneler", True, "neden")
    assert not (tmp_path / "yok").exists()


# --- sonraki_ekran: _akis degeri aynen gecer, eksik/bozuksa workflow varsayilani ---
def _ekran_gecerli(e):
    return isinstance(e, dict) and isinstance(e.get("sekme"), str) and e["sekme"] and isinstance(e.get("ad"), str) and e["ad"]


def test_sonraki_ekran_gercek_sablon_film(tmp_path):
    r = _akis_sayfa.hesapla_sayfa(_film(tmp_path, sahne=2))
    assert r["sonraki_ekran"]["sekme"] == "storyboard"
    assert r["sonraki_ekran"]["ad"]


def test_sonraki_ekran_bos_filmde_de_var(tmp_path):
    r = _akis_sayfa.hesapla_sayfa(tmp_path / "yok")
    assert r["sonraki_ekran"] == {"sekme": "storyboard", "ad": "Niyet ve storyboard"}


def test_sonraki_ekran_tum_adimlar_yapildi_da_var(tmp_path, monkeypatch):
    _sahte(monkeypatch, {i: "yapildi" for i in SIRA})
    r = _akis_sayfa.hesapla_sayfa(tmp_path)
    assert r["simdi"] is None and _ekran_gecerli(r["sonraki_ekran"])


def test_sonraki_ekran_akis_degerini_aynen_gecirir(tmp_path, monkeypatch):
    gercek = _akis.hesapla

    def hesapla(film):
        return {**gercek(film), "sonraki_ekran": {"sekme": "kurgu", "ad": "Kurgu"}}
    monkeypatch.setattr(_akis, "hesapla", hesapla)
    assert _akis_sayfa.hesapla_sayfa(tmp_path)["sonraki_ekran"] == {"sekme": "kurgu", "ad": "Kurgu"}


@pytest.mark.parametrize("bozuk", [None, "storyboard", {}, {"sekme": "x"}, {"sekme": 1, "ad": "a"}, {"sekme": "", "ad": "a"}])
def test_sonraki_ekran_eksik_ya_da_bozuksa_varsayilan(tmp_path, monkeypatch, bozuk):
    gercek = _akis.hesapla

    def hesapla(film):
        s = {**gercek(film)}
        s.pop("sonraki_ekran", None)
        if bozuk is not None:
            s["sonraki_ekran"] = bozuk
        return s
    monkeypatch.setattr(_akis, "hesapla", hesapla)
    assert _akis_sayfa.hesapla_sayfa(tmp_path)["sonraki_ekran"] == _akis.tanim()["sonraki_ekran"]


def test_film_turu_brief_tur_satirindan_gelir(tmp_path):
    film = _film(tmp_path, sahne=1)
    brief = film / "00_brief" / "brief.md"
    brief.write_text(brief.read_text(encoding="utf-8") + "\n- **Tür:** Fragman\n", encoding="utf-8")
    assert _akis_sayfa.hesapla_sayfa(film)["film_tur"] == "Fragman"


def test_film_turu_yoksa_none(tmp_path):
    assert _akis_sayfa.hesapla_sayfa(tmp_path / "yok")["film_tur"] is None

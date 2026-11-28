"""Gerceklik kritik nesne: Wikimedia Commons kaynak arama, lisans suzgeci ve goru modeliyle eleme.

Fiksturler gercek Commons yaniti bicimindedir (27.11.2026 sorgusu: sonuclara PDF'ler, kucuk gorseller ve
lisanssiz kayitlar karisiyor; sira gurultulu). Test agsiz calisir: getir ve gonder enjekte edilir.
"""
import json
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _kaynak  # noqa: E402

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32
JPG = b"\xff\xd8\xff\xe0" + b"0" * 32


def _sayfa(index, baslik, mime="image/jpeg", w=1963, lisans="Public domain", artist="<a href='x'>J. Painter</a>", thumb=True):
    em = {}
    if lisans is not None:
        em["LicenseShortName"] = {"value": lisans}
        em["LicenseUrl"] = {"value": "https://creativecommons.org/licenses/by-sa/4.0"}
    if artist is not None:
        em["Artist"] = {"value": artist}
    em["ImageDescription"] = {"value": "<p>A <b>galleon</b> at sea</p>"}
    ii = {"width": w, "height": 1488, "mime": mime, "url": f"https://upload.wikimedia.org/{index}.jpg", "extmetadata": em}
    if thumb:
        ii["thumburl"] = f"https://thumb.wikimedia.org/{index}/1024px.jpg"
    return {"pageid": index, "ns": 6, "title": f"File:{baslik}", "index": index, "imageinfo": [ii]}


def _yanit(*sayfalar):
    return json.dumps({"batchcomplete": "", "query": {"pages": {str(s["pageid"]): s for s in sayfalar}}})


FIKSTUR = _yanit(
    _sayfa(3, "Our navy and the Barbary corsairs.pdf", mime="application/pdf", w=610),
    _sayfa(1, "Ottoman galleon.jpg", w=5760, lisans="CC BY-SA 4.0"),
    _sayfa(2, "Capture of a Turkish galleon 1650.jpg"),
    _sayfa(4, "Tiny galleon icon.png", mime="image/png", w=300),
    _sayfa(5, "Galleon NC.jpg", lisans="CC BY-NC 4.0"),
    _sayfa(6, "Galleon no license.jpg", lisans=None),
)


@pytest.mark.parametrize("ad", ["Public domain", "CC0", "CC BY 2.0", "CC BY-SA 4.0", "CC BY-SA 3.0 de", "PD-old-70", "cc by 4.0"])
def test_lisans_uygun(ad):
    assert _kaynak.lisans_uygun(ad)


@pytest.mark.parametrize("ad", ["CC BY-NC 4.0", "CC BY-ND 2.0", "CC BY-NC-SA 3.0", "GFDL", "Fair use", "", None, "All rights reserved"])
def test_lisans_uygun_degil(ad):
    assert not _kaynak.lisans_uygun(ad)


def test_ayikla_pdf_kucuk_ve_lisanssizi_eler_siralamayi_korur():
    adaylar = _kaynak.ayikla(json.loads(FIKSTUR))
    assert [a["baslik"] for a in adaylar] == ["Ottoman galleon.jpg", "Capture of a Turkish galleon 1650.jpg"]
    a = adaylar[0]
    assert a["lisans"] == "CC BY-SA 4.0" and a["lisans_url"].startswith("https://creativecommons.org")
    assert a["yazar"] == "J. Painter" and a["aciklama"] == "A galleon at sea"          # HTML temizlenir
    assert a["sayfa_url"] == "https://commons.wikimedia.org/wiki/File:Ottoman_galleon.jpg"
    assert a["dosya_url"] == "https://thumb.wikimedia.org/1/1024px.jpg" and a["mime"] == "image/jpeg"


def test_ayikla_bos_ve_bozuk_yanit():
    assert _kaynak.ayikla({}) == [] and _kaynak.ayikla({"query": {}}) == []


def test_ara_dogru_istek_kurar_ve_agi_enjekte_eder():
    gorulen = []

    def getir(url):
        gorulen.append(url)
        return FIKSTUR.encode()

    adaylar = _kaynak.ara("Ottoman galleon", limit=6, getir=getir)
    assert len(adaylar) == 2
    url = gorulen[0]
    assert url.startswith("https://commons.wikimedia.org/w/api.php?") and "generator=search" in url
    assert "gsrnamespace=6" in url and "extmetadata" in url and "gsrsearch=Ottoman+galleon" in url


def test_ara_ag_hatasi_kaynak_hatasi_olur():
    def getir(url):
        raise OSError("offline")

    with pytest.raises(_kaynak.KaynakHatasi):
        _kaynak.ara("galleon", getir=getir)


def _gonder(sorgular=("Ottoman galleon", "galleon ship painting"), puanlar=None):
    puanlar = list(puanlar or [8, 3])

    def gonder(govde):
        mesaj = govde["messages"][-1]["content"]
        if isinstance(mesaj, list):                      # goru istegi
            p = puanlar.pop(0)
            return {"choices": [{"message": {"content": json.dumps({"puan": p, "gerekce": f"puan {p}"})}}]}
        return {"choices": [{"message": {"content": json.dumps({"sorgular": list(sorgular)})}}]}

    return gonder


def test_sorgular_ingilizce_ve_en_fazla_uc():
    s = _kaynak.sorgular("a 17th century Ottoman galleon", gonder=_gonder(("a", "b", "c", "d", "kalyon gemisi tarihi")))
    assert s == ["a", "b", "c"]
    assert _kaynak.sorgular("x", gonder=_gonder(("kalyon gemisi çizimi",))) == []         # Turkce sorgu dis servise gitmez


def test_puanla_sinirlar(tmp_path):
    p = tmp_path / "a.png"
    p.write_bytes(PNG)

    def yanit(puan):
        return lambda g: {"choices": [{"message": {"content": json.dumps({"puan": puan, "gerekce": "iyi"})}}]}

    assert _kaynak.puanla(p, "galleon", gonder=yanit(14)) == {"puan": 10, "gerekce": "iyi"}
    assert _kaynak.puanla(p, "galleon", gonder=yanit(-3))["puan"] == 0


def _film(tmp_path):
    film = tmp_path / "f"
    film.mkdir()
    (film / "continuity.json").write_text(json.dumps({"objects": {"galyon": {"description": "ottoman galleon"}}}), encoding="utf-8")
    return film


def _getir_ag(film_yanit):
    def getir(url):
        if "api.php" in url:
            return film_yanit.encode()
        return PNG if url.endswith(".png") else JPG

    return getir


def test_kaynak_bul_indirir_puanlar_eler_ve_kunye_yazar(tmp_path):
    film = _film(tmp_path)
    kayitlar = _kaynak.kaynak_bul(film, "galyon", "ottoman galleon", getir=_getir_ag(FIKSTUR), gonder=_gonder(puanlar=[8, 3]))
    assert [k["puan"] for k in kayitlar] == [8]                   # puani 3 olan (alakasiz) elendi ve dosyasi silindi
    k = kayitlar[0]
    assert k["dosya"] == "01_bible/referans/nesne/galyon__foto__1.jpg"
    assert (film / k["dosya"]).read_bytes() == JPG
    kunye = json.loads((film / (k["dosya"] + ".kaynak.json")).read_text(encoding="utf-8"))
    assert kunye["lisans"] == "CC BY-SA 4.0" and kunye["puan"] == 8 and kunye["durum"] == "aday"
    assert kunye["sayfa_url"].startswith("https://commons.wikimedia.org/wiki/File:") and kunye["sorgu"] == "Ottoman galleon"
    assert sorted(p.name for p in (film / "01_bible/referans/nesne").iterdir()) == [
        "galyon__foto__1.jpg", "galyon__foto__1.jpg.kaynak.json"]


def test_kaynak_bul_ag_yoksa_hata_ve_dosya_birakmaz(tmp_path):
    film = _film(tmp_path)

    def getir(url):
        raise OSError("offline")

    with pytest.raises(_kaynak.KaynakHatasi):
        _kaynak.kaynak_bul(film, "galyon", "ottoman galleon", getir=getir, gonder=_gonder())
    assert not (film / "01_bible").exists()


def test_kaynak_bul_uygun_aday_yoksa_kaynak_yok_isaretler(tmp_path):
    film = _film(tmp_path)
    bos = _yanit(_sayfa(1, "Doc.pdf", mime="application/pdf"))
    assert _kaynak.kaynak_bul(film, "galyon", "ottoman galleon", getir=_getir_ag(bos), gonder=_gonder()) == []
    c = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    assert c["objects"]["galyon"]["kaynak_yok"] == "uygun aday bulunamadi"


def test_en_iyi_esigi_kullanir():
    assert _kaynak.en_iyi([{"puan": 5}, {"puan": 4}]) is None
    assert _kaynak.en_iyi([{"puan": 7, "dosya": "a"}, {"puan": 9, "dosya": "b"}])["dosya"] == "b"


def test_kaynak_sec_surekliligi_ve_kunyeyi_gunceller(tmp_path):
    film = _film(tmp_path)
    kayitlar = _kaynak.kaynak_bul(film, "galyon", "ottoman galleon", getir=_getir_ag(FIKSTUR), gonder=_gonder(puanlar=[8, 7]))
    assert len(kayitlar) == 2
    secilen = _kaynak.kaynak_sec(film, "galyon", kayitlar[1]["dosya"], "yonetmen")
    c = json.loads((film / "continuity.json").read_text(encoding="utf-8"))["objects"]["galyon"]
    assert c["kaynak_secili"] == kayitlar[1]["dosya"] and c["kaynak_secim"] == "yonetmen" and "kaynak_yok" not in c
    assert secilen["durum"] == "secili"
    durumlar = {k["dosya"]: k["durum"] for k in _kaynak.kaynaklari_oku(film, "galyon")}
    assert durumlar == {kayitlar[0]["dosya"]: "aday", kayitlar[1]["dosya"]: "secili"}


def test_kaynak_sec_baska_nesnenin_dosyasini_reddeder(tmp_path):
    film = _film(tmp_path)
    (film / "01_bible/referans/nesne").mkdir(parents=True)
    (film / "01_bible/referans/nesne/baska__foto__1.jpg").write_bytes(JPG)
    with pytest.raises(ValueError):
        _kaynak.kaynak_sec(film, "galyon", "01_bible/referans/nesne/baska__foto__1.jpg", "yonetmen")
    with pytest.raises(ValueError):
        _kaynak.kaynak_sec(film, "galyon", "../../etc/passwd", "yonetmen")


def test_kaynak_bul_gurultulu_ilk_sorgu_iyi_sorgunun_adaylarini_bogmaz(tmp_path):
    # gercek Commons: "Ottoman galleon" koy fotograflari, "galleon ship painting" gercek gemi resimleri dondurdu (28.11.2026)
    film = _film(tmp_path)

    def sorgu_yaniti(onek, adet):
        sayfalar = [_sayfa(i, f"{onek} {i}.jpg") for i in range(1, adet + 1)]
        for sf in sayfalar:
            sf["imageinfo"][0]["thumburl"] = f"https://thumb.wikimedia.org/{onek}/{sf['index']}.jpg"
        return _yanit(*sayfalar)

    gurultu, iyi = sorgu_yaniti("noise", 8), sorgu_yaniti("good", 3)
    indirilen = []

    def getir(url):
        if "api.php" in url:
            return (gurultu if "gsrsearch=noise" in url else iyi).encode()
        indirilen.append(url)
        return JPG

    def gonder(govde):
        if isinstance(govde["messages"][-1]["content"], list):
            return {"choices": [{"message": {"content": json.dumps({"puan": 1, "gerekce": "x"})}}]}
        return {"choices": [{"message": {"content": json.dumps({"sorgular": ["noise", "good"]})}}]}

    _kaynak.kaynak_bul(film, "galyon", "galleon", getir=getir, gonder=gonder)
    assert len(indirilen) == _kaynak.MAKS_PUANLANAN
    assert sum(1 for u in indirilen if "/good/" in u) == 3          # gurultulu ilk sorgu butceyi doldurmadi (11 aday, 9 puanlandi)


def test_adaylari_sorgular_arasinda_donusumlu_sirala():
    sirali = _kaynak.donusumlu([["a1", "a2", "a3"], ["b1"], ["c1", "c2"]])
    assert sirali == ["a1", "b1", "c1", "a2", "c2", "a3"]
    assert _kaynak.donusumlu([]) == [] and _kaynak.donusumlu([[], ["x"]]) == ["x"]

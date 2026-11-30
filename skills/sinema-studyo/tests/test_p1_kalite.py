"""P1: iskelet denetimi yeterli madde sorar (tek maddeyle 'yuksek' yok), referans turu kapisi (kedi insan cizildiyse +17 tohumla
yeniden), karakter/mekan tarifi pilotta zenginlestirilir. Model calismaz."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _referans  # noqa: E402
import _referans_yolu as ry  # noqa: E402
import _sureklilik as su  # noqa: E402
import gorsel  # noqa: E402
import oto  # noqa: E402
from test_referans_yolu import _a, _film, _yan  # noqa: E402


# ------------------------------------------------------------------ P1-c: denetim esigi
def test_denetim_kartsiz_bile_iskelet_parametrelerinden_en_az_uc_madde_sorar(tmp_path, monkeypatch):
    sorulan = []

    def denetle(yol, ogeler, gonder=None):
        sorulan.append(list(ogeler))
        return {"gecti": True, "uyum": 1.0, "maddeler": []}
    monkeypatch.setattr(ry, "_denetle", denetle)
    film, c, _ = _film(tmp_path, monkeypatch)                      # yapi karti yok
    gorsel.k_nesne(_a(film, aday=1))
    ogeler = sorulan[0]
    assert [o["ad"] for o in ogeler] == ["masts", "lanterns", "gunports"]
    assert "three masts" in ogeler[0]["deger"] and "three glowing stern lanterns" in ogeler[1]["deger"] and "two rows" in ogeler[2]["deger"]
    assert _yan(c[0])["guvence"] == "yuksek"


def test_kartin_maddeleri_parametre_maddelerinden_once_gelir_tekrar_etmez(tmp_path, monkeypatch):
    sorulan = []
    monkeypatch.setattr(ry, "_denetle", lambda y, o, gonder=None: sorulan.append(list(o)) or {"gecti": True, "uyum": 1.0, "maddeler": []})
    film, c, _ = _film(tmp_path, monkeypatch, kart=[{"ad": "masts", "deger": "four masts"}, {"ad": "lanterns", "deger": "two lanterns"},
                                                    {"ad": "stern", "deger": "stern castle"}])
    gorsel.k_nesne(_a(film, aday=1))
    assert [o["ad"] for o in sorulan[0]] == ["masts", "lanterns", "stern"]          # kart zaten 3 sayilabilir madde: parametreden eklenmez
    assert sorulan[0][0]["deger"] == "four masts"


# ------------------------------------------------------------------ P1-b: referans turu kapisi
def _gonder(tur):
    return lambda g: {"choices": [{"message": {"content": json.dumps({"tur": tur})}}]}


def test_karakter_turu_gor_gecerli_turu_doner_gecersizde_hata(tmp_path):
    png = tmp_path / "k.png"
    png.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 32)
    assert _referans.karakter_turu_gor(png, gonder=_gonder("hayvan")) == "hayvan"
    with pytest.raises(ValueError):
        _referans.karakter_turu_gor(png, gonder=_gonder("robot"))


def test_denetle_karakter_tur_bayragi_turu_yazar(tmp_path, monkeypatch, capsys):
    import argparse
    png = tmp_path / "k.png"
    png.write_bytes(b"x")
    monkeypatch.setattr(_referans, "karakter_turu_gor", lambda p, gonder=None: "hayvan")
    monkeypatch.setattr(_referans, "karakter_giysili_mi", lambda p, gonder=None: True)
    gorsel.k_denetle(argparse.Namespace(goruntu=str(png), kisi=None, film=None, kart=None, json=True, karakter_tur=True))
    assert json.loads(capsys.readouterr().out) == {"goruntu": str(png), "tur": "hayvan", "giysi": True}


def test_karakter_giysili_mi_okur(tmp_path):
    png = tmp_path / "k.png"
    png.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 32)
    assert _referans.karakter_giysili_mi(png, gonder=lambda g: {"choices": [{"message": {"content": json.dumps({"giysi_var": True})}}]}) is True
    assert _referans.karakter_giysili_mi(png, gonder=lambda g: {"choices": [{"message": {"content": json.dumps({"giysi_var": False})}}]}) is False


def _pilot_film(tmp_path, karakter, tarif="Small kitten with orange tabby fur and green eyes standing alert", tur="hayvan"):
    film = tmp_path / "film"
    film.mkdir()
    (film / "continuity.json").write_text(json.dumps({"characters": {karakter: {"description": tarif, "tur": tur}}}), encoding="utf-8")
    return film


def _runner(cevaplar, kayit):
    def calis(komut, args):
        kayit.append((komut, args))
        return cevaplar(komut, args)
    return calis


def test_pilot_yanlis_turde_referansi_yeni_tohumla_dener_dogruyu_kilitler(tmp_path, monkeypatch):
    # Tarif zenginlestirme ve MLX bosaltma canli MLX-Serve'e gitmesin (CI'da sunucu yok).
    monkeypatch.setattr(oto, "_zenginlestir_kimlik", lambda film, k, uyarilar: None)
    monkeypatch.setattr(oto, "_mlx_dil_modellerini_bosalt", lambda *a, **k: None)
    film = _pilot_film(tmp_path, "kitten")
    kayit, turler = [], iter(["insan", "hayvan"])

    def cevap(komut, args):
        if args[0] == "karakter":
            seed = args[args.index("--seed") + 1] if "--seed" in args else "42"
            return 0, f"aday: {film}/kitten__s{seed}.png\n", ""
        if args[0] == "denetle":
            return 0, json.dumps({"tur": next(turler)}), ""
        return 0, "", ""
    uyarilar = []
    oto._referanslar_yurut(film, _runner(cevap, kayit), [], uyarilar)
    onay = next(a for k, a in kayit if a[0] == "onayla")
    assert onay[onay.index("--dosya") + 1].endswith("kitten__s59.png")                  # 42 + 17
    assert not [u for u in uyarilar if "kitten" in u and "kontrol" in u.lower()]


def test_pilot_iki_kez_yanlis_turde_kilitlemez_ve_uyarir(tmp_path):
    film = _pilot_film(tmp_path, "kitten")
    kayit = []

    def cevap(komut, args):
        if args[0] == "karakter":
            seed = args[args.index("--seed") + 1] if "--seed" in args else "42"
            return 0, f"aday: {film}/kitten__s{seed}.png\n", ""
        if args[0] == "denetle":
            return 0, json.dumps({"tur": "insan"}), ""
        return 0, "", ""
    uyarilar = []
    oto._referanslar_yurut(film, _runner(cevap, kayit), [], uyarilar)
    assert not any(a[0] == "onayla" for k, a in kayit)
    cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    assert cont["characters"]["kitten"].get("kontrol_gerekli") is True
    assert any("kitten" in u and "otomatik kilitlenmedi" in u.lower() for u in uyarilar)


def test_pilot_goru_modeli_yoksa_fail_closed_kilitlenmez(tmp_path):
    film = _pilot_film(tmp_path, "kitten")
    kayit = []

    def cevap(komut, args):
        if args[0] == "karakter":
            return 0, f"aday: {film}/kitten__s42.png\n", ""
        if args[0] == "denetle":
            return 3, "", "goru modeli yok"
        return 0, "", ""
    uyarilar = []
    oto._referanslar_yurut(film, _runner(cevap, kayit), [], uyarilar)
    assert sum(1 for k, a in kayit if a[0] == "karakter") == 1 and not any(a[0] == "onayla" for k, a in kayit)
    cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    assert cont["characters"]["kitten"].get("kontrol_gerekli") is True
    assert any("yanıt vermedi" in u for u in uyarilar)


def test_pilot_hayvan_giysili_cizildiyse_tur_dogru_olsa_bile_yeniden_dener(tmp_path):
    """Olcum 28.11.2026: insan govdeli kedi 'hayvan' olarak siniflaniyordu; giysi kontrolu bunu yakalar."""
    film = _pilot_film(tmp_path, "kitten")
    kayit, giysiler = [], iter([True, False])

    def cevap(komut, args):
        if args[0] == "karakter":
            seed = args[args.index("--seed") + 1] if "--seed" in args else "42"
            return 0, f"aday: {film}/kitten__s{seed}.png\n", ""
        if args[0] == "denetle":
            return 0, json.dumps({"tur": "hayvan", "giysi": next(giysiler)}), ""
        return 0, "", ""
    oto._referanslar_yurut(film, _runner(cevap, kayit), [], [])
    onay = next(a for k, a in kayit if a[0] == "onayla")
    assert onay[onay.index("--dosya") + 1].endswith("kitten__s59.png")


def test_pilot_yaratik_giysili_olabilir_kapi_giysiyi_yalniz_hayvanda_arar(tmp_path):
    film = _pilot_film(tmp_path, "wolfman", tarif="a tall werewolf with grey fur and torn trousers standing upright", tur="yaratik")
    kayit = []

    def cevap(komut, args):
        if args[0] == "karakter":
            return 0, f"aday: {film}/wolfman__s42.png\n", ""
        if args[0] == "denetle":
            return 0, json.dumps({"tur": "yaratik", "giysi": True}), ""
        return 0, "", ""
    oto._referanslar_yurut(film, _runner(cevap, kayit), [], [])
    assert sum(1 for k, a in kayit if a[0] == "karakter") == 1


# ------------------------------------------------------------------ P1-a: tarif zenginlestirme
ZENGIN_KEDI = ("a young orange tabby kitten with thick short fur, darker stripes on the back and legs, large green eyes, pink nose, "
               "small pointed ears and a slim tail, alert and tense with narrowed eyes")


def _yanit(metin):
    return lambda g: {"choices": [{"message": {"content": json.dumps({"tarif": metin})}}]}


def test_zenginlestir_genel_karakteri_zenginlestirir_giysi_ve_turkceyi_reddeder():
    assert su.zenginlestir_genel("characters", "kitten", "Small kitten", tur="hayvan", gonder=_yanit(ZENGIN_KEDI)) == ZENGIN_KEDI
    with pytest.raises(su.OneriHatasi):
        su.zenginlestir_genel("characters", "kitten", "Small kitten", tur="hayvan",
                              gonder=_yanit(ZENGIN_KEDI + " wearing a grey shirt and blue jeans"))              # hayvana giysi
    with pytest.raises(su.OneriHatasi):
        su.zenginlestir_genel("characters", "kitten", "Small kitten", tur="hayvan", gonder=_yanit("küçük sinirli yavru kedi " * 5))
    with pytest.raises(su.OneriHatasi):
        su.zenginlestir_genel("characters", "kitten", "Small kitten", tur="hayvan", gonder=_yanit("a kitten"))        # cok kisa


def test_zenginlestir_genel_kisa_kalirsa_geri_bildirimle_yeniden_dener():
    yanitlar = iter(["a small kitten", ZENGIN_KEDI])
    govdeler = []

    def gonder(g):
        govdeler.append(g)
        return _yanit(next(yanitlar))(g)
    assert su.zenginlestir_genel("characters", "kitten", "Small kitten", tur="hayvan", gonder=gonder) == ZENGIN_KEDI
    assert len(govdeler) == 2 and "25 to 45" in json.dumps(govdeler[1]["messages"][-1])
    with pytest.raises(su.OneriHatasi):
        su.zenginlestir_genel("characters", "kitten", "Small kitten", tur="hayvan", gonder=_yanit("a kitten"))    # hep kisa: sonunda hata


def test_zenginlestir_genel_mekan_istemi_sahne_ogesi_yasaklar():
    govde = {}

    def gonder(g):
        govde.update(g)
        return _yanit("a dense old-growth forest with tall dark conifer trunks, thick green moss on roots and rocks, a narrow dirt path "
                      "covered in fallen leaves and ferns, soft diffuse overcast light")(g)
    su.zenginlestir_genel("locations", "forest", "Woods setting", gonder=gonder)
    sistem = govde["messages"][0]["content"]
    assert "never add characters" in sistem and "environment" in sistem.lower()


@pytest.mark.zenginlestir_gercek
def test_pilot_kisa_karakter_ve_mekan_tarifini_referanstan_once_zenginlestirir(tmp_path, monkeypatch):
    film = _pilot_film(tmp_path, "kitten", tarif="Small kitten")
    cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    cont["locations"] = {"forest": {"description": "Woods setting"}}
    cont["characters"]["rat"] = {"description": "A large grey rat with a long pink tail, round ears and small black eyes, sitting upright", "tur": "hayvan"}
    (film / "continuity.json").write_text(json.dumps(cont), encoding="utf-8")
    cagrilan = []
    monkeypatch.setattr(su, "zenginlestir_genel", lambda grup, ad, tarif, tur="", gonder=None: cagrilan.append((grup, ad)) or f"{ad} detailed " + "word " * 20)
    kayit = []
    oto._referanslar_yurut(film, _runner(lambda k, a: (0, f"aday: {film}/{a[a.index('--ad') + 1] if '--ad' in a else 'x'}__s42.png\n", ""), kayit), [], [])
    assert cagrilan == [("characters", "kitten"), ("locations", "forest")]               # uzun tarifli rat zenginlestirilmez
    c = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    assert c["characters"]["kitten"]["description"].startswith("kitten detailed") and c["characters"]["kitten"]["tarif_kaynak"] == "otomatik"
    assert c["characters"]["kitten"]["tarif_onceki"] == "Small kitten"
    assert c["characters"]["rat"]["description"].startswith("A large grey rat")


@pytest.mark.zenginlestir_gercek
def test_pilot_zenginlestirme_hata_verirse_eski_tarifle_devam_eder(tmp_path, monkeypatch):
    film = _pilot_film(tmp_path, "kitten", tarif="Small kitten")

    def bozuk(*a, **k):
        raise su.OneriHatasi(503, "model yok")
    monkeypatch.setattr(su, "zenginlestir_genel", bozuk)
    uyarilar = []
    oto._referanslar_yurut(film, _runner(lambda k, a: (0, f"aday: {film}/kitten__s42.png\n" if a[0] == "karakter" else "", ""), []), [], uyarilar)
    assert json.loads((film / "continuity.json").read_text(encoding="utf-8"))["characters"]["kitten"]["description"] == "Small kitten"
    assert any("zenginlestirilemedi" in u for u in uyarilar)


# ------------------------------------------------------------------ MLX-Serve soguk baslangic (503)
def _http(kod):
    import urllib.error
    return urllib.error.HTTPError("http://x", kod, "msg", {}, None)


def test_yorumcu_post_503te_bekleyip_yeniden_dener(monkeypatch):
    import io

    import _yorumcu
    sonuclar = [_http(503), _http(503), None]
    bekleme = []

    class Yanit(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def urlopen(istek, timeout=None):
        s = sonuclar.pop(0)
        if s is not None:
            raise s
        return Yanit(b'{"ok": true}')
    monkeypatch.setattr(_yorumcu.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(_yorumcu, "_bekle", bekleme.append)
    assert _yorumcu._post("/v1/x", {}) == {"ok": True} and len(bekleme) == 2 and all(b >= 2 for b in bekleme)


def test_yorumcu_post_baska_http_hatasinda_beklemez_ve_503_surerse_sonunda_hata_verir(monkeypatch):
    import _mlx_istemci
    import _yorumcu
    bekleme = []
    monkeypatch.setattr(_yorumcu, "_bekle", bekleme.append)
    monkeypatch.setattr(_yorumcu.urllib.request, "urlopen", lambda i, timeout=None: (_ for _ in ()).throw(_http(404)))
    with pytest.raises(_mlx_istemci.MlxHatasi) as e404:
        _yorumcu._post("/v1/x", {})
    assert e404.value.kod == 404
    assert bekleme == []
    monkeypatch.setattr(_yorumcu.urllib.request, "urlopen", lambda i, timeout=None: (_ for _ in ()).throw(_http(503)))
    with pytest.raises(_mlx_istemci.MlxHatasi) as e503:
        _yorumcu._post("/v1/x", {})
    assert e503.value.kod == 503
    assert len(bekleme) == _yorumcu.UC_DENEME - 1


def test_zenginlestir_genel_hayvanda_kurk_anlamindaki_coat_kabul_giysi_reddedilir():
    """Sistem istemi hayvan icin 'anatomy and coat' ister; 'coat' (kurk) yasak listesinde olursa her duzgun tarif reddedilir."""
    kurklu = ("a young orange tabby kitten with a thick short coat, darker stripes along the back and legs, large green eyes, a pink "
              "nose, small pointed ears and a slim tail, alert and tense")
    assert su.zenginlestir_genel("characters", "kitten", "Small kitten", tur="hayvan", gonder=_yanit(kurklu)) == kurklu
    for giysi in (" wearing a long winter coat", " dressed in a jacket", " in a red raincoat and trousers"):
        with pytest.raises(su.OneriHatasi):
            su.zenginlestir_genel("characters", "kitten", "Small kitten", tur="hayvan", gonder=_yanit(kurklu + giysi))

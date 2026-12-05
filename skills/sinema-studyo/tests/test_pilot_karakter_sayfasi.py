"""Faz 2: pilot karakter referansi tek kare degil 10 panelli karakter sayfasi. Mekan/nesne/isik yolu degismez.
Sahte runner; gercek FLUX/MLX cagrisi ve canli film verisi yok."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _referans  # noqa: E402
import oto  # noqa: E402

KIMLIK = "kitten"
TARIF = "Small kitten with orange tabby fur and green eyes standing alert"


@pytest.fixture(autouse=True)
def _izole(monkeypatch, tmp_path):
    monkeypatch.setattr(oto, "_zenginlestir_kimlik", lambda film, k, uyarilar: None)
    monkeypatch.setattr(oto, "_mlx_dil_modellerini_bosalt", lambda *a, **k: None)
    monkeypatch.setenv("SINEMA_CONFIG", str(tmp_path / "yok.json"))   # kullanicinin gercek ayarina bakma


def _film(tmp_path, ek=None):
    film = tmp_path / "film"
    film.mkdir()
    cont = {"characters": {KIMLIK: {"description": TARIF, "tur": "hayvan"}}, **(ek or {})}
    (film / "continuity.json").write_text(json.dumps(cont), encoding="utf-8")
    return film


def _sayfa_png(film, seed):
    """Gercek sayfa duzeni: <ad>__sayfa__s<seed>/ (on.png, yuz_on.png) ve yaninda birlesik PNG."""
    kok = film / "01_bible" / "referans" / "karakter"
    klasor = kok / f"{KIMLIK}__sayfa__s{seed}"
    klasor.mkdir(parents=True, exist_ok=True)
    (klasor / "on.png").write_bytes(b"panel-on")
    (klasor / "yuz_on.png").write_bytes(b"panel-yuz")
    png = kok / f"{KIMLIK}__sayfa__s{seed}.png"
    png.write_bytes(b"sayfa")
    return png


class Runner:
    def __init__(self, film, turler=("hayvan",), sayfa_rc=0, sayfa_cikti=True):
        self.film, self.kayit, self.turler = film, [], iter(turler)
        self.sayfa_rc, self.sayfa_cikti = sayfa_rc, sayfa_cikti
        self.denetlenen = []

    def __call__(self, komut, args):
        self.kayit.append((komut, args))
        if args[0] == "sayfa":
            if self.sayfa_rc != 0:
                return self.sayfa_rc, "", "panel on uretilemedi"
            kok = self.film / "01_bible" / "referans" / "karakter"
            var = len(list(kok.glob(f"{KIMLIK}__sayfa__s*.png"))) if kok.is_dir() else 0
            seed = args[args.index("--seed") + 1] if "--seed" in args else str(42 + 10 * var)   # k_sayfa: kullanilmamis tohum
            if (kok / f"{KIMLIK}__sayfa__s{seed}.png").exists():
                return 1, "", f"sayfa zaten var: {KIMLIK}__sayfa__s{seed}"
            png = _sayfa_png(self.film, seed)
            return 0, (f"sayfa: {png}\nSiradaki: ...\n" if self.sayfa_cikti else "tamam\n"), ""
        if args[0] == "karakter":
            seed = args[args.index("--seed") + 1] if "--seed" in args else "42"
            return 0, f"aday: {self.film}/{KIMLIK}__s{seed}.png\n", ""
        if args[0] == "denetle":
            self.denetlenen.append(Path(args[1]))
            return 0, json.dumps({"tur": next(self.turler)}), ""
        return 0, "", ""

    def cagrilar(self, ilk):
        return [a for _, a in self.kayit if a[0] == ilk]


def _onay(r):
    return next(a for a in r.cagrilar("onayla"))


def test_karakter_sayfa_uretir_onden_paneli_denetler_sayfayi_kilitler(tmp_path):
    film = _film(tmp_path)
    r, uyarilar = Runner(film), []
    oto._referanslar_yurut(film, r, [], uyarilar)
    sayfa = r.cagrilar("sayfa")
    assert len(sayfa) == 1 and sayfa[0][:4] == ["sayfa", str(film), "--ad", KIMLIK]
    assert not r.cagrilar("karakter")                                       # tek karelik yol kullanilmadi
    assert r.denetlenen == [film / "01_bible/referans/karakter" / f"{KIMLIK}__sayfa__s42" / f"{KIMLIK}__sayfa__s42__tek.png"]
    onay = _onay(r)
    assert onay[:5] == ["onayla", str(film), "--karakter", KIMLIK, "--dosya"]
    assert onay[5].endswith(f"{KIMLIK}__sayfa__s42.png") and "__tek" not in onay[5]   # birlesik sayfa kilitlenir, panel degil
    assert onay[onay.index("--kaynak") + 1] == "otomatik"
    assert "--kapi-atla" not in onay
    assert uyarilar == []


def test_tur_tutmazsa_sayfa_tohumsuz_bir_kez_yenilenir_ikincisi_kilitlenir(tmp_path):
    film = _film(tmp_path)
    r, uyarilar = Runner(film, turler=("insan", "hayvan")), []
    oto._referanslar_yurut(film, r, [], uyarilar)
    sayfa = r.cagrilar("sayfa")
    assert len(sayfa) == 2 and "--seed" not in sayfa[1]          # k_sayfa kullanilmamis tohumu kendisi secer, ilk denemeyle cakismaz
    assert [p.name for p in r.denetlenen] == [f"{KIMLIK}__sayfa__s42__tek.png", f"{KIMLIK}__sayfa__s52__tek.png"]
    assert _onay(r)[5].endswith(f"{KIMLIK}__sayfa__s52.png")
    assert not [u for u in uyarilar if "kontrol" in u.lower()]


def test_s59_sayfasi_diskteyken_yenileme_yine_calisir(tmp_path):
    film = _film(tmp_path)
    _sayfa_png(film, 59)                                          # yonetmen / onceki kosu o tohumla uretmis
    r, uyarilar = Runner(film, turler=("insan", "hayvan")), []
    oto._referanslar_yurut(film, r, [], uyarilar)
    assert _onay(r)[5].endswith(f"{KIMLIK}__sayfa__s62.png")
    assert not [u for u in uyarilar if "kontrol" in u.lower() or "zaten" in u.lower()]
    cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    assert not cont["characters"][KIMLIK].get("kontrol_gerekli")


def test_iki_kez_yanlis_turde_kilitlemez_kontrol_gerekli_isaretler(tmp_path):
    film = _film(tmp_path)
    r, uyarilar = Runner(film, turler=("insan", "insan")), []
    oto._referanslar_yurut(film, r, [], uyarilar)
    assert not r.cagrilar("onayla")
    assert len(r.cagrilar("sayfa")) == 2
    cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    assert cont["characters"][KIMLIK].get("kontrol_gerekli") is True
    assert any(KIMLIK in u and "otomatik kilitlenmedi" in u for u in uyarilar)


@pytest.mark.parametrize("rc,cikti", [(3, True), (0, False)])
def test_sayfa_basarisizsa_uyarir_tek_goruntulu_yola_duser(tmp_path, rc, cikti):
    film = _film(tmp_path)
    r, uyarilar = Runner(film, sayfa_rc=rc, sayfa_cikti=cikti), []
    oto._referanslar_yurut(film, r, [], uyarilar)
    assert any(u.startswith(f"{KIMLIK}: karakter sayfası üretilemedi, tek görüntülü referansla devam edildi (") for u in uyarilar)
    karakter = r.cagrilar("karakter")
    assert len(karakter) == 1 and karakter[0][karakter[0].index("--aday") + 1] == "1"
    assert _onay(r)[5].endswith(f"{KIMLIK}__s42.png")                          # bugunku yol: aday kilitlenir


def test_config_kapaliysa_sayfa_cagrilmaz_bugunku_yol(tmp_path, monkeypatch):
    cfg = tmp_path / "config.json"
    cfg.write_text(json.dumps({"karakter_sayfasi_pilot": False}), encoding="utf-8")
    monkeypatch.setenv("SINEMA_CONFIG", str(cfg))
    film = _film(tmp_path)
    r, uyarilar = Runner(film), []
    oto._referanslar_yurut(film, r, [], uyarilar)
    assert not r.cagrilar("sayfa") and len(r.cagrilar("karakter")) == 1
    assert uyarilar == []


def test_varsayilan_ayar_acik():
    import _ortak
    assert _ortak.VARSAYILAN["karakter_sayfasi_pilot"] is True


def test_mekan_yolu_degismez_sayfa_yalniz_karakter_icin(tmp_path):
    film = _film(tmp_path, ek={"locations": {"harbor": {"description": "Foggy harbor at dawn with wooden docks and moored fishing boats"}}})
    r = Runner(film)

    def calis(komut, args):
        if args[0] == "mekan":
            r.kayit.append((komut, args))
            return 0, f"aday: {film}/harbor__s42.png\n", ""
        return r(komut, args)
    oto._referanslar_yurut(film, calis, [], [])
    mekan = r.cagrilar("mekan")
    assert len(mekan) == 1 and mekan[0][mekan[0].index("--aday") + 1] == "1"
    assert [a[3] for a in r.cagrilar("sayfa")] == [KIMLIK]
    assert any("--mekan" in a and "harbor" in a for a in r.cagrilar("onayla"))


def test_keyframe_tarafi_sayfadan_onden_paneli_ve_yuzu_alir(tmp_path):
    """gorsel.py kare uretimi `film / ref` ile tek_gorunum / yuz_kirp cagirir: sayfa ref'inde on.png ve yuz_on.png gelir."""
    film = _film(tmp_path)
    png = _sayfa_png(film, 42)
    ref = png.relative_to(film)
    assert (film / ref).is_file()
    tek = _referans.tek_gorunum(film / ref)
    yuz = _referans.yuz_kirp(film / ref)
    assert tek.read_bytes() == b"panel-on" and tek.stem.endswith("__tek")
    assert yuz.read_bytes() == b"panel-yuz" and yuz.stem.endswith("__yuz")

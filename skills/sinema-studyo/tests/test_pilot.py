"""sinema.py pilot: karar kuyrugu durum makinesi, R2/R6/R7/P1/P2 ve CLI testleri."""
import json

import pytest

import _adim_durumu
import _pilot_kayit
import _pilot_uretici
import oto
import pilot

BRIEF = """# Brief: Pilot Test

- Amac (bu film ne ise yarayacak): deneme
- Sure hedefi: 30 sn
- Platform ve en-boy orani: YouTube 16:9
- **Gosterim bolgesi (ulkeler, ISO kodu):** TR
- GPU bütçesi (en fazla kaç saat üretim): 4 saat
"""

TAN = _adim_durumu.tanim()
SIRA = [a["id"] for a in TAN["adimlar"]]
_GERCEK_OTO_KARAR = _pilot_uretici.oto_karar


@pytest.fixture
def film(tmp_path):
    f = tmp_path / "deneme"
    (f / "00_brief").mkdir(parents=True)
    (f / "00_brief" / "brief.md").write_text(BRIEF, encoding="utf-8")
    (f / "02_senaryo").mkdir(parents=True)
    (f / "02_senaryo" / "sinopsis.md").write_text("Bir gemi sis icinde kalkar.", encoding="utf-8")
    (f / "03_previz" / "keyframes").mkdir(parents=True)
    shots = [{"id": "sc01_sh01", "engine": "h3", "action": "kosar",
              "keyframe": "03_previz/keyframes/sc01_sh01__s1.png", "keyframe_kaynak": "otomatik"}]
    (f / "03_previz" / "shotlist.json").write_text(
        json.dumps({"aspect": "16:9", "territory": "TR", "h3_lisans_kabul": True, "shots": shots}),
        encoding="utf-8",
    )
    (f / "03_previz" / "keyframes" / "sc01_sh01__s1.png").write_bytes(b"png")
    (f / "03_previz" / "keyframes" / "sc01_sh01__s2.png").write_bytes(b"png")
    (f / "onaylar.json").write_text(json.dumps({"kip": "otomatik", "onaylar": {}}), encoding="utf-8")
    return f


def _hepsi_tamam_kaynaklar():
    """Her kaynak adimi bitmis, onaylar yonetmenden, kapilar temiz, kilitler verilmis."""
    oto_k, akis_k, kapi_k = {}, {}, {}
    for a in TAN["adimlar"]:
        k = a.get("kaynak") or ""
        tur, _, ad = k.partition(":")
        if tur == "oto":
            oto_k[ad] = {"durum": "tamam", "kaynak": "yonetmen", "ozet": "ok"}
        elif tur == "akis":
            akis_k[ad] = {"durum": "yapildi", "ozet": "ok", "onay": True}
        elif tur == "kapi":
            kapi_k[ad] = {"durum": "ok", "detay": "ok"}
    kilit_k = {"kilit_1": {"durum": "ok"}, "kilit_2": {"durum": "ok"}}
    dogrulama = {d: {"durum": "gecti", "neden": "ok", "oneri": None, "olcum": {}}
                 for a in TAN["adimlar"] for d in a.get("dogrulayicilar") or []}
    return {"oto": oto_k, "akis": akis_k, "kapi": kapi_k, "kilit": kilit_k,
            "dogrulama": dogrulama, "karar": {"karar_a": {"durum": "ok", "not": "ok"}}}


def _omurga_durumu(durumlar, kip="otomatik", bitti=False, siradaki=None, gecilmis=frozenset()):
    """Test icin omurga cikti sozlugu; gecilmis icindeki onay_bekliyor adimlari siradaki olarak atlar."""
    adimlar = []
    for a in TAN["adimlar"]:
        d = durumlar.get(a["id"], "bekliyor")
        adimlar.append({"id": a["id"], "ad": a["ad"], "no": a.get("no"), "ekran": a.get("ekran"),
                        "tur": a.get("tur", "adim"), "durum": d, "neden": "", "karar": a.get("karar"),
                        "dogrulandi": d in _adim_durumu.TAMAM, "sira_disi": False, "oneri": None, "dogrulayicilar": []})
    if siradaki is None and not bitti:
        for a in adimlar:
            d = a["durum"]
            if d in _adim_durumu.BITMIS or d == "tanimsiz":
                continue
            if d == "onay_bekliyor" and a["id"] in gecilmis:
                continue
            siradaki = a["id"]
            break
    return {"film": "deneme", "kararlar": TAN["kararlar"], "adimlar": adimlar,
            "siradaki": siradaki, "kosu": {"hedef_karar": None, "kalan": 0},
            "bitti": bitti, "ozet": "", "kip": kip, "hatalar": []}


class SahteHat:
    """Basit durumlu omurga + uretici: her calistir adimi tamamlar (karar/sinopsis -> onay_bekliyor)."""

    def __init__(self, baslangic=None, kip="otomatik", k3_aktif=True, gpu_dk=10.0, lisans=False):
        self.durumlar = {a["id"]: "bekliyor" for a in TAN["adimlar"]}
        if baslangic:
            self.durumlar.update(baslangic)
        self.kip = kip
        self.k3_aktif = k3_aktif
        self.gpu_dk = gpu_dk
        self.lisans = lisans
        self.cagrilar = []
        self.oto_kararlar = []
        self.teslimler = []

    def bagla(self, monkeypatch):
        monkeypatch.setattr(_adim_durumu, "hesapla", self.hesapla)
        monkeypatch.setattr(_pilot_uretici, "calistir", self.calistir)
        monkeypatch.setattr(_pilot_uretici, "oto_karar", self.oto_karar)
        monkeypatch.setattr(_pilot_uretici, "teslim", self.teslim)
        monkeypatch.setattr(oto, "durum_hesapla", lambda f: {"h3_lisans_gerekli": self.lisans})
        monkeypatch.setattr(oto, "_durak2_plan", lambda f, k, a, *x, **y: ([], self.gpu_dk))
        return self

    def hesapla(self, film, gecilmis=frozenset()):
        d = dict(self.durumlar)
        for aid in ("karar_a", "k1", "k2"):
            if d[aid] == "bekliyor" and self._girdiler_hazir(aid, d, gecilmis):
                d[aid] = "onay_bekliyor"
        if self.k3_aktif and d["k3"] == "bekliyor" and self._girdiler_hazir("k3", d, gecilmis):
            d["k3"] = "onay_bekliyor"
        elif not self.k3_aktif:
            d["k3"] = "tanimsiz"
        return _omurga_durumu(d, kip=self.kip, gecilmis=gecilmis)

    def _girdiler_hazir(self, aid, d, gecilmis):
        idx = SIRA.index(aid)
        for once in SIRA[:idx]:
            if d[once] in _adim_durumu.BITMIS or d[once] == "tanimsiz":
                continue
            if d[once] == "onay_bekliyor" and once in gecilmis:
                continue
            return False
        return True

    def calistir(self, film, adim, runner_fn):
        self.cagrilar.append(adim)
        if _pilot_uretici.SEGMENT.get(adim) == "durak2" and oto.durum_hesapla(film).get("h3_lisans_gerekli"):
            raise _pilot_uretici.LisansBekliyor([])     # gercek oto: H3 disi kalemler kostu, H3 lisans bekler
        if adim in ("sinopsis", "niyet", "goz_denetimi"):
            self.durumlar[adim] = "onay_bekliyor"
        elif _pilot_uretici.SEGMENT.get(adim) == "durak2":
            for a in _pilot_uretici._DURAK2:
                self.durumlar[a] = "gecti"
        elif _pilot_uretici.SEGMENT.get(adim) == "durak3":
            self.durumlar["master"] = "gecti"
            self.durumlar["master_olcum"] = "gecti"
            if adim == "lisans_raporu":
                self.durumlar["lisans_raporu"] = "gecti"
        else:
            self.durumlar[adim] = "gecti"
        return 0, []

    def oto_karar(self, film, adim, runner_fn):
        self.oto_kararlar.append(adim)
        return adim, f"otomatik:{adim}"

    def teslim(self, film, codec, boyut, runner_fn):
        self.teslimler.append((codec, boyut))
        self.durumlar["lisans_raporu"] = "gecti"
        return 0


# ---------------------------------------------------------------- R6 (_adim_durumu)

def test_r6_birlestir_gecilmis_onay_bekliyor_adimi_gecilebilir_sayar():
    k = _hepsi_tamam_kaynaklar()
    k["karar"] = {"karar_a": {"durum": None}, "_kipi": "engelle"}
    r0 = _adim_durumu.birlestir(TAN, k)
    assert r0["siradaki"] == "karar_a"
    r1 = _adim_durumu.birlestir(TAN, k, gecilmis={"karar_a"})
    ka = next(a for a in r1["adimlar"] if a["id"] == "karar_a")
    assert ka["durum"] == "onay_bekliyor"
    assert r1["siradaki"] != "karar_a"
    assert r1["bitti"] is False


def test_r6_birlestir_gecilmis_bayat_ve_kaldi_adimini_gecirmez():
    k = _hepsi_tamam_kaynaklar()
    k["karar"] = {"karar_a": {"durum": "bayat"}, "_kipi": "engelle"}
    r = _adim_durumu.birlestir(TAN, k, gecilmis={"karar_a"})
    assert r["siradaki"] == "karar_a"


def test_r6_hesapla_gecilmis_parametresini_birlestire_iletir(monkeypatch, film):
    k = _hepsi_tamam_kaynaklar()
    k["karar"] = {"karar_a": {"durum": None}, "_kipi": "engelle"}
    monkeypatch.setattr(_adim_durumu, "kaynaklari_oku", lambda f: (k, []))
    r = _adim_durumu.hesapla(film, gecilmis={"karar_a"})
    assert r["siradaki"] != "karar_a"


# ---------------------------------------------------------------- durum

def test_durum_ekran_numaralari_ve_ekranlar_sozlugu(monkeypatch, film):
    SahteHat().bagla(monkeypatch)
    r = pilot.durum(film)
    assert r["pilot"]["durum"] == "bosta"
    assert r["ekranlar"] == TAN["ekranlar"]
    ekran = {a["id"]: a["ekran"] for a in r["omurga"]["adimlar"]}
    assert ekran["temel"] == 1
    assert ekran["karar_a"] == 4
    assert ekran["k1"] == 6
    assert ekran["k2"] == 9
    assert ekran["k3"] == 11
    assert all(isinstance(v, int) for v in ekran.values())


# ---------------------------------------------------------------- yurut ve karar_ver

def test_otomatik_kipte_yurut_sinopsiste_durur(monkeypatch, film):
    SahteHat().bagla(monkeypatch)
    r = pilot.yurut(film)
    assert r["pilot"]["durum"] == "karar_bekliyor"
    assert r["pilot"]["karar"] == "sinopsis"
    assert r["karar_verisi"]["metin"] == "Bir gemi sis icinde kalkar."


def test_sinopsis_onayindan_sonra_master_teslime_kadar_durmaz(monkeypatch, film):
    hat = SahteHat().bagla(monkeypatch)
    pilot.yurut(film)

    def sahte_karar(f, karar, veri, runner):
        if karar == "sinopsis":
            hat.durumlar["sinopsis"] = "onayli"
        return "Sinopsis", veri["not"]

    monkeypatch.setattr(_pilot_uretici, "karar_uygula", sahte_karar)
    pilot.olay_isle(film, "karar_ver", {"karar": "sinopsis", "not": "Uygun"})
    r = pilot.yurut(film)
    assert r["pilot"]["durum"] == "karar_bekliyor"
    assert r["pilot"]["karar"] == "master_teslim"
    assert r["pilot"]["gecmis"][0]["kaynak"] == "yonetmen"
    assert len(r["pilot"]["gecmis"]) > 1
    assert all(g["kaynak"] == "otomatik" for g in r["pilot"]["gecmis"][1:])
    assert any("Pilot karar verdi:" in u["metin"] for u in r["pilot"]["uyarilar"])


def test_bos_notla_karar_ver_kaydi_degistirmez(film):
    with pytest.raises(ValueError):
        pilot.olay_isle(film, "karar_ver", {"karar": "sinopsis", "not": "   "})
    assert _pilot_kayit.oku(film)["gecmis"] == []


# ---------------------------------------------------------------- R2 ve cekim korumalari

def test_r2_h3_lisansi_yoksa_pilot_basta_durmaz_cekimde_bekler(monkeypatch, film):
    """Faz 1.5a: lisans kapisi pilot basinda degil, ilk H3 cekiminden once durdurur (eski R2 ilk tur hatasi kalkti)."""
    hat = SahteHat(lisans=True).bagla(monkeypatch)
    r = pilot.yurut(film)
    assert r["pilot"]["durum"] != "hata"
    assert hat.cagrilar and "cekim" not in hat.cagrilar


def test_h3_lisansi_cekim_oncesi_de_korur(monkeypatch, film):
    onceki = {a: "gecti" for a in SIRA[:SIRA.index("cekim")]}
    hat = SahteHat(baslangic=onceki, lisans=False).bagla(monkeypatch)
    monkeypatch.setattr(oto, "durum_hesapla", lambda f: {"h3_lisans_gerekli": True})
    r = pilot.yurut(film)
    assert r["pilot"]["durum"] == "bekliyor"
    assert "H3 lisansı" in r["pilot"]["bekleme_nedeni"]
    assert hat.cagrilar == ["cekim"]                 # inceleme I1: H3 disi kalemler icin adim kosar, H3 bekler


def test_gpu_butcesi_yoksa_veya_asarsa_cekim_baslamaz(monkeypatch, film):
    onceki = {a: "gecti" for a in SIRA[:SIRA.index("cekim")]}
    hat = SahteHat(baslangic=onceki, gpu_dk=300.0).bagla(monkeypatch)
    r = pilot.yurut(film)
    assert r["pilot"]["durum"] == "hata"
    assert "GPU bütçesi" in r["pilot"]["son_hata"]
    assert "cekim" not in hat.cagrilar

    # Butce satiri yoksa da baslamaz
    (film / "00_brief" / "brief.md").write_text("# Brief\n- Amac: test\n", encoding="utf-8")
    _pilot_kayit.yaz(film, _pilot_kayit.VARSAYILAN)
    r2 = pilot.yurut(film)
    assert r2["pilot"]["durum"] == "hata"
    assert "GPU bütçesi" in r2["pilot"]["son_hata"]
    assert "cekim" not in hat.cagrilar


# ---------------------------------------------------------------- duraklat, geri_sar, bekleyen_geri_sar

def test_duraklat_olayinda_yurut_bekler(monkeypatch, film):
    hat = SahteHat().bagla(monkeypatch)
    pilot.olay_isle(film, "duraklat", {})
    r = pilot.yurut(film)
    assert r["pilot"]["durum"] == "duraklatildi"
    assert hat.cagrilar == []


def test_oto_karar_sirasinda_durdur_gelirse_yurut_durur(monkeypatch, film):
    onceki = {a: "gecti" for a in SIRA[:SIRA.index("karar_a")]}
    onceki["karar_a"] = "onay_bekliyor"
    hat = SahteHat(baslangic=onceki).bagla(monkeypatch)
    eski_oto = hat.oto_karar

    def durdur_ile_oto(f, adim, runner):
        res = eski_oto(f, adim, runner)
        pilot.olay_isle(f, "durdur", {})
        return res

    monkeypatch.setattr(_pilot_uretici, "oto_karar", durdur_ile_oto)
    r = pilot.yurut(film)
    assert r["pilot"]["durum"] == "bosta"
    assert hat.oto_kararlar == ["karar_a"]
    assert hat.cagrilar == []


def test_cekim_surerken_geri_sar_bekletilir_ve_sonra_uygulanir(monkeypatch, film):
    onceki = {a: "gecti" for a in SIRA[:SIRA.index("cekim")]}
    hat = SahteHat(baslangic=onceki).bagla(monkeypatch)

    # GPU isi surerken geri_sar gelirse hemen uygulanmaz, bekleyen_geri_sar alanina yazilir
    _pilot_kayit.yaz(film, {**_pilot_kayit.VARSAYILAN, "durum": "calisiyor", "adim": "cekim",
                            "is": {"adim": "cekim", "gpu": True}})
    k = pilot.olay_isle(film, "geri_sar", {"adim": "keyframes"})
    assert k["bekleyen_geri_sar"] == "keyframes"
    assert "keyframes" not in k["sor"]

    # yurut sirasinda cekim calisirken gelen geri_sar cekim bitince uygulanir
    _pilot_kayit.yaz(film, {**_pilot_kayit.VARSAYILAN, "durum": "calisiyor"})
    eski_calistir = hat.calistir

    def cekimde_geri_sar(f, adim, runner):
        if adim == "cekim":
            assert _pilot_kayit.oku(f)["is"]["gpu"] is True
            pilot.olay_isle(f, "geri_sar", {"adim": "keyframes"})
            assert _pilot_kayit.oku(f)["bekleyen_geri_sar"] == "keyframes"
        return eski_calistir(f, adim, runner)

    monkeypatch.setattr(_pilot_uretici, "calistir", cekimde_geri_sar)
    r = pilot.yurut(film)
    assert r["pilot"]["bekleyen_geri_sar"] is None
    assert r["pilot"]["durum"] == "karar_bekliyor"
    assert r["pilot"]["karar"] == "keyframes"


def test_geri_sar_gelecekteki_veya_bilinmeyen_adim_hata(monkeypatch, film):
    SahteHat().bagla(monkeypatch)
    with pytest.raises(ValueError):
        pilot.olay_isle(film, "geri_sar", {"adim": "olmayan_adim"})
    with pytest.raises(ValueError):
        pilot.olay_isle(film, "geri_sar", {"adim": "master"})
    assert _pilot_kayit.oku(film) == _pilot_kayit.VARSAYILAN


def test_kip_sec_otomatik_yonetmen_ve_gecersiz(film):
    (film / "onaylar.json").write_text(
        json.dumps({"kip": "otomatik", "hat_surumu": "2.9.0", "onaylar": {"storyboard": {"not": "ok"}}}),
        encoding="utf-8",
    )
    onceki_pilot = _pilot_kayit.yaz(film, {**_pilot_kayit.VARSAYILAN, "durum": "duraklatildi", "adim": "sinopsis"})

    sonuc = pilot.olay_isle(film, "kip_sec", {"kip": "yonetmen"})
    assert sonuc == onceki_pilot
    onaylar = json.loads((film / "onaylar.json").read_text(encoding="utf-8"))
    assert onaylar["kip"] == "yonetmen"
    assert onaylar["hat_surumu"] == "2.9.0"
    assert onaylar["onaylar"]["storyboard"]["not"] == "ok"
    assert _adim_durumu.karar_kipi(film) == "yonetmen"

    pilot.olay_isle(film, "kip_sec", {"kip": "otomatik"})
    assert _adim_durumu.karar_kipi(film) == "otomatik"

    with pytest.raises(ValueError):
        pilot.olay_isle(film, "kip_sec", {"kip": "hibrit"})
    assert _adim_durumu.karar_kipi(film) == "otomatik"


def test_sinopsis_karar_beklerken_geri_sar_sinopsisi_sifirlar(monkeypatch, film):
    # siradaki temel olsa bile pilot karar_bekliyor/sinopsis iken geri_sar reddedilmez ve dosyalari sifirlar
    SahteHat().bagla(monkeypatch)
    (film / "02_senaryo" / "hikaye.json").write_text(
        json.dumps({"sinopsis": {"durum": "taslak", "metin_ozet": "abc"}, "anlatim_tur": {"tur": "fikir"}}),
        encoding="utf-8",
    )
    _pilot_kayit.yaz(
        film,
        {**_pilot_kayit.VARSAYILAN, "durum": "karar_bekliyor", "adim": "sinopsis", "karar": "sinopsis"},
    )

    k = pilot.olay_isle(film, "geri_sar", {"adim": "sinopsis"})
    assert k["durum"] == "calisiyor"
    assert k["karar"] is None
    assert not (film / "02_senaryo" / "sinopsis.md").exists()
    hikaye = json.loads((film / "02_senaryo" / "hikaye.json").read_text(encoding="utf-8"))
    assert "sinopsis" not in hikaye
    assert hikaye["anlatim_tur"]["tur"] == "fikir"


# ---------------------------------------------------------------- uyarilar ve teslim

def test_ayni_uyari_iki_kez_eklenmez(monkeypatch, film):
    hat = SahteHat(baslangic={"animatik": "tanimsiz"}).bagla(monkeypatch)
    eski = hat.calistir

    def uyarili(f, adim, runner):
        rc, _ = eski(f, adim, runner)
        return rc, ["ayni uyari", "ayni uyari"]

    monkeypatch.setattr(_pilot_uretici, "calistir", uyarili)
    r = pilot.yurut(film)
    metinler = [u["metin"] for u in r["pilot"]["uyarilar"]]
    assert metinler.count("ayni uyari") == 1
    assert metinler.count("Animatik: kaynağı tanımsız, tamam sayılmaz.") == 1


def test_master_teslim_secimi_teslimi_calistirir_ve_bitirir(monkeypatch, film):
    onceki = {a: "gecti" for a in SIRA[:SIRA.index("k3")]}
    onceki["karar_a"] = "onay_bekliyor"
    onceki["k1"] = "onay_bekliyor"
    onceki["k2"] = "onay_bekliyor"
    hat = SahteHat(baslangic=onceki).bagla(monkeypatch)
    k = _pilot_kayit.VARSAYILAN
    for a in ("karar_a", "k1", "k2"):
        k = _pilot_kayit.karar_ekle(k, a, a, "oto", "otomatik")
    _pilot_kayit.yaz(film, k)

    r1 = pilot.yurut(film)
    assert r1["pilot"]["durum"] == "karar_bekliyor" and r1["pilot"]["karar"] == "master_teslim"

    pilot.olay_isle(film, "karar_ver", {"karar": "master_teslim", "codec": "hevc10", "boyut": "3840x2160"})
    assert hat.teslimler == [("hevc10", "3840x2160")]

    r2 = pilot.yurut(film)
    assert r2["pilot"]["durum"] == "bitti"
    assert r2["pilot"]["teslim"] == {"codec": "hevc10", "boyut": "3840x2160"}


# ---------------------------------------------------------------- R7, P1, P2

def test_r7_calistir_ilerlemezse_hata(monkeypatch, film):
    hat = SahteHat().bagla(monkeypatch)
    monkeypatch.setattr(_pilot_uretici, "calistir", lambda f, a, r: (0, []))
    r = pilot.yurut(film)
    assert r["pilot"]["durum"] == "hata"
    assert "adım üretilemedi" in r["pilot"]["son_hata"]
    assert hat.cagrilar == []


def test_r7_oto_karar_ilerlemezse_hata(monkeypatch, film):
    onceki = {a: "gecti" for a in SIRA[:SIRA.index("karar_a")]}
    SahteHat(baslangic=onceki).bagla(monkeypatch)
    # gecilmis'i gormezden gelen bozuk hesapla ile sonsuz dongu engeli (R7) test edilir
    monkeypatch.setattr(_adim_durumu, "hesapla",
                        lambda f, gecilmis=frozenset(): _omurga_durumu({**onceki, "karar_a": "onay_bekliyor"}))
    r = pilot.yurut(film)
    assert r["pilot"]["durum"] == "hata"
    assert "adım üretilemedi" in r["pilot"]["son_hata"]


def test_p1_geri_sar_sonrasi_gercek_omurga_sor_secim_adiminda_durur(monkeypatch, film):
    """P1: gercek _adim_durumu.birlestir'de gecti olan secim adimi siradaki olmaz; geri_sar yine de durdurmali."""
    k = _hepsi_tamam_kaynaklar()
    monkeypatch.setattr(_adim_durumu, "kaynaklari_oku", lambda f: (k, []))
    monkeypatch.setattr(oto, "durum_hesapla", lambda f: {"h3_lisans_gerekli": False})

    # Gercek hesapla keyframes'i gecti sayar ve siradaki olarak atlar
    om = _adim_durumu.hesapla(film)
    assert next(a for a in om["adimlar"] if a["id"] == "keyframes")["durum"] == "gecti"
    assert om["siradaki"] != "keyframes"

    # geri_sar keyframes -> sor=['keyframes']
    pilot.olay_isle(film, "geri_sar", {"adim": "keyframes"})
    r = pilot.yurut(film)
    assert r["pilot"]["durum"] == "karar_bekliyor"
    assert r["pilot"]["adim"] == "keyframes"
    assert r["pilot"]["karar"] == "keyframes"

    # Kullanici secimi verince sor'dan duser ve pilot ilerler
    pilot.olay_isle(film, "karar_ver", {"karar": "keyframes", "aday": "03_previz/keyframes/sc01_sh01__s2.png"})
    assert "keyframes" not in _pilot_kayit.oku(film)["sor"]


def test_p2_siradaki_none_ve_omurga_bitmemisse_hata_veya_bitti(monkeypatch, film):
    k = _hepsi_tamam_kaynaklar()
    k["karar"]["k3"] = {"durum": "ok", "not": "ok"}
    k["dogrulama"]["animatik_var"] = {"durum": "hata", "neden": "ffprobe yok", "oneri": None, "olcum": {}}
    monkeypatch.setattr(_adim_durumu, "kaynaklari_oku", lambda f: (k, []))
    monkeypatch.setattr(oto, "durum_hesapla", lambda f: {"h3_lisans_gerekli": False})

    # Teslim yapilmadan siradaki=None, bitti=False (tanimsiz adim var) -> adli hata
    r1 = pilot.yurut(film)
    assert r1["pilot"]["durum"] == "hata"
    assert r1["pilot"]["son_hata"]

    # Teslim yapildiktan sonra siradaki=None, kaldi yok -> bitti
    _pilot_kayit.yaz(film, {**_pilot_kayit.VARSAYILAN, "durum": "calisiyor",
                            "teslim": {"codec": "hevc10", "boyut": "3840x2160"}})
    r2 = pilot.yurut(film)
    assert r2["pilot"]["durum"] == "bitti"


# ---------------------------------------------------------------- CLI

def test_cli_durum_olay_ve_hata_cikis_2(monkeypatch, film, capsys):
    SahteHat().bagla(monkeypatch)
    pilot.main(["durum", str(film), "--json"])
    out = json.loads(capsys.readouterr().out)
    assert out["pilot"]["durum"] == "bosta"

    pilot.main(["olay", str(film), "duraklat", "--json"])
    out2 = json.loads(capsys.readouterr().out)
    assert out2["durum"] == "duraklatildi"

    with pytest.raises(SystemExit) as exc:
        pilot.main(["olay", str(film), "bilinmeyen", "--json"])
    assert exc.value.code == 2


def test_goz_denetimi_kontrol_gerekli_hata_degil_kare_karari(monkeypatch, film):
    hat = SahteHat({a: "gecti" for a in SIRA[:SIRA.index("goz_denetimi")]}).bagla(monkeypatch)
    hat.durumlar["goz_denetimi"] = "onay_bekliyor"

    def oto_karar(f, adim, runner_fn):
        if adim == "goz_denetimi":
            raise _pilot_uretici.KareKarariGerekli("sc01_sh01: 1 kisi var, beklenen 0")
        return adim, "ok"

    monkeypatch.setattr(_pilot_uretici, "oto_karar", oto_karar)
    r = pilot.yurut(film)
    assert r["pilot"]["durum"] == "karar_bekliyor"
    assert r["pilot"]["karar"] == "keyframes"
    assert r["pilot"]["son_hata"] is None
    # Faz D3: kapi metni uyarilara yazilmaz; neden karar verisinde (kart) durur
    assert not any("1 kisi var" in u["metin"] for u in r["pilot"]["uyarilar"])
    assert r["karar_verisi"]["adaylar"] and "planlar" in r["karar_verisi"]


def test_omurgada_kalan_goz_denetimi_kontrol_gerekliyse_kare_karari(monkeypatch, film):
    hat = SahteHat({a: "gecti" for a in SIRA[:SIRA.index("goz_denetimi")]}).bagla(monkeypatch)
    hat.durumlar["goz_denetimi"] = "kaldi"
    monkeypatch.setattr(_pilot_uretici._kapi, "keyframe_sorunu_kademeli", lambda f: ("sc01_sh01: 1 kisi var", ""))
    r = pilot.yurut(film)
    assert r["pilot"]["durum"] == "karar_bekliyor"
    assert r["pilot"]["karar"] == "keyframes"
    assert r["pilot"]["son_hata"] is None
    assert not any("1 kisi var" in u["metin"] for u in r["pilot"]["uyarilar"])
    assert r["karar_verisi"]["neden"] == "sc01_sh01: 1 kisi var"


def test_goz_engeli_uyari_yazmaz_karar_bekler(monkeypatch, film):
    """Gercek oto_karar + gercek kapi: kontrol gerekli kare pilotu karar kartinda durdurur, kabul yazilmaz."""
    hat = SahteHat({a: "gecti" for a in SIRA[:SIRA.index("goz_denetimi")]}).bagla(monkeypatch)
    hat.durumlar["goz_denetimi"] = "onay_bekliyor"
    monkeypatch.setattr(_pilot_uretici, "oto_karar", _GERCEK_OTO_KARAR)
    yol = film / "03_previz" / "shotlist.json"
    sl = json.loads(yol.read_text(encoding="utf-8"))
    sl["shots"][0].update(keyframe_kontrol="gerekli",
                          keyframe_kisi={"durum": "uyusmuyor", "bulunan": 1, "belirsiz": 0, "beklenen": 0})
    yol.write_text(json.dumps(sl), encoding="utf-8")
    r = pilot.yurut(film)
    p = r["pilot"]
    assert p["durum"] == "karar_bekliyor" and p["karar"] == "keyframes" and p["adim"] == "keyframes"
    assert p["son_hata"] is None
    assert not any("kontrol gerekli" in u["metin"] for u in p["uyarilar"])
    assert not any(k.get("adim") in ("keyframes", "goz_denetimi") for k in p.get("gecmis") or [])
    kv = r["karar_verisi"]
    assert kv["planlar"][0]["nedenler"][0]["metin"] == "Karede 1 kişi görüldü, plan 0 bekliyor."
    assert "--kapi-atla" not in json.dumps(kv, ensure_ascii=False)
    sh = json.loads(yol.read_text(encoding="utf-8"))["shots"][0]
    assert sh["keyframe_kontrol"] == "gerekli" and sh["keyframe_kaynak"] == "otomatik"


def test_karar_ver_kabul_yonetmen_kaydi(monkeypatch, film):
    """SPA 'Kabul et (yonetmen)' -> karar_ver {karar: keyframes, shot, aday, kabul: true}: kaynak yonetmen."""
    SahteHat().bagla(monkeypatch)
    yol = film / "03_previz" / "shotlist.json"
    sl = json.loads(yol.read_text(encoding="utf-8"))
    sl["shots"][0].update(keyframe_kontrol="gerekli", keyframe_kisi={"durum": "belirsiz", "bulunan": 0, "belirsiz": 1,
                                                                      "beklenen": 0})
    yol.write_text(json.dumps(sl), encoding="utf-8")
    k = pilot.olay_isle(film, "karar_ver", {"karar": "keyframes", "adim": "keyframes", "shot": "sc01_sh01",
                                            "aday": "03_previz/keyframes/sc01_sh01__s1.png", "kabul": True})
    son = k["gecmis"][-1]
    assert son["kaynak"] == "yonetmen" and "yönetmen kabul etti" in son["soz"]
    sh = json.loads(yol.read_text(encoding="utf-8"))["shots"][0]
    assert "keyframe_kontrol" not in sh and "keyframe_kisi" not in sh


def _isaretle(film):
    yol = film / "03_previz" / "shotlist.json"
    sl = json.loads(yol.read_text(encoding="utf-8"))
    sl["shots"][0].update(keyframe_kontrol="gerekli", keyframe_kisi={"durum": "uyusmuyor", "bulunan": 1, "belirsiz": 0,
                                                                      "beklenen": 0})
    yol.write_text(json.dumps(sl), encoding="utf-8")
    return yol


def test_isaretli_kare_kabulsuz_karar_ver_reddedilir_kayit_degismez(monkeypatch, film):
    """Review I1: izgaradan ayni isaretli kareyi `kabul` olmadan gondermek onay penceresini atlayamaz."""
    SahteHat().bagla(monkeypatch)
    yol = _isaretle(film)
    _pilot_kayit.yaz(film, {**_pilot_kayit.oku(film), "durum": "karar_bekliyor", "adim": "keyframes", "karar": "keyframes"})
    once_kayit, once_sl = _pilot_kayit.oku(film), yol.read_text(encoding="utf-8")
    with pytest.raises(_pilot_uretici._pilot_kare.KabulGerekli):
        pilot.olay_isle(film, "karar_ver", {"karar": "keyframes", "adim": "keyframes", "shot": "sc01_sh01",
                                            "aday": "03_previz/keyframes/sc01_sh01__s1.png"})
    assert yol.read_text(encoding="utf-8") == once_sl
    sonra = _pilot_kayit.oku(film)
    assert sonra["durum"] == "karar_bekliyor" and sonra["gecmis"] == once_kayit["gecmis"]


def test_isaretli_kare_kabulsuz_cli_cikis_kodu_4(film, capsys):
    _isaretle(film)
    veri = json.dumps({"karar": "keyframes", "aday": "03_previz/keyframes/sc01_sh01__s1.png"})
    with pytest.raises(SystemExit) as e:
        pilot.main(["olay", str(film), "karar_ver", "--veri", veri, "--json"])
    assert e.value.code == pilot.KABUL_GEREKLI_KODU == 4
    assert "HATA: Bu kare kontrol istiyor; kabul için yönetmen onay penceresini kullanın." in capsys.readouterr().err


def test_omurgada_kalan_goz_denetimi_kontrol_yoksa_hata_kalir(monkeypatch, film):
    hat = SahteHat({a: "gecti" for a in SIRA[:SIRA.index("goz_denetimi")]}).bagla(monkeypatch)
    hat.durumlar["goz_denetimi"] = "kaldi"
    monkeypatch.setattr(_pilot_uretici._kapi, "keyframe_sorunu_kademeli", lambda f: ("", "goz kaydi yok"))
    r = pilot.yurut(film)
    assert r["pilot"]["durum"] == "hata"


# ---------------------------------------------------------------- Paket1 G5: cekime gecmeden bellek denetimi

def _bellek(monkeypatch, bos, rss):
    import _kapi
    monkeypatch.setattr(_kapi, "bos_ram_gb", lambda: bos)
    monkeypatch.setattr(_kapi, "mlx_rss_gb", lambda: rss)


def test_bellek_yetmezse_cekim_engeli_acik_neden_doner(monkeypatch, film):
    SahteHat().bagla(monkeypatch)
    _bellek(monkeypatch, 15.2, 11.7)
    assert pilot._cekim_engeli(film) == ("Bellek yetmiyor: boş 15.2 GB (en az 24 GB); MLX-Serve 11.7 GB. "
                                         "RAM / Modelleri Boşalt ile boşaltıp yeniden deneyin.")


def test_bellek_yetmezse_pilot_bekler_hata_degil_cekim_cagrilmaz(monkeypatch, film):
    onceki = {a: "gecti" for a in SIRA[:SIRA.index("cekim")]}
    hat = SahteHat(baslangic=onceki).bagla(monkeypatch)
    _bellek(monkeypatch, 15.2, 11.7)
    r = pilot.yurut(film)
    p = r["pilot"]
    assert p["durum"] == "bekliyor" and p["son_hata"] is None
    assert p["adim"] == "cekim" and p["is"] is None
    assert "Bellek yetmiyor: boş 15.2 GB" in p["bekleme_nedeni"]
    assert "cekim" not in hat.cagrilar
    # yeniden yurutme (ornegin Yeniden dene) bellek hala yetmiyorsa yine bekler, donguye girmez
    pilot.olay_isle(film, "basla", {})
    assert pilot.yurut(film)["pilot"]["durum"] == "bekliyor"
    assert "cekim" not in hat.cagrilar


def test_bellek_bosalinca_pilot_cekime_gecer_ve_neden_temizlenir(monkeypatch, film):
    onceki = {a: "gecti" for a in SIRA[:SIRA.index("cekim")]}
    hat = SahteHat(baslangic=onceki).bagla(monkeypatch)
    _bellek(monkeypatch, 15.2, 11.7)
    pilot.yurut(film)
    _bellek(monkeypatch, 30.0, 0.5)
    pilot.olay_isle(film, "basla", {})
    r = pilot.yurut(film)
    assert "cekim" in hat.cagrilar
    assert r["pilot"]["bekleme_nedeni"] is None


def test_h3_plani_yoksa_bellek_engeli_yok(monkeypatch, film):
    SahteHat().bagla(monkeypatch)
    _bellek(monkeypatch, 4.0, 0.0)
    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    sl["shots"][0]["engine"] = "kod"
    (film / "03_previz" / "shotlist.json").write_text(json.dumps(sl), encoding="utf-8")
    assert pilot._cekim_engeli(film) is None


def test_lisans_yokken_adim_basinda_engel_yok_h3_bellek_esigi_beklenmez(monkeypatch, film):
    """Faz 1.5a inceleme I1: lisans H3 cekim kaleminin onunde denetlenir; bu turda H3 kosmayacagi icin H3 RAM esigi
    kod/Blender planlarini bekletmez."""
    SahteHat(lisans=True).bagla(monkeypatch)
    _bellek(monkeypatch, 4.0, 0.0)
    assert pilot._cekim_engeli(film) is None


# ---------------------------------------------------------------- Paket1 fix 2: engel yalniz cekilecek H3 kaldiysa

def _take_log(film, satirlar):
    d = film / "04_cekim"
    takes = d / "takes"
    takes.mkdir(parents=True, exist_ok=True)
    satir_metinleri = []
    for i, (s, k, kapi) in enumerate(satirlar, 1):
        take = f"{s}__{k}__t{i}"
        (takes / f"{take}.mp4").write_bytes(__import__("yardimci").gecerli_minik_mp4())
        satir_metinleri.append(f"{s},{k},{kapi},{take}\n")
    (d / "take-log.csv").write_text("shot,katman,kapi,take\n" + "".join(satir_metinleri), encoding="utf-8")


def test_cekilecek_h3_ortak_kurali_take_loga_bakar(film):
    katman = _pilot_uretici.CEKIM_KATMANI
    assert oto.cekilecek_h3(film, katman) == ["sc01_sh01"]
    _take_log(film, [("sc01_sh01", "kilit", "GECTI"), ("sc01_sh01", katman, "ONIZLEME")])
    assert oto.cekilecek_h3(film, katman) == ["sc01_sh01"]   # baska katman ve onizleme sayilmaz
    _take_log(film, [("sc01_sh01", katman, "GECTI")])
    assert oto.cekilecek_h3(film, katman) == []


def test_cekim_tamamsa_dusuk_ramde_bile_bellek_engeli_yok(monkeypatch, film):
    SahteHat().bagla(monkeypatch)
    _bellek(monkeypatch, 4.0, 0.0)
    _take_log(film, [("sc01_sh01", _pilot_uretici.CEKIM_KATMANI, "GECTI")])
    assert pilot._cekim_engeli(film) is None


def test_cekim_tamam_adim_kurgu_dusuk_ram_pilot_beklemez(monkeypatch, film):
    onceki = {a: "gecti" for a in SIRA[:SIRA.index("kurgu")]}
    hat = SahteHat(baslangic=onceki).bagla(monkeypatch)
    _bellek(monkeypatch, 4.0, 0.0)
    _take_log(film, [("sc01_sh01", _pilot_uretici.CEKIM_KATMANI, "GECTI")])
    r = pilot.yurut(film)
    assert "kurgu" in hat.cagrilar
    assert r["pilot"]["durum"] != "bekliyor" and not r["pilot"].get("bekleme_nedeni")


def test_cekilecek_h3_var_adim_cekim_dusuk_ram_bekler(monkeypatch, film):
    onceki = {a: "gecti" for a in SIRA[:SIRA.index("cekim")]}
    hat = SahteHat(baslangic=onceki).bagla(monkeypatch)
    _bellek(monkeypatch, 4.0, 0.0)
    _take_log(film, [("sc01_sh01", "kilit", "GECTI")])   # cekim katmaninda take yok: cekilecek
    r = pilot.yurut(film)
    assert r["pilot"]["durum"] == "bekliyor" and "cekim" not in hat.cagrilar


def test_lisans_ve_butce_engeli_cekim_tamam_olsa_da_kalir(monkeypatch, film):
    SahteHat(lisans=True).bagla(monkeypatch)
    _take_log(film, [("sc01_sh01", _pilot_uretici.CEKIM_KATMANI, "GECTI")])
    assert pilot._cekim_engeli(film) is None          # lisans adim basinda engel degil (inceleme I1)
    SahteHat(lisans=True, gpu_dk=10_000.0).bagla(monkeypatch)
    assert "GPU bütçesi yetmiyor" in pilot._cekim_engeli(film)
    SahteHat(gpu_dk=10_000.0).bagla(monkeypatch)
    assert "GPU bütçesi yetmiyor" in pilot._cekim_engeli(film)


def test_bos_ram_olculemezse_pilot_bekler_cekim_cagrilmaz(monkeypatch, film):
    onceki = {a: "gecti" for a in SIRA[:SIRA.index("cekim")]}
    hat = SahteHat(baslangic=onceki).bagla(monkeypatch)
    _bellek(monkeypatch, None, 0.0)
    r = pilot.yurut(film)
    assert r["pilot"]["durum"] == "bekliyor" and "cekim" not in hat.cagrilar
    assert "Boş RAM ölçülemedi" in r["pilot"]["bekleme_nedeni"]


# ---------------------------------------------------------------- Paket1 fix 5: Yeniden dene geri alinirsa bekleme korunur

def test_bekle_olayi_bekleme_durumunu_geri_yukler(monkeypatch, film):
    onceki = {a: "gecti" for a in SIRA[:SIRA.index("cekim")]}
    SahteHat(baslangic=onceki).bagla(monkeypatch)
    _bellek(monkeypatch, 15.2, 11.7)
    neden = pilot.yurut(film)["pilot"]["bekleme_nedeni"]
    k = pilot.olay_isle(film, "basla", {})
    assert k["durum"] == "calisiyor" and k["bekleme_nedeni"] == neden   # rota geri alma icin nedeni buradan okur
    k = pilot.olay_isle(film, "bekle", {"neden": neden})
    assert k["durum"] == "bekliyor" and k["bekleme_nedeni"] == neden
    assert k["is"] is None and k["son_hata"] is None


def test_bekle_olayi_nedensiz_reddedilir(film):
    for veri in ({}, {"neden": "   "}, {"neden": 3}):
        with pytest.raises(ValueError):
            pilot.olay_isle(film, "bekle", veri)


def test_durdur_bekleme_nedenini_temizler(monkeypatch, film):
    onceki = {a: "gecti" for a in SIRA[:SIRA.index("cekim")]}
    SahteHat(baslangic=onceki).bagla(monkeypatch)
    _bellek(monkeypatch, 15.2, 11.7)
    pilot.yurut(film)
    k = pilot.olay_isle(film, "durdur", {})
    assert k["durum"] == "bosta" and k["bekleme_nedeni"] is None


def test_geri_sar_sinopsis_eski_metni_bak_dosyasina_yedekler(film):
    sin_p = film / "02_senaryo" / "sinopsis.md"
    (film / "02_senaryo" / "hikaye.json").write_text(
        json.dumps({"sinopsis": {"durum": "hazir"}, "anlatim": {"x": 1}}), encoding="utf-8")
    # geri_sar sinopsis (hemen ya da bekleyen) _sinopsis_sifirla ile uygulanir
    pilot._sinopsis_sifirla(film)
    assert not sin_p.exists()
    bak = film / "02_senaryo" / "sinopsis.md.bak"
    assert bak.read_text(encoding="utf-8") == "Bir gemi sis icinde kalkar."
    hikaye = json.loads((film / "02_senaryo" / "hikaye.json").read_text(encoding="utf-8"))
    assert "sinopsis" not in hikaye and hikaye["anlatim"] == {"x": 1}

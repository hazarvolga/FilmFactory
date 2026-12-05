"""Uretici koprusu: omurga adimi -> bugunku oto.py ureticileri; pilot ve yonetmen kararlarinin kaydi."""
import csv
import json

import pytest

import _pilot_kayit
import _pilot_uretici
import oto

BRIEF = """# Brief: Test

- Amac (bu film ne ise yarayacak): deneme
- Sure hedefi: 30 sn
- Platform ve en-boy orani: YouTube 16:9
- **Gosterim bolgesi (ulkeler, ISO kodu):** TR
- GPU bütçesi (en fazla kaç saat üretim): 4 saat
"""


class Sahte:
    """runner_fn yerine: (komut, args) kaydeder, hep basarili doner."""

    def __init__(self, rc=0):
        self.komutlar = []
        self.rc = rc

    def __call__(self, komut, args):
        self.komutlar.append((komut, [str(a) for a in args]))
        return self.rc, "", ""


@pytest.fixture
def fake():
    return Sahte()


@pytest.fixture
def film(tmp_path):
    f = tmp_path / "deneme"
    (f / "00_brief").mkdir(parents=True)
    (f / "00_brief" / "brief.md").write_text(BRIEF, encoding="utf-8")
    (f / "03_previz" / "keyframes").mkdir(parents=True)
    shots = [{"id": "sc01_sh01", "engine": "h3", "action": "kosar", "keyframe": "03_previz/keyframes/sc01_sh01__s1.png",
              "keyframe_kaynak": "otomatik", "keyframe_kontrol": "gerekli"}]
    (f / "03_previz" / "shotlist.json").write_text(json.dumps({"aspect": "16:9", "shots": shots}), encoding="utf-8")
    (f / "03_previz" / "keyframes" / "sc01_sh01__s1.png").write_bytes(b"png")
    (f / "03_previz" / "keyframes" / "sc01_sh01__s2.png").write_bytes(b"png")
    (f / "05_kurgu").mkdir(parents=True)
    (f / "05_kurgu" / "edit.json").write_text(json.dumps({"fps": 24, "klipler": [{"shot": "sc01_sh01"}]}), encoding="utf-8")
    return f


def _take_log(film, satirlar):
    p = film / "04_cekim" / "take-log.csv"
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["take", "shot", "katman", "kapi", "karar", "not"])
        w.writeheader()
        for s in satirlar:
            w.writerow(s)
    return p


def _en_boy(film, oran):
    sl = film / "03_previz" / "shotlist.json"
    sl.write_text(json.dumps({**json.loads(sl.read_text(encoding="utf-8")), "aspect": oran}), encoding="utf-8")


def _durak2_sahte(monkeypatch, gpu_dk=10.0, lisans=False):
    cagri = []

    def baslat(film, durak=1, calistir=None, katman=None, boyut="1920x1080", **_):
        cagri.append(("baslat", durak, katman) if durak == 2 else ("baslat", durak, boyut))
        return 0, {"uyarilar": ["u1"]}

    monkeypatch.setattr(oto, "baslat", baslat)
    monkeypatch.setattr(oto, "durum_hesapla", lambda f: {"h3_lisans_gerekli": lisans})
    monkeypatch.setattr(oto, "_durak2_plan", lambda f, k, a, *x, **y: ([], gpu_dk))
    return cagri


# ---------------------------------------------------------------- SEGMENT ve calistir

def test_segment_omurga_adimlarini_birimlere_boler():
    assert _pilot_uretici.SEGMENT["temel"] == "durak1"
    assert _pilot_uretici.SEGMENT["storyboard_tahta"] == "durak1"
    assert _pilot_uretici.SEGMENT["animatik"] == "durak1" and _pilot_uretici.SEGMENT["ses_taslagi"] == "durak1"
    for a in ("cekim", "take_qc", "dailies", "kurgu", "kesilemez_an", "muzik", "sfx", "miks"):
        assert _pilot_uretici.SEGMENT[a] == "durak2"
    for a in ("master", "master_olcum", "lisans_raporu"):
        assert _pilot_uretici.SEGMENT[a] == "durak3"
    assert not {"karar_a", "k1", "k2", "k3"} & set(_pilot_uretici.SEGMENT)


def test_cekim_durak2yi_orta_katmanla_bir_kez_calistirir(monkeypatch, film, fake):
    cagri = _durak2_sahte(monkeypatch)
    rc, uyarilar = _pilot_uretici.calistir(film, "cekim", fake)
    assert rc == 0 and "u1" in uyarilar
    assert cagri == [("baslat", 2, "orta")]


def test_cekim_gpu_butcesini_asarsa_baslamaz(monkeypatch, film, fake):
    cagri = _durak2_sahte(monkeypatch, gpu_dk=300.0)
    rc, uyarilar = _pilot_uretici.calistir(film, "cekim", fake)
    assert rc != 0 and cagri == []
    assert any("4 saat" in u for u in uyarilar)


def test_cekim_h3_lisansi_yoksa_h3_disi_kalemler_kosar_sonra_bekler(monkeypatch, film, fake):
    """Faz 1.5a inceleme I1: lisans yokken Durak 2 reddedilmez; oto yalniz H3 disi kalemleri kosar
    (yalniz_h3_disi) ve H3 cekiminin onunde lisans bekler; pilot bunu LisansBekliyor olarak alir."""
    gelen = {}

    def baslat(film, durak=1, calistir=None, katman=None, **kw):
        gelen.update(kw, durak=durak)
        return 0, {"durum": oto.LISANS_BEKLIYOR, "uyarilar": ["kod cekildi", oto.LISANS_BEKLIYOR_UYARI]}

    _durak2_sahte(monkeypatch, lisans=True)
    monkeypatch.setattr(oto, "baslat", baslat)
    with pytest.raises(_pilot_uretici.LisansBekliyor) as e:
        _pilot_uretici.calistir(film, "cekim", fake)
    assert gelen["durak"] == 2 and gelen["yalniz_h3_disi"] is True
    assert e.value.uyarilar == ["kod cekildi"]


def test_master_onizleme_1080p_durak3(monkeypatch, film, fake):
    cagri = _durak2_sahte(monkeypatch)
    rc, _ = _pilot_uretici.calistir(film, "master", fake)
    assert rc == 0 and cagri == [("baslat", 3, "1920x1080")]


def test_master_onizleme_21_9_kurgu_cozunurlugunde(monkeypatch, film, fake):
    _en_boy(film, "21:9")
    cagri = _durak2_sahte(monkeypatch)
    rc, _ = _pilot_uretici.calistir(film, "master", fake)
    assert rc == 0 and cagri == [("baslat", 3, "1920x804")]


def test_sinopsis_calistir_yalniz_taslak_uretir(monkeypatch, film, fake):
    monkeypatch.setattr(oto, "_durak1_adim_nesnesi", lambda f, a: {"id": a, "durum": "bekliyor"})
    rc, _ = _pilot_uretici.calistir(film, "sinopsis", fake)
    assert rc == 0
    assert ("hikaye", ["sinopsis", str(film)]) in fake.komutlar
    assert not any("onayla" in a for _, a in fake.komutlar)


def test_niyet_calistir_onay_yazmaz(monkeypatch, film, fake):
    def niyet(f, runner_fn, calistirilan, uyarilar):
        runner_fn("niyet", ["yaz", str(f), "sc01_sh01", "soz", "--json"])
        runner_fn("onay", ["ver", str(f), "--kapi", "niyet", "--shot", "sc01_sh01", "--kaynak", "otomatik"])

    monkeypatch.setattr(oto, "_durak1_adim_nesnesi", lambda f, a: {"id": a, "durum": "bekliyor"})
    monkeypatch.setattr(oto, "_niyet_yurut", niyet)
    rc, _ = _pilot_uretici.calistir(film, "niyet", fake)
    assert rc == 0 and [k for k, _ in fake.komutlar] == ["niyet"]


def test_calistir_bilinmeyen_adim_keyerror(film, fake):
    with pytest.raises(KeyError):
        _pilot_uretici.calistir(film, "k1", fake)


# ---------------------------------------------------------------- oto_karar

def _otomatik_kip(film, onaylar=None):
    (film / "onaylar.json").write_text(
        json.dumps({"kip": "otomatik", "onaylar": onaylar or {}}),
        encoding="utf-8",
    )


def test_oto_karar_tanimsiz_adim_keyerror(film, fake):
    with pytest.raises(KeyError):
        _pilot_uretici.oto_karar(film, "sinopsis", fake)


def test_oto_karar_k1_storyboard_otomatik_onayi(film, fake):
    _otomatik_kip(film)
    ad, soz = _pilot_uretici.oto_karar(film, "k1", fake)
    assert ("onay", ["ver", str(film), "--kapi", "storyboard", "--not", _pilot_uretici.PILOT_NOTU,
                     "--kaynak", "otomatik"]) in fake.komutlar
    assert ad and soz


def test_oto_karar_k1_yonetmen_onayini_ezmez(film, fake):
    _otomatik_kip(film, {"storyboard": {"kaynak": "yonetmen", "not": "tamam"}})
    _pilot_uretici.oto_karar(film, "k1", fake)
    assert fake.komutlar == []


def test_oto_karar_goz_denetimi_ok_damgalamaz(monkeypatch, film, fake):
    _otomatik_kip(film)
    monkeypatch.setattr(_pilot_uretici._kapi, "keyframe_sorunu_kipe_gore", lambda f: ("", "goz kaydi yok: sc01_sh01"))
    _, soz = _pilot_uretici.oto_karar(film, "goz_denetimi", fake)
    assert "goz kaydi yok" in soz and fake.komutlar == []


def test_oto_karar_goz_denetimi_blokta_durur(monkeypatch, film, fake):
    _otomatik_kip(film)
    monkeypatch.setattr(_pilot_uretici._kapi, "keyframe_sorunu_kipe_gore", lambda f: ("kontrol gerekli: sc01_sh01", ""))
    with pytest.raises(RuntimeError):
        _pilot_uretici.oto_karar(film, "goz_denetimi", fake)


def test_oto_karar_niyet_otomatik_onay_yazar(monkeypatch, film, fake):
    _otomatik_kip(film)
    def niyet(f, runner_fn, calistirilan, uyarilar):
        args = ["ver", str(f), "--kapi", "niyet", "--shot", "sc01_sh01", "--kaynak", "otomatik"]
        rc, _, _ = runner_fn("onay", args)
        calistirilan.append({"adim": "niyet", "komut": ["onay", *args], "cikis": rc})

    monkeypatch.setattr(oto, "_niyet_yurut", niyet)
    _, soz = _pilot_uretici.oto_karar(film, "niyet", fake)
    assert fake.komutlar[0][0] == "onay" and "1 niyet" in soz
    with pytest.raises(RuntimeError):
        _pilot_uretici.oto_karar(film, "niyet", Sahte(rc=2))


def test_oto_karar_k3_teslim_secilmeden_gecmez(film, fake):
    _otomatik_kip(film)
    with pytest.raises(ValueError):
        _pilot_uretici.oto_karar(film, "k3", fake)
    _pilot_kayit.yaz(film, {**_pilot_kayit.oku(film), "teslim": {"codec": "prores", "boyut": "3840x2160"}})
    _, soz = _pilot_uretici.oto_karar(film, "k3", fake)
    assert "prores" in soz


@pytest.mark.parametrize("adim", ("karar_a", "niyet", "goz_denetimi", "k1", "k2", "k3"))
def test_oto_karar_tum_adimlar_yonetmen_kipinde_gecmez(film, fake, adim):
    with pytest.raises(RuntimeError):
        _pilot_uretici.oto_karar(film, adim, fake)


# ---------------------------------------------------------------- karar_uygula

def test_sinopsis_bos_notla_onaylanmaz(film, fake):
    with pytest.raises(ValueError):
        _pilot_uretici.karar_uygula(film, "sinopsis", {"not": "  "}, fake)
    assert fake.komutlar == []


def test_sinopsis_notla_hikaye_onayla_cagirir(film, fake):
    _pilot_uretici.karar_uygula(film, "sinopsis", {"not": "Uygun"}, fake)
    assert ("hikaye", ["onayla", str(film), "sinopsis", "--not", "Uygun"]) in fake.komutlar


def test_sinopsis_duzenlenmis_metin_once_kaydedilir(film, fake):
    _pilot_uretici.karar_uygula(film, "sinopsis", {"not": "Uygun", "metin": "Yeni metin"}, fake)
    assert [a[0] for _, a in fake.komutlar] == ["kaydet", "onayla"]
    assert fake.komutlar[0] == ("hikaye", ["kaydet", str(film), "sinopsis", "--metin", "Yeni metin"])


def test_sinopsis_onay_hatasi_sessiz_gecmez(film):
    with pytest.raises(RuntimeError):
        _pilot_uretici.karar_uygula(film, "sinopsis", {"not": "Uygun"}, Sahte(rc=2))


def test_master_teslim_gecersiz_codec_reddedilir(film, fake):
    with pytest.raises(ValueError):
        _pilot_uretici.karar_uygula(film, "master_teslim", {"codec": "vp9", "boyut": "3840x2160"}, fake)


def test_master_teslim_gecersiz_boyut_reddedilir(film, fake):
    with pytest.raises(ValueError):
        _pilot_uretici.karar_uygula(film, "master_teslim", {"codec": "hevc10", "boyut": "3840x1608"}, fake)


def test_master_teslim_gecerli_secim(film, fake):
    ad, soz = _pilot_uretici.karar_uygula(film, "master_teslim", {"codec": "h264", "boyut": "2560x1440"}, fake)
    assert "h264" in soz and "2560x1440" in soz and fake.komutlar == []


def test_look_oneri_kilit_notuyla_dna_kilitler(film, fake):
    _pilot_uretici.karar_uygula(film, "look_oneri", {"kilit_notu": "Soguk ton"}, fake)
    assert ("dna", ["kilitle", str(film), "--not", "Soguk ton"]) in fake.komutlar


def test_keyframes_aday_secimi_shotliste_yazilir(film, fake):
    _pilot_uretici.karar_uygula(film, "keyframes", {"aday": "03_previz/keyframes/sc01_sh01__s2.png"}, fake)
    shot = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))["shots"][0]
    assert shot["keyframe"] == "03_previz/keyframes/sc01_sh01__s2.png"
    assert shot["keyframe_kaynak"] == "yonetmen" and "keyframe_kontrol" not in shot


def test_keyframes_film_disi_aday_reddedilir(film, fake):
    with pytest.raises(ValueError):
        _pilot_uretici.karar_uygula(film, "keyframes", {"aday": "../disari.png"}, fake)


def _shotlist(film):
    return json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))


def test_isaretli_kare_kabulsuz_yeniden_secim_reddedilir(film, fake):
    """Review I1: kontrol isteyen secili kare `kabul` olmadan yeniden secilemez; izler silinmez, kayit degismez."""
    yol = film / "03_previz" / "shotlist.json"
    sl = _shotlist(film)
    sl["shots"][0].update(keyframe_denetim={"gemi": {"gecti": False, "maddeler": []}},
                          keyframe_kisi={"durum": "uyusmuyor", "bulunan": 1, "belirsiz": 0, "beklenen": 0})
    yol.write_text(json.dumps(sl), encoding="utf-8")
    once = yol.read_text(encoding="utf-8")
    with pytest.raises(_pilot_uretici._pilot_kare.KabulGerekli) as e:
        _pilot_uretici.karar_uygula(film, "keyframes", {"shot": "sc01_sh01", "aday": "03_previz/keyframes/sc01_sh01__s1.png"},
                                    fake)
    assert str(e.value) == "Bu kare kontrol istiyor; kabul için yönetmen onay penceresini kullanın."
    assert "--" not in str(e.value)
    assert isinstance(e.value, ValueError)
    assert yol.read_text(encoding="utf-8") == once


def test_isaretli_kare_kabul_false_ile_de_reddedilir(film, fake):
    with pytest.raises(_pilot_uretici._pilot_kare.KabulGerekli):
        _pilot_uretici.karar_uygula(film, "keyframes", {"aday": "03_previz/keyframes/sc01_sh01__s1.png", "kabul": False}, fake)
    assert _shotlist(film)["shots"][0]["keyframe_kontrol"] == "gerekli"


def test_isaretsiz_ayni_kare_yeniden_secilebilir(film, fake):
    yol = film / "03_previz" / "shotlist.json"
    sl = _shotlist(film)
    sl["shots"][0].pop("keyframe_kontrol")
    yol.write_text(json.dumps(sl), encoding="utf-8")
    _pilot_uretici.karar_uygula(film, "keyframes", {"aday": "03_previz/keyframes/sc01_sh01__s1.png"}, fake)
    shot = _shotlist(film)["shots"][0]
    assert shot["keyframe"] == "03_previz/keyframes/sc01_sh01__s1.png" and shot["keyframe_kaynak"] == "yonetmen"


def test_isaretli_planda_baska_aday_secimi_izleri_siler(film, fake):
    yol = film / "03_previz" / "shotlist.json"
    sl = _shotlist(film)
    sl["shots"][0].update(keyframe_kisi={"durum": "belirsiz", "bulunan": 0, "belirsiz": 1, "beklenen": 0})
    yol.write_text(json.dumps(sl), encoding="utf-8")
    ad, soz = _pilot_uretici.karar_uygula(film, "keyframes", {"shot": "sc01_sh01",
                                                               "aday": "03_previz/keyframes/sc01_sh01__s2.png"}, fake)
    shot = _shotlist(film)["shots"][0]
    assert shot["keyframe"] == "03_previz/keyframes/sc01_sh01__s2.png"
    assert not any(k in shot for k in ("keyframe_kontrol", "keyframe_denetim", "keyframe_kisi"))
    assert soz == "sc01_sh01: sc01_sh01__s2.png"


def test_isaretli_kare_kabul_true_ile_yonetmen_kabulu(film, fake):
    ad, soz = _pilot_uretici.karar_uygula(film, "keyframes", {"shot": "sc01_sh01", "kabul": True,
                                                               "aday": "03_previz/keyframes/sc01_sh01__s1.png"}, fake)
    assert "yönetmen kabul etti" in soz
    assert "keyframe_kontrol" not in _shotlist(film)["shots"][0]


def test_keyframes_shot_uyusmazligi_reddedilir(film, fake):
    with pytest.raises(ValueError):
        _pilot_uretici.karar_uygula(
            film, "keyframes", {"shot": "sc01_sh02", "aday": "03_previz/keyframes/sc01_sh01__s2.png"}, fake
        )


def test_dailies_take_secimi_take_loga_yazilir(film, fake):
    p = _take_log(film, [
        {"take": "t1", "shot": "sc01_sh01", "katman": "orta", "kapi": "GECTI", "karar": "SECILDI", "not": ""},
        {"take": "t2", "shot": "sc01_sh01", "katman": "orta", "kapi": "GECTI", "karar": "", "not": ""},
    ])
    _pilot_uretici.karar_uygula(film, "dailies", {"take": "t2", "durum": "SECILDI"}, fake)
    with p.open(newline="", encoding="utf-8") as fh:
        satir = {r["take"]: r["karar"] for r in csv.DictReader(fh)}
    assert satir == {"t1": "YEDEK", "t2": "SECILDI"}


def test_dailies_gecersiz_durum_reddedilir(film, fake):
    _take_log(film, [{"take": "t1", "shot": "sc01_sh01", "katman": "orta", "kapi": "GECTI", "karar": "", "not": ""}])
    with pytest.raises(ValueError):
        _pilot_uretici.karar_uygula(film, "dailies", {"take": "t1", "durum": "BELKI"}, fake)


def test_dailies_take_log_atomik_yazilir(monkeypatch, film, fake):
    import os
    p = _take_log(film, [{"take": "t1", "shot": "sc01_sh01", "katman": "orta", "kapi": "GECTI", "karar": "", "not": ""}])
    yerine_konan = []
    gercek_replace = os.replace

    def takip_replace(src, dst):
        yerine_konan.append((str(src), str(dst)))
        return gercek_replace(src, dst)

    monkeypatch.setattr(_pilot_uretici.os, "replace", takip_replace)
    _pilot_uretici.karar_uygula(film, "dailies", {"take": "t1", "durum": "SECILDI"}, fake)
    assert len(yerine_konan) == 1 and yerine_konan[0][0] != str(p) and yerine_konan[0][1] == str(p)
    assert sorted(x.name for x in p.parent.iterdir()) == ["take-log.csv", "take-log.csv.lock"]


def test_cekim_orta_secimi_yeniden_cekmez(monkeypatch, film, fake):
    cagri = _durak2_sahte(monkeypatch)
    _pilot_uretici.karar_uygula(film, "cekim", {"katman": "orta"}, fake)
    assert cagri == []


def test_cekim_kilit_secimi_kilit_katmaniyla_ceker(monkeypatch, film, fake):
    cagri = _durak2_sahte(monkeypatch)
    _pilot_uretici.karar_uygula(film, "cekim", {"katman": "kilit"}, fake)
    assert cagri == [("baslat", 2, "kilit")]


def test_cekim_gecersiz_katman_reddedilir(film, fake):
    with pytest.raises(ValueError):
        _pilot_uretici.karar_uygula(film, "cekim", {"katman": "taslak"}, fake)


def test_yonetmen_k1_onayi_notla(film, fake):
    _pilot_uretici.karar_uygula(film, "k1", {"not": "Tahta iyi"}, fake)
    assert ("onay", ["ver", str(film), "--kapi", "storyboard", "--not", "Tahta iyi", "--kaynak", "yonetmen"]) in fake.komutlar


def test_karar_uygula_bilinmeyen_keyerror(film, fake):
    with pytest.raises(KeyError):
        _pilot_uretici.karar_uygula(film, "bilinmeyen", {}, fake)


# ---------------------------------------------------------------- teslim

def test_teslim_codec_kurguya_gecer(film, fake):
    rc = _pilot_uretici.teslim(film, "prores", "2560x1440", fake)
    assert rc == 0
    kurgu = next(a for k, a in fake.komutlar if k == "kurgu")
    assert kurgu[kurgu.index("--codec") + 1] == "prores" and "2560x1440" in kurgu
    assert kurgu[kurgu.index("--cikti") + 1].endswith(".mov")
    # Faz A: grade.json yoksa renk baslangic, temiz master, ic renkli master (_RENK), qc, lisans
    assert [k for k, _ in fake.komutlar] == ["renk", "kurgu", "kurgu", "bitir", "lisans"]
    assert "--renk" in fake.komutlar[2][1] and "--renk" not in kurgu


def test_teslim_hata_verirse_durur(film):
    sahte = Sahte(rc=1)
    assert _pilot_uretici.teslim(film, "hevc10", "3840x2160", sahte) == 1
    assert [k for k, _ in sahte.komutlar] == ["renk"]    # ilk adim (renk baslangic) hata verince durur


def test_teslim_gecersiz_codec_reddedilir(film, fake):
    with pytest.raises(ValueError):
        _pilot_uretici.teslim(film, "vp9", "3840x2160", fake)


def test_teslim_kaynak_yoksa_anlamli_hata(film, fake):
    (film / "05_kurgu" / "edit.json").unlink()
    with pytest.raises(RuntimeError, match="kaynak kurgu"):
        _pilot_uretici.teslim(film, "hevc10", "3840x2160", fake)


# ---------------------------------------------------------------- karar_verisi ve GPU butcesi

def test_karar_verisi_sinopsis_metni(film):
    (film / "02_senaryo").mkdir()
    (film / "02_senaryo" / "sinopsis.md").write_text("Bir gemi kalkar.", encoding="utf-8")
    assert _pilot_uretici.karar_verisi(film, "sinopsis") == {"metin": "Bir gemi kalkar."}


def test_karar_verisi_master_teslim(monkeypatch, film):
    masters = film / "08_teslim" / "masters"
    masters.mkdir(parents=True)
    (masters / "deneme_1080p_optical_LOOK0.mp4").write_bytes(b"x")
    monkeypatch.setattr(_pilot_uretici._dogrulayici, "master_olcum", lambda f: {"durum": "gecti", "olcum": {"lufs": -14.0}})
    v = _pilot_uretici.karar_verisi(film, "master_teslim")
    assert v["master"] == "08_teslim/masters/deneme_1080p_optical_LOOK0.mp4"
    assert v["olcum"]["durum"] == "gecti"
    assert v["codecler"] == ["hevc10", "prores", "h264"]
    assert v["boyutlar"] == ["1920x1080", "2560x1440", "3840x2160"]


def test_karar_verisi_master_teslim_dosyasini_onizleme_saymaz(monkeypatch, film):
    import os
    masters = film / "08_teslim" / "masters"
    masters.mkdir(parents=True)
    onizleme = masters / "deneme_1080p_optical_LOOK0.mp4"
    onizleme.write_bytes(b"x")
    for i, ad in enumerate(("deneme_4k_optical_LOOK0.mp4", "deneme_1080p_optical_h264_LOOK0.mp4", "deneme_4k_ai_prores_LOOK0.mov")):
        (masters / ad).write_bytes(b"x")
        os.utime(masters / ad, (onizleme.stat().st_mtime + 10 + i,) * 2)
    monkeypatch.setattr(_pilot_uretici._dogrulayici, "master_olcum", lambda f: {})
    assert _pilot_uretici.karar_verisi(film, "master_teslim")["master"] == "08_teslim/masters/deneme_1080p_optical_LOOK0.mp4"


def test_karar_verisi_21_9_boyutlari(monkeypatch, film):
    _en_boy(film, "21:9")
    monkeypatch.setattr(_pilot_uretici._dogrulayici, "master_olcum", lambda f: {})
    assert _pilot_uretici.karar_verisi(film, "master_teslim")["boyutlar"] == ["1920x804", "3840x1608"]


def test_karar_verisi_keyframes_adaylari(film):
    v = _pilot_uretici.karar_verisi(film, "keyframes")
    yollar = {a["yol"] for a in v["adaylar"]}
    assert yollar == {"03_previz/keyframes/sc01_sh01__s1.png", "03_previz/keyframes/sc01_sh01__s2.png"}


def test_karar_verisi_dailies_takeleri(film):
    _take_log(film, [{"take": "t1", "shot": "sc01_sh01", "katman": "orta", "kapi": "GECTI", "karar": "", "not": ""}])
    v = _pilot_uretici.karar_verisi(film, "dailies")
    assert v["takeler"][0]["yol"] == "04_cekim/takes/t1.mp4"
    assert v["takeler"][0]["shot"] == "sc01_sh01" and v["takeler"][0]["kapi"] == "GECTI"


def test_karar_verisi_cekim_katmanlari(monkeypatch, film):
    _durak2_sahte(monkeypatch, gpu_dk=12.0)
    v = _pilot_uretici.karar_verisi(film, "cekim")
    assert v["katmanlar"] == ["orta", "kilit"] and v["gpu_tahmin_dk"]["kilit"] == 12.0


def test_karar_verisi_bilinmeyen_keyerror(film):
    with pytest.raises(KeyError):
        _pilot_uretici.karar_verisi(film, "bilinmeyen")


def test_gpu_butcesi_brief_satirindan_okunur(film):
    assert _pilot_uretici.gpu_butcesi_dk(film) == 240


def test_gpu_butcesi_ondalik_ve_yok(film):
    brief = film / "00_brief" / "brief.md"
    brief.write_text(BRIEF.replace("4 saat", "1,5 saat"), encoding="utf-8")
    assert _pilot_uretici.gpu_butcesi_dk(film) == 90
    brief.write_text(BRIEF.replace("4 saat", "90 dk"), encoding="utf-8")
    assert _pilot_uretici.gpu_butcesi_dk(film) == 90
    brief.write_text(BRIEF.replace("4 saat", "45 dakika"), encoding="utf-8")
    assert _pilot_uretici.gpu_butcesi_dk(film) == 45
    brief.write_text(BRIEF.replace("4 saat", ""), encoding="utf-8")
    assert _pilot_uretici.gpu_butcesi_dk(film) is None


def test_oto_karar_goz_kontrol_gerekli_kare_karari_ister(monkeypatch, film, fake):
    _otomatik_kip(film)
    monkeypatch.setattr(_pilot_uretici._kapi, "keyframe_sorunu_kipe_gore", lambda f: ("kontrol gerekli: sc01_sh01", ""))
    with pytest.raises(_pilot_uretici.KareKarariGerekli) as e:
        _pilot_uretici.oto_karar(film, "goz_denetimi", fake)
    assert "sc01_sh01" in e.value.neden


def test_keyframe_karar_verisi_denetim_nedenini_tasir(monkeypatch, film):
    monkeypatch.setattr(_pilot_uretici._kapi, "keyframe_sorunu_kademeli", lambda f: ("1 kisi var, beklenen 0", ""))
    veri = _pilot_uretici.karar_verisi(film, "keyframes")
    assert veri["neden"] == "1 kisi var, beklenen 0"
    assert veri["adaylar"][0]["shot"] == "sc01_sh01"


# ---------------------------------------------------------------- Faz D3: goz karar karti verisi ve yonetmen kabulu

def _plan_guncelle(film, **alanlar):
    yol = film / "03_previz" / "shotlist.json"
    sl = json.loads(yol.read_text(encoding="utf-8"))
    sl["shots"][0].update(alanlar)
    yol.write_text(json.dumps(sl), encoding="utf-8")


def _plan_oku(film):
    return json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))["shots"][0]


def test_kare_nedenleri_turleri():
    taban = {"keyframe_kontrol": "gerekli"}
    kisi = _pilot_uretici._kare_nedenleri({**taban, "keyframe_kisi": {"durum": "uyusmuyor", "bulunan": 1, "belirsiz": 0,
                                                                        "beklenen": 0}})
    assert kisi == [{"tur": "kisi", "metin": "Karede 1 kişi görüldü, plan 0 bekliyor."}]
    belirsiz = _pilot_uretici._kare_nedenleri({**taban, "keyframe_kisi": {"durum": "belirsiz", "bulunan": 0,
                                                                            "belirsiz": 1, "beklenen": 0}})
    assert belirsiz == [{"tur": "belirsiz", "metin": "Kişi sayımı belirsiz (1 net olmayan figür)."}]
    vlm = _pilot_uretici._kare_nedenleri({**taban, "keyframe_kisi": {"durum": "vlm_yok"}})
    assert vlm[0]["tur"] == "vlm_yok"
    nesne = _pilot_uretici._kare_nedenleri({**taban, "keyframe_denetim": {"ahsap_iskele": {"gecti": False, "maddeler": [
        {"ad": "malzeme", "uygun": False}, {"ad": "boy", "uygun": True}]}}})
    assert nesne == [{"tur": "nesne", "metin": "ahsap_iskele: malzeme uymuyor."}]
    assert _pilot_uretici._kare_nedenleri(taban)[0]["tur"] == "kontrol"
    assert _pilot_uretici._kare_nedenleri({"keyframe_kisi": {"durum": "uyusmuyor"}}) == []


def test_keyframes_karar_verisi_planlar_ve_ozet(film):
    _plan_guncelle(film, keyframe_kisi={"durum": "uyusmuyor", "bulunan": 1, "belirsiz": 0, "beklenen": 0})
    v = _pilot_uretici.karar_verisi(film, "keyframes")
    assert v["planlar"] == [{"shot": "sc01_sh01", "kare": "03_previz/keyframes/sc01_sh01__s1.png",
                             "nedenler": [{"tur": "kisi", "metin": "Karede 1 kişi görüldü, plan 0 bekliyor."}]}]
    assert v["ozet"].startswith("1 planın karesi kontrol istiyor.")
    assert "kabul" in v["ozet"] and "--" not in v["ozet"]
    assert "--kapi" not in v["neden"] and "onay ver" not in v["neden"] and "kontrol gerekli" in v["neden"]
    secili = next(a for a in v["adaylar"] if a["secili"])
    assert secili["sorunlar"] == ["Karede 1 kişi görüldü, plan 0 bekliyor."]


def test_keyframes_karar_verisi_temiz_planda_bos(film):
    _plan_guncelle(film, keyframe_kontrol=None)
    v = _pilot_uretici.karar_verisi(film, "keyframes")
    assert v["planlar"] == [] and v["ozet"] == ""


def test_keyframe_kabul_secili_kare(film, fake):
    _plan_guncelle(film, keyframe_kisi={"durum": "uyusmuyor", "bulunan": 1, "belirsiz": 0, "beklenen": 0},
                   keyframe_denetim={"x": {"gecti": True, "maddeler": []}})
    ad, soz = _pilot_uretici.karar_uygula(
        film, "keyframes", {"shot": "sc01_sh01", "aday": "03_previz/keyframes/sc01_sh01__s1.png", "kabul": True}, fake)
    sh = _plan_oku(film)
    assert sh["keyframe"] == "03_previz/keyframes/sc01_sh01__s1.png" and sh["keyframe_kaynak"] == "yonetmen"
    assert not any(k in sh for k in ("keyframe_kontrol", "keyframe_denetim", "keyframe_kisi"))
    assert "yönetmen kabul etti" in soz and "Karede 1 kişi görüldü" in soz
    assert fake.komutlar == []          # kabul onay komutu calistirmaz, --kapi-atla yok


def test_keyframe_kabul_baska_aday_reddedilir(film, fake):
    with pytest.raises(ValueError, match="kabul yalnız seçili kare için"):
        _pilot_uretici.karar_uygula(
            film, "keyframes", {"aday": "03_previz/keyframes/sc01_sh01__s2.png", "kabul": True}, fake)
    assert _plan_oku(film)["keyframe_kontrol"] == "gerekli"


def test_keyframe_kabul_bool_olmali(film, fake):
    with pytest.raises(ValueError):
        _pilot_uretici.karar_uygula(
            film, "keyframes", {"aday": "03_previz/keyframes/sc01_sh01__s1.png", "kabul": "evet"}, fake)


def test_keyframe_secim_kisi_izini_de_siler(film, fake):
    _plan_guncelle(film, keyframe_kisi={"durum": "belirsiz", "bulunan": 0, "belirsiz": 1, "beklenen": 0})
    ad, soz = _pilot_uretici.karar_uygula(film, "keyframes", {"aday": "03_previz/keyframes/sc01_sh01__s2.png"}, fake)
    sh = _plan_oku(film)
    assert sh["keyframe"].endswith("__s2.png") and "keyframe_kisi" not in sh and "kabul" not in soz


def test_oto_karar_kabul_yazmaz(monkeypatch, film, fake):
    """Pilot hicbir dalda kareyi kabul etmez: goz denetimi kontrol gerekli planda karar ister, plani degistirmez."""
    _otomatik_kip(film)
    _plan_guncelle(film, keyframe_kisi={"durum": "uyusmuyor", "bulunan": 1, "belirsiz": 0, "beklenen": 0})
    sayac = []
    sahte = lambda *a, **k: sayac.append(a)  # noqa: E731
    monkeypatch.setattr(_pilot_uretici, "_keyframe_uygula", sahte)
    monkeypatch.setitem(_pilot_uretici._KARAR_UYGULA, "keyframes", sahte)
    with pytest.raises(_pilot_uretici.KareKarariGerekli):
        _pilot_uretici.oto_karar(film, "goz_denetimi", fake)
    assert sayac == []
    sh = _plan_oku(film)
    assert sh["keyframe_kontrol"] == "gerekli" and sh["keyframe_kisi"]["durum"] == "uyusmuyor"
    assert not any(k == "onay" for k, _ in fake.komutlar)

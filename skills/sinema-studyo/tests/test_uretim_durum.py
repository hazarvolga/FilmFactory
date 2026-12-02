"""_uretim_durum: salt okunur uretim durumu (spec 8), muzik modu ve kilit gecmisi. GPU, model, ag yok."""
import json
import subprocess
import sys

import pytest
from yardimci import SCRIPTS

import _uretim_durum  # noqa: E402


@pytest.fixture()
def film(tmp_path):
    subprocess.run([sys.executable, str(SCRIPTS / "film_baslat.py"), "durum-f", "--kok", str(tmp_path)],
                   check=True, capture_output=True)
    return tmp_path / "durum-f"


def _anlik(film):
    return {p: (p.stat().st_mtime_ns, p.stat().st_size) for p in film.rglob("*")}


def _storyboard_kaydi(film, kaynak):
    import _kapi
    tahta = film / "03_previz" / "storyboard_p1.png"
    tahta.write_bytes(b"tahta-1")
    yol = film / "onaylar.json"
    veri = json.loads(yol.read_text(encoding="utf-8"))
    veri["onaylar"]["storyboard"] = {"ozet": _kapi.dosya_ozeti([tahta]), "sayfa": 1, "not": "tamam",
                                     "kaynak": kaynak, "zaman": "2026-12-01T10:00:00"}
    yol.write_text(json.dumps(veri), encoding="utf-8")
    return tahta


def test_yeni_film_varsayilanlari(film):
    d = _uretim_durum.hesapla(film)
    assert d["muzik_modu"] == "music_first"
    assert d["muzik_modu_kayitli"] is False
    assert d["kilit_1"]["durum"] == "yok"
    assert d["kilit_2"]["durum"] == "yok"
    assert d["hatalar"] == []
    beklenen = {"muzik_modu", "muzik_modu_kayitli", "kilit_1", "kilit_2", "look_dna", "niyet_bayat", "tahta_sayisi",
                "animatik_sayisi", "maketli_cue_sayisi", "take_sayisi", "klip_sayisi", "kesim", "tema_bayat", "miks",
                "lisans", "hatalar"}
    assert beklenen <= set(d)
    assert d["miks"] == "yok" and d["lisans"] == "yok"


def test_hesapla_dosya_yazmaz(film):
    _storyboard_kaydi(film, "yonetmen")
    once = _anlik(film)
    _uretim_durum.hesapla(film)
    assert _anlik(film) == once


def test_kilit_1_otomatik_kaynak(film):
    _storyboard_kaydi(film, "otomatik")
    d = _uretim_durum.hesapla(film)
    assert d["kilit_1"]["durum"] == "otomatik"
    assert d["kilit_1"]["not"] == "tamam"


def test_kilit_1_tahta_degisince_bayat(film):
    tahta = _storyboard_kaydi(film, "otomatik")
    tahta.write_bytes(b"tahta-2-degisti")
    assert _uretim_durum.hesapla(film)["kilit_1"]["durum"] == "bayat"


def test_kilit_1_kaldirildi(film):
    _uretim_durum.kilit_gecmisi_yaz(film, "kilit_1", True)
    d = _uretim_durum.hesapla(film)
    assert d["kilit_1"]["durum"] == "kaldirildi"
    assert d["kilit_1"]["zaman"]
    _uretim_durum.kilit_gecmisi_yaz(film, "kilit_1", False)
    assert _uretim_durum.hesapla(film)["kilit_1"]["durum"] == "yok"


def test_kilit_gecmisi_gecersiz_anahtar(film):
    with pytest.raises(ValueError):
        _uretim_durum.kilit_gecmisi_yaz(film, "kilit_3", True)


def test_bozuk_look_dna_alani_none(film):
    yol = film / "01_bible" / "look_dna.json"
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text("{bozuk", encoding="utf-8")
    d = _uretim_durum.hesapla(film)
    assert d["look_dna"] is None
    assert len(d["hatalar"]) == 1
    assert d["kilit_1"]["durum"] == "yok"


def test_muzik_modu_yaz_ve_oku(film):
    with pytest.raises(ValueError):
        _uretim_durum.muzik_modu_yaz(film, "x")
    kayit = _uretim_durum.muzik_modu_yaz(film, "picture_first")
    assert kayit["mod"] == "picture_first" and kayit["kaynak"] == "yonetmen"
    assert _uretim_durum.muzik_modu_oku(film) == ("picture_first", True)
    d = _uretim_durum.hesapla(film)
    assert d["muzik_modu"] == "picture_first" and d["muzik_modu_kayitli"] is True


def test_sayimlar(film):
    (film / "03_previz" / "storyboard_p1.png").write_bytes(b"a")
    (film / "03_previz" / "storyboard_p2.png").write_bytes(b"b")
    (film / "05_kurgu").mkdir(exist_ok=True)
    (film / "05_kurgu" / "x_animatic_v1.mp4").write_bytes(b"m")
    (film / "05_kurgu" / "edit.json").write_text(json.dumps({"klipler": [{"take": "t1.mp4"}, {"take": "t2.mp4"}]}),
                                                 encoding="utf-8")
    d = _uretim_durum.hesapla(film)
    assert d["tahta_sayisi"] == 2
    assert d["animatik_sayisi"] == 1
    assert d["klip_sayisi"] == 2


# ---------------------------------------------------------------- I1/M3: bicimi bozuk ama gecerli JSON ucu dusurmez
def _yaz(film, rel, veri):
    yol = film / rel
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(json.dumps(veri), encoding="utf-8")


def _hata_var(d, parca):
    return any(parca in h for h in d["hatalar"])


def test_onaylar_liste_ise_yalniz_ilgili_alanlar_none(film):
    _yaz(film, "onaylar.json", [])
    d = _uretim_durum.hesapla(film)
    assert d["kilit_1"] is None and d["kilit_2"] is None
    assert _hata_var(d, "onaylar.json okunamadı")
    assert d["look_dna"] is not None and isinstance(d["tahta_sayisi"], int) and d["lisans"] == "yok"


def test_cue_sheet_liste_ise_yalniz_cue_alani_none(film):
    _yaz(film, "06_ses/cue_sheet.json", [1])
    d = _uretim_durum.hesapla(film)
    assert d["maketli_cue_sayisi"] is None
    assert _hata_var(d, "cue_sheet.json okunamadı")
    assert d["kilit_1"]["durum"] == "yok" and d["kilit_2"]["durum"] == "yok"


def test_edit_json_liste_ise_kilitler_saglam(film):
    _yaz(film, "05_kurgu/edit.json", [])
    d = _uretim_durum.hesapla(film)
    assert d["klip_sayisi"] is None
    assert _hata_var(d, "edit.json okunamadı")
    assert d["kilit_1"]["durum"] == "yok" and d["kilit_2"]["durum"] == "yok"


def test_edit_json_klipler_metin_ise_klip_sayisi_none(film):
    _yaz(film, "05_kurgu/edit.json", {"klipler": "ab"})
    d = _uretim_durum.hesapla(film)
    assert d["klip_sayisi"] is None
    assert _hata_var(d, "edit.json okunamadı")


def test_edit_json_take_sayi_ise_yalniz_kilit_2_none(film):
    _storyboard_kaydi(film, "yonetmen")
    _yaz(film, "05_kurgu/edit.json", {"klipler": [{"take": 5}]})
    yol = film / "onaylar.json"
    veri = json.loads(yol.read_text(encoding="utf-8"))
    veri["onaylar"]["picture_lock"] = {"ozet": {}, "klip": 1, "not": "k", "kaynak": "yonetmen", "zaman": "t"}
    yol.write_text(json.dumps(veri), encoding="utf-8")
    d = _uretim_durum.hesapla(film)
    assert d["kilit_2"] is None
    assert d["kilit_1"]["durum"] == "ok"
    assert _hata_var(d, "KİLİT 2")


# ---------------------------------------------------------------- M6: kilit kaynagi
def test_kilit_1_kaynak_alani(film):
    tahta = _storyboard_kaydi(film, "otomatik")
    assert _uretim_durum.hesapla(film)["kilit_1"]["kaynak"] == "otomatik"
    tahta.write_bytes(b"degisti")
    d = _uretim_durum.hesapla(film)
    assert d["kilit_1"]["durum"] == "bayat" and d["kilit_1"]["kaynak"] == "otomatik"
    assert _uretim_durum.hesapla(film)["kilit_2"]["kaynak"] is None


# ---------------------------------------------------------------- M8: Turkce hata
def test_muzik_modu_turkce_hata(film):
    with pytest.raises(ValueError, match="Geçersiz müzik modu"):
        _uretim_durum.muzik_modu_yaz(film, "x")


# ---------------------------------------------------------------- M2: bozuk gecmis dosyasi tiklamayi engellemez
def test_kilit_gecmisi_bozuk_dosyada_yeniden_yazilir(film):
    (film / "00_brief" / "kilit_gecmisi.json").write_text("{bozuk", encoding="utf-8")
    _uretim_durum.kilit_gecmisi_yaz(film, "kilit_2", True)
    assert _uretim_durum.hesapla(film)["kilit_2"]["durum"] == "kaldirildi"


def test_kilit_gecmisi_yokken_yeniden_verme_dosya_acmaz(film):
    _uretim_durum.kilit_gecmisi_yaz(film, "kilit_1", False)
    assert not (film / "00_brief" / "kilit_gecmisi.json").exists()


# ---------------------------------------------------------------- M9: imza yolu da salt okunur
def test_hesapla_kurgu_ve_miks_varken_dosya_yazmaz(film):
    from yardimci import imzali_kaba_kurgu

    import onay
    _yaz(film, "05_kurgu/edit.json", {"fps": 24, "klipler": [{"take": "04_cekim/takes/t1.mp4"}],
                                      "ses": [{"dosya": "06_ses/muzik/MX_tam.wav"}]})
    imzali_kaba_kurgu(film, "f_rough_v1.mp4")
    assert onay.ver_picture_lock(film, "kilit") == ""
    once = _anlik(film)
    d = _uretim_durum.hesapla(film)
    assert _anlik(film) == once
    assert d["kilit_2"]["durum"] == "ok" and d["miks"] == "tamam" and d["hatalar"] == []


# ---------------------------------------------------------------- tur 2: bozuk gecmis yedeklenir, geri yukleme
def test_bozuk_gecmis_yedeklenir(film):
    yol = film / "00_brief" / "kilit_gecmisi.json"
    yol.write_text("{bozuk", encoding="utf-8")
    _uretim_durum.kilit_gecmisi_yaz(film, "kilit_2", True)
    yedekler = list(yol.parent.glob("kilit_gecmisi.json.*.bak"))
    assert len(yedekler) == 1 and yedekler[0].read_text(encoding="utf-8") == "{bozuk"
    assert "kilit_2" in json.loads(yol.read_text(encoding="utf-8"))


def test_gecmis_onceki_degere_geri_yuklenir(film):
    yol = film / "00_brief" / "kilit_gecmisi.json"
    yol.write_text(json.dumps({"kilit_1": {"kaldirildi": "eski"}, "kilit_2": {"kaldirildi": "k2"}}), encoding="utf-8")
    onceki = _uretim_durum.kilit_gecmisi_yaz(film, "kilit_1", True)
    assert onceki == {"kaldirildi": "eski"}
    _uretim_durum.kilit_gecmisi_geri_yukle(film, "kilit_1", onceki)
    assert json.loads(yol.read_text(encoding="utf-8")) == {"kilit_1": {"kaldirildi": "eski"}, "kilit_2": {"kaldirildi": "k2"}}
    _uretim_durum.kilit_gecmisi_geri_yukle(film, "kilit_1", None)
    assert json.loads(yol.read_text(encoding="utf-8")) == {"kilit_2": {"kaldirildi": "k2"}}


def test_hata_nedeni_ham_ingilizce_metin_icermez(film):
    (film / "onaylar.json").write_text("[]", encoding="utf-8")
    d = _uretim_durum.hesapla(film)
    assert d["hatalar"] and all("(" not in h and "Error" not in h for h in d["hatalar"])


# ---------------------------------------------------------------- tur 3: yaris ve paylasilan okuyucu
def test_geri_yukleme_yalniz_kendi_yazdigimiz_deger_duruyorsa(film):
    yol = film / "00_brief" / "kilit_gecmisi.json"
    yol.write_text(json.dumps({"kilit_1": {"kaldirildi": "eski"}}), encoding="utf-8")
    onceki, yazilan = _uretim_durum.kilit_kaldir(film, "kilit_1")
    assert onceki == {"kaldirildi": "eski"} and yazilan["kaldirildi"]
    _uretim_durum.kilit_gecmisi_yaz(film, "kilit_1", False)          # araya giren POST storyboard anahtari sildi
    _uretim_durum.kilit_gecmisi_geri_yukle(film, "kilit_1", onceki, yazilan)
    assert "kilit_1" not in json.loads(yol.read_text(encoding="utf-8"))
    onceki, yazilan = _uretim_durum.kilit_kaldir(film, "kilit_1")
    _uretim_durum.kilit_gecmisi_geri_yukle(film, "kilit_1", onceki, yazilan)
    assert "kilit_1" not in json.loads(yol.read_text(encoding="utf-8"))


def test_bicimi_bozuk_gecmis_studio_da_kaldirilmis_sayilir(film):
    (film / "00_brief" / "kilit_gecmisi.json").write_text(json.dumps({"kilit_1": "evet"}), encoding="utf-8")
    d = _uretim_durum.hesapla(film)
    assert d["kilit_1"]["durum"] == "kaldirildi" and d["kilit_2"]["durum"] == "yok"
    assert any("Kilit geçmişi" in h and "okunamadı" in h for h in d["hatalar"])


def test_bozuk_gecmis_dosyasi_studio_da_kaldirilmis_sayilir(film):
    (film / "00_brief" / "kilit_gecmisi.json").write_text("{bozuk", encoding="utf-8")
    d = _uretim_durum.hesapla(film)
    assert d["kilit_1"]["durum"] == "kaldirildi" and d["kilit_2"]["durum"] == "kaldirildi"
    assert any("Kilit geçmişi" in h for h in d["hatalar"])


def test_okuyucu_pilotla_ayni(film):
    import oto
    yol = film / "00_brief" / "kilit_gecmisi.json"
    for metin in ("{bozuk", "[]", json.dumps({"kilit_1": "x"}), json.dumps({"kilit_1": {}}),
                  json.dumps({"kilit_1": {"kaldirildi": "t"}}), json.dumps({})):
        yol.write_text(metin, encoding="utf-8")
        assert _uretim_durum.kilit_gecmisi_durumu(film, "kilit_1")[0] == oto._kilit1_durumu(film), metin


def test_kesim_ozeti_dissolve_bindirmesini_duser_ve_bozuk_edit_tek_hata_verir(film):
    (film / "05_kurgu").mkdir(exist_ok=True)
    (film / "05_kurgu" / "edit.json").write_text(json.dumps({
        "fps": 24,
        "klipler": [
            {"giris": 0, "cikis": 48},
            {"giris": 0, "cikis": 48, "gecis": "dissolve", "gecis_sn": 0.5},
        ],
    }), encoding="utf-8")
    d = _uretim_durum.hesapla(film)
    assert d["kesim"]["sure_sn"] == 3.5

    (film / "05_kurgu" / "edit.json").write_text("{bozuk", encoding="utf-8")
    d2 = _uretim_durum.hesapla(film)
    assert d2["kesim"] is None
    assert d2["hatalar"].count("Kurgu: 05_kurgu/edit.json okunamadı") == 1

"""P1 otomatik bellek devri: bosalt -> bekle -> is -> geri yukle (finally) -> kayit."""
import json
import sys

import pytest

import _bellek_devri as bd


def _model(mid, yuklu=True, yetenek=("chat",)):
    return {"id": mid, "state": "loaded" if yuklu else "unloaded", "loaded": yuklu, "capabilities": list(yetenek)}


class Sahte:
    def __init__(self, modeller, rss=(10.0, 2.0)):
        self.modeller = modeller
        self.rss = list(rss)
        self.olaylar = []

    def listele(self):
        return self.modeller

    def bosalt(self, mid):
        self.olaylar.append(("bosalt", mid))
        return True

    def isit(self, mid):
        self.olaylar.append(("isit", mid))
        return True

    def rss_gb(self):
        return self.rss.pop(0) if len(self.rss) > 1 else self.rss[0]

    def kw(self, **ek):
        return {"listele_fn": self.listele, "bosalt_fn": self.bosalt, "isit_fn": self.isit,
                "rss_fn": self.rss_gb, "bekle_fn": lambda s: None, **ek}


def test_sira_bosalt_is_geri_yukle_ve_kayit(tmp_path):
    s = Sahte([_model("qwen"), _model("flux", yetenek=("image",)), _model("bosta", yuklu=False)])
    sonuc = bd.devir(lambda: s.olaylar.append(("is", None)) or "tamam", film=tmp_path, esik_gb=4.0, **s.kw())
    assert sonuc == "tamam"
    assert s.olaylar == [("bosalt", "qwen"), ("bosalt", "flux"), ("is", None), ("isit", "qwen")]
    kayit = json.loads((tmp_path / "00_proje" / "bellek_devri.json").read_text(encoding="utf-8"))
    son = kayit["devirler"][-1]
    assert son["bosaltilan"] == ["qwen", "flux"]
    assert son["geri_yuklenen"] == ["qwen"]
    assert son["ilk_istekte_yuklenecek"] == ["flux"]
    assert son["is_sonucu"] == "tamam"


def test_is_hata_verse_de_geri_yukler(tmp_path):
    s = Sahte([_model("qwen")])

    def patla():
        raise RuntimeError("sd-cli coktu")

    with pytest.raises(RuntimeError):
        bd.devir(patla, film=tmp_path, **s.kw())
    assert ("isit", "qwen") in s.olaylar
    son = json.loads((tmp_path / "00_proje" / "bellek_devri.json").read_text(encoding="utf-8"))["devirler"][-1]
    assert son["is_sonucu"] == "hata"
    assert "sd-cli coktu" in son["hata"]


def test_sys_exit_de_geri_yukler(tmp_path):
    s = Sahte([_model("qwen")])
    with pytest.raises(SystemExit):
        bd.devir(lambda: (_ for _ in ()).throw(SystemExit(5)), film=tmp_path, **s.kw())
    assert ("isit", "qwen") in s.olaylar


def test_bellek_dusmezse_is_baslamaz_ama_modeller_geri_yuklenir(tmp_path):
    s = Sahte([_model("qwen")], rss=(30.0,))
    calisti = []
    with pytest.raises(bd.BellekDevriHatasi):
        bd.devir(lambda: calisti.append(1), film=tmp_path, esik_gb=4.0, max_bekle_s=2, aralik_s=1, **s.kw())
    assert calisti == []
    assert ("isit", "qwen") in s.olaylar


def test_geri_yukleme_hatasi_isin_sonucunu_bozmaz(tmp_path):
    s = Sahte([_model("qwen")])
    s.isit = lambda mid: (_ for _ in ()).throw(OSError("baglanti"))
    sonuc = bd.devir(lambda: 1, film=tmp_path, **s.kw(isit_fn=s.isit))
    assert sonuc == 1
    son = json.loads((tmp_path / "00_proje" / "bellek_devri.json").read_text(encoding="utf-8"))["devirler"][-1]
    assert son["geri_yuklenemeyen"] == ["qwen"]


def test_yuklu_model_yoksa_dogrudan_calisir(tmp_path):
    s = Sahte([_model("bosta", yuklu=False)], rss=(1.0,))
    assert bd.devir(lambda: "ok", film=tmp_path, **s.kw()) == "ok"
    assert s.olaylar == []


# ---------------------------------------------------------------- cekim ve kuyruk baglantisi
def test_cekim_devir_kapaliyken_isi_dogrudan_calistirir(tmp_path, monkeypatch):
    import cekim_kuyrugu
    monkeypatch.setattr(bd, "devir", lambda *a, **k: pytest.fail("devir cagrilmamali"))
    assert cekim_kuyrugu.devirle_calistir(lambda: "ok", tmp_path, False, 4.0) == "ok"


def test_cekim_devir_acikken_isi_devir_icinde_calistirir(tmp_path, monkeypatch):
    import cekim_kuyrugu
    cagri = {}

    def sahte(is_fn, **kw):
        cagri.update(kw)
        return is_fn()

    monkeypatch.setattr(bd, "devir", sahte)
    assert cekim_kuyrugu.devirle_calistir(lambda: "ok", tmp_path, True, 6.0) == "ok"
    assert cagri == {"film": tmp_path, "esik_gb": 6.0, "cikis_sonuclari": {2: "durduruldu", 5: "tamam_red"}}


def test_cekim_devir_bellek_dusmezse_cikis_3(tmp_path, monkeypatch):
    import cekim_kuyrugu

    def sahte(is_fn, **kw):
        raise bd.BellekDevriHatasi("inmedi")

    monkeypatch.setattr(bd, "devir", sahte)
    with pytest.raises(SystemExit) as e:
        cekim_kuyrugu.devirle_calistir(lambda: "ok", tmp_path, True, 4.0)
    assert e.value.code == 3


def test_kuyruk_ekle_bellek_devri_cekim_komutuna_bayrak_ekler(tmp_path, monkeypatch, capsys):
    import kuyruk
    monkeypatch.setattr(kuyruk, "Q", tmp_path / "kuyruk.json")
    kuyruk.main_args(["ekle", "--tahmin", "30", "--bellek-devri", "--", "cekim", "Filmler/kisa", "--katman", "kilit"])
    isler = json.loads((tmp_path / "kuyruk.json").read_text(encoding="utf-8"))["isler"]
    assert isler[-1]["komut"] == ["cekim", "Filmler/kisa", "--katman", "kilit", "--bellek-devri"]


def test_kuyruk_ekle_bellek_devri_cekim_disinda_reddedilir(tmp_path, monkeypatch):
    import kuyruk
    monkeypatch.setattr(kuyruk, "Q", tmp_path / "kuyruk.json")
    with pytest.raises(SystemExit):
        kuyruk.main_args(["ekle", "--bellek-devri", "--", "kurgu", "Filmler/kisa"])
    assert not (tmp_path / "kuyruk.json").exists()


# ---------------------------------------------------------------- E1: cikis kodu etiketleri
def _son_kayit(film):
    return json.loads((film / "00_proje" / "bellek_devri.json").read_text(encoding="utf-8"))["devirler"][-1]


def _cik(kod):
    def is_fn():
        raise SystemExit(kod)
    return is_fn


def test_sys_exit_5_tamam_red_olarak_kaydedilir(tmp_path):
    s = Sahte([_model("qwen")])
    with pytest.raises(SystemExit):
        bd.devir(_cik(5), film=tmp_path, cikis_sonuclari={2: "durduruldu", 5: "tamam_red"}, **s.kw())
    son = _son_kayit(tmp_path)
    assert son["is_sonucu"] == "tamam_red"
    assert son["cikis_kodu"] == 5
    assert "hata" not in son
    assert son["geri_yuklenen"] == ["qwen"]


def test_sys_exit_0_tamam(tmp_path):
    s = Sahte([_model("qwen")])
    with pytest.raises(SystemExit):
        bd.devir(_cik(0), film=tmp_path, cikis_sonuclari={5: "tamam_red"}, **s.kw())
    son = _son_kayit(tmp_path)
    assert son["is_sonucu"] == "tamam"
    assert "hata" not in son


def test_bilinmeyen_cikis_kodu_hata(tmp_path):
    s = Sahte([_model("qwen")])
    with pytest.raises(SystemExit):
        bd.devir(_cik(1), film=tmp_path, cikis_sonuclari={5: "tamam_red"}, **s.kw())
    son = _son_kayit(tmp_path)
    assert son["is_sonucu"] == "hata"
    assert son["cikis_kodu"] == 1
    assert "hata" in son


class _SahteKapi:
    """Cekim kapilarini notr gecirir; yalniz bellek devri baglantisi denenir."""
    MLX_RSS_GB_MAX = 4.0
    NIYET_SURUM = 1

    def storyboard_sorunu_kipe_gore(self, film):
        return None, None

    def keyframe_sorunu_kademeli(self, film, secili):
        return None, None

    def __getattr__(self, ad):
        return lambda *a, **k: None


def _cekim_filmi(tmp_path, monkeypatch):
    import cekim_kuyrugu as ck
    film = tmp_path / "kisa"
    (film / "03_previz").mkdir(parents=True)
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"aspect": "16:9", "shots": [
        {"id": "s01", "engine": "h3", "action": "A lamp on a table.", "duration_s": 2.0, "seeds": [7]}]}),
        encoding="utf-8")
    (film / "continuity.json").write_text("{}", encoding="utf-8")
    takes = film / "04_cekim" / "takes"
    takes.mkdir(parents=True)
    (takes / "s01__test.mp4").write_bytes(b"\x00")
    sahte_bin = tmp_path / "bin"
    sahte_bin.write_bytes(b"")
    monkeypatch.setattr(ck, "_kapi", _SahteKapi())
    monkeypatch.setattr(ck, "take_adi", lambda *a, **k: "s01__test")
    monkeypatch.setattr(ck, "SD_CLI", sahte_bin)
    monkeypatch.setattr(ck, "MODEL", sahte_bin)
    monkeypatch.setattr(ck, "gpu_mesgul", lambda: False)
    monkeypatch.setattr(ck, "bolge_kapisi", lambda sl: None)
    monkeypatch.setattr(ck, "diyalog_kapisi", lambda *a, **k: None)
    monkeypatch.setattr(
        ck,
        "_video_medya_dogrula",
        lambda d, **kw: {
            "gecerli": ck.Path(d).is_file() and ck.Path(d).stat().st_size > 0,
            "hata": None,
            "sure": 1.0,
            "kare_sayisi": 24,
            "video_akisi": {"codec_type": "video"},
            "ses_akisi": None,
            "stderr": "",
        },
    )
    monkeypatch.setattr(ck._ortak, "film_yolu", lambda x: film)
    return ck, film


def test_cekim_tum_takeler_varken_devir_cagrilmaz(tmp_path, monkeypatch, capsys):
    ck, film = _cekim_filmi(tmp_path, monkeypatch)
    sayac = []
    monkeypatch.setattr(bd, "devir", lambda is_fn, **kw: sayac.append(1) or is_fn())
    monkeypatch.setattr(sys, "argv", ["cekim_kuyrugu.py", str(film), "--bellek-devri"])
    ck.main()
    assert sayac == []
    assert "Bellek devri atlandi: cekilecek take yok." in capsys.readouterr().out


def test_cekim_dur_varken_devir_cagrilmaz(tmp_path, monkeypatch, capsys):
    ck, film = _cekim_filmi(tmp_path, monkeypatch)
    (film / "04_cekim" / "takes" / "s01__test.mp4").unlink()
    (film / "04_cekim" / "DUR").write_text("", encoding="utf-8")
    sayac = []
    monkeypatch.setattr(bd, "devir", lambda is_fn, **kw: sayac.append(1) or is_fn())
    monkeypatch.setattr(sys, "argv", ["cekim_kuyrugu.py", str(film), "--bellek-devri"])
    with pytest.raises(SystemExit) as e:
        ck.main()
    assert e.value.code == 2
    assert sayac == []
    assert "Bellek devri atlandi: DUR var." in capsys.readouterr().out


def test_cekim_devir_cikis_sonuclarini_verir(tmp_path, monkeypatch):
    import cekim_kuyrugu
    cagri = {}

    def sahte(is_fn, **kw):
        cagri.update(kw)
        return is_fn()

    monkeypatch.setattr(bd, "devir", sahte)
    cekim_kuyrugu.devirle_calistir(lambda: "ok", tmp_path, True, 6.0)
    assert cagri["cikis_sonuclari"] == {2: "durduruldu", 5: "tamam_red"}

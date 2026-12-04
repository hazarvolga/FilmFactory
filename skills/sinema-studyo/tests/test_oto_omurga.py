"""Omurga A3: pilot omurgaya uyar. 'kaldi' olan adimda ya da verilmemis kararda durur, nedenini ve donulecek
adimi soyler; omurga bitmemisken 'teslime hazir' demez. Engelleme yalniz omurga kapili (yeni) filmde; eski filmde uyari.
"""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _adim_durumu  # noqa: E402
import oto  # noqa: E402

IDS = [a["id"] for a in _adim_durumu.tanim()["adimlar"]]


def _omurga(**durumlar):
    """Varsayilan hepsi gecti/onayli; verilenler (id=durum ya da id=(durum, neden, hedef)) ezilir."""
    adimlar = []
    for a in _adim_durumu.tanim()["adimlar"]:
        d = durumlar.get(a["id"], "onayli" if a.get("tur") == "karar" else "gecti")
        durum, neden, hedef = d if isinstance(d, tuple) else (d, "", None)
        adimlar.append({"id": a["id"], "ad": a["ad"], "tur": a.get("tur", "adim"), "durum": durum, "neden": neden,
                        "oneri": {"eylem": "Düzelt", "hedef_adim": hedef} if hedef else None})
    bitti = all(a["durum"] in ("gecti", "onayli", "uygulanmaz") for a in adimlar)
    return {"adimlar": adimlar, "bitti": bitti, "ozet": "omurga ozeti", "siradaki": None, "kosu": {}}


@pytest.fixture()
def film(tmp_path):
    f = tmp_path / "film"
    for d in ("00_brief", "02_senaryo", "03_previz", "05_kurgu", "08_teslim"):
        (f / d).mkdir(parents=True)
    (f / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": [{"id": "sh01", "engine": "kod"}]}), encoding="utf-8")
    (f / "continuity.json").write_text("{}", encoding="utf-8")
    return f


def _engelle(film):
    (film / "onaylar.json").write_text(json.dumps({"onaylar": {}, "omurga_kapi": "engelle"}), encoding="utf-8")


def _runner(cagrilar):
    def r(komut, args):
        cagrilar.append((komut, list(args)))
        return 0, "", ""
    return r


def test_kapi_kipi_yeni_filmde_engelle_eskide_uyar(film):
    assert _adim_durumu.kapi_kipi(film) == "uyar"
    _engelle(film)
    assert _adim_durumu.kapi_kipi(film) == "engelle"


def test_durak2_onceki_kaldi_adimda_hic_baslamaz(film, monkeypatch):
    _engelle(film)
    monkeypatch.setattr(_adim_durumu, "hesapla", lambda f: _omurga(goz_denetimi=("kaldi", "göz denetimi kaydı yok", "goz_denetimi")))
    cagrilar = []
    rc, rapor = oto.baslat(film, durak=2, calistir=_runner(cagrilar))
    assert rc == 2 and cagrilar == []
    assert rapor["durum"] == "duraklatildi"
    assert "Göz denetimi" in rapor["ozet"] and "göz denetimi kaydı yok" in rapor["ozet"]
    assert rapor["omurga_durak"]["adim"] == "goz_denetimi"


def test_durak2_k1_verilmeden_baslamaz(film, monkeypatch):
    _engelle(film)
    monkeypatch.setattr(_adim_durumu, "hesapla", lambda f: _omurga(k1="onay_bekliyor"))
    cagrilar = []
    rc, rapor = oto.baslat(film, durak=2, calistir=_runner(cagrilar))
    assert rc == 2 and cagrilar == []
    assert "K1" in rapor["ozet"]


def test_durak3_k2_verilmeden_baslamaz(film, monkeypatch):
    _engelle(film)
    monkeypatch.setattr(_adim_durumu, "hesapla", lambda f: _omurga(k2="onay_bekliyor"))
    rc, rapor = oto.baslat(film, durak=3, calistir=_runner([]))
    assert rc == 2 and "K2" in rapor["ozet"]


def _durak3_sahte(monkeypatch, film):
    hedef = film / "08_teslim" / "masters" / "m.mp4"
    monkeypatch.setattr(oto, "_durak3_plan", lambda f, b: ([("master", "teslim", [str(f)])], film / "x.mp4", hedef))


def test_durak3_sonunda_master_kaldiysa_tamam_demez(film, monkeypatch):
    """K44: siyah master teslim edildi ve pilot 'tamam' dedi. Artik durur ve cekime donmeyi onerir."""
    _engelle(film)
    _durak3_sahte(monkeypatch, film)
    sira = iter([_omurga(), _omurga(master_olcum=("kaldi", "görüntü siyah", "cekim"))])
    monkeypatch.setattr(_adim_durumu, "hesapla", lambda f: next(sira))
    cagrilar = []
    rc, rapor = oto.baslat(film, durak=3, calistir=_runner(cagrilar))
    assert cagrilar, "giris temizdi: master uretildi"
    assert rc == 2 and rapor["durum"] == "duraklatildi"
    assert "siyah" in rapor["ozet"] and "Çekim" in rapor["ozet"]
    assert json.loads((film / "oto.json").read_text())["durum"] == "duraklatildi"


def test_eski_filmde_engellemez_uyari_ekler(film, monkeypatch):
    _durak3_sahte(monkeypatch, film)
    monkeypatch.setattr(_adim_durumu, "hesapla", lambda f: _omurga(k2="onay_bekliyor",
                                                                   master_olcum=("kaldi", "görüntü siyah", "cekim")))
    cagrilar = []
    rc, rapor = oto.baslat(film, durak=3, calistir=_runner(cagrilar))
    assert rc == 0 and cagrilar
    assert any("siyah" in u for u in rapor["uyarilar"])
    assert any("K2" in u for u in rapor["uyarilar"])


def test_omurga_bitmemisken_teslime_hazir_denmez(film, monkeypatch):
    monkeypatch.setattr(_adim_durumu, "hesapla", lambda f: _omurga(take_qc=("kaldi", "take siyah", "cekim")))
    rapor = oto.omurga_ekle(film, {"ozet": "Tum asamalar tamamlandi. Film teslime hazir.", "durum": "tamam"})
    assert "hazir" not in rapor["ozet"].lower()
    assert rapor["durum"] != "tamam"
    assert rapor["omurga"]["kaldi"][0]["id"] == "take_qc"


def test_omurga_bittiyse_ozet_degismez(film, monkeypatch):
    monkeypatch.setattr(_adim_durumu, "hesapla", lambda f: _omurga())
    rapor = oto.omurga_ekle(film, {"ozet": "Tum asamalar tamamlandi. Film teslime hazir.", "durum": "tamam"})
    assert rapor["ozet"].startswith("Tum asamalar") and rapor["durum"] == "tamam"


def test_omurga_hesabi_cokerse_durum_raporu_bozulmaz(film, monkeypatch):
    monkeypatch.setattr(_adim_durumu, "hesapla", lambda f: 1 / 0)
    rapor = oto.omurga_ekle(film, {"ozet": "x", "durum": "hazir"})
    assert rapor["ozet"] == "x" and "division" in rapor["omurga"]["hata"]


def test_yeni_film_omurga_kapili_acilir(tmp_path):
    import subprocess
    kok = tmp_path / "Filmler"
    kok.mkdir()
    betik = Path(oto.__file__).resolve().parent / "film_baslat.py"
    subprocess.run([sys.executable, str(betik), "yeni", "--kok", str(kok)], check=True, capture_output=True)
    assert _adim_durumu.kapi_kipi(kok / "yeni") == "engelle"


def test_yonetmen_onayi_yazilinca_omurga_kapisi_silinmez(film):
    import _kapi
    import onay
    _engelle(film)
    onay._kaydet(film, "storyboard", None, {"not": "tamam", "kaynak": "yonetmen"})
    assert _adim_durumu.kapi_kipi(film) == "engelle"
    assert _kapi.onay_oku(film)["onaylar"]["storyboard"]["not"] == "tamam"


def test_surekliligi_olmayan_filmde_omurga_pilotu_dusurmez(film):
    """continuity.json yoksa _ortak.json_oku sys.exit yapiyordu; omurga hesabi pilotu oldurmemeli."""
    (film / "continuity.json").unlink()
    sonuc = _adim_durumu.hesapla(film)
    assert sonuc["adimlar"] and "sureklilik" not in " ".join(sonuc["hatalar"]).lower()


def test_durak2_once_omurga_sonra_h3_lisansi_sorulur(film, monkeypatch):
    """Karar A ve K1 verilmemisken yonetmenden once H3 lisansi istenmez; once omurganin eksigi soylenir."""
    _engelle(film)
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": [{"id": "sh01", "engine": "h3"}]}), encoding="utf-8")
    monkeypatch.setattr(_adim_durumu, "hesapla", lambda f: _omurga(karar_a="onay_bekliyor", k1="bekliyor"))
    cagrilar = []
    rc, rapor = oto.baslat(film, durak=2, calistir=_runner(cagrilar))
    assert rc == 2 and cagrilar == []
    assert rapor["durum"] == "duraklatildi"
    assert "Karar A" in rapor["ozet"] and "lisans" not in rapor["ozet"].lower()


def test_durak2_omurga_tamamsa_h3_lisansi_yine_sorulur(film, monkeypatch):
    _engelle(film)
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": [{"id": "sh01", "engine": "h3"}]}), encoding="utf-8")
    monkeypatch.setattr(_adim_durumu, "hesapla", lambda f: _omurga())
    cagrilar = []
    rc, rapor = oto.baslat(film, durak=2, calistir=_runner(cagrilar))
    assert rc == 2 and cagrilar == [] and rapor["durum"] == "hata"
    assert "h3_lisans_kabul" in rapor["ozet"]

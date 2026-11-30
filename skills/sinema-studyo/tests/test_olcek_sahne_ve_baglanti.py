"""Pilot yeni filmde (tek sekans, 7 sn) iki yerde duruyordu: (1) sahne listesi Brief'in Sure hedefini ve Tahmini plan sayisini
gormuyordu (6 sahne uretti), (2) sablon yer tutucu plan 'plansiz sahne' hatasini tetikliyordu (baglanti, plan_taslagi'ndan once)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _senaryo  # noqa: E402
import oto  # noqa: E402


def test_sahne_tavani_plan_sayisi_oncelikli():
    assert _senaryo.sahne_tavani({"plan_sayisi": 1, "sure_sn": 7}) == 1
    assert _senaryo.sahne_tavani({"plan_sayisi": 17, "sure_sn": 60}) == 17


def test_sahne_tavani_sureden_turer_ve_olcek_yoksa_eski_tavan():
    assert _senaryo.sahne_tavani({"sure_sn": 7}) == 3          # 7 // 2
    assert _senaryo.sahne_tavani({"sure_sn": 1}) == 1          # en az 1
    assert _senaryo.sahne_tavani(None) == _senaryo.MAX_SAHNE
    assert _senaryo.sahne_tavani({}) == _senaryo.MAX_SAHNE


def _model_sahne(sahne_sayisi):
    def gonder(_mesajlar):
        return json.dumps({"sahneler": [{"baslik": f"Sahne {i}", "ozet": "x"} for i in range(1, sahne_sayisi + 1)]})
    return gonder


def test_sahne_listesi_olcekle_sinirlanir_ve_mesaja_olcek_girer(monkeypatch):
    gorulen = {}

    def sahte_model(mesajlar, sema, ad, gonder, belirteç):
        gorulen["kullanici"] = mesajlar[1]["content"]
        return {"sahneler": [{"baslik": f"S{i}", "ozet": "x"} for i in range(6)]}, "sahte"
    monkeypatch.setattr(_senaryo, "_model", sahte_model)
    liste, _ = _senaryo.sahne_listesi_uret("sinopsis", "tek cumle", "", None, olcek={"sure_sn": 7.0, "plan_sayisi": 1})
    assert len(liste) == 1
    assert "EN FAZLA 1 sahne" in gorulen["kullanici"] and "7 sn" in gorulen["kullanici"]


def test_olcek_yoksa_sahne_listesi_eskisi_gibi(monkeypatch):
    monkeypatch.setattr(_senaryo, "_model", lambda *a, **k: ({"sahneler": [{"baslik": f"S{i}", "ozet": "x"} for i in range(6)]}, "sahte"))
    liste, _ = _senaryo.sahne_listesi_uret("sinopsis", "metin", "", None)
    assert len(liste) == 6


def test_baglanti_sablon_plan_gercek_plan_sayilmaz(tmp_path, monkeypatch):
    sh = {"shots": [{"id": "sc01_sh01", "scene": 1, "purpose": "establish the place and the scale", "action": "", "start_state": ""}]}
    assert _senaryo.sablon_plan_mi(sh["shots"][0])
    # oto: gercek_plan=0 iken plansiz sahne hata degil (plan taslagi sonra uretilecek)
    cikti = json.dumps({"gercek_plan": 0, "sayilar": {"sahne": 6, "plan": 1}, "sahne_planisiz": ["s02", "s03"]})
    assert oto._baglanti_sorunu_var(cikti) is None


def test_baglanti_gercek_plan_varsa_plansiz_sahne_hatadir():
    cikti = json.dumps({"gercek_plan": 3, "sayilar": {"sahne": 6, "plan": 3}, "sahne_planisiz": ["s04"]})
    assert "plansiz sahne" in oto._baglanti_sorunu_var(cikti)


def test_eski_cikti_gercek_plan_alani_yoksa_eski_davranis():
    cikti = json.dumps({"sayilar": {"sahne": 4, "plan": 2}, "sahne_planisiz": ["s03"]})
    assert "plansiz sahne" in oto._baglanti_sorunu_var(cikti)


def test_niyet_kapisi_kod_motorlu_plani_istemez(tmp_path):
    """Kod (h3 olmayan) plan: niyet karti/onayi aranmaz; h3 plani aranir (otomatik pilot kod planli filmde storyboard kapisini gecebilsin)."""
    import _kapi
    film = tmp_path / "f"
    (film / "03_previz").mkdir(parents=True)
    (film / "STATE.md").write_text("x", encoding="utf-8")
    sl = {"shots": [{"id": "sc01_sh01", "engine": "kod"}, {"id": "sc01_sh02", "engine": "h3"}]}
    (film / "03_previz" / "shotlist.json").write_text(json.dumps(sl), encoding="utf-8")
    (film / "onaylar.json").write_text(json.dumps({"hat_surumu": "2.9.0", "onaylar": {}, "atlamalar": []}), encoding="utf-8")
    durum = _kapi.niyet_durumlari(film)
    assert "sc01_sh01" not in durum
    assert durum.get("sc01_sh02") == "yok"

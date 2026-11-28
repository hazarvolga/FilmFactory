"""Nesne muhendisligi tablosu: tur -> alt tur -> zorunlu alanlar + kaynakli gercekler (yalniz dogrulananlar modele gider). Model calismaz."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _muhendislik as m  # noqa: E402

TABLO = {
    "surum": 1,
    "turler": {
        "tasit": {"alt_turler": [
            {"id": "gemi", "ad": "Sailing ship", "anahtar": ["galleon", "ship"], "min_kelime": 20,
             "alanlar": [
                 {"id": "masts", "soru": "number of masts and the rig of each", "anahtar": ["mast"], "sayilabilir": True},
                 {"id": "stern", "soru": "the stern castle and galleries", "anahtar": ["stern"], "sayilabilir": False}],
             "gerceklar": [
                 {"metin": "Mizzen mast carries a lateen sail", "kaynak": "https://example.org/a", "dogrulandi": True},
                 {"metin": "Always exactly 58 guns", "kaynak": "https://example.org/b", "dogrulandi": False}]},
            {"id": "genel", "ad": "Vehicle", "anahtar": [], "varsayilan": True, "min_kelime": 10,
             "alanlar": [{"id": "body", "soru": "body shape", "anahtar": ["body", "chassis"], "sayilabilir": False}],
             "gerceklar": []}]},
    },
}


@pytest.fixture
def tablo(tmp_path):
    yol = tmp_path / "t.json"
    yol.write_text(json.dumps(TABLO), encoding="utf-8")
    return m.yukle(yol)


def test_alt_tur_anahtar_sozcukle_eslesir_tam_sozcuk_baslangici(tablo):
    assert m.alt_tur(tablo, "tasit", "Ottoman galleons at sea")["id"] == "gemi"
    assert m.alt_tur(tablo, "tasit", "a carved wooden chest")["id"] == "genel"       # 'car' benzeri alt dizgi eslesmez
    assert m.alt_tur(tablo, "bilinmeyen_tur", "ship") is None


def test_eksikler_yalniz_eksik_alanlari_ve_kisa_metni_soyler(tablo):
    gemi = m.alt_tur(tablo, "tasit", "ship")
    kisa = m.eksikler("three masts", gemi)
    assert any("20" in e for e in kisa) and any("stern" in e for e in kisa) and not any("mast" in e for e in kisa)
    tam = "a ship with three tall masts and a raised stern castle with carved galleries and a dark hull and many more extra words to pass"
    assert m.eksikler(tam, gemi) == []


def test_istem_blogu_yalniz_dogrulanmis_gercekleri_verir(tablo):
    blok = m.istem_blogu(m.alt_tur(tablo, "tasit", "ship"))
    assert "number of masts" in blok and "the stern castle" in blok
    assert "lateen" in blok and "58 guns" not in blok          # dogrulanmamis gercek modele gitmez


def test_denetim_alanlari_yalniz_sayilabilir(tablo):
    assert [a["id"] for a in m.denetim_alanlari(m.alt_tur(tablo, "tasit", "ship"))] == ["masts"]


def test_dogrulanmamis_gercekler_listelenir(tablo):
    bekleyen = m.dogrulanmamis(tablo)
    assert [(b["alt_tur"], b["metin"]) for b in bekleyen] == [("gemi", "Always exactly 58 guns")]


def test_sema_hatali_tabloyu_reddeder(tmp_path):
    for bozuk in ({"turler": {}}, {"surum": 1}, {"surum": 1, "turler": {"tasit": {"alt_turler": [{"id": "x"}]}}},
                  {"surum": 1, "turler": {"tasit": {"alt_turler": [
                      {"id": "x", "ad": "x", "anahtar": [], "alanlar": [{"id": "a"}], "min_kelime": 5, "gerceklar": []}]}}}):
        yol = tmp_path / "b.json"
        yol.write_text(json.dumps(bozuk), encoding="utf-8")
        with pytest.raises(ValueError):
            m.yukle(yol)


def test_gercek_tablo_gecerli_ve_kritik_turleri_kapsar():
    t = m.yukle()
    import _sureklilik
    assert set(_sureklilik.KRITIK_TURLER) <= set(t["turler"])
    gemi = m.alt_tur(t, "tasit", "17th-century Ottoman galleon")
    assert gemi and gemi["id"].startswith("gemi") and len(gemi["alanlar"]) >= 6
    assert all(g["kaynak"].startswith("http") for a in sum((x["alt_turler"] for x in t["turler"].values()), [])
               for g in a["gerceklar"])
    assert all(m.alt_tur(t, tur, "something unknown") for tur in t["turler"])       # her turun varsayilani var


def test_alan_durumu_kart_adindan_ya_da_degerden_var_sayar(tablo):
    gemi = m.alt_tur(tablo, "tasit", "ship")
    durum = {a["id"]: a["var"] for a in m.alan_durumu(gemi, [{"ad": "masts", "deger": "three masts"}])}
    assert durum == {"masts": True, "stern": False}
    durum = {a["id"]: a["var"] for a in m.alan_durumu(gemi, [{"ad": "castle", "deger": "high stern castle"}])}
    assert durum == {"masts": False, "stern": True}                  # ad tablodan farkli olsa da deger anahtar sozcugu icerirse var


def test_sozcuk_var_tam_sozcuk_ve_cogul_ama_alt_dizge_degil():
    assert m.sozcuk_var("car", "a vintage car at dusk") and m.sozcuk_var("ship", "three ships at anchor")
    for yanlis in ("carved wooden chest", "silk scarf", "playing card", "business ledger", "restraint", "planetarium globe",
                   "friendship trophy", "craftsmanship award", "assailant"):
        assert not any(m.sozcuk_var(k, yanlis) for k in ("car", "bus", "train", "plane", "ship", "sail")), yanlis


def test_sozcuk_var_yildiz_govde_eki_kabul_eder():
    assert m.sozcuk_var("kalyon*", "osmanli kalyonu") and m.sozcuk_var("gemi*", "savas gemisi")
    assert not m.sozcuk_var("gemi*", "regemi")                      # yildiz yalniz sozcuk BASINDA govde


def test_gercek_tabloda_yelkenli_ve_genel_tekne_ayri():
    t = m.yukle()
    assert m.alt_tur(t, "tasit", "17th-century Ottoman galleon")["id"] == "gemi_yelkenli"
    assert m.alt_tur(t, "tasit", "Osmanli kalyonu")["id"] == "gemi_yelkenli"
    for modern in ("a rusty motor fishing boat", "container ship at port", "bronze vessel", "savas gemisi"):
        assert m.alt_tur(t, "tasit", modern)["id"] == "genel_tekne", modern

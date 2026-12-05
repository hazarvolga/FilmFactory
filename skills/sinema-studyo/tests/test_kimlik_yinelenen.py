"""F13: ayni varligin TR + EN kimlikle iki kez kaydedilmesi (oneri-terfi sonrasi LLM sureklilik)."""
import argparse
import json
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _kimlik  # noqa: E402
import _sureklilik as su  # noqa: E402
import hikaye  # noqa: E402


def _yaz(p, v):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(v, ensure_ascii=False), encoding="utf-8")


def _film(tmp_path):
    film = tmp_path / "yedi"
    (film / "00_brief").mkdir(parents=True)
    (film / "00_brief" / "brief.md").write_text("Amac: test\n", encoding="utf-8")
    _yaz(film / "continuity.json", {})
    _yaz(film / "02_senaryo" / "senaryo.json", {"son_gecis": 1, "sahneler": [{
        "id": "s01", "no": 1, "mekan": "", "saat": "", "karakterler": [], "nesneler": [],
        "serbest_beyan": {"mekan": "Karanlık stüdyo", "saat": "Gece", "karakterler": [], "nesneler": ["Turuncu Küre"]}}]})
    _yaz(film / "03_previz" / "shotlist.json", {"shots": []})
    return film


def _llm(istekler=None):
    ham = {"characters": [],
           "locations": [{"id": "dark_studio", "tarif": "empty dark studio with plain matte walls", "tr": "Basit duvarlı boş karanlık stüdyo"}],
           "objects": [{"id": "orange_sphere", "tarif": "a single glowing orange sphere", "tr": "Turuncu küre", "tur": "diger"}],
           "time_of_day": [{"id": "night", "tarif": "night, initial darkness", "tr": "Gece"}],
           "capture_lock": "static", "grade_lock": "neutral", "plan_baglari": []}

    def gonder(govde):
        if istekler is not None:
            istekler.append(govde)
        return {"choices": [{"message": {"content": json.dumps(ham)}}]}
    return gonder


def _zincir(film, gonder):
    su.onerileri_terfi_et(film, yaz=True)
    hikaye.k_sureklilik(argparse.Namespace(film=str(film), yaz=True, kaynak="otomatik", json=True), gonder=gonder)
    return json.loads((film / "continuity.json").read_text(encoding="utf-8"))


def test_zincir_ayni_varligi_tek_kimlikle_tutar(tmp_path):
    cont = _zincir(_film(tmp_path), _llm())
    assert set(cont["objects"]) == {"turuncu_kure"}
    assert set(cont["locations"]) == {"karanlik_studyo"}
    assert set(cont["time_of_day"]) == {"gece"}
    # TR kaydin ince tarifi LLM'in zengin Ingilizce tarifiyle yukseltilir, TR ad korunur
    assert cont["objects"]["turuncu_kure"]["description"] == "a single glowing orange sphere"
    assert cont["objects"]["turuncu_kure"]["tr"] == "Turuncu Küre"


def test_llm_istemi_kayitli_kimlikleri_ve_yeniden_kullan_kuralini_icerir(tmp_path):
    istekler = []
    _zincir(_film(tmp_path), _llm(istekler))
    sistem, kullanici = (m["content"] for m in istekler[0]["messages"][:2])
    assert "REUSE" in sistem
    assert "REGISTERED" in kullanici and "turuncu_kure = Turuncu Küre" in kullanici


def test_gercekten_ayri_nesne_birlestirilmez():
    cont = {"objects": {"gemi_a": {"description": "x", "tr": "Kara gemi"}, "ship": {"description": "y", "tr": "Gemi"}}}
    assert _kimlik.yinelenenleri_bul(cont)["birlestirilecek"] == []
    cont = {"objects": {"kara_gemi": {"tr": "Kara gemi"}, "ship": {"tr": "Gemi"}}}
    bulgu = _kimlik.yinelenenleri_bul(cont)
    assert bulgu["birlestirilecek"] == []   # 'kara' karsiliksiz: yalniz olasi
    assert bulgu["olasi"]


def test_iki_ayri_gemi_ayni_tr_adla_birlestirilmez():
    cont = {"objects": {"ship_a": {"tr": "Gemi", "kaynak": "otomatik"}, "ship_b": {"tr": "Gemi", "kaynak": "otomatik"}}}
    assert _kimlik.yinelenenleri_bul(cont)["birlestirilecek"] == []


def _yinelenen_film(tmp_path):
    film = tmp_path / "eski"
    _yaz(film / "continuity.json", {"objects": {
        "turuncu_kure": {"description": "Turuncu Küre", "tr": "Turuncu Küre", "kaynak": "otomatik", "not": "kayitli degil (gecis 1)"},
        "orange_sphere": {"description": "A single noticeable orange sphere rising slowly", "tr": "uzun cumle tr", "tur": "diger", "ref": "r.png"}},
        "time_of_day": {"gece": {"description": "Gece", "tr": "Gece"}, "night": {"description": "Night", "tr": "x"}}})
    _yaz(film / "02_senaryo" / "senaryo.json", {"sahneler": [{"id": "s01", "nesneler": ["turuncu_kure"], "saat": "gece",
                                                              "serbest_beyan": {"nesneler": ["orange_sphere"]}}]})
    _yaz(film / "03_previz" / "shotlist.json", {"shots": [{"id": "p1", "props": ["orange_sphere", "turuncu_kure"], "time": "night"}]})
    return film


def test_kimlik_birlestir_dry_run_dosyalara_dokunmaz(tmp_path):
    film = _yinelenen_film(tmp_path)
    once = {p: p.read_bytes() for p in film.rglob("*.json")}
    s = _kimlik.kimlik_birlestir(film)
    assert {(b["kanonik"], b["silinen"]) for b in s["birlestirilecek"]} == {("turuncu_kure", "orange_sphere"), ("gece", "night")}
    assert s["yazildi"] is False
    assert {p: p.read_bytes() for p in film.rglob("*.json")} == once
    assert not list(film.rglob("*.bak"))


def test_kimlik_birlestir_yaz_atiflari_yeniden_yazar_ve_yedekler(tmp_path):
    film = _yinelenen_film(tmp_path)
    s = _kimlik.kimlik_birlestir(film, yaz=True)
    assert s["yazildi"] and len(s["yedekler"]) == 3
    cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    assert set(cont["objects"]) == {"turuncu_kure"} and set(cont["time_of_day"]) == {"gece"}
    assert cont["objects"]["turuncu_kure"]["description"].startswith("A single noticeable")
    assert cont["objects"]["turuncu_kure"]["tr"] == "Turuncu Küre"
    assert cont["objects"]["turuncu_kure"]["ref"] == "r.png"
    sen = json.loads((film / "02_senaryo" / "senaryo.json").read_text(encoding="utf-8"))
    assert sen["sahneler"][0]["nesneler"] == ["turuncu_kure"]
    assert sen["sahneler"][0]["serbest_beyan"]["nesneler"] == ["turuncu_kure"]
    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    assert sl["shots"][0]["props"] == ["turuncu_kure"] and sl["shots"][0]["time"] == "gece"
    assert _kimlik.kimlik_birlestir(film)["birlestirilecek"] == []   # idempotent


def test_cli_kimlik_birlestir_varsayilan_salt_okunur(tmp_path, capsys):
    film = _yinelenen_film(tmp_path)
    once = {p: p.read_bytes() for p in film.rglob("*.json")}
    hikaye.main(["kimlik-birlestir", str(film)])
    cikti = capsys.readouterr().out
    assert "orange_sphere -> turuncu_kure" in cikti and "--yaz" in cikti
    assert {p: p.read_bytes() for p in film.rglob("*.json")} == once
    hikaye.main(["kimlik-birlestir", str(film), "--yaz"])
    cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    assert set(cont["objects"]) == {"turuncu_kure"}


def test_kok_neden_guvenlik_agi_olmadan_yinelenen_olusur(tmp_path, monkeypatch):
    """Kok neden belgesi: terfi TR kimligi + LLM EN kimligi; esleme kapaliyken (eski davranis) iki kayit olusur."""
    monkeypatch.setattr(_kimlik, "esles", lambda *a, **k: (None, ""))
    monkeypatch.setattr(su, "_kayitli_es", lambda *a, **k: None)   # ad normallestirme agi da kapali (05.12.2026)
    cont = _zincir(_film(tmp_path), _llm())
    assert set(cont["objects"]) == {"turuncu_kure", "orange_sphere"}

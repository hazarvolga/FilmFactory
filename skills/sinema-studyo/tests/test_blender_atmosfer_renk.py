"""Faz B / B5: scene_mood renk niyeti yalniz bos otomatik katmanda grade.json scenes'e oneri olarak yazilir."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _blender_atmosfer_renk as ar  # noqa: E402
import _blender_paket as bp  # noqa: E402
import _renk  # noqa: E402


def _film(tmp_path, grade=None, ham=None):
    film = tmp_path / "renk-film"
    (film / "03_previz" / "blender").mkdir(parents=True)
    (film / "01_bible" / "referans" / "mekan").mkdir(parents=True)
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": [
        {"id": "sh01", "scene": 3}, {"id": "sh02", "scene": 3}, {"id": "sh09"}]}), encoding="utf-8")
    (film / "03_previz" / "blender" / "sh01.blend").write_bytes(b"B")
    (film / "01_bible" / "referans" / "mekan" / "liman.blend").write_bytes(b"B")
    if grade is not None or ham is not None:
        (film / "07_renk").mkdir()
        (film / "07_renk" / "grade.json").write_text(ham if ham is not None else json.dumps(grade), encoding="utf-8")
    return film.resolve()


def _grade_bytes(film):
    return (film / "07_renk" / "grade.json").read_bytes()


def _yan(film):
    return json.loads((film / "07_renk" / "atmosfer_onerileri.json").read_text(encoding="utf-8"))


def test_grade_yoksa_otomatik_kaynakla_sahne_yazilir(tmp_path):
    film = _film(tmp_path)
    sonuc = ar.oneri_isle(film, "sh01", "golden", 0.2)
    assert sonuc["yazildi"] is True and sonuc["sahne"] == "3" and sonuc["extra"]
    grade, _ = _renk.oku(film)
    assert grade["kaynak"] == "otomatik" and grade["default"] == {} and grade["shots"] == {}
    assert grade["scenes"] == {"3": {"extra": sonuc["extra"]}}
    kayit = _yan(film)
    assert kayit == [{"sahne": "3", "plan": "sh01", "mekan": None, "zaman": "golden", "bulut": 0.2,
                      "extra": sonuc["extra"], "yazildi": True, "neden": kayit[0]["neden"]}]


def test_kaynak_yonetmen_ise_yazilmaz(tmp_path):
    film = _film(tmp_path, {"kaynak": "yonetmen", "scenes": {}})
    once = _grade_bytes(film)
    sonuc = ar.oneri_isle(film, "sh01", "night", 0.0)
    assert sonuc["yazildi"] is False and "yönetmen kararı" in sonuc["neden"]
    assert _grade_bytes(film) == once
    assert _yan(film)[0]["yazildi"] is False


def test_kaynak_yoksa_yonetmen_sayilir(tmp_path):
    film = _film(tmp_path, {"scenes": {}})
    once = _grade_bytes(film)
    assert ar.oneri_isle(film, "sh01", "night", 0.0)["yazildi"] is False
    assert _grade_bytes(film) == once


def test_dolu_sahne_ezilmez(tmp_path):
    film = _film(tmp_path, {"kaynak": "otomatik", "scenes": {"3": {"strength": 0.5}}})
    once = _grade_bytes(film)
    sonuc = ar.oneri_isle(film, "sh01", "golden", 0.0)
    assert sonuc["yazildi"] is False and "dolu" in sonuc["neden"]
    assert _grade_bytes(film) == once


def test_otomatik_kaynakta_bos_sahne_doldurulur_bak_alinir(tmp_path):
    film = _film(tmp_path, {"kaynak": "otomatik", "teslim": "ic", "default": {"strength": 0.7},
                            "scenes": {"4": {"strength": 0.4}}, "shots": {"sh02": {"strength": 0.3}}})
    sonuc = ar.oneri_isle(film, "sh01", "blue_hour", 0.0)
    assert sonuc["yazildi"] is True
    grade, _ = _renk.oku(film)
    assert grade["scenes"]["3"] == {"extra": sonuc["extra"]} and grade["scenes"]["4"] == {"strength": 0.4}
    assert grade["default"] == {"strength": 0.7} and grade["shots"] == {"sh02": {"strength": 0.3}}
    assert (film / "07_renk" / "grade.json.bak").is_file()


def test_mekan_hedefi_grade_yazmaz(tmp_path):
    film = _film(tmp_path)
    sonuc = ar.oneri_isle(film, None, "golden", 0.0, mekan="liman")
    assert sonuc["yazildi"] is False and sonuc["sahne"] is None and "mekân" in sonuc["neden"]
    assert not (film / "07_renk" / "grade.json").exists()
    assert _yan(film)[0]["mekan"] == "liman"


def test_sahnesiz_plan_yazmaz(tmp_path):
    film = _film(tmp_path)
    assert ar.oneri_isle(film, "sh09", "golden", 0.0)["yazildi"] is False
    assert not (film / "07_renk" / "grade.json").exists()


def test_noon_oneri_yok(tmp_path):
    film = _film(tmp_path)
    sonuc = ar.oneri_isle(film, "sh01", "noon", 0.0)
    assert sonuc["extra"] is None and sonuc["yazildi"] is False
    assert not (film / "07_renk" / "grade.json").exists()


def test_renk_yazma_bayragi(tmp_path):
    film = _film(tmp_path)
    sonuc = ar.oneri_isle(film, "sh01", "golden", 0.0, yaz=False)
    assert sonuc["yazildi"] is False and sonuc["extra"]
    assert not (film / "07_renk" / "grade.json").exists()
    assert _yan(film)[0]["extra"] == sonuc["extra"]


def test_yan_dosyada_plan_basina_son_kayit(tmp_path):
    film = _film(tmp_path)
    ar.oneri_isle(film, "sh01", "golden", 0.0, yaz=False)
    ar.oneri_isle(film, "sh02", "night", 0.0, yaz=False)
    ar.oneri_isle(film, "sh01", "sunset", 0.0, yaz=False)
    kayitlar = _yan(film)
    assert [(k["plan"], k["zaman"]) for k in kayitlar] == [("sh02", "night"), ("sh01", "sunset")]


def test_bozuk_grade_json_cokmez(tmp_path):
    film = _film(tmp_path, ham="{bozuk")
    sonuc = ar.oneri_isle(film, "sh01", "golden", 0.0)
    assert sonuc["yazildi"] is False and "okunamadı" in sonuc["neden"]
    assert _grade_bytes(film) == b"{bozuk"


def test_bozuk_yan_dosya_cokmez(tmp_path):
    film = _film(tmp_path)
    (film / "07_renk").mkdir()
    (film / "07_renk" / "atmosfer_onerileri.json").write_text("{x", encoding="utf-8")
    assert ar.oneri_isle(film, "sh01", "golden", 0.0, yaz=False)["extra"]
    assert len(_yan(film)) == 1


def test_render_yoluna_renk_basilmaz(tmp_path):
    film = _film(tmp_path)
    plan = bp.plan_kur(film, "atmosfer", plan="sh01", zaman="sunset", bulut=0.7)
    job = plan["job_veri"]
    kw = job["adimlar"][0]["kw"]
    assert kw["grade"] is False and kw["keep_view"] is True and kw["use_exposure"] is False
    assert plan["renk_onerisi"] and plan["renk_onerisi"] not in json.dumps(job)
    assert "colorbalance" not in json.dumps(job) and "eq=" not in json.dumps(job)


def test_okuma_ile_yazma_arasinda_yonetmen_kaydi_korunur(tmp_path, monkeypatch):
    """I1: oku ile yaz arasinda yonetmen ekrandan kaydederse otomatik oneri eski kopyayi geri yazmaz."""
    film = _film(tmp_path, {"kaynak": "otomatik", "scenes": {}})
    yonetmen = {"kaynak": "yonetmen", "default": {"strength": 0.5}, "scenes": {}, "shots": {}}
    gercek_oku = _renk.oku

    def oku_sonra_yonetmen_kaydeder(f):
        sonuc = gercek_oku(f)
        (Path(f) / "07_renk" / "grade.json").write_text(json.dumps(yonetmen), encoding="utf-8")
        return sonuc

    monkeypatch.setattr(_renk, "oku", oku_sonra_yonetmen_kaydeder)
    sonuc = ar.oneri_isle(film, "sh01", "night", 0.0)
    assert sonuc["yazildi"] is False and "yönetmen kararı" in sonuc["neden"]
    assert json.loads(_grade_bytes(film)) == yonetmen


def test_kosullu_yazim_kilit_altinda_yeniden_okur(tmp_path, monkeypatch):
    """oneri_yaz_kosullu dosyayi kilit icinde okur: kilitten once dolan sahne ezilmez."""
    film = _film(tmp_path, {"kaynak": "otomatik", "scenes": {}})
    dolu = {"kaynak": "otomatik", "scenes": {"3": {"strength": 0.3}}}
    (film / "07_renk" / "grade.json").write_text(json.dumps(dolu), encoding="utf-8")
    yazildi, neden = _renk.oneri_yaz_kosullu(film, "3", "eq=saturation=0.9")
    assert yazildi is False and "dolu" in neden
    assert json.loads(_grade_bytes(film))["scenes"] == {"3": {"strength": 0.3}}
    yazildi, _ = _renk.oneri_yaz_kosullu(film, "4", "eq=saturation=0.9")
    assert yazildi is True and _renk.oku(film)[0]["scenes"]["4"] == {"extra": "eq=saturation=0.9"}

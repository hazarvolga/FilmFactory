"""Serbest katman: kod modeli rolu, istem kurucu ve yerel kod modeli cagrisi (_kod_serbest)."""
import json
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _modeller  # noqa: E402
import _ortak  # noqa: E402

KOD_MODELI = "mlx-community/Qwen3-Coder-30B-A3B-Instruct-4bit"


def test_kod_rolu_listede():
    assert "kod" in _modeller.ROLES
    baslik, yardim, anahtar = _modeller.ROLES["kod"]
    assert baslik == "Kod üretimi"
    assert anahtar == ("kod_modeli",)
    assert "—" not in yardim


def test_kod_modeli_varsayilan(monkeypatch, tmp_path):
    assert _ortak.VARSAYILAN["kod_modeli"] == KOD_MODELI
    monkeypatch.setenv("SINEMA_CONFIG", str(tmp_path / "yok.json"))
    assert _ortak.ayarlar()["kod_modeli"] == KOD_MODELI


def test_kod_rolu_secenekleri_sohbet_modelleri(monkeypatch, tmp_path):
    monkeypatch.setenv("SINEMA_CONFIG", str(tmp_path / "c.json"))
    sunucu = [{"id": KOD_MODELI, "capabilities": ["chat"], "state": "ready"}]
    monkeypatch.setattr(_modeller, "fetch_server_models", lambda: (sunucu, {}))
    monkeypatch.setattr(_modeller, "hf_cache_names", lambda: [])
    kart = next(c for c in _modeller.scan()["roles"] if c["role"] == "kod")
    assert [o["id"] for o in kart["options"] if not o.get("bulut")] == [KOD_MODELI]  # BL-1a: Google ayri
    assert kart["current"] == KOD_MODELI
    _modeller.kaydet({"kod": KOD_MODELI})
    assert json.loads((tmp_path / "c.json").read_text())["kod_modeli"] == KOD_MODELI


# ---------------------------------------------------------------- 4.2 istem kurucu ve model cagrisi
import shutil  # noqa: E402
import urllib.request  # noqa: E402

import _kod_serbest  # noqa: E402

SAHTE_KOK = Path(__file__).resolve().parent / "fixtures" / "kod_runtime_kok"
YANITLAR = Path(__file__).resolve().parent / "fixtures" / "kod_serbest"


@pytest.fixture
def kok(monkeypatch, tmp_path):
    monkeypatch.setenv("FF_KOD_RUNTIME_KOK", str(SAHTE_KOK))
    monkeypatch.setenv("SINEMA_CONFIG", str(tmp_path / "yok.json"))


def _film(tmp_path, shot):
    film = tmp_path / "film"
    (film / "03_previz").mkdir(parents=True)
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"film": "f", "shots": [shot]}), encoding="utf-8")
    (film / "01_bible").mkdir()
    (film / "01_bible" / "look_dna.json").write_text(json.dumps({
        "isik_profili": {"ana_yon": "sol üst", "golge_sertligi": "sert"},
        "dp_lens_kilidi": {"renk_notrlugu": "sicak turuncu grade"}, "palet": "teal orange",
    }), encoding="utf-8")
    (film / "continuity.json").write_text(json.dumps({"characters": []}), encoding="utf-8")
    return film


SHOT = {"id": "sc01_sh01", "purpose": "Karahindiba dağılıyor", "duration_s": 3.0, "seed": 7, "kod_stil": "manga",
        "characters": ["mert"], "location": "vadi"}


def test_baglam_topla_alanlari(kok, tmp_path):
    film = _film(tmp_path, SHOT)
    b = _kod_serbest.baglam_topla(film, SHOT)
    assert b["plan_metni"]["baslik"] == "Karahindiba dağılıyor"
    assert b["look_isik"] == {"ana_yon": "sol üst", "golge_sertligi": "sert"}
    assert b["sure_s"] == 3.0 and b["seed"] == 7
    assert b["stil"]["id"] == "manga" and "basamakli" in b["stil"]["istem"]
    assert set(b["continuity"]["kimlikler"]) == {"mert", "vadi"}
    assert b["set"] is None


def test_istem_api_md_ve_sozlesme_icerir(kok, tmp_path):
    film = _film(tmp_path, SHOT)
    m = _kod_serbest.istem_kur(_kod_serbest.baglam_topla(film, SHOT))
    sistem = m[0]["content"]
    assert m[0]["role"] == "system"
    assert "API_SURUM: 1" in sistem
    assert "renderAt(t)" in sistem and "export const duration" in sistem
    for kural in ("math_random", "zamanlayici", "look0", "import_disi"):
        assert kural in sistem
    assert "grain" in sistem.lower()
    assert "kup.mjs" in sistem and "kontur_kup.mjs" in sistem
    assert m[-1]["role"] == "user"
    assert json.loads(m[-1]["content"].split("\n", 1)[1])["plan_metni"]["shot_id"] == "sc01_sh01"


def test_istem_look_yalniz_isik_alanlari(kok, tmp_path):
    film = _film(tmp_path, SHOT)
    metin = json.dumps(_kod_serbest.istem_kur(_kod_serbest.baglam_topla(film, SHOT)), ensure_ascii=False)
    assert "sol üst" in metin
    assert "teal orange" not in metin and "sicak turuncu grade" not in metin and "renk_notrlugu" not in metin


def test_istem_onceki_ihlaller_eklenir(kok, tmp_path):
    film = _film(tmp_path, SHOT)
    onceki = [{"tur": 1, "durum": "statik_kaldi",
               "ihlaller": [{"kural": "math_random", "satir": 6, "sutun": 18, "mesaj": "Math.random yasak"}],
               "elestiri": None},
              {"tur": 2, "durum": "elestiri_duzelt", "ihlaller": [],
               "elestiri": {"vlm": {"karar": "duzelt", "notlar": ["Kamera çok uzak"]}}}]
    m = _kod_serbest.istem_kur(_kod_serbest.baglam_topla(film, SHOT), onceki=onceki, duzeltme="Daha yavaş dönsün")
    son = m[-1]["content"]
    assert "math_random" in son and "satır 6" in son
    assert "Kamera çok uzak" in son
    assert "Daha yavaş dönsün" in son


def test_modul_iste_json_sema_govdesi(kok):
    alinan = {}

    def gonder(govde):
        alinan.update(govde)
        return json.loads((YANITLAR / "basit_kup.yanit.json").read_text(encoding="utf-8"))

    sonuc = _kod_serbest.modul_iste([{"role": "user", "content": "x"}], gonder=gonder)
    assert alinan["model"] == KOD_MODELI
    assert alinan["response_format"]["json_schema"]["name"] == "kod_sahne_modulu"
    assert alinan["response_format"]["json_schema"]["schema"] == _kod_serbest.YANIT_SEMASI
    assert alinan["max_tokens"] == _kod_serbest.MAX_TOKEN and alinan["temperature"] == _kod_serbest.SICAKLIK
    assert sonuc["modul"].startswith("export const duration")
    assert sonuc["aciklama"] == "Dönen küp." and sonuc["kullanilan_parcalar"] == []


def test_modul_iste_kod_blogu_yedegi(kok):
    icerik = "Elbette:\n```js\nexport const duration = 1.0;\nexport async function init(ctx) {}\n" \
             "export function renderAt(t) {}\n```\nbitti"
    sonuc = _kod_serbest.modul_iste([], gonder=lambda g: {"choices": [{"message": {"content": icerik}}]})
    assert sonuc["modul"].startswith("export const duration = 1.0;")
    assert sonuc["kullanilan_parcalar"] == []


def test_modul_iste_bozuk_yanit_valueerror(kok):
    with pytest.raises(ValueError):
        _kod_serbest.modul_iste([], gonder=lambda g: {"choices": [{"message": {"content": "kod yok"}}]})
    with pytest.raises(ValueError):
        _kod_serbest.modul_iste([], gonder=lambda g: {"choices": [{"message": {"content": '{"modul": 3}'}}]})


def test_kayitli_gonder_sirali_ve_agsiz(kok, tmp_path, monkeypatch):
    def ag_yok(*a, **k):
        raise AssertionError("ag cagrilmamali")

    monkeypatch.setattr(urllib.request, "urlopen", ag_yok)
    shutil.copy(YANITLAR / "ihlalli.yanit.json", tmp_path / "1.yanit.json")
    shutil.copy(YANITLAR / "duzeltilmis.yanit.json", tmp_path / "2.yanit.json")
    gonder = _kod_serbest.kayitli_gonder(tmp_path)
    ilk = _kod_serbest.modul_iste([], gonder=gonder)
    ikinci = _kod_serbest.modul_iste([], gonder=gonder)
    assert "Math.random" in ilk["modul"] and "ctx.rand()" in ikinci["modul"]
    assert len(gonder.gonderilenler) == 2
    with pytest.raises(FileNotFoundError):
        gonder({})


def test_model_bosalt_kod_modelini_bosaltir(kok, monkeypatch):
    import _yorumcu
    cagri = []
    monkeypatch.setattr(_yorumcu, "bosalt", lambda model=None: cagri.append(model))
    _kod_serbest.model_bosalt()
    assert cagri == [KOD_MODELI]

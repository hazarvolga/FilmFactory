"""H1: Hikaye modeli rolu (_modeller, ayar.py, _yorumcu.hikaye_modeli, BYOK saglayici, 4 hikaye modulu)."""
import io
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _modeller  # noqa: E402
import _prompt_saglayici as ps  # noqa: E402
import _sahne_zengin as sz  # noqa: E402
import _senaryo  # noqa: E402
import _sureklilik as su  # noqa: E402
import _yorumcu  # noqa: E402
import ayar  # noqa: E402
import hikaye  # noqa: E402

SERVER = [
    {"id": "m/gemma-4b", "capabilities": ["chat", "vision"], "bytes_on_disk": 5_100_000_000, "state": "ready"},
    {"id": "m/qwen-30b", "capabilities": ["chat"], "bytes_on_disk": 17_000_000_000, "state": "unloaded"},
]
BYOK_URL = "https://ornek-hikaye.invalid/v1"
BYOK_KEY = "sahte-hikaye-anahtar-999999"
BYOK_MODEL = "ornek/hikaye-buyuk"


@pytest.fixture
def cfg(tmp_path, monkeypatch):
    yol = tmp_path / "config.json"
    monkeypatch.setenv("SINEMA_CONFIG", str(yol))
    monkeypatch.setattr(_modeller, "fetch_server_models", lambda: (SERVER, {"free_mib": 24576}))
    monkeypatch.setattr(_modeller, "hf_cache_names", lambda: [])
    return yol


def _kart(veri, rol):
    return next(c for c in veri["roles"] if c["role"] == rol)


def test_hikaye_rolu_taramada_gorunur_ve_bossa_niyet_modeline_duser(cfg):
    cfg.write_text(json.dumps({"niyet_modeli": "m/gemma-4b"}), encoding="utf-8")
    veri = _modeller.scan()
    kart = _kart(veri, "hikaye")
    assert kart["title"] == "Hikâye yazımı"
    assert [o["id"] for o in kart["options"] if not o.get("bulut")] == ["m/gemma-4b", "m/qwen-30b"]  # BL-1a: Google secenekleri ayri
    assert kart["current"] == "m/gemma-4b"
    assert _yorumcu.hikaye_modeli() == "m/gemma-4b"


def test_ayar_komutu_hikaye_secimini_kaydeder_ve_niyet_modeline_dokunmaz(cfg, capsys):
    cfg.write_text(json.dumps({"niyet_modeli": "m/gemma-4b"}), encoding="utf-8")
    ayar.main(["modeller", "--sec", "hikaye=m/qwen-30b", "--json"])
    out = json.loads(capsys.readouterr().out)
    assert _kart(out, "hikaye")["current"] == "m/qwen-30b"
    assert _kart(out, "metin")["current"] == "m/gemma-4b"
    c = json.loads(cfg.read_text(encoding="utf-8"))
    assert c["hikaye_modeli"] == "m/qwen-30b" and c["niyet_modeli"] == "m/gemma-4b"
    assert _yorumcu.hikaye_modeli() == "m/qwen-30b" and _yorumcu._model() == "m/gemma-4b"


def test_dort_hikaye_modulu_hikaye_modelini_kullanir(cfg, tmp_path):
    cfg.write_text(json.dumps({"niyet_modeli": "m/gemma-4b", "hikaye_modeli": "m/qwen-30b"}), encoding="utf-8")
    gorulen = []

    def gonder_sinopsis(govde):
        gorulen.append(("hikaye", govde["model"]))
        return {"choices": [{"message": {"content": "Kucuk kopek sokakta kalir."}}]}

    _, m_sin = hikaye.uret("Kucuk bir kopek sokakta kaybolur.", gonder=gonder_sinopsis)
    assert m_sin == "m/qwen-30b"

    def gonder_senaryo(govde):
        gorulen.append(("senaryo", govde["model"]))
        return {"choices": [{"message": {"content": json.dumps({"sahneler": [{"baslik": "Giris", "ozet": "Kopek yurur."}]})}}]}

    _, m_sen = _senaryo.sahne_listesi_uret("Sinopsis.", "Anlatim.", "", gonder=gonder_senaryo)
    assert m_sen == "m/qwen-30b"

    film = tmp_path / "film"
    (film / "02_senaryo").mkdir(parents=True)
    (film / "continuity.json").write_text(json.dumps({
        "characters": {"kopek": {"description": "small dog", "tr": "Kopek"}},
        "locations": {"sokak": {"description": "city street", "tr": "Sokak"}},
        "time_of_day": {"gunduz": {"description": "daytime", "tr": "Gunduz"}},
        "objects": {},
    }), encoding="utf-8")
    (film / "02_senaryo" / "senaryo.json").write_text(json.dumps({"sahneler": [
        {"id": "s01", "no": 1, "baslik": "Giris", "olay": "Kopek sokakta.", "mekan": "", "saat": "",
         "karakterler": [], "nesneler": [], "ses": {"ortam": "", "muzik": "", "efekt": ""},
         "detay": True, "zenginlestirildi": False},
    ]}), encoding="utf-8")

    def gonder_zengin(govde):
        gorulen.append(("sahne_zengin", govde["model"]))
        return {"choices": [{"message": {"content": json.dumps({"sahneler": [{
            "id": "s01", "mekan": "sokak", "saat": "gunduz", "karakterler": ["kopek"],
            "nesneler": [], "ses": {"ortam": "sehir", "muzik": "", "efekt": ""},
        }]} )}, "finish_reason": "stop"}]}

    sz.oner(film, gonder=gonder_zengin)

    def gonder_sureklilik(govde):
        gorulen.append(("sureklilik", govde["model"]))
        return {"choices": [{"message": {"content": json.dumps({
            "characters": [{"id": "kopek", "tarif": "small brown dog", "tr": "Kopek", "tur": "hayvan"}],
            "locations": [{"id": "sokak", "tarif": "city street", "tr": "Sokak"}],
            "objects": [], "time_of_day": [{"id": "gunduz", "tarif": "bright morning", "tr": "Gunduz"}],
            "capture_lock": "35mm natural light", "grade_lock": "neutral color",
            "kacinilacaklar": "", "kacinilacaklar_en": "", "donem": "",
            "gorsel_kurallar": {"bakis_yonu": "eye level", "anatomi": "natural dog posture", "fizik": "grounded"},
            "kurallar_tr": {k: "x" for k in su.KURALLAR_TR_ALANLARI}, "plan_baglari": [],
        })}}]}

    su.oner("# Brief\n- Amac: test", [], gonder=gonder_sureklilik, anlatim="Kucuk bir kopek.")
    assert gorulen == [
        ("hikaye", "m/qwen-30b"),
        ("senaryo", "m/qwen-30b"),
        ("sahne_zengin", "m/qwen-30b"),
        ("sureklilik", "m/qwen-30b"),
    ]


def test_byok_secenegi_hikaye_rolunde_gorunur_ve_anahtar_sizdirmaz(cfg, monkeypatch):
    monkeypatch.setenv("FF_PROMPT_BASE_URL", BYOK_URL)
    monkeypatch.setenv("FF_PROMPT_API_KEY", BYOK_KEY)
    monkeypatch.setenv("FF_PROMPT_MODEL", BYOK_MODEL)

    veri = _modeller.scan()
    kart = _kart(veri, "hikaye")
    assert ps.BYOK_ID in [o["id"] for o in kart["options"]]
    assert BYOK_KEY not in json.dumps(veri)

    ayar.main(["modeller", "--sec", f"hikaye={ps.BYOK_ID}", "--json"])
    assert _yorumcu.hikaye_modeli() == BYOK_MODEL

    istekler = []

    def sahte_ac(istek, timeout):
        istekler.append({"url": istek.full_url, "auth": istek.get_header("Authorization"), "data": istek.data})
        return io.BytesIO(json.dumps({"choices": [{"message": {"content": "BYOK sinopsis metni."}}]}).encode("utf-8"))

    monkeypatch.setattr(ps, "_ac", sahte_ac)
    monkeypatch.setattr(_yorumcu, "_post", lambda *a, **k: pytest.fail("BYOK seciliyken yerel MLX cagrilmamali"))

    metin, model = hikaye.uret("Kucuk bir kopek sokakta.")
    assert metin == "BYOK sinopsis metni." and model == BYOK_MODEL
    assert len(istekler) == 1 and istekler[0]["url"] == f"{BYOK_URL}/chat/completions"
    assert json.loads(istekler[0]["data"])["model"] == BYOK_MODEL

    bosaltilan = []
    monkeypatch.setattr(_yorumcu._mlx_istemci, "model_bosalt", lambda m, **kw: bosaltilan.append(m) or True)
    _yorumcu.hikaye_bosalt()
    assert bosaltilan == []


def test_yerel_hikaye_modeli_bosaltmada_dogru_modeli_bosaltir(cfg, monkeypatch):
    cfg.write_text(json.dumps({"niyet_modeli": "m/gemma-4b", "hikaye_modeli": "m/qwen-30b"}), encoding="utf-8")
    bosaltilan = []
    monkeypatch.setattr(_yorumcu._mlx_istemci, "model_bosalt", lambda m, **kw: bosaltilan.append(m) or True)
    _yorumcu.hikaye_bosalt()
    assert bosaltilan == ["m/qwen-30b"]


def _byok_ayarla(cfg, monkeypatch, url=BYOK_URL):
    cfg.write_text(json.dumps({"niyet_modeli": "m/gemma-4b", "hikaye_modeli": ps.BYOK_ID}), encoding="utf-8")
    monkeypatch.setenv("FF_PROMPT_BASE_URL", url)
    monkeypatch.setenv("FF_PROMPT_API_KEY", BYOK_KEY)
    monkeypatch.setenv("FF_PROMPT_MODEL", BYOK_MODEL)


def _zengin_film(tmp_path):
    film = tmp_path / "film_byok"
    (film / "00_brief").mkdir(parents=True)
    (film / "02_senaryo").mkdir(parents=True)
    (film / "03_previz").mkdir(parents=True)
    (film / "00_brief" / "brief.md").write_text("# Brief\n- Amac: test\n", encoding="utf-8")
    (film / "00_brief" / "anlatim.md").write_text("Kucuk bir kopek.", encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"shots": []}), encoding="utf-8")
    (film / "continuity.json").write_text(json.dumps({
        "characters": {"kopek": {"description": "small dog", "tr": "Kopek"}},
        "locations": {"sokak": {"description": "city street", "tr": "Sokak"}},
        "time_of_day": {},
        "objects": {},
    }), encoding="utf-8")
    (film / "02_senaryo" / "senaryo.json").write_text(json.dumps({"sahneler": [
        {"id": "s01", "no": 1, "baslik": "Giris", "olay": "Kopek sokakta.", "mekan": "", "saat": "",
         "karakterler": [], "nesneler": [], "ses": {"ortam": "", "muzik": "", "efekt": ""},
         "detay": True, "zenginlestirildi": False},
    ]}), encoding="utf-8")
    return film


def test_gecersiz_byok_url_status_2_sizdirmaz_422_ve_cli_2_doner(cfg, tmp_path, monkeypatch):
    import argparse
    _byok_ayarla(cfg, monkeypatch, url="ftp://ornek-hikaye.invalid/v1")
    film = _zengin_film(tmp_path)
    monkeypatch.setattr(hikaye._ortak, "film_yolu", lambda _f: film)

    with pytest.raises(su.OneriHatasi) as e_oner:
        su.oner("# Brief\n- Amac: test", [], anlatim="Kopek.")
    assert e_oner.value.kod == 422 and "http" in e_oner.value.mesaj

    with pytest.raises(su.OneriHatasi) as e_zengin:
        su.zenginlestir("galyon", "ottoman galleon", tur="tasit")
    assert e_zengin.value.kod == 422

    with pytest.raises(su.OneriHatasi) as e_genel:
        su.zenginlestir_genel("characters", "kopek", "small dog", tur="hayvan")
    assert e_genel.value.kod == 422

    with pytest.raises(sz.ZenginHatasi) as e_sahne:
        sz.oner(film)
    assert e_sahne.value.kod == 422

    with pytest.raises(SystemExit) as e_cli:
        hikaye.k_sureklilik(argparse.Namespace(film="f", yaz=False, kaynak="yonetmen", json=True))
    assert e_cli.value.code == 2


@pytest.mark.parametrize(("saglayici_kod", "beklenen_http", "beklenen_cli"), [
    (502, 502, 4),
    (503, 503, 3),
])
def test_byok_saglayici_502_503_kodlari_korunur(cfg, tmp_path, monkeypatch, saglayici_kod, beklenen_http, beklenen_cli):
    import argparse
    _byok_ayarla(cfg, monkeypatch)
    film = _zengin_film(tmp_path)
    monkeypatch.setattr(hikaye._ortak, "film_yolu", lambda _f: film)

    def patlat(_govde):
        raise ps.SaglayiciHatasi(saglayici_kod, f"saglayici hata {saglayici_kod}")

    with pytest.raises(su.OneriHatasi) as e_oner:
        su.oner("# Brief\n- Amac: test", [], gonder=patlat, anlatim="Kopek.")
    assert e_oner.value.kod == beklenen_http

    with pytest.raises(su.OneriHatasi) as e_zengin:
        su.zenginlestir("galyon", "ottoman galleon", tur="tasit", gonder=patlat)
    assert e_zengin.value.kod == beklenen_http

    with pytest.raises(su.OneriHatasi) as e_genel:
        su.zenginlestir_genel("characters", "kopek", "small dog", tur="hayvan", gonder=patlat)
    assert e_genel.value.kod == beklenen_http

    with pytest.raises(sz.ZenginHatasi) as e_sahne:
        sz.oner(film, gonder=patlat)
    assert e_sahne.value.kod == beklenen_http

    with pytest.raises(SystemExit) as e_cli:
        hikaye.k_sureklilik(argparse.Namespace(film="f", yaz=False, kaynak="yonetmen", json=True), gonder=patlat)
    assert e_cli.value.code == beklenen_cli


def test_k_sureklilik_bos_brief_cli_cikis_kodu_2(tmp_path, monkeypatch):
    import argparse
    film = _zengin_film(tmp_path)
    (film / "00_brief" / "brief.md").write_text("   ", encoding="utf-8")
    monkeypatch.setattr(hikaye._ortak, "film_yolu", lambda _f: film)
    with pytest.raises(SystemExit) as e_cli:
        hikaye.k_sureklilik(argparse.Namespace(film="f", yaz=False, kaynak="yonetmen", json=True), gonder=lambda _g: {})
    assert e_cli.value.code == 2

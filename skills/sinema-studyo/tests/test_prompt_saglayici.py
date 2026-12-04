"""`prompt` rolu icin istege bagli OpenAI uyumlu uc (BYOK): yalniz ortam degiskenlerinden; anahtar hicbir ciktiya dusmez.

Sahte degerler: gercek URL ya da anahtar yok.
"""
import io
import json
import sys
import urllib.error
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _prompt_saglayici as ps  # noqa: E402
import _prompt_zengin as pz  # noqa: E402
from test_prompt_zengin import BOLUMLER, _film, _plan  # noqa: E402

URL = "https://ornek.invalid/v1"
ANAHTAR = "sahte-anahtar-0123456789abcdef"
MODEL = "ornek/model-1"


@pytest.fixture
def uc(monkeypatch):
    monkeypatch.setenv("FF_PROMPT_BASE_URL", URL)
    monkeypatch.setenv("FF_PROMPT_API_KEY", ANAHTAR)
    monkeypatch.setenv("FF_PROMPT_MODEL", MODEL)
    monkeypatch.delenv("FF_PROMPT_TIMEOUT_S", raising=False)


def _yanit_baytlari(bolumler=None):
    return json.dumps({"choices": [{"message": {"content": json.dumps(bolumler or BOLUMLER)},
                                    "finish_reason": "stop"}]}).encode()


def _kaydedici(monkeypatch, *cevaplar):
    istekler = []

    def ac(istek, timeout):
        istekler.append({"url": istek.full_url, "method": istek.get_method(), "data": istek.data,
                         "auth": istek.get_header("Authorization"), "timeout": timeout})
        cevap = cevaplar[len(istekler) - 1]
        if isinstance(cevap, BaseException):
            raise cevap
        return io.BytesIO(cevap)

    monkeypatch.setattr(ps, "_ac", ac)
    return istekler


# ---------------------------------------------------------------- ayar

def test_uc_degisken_birlikte_yoksa_yerel_mlx(monkeypatch):
    for ad in ("FF_PROMPT_BASE_URL", "FF_PROMPT_API_KEY", "FF_PROMPT_MODEL"):
        monkeypatch.delenv(ad, raising=False)
    assert ps.ayar() is None and ps.eksik_uyarisi() == ""
    monkeypatch.setenv("FF_PROMPT_BASE_URL", URL)
    monkeypatch.setenv("FF_PROMPT_MODEL", MODEL)
    assert ps.ayar() is None
    uyari = ps.eksik_uyarisi()
    assert "FF_PROMPT_API_KEY" in uyari and "yerel MLX-Serve" in uyari and URL not in uyari


def test_ayar_ve_zaman_asimi(uc, monkeypatch):
    a = ps.ayar()
    assert a.base_url == URL and a.model == MODEL and a.zaman_asimi == 600.0
    assert ANAHTAR not in repr(a) and ANAHTAR not in str(a)
    monkeypatch.setenv("FF_PROMPT_TIMEOUT_S", "45")
    assert ps.ayar().zaman_asimi == 45.0
    monkeypatch.setenv("FF_PROMPT_TIMEOUT_S", "abc")
    assert ps.ayar().zaman_asimi == 600.0


def test_gecersiz_sema_reddedilir(uc, monkeypatch):
    monkeypatch.setenv("FF_PROMPT_BASE_URL", "ftp://ornek.invalid/v1")
    with pytest.raises(ps.SaglayiciHatasi) as e:
        ps.ayar()
    assert "http" in e.value.mesaj and ANAHTAR not in e.value.mesaj


# ---------------------------------------------------------------- istek

def test_istek_yolu_basligi_ve_zaman_asimi(uc, monkeypatch):
    istekler = _kaydedici(monkeypatch, _yanit_baytlari())
    yanit = ps.sohbet({"model": "yerel", "messages": []}, ps.ayar())
    assert yanit["choices"][0]["finish_reason"] == "stop"
    i = istekler[0]
    assert i["url"] == f"{URL}/chat/completions" and i["method"] == "POST" and i["timeout"] == pytest.approx(600.0, abs=1)
    assert i["auth"] == f"Bearer {ANAHTAR}" and json.loads(i["data"])["model"] == MODEL


def _yon(kod, konum):
    return urllib.error.HTTPError(f"{URL}/chat/completions", kod, "Redirect", {"Location": konum}, None)


def test_303_sonucu_govdesiz_get_ile_alir(uc, monkeypatch):
    istekler = _kaydedici(monkeypatch, _yon(303, "/v1/chat/completions?__call_id=fc-1"), _yanit_baytlari())
    ps.sohbet({"messages": []}, ps.ayar())
    assert len(istekler) == 2 and istekler[0]["method"] == "POST"
    assert istekler[1]["method"] == "GET" and istekler[1]["data"] is None
    assert istekler[1]["url"] == "https://ornek.invalid/v1/chat/completions?__call_id=fc-1"
    assert istekler[1]["auth"] == f"Bearer {ANAHTAR}"


@pytest.mark.parametrize("kod", [307, 308])
def test_307_308_post_govdesiyle_korunur(uc, monkeypatch, kod):
    istekler = _kaydedici(monkeypatch, _yon(kod, "/v1/yeni"), _yanit_baytlari())
    ps.sohbet({"messages": []}, ps.ayar())
    assert istekler[1]["method"] == "POST" and istekler[1]["data"] == istekler[0]["data"]
    assert istekler[1]["url"] == "https://ornek.invalid/v1/yeni" and istekler[1]["auth"] == f"Bearer {ANAHTAR}"


def test_zincirleme_303_get_olarak_surer(uc, monkeypatch):
    zincir = [_yon(303, f"/v1/sonuc?n={i}") for i in range(4)]
    istekler = _kaydedici(monkeypatch, *zincir, _yanit_baytlari())
    ps.sohbet({"messages": []}, ps.ayar())
    assert [i["method"] for i in istekler] == ["POST", "GET", "GET", "GET", "GET"]
    assert all(i["data"] is None for i in istekler[1:]) and istekler[-1]["url"].endswith("n=3")


def test_baska_hosta_yonlendirmede_anahtar_gonderilmez(uc, monkeypatch):
    istekler = _kaydedici(monkeypatch, _yon(303, "https://baska.invalid/sonuc"), _yanit_baytlari())
    ps.sohbet({"messages": []}, ps.ayar())
    assert istekler[1]["auth"] is None and istekler[1]["method"] == "GET"


def test_sonsuz_yonlendirme_durur(uc, monkeypatch):
    _kaydedici(monkeypatch, *([_yon(303, "/v1/x")] * (ps.EN_FAZLA_YONLENDIRME + 1)))
    with pytest.raises(ps.SaglayiciHatasi) as e:
        ps.sohbet({"messages": []}, ps.ayar())
    assert "yönlendirme" in e.value.mesaj


def test_toplam_sure_zaman_asimini_asmaz(uc, monkeypatch):
    monkeypatch.setenv("FF_PROMPT_TIMEOUT_S", "100")
    saat = iter([0.0, 0.0, 70.0, 130.0])
    monkeypatch.setattr(ps, "_saat", lambda: next(saat))
    istekler = _kaydedici(monkeypatch, _yon(303, "/v1/a"), _yon(303, "/v1/b"), _yanit_baytlari())
    with pytest.raises(ps.SaglayiciHatasi) as e:
        ps.sohbet({"messages": []}, ps.ayar())
    assert e.value.kod == 503 and "zaman aşımı" in e.value.mesaj
    assert [i["timeout"] for i in istekler] == [100.0, 30.0]            # her istek kalan sureyle sinirli


def test_baglanti_hatasi_turkce_ve_anahtarsiz(uc, monkeypatch):
    _kaydedici(monkeypatch, urllib.error.URLError(f"connection refused {ANAHTAR}"))
    with pytest.raises(ps.SaglayiciHatasi) as e:
        ps.sohbet({"messages": []}, ps.ayar())
    assert e.value.kod == 503 and "bağlanılamadı" in e.value.mesaj and "ornek.invalid" in e.value.mesaj
    assert ANAHTAR not in e.value.mesaj and ANAHTAR not in str(e.value)


def test_zaman_asimi_turkce(uc, monkeypatch):
    _kaydedici(monkeypatch, TimeoutError("timed out"))
    with pytest.raises(ps.SaglayiciHatasi) as e:
        ps.sohbet({"messages": []}, ps.ayar())
    assert e.value.kod == 503 and "zaman aşımı" in e.value.mesaj and "FF_PROMPT_TIMEOUT_S" in e.value.mesaj


def test_http_hatasi_govdesindeki_anahtar_maskelenir(uc, monkeypatch):
    hata = urllib.error.HTTPError(f"{URL}/chat/completions", 401, "Unauthorized", {},
                                  io.BytesIO(f'{{"error": "invalid key {ANAHTAR}"}}'.encode()))
    _kaydedici(monkeypatch, hata)
    with pytest.raises(ps.SaglayiciHatasi) as e:
        ps.sohbet({"messages": []}, ps.ayar())
    assert "401" in e.value.mesaj and ANAHTAR not in e.value.mesaj and "***" in e.value.mesaj


# ---------------------------------------------------------------- hat butunlugu

def test_zengin_hat_uctan_gecer_ve_anahtar_hicbir_ciktiya_dusmez(uc, monkeypatch, tmp_path, capsys):
    import prompt
    film = _film(tmp_path)
    istekler = _kaydedici(monkeypatch, _yanit_baytlari())
    rc = prompt.main(["zenginlestir", str(film), "--plan", "sc01_sh01", "--yaz", "--json"])
    cikti = capsys.readouterr()
    assert rc == 0 and len(istekler) == 1
    out = json.loads(cikti.out)
    assert out["planlar"][0]["model"] == MODEL and _plan(film)["prompt_zengin"]["model"] == MODEL
    disk = "".join(p.read_text(encoding="utf-8", errors="ignore") for p in film.rglob("*") if p.is_file())
    for metin in (cikti.out, cikti.err, disk):
        assert ANAHTAR not in metin


def test_hata_yolunda_da_anahtar_ciktiya_dusmez(uc, monkeypatch, tmp_path, capsys):
    import prompt
    film = _film(tmp_path)
    _kaydedici(monkeypatch, urllib.error.URLError(f"refused {ANAHTAR}"), urllib.error.URLError("refused"))
    rc = prompt.main(["zenginlestir", str(film), "--plan", "sc01_sh01", "--json"])
    cikti = capsys.readouterr()
    assert rc == 1 and "bağlanılamadı" in cikti.out
    assert ANAHTAR not in cikti.out and ANAHTAR not in cikti.err


def test_on_kontrol_saglayiciyi_gosterir_ag_cagrisi_yapmaz(uc, monkeypatch, tmp_path, capsys):
    import prompt
    film = _film(tmp_path)
    istekler = _kaydedici(monkeypatch)
    rc = prompt.main(["zenginlestir", str(film), "--plan", "sc01_sh01", "--on-kontrol", "--json"])
    out = json.loads(capsys.readouterr().out)
    assert rc == 0 and istekler == [] and out["model"] == MODEL and out["model_hazir"] is True
    assert out["saglayici"] == "openai_uyumlu" and ANAHTAR not in json.dumps(out)


def test_ortam_yoksa_mlx_yolu_kullanilir(monkeypatch):
    for ad in ("FF_PROMPT_BASE_URL", "FF_PROMPT_API_KEY", "FF_PROMPT_MODEL"):
        monkeypatch.delenv(ad, raising=False)
    cagri = []
    monkeypatch.setattr(pz._mlx_istemci, "post_json", lambda yol, govde, **kw: cagri.append(yol) or (_yanit_baytlari(), ""))
    monkeypatch.setattr(ps, "_ac", lambda *a, **kw: pytest.fail("BYOK ucu cagrilmamali"))
    assert pz.llm_cagir({"model": "x", "messages": []})["choices"]
    assert cagri == ["/v1/chat/completions"] and pz.saglayici_adi() == "mlx"


def test_son_deneme_anahtari_maskeler(uc, monkeypatch, tmp_path, capsys):
    import prompt
    film = _film(tmp_path)
    kotu = {**BOLUMLER, "subject_action": f"He stands, then turns, then runs {ANAHTAR}."}
    _kaydedici(monkeypatch, _yanit_baytlari(kotu), _yanit_baytlari(kotu))
    rc = prompt.main(["zenginlestir", str(film), "--plan", "sc01_sh01", "--json"])
    cikti = capsys.readouterr()
    son = json.loads(cikti.out)["planlar"][0]["son_deneme"]
    assert rc == 1 and "***" in son["subject_action"]
    assert ANAHTAR not in cikti.out and ANAHTAR not in cikti.err and URL not in cikti.out

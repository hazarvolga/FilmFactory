"""BL-1b: gorsel ve duzenleme rolleri icin Google (Nano Banana) secenegi. Sahte HTTP, gecici HOME, gercek anahtar yok."""
from __future__ import annotations

import base64
import io
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import _bulut_kip  # noqa: E402
import _modeller  # noqa: E402

SAHTE_ANAHTAR = "AIzaSAHTE-gorsel-anahtari-0000"
NB = "google:gemini-nano-banana-2.1"
NB_PRO = "google:nano-banana-pro-preview"
PNG = b"\x89PNG\r\n\x1a\n" + b"sahte-png-baytlari"


@pytest.fixture()
def ortam(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    ev = tmp_path / "home"
    (ev / ".filmfactory").mkdir(parents=True)
    monkeypatch.setenv("HOME", str(ev))
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: ev))
    cfg = tmp_path / "config.json"
    monkeypatch.setenv("SINEMA_CONFIG", str(cfg))
    for ad in ("FF_PROMPT_BASE_URL", "FF_PROMPT_API_KEY", "FF_PROMPT_MODEL", "GEMINI_API_KEY"):
        monkeypatch.delenv(ad, raising=False)
    import bulut_motor

    monkeypatch.setattr(bulut_motor, "CLOUD_APIS_PATH", ev / ".filmfactory" / "cloud_apis.json")
    monkeypatch.setattr(bulut_motor, "_BASLANGIC_CLOUD_APIS_PATH", ev / ".filmfactory" / "cloud_apis.json")
    monkeypatch.setattr(_modeller, "fetch_server_models", lambda: ([], {}))
    monkeypatch.setattr(_modeller, "hf_cache_names", lambda: [])

    class O:
        pass

    o = O()
    o.ev, o.cfg = ev, cfg
    o.anahtar_yaz = lambda d=SAHTE_ANAHTAR: (ev / ".filmfactory" / "cloud_apis.json").write_text(json.dumps({"google_ai": d}), encoding="utf-8")
    o.ayar_yaz = lambda **kw: cfg.write_text(json.dumps(kw), encoding="utf-8")
    return o


class _Yanit(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _gorsel_yaniti(veri: bytes = PNG) -> bytes:
    return json.dumps({"candidates": [{"content": {"parts": [
        {"text": "tamam"}, {"inlineData": {"mimeType": "image/png", "data": base64.b64encode(veri).decode()}}]}}]}).encode()


@pytest.fixture()
def ag(monkeypatch: pytest.MonkeyPatch):
    """Sahte urllib: istekleri toplar; yanit `ag.yanit` baytlari."""
    import _google_gorsel

    class A:
        istekler: list = []
        yanit = _gorsel_yaniti()
        hata = None

    def sahte(istek, timeout=None):
        A.istekler.append(istek)
        if A.hata:
            raise A.hata
        return _Yanit(A.yanit)

    A.istekler = []
    monkeypatch.setattr(_google_gorsel, "_ac", sahte)
    return A


@pytest.fixture()
def defter(monkeypatch: pytest.MonkeyPatch):
    import _bulut_kullanim

    kayitlar: list = []
    monkeypatch.setattr(_bulut_kullanim, "kaydet", lambda **kw: kayitlar.append(kw))
    return kayitlar


def test_gorsel_ve_duzenleme_rollerinde_google_secenekleri_anahtarsiz_devre_disi(ortam):
    kartlar = {k["role"]: k for k in _modeller.scan()["roles"]}
    for rol in ("gorsel", "duzenleme"):
        google = {o["id"]: o for o in kartlar[rol]["options"] if o["id"].startswith("google:")}
        assert set(google) == {NB, NB_PRO}
        assert not any(o["installed"] for o in google.values())
    ortam.anahtar_yaz()
    kartlar = {k["role"]: k for k in _modeller.scan()["roles"]}
    for rol in ("gorsel", "duzenleme"):
        assert all(o["installed"] for o in kartlar[rol]["options"] if o["id"].startswith("google:"))


def test_kaydet_google_gorsel_secimini_anahtarsiz_reddeder_anahtarliyi_yazar(ortam):
    with pytest.raises(_modeller.ModelHatasi):
        _modeller.kaydet({"gorsel": NB})
    ortam.anahtar_yaz()
    _modeller.kaydet({"gorsel": NB, "duzenleme": NB_PRO})
    cfg = json.loads(ortam.cfg.read_text(encoding="utf-8"))
    assert cfg["modeller"]["image"] == NB and cfg["gorsel"]["edit"] == NB_PRO


def test_t2i_google_secimi_istegi_google_ucuna_atar_ve_png_yazar(ortam, ag, defter, tmp_path):
    import gorsel

    ortam.anahtar_yaz()
    ortam.ayar_yaz(modeller={"image": NB})
    cikti = tmp_path / "film" / "k.png"
    gorsel.calistir_motor("t2i", "bir liman", cikti, 1664, 928)
    assert cikti.read_bytes() == PNG
    (istek,) = ag.istekler
    assert istek.full_url == "https://generativelanguage.googleapis.com/v1beta/models/gemini-nano-banana-2.1:generateContent"
    assert istek.get_header("X-goog-api-key") == SAHTE_ANAHTAR
    assert SAHTE_ANAHTAR not in istek.full_url
    govde = json.loads(istek.data)
    assert govde["contents"][0]["parts"][0]["text"].startswith("bir liman")
    assert govde["generationConfig"]["imageConfig"]["aspectRatio"] == "16:9"
    assert "IMAGE" in govde["generationConfig"]["responseModalities"]
    yan = json.loads(Path(str(cikti) + ".json").read_text(encoding="utf-8"))
    assert yan["motor"] == "google" and yan["model"] == "gemini-nano-banana-2.1"
    assert SAHTE_ANAHTAR not in json.dumps(yan)
    (kayit,) = defter
    assert kayit["saglayici"] == "google_ai" and kayit["is_turu"] == "gorsel" and kayit["birim"]["adet"] == 1 and kayit["basarili"]


def test_edit_google_secimi_referans_gorselleri_inline_data_olarak_gonderir(ortam, ag, defter, tmp_path):
    import gorsel

    ortam.anahtar_yaz()
    ortam.ayar_yaz(gorsel={"edit": NB_PRO})
    ref = tmp_path / "ref.png"
    ref.write_bytes(b"REF-BAYT")
    cikti = tmp_path / "e.png"
    gorsel.calistir_motor("edit", "yuzu koru, ceketi kirmizi yap", cikti, 1024, 1024, gorseller=[ref])
    (istek,) = ag.istekler
    assert istek.full_url.endswith("/models/nano-banana-pro-preview:generateContent")
    parcalar = json.loads(istek.data)["contents"][0]["parts"]
    inline = [p for p in parcalar if "inline_data" in p]
    assert len(inline) == 1 and base64.b64decode(inline[0]["inline_data"]["data"]) == b"REF-BAYT"
    assert json.loads(istek.data)["generationConfig"]["imageConfig"]["aspectRatio"] == "1:1"


def test_edit_gorsel_secimi_yalniz_duzenleme_rolune_baglidir(ortam, ag, defter, tmp_path):
    import gorsel

    ortam.anahtar_yaz()
    ortam.ayar_yaz(modeller={"image": NB})  # duzenleme rolu yerel kalir
    ref = tmp_path / "ref.png"
    ref.write_bytes(b"x")
    with pytest.raises(SystemExit):  # yerel mlx-serve yok: Google'a SESSIZ gecis olmaz
        gorsel.calistir_motor("edit", "p", tmp_path / "e.png", gorseller=[ref], dry=False)
    assert ag.istekler == []


def test_http_hatasi_anahtari_sizdirmaz_ve_defterde_basarisiz_yazar(ortam, ag, defter, tmp_path):
    import urllib.error

    import gorsel

    ortam.anahtar_yaz()
    ortam.ayar_yaz(modeller={"image": NB})
    ag.hata = urllib.error.HTTPError("u", 429, "limit", {}, io.BytesIO(f"kota doldu {SAHTE_ANAHTAR}".encode()))
    cikti = tmp_path / "k.png"
    with pytest.raises(SystemExit):
        gorsel.calistir_motor("t2i", "p", cikti)
    assert not cikti.exists()
    assert defter and defter[-1]["basarili"] is False
    assert SAHTE_ANAHTAR not in json.dumps([{k: v for k, v in d.items() if k != "gizliler"} for d in defter], default=str)  # gizliler: maskeleme girdisi, deftere yazilmaz


def test_http_hata_mesaji_stderr_te_anahtar_icermez(ortam, ag, defter, tmp_path, capsys):
    import urllib.error

    import gorsel

    ortam.anahtar_yaz()
    ortam.ayar_yaz(modeller={"image": NB})
    ag.hata = urllib.error.HTTPError("u", 400, "kotu", {}, io.BytesIO(f"hata {SAHTE_ANAHTAR}".encode()))
    with pytest.raises(SystemExit):
        gorsel.calistir_motor("t2i", "p", tmp_path / "k.png")
    assert SAHTE_ANAHTAR not in capsys.readouterr().err


def test_yanitta_gorsel_yoksa_acik_hata_dosya_yazilmaz(ortam, ag, defter, tmp_path):
    import gorsel

    ortam.anahtar_yaz()
    ortam.ayar_yaz(modeller={"image": NB})
    ag.yanit = json.dumps({"candidates": [{"content": {"parts": [{"text": "gorsel uretemem"}]}, "finishReason": "SAFETY"}]}).encode()
    cikti = tmp_path / "k.png"
    with pytest.raises(SystemExit):
        gorsel.calistir_motor("t2i", "p", cikti)
    assert not cikti.exists()


def test_google_secili_ama_anahtar_yoksa_acik_hata_yerel_dusus_yok(ortam, ag, tmp_path, capsys):
    import gorsel

    ortam.ayar_yaz(modeller={"image": NB})
    with pytest.raises(SystemExit):
        gorsel.calistir_motor("t2i", "p", tmp_path / "k.png")
    assert ag.istekler == []
    assert "anahtar" in capsys.readouterr().err.lower()


def test_dry_run_google_secimi_ag_cagrisi_yapmaz(ortam, ag, tmp_path, capsys):
    import gorsel

    ortam.anahtar_yaz()
    ortam.ayar_yaz(modeller={"image": NB})
    gorsel.calistir_motor("t2i", "p", tmp_path / "k.png", dry=True)
    assert ag.istekler == []
    assert "DRY-RUN" in capsys.readouterr().out


def test_zorunlu_kipte_yerel_gorsel_secimi_durur_google_secimi_gecer(ortam, ag, defter, tmp_path):
    import gorsel

    ortam.anahtar_yaz()
    ortam.ayar_yaz(bulut_kip="zorunlu")
    with pytest.raises(_bulut_kip.YerelYolEngellendi):
        gorsel.calistir_motor("t2i", "p", tmp_path / "yerel.png")
    ortam.ayar_yaz(bulut_kip="zorunlu", modeller={"image": NB})
    gorsel.calistir_motor("t2i", "p", tmp_path / "bulut.png")
    assert (tmp_path / "bulut.png").read_bytes() == PNG


def test_aspect_orani_en_yakin_desteklenen_orana_cevrilir():
    import _google_gorsel

    assert _google_gorsel.oran(1664, 928) == "16:9"
    assert _google_gorsel.oran(1024, 1024) == "1:1"
    assert _google_gorsel.oran(1080, 1920) == "9:16"
    assert _google_gorsel.oran(2520, 1080) == "21:9"


def test_png_olmayan_yanit_ffmpeg_ile_pnge_cevrilir(monkeypatch):
    import _google_gorsel

    class R:
        returncode = 0
        stdout = PNG

    cagrilar = []
    monkeypatch.setattr(_google_gorsel.subprocess, "run", lambda argv, **kw: cagrilar.append((argv, kw)) or R())
    assert _google_gorsel._png_yap(b"\xff\xd8JPEG") == PNG
    assert cagrilar[0][1]["input"] == b"\xff\xd8JPEG"
    assert _google_gorsel._png_yap(PNG) == PNG and len(cagrilar) == 1


def _ihdr_png(w: int, h: int) -> bytes:
    import struct

    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I", 13) + b"IHDR" + struct.pack(">II", w, h) + b"\x08\x02\x00\x00\x00"


def test_google_boyutu_istenenden_farkliysa_ffmpeg_ile_kirparak_olceklenir(monkeypatch):
    import _google_gorsel

    cagrilar = []

    class R:
        returncode = 0
        stdout = _ihdr_png(1664, 928)

    monkeypatch.setattr(_google_gorsel.subprocess, "run", lambda argv, **kw: cagrilar.append((argv, kw)) or R())
    sonuc = _google_gorsel._boyutla(_ihdr_png(2752, 1536), 1664, 928)
    assert sonuc == R.stdout
    vf = cagrilar[0][0][cagrilar[0][0].index("-vf") + 1]
    assert "scale=1664:928:force_original_aspect_ratio=increase" in vf and "crop=1664:928" in vf


def test_google_boyutu_zaten_istenen_ise_ve_baslik_okunamazsa_dokunulmaz(monkeypatch):
    import _google_gorsel

    monkeypatch.setattr(_google_gorsel.subprocess, "run", lambda *a, **k: pytest.fail("ffmpeg cagrilmamali"))
    esit = _ihdr_png(1664, 928)
    assert _google_gorsel._boyutla(esit, 1664, 928) == esit
    assert _google_gorsel._boyutla(PNG, 1664, 928) == PNG  # sahte/okunamayan baslik


def test_uret_cikti_dosyasini_istenen_boyutta_yazar(ortam, ag, defter, tmp_path, monkeypatch):
    import _google_gorsel
    import gorsel

    ortam.anahtar_yaz()
    ortam.ayar_yaz(modeller={"image": NB})
    ag.yanit = _gorsel_yaniti(_ihdr_png(2752, 1536))
    hedef = _ihdr_png(1664, 928)

    class R:
        returncode = 0
        stdout = hedef

    monkeypatch.setattr(_google_gorsel.subprocess, "run", lambda argv, **kw: R())
    cikti = tmp_path / "k.png"
    gorsel.calistir_motor("t2i", "p", cikti, 1664, 928)
    assert cikti.read_bytes() == hedef

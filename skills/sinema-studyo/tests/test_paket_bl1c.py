"""BL-1c: video (omni), muzik (Lyria) ve konusma (Gemini TTS) icin Google secenegi. Sahte HTTP, gecici HOME, gercek anahtar yok."""
from __future__ import annotations

import base64
import io
import json
import sys
import types
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

import _bulut_kip  # noqa: E402
import _modeller  # noqa: E402

ANAHTAR = "AIzaSAHTE-bl1c-anahtari-0000"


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
    o.ev, o.cfg, o.tmp = ev, cfg, tmp_path
    o.anahtar_yaz = lambda d=ANAHTAR: (ev / ".filmfactory" / "cloud_apis.json").write_text(json.dumps({"google_ai": d}), encoding="utf-8")
    o.ayar_yaz = lambda **kw: cfg.write_text(json.dumps(kw), encoding="utf-8")
    return o


# ------------------------------------------------------------------ VIDEO (omni)
def _motor_kur(ortam, monkeypatch, aspect="16:9"):
    import motor

    film = ortam.tmp / "film"
    (film / "03_previz").mkdir(parents=True)
    sl = {"aspect": aspect, "shots": [{"id": "sc01_sh01", "engine": "omni", "duration_s": 5}, {"id": "sc01_sh02", "engine": "h3"}]}
    (film / "03_previz" / "shotlist.json").write_text(json.dumps(sl), encoding="utf-8")
    (film / "continuity.json").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(motor._ortak, "film_yolu", lambda _f: film)
    sahte_kapi = types.SimpleNamespace(uygula=lambda *a, **k: None, NIYET_SURUM=0, **{
        n: (lambda *a, **k: "") for n in ("brief_sorunu", "storyboard_sorunu", "niyet_sorunu", "bitis_karesi_sorunu")})
    monkeypatch.setattr(motor, "_kapi", sahte_kapi)
    cagrilar: list = []
    import bulut_motor

    monkeypatch.setattr(bulut_motor, "video_cek", lambda film_, sid, prov, sure_sn=6, **k: cagrilar.append((sid, prov, sure_sn)) or {"ok": True, "take": f"{sid}__omni", "rel_path": "04_cekim/takes/x.mp4"})
    return motor, cagrilar


def _calistir(motor, monkeypatch, *args):
    monkeypatch.setattr(sys, "argv", ["motor.py", "film", "--motor", "omni", *args])
    motor.main()


def test_omni_profili_bulut_tipidir_yerel_sayilmaz():
    import motor

    p = motor.profiller()["omni"]
    assert p["type"] == "bulut" and p["provider"] == "google_ai"
    assert motor._yerel_motor_mu(p) is False


def test_omni_ucret_onayi_olmadan_cekmez(ortam, monkeypatch):
    ortam.anahtar_yaz()
    motor, cagrilar = _motor_kur(ortam, monkeypatch)
    with pytest.raises(SystemExit):
        _calistir(motor, monkeypatch)
    assert cagrilar == []


def test_omni_ucret_onayiyla_yalniz_omni_planlarini_ceker(ortam, monkeypatch, capsys):
    ortam.anahtar_yaz()
    motor, cagrilar = _motor_kur(ortam, monkeypatch)
    _calistir(motor, monkeypatch, "--ucret-onayi")
    assert cagrilar == [("sc01_sh01", "google_ai", 5.0)]
    assert "sc01_sh01" in capsys.readouterr().out


def test_omni_dry_run_ag_cagrisi_yapmaz_ve_tahmin_yazar(ortam, monkeypatch, capsys):
    ortam.anahtar_yaz()
    motor, cagrilar = _motor_kur(ortam, monkeypatch)
    _calistir(motor, monkeypatch, "--dry-run")
    assert cagrilar == []
    cikti = capsys.readouterr().out
    assert "ücretli" in cikti.lower() or "ucretli" in cikti.lower()


def test_omni_anahtar_yoksa_cekmeden_once_acik_hata(ortam, monkeypatch, capsys):
    motor, cagrilar = _motor_kur(ortam, monkeypatch)
    with pytest.raises(SystemExit):
        _calistir(motor, monkeypatch, "--ucret-onayi")
    assert cagrilar == [] and "anahtar" in capsys.readouterr().err.lower()


def test_omni_21_9_icin_kirpma_notu(ortam, monkeypatch, capsys):
    ortam.anahtar_yaz()
    motor, _ = _motor_kur(ortam, monkeypatch, aspect="21:9")
    _calistir(motor, monkeypatch, "--ucret-onayi")
    cikti = capsys.readouterr().out
    assert "16:9" in cikti and "kırp" in cikti.lower()


def test_omni_zorunlu_kipte_engellenmez(ortam, monkeypatch):
    ortam.anahtar_yaz()
    ortam.ayar_yaz(bulut_kip="zorunlu")
    motor, cagrilar = _motor_kur(ortam, monkeypatch)
    _calistir(motor, monkeypatch, "--ucret-onayi")
    assert len(cagrilar) == 1


def test_video_rolunde_omni_bulut_secenegi_anahtara_baglidir(ortam):
    def omni():
        kart = next(k for k in _modeller.scan()["roles"] if k["role"] == "video")
        return next(o for o in kart["options"] if o["id"] == "omni")

    assert omni()["bulut"] is True and not omni()["installed"]
    ortam.anahtar_yaz()
    assert omni()["installed"]
    _modeller.kaydet({"video": "omni"})
    assert json.loads(ortam.cfg.read_text(encoding="utf-8"))["video_motoru"] == "omni"


# ------------------------------------------------------------------ ORTAK: sahte ag + defter + ses bayti
LYRIA = "google:lyria-3.5"
TTS = "google:gemini-3.8-flash-tts"


def _wav(sr: int, kanal: int, sure: float = 0.5) -> bytes:
    import math
    import struct
    import wave

    tampon = io.BytesIO()
    with wave.open(tampon, "wb") as w:
        w.setnchannels(kanal)
        w.setsampwidth(2)
        w.setframerate(sr)
        for i in range(int(sr * sure)):
            deger = int(8000 * math.sin(2 * math.pi * 440 * i / sr))
            w.writeframes(struct.pack("<h", deger) * kanal)
    return tampon.getvalue()


def _ses_yaniti(veri: bytes) -> bytes:
    return json.dumps({"candidates": [{"content": {"parts": [
        {"text": "[Verse] sozler"}, {"inlineData": {"mimeType": "audio/wav", "data": base64.b64encode(veri).decode()}}]}}]}).encode()


class _Yanit(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


@pytest.fixture()
def ag(monkeypatch: pytest.MonkeyPatch):
    import _google_medya

    class A:
        istekler: list = []
        yanit = b""
        hata = None

    def sahte(istek, timeout=None):
        A.istekler.append(istek)
        if A.hata:
            raise A.hata
        return _Yanit(A.yanit)

    A.istekler = []
    monkeypatch.setattr(_google_medya, "_ac", sahte)
    return A


@pytest.fixture()
def defter(monkeypatch: pytest.MonkeyPatch):
    import _bulut_kullanim

    kayitlar: list = []
    monkeypatch.setattr(_bulut_kullanim, "kaydet", lambda **kw: kayitlar.append(kw))
    return kayitlar


def _ozellik(yol):
    import wave

    with wave.open(str(yol), "rb") as w:
        return w.getframerate(), w.getnchannels(), w.getsampwidth()


# ------------------------------------------------------------------ MUZIK (Lyria)
def test_muzik_ve_konusma_rollerinde_google_secenekleri(ortam):
    def google(rol):
        kart = next(k for k in _modeller.scan()["roles"] if k["role"] == rol)
        return {o["id"]: o for o in kart["options"] if o["id"].startswith("google:")}

    assert set(google("muzik")) == {LYRIA} and set(google("konusma")) == {TTS}
    assert not google("muzik")[LYRIA]["installed"]
    ortam.anahtar_yaz()
    assert google("muzik")[LYRIA]["installed"] and google("konusma")[TTS]["installed"]
    _modeller.kaydet({"muzik": LYRIA, "konusma": TTS})
    cfg = json.loads(ortam.cfg.read_text(encoding="utf-8"))
    assert cfg["modeller"]["music"] == LYRIA and cfg["tts"]["varsayilan"] == TTS


def test_lyria_istegi_dogru_uca_gider_ve_proje_wav_standardinda_yazar(ortam, ag, defter):
    import mlx_medya

    ortam.anahtar_yaz()
    ortam.ayar_yaz(modeller={"music": LYRIA})
    ag.yanit = _ses_yaniti(_wav(44100, 1))
    cikti = ortam.tmp / "cue" / "aday.wav"
    donus = mlx_medya.muzik_uret("sakin bir fon muzigi", str(cikti), sure=20, bpm=90, keyscale="A minor", timesignature="4/4")
    assert donus == [str(cikti)]
    assert _ozellik(cikti) == (48000, 2, 3)
    (istek,) = ag.istekler
    assert istek.full_url == "https://generativelanguage.googleapis.com/v1beta/models/lyria-3.5:generateContent"
    assert istek.get_header("X-goog-api-key") == ANAHTAR and ANAHTAR not in istek.full_url
    govde = json.loads(istek.data)
    metin = govde["contents"][0]["parts"][0]["text"]
    assert "sakin bir fon muzigi" in metin and "20" in metin and "90 BPM" in metin and "A minor" in metin
    assert govde["generationConfig"]["responseFormat"]["audio"]["mimeType"] == "AUDIO_WAV"
    yan = json.loads(Path(str(cikti) + ".json").read_text(encoding="utf-8"))
    assert yan["model"] == LYRIA and ANAHTAR not in json.dumps(yan)
    (kayit,) = defter
    assert kayit["saglayici"] == "google_ai" and kayit["is_turu"] == "muzik" and kayit["birim"]["adet"] == 1 and kayit["basarili"]


def test_lyria_birden_cok_aday_ayri_dosyalar_ve_ayri_cagri(ortam, ag, defter):
    import mlx_medya

    ortam.anahtar_yaz()
    ortam.ayar_yaz(modeller={"music": LYRIA})
    ag.yanit = _ses_yaniti(_wav(44100, 2))
    donus = mlx_medya.muzik_uret("p", str(ortam.tmp / "aday.wav"), sure=10, aday=2)
    assert len(donus) == 2 and len(set(donus)) == 2 and len(ag.istekler) == 2
    assert all(Path(d).exists() for d in donus)


def test_lyria_cover_repaint_desteklenmez_acik_hata_ag_yok(ortam, ag, capsys):
    import mlx_medya

    ortam.anahtar_yaz()
    ortam.ayar_yaz(modeller={"music": LYRIA})
    with pytest.raises(SystemExit):
        mlx_medya.muzik_uret("p", str(ortam.tmp / "a.wav"), task="cover", src_audio=str(ortam.tmp / "x.wav"))
    assert ag.istekler == [] and "lyria" in capsys.readouterr().err.lower()


def test_lyria_anahtar_yoksa_ve_dry_run(ortam, ag, capsys):
    import mlx_medya

    ortam.ayar_yaz(modeller={"music": LYRIA})
    with pytest.raises(SystemExit):
        mlx_medya.muzik_uret("p", str(ortam.tmp / "a.wav"), sure=5)
    assert ag.istekler == [] and "anahtar" in capsys.readouterr().err.lower()
    mlx_medya.muzik_uret("p", str(ortam.tmp / "b.wav"), sure=5, dry_run=True)
    assert ag.istekler == [] and "DRY-RUN" in capsys.readouterr().out


def test_lyria_http_hatasi_anahtari_sizdirmaz(ortam, ag, defter, capsys):
    import urllib.error

    import mlx_medya

    ortam.anahtar_yaz()
    ortam.ayar_yaz(modeller={"music": LYRIA})
    ag.hata = urllib.error.HTTPError("u", 429, "limit", {}, io.BytesIO(f"kota {ANAHTAR}".encode()))
    with pytest.raises(SystemExit):
        mlx_medya.muzik_uret("p", str(ortam.tmp / "a.wav"), sure=5)
    assert ANAHTAR not in capsys.readouterr().err
    assert defter and defter[-1]["basarili"] is False
    assert ANAHTAR not in json.dumps([{k: v for k, v in d.items() if k != "gizliler"} for d in defter], default=str)


def test_zorunlu_kipte_lyria_gecer(ortam, ag, defter):
    import mlx_medya

    ortam.anahtar_yaz()
    ortam.ayar_yaz(bulut_kip="zorunlu", modeller={"music": LYRIA})
    ag.yanit = _ses_yaniti(_wav(44100, 2))
    assert mlx_medya.muzik_uret("p", str(ortam.tmp / "a.wav"), sure=5)


# ------------------------------------------------------------------ KONUSMA (Gemini TTS)
def test_gemini_tts_istegi_ve_48k_24bit_mono_cikti(ortam, ag, defter):
    import ses

    ortam.anahtar_yaz()
    ag.yanit = _ses_yaniti(_wav(24000, 1))
    out = ortam.tmp / "vo" / "VO1.wav"
    ses.tts("Merhaba dünya.", "tr", TTS, None, None, str(out))
    assert _ozellik(out) == (48000, 1, 3)
    (istek,) = ag.istekler
    assert istek.full_url == "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.8-flash-tts:generateContent"
    assert istek.get_header("X-goog-api-key") == ANAHTAR
    govde = json.loads(istek.data)
    assert govde["contents"][0]["parts"][0]["text"] == "Merhaba dünya."
    assert govde["generationConfig"]["responseModalities"] == ["AUDIO"]
    assert govde["generationConfig"]["speechConfig"]["voiceConfig"]["voice"] == "Kore"
    yan = json.loads(Path(str(out) + ".json").read_text(encoding="utf-8"))
    assert yan["saglayici"] == TTS and ANAHTAR not in json.dumps(yan)
    (kayit,) = defter
    assert kayit["is_turu"] == "ses" and kayit["saglayici"] == "google_ai" and kayit["basarili"]


def test_gemini_tts_ses_adi_ve_config_varsayilani(ortam, ag, defter):
    import ses

    ortam.anahtar_yaz()
    ortam.ayar_yaz(tts={"varsayilan": TTS})
    ag.yanit = _ses_yaniti(_wav(24000, 1))
    ses.tts("Selam", "tr", None, "Puck", None, str(ortam.tmp / "a.wav"))
    assert json.loads(ag.istekler[0].data)["generationConfig"]["speechConfig"]["voiceConfig"]["voice"] == "Puck"


def test_gemini_tts_anahtar_yoksa_hata_dry_run_ve_zorunlu_kip(ortam, ag, capsys):
    import ses

    with pytest.raises(SystemExit):
        ses.tts("x", "tr", TTS, None, None, str(ortam.tmp / "a.wav"))
    assert ag.istekler == []
    ses.tts("x", "tr", TTS, None, None, str(ortam.tmp / "b.wav"), dry=True)
    assert ag.istekler == [] and "DRY-RUN" in capsys.readouterr().out
    ortam.anahtar_yaz()
    ortam.ayar_yaz(bulut_kip="zorunlu")
    ag.yanit = _ses_yaniti(_wav(24000, 1))
    ses.tts("x", "tr", TTS, None, None, str(ortam.tmp / "c.wav"))
    assert len(ag.istekler) == 1
    with pytest.raises(_bulut_kip.YerelYolEngellendi):
        ses.tts("x", "tr", "kokoro", None, None, str(ortam.tmp / "d.wav"))


def test_gemini_tts_yanitta_ses_yoksa_acik_hata_dosya_yazilmaz(ortam, ag, defter):
    import ses

    ortam.anahtar_yaz()
    ag.yanit = json.dumps({"candidates": [{"content": {"parts": [{"text": "yok"}]}, "finishReason": "OTHER"}]}).encode()
    out = ortam.tmp / "a.wav"
    with pytest.raises(SystemExit):
        ses.tts("x", "tr", TTS, None, None, str(out))
    assert not out.exists() and defter and defter[-1]["basarili"] is False


def test_gemini_secili_iken_ingilizce_ayari_kokoroya_dusmez(ortam, ag, defter):
    import ses

    ortam.anahtar_yaz()
    ortam.ayar_yaz(tts={"varsayilan": TTS, "ingilizce": "kokoro"}, bulut_kip="zorunlu")
    ag.yanit = _ses_yaniti(_wav(24000, 1))
    ses.tts("Hello", "en", None, None, None, str(ortam.tmp / "en.wav"))
    assert len(ag.istekler) == 1

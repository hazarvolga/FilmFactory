"""VoxCPM2 TTS saglayicisi: kurulum yolu, komut, cumle bolme, cikti ve yan dosyalar (GPU ve motor gerektirmez)."""
import json
import shutil
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))

import _voxcpm2  # noqa: E402
import ses  # noqa: E402


def _sahte_kurulum(kok: Path) -> Path:
    (kok / ".venv" / "bin").mkdir(parents=True)
    (kok / ".venv" / "bin" / "python").write_text("", encoding="utf-8")
    (kok / "ayarlar.json").write_text("{}", encoding="utf-8")
    return kok


@pytest.fixture
def ayar(tmp_path, monkeypatch):
    """Gecici config: tts.voxcpm2_kok tmp altindaki sahte kuruluma isaret eder."""
    kok = _sahte_kurulum(tmp_path / "vox")
    cfg = tmp_path / "config.json"
    cfg.write_text(json.dumps({"tts": {"voxcpm2_kok": str(kok)}}), encoding="utf-8")
    monkeypatch.setenv("SINEMA_CONFIG", str(cfg))
    return kok


def test_cumlelere_bol_splits_sentences_one_per_line():
    metin = "Fırtına yaklaşıyor.  Direkler gıcırdıyor! Kaptan nerede?\nGüverteye çıkın"
    assert _voxcpm2.cumlelere_bol(metin) == [
        "Fırtına yaklaşıyor.", "Direkler gıcırdıyor!", "Kaptan nerede?", "Güverteye çıkın"]


def test_cumlelere_bol_drops_empty_lines():
    assert _voxcpm2.cumlelere_bol("\n\n  Merhaba.  \n\n") == ["Merhaba."]


def test_kok_uses_config_override(ayar):
    assert _voxcpm2.kok() == ayar


def test_kok_defaults_to_vendor_under_filmfactory_root(tmp_path, monkeypatch):
    monkeypatch.setenv("SINEMA_CONFIG", str(tmp_path / "yok.json"))
    monkeypatch.setenv("FILMFACTORY_ROOT", str(tmp_path))
    assert _voxcpm2.kok() == tmp_path / "vendor" / "voxcpm2"


def test_kurulu_needs_venv_python_and_settings(tmp_path):
    assert _voxcpm2.kurulu(tmp_path / "bos") is False
    assert _voxcpm2.kurulu(_sahte_kurulum(tmp_path / "tam")) is True


def test_argv_reads_from_text_file_with_voice_and_language(ayar, tmp_path):
    argv = _voxcpm2.argv(ayar, ses="hazir/belgesel_hanim", metin_dosya=tmp_path / "m.txt", cikti=tmp_path / "c", dil="tr")
    assert argv[:3] == [str(ayar / ".venv" / "bin" / "python"), "-m", "ses_tasarim.oku"]
    assert argv[argv.index("--ses") + 1] == "hazir/belgesel_hanim"
    assert argv[argv.index("--metin") + 1] == "@" + str(tmp_path / "m.txt")
    assert argv[argv.index("--cikti") + 1] == str(tmp_path / "c")
    assert argv[argv.index("--dil") + 1] == "tr"


def test_not_installed_fails_loudly_without_fallback(tmp_path, monkeypatch):
    cfg = tmp_path / "config.json"
    cfg.write_text(json.dumps({"tts": {"voxcpm2_kok": str(tmp_path / "yok")}}), encoding="utf-8")
    monkeypatch.setenv("SINEMA_CONFIG", str(cfg))
    with pytest.raises(SystemExit):
        ses.tts("Merhaba.", "tr", "voxcpm2", None, None, str(tmp_path / "vo.wav"))
    assert not (tmp_path / "vo.wav").exists()


def test_dry_run_prints_command_and_writes_nothing(ayar, tmp_path, capsys):
    out = tmp_path / "vo.wav"
    ses.tts("Merhaba. Nasılsın?", "tr", "voxcpm2", None, None, str(out), dry=True)
    yazi = capsys.readouterr().out
    assert "DRY-RUN" in yazi and "ses_tasarim.oku" in yazi and "hazir/belgesel_hanim" in yazi
    assert not out.exists()


def _sahte_run(cagrilar):
    def run(argv, **kw):
        cagrilar.append((list(argv), kw))
        if argv[0] == "ffmpeg":
            shutil.copy(argv[argv.index("-i") + 1], argv[-1])
        else:
            cikti = Path(argv[argv.index("--cikti") + 1])
            cikti.mkdir(parents=True, exist_ok=True)
            (cikti / "okuma.wav").write_bytes(b"RIFF-sahte")
            (cikti / "kelimeler.json").write_text('[{"kelime": "Merhaba", "bas": 0.0, "son": 0.4}]', encoding="utf-8")

        class R:
            returncode, stdout, stderr = 0, "bitti", ""
        return R()
    return run


def test_reading_writes_wav_word_times_and_licence_sidecar(ayar, tmp_path, monkeypatch):
    cagrilar = []
    monkeypatch.setattr(ses.subprocess, "run", _sahte_run(cagrilar))
    out = tmp_path / "06_ses" / "vo" / "VO1.wav"
    ses.tts("Merhaba. Nasılsın?", "tr", "voxcpm2", "hazir/gizemli_bilge", None, str(out))
    motor_argv, motor_kw = cagrilar[0]
    assert motor_kw.get("cwd") == str(ayar)
    metin_dosya = Path(motor_argv[motor_argv.index("--metin") + 1][1:])
    assert motor_argv[motor_argv.index("--ses") + 1] == "hazir/gizemli_bilge"
    assert not metin_dosya.exists(), "gecici metin dosyasi temizlenmeli"
    ffmpeg_argv = cagrilar[1][0]
    assert ffmpeg_argv[0] == "ffmpeg" and "48000" in ffmpeg_argv and ffmpeg_argv[ffmpeg_argv.index("-ac") + 1] == "1"
    assert out.read_bytes() == b"RIFF-sahte"
    assert json.loads(Path(str(out) + ".kelimeler.json").read_text(encoding="utf-8"))[0]["kelime"] == "Merhaba"
    yan = json.loads(Path(str(out) + ".json").read_text(encoding="utf-8"))
    assert yan["saglayici"] == "voxcpm2" and yan["ses"] == "hazir/gizemli_bilge"
    assert yan["lisans"] == "Apache-2.0" and yan["yapay"] is True


def test_sentences_are_written_one_per_line(ayar, tmp_path, monkeypatch):
    goruldu = {}

    def run(argv, **kw):
        if argv[0] != "ffmpeg":
            goruldu["metin"] = Path(argv[argv.index("--metin") + 1][1:]).read_text(encoding="utf-8")
        return _sahte_run([])(argv, **kw)
    monkeypatch.setattr(ses.subprocess, "run", run)
    ses.tts("Bir. İki! Üç?", "tr", "voxcpm2", None, None, str(tmp_path / "vo.wav"))
    assert goruldu["metin"] == "Bir.\nİki!\nÜç?\n"


def test_engine_error_is_reported(ayar, tmp_path, monkeypatch):
    class R:
        returncode, stdout, stderr = 3, "", "SES-E-012 motor rc=3"
    monkeypatch.setattr(ses.subprocess, "run", lambda argv, **kw: R())
    with pytest.raises(SystemExit):
        ses.tts("Merhaba.", "tr", "voxcpm2", None, None, str(tmp_path / "vo.wav"))


def test_cli_accepts_voxcpm2_provider(ayar, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["ses.py", "tts", "--metin", "Merhaba.", "--saglayici", "voxcpm2",
                                      "--out", str(tmp_path / "vo.wav"), "--dry-run"])
    ses.main()
    assert "ses_tasarim.oku" in capsys.readouterr().out


def test_model_card_lists_voxcpm2_with_install_state(monkeypatch):
    import _modeller
    monkeypatch.setattr(_voxcpm2, "kurulu", lambda k=None: False)
    vox = next(t for t in _modeller.tts_secenekleri() if t["id"] == "voxcpm2")
    assert vox["installed"] is False and "Türkçe" in vox["label"]
    monkeypatch.setattr(_voxcpm2, "kurulu", lambda k=None: True)
    assert next(t for t in _modeller.tts_secenekleri() if t["id"] == "voxcpm2")["installed"] is True


def test_licence_report_flags_synthetic_voxcpm2_voice(tmp_path):
    import lisans_raporu
    vo = tmp_path / "06_ses" / "vo"
    vo.mkdir(parents=True)
    assert lisans_raporu.yapay_ses_uyarisi(tmp_path) == []
    (vo / "VO1.wav.json").write_text(json.dumps({"saglayici": "voxcpm2", "lisans": "Apache-2.0"}), encoding="utf-8")
    (vo / "VO2.wav.json").write_text(json.dumps({"saglayici": "chatterbox"}), encoding="utf-8")
    satir = lisans_raporu.yapay_ses_uyarisi(tmp_path)
    assert len(satir) == 1 and "ZORUNLU" in satir[0] and "06_ses/vo/VO1.wav" in satir[0] and "VO2" not in satir[0]

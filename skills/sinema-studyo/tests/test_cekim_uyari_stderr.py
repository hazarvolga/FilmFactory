"""H3 uzunluk uyarilari stderr'e gider: `prompt durum --json` stdout'u saf JSON kalmali (GUI cli_json ile okur)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import cekim_kuyrugu as ck  # noqa: E402


def test_zengin_kisaltma_uyarisi_stdouta_yazilmaz(monkeypatch, capsys):
    monkeypatch.setattr(ck, "zengin_kilit_kuyrugu", lambda shot, cont, film: "")
    monkeypatch.setattr(ck._prompt_zengin, "h3_sarmali_mi", lambda metin: False)
    monkeypatch.setattr(ck._prompt_zengin, "butceye_sigdir", lambda zengin, butce: "kisa")
    ck._zengin_h3({"metin": "x" * 9000}, {"id": "sc01_sh01"}, {}, Path("."), 0)
    yakalanan = capsys.readouterr()
    assert yakalanan.out == ""
    assert "kisaltildi" in yakalanan.err


def test_h3_uzunluk_uyarisi_stdouta_yazilmaz(capsys):
    ck.h3_uzunluk_uyarisi("sc01_sh01", "x" * (ck.H3_MAKS_KARAKTER + 1))
    yakalanan = capsys.readouterr()
    assert yakalanan.out == ""
    assert "sc01_sh01" in yakalanan.err

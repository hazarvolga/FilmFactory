"""Faz B / B3: Blender ciktisindan `@@JSON@@` satirinin ayristirilmasi."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _blender_paket as bp  # noqa: E402


def test_son_isaret_satiri_kazanir():
    out = '@@JSON@@{"ok": true, "n": 1}\nara\n@@JSON@@{"ok": true, "n": 2}\n'
    assert bp.json_ayikla(out, "")["n"] == 2


def test_gurultu_satirlari_yok_sayilir():
    out = 'Blender 5.2.1\nRead blend: x.blend\n{"bu": "degil"}\n  @@JSON@@{"ok": true}  \nBlender quit\n'
    assert bp.json_ayikla(out, "uyari") == {"ok": True}


def test_isaret_yoksa_stderr_kuyrugu():
    with pytest.raises(RuntimeError, match="@@JSON@@") as exc:
        bp.json_ayikla("Blender 5.2\n", "x" * 2000 + "SON-HATA")
    assert "SON-HATA" in str(exc.value) and len(str(exc.value)) < 1200


def test_ok_false_hata_metni():
    with pytest.raises(RuntimeError, match="LOOK=0 ihlali: look None degil"):
        bp.json_ayikla('@@JSON@@{"ok": false, "error": "LOOK=0 ihlali: look None degil"}\n', "Traceback...")


def test_bozuk_json():
    with pytest.raises(RuntimeError, match="bozuk"):
        bp.json_ayikla("@@JSON@@{ok: true\n", "")
    with pytest.raises(RuntimeError, match="bozuk"):
        bp.json_ayikla("@@JSON@@[1, 2]\n", "")

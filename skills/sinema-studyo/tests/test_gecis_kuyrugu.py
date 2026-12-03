"""P3 plan gecisi: chain_tail_s hareket kuyrugu (istemde) + gecis farki olcumu."""
import shutil

import pytest

import cekim_kuyrugu as ck


def test_kuyruk_yoksa_hash_kaynagi_aynen_kalir():
    eski = ck.hash_kaynak_kur("PROMPT", None, None)
    assert ck.hash_kaynak_kur("PROMPT", None, None, kuyruk_s=None) == eski
    assert ck.hash_kaynak_kur("PROMPT", None, None, kuyruk_s=0.5) != eski


@pytest.mark.parametrize("deger,beklenen", [(None, None), (0.5, 0.5), ("0.75", 0.75), (1.0, 1.0)])
def test_kuyruk_suresi_gecerli(deger, beklenen):
    shot = {"id": "sc01_sh02", "chain_from": "sc01_sh01", "chain_tail_s": deger}
    assert ck.kuyruk_suresi(shot) == beklenen


@pytest.mark.parametrize("shot", [
    {"id": "a", "chain_from": "x", "chain_tail_s": 0.2},
    {"id": "a", "chain_from": "x", "chain_tail_s": 1.5},
    {"id": "a", "chain_from": "x", "chain_tail_s": "abc"},
    {"id": "a", "chain_tail_s": 0.5},
])
def test_kuyruk_suresi_gecersizi_reddeder(shot):
    with pytest.raises(SystemExit):
        ck.kuyruk_suresi(shot)


def test_kuyruk_istemi_onceki_planin_bitisini_tasir():
    onceki = {"id": "sc01_sh01", "end_state": "the door swings fully open"}
    satir = ck.kuyruk_istemi(0.5, onceki)
    assert satir.startswith("motion_continuity:")
    assert "0.5" in satir and "the door swings fully open" in satir
    assert "audio" in satir.lower()


def test_kuyruk_istemi_kuyruk_yoksa_bos():
    assert ck.kuyruk_istemi(None, {"id": "x"}) == ""


def test_gecis_farki_ayni_karede_sifir_farkli_karede_yuksek():
    siyah = bytes([0] * 64)
    beyaz = bytes([255] * 64)
    assert ck.kare_farki(siyah, siyah) == 0.0
    assert ck.kare_farki(siyah, beyaz) == 1.0
    assert ck.kare_farki(b"", siyah) is None


@pytest.mark.ffmpeg_gerekli
@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg yok")
def test_gecis_farki_videolardan_olcer(tmp_path):
    import subprocess
    a, b = tmp_path / "a.mp4", tmp_path / "b.mp4"
    for yol, renk in ((a, "black"), (b, "white")):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"color={renk}:s=64x36:d=0.5",
                        "-pix_fmt", "yuv420p", str(yol)], check=True)
    assert ck.gecis_farki(a, a) == pytest.approx(0.0, abs=0.02)
    assert ck.gecis_farki(a, b) > ck.GECIS_ESIK


def test_gecis_farki_take_log_sutununda():
    import _ortak
    assert "gecis_farki" in _ortak.LOG_SUTUN


def test_kurtarma_yeniden_kurulumu_kuyrugu_ve_hash_i_korur(monkeypatch):
    import hashlib
    monkeypatch.setattr(ck, "prompt_kur", lambda shot, cont, film=None: "P")
    satir = "motion_continuity: devam"
    p = {"seed": 1, "take": "sc01_sh02__taslak__s1__abc1234__a6", "end": None, "ref": None,
         "kuyruk_s": 0.5, "kuyruk_satiri": satir}
    yp = ck.plan_yeniden_kur(p, {"id": "sc01_sh02"}, {})
    assert yp["prompt"] == "P\n" + satir
    beklenen = hashlib.sha1(ck.hash_kaynak_kur("P\n" + satir, None, None, 0.5).encode("utf-8")).hexdigest()[:7]
    assert yp["ph"] == beklenen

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
    monkeypatch.setattr(ck, "prompt_kur", lambda shot, cont, film=None, ek_uzunluk=0: "P")
    satir = "motion_continuity: devam"
    p = {"seed": 1, "take": "sc01_sh02__taslak__s1__abc1234__a6", "end": None, "ref": None,
         "kuyruk_s": 0.5, "kuyruk_satiri": satir}
    yp = ck.plan_yeniden_kur(p, {"id": "sc01_sh02"}, {})
    assert yp["prompt"] == "P\n" + satir
    beklenen = hashlib.sha1(ck.hash_kaynak_kur("P\n" + satir, None, None, 0.5).encode("utf-8")).hexdigest()[:7]
    assert yp["ph"] == beklenen


# --- Kuyruk referansi (chain_tail_ref): kuyrugun kareleri --ref-video olarak verilir [denenmedi] ---

def test_kuyruk_referansi_kapaliyken_false():
    assert ck.kuyruk_referansi({"id": "a", "chain_from": "x", "chain_tail_s": 0.5}) is False
    assert ck.kuyruk_referansi({"id": "a"}) is False


def test_kuyruk_referansi_acikken_true():
    assert ck.kuyruk_referansi({"id": "a", "chain_from": "x", "chain_tail_s": 0.5, "chain_tail_ref": True}) is True


@pytest.mark.parametrize("shot", [
    {"id": "a", "chain_from": "x", "chain_tail_ref": True},
    {"id": "a", "chain_from": "x", "chain_tail_s": 0.5, "chain_tail_ref": True, "ref_video": "ref/k.mp4"},
])
def test_kuyruk_referansi_gecersizi_reddeder(shot):
    with pytest.raises(SystemExit):
        ck.kuyruk_referansi(shot)


def test_kuyruk_referansi_hash_e_girer_kapaliyken_eski_deger_kalir():
    eski = ck.hash_kaynak_kur("PROMPT", None, None, kuyruk_s=0.5)
    assert ck.hash_kaynak_kur("PROMPT", None, None, kuyruk_s=0.5, kuyruk_ref=False) == eski
    assert ck.hash_kaynak_kur("PROMPT", None, None, kuyruk_s=0.5, kuyruk_ref=True) != eski


def test_kurtarma_yeniden_kurulumu_kuyruk_referansini_korur():
    p = {"shot": {"id": "sc01_sh02"}, "seed": 42, "end": None, "ref": None, "kuyruk_s": 0.5,
         "kuyruk_satiri": "motion_continuity: x", "kuyruk_ref": True, "take": "sc01_sh02__taslak__s42__p0000000"}
    yeni = ck.plan_yeniden_kur(p, {"id": "sc01_sh02", "action": "walk"}, {})
    beklenen = ck.hash_kaynak_kur(yeni["prompt"], None, None, 0.5, kuyruk_ref=True)
    import hashlib
    assert yeni["ph"] == hashlib.sha1(beklenen.encode("utf-8")).hexdigest()[:7]
    assert yeni["kuyruk_ref"] is True


@pytest.mark.ffmpeg_gerekli
@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg yok")
def test_ref_video_kareleri_son_saniyeleri_acar(tmp_path):
    import subprocess
    kaynak = tmp_path / "onceki.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "testsrc=s=64x36:r=24:d=2",
                    "-pix_fmt", "yuv420p", str(kaynak)], check=True)
    hedef = ck.ref_video_kareleri(kaynak, tmp_path / "kuyruk", 32, 18, son_s=0.5)
    kareler = sorted((tmp_path / "kuyruk").glob("*.png"))
    assert hedef == str(tmp_path / "kuyruk")
    assert 10 <= len(kareler) <= 14      # 0.5 sn x 24 fps, kodlayici sinirinda +-2

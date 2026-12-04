"""kurgu_cikar --codec: master teslim codec'i (hevc10 varsayilan, prores, h264); ffmpeg calistirilmaz."""
import json
import sys

import pytest

import _kapi
import kurgu_cikar as kc

OLAY = [{"yol": "a.mp4", "giris": 0, "cikis": 24, "meta": {"kare": 24, "w": 1920, "h": 1080, "ses": False}}]


def _film(tmp_path):
    f = tmp_path / "kodek"
    (f / "04_cekim" / "takes").mkdir(parents=True)
    (f / "04_cekim" / "takes" / "t1.mp4").write_bytes(b"x")
    up = f / "08_teslim" / kc.upscale_klasoru(1920, 1080, "optical")
    up.mkdir(parents=True)
    (up / "t1.mp4").write_bytes(b"x")
    (f / "03_previz").mkdir(parents=True)
    (f / "03_previz" / "shotlist.json").write_text(json.dumps({"fps": 24, "shots": [{"id": "sc01_sh01"}]}), encoding="utf-8")
    (f / "05_kurgu").mkdir(parents=True)
    (f / "05_kurgu" / "edit.json").write_text(
        json.dumps({"fps": 24, "cozunurluk": [1920, 1080], "klipler": [{"shot": "sc01_sh01", "take": "04_cekim/takes/t1.mp4"}]}),
        encoding="utf-8")
    return f


def _calistir(monkeypatch, argv):
    kayit = {}

    def render(cikti, fps, coz, olaylar, sesler=(), klip_db=0.0, yuksek=False, loudnorm=False, codec=None):
        kayit.update(cikti=cikti, yuksek=yuksek, codec=codec)

    monkeypatch.setattr(kc, "probe", lambda y: {"kare": 24, "w": 1920, "h": 1080, "ses": False})
    monkeypatch.setattr(kc, "rough_render", render)
    monkeypatch.setattr(kc._miks_kaynak, "yaz", lambda *a, **k: None)
    monkeypatch.setattr(_kapi, "uygula", lambda *a, **k: None)
    monkeypatch.setattr(sys, "argv", ["kurgu_cikar.py", *argv])
    kc.main()
    return kayit


def test_master_prores_kodlayiciya_gecer(monkeypatch, tmp_path):
    film = _film(tmp_path)
    k = _calistir(monkeypatch, [str(film), "--surum", "master", "--master-boyut", "1920x1080", "--motor", "optical",
                                "--codec", "prores"])
    assert k["codec"] == "prores" and k["yuksek"] is True
    assert k["cikti"].suffix == ".mov"


def test_master_codec_verilmezse_hevc10(monkeypatch, tmp_path):
    film = _film(tmp_path)
    k = _calistir(monkeypatch, [str(film), "--surum", "master", "--master-boyut", "1920x1080", "--motor", "optical"])
    assert k["codec"] == "hevc10" and k["cikti"].suffix == ".mp4"


def test_taslak_codec_almaz(monkeypatch, tmp_path):
    film = _film(tmp_path)
    k = _calistir(monkeypatch, [str(film)])
    assert k["codec"] is None
    with pytest.raises(SystemExit) as e:
        _calistir(monkeypatch, [str(film), "--codec", "prores"])
    assert e.value.code == 2


def test_gecersiz_codec_reddedilir(monkeypatch, tmp_path):
    film = _film(tmp_path)
    with pytest.raises(SystemExit) as e:
        _calistir(monkeypatch, [str(film), "--surum", "master", "--codec", "vp9"])
    assert e.value.code == 2


def test_prores_cikti_mov_olmali(monkeypatch, tmp_path):
    film = _film(tmp_path)
    with pytest.raises(SystemExit):
        _calistir(monkeypatch, [str(film), "--surum", "master", "--master-boyut", "1920x1080", "--motor", "optical",
                                "--codec", "prores", "--cikti", "08_teslim/masters/x.mp4"])


def test_durak3_plan_varsayilan_hevc10_adi_degismez(tmp_path):
    import oto
    film = _film(tmp_path)
    plan, _, hedef = oto._durak3_plan(film, "1920x1080")
    args = next(p for p in plan if p[0] == "master")[2]
    assert args[args.index("--codec") + 1] == "hevc10"
    assert hedef.name.endswith("_LOOK0.mp4") and "hevc10" not in hedef.name
    _, _, h264 = oto._durak3_plan(film, "1920x1080", "h264")
    assert h264.name.endswith("_h264_LOOK0.mp4") and h264 != hedef


def test_hevc10_bugunku_master_komutuyla_ayni(tmp_path):
    eski = kc.rough_cmd(tmp_path / "m.mp4", 24, (1920, 1080), OLAY, yuksek=True, loudnorm=True)
    yeni = kc.rough_cmd(tmp_path / "m.mp4", 24, (1920, 1080), OLAY, yuksek=True, loudnorm=True, codec="hevc10")
    assert eski == yeni


def test_prores_ve_h264_kodlayici_bayraklari(tmp_path):
    pr = kc.rough_cmd(tmp_path / "m.mov", 24, (3840, 2160), OLAY, yuksek=True, codec="prores")
    assert pr[pr.index("-c:v") + 1] == "prores_ks" and pr[pr.index("-profile:v") + 1] == "3"
    assert pr[pr.index("-pix_fmt") + 1] == "yuv422p10le" and pr[pr.index("-c:a") + 1] == "pcm_s24le"
    assert "format=yuv422p10le" in pr[pr.index("-filter_complex") + 1]
    h = kc.rough_cmd(tmp_path / "m.mp4", 24, (3840, 2160), OLAY, yuksek=True, codec="h264")
    assert h[h.index("-c:v") + 1] == "libx264" and h[h.index("-pix_fmt") + 1] == "yuv420p"
    assert "format=yuv420p," in h[h.index("-filter_complex") + 1]
    assert "bt709" in h

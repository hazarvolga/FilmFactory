"""Take bazli AI upscale (cam gibi master): AI ham take'e uygulanir, kurgu sonra yapilir.

ogrenilenler.md 19: AI'i 1080'e Lanczos ile buyutulmus kaba kurguya uygulamak detay kazandirmaz;
tek cekim denemesinde ham take'e saf AI (x4plus 331 / animevideov3 236) hibritten (149) ve optikten (122)
belirgin net cikti.
"""
import json
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import finish  # noqa: E402
import kurgu_cikar as kc  # noqa: E402
import oto  # noqa: E402


def _olay(w=1920, h=1080):
    return {"yol": Path("/x/c1.mp4"), "giris": 0, "cikis": 24,
            "meta": {"w": w, "h": h, "kare": 24, "ses": False, "kanal": 0}, "overlay": None}


# --- finish.py -------------------------------------------------------------

def test_finish_varsayilan_model_animevideov3():
    assert finish.VARSAYILAN_MODEL == "realesr-animevideov3"


# --- kurgu_cikar.py --------------------------------------------------------

def test_master_boyut_coz_yon_ve_secim():
    assert kc.master_boyut_coz(None, (1920, 1080)) == (3840, 2160)
    assert kc.master_boyut_coz(None, (1080, 1920)) == (2160, 3840)
    assert kc.master_boyut_coz(None, (1920, 804)) == (3840, 1608)
    assert kc.master_boyut_coz("2560x1440", (1920, 1080)) == (2560, 1440)
    assert kc.master_boyut_coz("1440x2560", (1080, 1920)) == (1440, 2560)


def test_upscale_klasoru_eski_4k_korunur_digerleri_ayrisir():
    assert kc.upscale_klasoru(3840, 2160, "optical") == "4k"
    assert kc.upscale_klasoru(1920, 1080, "realesrgan") == "up_1920x1080_realesrgan"
    assert kc.upscale_klasoru(3840, 2160, "realesrgan") == "up_3840x2160_realesrgan"


def test_take_motoru_hedefi_karsilayan_take_ai_ye_girmez():
    # kod/still motor take'leri zaten final cozunurlukte: GAN'a sokulmaz (yazi kenari bozulmaz)
    assert kc.take_motoru({"w": 1080, "h": 1920}, 1080, 1920, "realesrgan") == "optical"
    assert kc.take_motoru({"w": 544, "h": 960}, 1080, 1920, "realesrgan") == "realesrgan"
    assert kc.take_motoru({"w": 544, "h": 960}, 1080, 1920, "optical") == "optical"


def test_kod_take_daha_buyuk_mastera_da_gan_a_girmez():
    # cinecode vektor cizgileri GAN'da bozulur: kod/still take her boyutta optik olceklenir
    assert kc.take_motoru({"w": 1080, "h": 1920}, 2160, 3840, "realesrgan", take="sc01_sh02__kod__s1") == "optical"
    assert kc.take_motoru({"w": 544, "h": 960}, 2160, 3840, "realesrgan", take="sc01_sh01__orta__s1") == "realesrgan"


def test_upscale_motor_ve_model_iletilir(monkeypatch):
    gorulen = {}

    def fake_run(cmd, **kw):
        gorulen["cmd"] = cmd

        class R:
            returncode = 0
        return R()

    monkeypatch.setattr(kc.subprocess, "run", fake_run)
    kc.upscale("a.mp4", "b.mp4", target_size="1080x1920", motor="realesrgan")
    cmd = gorulen["cmd"]
    assert cmd[cmd.index("--engine") + 1] == "realesrgan"
    assert cmd[cmd.index("--model") + 1] == "realesr-animevideov3"
    assert cmd[cmd.index("--size") + 1] == "1080x1920"


def test_rough_cmd_master_1080_de_bile_10bit_hevc_ve_loudnorm():
    cmd = kc.rough_cmd(Path("/x/out.mp4"), 24, (1920, 1080), [_olay()], [], yuksek=True, loudnorm=True)
    assert cmd[cmd.index("-c:v") + 1] == "libx265"
    assert cmd[cmd.index("-pix_fmt") + 1] == "yuv420p10le"
    fc = cmd[cmd.index("-filter_complex") + 1]
    assert "loudnorm=I=-14.0:TP=-1.0:LRA=11" in fc


def test_rough_cmd_taslak_eski_davranis():
    cmd = kc.rough_cmd(Path("/x/out.mp4"), 24, (1920, 1080), [_olay()], [])
    assert cmd[cmd.index("-c:v") + 1] == "libx264"
    assert "loudnorm" not in cmd[cmd.index("-filter_complex") + 1]


def test_upscale_tahmini_motora_gore():
    assert kc.upscale_tahmin_sn(100, "realesrgan") < kc.upscale_tahmin_sn(100, "hybrid")
    assert kc.upscale_tahmin_sn(100, "optical") < kc.upscale_tahmin_sn(100, "realesrgan")


# --- oto.py Durak 3 --------------------------------------------------------

def _film(tmp_path, aspect="16:9"):
    film = tmp_path / "ai-master"
    (film / "03_previz").mkdir(parents=True)
    (film / "05_kurgu" / "rough").mkdir(parents=True)
    (film / "05_kurgu" / "rough" / "ai-master_rough_v1.mp4").write_bytes(b"mp4")
    (film / "03_previz" / "shotlist.json").write_text(
        json.dumps({"film": "ai-master", "fps": 24, "aspect_ratio": aspect, "shots": []}), encoding="utf-8")
    return film


def test_durak3_ai_take_upscale_kurgu_master_kullanir(tmp_path, monkeypatch):
    monkeypatch.setattr(oto, "_realesrgan_hazir", lambda: True)
    film = _film(tmp_path)
    plan, src, hedef = oto._durak3_plan(film, "1920x1080")
    adim_id, komut, args = next(p for p in plan if p[0] == "master")  # Faz A: oncesinde renk_baslangic olabilir
    assert (adim_id, komut) == ("master", "kurgu")
    assert args[:3] == [str(film), "--surum", "master"]
    assert args[args.index("--master-boyut") + 1] == "1920x1080"
    assert args[args.index("--motor") + 1] == "realesrgan"
    assert "--upscale-eksik" in args and "--loudnorm" in args
    assert args[args.index("--cikti") + 1] == str(hedef)
    assert hedef.name == "ai-master_1080p_ai_LOOK0.mp4"
    assert not any(k == "bitir" and a[0] == "upscale" for _, k, a in plan)


def test_durak3_realesrgan_yoksa_optik(tmp_path, monkeypatch):
    monkeypatch.setattr(oto, "_realesrgan_hazir", lambda: False)
    plan, _, hedef = oto._durak3_plan(_film(tmp_path), "1920x1080")
    args = next(p for p in plan if p[0] == "master")[2]
    assert args[args.index("--motor") + 1] == "optical"
    assert hedef.name == "ai-master_1080p_optical_LOOK0.mp4"


def test_durak3_1440p_ve_dikey_esleme(tmp_path, monkeypatch):
    monkeypatch.setattr(oto, "_realesrgan_hazir", lambda: True)
    assert "2560x1440" in oto.BOYUT_SECENEK and "1440x2560" in oto.BOYUT_SECENEK
    plan, _, hedef = oto._durak3_plan(_film(tmp_path, "9:16"), "2560x1440")
    args = next(p for p in plan if p[0] == "master")[2]
    assert args[args.index("--master-boyut") + 1] == "1440x2560"
    assert hedef.name == "ai-master_1440p_ai_LOOK0.mp4"

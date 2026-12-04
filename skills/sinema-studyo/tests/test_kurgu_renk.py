"""kurgu_cikar --renk: ic renkli master ikinci kurgu gecisi (her klibe kendi LUT'u); temiz master degismez."""
import json
import shutil
import subprocess
import sys

import pytest

import _kapi
import _renk
import color
import kurgu_cikar as kc

FFMPEG = shutil.which("ffmpeg") or "/opt/homebrew/bin/ffmpeg"


def _olay(yol="a.mp4", **ek):
    return {"yol": yol, "giris": 0, "cikis": 24, "meta": {"kare": 24, "w": 1920, "h": 1080, "ses": False}, **ek}


def _filtre(cmd):
    return cmd[cmd.index("-filter_complex") + 1]


def test_renksiz_komut_degismez(tmp_path):
    eski = kc.rough_cmd(tmp_path / "m.mp4", 24, (1920, 1080), [_olay()], yuksek=True, codec="hevc10")
    assert "lut3d" not in _filtre(eski)
    ayni = kc.rough_cmd(tmp_path / "m.mp4", 24, (1920, 1080), [_olay(renk_vf=None)], yuksek=True, codec="hevc10")
    assert eski == ayni


def test_xfade_her_klip_kendi_lutu(tmp_path):
    olaylar = [_olay("a.mp4", renk_vf="lut3d=file='A.cube'"),
               _olay("b.mp4", renk_vf="lut3d=file='B.cube',eq=gamma=1.1", gecis="dissolve", gecis_sn=0.5)]
    f = _filtre(kc.rough_cmd(tmp_path / "m.mp4", 24, (1920, 1080), olaylar, yuksek=True, codec="hevc10"))
    zincir = {z.split("[v")[-1].rstrip("]"): z for z in f.split(";") if z.startswith("[") and z.endswith(tuple(f"[v{i}]" for i in range(2)))}
    assert "A.cube" in zincir["0"] and "B.cube" not in zincir["0"]
    assert "B.cube" in zincir["1"] and "eq=gamma=1.1" in zincir["1"]
    assert "xfade" in f
    assert zincir["0"].index("lut3d") < zincir["0"].index("format=")


def test_overlay_klipte_lut_tabanda(tmp_path):
    ov = {"tur": "png", "yol": tmp_path / "o.png", "desen": "o.png", "baslangic": 0, "kare_sayisi": 1}
    f = _filtre(kc.rough_cmd(tmp_path / "m.mp4", 24, (1920, 1080), [_olay(renk_vf="lut3d=file='A.cube'", overlay=ov)],
                             yuksek=True, codec="hevc10"))
    taban = next(z for z in f.split(";") if z.endswith("[vb0]"))
    assert "lut3d=file='A.cube'" in taban
    assert "lut3d" not in next(z for z in f.split(";") if z.endswith("[vo0]"))


def _film(tmp_path, sahneler=(1, 2)):
    f = tmp_path / "renkli"
    (f / "04_cekim" / "takes").mkdir(parents=True)
    up = f / "08_teslim" / kc.upscale_klasoru(1920, 1080, "optical")
    up.mkdir(parents=True)
    klipler, shots = [], []
    for i, sc in enumerate(sahneler, 1):
        sid = f"sc0{sc}_sh0{i}"
        for kok in (f / "04_cekim" / "takes", up):
            (kok / f"t{i}.mp4").write_bytes(b"x")
        klipler.append({"shot": sid, "take": f"04_cekim/takes/t{i}.mp4"})
        shots.append({"id": sid, "scene": sc})
    (f / "03_previz").mkdir(parents=True)
    (f / "03_previz" / "shotlist.json").write_text(json.dumps({"fps": 24, "shots": shots}), encoding="utf-8")
    (f / "05_kurgu").mkdir(parents=True)
    (f / "05_kurgu" / "edit.json").write_text(json.dumps({"fps": 24, "cozunurluk": [1920, 1080], "klipler": klipler}),
                                              encoding="utf-8")
    (f / "07_renk" / "luts").mkdir(parents=True)
    return f


def _calistir(monkeypatch, argv):
    kayit = {}

    def render(cikti, fps, coz, olaylar, sesler=(), klip_db=0.0, yuksek=False, loudnorm=False, codec=None):
        kayit.update(cikti=cikti, olaylar=olaylar)

    monkeypatch.setattr(kc, "probe", lambda y: {"kare": 24, "w": 1920, "h": 1080, "ses": False})
    monkeypatch.setattr(kc, "rough_render", render)
    monkeypatch.setattr(kc._miks_kaynak, "yaz", lambda *a, **k: None)
    monkeypatch.setattr(_kapi, "uygula", lambda *a, **k: None)
    monkeypatch.setattr(sys, "argv", ["kurgu_cikar.py", *argv])
    kc.main()
    return kayit


MASTER = ["--surum", "master", "--master-boyut", "1920x1080", "--motor", "optical"]


def test_renk_katmani_bos_hata(monkeypatch, tmp_path, capsys):
    film = _film(tmp_path)
    for grade in (None, {"default": {"strength": 0.5}}):
        if grade is not None:
            _renk.yaz(film, grade)
        with pytest.raises(SystemExit):
            _calistir(monkeypatch, [str(film), *MASTER, "--renk"])
        assert _renk.BOS_KATMAN_MESAJI in capsys.readouterr().err


def test_renk_yalniz_master(monkeypatch, tmp_path):
    with pytest.raises(SystemExit) as e:
        _calistir(monkeypatch, [str(_film(tmp_path)), "--renk"])
    assert e.value.code == 2


def test_cikti_look0_adi_reddedilir(monkeypatch, tmp_path):
    film = _film(tmp_path)
    color.lut_yaz(film / "07_renk" / "luts" / "a.cube", "neutral", {}, size=2)
    _renk.yaz(film, {"default": {"lut": "a.cube"}})
    with pytest.raises(SystemExit):
        _calistir(monkeypatch, [str(film), *MASTER, "--renk", "--cikti", "08_teslim/masters/x_1080p_optical_LOOK0.mp4"])


def test_renk_olaylari_coz_ve_adlandirma(monkeypatch, tmp_path):
    film = _film(tmp_path)
    color.lut_yaz(film / "07_renk" / "luts" / "a.cube", "neutral", {}, size=2)
    color.lut_yaz(film / "07_renk" / "luts" / "gece.cube", "cool_night", {}, size=2)
    _renk.yaz(film, {"default": {"lut": "a.cube", "strength": 0.5}, "scenes": {"2": {"lut": "gece.cube", "strength": 1.0}},
                     "shots": {"zz_kayitsiz": {"extra": "eq=gamma=1.2"}}})
    k = _calistir(monkeypatch, [str(film), *MASTER, "--renk"])
    vf0, vf1 = (o["renk_vf"] for o in k["olaylar"])
    assert ".onbellek/a_s0p5000_" in vf0 and "interp=tetrahedral" in vf0
    assert "gece.cube" in vf1 and ".onbellek" not in vf1
    assert "_RENK" in k["cikti"].name and "LOOK0" not in k["cikti"].name
    temiz = _calistir(monkeypatch, [str(film), *MASTER])
    assert "_RENK" not in temiz["cikti"].name
    assert all(not o.get("renk_vf") for o in temiz["olaylar"])


@pytest.mark.ffmpeg_gerekli
def test_gercek_ffmpeg_xfade_renkli_render(tmp_path):
    lut = tmp_path / "a.cube"
    color.lut_yaz(lut, "teal_orange", {}, size=5)
    olaylar = []
    for i, renk in enumerate(("red", "blue")):
        yol = tmp_path / f"k{i}.mp4"
        subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c={renk}:s=64x36:d=1:r=8",
                        "-pix_fmt", "yuv420p", str(yol)], check=True)
        olaylar.append({"yol": yol, "giris": 0, "cikis": 8, "meta": {"kare": 8, "w": 64, "h": 36, "ses": False},
                        "renk_vf": kc.renk_filtresi(lut, "eq=gamma=1.05" if i else ""),
                        **({"gecis": "dissolve", "gecis_sn": 0.25} if i else {})})
    cmd = kc.rough_cmd(tmp_path / "m.mp4", 8, (64, 36), olaylar, yuksek=True, codec="hevc10")
    r = subprocess.run([FFMPEG if c == "ffmpeg" else c for c in cmd], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-800:]
    assert (tmp_path / "m.mp4").stat().st_size > 0


def test_renk_dry_run_onbellek_yazmaz(monkeypatch, tmp_path):
    """M1: kurgu --renk --dry-run .onbellek'e LUT yazmaz."""
    film = _film(tmp_path)
    color.lut_yaz(film / "07_renk" / "luts" / "a.cube", "neutral", {}, size=2)
    _renk.yaz(film, {"default": {"lut": "a.cube", "strength": 0.5}})
    _calistir(monkeypatch, [str(film), *MASTER, "--renk", "--dry-run"])
    assert not (film / "07_renk" / "luts" / ".onbellek").exists()


def test_renk_filtresi_tirnakli_yol_hata():
    """I2: yol tek tirnak iceriyorsa lut3d metni kurulmaz (filtre enjeksiyonu yok)."""
    with pytest.raises(SystemExit):
        kc.renk_filtresi("/film/a'b.cube")
    assert kc.renk_filtresi("/f/x y.cube", "eq=gamma=1.1") == "lut3d=file='/f/x y.cube':interp=tetrahedral,eq=gamma=1.1"


def _sabit_cube(yol, rgb):
    yol.write_text("LUT_3D_SIZE 2\n" + "\n".join(" ".join(map(str, rgb)) for _ in range(8)) + "\n", encoding="utf-8")
    return yol


def _ortalama_rgb(video, t):
    r = subprocess.run([FFMPEG, "-v", "error", "-ss", str(t), "-i", str(video), "-frames:v", "1", "-vf", "scale=1:1:flags=area",
                        "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True)
    return tuple(r.stdout[:3])


def _klipler(tmp_path, renkler, sure=1):
    out = []
    for i, renk in enumerate(renkler):
        yol = tmp_path / f"p{i}.mp4"
        subprocess.run([FFMPEG, "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c={renk}:s=64x36:d={sure}:r=8",
                        "-pix_fmt", "yuv420p", "-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709",
                        str(yol)], check=True)
        out.append(yol)
    return out


@pytest.mark.ffmpeg_gerekli
def test_gercek_render_her_klip_kendi_lutu_piksel(tmp_path):
    """M14: iki klip farkli sabit LUT; xfade'li render'da ilk kare yesil, son kare macenta."""
    yesil, macenta = _sabit_cube(tmp_path / "y.cube", (0, 1, 0)), _sabit_cube(tmp_path / "m.cube", (1, 0, 1))
    k0, k1 = _klipler(tmp_path, ("gray", "gray"))
    olaylar = [{"yol": k0, "giris": 0, "cikis": 8, "meta": {"kare": 8, "w": 64, "h": 36, "ses": False},
                "renk_vf": kc.renk_filtresi(yesil)},
               {"yol": k1, "giris": 0, "cikis": 8, "meta": {"kare": 8, "w": 64, "h": 36, "ses": False},
                "renk_vf": kc.renk_filtresi(macenta), "gecis": "dissolve", "gecis_sn": 0.25}]
    cikti = tmp_path / "m.mp4"
    cmd = kc.rough_cmd(cikti, 8, (64, 36), olaylar, yuksek=True, codec="h264")
    subprocess.run([FFMPEG if c == "ffmpeg" else c for c in cmd], check=True, capture_output=True)
    r, g, b = _ortalama_rgb(cikti, 0.0)
    assert g > 200 and r < 60 and b < 60
    r, g, b = _ortalama_rgb(cikti, 1.6)
    assert r > 200 and b > 200 and g < 60


@pytest.mark.ffmpeg_gerekli
def test_ozdeslik_lut_renk_matrisini_korur(tmp_path):
    """M14: ozdeslik LUT'u ile renkli render, temiz render ile ayni ortalama rengi verir (bt709/tv korunur)."""
    ozd = tmp_path / "oz.cube"
    color.lut_yaz(ozd, "neutral", {}, size=17)
    (k0,) = _klipler(tmp_path, ("0x8a5a3c",))
    olay = {"yol": k0, "giris": 0, "cikis": 8, "meta": {"kare": 8, "w": 64, "h": 36, "ses": False}}
    temiz, renkli = tmp_path / "t.mp4", tmp_path / "r.mp4"
    for cikti, ek in ((temiz, {}), (renkli, {"renk_vf": kc.renk_filtresi(ozd)})):
        cmd = kc.rough_cmd(cikti, 8, (64, 36), [{**olay, **ek}], yuksek=True, codec="h264")
        subprocess.run([FFMPEG if c == "ffmpeg" else c for c in cmd], check=True, capture_output=True)
    a, b = _ortalama_rgb(temiz, 0.5), _ortalama_rgb(renkli, 0.5)
    assert all(abs(x - y) <= 3 for x, y in zip(a, b)), (a, b)

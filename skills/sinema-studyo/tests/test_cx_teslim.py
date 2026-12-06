"""CX-1 (Paket CX / Dilim 1): Gecersiz master paketleme engeli ve ortak medya dogrulamasi.

Tum testler yalniz tmp_path uzerinde calisir; canli Filmler/, GPU veya MLX-Serve kullanmaz.
"""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _uretim_kapilari  # noqa: E402
import teslim  # noqa: E402


def _ffmpeg_bin() -> str:
    hb = Path("/opt/homebrew/bin/ffmpeg")
    return str(hb) if hb.is_file() else "ffmpeg"


@pytest.fixture(scope="module")
def ornek_medya(tmp_path_factory):
    """Tek seferde minimal gercek FFmpeg master ornekleri uretir (hevc10, prores, h264, sessiz)."""
    kok = tmp_path_factory.mktemp("cx_teslim_medya")
    wav = kok / "ses.wav"
    ff = _ffmpeg_bin()
    subprocess.run(
        [ff, "-v", "error", "-y", "-f", "lavfi", "-i", "sine=frequency=440:duration=0.5", "-ar", "48000", str(wav)],
        check=True,
    )

    def uret(ad: str, v_opts: list[str], a_opts: list[str]) -> Path:
        hedef = kok / ad
        cmd = [ff, "-v", "error", "-y", "-f", "lavfi", "-i", "color=size=64x64:rate=4:duration=0.5"]
        if a_opts != ["-an"]:
            cmd += ["-i", str(wav)]
        cmd += [*v_opts, *a_opts, str(hedef)]
        subprocess.run(cmd, check=True)
        return hedef

    return {
        "hevc10": uret(
            "hevc10.mp4",
            ["-c:v", "libx265", "-pix_fmt", "yuv420p10le", "-tag:v", "hvc1", "-x265-params", "log-level=error:pools=1"],
            ["-c:a", "aac"],
        ),
        "prores": uret(
            "prores.mov",
            ["-c:v", "prores_ks", "-profile:v", "3", "-pix_fmt", "yuv422p10le"],
            ["-c:a", "pcm_s24le"],
        ),
        "h264": uret(
            "h264.mp4",
            ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart"],
            ["-c:a", "aac"],
        ),
        "sessiz_hevc10": uret(
            "sessiz.mp4",
            ["-c:v", "libx265", "-pix_fmt", "yuv420p10le", "-tag:v", "hvc1", "-x265-params", "log-level=error:pools=1"],
            ["-an"],
        ),
        "sessiz_h264": uret(
            "sessiz_h264.mp4",
            ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-movflags", "+faststart"],
            ["-an"],
        ),
        "hev1": uret(
            "hev1.mp4",
            ["-c:v", "libx265", "-pix_fmt", "yuv420p10le", "-tag:v", "hev1", "-x265-params", "log-level=error:pools=1"],
            ["-c:a", "aac"],
        ),
    }


def _baz_film(tmp_path: Path, ad: str = "cx-film") -> Path:
    film = tmp_path / ad
    (film / "03_previz").mkdir(parents=True, exist_ok=True)
    (film / "08_teslim" / "masters").mkdir(parents=True, exist_ok=True)
    (film / "03_previz" / "shotlist.json").write_text(
        json.dumps({"film": ad, "territory": ["TR"], "h3_lisans_kabul": True, "shots": [{"id": "sc01_sh01", "engine": "kod"}]}),
        encoding="utf-8",
    )
    (film / "08_teslim" / "rights.json").write_text("{}", encoding="utf-8")
    (film / "08_teslim" / "LICENSE_REPORT.md").write_text(
        "# Lisans\n- Kritik lisans engeli gorulmedi.\n",
        encoding="utf-8",
    )
    return film


def _kopyala(kaynak: Path, hedef: Path) -> Path:
    hedef.parent.mkdir(parents=True, exist_ok=True)
    hedef.write_bytes(kaynak.read_bytes())
    return hedef


def _sahte_ffprobe(payload: dict):
    def _run(cmd, *args, **kwargs):
        return subprocess.CompletedProcess(cmd, 0, stdout=json.dumps(payload), stderr="")
    return _run


def test_sifir_bayt_master_liste_hazir_false_ve_paket_red(tmp_path, capsys):
    film = _baz_film(tmp_path, "sifir-bayt")
    (film / "08_teslim" / "masters" / "sifir-bayt_1080p_ai_LOOK0.mp4").write_bytes(b"")

    durum = teslim.liste(film)
    assert durum["hazir"] is False
    assert any("0 bayt" in e.lower() or "bos" in e.lower() for e in durum["engeller"]), durum["engeller"]

    with pytest.raises(SystemExit) as exc:
        teslim.paket(film, [], tarih="2026-12-06")
    assert exc.value.code == teslim.KOD_GECERSIZ_MASTER
    assert "master" in capsys.readouterr().err.lower()
    assert not (film / "08_teslim" / "paket-2026-12-06").exists()


def test_bozuk_mp4_liste_hazir_false_ve_paket_red(tmp_path, capsys):
    film = _baz_film(tmp_path, "bozuk-mp4")
    (film / "08_teslim" / "masters" / "bozuk-mp4_1080p_ai_LOOK0.mp4").write_bytes(b"not-a-real-mp4-header")

    durum = teslim.liste(film)
    assert durum["hazir"] is False
    assert any("ffprobe" in e.lower() for e in durum["engeller"]), durum["engeller"]

    with pytest.raises(SystemExit) as exc:
        teslim.paket(film, [], tarih="2026-12-06")
    assert exc.value.code == teslim.KOD_GECERSIZ_MASTER
    assert "ffprobe" in capsys.readouterr().err.lower()
    assert not (film / "08_teslim" / "paket-2026-12-06").exists()


def test_eksik_sesli_video_reddedilir(tmp_path, ornek_medya, capsys):
    film = _baz_film(tmp_path, "sessiz-film")
    _kopyala(ornek_medya["sessiz_hevc10"], film / "08_teslim" / "masters" / "sessiz-film_1080p_ai_LOOK0.mp4")

    durum = teslim.liste(film)
    assert durum["hazir"] is False
    assert any("ses" in e.lower() for e in durum["engeller"]), durum["engeller"]

    with pytest.raises(SystemExit) as exc:
        teslim.paket(film, [], tarih="2026-12-06")
    assert exc.value.code == teslim.KOD_GECERSIZ_MASTER
    assert "ses" in capsys.readouterr().err.lower()
    assert not (film / "08_teslim" / "paket-2026-12-06").exists()


def test_yalniz_kapak_resmi_attached_pic_reddedilir(tmp_path, monkeypatch, capsys):
    film = _baz_film(tmp_path, "kapak-resmi")
    (film / "08_teslim" / "masters" / "kapak-resmi_1080p_ai_LOOK0.mp4").write_bytes(b"fake-container-bytes")

    payload = {
        "streams": [
            {
                "codec_type": "video",
                "codec_name": "hevc",
                "codec_tag_string": "hvc1",
                "pix_fmt": "yuv420p10le",
                "duration": "5.0",
                "disposition": {"attached_pic": 1},
            },
            {
                "codec_type": "audio",
                "codec_name": "aac",
                "duration": "5.0",
                "disposition": {"attached_pic": 0},
            },
        ],
        "format": {"duration": "5.0"},
    }
    monkeypatch.setattr(_uretim_kapilari.subprocess, "run", _sahte_ffprobe(payload))

    durum = teslim.liste(film)
    assert durum["hazir"] is False
    assert any("video" in e.lower() or "kapak" in e.lower() for e in durum["engeller"]), durum["engeller"]

    with pytest.raises(SystemExit) as exc:
        teslim.paket(film, [], tarih="2026-12-06")
    assert exc.value.code == teslim.KOD_GECERSIZ_MASTER
    assert "video" in capsys.readouterr().err.lower()
    assert not (film / "08_teslim" / "paket-2026-12-06").exists()


@pytest.mark.parametrize(
    "v_dur, f_dur",
    [
        ("0", "0"),
        ("0", "5.0"),
        ("-1.5", "5.0"),
        ("N/A", "N/A"),
        (None, None),
        (None, "0.0"),
    ],
)
def test_sifir_veya_eksik_sure_reddedilir(tmp_path, monkeypatch, v_dur, f_dur):
    film = _baz_film(tmp_path, "suresiz")
    hedef = film / "08_teslim" / "masters" / "suresiz_1080p_ai_LOOK0.mp4"
    hedef.write_bytes(b"fake-container-bytes")

    v_stream = {
        "codec_type": "video",
        "codec_name": "hevc",
        "codec_tag_string": "hvc1",
        "pix_fmt": "yuv420p10le",
        "disposition": {"attached_pic": 0},
    }
    if v_dur is not None:
        v_stream["duration"] = v_dur
    fmt = {} if f_dur is None else {"duration": f_dur}
    payload = {
        "streams": [v_stream, {"codec_type": "audio", "codec_name": "aac", "disposition": {"attached_pic": 0}}],
        "format": fmt,
    }
    monkeypatch.setattr(_uretim_kapilari.subprocess, "run", _sahte_ffprobe(payload))

    durum = teslim.liste(film)
    assert durum["hazir"] is False
    assert any("sure" in e.lower() for e in durum["engeller"]), durum["engeller"]

    with pytest.raises(SystemExit) as exc:
        teslim.paket(film, [], tarih="2026-12-06")
    assert exc.value.code == teslim.KOD_GECERSIZ_MASTER
    assert not (film / "08_teslim" / "paket-2026-12-06").exists()


@pytest.mark.parametrize(
    "hata_nesnesi, beklenen_kelime",
    [
        (FileNotFoundError("ffprobe"), "ffprobe"),
        (subprocess.TimeoutExpired(cmd="ffprobe", timeout=10), "zaman asim"),
    ],
)
def test_ffprobe_yoksa_veya_zaman_asimi_acik_hata(tmp_path, monkeypatch, hata_nesnesi, beklenen_kelime):
    film = _baz_film(tmp_path, "ffprobe-hata")
    (film / "08_teslim" / "masters" / "ffprobe-hata_1080p_ai_LOOK0.mp4").write_bytes(b"fake-bytes")

    def _patla(*args, **kwargs):
        assert kwargs.get("timeout") and kwargs["timeout"] > 0
        raise hata_nesnesi

    monkeypatch.setattr(_uretim_kapilari.subprocess, "run", _patla)

    durum = teslim.liste(film)
    assert durum["hazir"] is False
    assert any(beklenen_kelime in e.lower() for e in durum["engeller"]), durum["engeller"]

    with pytest.raises(SystemExit) as exc:
        teslim.paket(film, [], tarih="2026-12-06")
    assert exc.value.code == teslim.KOD_GECERSIZ_MASTER
    assert not (film / "08_teslim" / "paket-2026-12-06").exists()


def test_acik_master_gecerli_ikinci_aday_bozuk_varsayilani_asar(tmp_path, ornek_medya):
    film = _baz_film(tmp_path, "ikinci-gecerli")
    # Varsayilan onerilen (2160p _RENK) bozuk/0 bayt; ikinci aday (1080p _LOOK0) gecerli
    (film / "08_teslim" / "masters" / "ikinci-gecerli_2160p_ai_RENK.mp4").write_bytes(b"")
    gecerli_rel = "08_teslim/masters/ikinci-gecerli_1080p_ai_LOOK0.mp4"
    _kopyala(ornek_medya["hevc10"], film / gecerli_rel)

    varsayilan = teslim.liste(film)
    assert varsayilan["master_onerilen"] == "08_teslim/masters/ikinci-gecerli_2160p_ai_RENK.mp4"
    assert varsayilan["hazir"] is False
    with pytest.raises(SystemExit) as exc:
        teslim.paket(film, [], tarih="2026-12-06")
    assert exc.value.code == teslim.KOD_GECERSIZ_MASTER
    assert not (film / "08_teslim" / "paket-2026-12-06").exists()

    # Acik --master ile gecerli ikinci aday hem liste hem pakette gecer
    acik = teslim.liste(film, master=gecerli_rel)
    assert acik["hazir"] is True
    assert acik["engeller"] == []
    assert acik["master_secilen"] == gecerli_rel

    sonuc = teslim.paket(film, [], tarih="2026-12-06", master=gecerli_rel)
    assert sonuc["master"] == gecerli_rel
    manifest = json.loads((film / sonuc["paket"] / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["master"] == gecerli_rel
    assert (film / sonuc["paket"] / "master" / Path(gecerli_rel).name).is_file()


def test_acik_master_bozuk_ikinci_aday_gecerli_varsayilana_ragmen_reddedilir(tmp_path, ornek_medya, capsys):
    film = _baz_film(tmp_path, "ikinci-bozuk")
    # Varsayilan onerilen (2160p _RENK) gecerli; ikinci aday (1080p _LOOK0) sessiz/bozuk
    _kopyala(ornek_medya["hevc10"], film / "08_teslim" / "masters" / "ikinci-bozuk_2160p_ai_RENK.mp4")
    bozuk_rel = "08_teslim/masters/ikinci-bozuk_1080p_ai_LOOK0.mp4"
    _kopyala(ornek_medya["sessiz_hevc10"], film / bozuk_rel)

    assert teslim.liste(film)["hazir"] is True

    acik = teslim.liste(film, master=bozuk_rel)
    assert acik["hazir"] is False
    assert any(bozuk_rel in e and "ses" in e.lower() for e in acik["engeller"]), acik["engeller"]

    # CLI liste --master de ayni sonucu verir
    teslim.main(["liste", str(film), "--master", bozuk_rel, "--json"])
    cli_cikti = json.loads(capsys.readouterr().out)
    assert cli_cikti["hazir"] is False
    assert any(bozuk_rel in e for e in cli_cikti["engeller"])

    with pytest.raises(SystemExit) as exc:
        teslim.paket(film, [], tarih="2026-12-06", master=bozuk_rel)
    assert exc.value.code == teslim.KOD_GECERSIZ_MASTER
    assert bozuk_rel in capsys.readouterr().err
    assert not (film / "08_teslim" / "paket-2026-12-06").exists()


@pytest.mark.parametrize(
    "profil, dosya_adi, medya_anahtari",
    [
        ("hevc10", "pilot-hevc_2160p_ai_LOOK0.mp4", "hevc10"),
        ("prores", "pilot-prores_2160p_ai_prores_LOOK0.mov", "prores"),
        ("h264", "pilot-h264_2160p_ai_h264_LOOK0.mp4", "h264"),
    ],
)
def test_pilot_profilleri_hevc10_prores_h264_kabul_edilir(tmp_path, ornek_medya, profil, dosya_adi, medya_anahtari):
    film = _baz_film(tmp_path, f"pilot-{profil}")
    hedef = _kopyala(ornek_medya[medya_anahtari], film / "08_teslim" / "masters" / dosya_adi)

    assert _uretim_kapilari.master_dogrula(hedef, film=film) is None
    assert _uretim_kapilari._master_sorunu(hedef) is None

    durum = teslim.liste(film)
    assert durum["hazir"] is True, durum["engeller"]
    assert durum["engeller"] == []

    sonuc = teslim.paket(film, [], tarih="2026-12-06")
    assert sonuc["master"] == f"08_teslim/masters/{dosya_adi}"

    rapor = _uretim_kapilari.dort_kapi_raporu(film)
    teslim_m = next(m for m in rapor["editorial_gate"]["maddeler"] if m["id"] == "teslim_master")
    assert teslim_m["durum"] == "ok", teslim_m


def test_pilot_json_secimi_ve_profil_uyumsuzlugu(tmp_path, ornek_medya):
    # 1. pilot.json teslim.codec == "h264" iken isimsiz .mp4 h264 + onizleme hevc10 ikisi de kabul
    film_h264 = _baz_film(tmp_path, "pilot-json-h264")
    (film_h264 / "pilot.json").write_text(
        json.dumps({"teslim": {"codec": "h264", "boyut": "1920x1080"}}),
        encoding="utf-8",
    )
    h264_yol = _kopyala(ornek_medya["h264"], film_h264 / "08_teslim" / "masters" / "pilot-json-h264_1080p_ai_RENK.mp4")
    onizleme_yol = _kopyala(ornek_medya["hevc10"], film_h264 / "08_teslim" / "masters" / "pilot-json-h264_1080p_ai_LOOK0.mp4")
    assert _uretim_kapilari.master_dogrula(h264_yol, film=film_h264) is None
    assert _uretim_kapilari.master_dogrula(onizleme_yol, film=film_h264) is None
    assert teslim.liste(film_h264)["hazir"] is True

    # 2. pilot.json yoksa ve adinda _h264 yoksa duz .mp4 icindeki h264 reddedilir (HEVC 10-bit beklenir)
    film_strict = _baz_film(tmp_path, "strict-hevc")
    strict_yol = _kopyala(ornek_medya["h264"], film_strict / "08_teslim" / "masters" / "strict-hevc_master.mp4")
    sorun = _uretim_kapilari.master_dogrula(strict_yol, film=film_strict)
    assert sorun is not None and "hevc" in sorun.lower()
    assert teslim.liste(film_strict)["hazir"] is False

    # 3. _prores adli .mp4 (yanlis uzanti) veya _prores adli .mov icinde h264 -> red
    yanlis_uzanti = _kopyala(ornek_medya["h264"], film_strict / "08_teslim" / "masters" / "strict-hevc_2160p_ai_prores_LOOK0.mp4")
    assert _uretim_kapilari.master_dogrula(yanlis_uzanti, film=film_strict) is not None
    yanlis_kodek = _kopyala(ornek_medya["h264"], film_strict / "08_teslim" / "masters" / "strict-hevc_2160p_ai_prores_LOOK0.mov")
    sorun_pr = _uretim_kapilari.master_dogrula(yanlis_kodek, film=film_strict)
    assert sorun_pr is not None and "prores" in sorun_pr.lower()

    # 4. HEVC 10-bit profilinde hev1 etiketi reddedilir
    hev1_yol = _kopyala(ornek_medya["hev1"], film_strict / "08_teslim" / "masters" / "strict-hevc_2160p_ai_LOOK0.mp4")
    sorun_hev1 = _uretim_kapilari.master_dogrula(hev1_yol, film=film_strict)
    assert sorun_hev1 is not None and "hvc1" in sorun_hev1.lower()


def test_mdat_kesik_faststart_mp4_liste_ve_paket_reddedilir(tmp_path, ornek_medya, capsys):
    """+faststart H.264/AAC MP4 mdat basinda kesilince moov header gecerli gorunse de reddedilir."""
    ham = ornek_medya["h264"].read_bytes()
    mdat_konum = ham.find(b"mdat")
    assert mdat_konum > 0, "ornek +faststart MP4 icinde mdat kutusu bulunamadi"

    film = _baz_film(tmp_path, "mdat-kesik")
    # _h264 profiliyle adlandirilir ki red sebebi codec degil gercek medya/paket dogrulamasi olsun
    kesik_yol = film / "08_teslim" / "masters" / "mdat-kesik_1080p_ai_h264_LOOK0.mp4"
    kesik_yol.write_bytes(ham[: mdat_konum + 4])

    medya = _uretim_kapilari.video_medya_dogrula(kesik_yol, ses_gerekli=True, kare_sayisi_gerekli=False)
    assert medya["gecerli"] is False
    assert medya["hata"]
    assert medya["stderr"]

    sayim = _uretim_kapilari.video_medya_dogrula(kesik_yol, ses_gerekli=False, kare_sayisi_gerekli=True)
    assert sayim["gecerli"] is False
    assert sayim["kare_sayisi"] is None
    assert sayim["stderr"]

    durum = teslim.liste(film)
    assert durum["hazir"] is False
    assert durum["engeller"]

    with pytest.raises(SystemExit) as exc:
        teslim.paket(film, [], tarih="2026-12-06")
    assert exc.value.code == teslim.KOD_GECERSIZ_MASTER
    assert "master" in capsys.readouterr().err.lower()
    assert not (film / "08_teslim" / "paket-2026-12-06").exists()


def test_mdat_sifirlanmis_faststart_mp4_reddedilir(tmp_path, ornek_medya):
    """Ayni dosya boyutunda ama mdat govdesi sifirlanmis +faststart MP4 bounded decode ile reddedilir."""
    ham = ornek_medya["h264"].read_bytes()
    mdat_konum = ham.find(b"mdat")
    assert mdat_konum > 0

    film = _baz_film(tmp_path, "mdat-sifir")
    bozuk_yol = film / "08_teslim" / "masters" / "mdat-sifir_1080p_ai_h264_LOOK0.mp4"
    bozuk_yol.write_bytes(ham[: mdat_konum + 4] + b"\x00" * (len(ham) - (mdat_konum + 4)))

    medya = _uretim_kapilari.video_medya_dogrula(bozuk_yol, ses_gerekli=True)
    assert medya["gecerli"] is False
    assert teslim.liste(film)["hazir"] is False
    with pytest.raises(SystemExit) as exc:
        teslim.paket(film, [], tarih="2026-12-06")
    assert exc.value.code == teslim.KOD_GECERSIZ_MASTER
    assert not (film / "08_teslim" / "paket-2026-12-06").exists()


def test_video_medya_dogrula_sozlesmesi_ve_kare_sayisi(tmp_path, ornek_medya, monkeypatch):
    """Ortak video_medya_dogrula imza, donus anahtarlari, kare sayisi, stderr ve 0-kare reddi."""
    beklenen_anahtarlar = {"gecerli", "hata", "sure", "kare_sayisi", "video_akisi", "ses_akisi", "stderr"}

    # 1. Gecerli sesli video (sinirli dogrulama)
    s1 = _uretim_kapilari.video_medya_dogrula(ornek_medya["hevc10"], ses_gerekli=True, kare_sayisi_gerekli=False)
    assert set(s1.keys()) == beklenen_anahtarlar
    assert s1["gecerli"] is True and s1["hata"] is None
    assert s1["sure"] > 0 and s1["kare_sayisi"] is None
    assert s1["video_akisi"]["codec_name"] == "hevc" and s1["ses_akisi"]["codec_name"] == "aac"
    assert s1["stderr"] == ""

    # 2. Gecerli sessiz video (ses_gerekli=False + kare_sayisi_gerekli=True -> CX-4 yolu)
    s2 = _uretim_kapilari.video_medya_dogrula(ornek_medya["sessiz_h264"], ses_gerekli=False, kare_sayisi_gerekli=True)
    assert set(s2.keys()) == beklenen_anahtarlar
    assert s2["gecerli"] is True and s2["hata"] is None
    assert s2["sure"] > 0 and isinstance(s2["kare_sayisi"], int) and s2["kare_sayisi"] >= 2
    assert s2["ses_akisi"] is None and s2["stderr"] == ""

    # 3. Sessiz video ses_gerekli=True ile reddedilir
    s3 = _uretim_kapilari.video_medya_dogrula(ornek_medya["sessiz_h264"], ses_gerekli=True)
    assert s3["gecerli"] is False and "ses" in (s3["hata"] or "").lower()

    # 4. rc=0 olsa bile ffprobe -v error stderr bos degilse gecerli=False
    sahte_dosya = tmp_path / "sahte_stderr.mp4"
    sahte_dosya.write_bytes(b"sahte")
    monkeypatch.setattr(
        _uretim_kapilari.subprocess,
        "run",
        lambda cmd, *a, **kw: subprocess.CompletedProcess(
            cmd,
            0,
            stdout=json.dumps({
                "streams": [
                    {"index": 0, "codec_type": "video", "codec_name": "h264", "duration": "1.0", "disposition": {"attached_pic": 0}},
                    {"index": 1, "codec_type": "audio", "codec_name": "aac", "duration": "1.0", "disposition": {"attached_pic": 0}},
                ],
                "format": {"duration": "1.0"},
                "frames": [{"stream_index": 0, "media_type": "video"}, {"stream_index": 1, "media_type": "audio"}],
            }),
            stderr="[mov,mp4] stream 0: partial file\n",
        ),
    )
    s4 = _uretim_kapilari.video_medya_dogrula(sahte_dosya, ses_gerekli=True)
    assert s4["gecerli"] is False
    assert "partial file" in s4["stderr"]
    assert "partial file" in (s4["hata"] or "")

    # 5. rc=0 ve stderr bos olsa bile 0 gercek video karesi/paketi donerse gecerli=False
    monkeypatch.setattr(
        _uretim_kapilari.subprocess,
        "run",
        lambda cmd, *a, **kw: subprocess.CompletedProcess(
            cmd,
            0,
            stdout=json.dumps({
                "streams": [
                    {"index": 0, "codec_type": "video", "codec_name": "h264", "duration": "1.0", "disposition": {"attached_pic": 0}},
                    {"index": 1, "codec_type": "audio", "codec_name": "aac", "duration": "1.0", "disposition": {"attached_pic": 0}},
                ],
                "format": {"duration": "1.0"},
                "frames": [],
            }),
            stderr="",
        ),
    )
    s5 = _uretim_kapilari.video_medya_dogrula(sahte_dosya, ses_gerekli=True)
    assert s5["gecerli"] is False
    assert "kare" in (s5["hata"] or "").lower() or "paket" in (s5["hata"] or "").lower()

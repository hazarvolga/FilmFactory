"""Harici klibi kesim noktalarindan parcalara bolme: aralik hesabi saf, tespit ve ffmpeg sahtelenebilir."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _sahne_bol  # noqa: E402


def test_araliklar_kesim_noktalarindan_ardisik_parcalar_kurar():
    assert _sahne_bol.araliklar([4.0, 9.5], 12.0) == [(0.0, 4.0), (4.0, 9.5), (9.5, 12.0)]


def test_araliklar_kesim_yoksa_tek_parca_doner():
    assert _sahne_bol.araliklar([], 6.0) == [(0.0, 6.0)]


def test_araliklar_sirasiz_tekrarli_ve_sinir_disi_kesimleri_temizler():
    assert _sahne_bol.araliklar([9.5, 4.0, 4.0, 0.0, 12.0, 15.0, -1.0], 12.0) == [(0.0, 4.0), (4.0, 9.5), (9.5, 12.0)]


def test_araliklar_cok_kisa_parcayi_onceki_parcaya_katar():
    # 4.0-4.2 arasi 0.2 sn: flas / tek kare patlamasi ayri take olmaz.
    assert _sahne_bol.araliklar([4.0, 4.2, 9.0], 12.0, min_sure=0.5) == [(0.0, 4.2), (4.2, 9.0), (9.0, 12.0)]


def test_araliklar_bastaki_kisa_parcayi_sonrakine_katar():
    assert _sahne_bol.araliklar([0.2, 5.0], 10.0, min_sure=0.5) == [(0.0, 5.0), (5.0, 10.0)]


def test_araliklar_sure_sifirsa_bos_doner():
    assert _sahne_bol.araliklar([1.0], 0.0) == []


def test_parca_argv_kare_hassas_keser_ve_sesi_varsa_tasir():
    argv = _sahne_bol.parca_argv("in.mp4", 4.0, 9.5, "out.mp4")
    assert argv[0] == "ffmpeg" and argv[-1] == "out.mp4"
    assert argv.index("-ss") < argv.index("-i")                  # giristen once arama + yeniden kodlama = kare hassas
    assert argv[argv.index("-ss") + 1] == "4.000" and argv[argv.index("-t") + 1] == "5.500"
    assert "0:a?" in argv                                         # ses yoksa hata vermez
    assert "copy" not in argv                                     # akis kopyasi anahtar karede keser, kullanilmaz


def test_bol_parcalari_sirali_adlarla_yazar_ve_ozet_doner(tmp_path):
    calisan = []

    def sahte_ffmpeg(argv):
        calisan.append(argv)
        Path(argv[-1]).write_bytes(b"mp4")

    parcalar = _sahne_bol.bol(tmp_path / "kaynak.mp4", tmp_path / "cikti", tespit=lambda v, e: ([4.0, 9.5], 12.0),
                              calistir=sahte_ffmpeg)
    assert [p["dosya"] for p in parcalar] == ["parca_01.mp4", "parca_02.mp4", "parca_03.mp4"]
    assert [(p["sira"], p["bas"], p["son"], p["sure"]) for p in parcalar] == [(1, 0.0, 4.0, 4.0), (2, 4.0, 9.5, 5.5),
                                                                              (3, 9.5, 12.0, 2.5)]
    assert len(calisan) == 3 and all((tmp_path / "cikti" / p["dosya"]).exists() for p in parcalar)
    assert json.loads((tmp_path / "cikti" / "parcalar.json").read_text(encoding="utf-8"))["parcalar"] == parcalar


def test_bol_tek_sahneli_klipte_tek_parca_uretir(tmp_path):
    parcalar = _sahne_bol.bol(tmp_path / "k.mp4", tmp_path / "c", tespit=lambda v, e: ([], 6.0),
                              calistir=lambda argv: Path(argv[-1]).write_bytes(b"x"))
    assert len(parcalar) == 1 and parcalar[0]["sure"] == 6.0


def test_bol_okunamayan_videoda_anlasilir_hata_verir(tmp_path):
    with pytest.raises(ValueError, match="sure"):
        _sahne_bol.bol(tmp_path / "k.mp4", tmp_path / "c", tespit=lambda v, e: ([], 0.0), calistir=lambda argv: None)


def _iki_sahneli_video(yol):
    """2 sn kirmizi + 2 sn mavi: tam ortada tek sert kesim."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "color=c=red:s=320x180:r=24:d=2",
                        "-f", "lavfi", "-i", "color=c=blue:s=320x180:r=24:d=2", "-filter_complex",
                        "[0:v][1:v]concat=n=2:v=1[v]", "-map", "[v]", "-pix_fmt", "yuv420p", str(yol)],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr


@pytest.mark.skipif(not _sahne_bol.tespit_hazir(), reason="scenedetect kurulu degil")
def test_gercek_tespit_ve_kesim_iki_renkli_videoyu_ortadan_boler(tmp_path):
    video = tmp_path / "iki.mp4"
    _iki_sahneli_video(video)
    parcalar = _sahne_bol.bol(video, tmp_path / "cikti")
    assert len(parcalar) == 2
    assert parcalar[0]["son"] == pytest.approx(2.0, abs=0.05)
    for p in parcalar:
        sure = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of",
                                     "default=nw=1:nk=1", str(tmp_path / "cikti" / p["dosya"])],
                                    capture_output=True, text=True).stdout)
        assert sure == pytest.approx(2.0, abs=0.1)


@pytest.mark.skipif(not _sahne_bol.tespit_hazir(), reason="scenedetect kurulu degil")
def test_kare_split_komutu_json_yazdirir(tmp_path):
    video = tmp_path / "iki.mp4"
    _iki_sahneli_video(video)
    r = subprocess.run([sys.executable, str(SCRIPTS_DIR / "sinema.py"), "kare", "split", str(video), "-o",
                        str(tmp_path / "c")], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert [p["dosya"] for p in json.loads(r.stdout)["parcalar"]] == ["parca_01.mp4", "parca_02.mp4"]

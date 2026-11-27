"""Plan gecislerinde kamera/acı atlamasi: kare benzerligiyle eslesen kesme ve giris noktasi."""
import sys
from pathlib import Path

import numpy as np

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _gecis  # noqa: E402


def _kare(deger):
    return np.full((36, 64), deger, dtype=np.float32)


def test_en_iyi_gecis_benzer_kareleri_bulur():
    # A klibi 0.0'dan 0.4'e yukselir (kamera uzaklasir). B klibi 0.3'ten baslar ve 0.0'a iner.
    a = [_kare(0.4 * i / 39) for i in range(40)]
    b = [_kare(0.3 - 0.3 * j / 40) for j in range(40)]
    s = _gecis.en_iyi_gecis(a, b, fps=24, min_kalan_sn=1.0)
    assert s["cikis"] >= 24 and s["skor"] < 1e-4             # A'nin 0.3'e en yakin karesi (~29), 1 sn kuralini saglar
    assert abs(a[s["cikis"] - 1][0, 0] - b[s["giris"]][0, 0]) < 0.02
    assert s["onceki_skor"] > 0.005 > s["skor"]


def test_uygun_gecis_degismez_ve_sert_gecis_isaretlenir():
    ayni = [_kare(0.5)] * 30
    plan = _gecis.karar(_gecis.en_iyi_gecis(ayni, ayni, fps=24), n_a=30)
    assert plan["uygulandi"] is False and plan["sert"] is False   # zaten kesintisiz
    siyah, beyaz = [_kare(0.0)] * 30, [_kare(1.0)] * 30
    plan = _gecis.karar(_gecis.en_iyi_gecis(siyah, beyaz, fps=24), n_a=30)
    assert plan["uygulandi"] is False and plan["sert"] is True    # iyilestirilemez: uyari


def test_min_kalan_sure_asilmaz():
    a = [_kare(i / 60) for i in range(60)]
    b = [_kare(0.0)] * 60
    s = _gecis.en_iyi_gecis(a, b, fps=24, min_kalan_sn=1.0)
    assert s["cikis"] >= 24


def _video(yol, degerler):
    import cv2
    w = cv2.VideoWriter(str(yol), cv2.VideoWriter_fourcc(*"mp4v"), 24, (128, 72))
    for d in degerler:
        w.write(np.full((72, 128, 3), int(d * 255), dtype=np.uint8))
    w.release()


def test_planla_ve_uygula_klip_giris_cikisini_yazar_ve_rapor_verir(tmp_path):
    _video(tmp_path / "a.mp4", [0.4 * i / 39 for i in range(40)])
    _video(tmp_path / "b.mp4", [0.3 - 0.3 * j / 40 for j in range(40)])
    _video(tmp_path / "c.mp4", [0.0075] * 40)
    klipler = [{"shot": "a", "take": "a.mp4"}, {"shot": "b", "take": "b.mp4"}, {"shot": "c", "take": "c.mp4"}]
    yeni, rapor = _gecis.planla_ve_uygula(tmp_path, klipler, 24)
    assert yeni[0]["cikis"] < 40 and yeni[1].get("giris", 0) >= 0
    assert rapor[0]["uygulandi"] is True and rapor[0]["skor"] < rapor[0]["onceki_skor"]
    assert rapor[1]["uygulandi"] is False and rapor[1]["sert"] is False   # b'nin sonu c'nin basiyla ayni
    assert klipler[0] == {"shot": "a", "take": "a.mp4"}                    # girdi degismez

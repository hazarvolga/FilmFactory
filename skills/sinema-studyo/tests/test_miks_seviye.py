"""mix.py seviye: ebur128 momentary/short-term zaman serisi, seyrek noktaya indirilir (ffmpeg calistirmadan)."""
import mix

ORNEK = """\
[aist#0:0/pcm_s16le @ 0x1] Guessed Channel Layout: stereo
[Parsed_ebur128_0 @ 0x2] t: 0.0999773  TARGET:-23 LUFS    M:-120.7 S:-120.7     I: -70.0 LUFS       LRA:   0.0 LU
[Parsed_ebur128_0 @ 0x2] t: 0.199977   TARGET:-23 LUFS    M: -18.4 S: -21.0     I: -18.4 LUFS       LRA:   0.0 LU
[Parsed_ebur128_0 @ 0x2] t: 0.299977   TARGET:-23 LUFS    M: -12.0 S: -19.5     I: -15.2 LUFS       LRA:   0.0 LU
[Parsed_ebur128_0 @ 0x2] t: 0.399977   TARGET:-23 LUFS    M:  -9.5 S: -inf      I: -14.0 LUFS       LRA:   0.0 LU
[Parsed_ebur128_0 @ 0x2] Summary:
"""


def test_ebur128_satirlari_ayristirilir_sessizlik_none():
    seri = mix.ebur128_ayristir(ORNEK)
    assert [s["t"] for s in seri] == [0.1, 0.2, 0.3, 0.4]
    assert seri[0]["m"] is None and seri[0]["s"] is None          # -120.7: olcum tabani, sessizlik
    assert seri[1] == {"t": 0.2, "m": -18.4, "s": -21.0}
    assert seri[3]["s"] is None


def test_seyreltme_kova_basina_en_yuksek_deger():
    seri = [{"t": i / 10, "m": float(-30 + i), "s": float(-40 + i)} for i in range(10)]
    az = mix.seviye_seyrelt(seri, 5)
    assert len(az) == 5
    assert az[0] == {"t": 0.0, "m": -29.0, "s": -39.0}
    assert az[-1]["m"] == -21.0


def test_seyreltme_kisa_seri_aynen_ve_none_korunur():
    seri = [{"t": 0.1, "m": None, "s": None}, {"t": 0.2, "m": -10.0, "s": None}]
    assert mix.seviye_seyrelt(seri, 60) == seri
    assert mix.seviye_seyrelt([{"t": 0.1, "m": None, "s": None}] * 4, 2) == [{"t": 0.1, "m": None, "s": None}] * 2

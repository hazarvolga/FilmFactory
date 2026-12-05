"""E-03: `mix-v10` `mix-v9`'dan yenidir; sözlük sırası değil sürüm numarası sayılır."""
from __future__ import annotations

import subprocess
import sys

from gui.backend.readers.production import read_audio
from gui.backend.tests.film_root import ROOT, SCRIPTS


def test_en_yuksek_surum_en_yeni():
    slug = "mix-surum-sirasi"
    subprocess.run([sys.executable, str(SCRIPTS / "film_baslat.py"), slug, "--kok", str(ROOT)], check=True, capture_output=True)
    mix = ROOT / slug / "06_ses" / "mix"
    mix.mkdir(parents=True, exist_ok=True)
    for ad in ("mix-v2.wav", "mix-v9.wav", "mix-v10.wav", "mix-v1.wav"):
        (mix / ad).write_bytes(b"RIFF")
    sonuc = read_audio(slug)
    assert [m["name"] for m in sonuc["mix_renders"]] == ["mix-v10.wav", "mix-v9.wav", "mix-v2.wav", "mix-v1.wav"]
    assert sonuc["latest_mix_rel"] == "06_ses/mix/mix-v10.wav"

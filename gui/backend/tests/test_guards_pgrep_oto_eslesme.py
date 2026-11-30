"""`pgrep -f` desenleri: eszamanli baska bir pgrep'i (ve metninde 'sd-cli' gecen herhangi bir sureci) dis GPU sureci sanmamali."""
import re
import subprocess

import pytest

from gui.backend import guards


@pytest.mark.gpu_algilama_gercek
def test_desen_pgrep_in_kendi_komut_satirina_uymaz():
    for _etiket, desen in guards.GPU_PROCESS_PATTERNS:
        kendi_komut = f"pgrep -f {desen}"
        assert re.search(desen, kendi_komut) is None, desen


@pytest.mark.gpu_algilama_gercek
def test_desen_gercek_ikiliyi_yakalar_ve_serbest_metni_yakalamaz():
    h3, sd = guards.GPU_PROCESS_PATTERNS[0][1], guards.GPU_PROCESS_PATTERNS[1][1]
    assert re.search(h3, "/opt/homebrew/bin/sd-cli -M vid_gen -m model.gguf")
    assert re.search(sd, "/opt/homebrew/bin/sd-cli -M img_gen")
    assert re.search(sd, "sd-cli")
    # sd-cli kelimesi gecen ama o ikili olmayan komut satirlari
    assert re.search(sd, "zsh -c echo kontrol sd-cli notu") is None
    assert re.search(sd, "python3 rapor_sd-cli_notlari.py") is None


@pytest.mark.gpu_algilama_gercek
def test_eszamanli_pgrep_taramalari_birbirini_gormez():
    """Gercek pgrep ile: ayni anda cok sayida tarama yapilirken hicbiri digerini 'sd-cli' sanmamali (makinede gercek sd-cli yoksa)."""
    if subprocess.run(["pgrep", "-f", r"(^|/)[s]d-cli( |$)"], capture_output=True, check=False).stdout.strip():
        pytest.skip("makinede gercek bir sd-cli calisiyor")
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(12) as ex:
        sonuc = list(ex.map(lambda _i: guards.detect_external_gpu_process(), range(60)))
    assert sonuc == [None] * 60

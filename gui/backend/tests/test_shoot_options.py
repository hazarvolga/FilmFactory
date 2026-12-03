"""Shoot options reach sinema.py: middle layer, priority, force and step preset. No model runs."""
import sys

import pytest
from fastapi import HTTPException

from gui.backend import readers
from gui.backend.routes import shoot
from gui.backend.tests.film_root import LEGACY_FILM, SCRIPTS


def _argv(**alanlar):
    return shoot._build_shoot_argv(LEGACY_FILM, shoot.ShootRequest(**alanlar))


def test_middle_layer_priority_and_force_are_passed():
    argv = _argv(katman="orta", oncelik="HERO,ESSENTIAL", zorla=True)
    assert argv[1:3] == ["--katman", "orta"]
    assert argv[argv.index("--oncelik") + 1] == "HERO,ESSENTIAL"
    assert "--zorla" in argv


def test_default_six_steps_keeps_argv_unchanged():
    assert "--adim" not in _argv(katman="taslak")


def test_eight_steps_is_passed():
    argv = _argv(katman="kilit", adim=8)
    assert argv[argv.index("--adim") + 1] == "8"


def test_unknown_step_count_is_rejected():
    with pytest.raises(HTTPException) as e:
        _argv(katman="taslak", adim=5)
    assert e.value.status_code == 400


def test_four_steps_only_on_draft_layer():
    assert "--adim" in _argv(katman="taslak", adim=4)
    with pytest.raises(HTTPException) as e:
        _argv(katman="kilit", adim=4)
    assert e.value.status_code == 400


def test_unknown_priority_is_rejected():
    with pytest.raises(HTTPException) as e:
        _argv(katman="taslak", oncelik="HERO,UYDURMA")
    assert e.value.status_code == 400


@pytest.mark.parametrize("katman,adim,olculdu", [("taslak", 6, True), ("kilit", 6, True), ("orta", 6, False),
                                                 ("taslak", 8, False), ("taslak", 4, False)])
def test_estimate_is_marked_measured_only_for_measured_settings(katman, adim, olculdu):
    assert shoot._estimate_measured(katman, adim) is olculdu


def test_middle_layer_size_matches_the_skill():
    sys.path.insert(0, str(SCRIPTS))
    import cekim_kuyrugu
    for aspect in ("21:9", "16:9"):
        kt = cekim_kuyrugu.katman_coz("orta", aspect)
        assert readers.ASPECT_SPECS[aspect]["keyframe_orta_res"] == f"{kt['w']}x{kt['h']}"


def test_memory_handoff_flag_is_passed_only_when_asked():
    assert "--bellek-devri" not in _argv(katman="taslak")
    assert "--bellek-devri" in _argv(katman="taslak", bellek_devri=True)


def test_memory_handoff_preflight_counts_mlx_memory_as_free():
    tel = {"ram": {"available_gb": 10.0, "mlx_serve_rss_gb": 20.0}, "gpu": {}}
    after = shoot._preflight_after_handoff(tel)
    assert after["ram"] == {"available_gb": 30.0, "mlx_serve_rss_gb": 0.0}
    assert tel["ram"]["mlx_serve_rss_gb"] == 20.0


def test_queue_accepts_memory_handoff_flag():
    from gui.backend.routes import queue
    assert "--bellek-devri" in queue._ALLOWED_QUEUE_FLAGS["cekim"]

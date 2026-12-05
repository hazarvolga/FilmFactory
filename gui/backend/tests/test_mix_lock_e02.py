"""E-02: mix.json yazimlari (miks_ayar + dailies) surecler arasi `_file_lock(mix_path)` ile korunur."""

from __future__ import annotations

import json
import multiprocessing
import os
import time
from pathlib import Path
from typing import Any


def _configure_child_root(films_root: str) -> None:
    os.environ["SINEMA_FILMLER"] = films_root
    from gui.backend import guards

    guards.FILMLER_DIR = Path(films_root).resolve()


def _worker_save_ducking(films_root: str, slug: str, started_ev: Any) -> None:
    _configure_child_root(films_root)
    from gui.backend.editors import miks_ayar

    started_ev.set()
    miks_ayar.save_mix_ducking(slug, {"acik": True, "duck_db": 15.0})


def _worker_save_bus(films_root: str, slug: str, started_ev: Any) -> None:
    _configure_child_root(films_root)
    from gui.backend.editors import dailies

    started_ev.set()
    dailies.save_mix_bus_state(slug, "dialogue", {"gain_db": -3.0, "solo": True})


def _worker_save_plan(films_root: str, slug: str, started_ev: Any) -> None:
    _configure_child_root(films_root)
    from gui.backend.editors import dailies

    started_ev.set()
    dailies.save_mix_plan(slug, {"sure": 42, "katmanlar": []})


def _worker_miks_ayar_burst(films_root: str, slug: str, count: int, barrier: Any, out_q: Any) -> None:
    _configure_child_root(films_root)
    from gui.backend.editors import miks_ayar

    barrier.wait(timeout=10)
    for i in range(count):
        miks_ayar.add_sfx_layer(
            slug,
            {"file": f"06_ses/sfx/s_{i:02d}.wav", "at": float(i), "gain_db": -2.0, "bus": "effects"},
        )
        if i == count // 2:
            miks_ayar.save_mix_ducking(slug, {"acik": True, "duck_db": 12.5})
    miks_ayar.save_listen_profile(slug, "telefon")
    out_q.put(("miks_ayar", os.getpid()))


def _worker_dailies_burst(films_root: str, slug: str, count: int, barrier: Any, out_q: Any) -> None:
    _configure_child_root(films_root)
    from gui.backend.editors import dailies

    buses = ("dialogue", "music", "effects", "ambience", "foley")
    barrier.wait(timeout=10)
    for i in range(count):
        bus = buses[i % len(buses)]
        dailies.save_mix_bus_state(slug, bus, {"gain_db": float(-1 - (i % 5)), "mute": (i % 2 == 0)})
    # Bilinen deterministik son degerler (her kanal icin ayri)
    for idx, bus in enumerate(buses):
        dailies.save_mix_bus_state(slug, bus, {"gain_db": float(-1 - idx), "mute": False, "solo": bus == "dialogue"})
    dailies.save_mix_bus_state(slug, "master", {"gain_db": -1.5, "mute": False})
    out_q.put(("dailies", os.getpid()))


def _init_mix(tmp_path: Path, slug: str = "e02-film") -> tuple[Path, Path]:
    films_root = tmp_path / "Filmler"
    mix_path = films_root / slug / "06_ses" / "mix" / "mix.json"
    mix_path.parent.mkdir(parents=True, exist_ok=True)
    mix_path.write_text(json.dumps({"sure": 30, "katmanlar": []}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return films_root, mix_path


def test_miks_ayar_os_kilidi_baska_surecin_yazimini_ezmez(tmp_path: Path) -> None:
    from gui.backend.editors._io import _file_lock, atomic_write_text_unlocked

    films_root, mix_path = _init_mix(tmp_path)
    ctx = multiprocessing.get_context("spawn")
    started = ctx.Event()
    proc = ctx.Process(target=_worker_save_ducking, args=(str(films_root), "e02-film", started))

    with _file_lock(mix_path):
        proc.start()
        assert started.wait(timeout=10)
        # Kilitsiz okuyan surecin bayat mix.json'u okumasina yetecek pencere
        time.sleep(0.25)
        mevcut = json.loads(mix_path.read_text(encoding="utf-8"))
        mevcut["bus_durum"] = {"music": {"gain_db": -6.0, "mute": False, "solo": False}}
        atomic_write_text_unlocked(mix_path, json.dumps(mevcut, ensure_ascii=False, indent=2) + "\n")

    proc.join(timeout=15)
    assert proc.exitcode == 0

    sonuc = json.loads(mix_path.read_text(encoding="utf-8"))
    assert sonuc["ducking"]["acik"] is True
    assert sonuc["ducking"]["duck_db"] == 15.0
    assert sonuc["bus_durum"]["music"]["gain_db"] == -6.0


def test_dailies_bus_os_kilidi_baska_surecin_yazimini_ezmez(tmp_path: Path) -> None:
    from gui.backend.editors._io import _file_lock, atomic_write_text_unlocked

    films_root, mix_path = _init_mix(tmp_path)
    ctx = multiprocessing.get_context("spawn")
    started = ctx.Event()
    proc = ctx.Process(target=_worker_save_bus, args=(str(films_root), "e02-film", started))

    with _file_lock(mix_path):
        proc.start()
        assert started.wait(timeout=10)
        time.sleep(0.25)
        mevcut = json.loads(mix_path.read_text(encoding="utf-8"))
        mevcut["dinleme_profili"] = "kulaklik"
        atomic_write_text_unlocked(mix_path, json.dumps(mevcut, ensure_ascii=False, indent=2) + "\n")

    proc.join(timeout=15)
    assert proc.exitcode == 0

    sonuc = json.loads(mix_path.read_text(encoding="utf-8"))
    assert sonuc["bus_durum"]["dialogue"] == {"gain_db": -3.0, "mute": False, "solo": True}
    assert sonuc["dinleme_profili"] == "kulaklik"


def test_save_mix_plan_os_kilidi_altinda_bekler(tmp_path: Path) -> None:
    from gui.backend.editors._io import _file_lock

    films_root, mix_path = _init_mix(tmp_path)
    ctx = multiprocessing.get_context("spawn")
    started = ctx.Event()
    proc = ctx.Process(target=_worker_save_plan, args=(str(films_root), "e02-film", started))

    with _file_lock(mix_path):
        proc.start()
        assert started.wait(timeout=10)
        time.sleep(0.2)
        assert proc.is_alive()
        assert json.loads(mix_path.read_text(encoding="utf-8"))["sure"] == 30

    proc.join(timeout=15)
    assert proc.exitcode == 0
    assert json.loads(mix_path.read_text(encoding="utf-8")) == {"sure": 42, "katmanlar": []}


def test_iki_os_sureci_eszamanli_miks_ayar_ve_dailies_alan_kaybetmez(tmp_path: Path) -> None:
    films_root, mix_path = _init_mix(tmp_path)
    ctx = multiprocessing.get_context("spawn")
    barrier = ctx.Barrier(2)
    out_q = ctx.Queue()
    adet = 20

    p_miks = ctx.Process(target=_worker_miks_ayar_burst, args=(str(films_root), "e02-film", adet, barrier, out_q))
    p_dailies = ctx.Process(target=_worker_dailies_burst, args=(str(films_root), "e02-film", adet, barrier, out_q))

    p_miks.start()
    p_dailies.start()
    p_miks.join(timeout=30)
    p_dailies.join(timeout=30)

    assert p_miks.exitcode == 0
    assert p_dailies.exitcode == 0

    pids = dict([out_q.get(timeout=5), out_q.get(timeout=5)])
    assert pids["miks_ayar"] != pids["dailies"]
    assert pids["miks_ayar"] != os.getpid()

    sonuc = json.loads(mix_path.read_text(encoding="utf-8"))
    dosyalar = [k["file"] for k in sonuc["katmanlar"]]
    assert dosyalar == [f"06_ses/sfx/s_{i:02d}.wav" for i in range(adet)]
    assert sonuc["ducking"]["acik"] is True
    assert sonuc["ducking"]["duck_db"] == 12.5
    assert sonuc["dinleme_profili"] == "telefon"
    assert sonuc["bus_durum"] == {
        "dialogue": {"gain_db": -1.0, "mute": False, "solo": True},
        "music": {"gain_db": -2.0, "mute": False, "solo": False},
        "effects": {"gain_db": -3.0, "mute": False, "solo": False},
        "ambience": {"gain_db": -4.0, "mute": False, "solo": False},
        "foley": {"gain_db": -5.0, "mute": False, "solo": False},
        "master": {"gain_db": -1.5, "mute": False},
    }
    assert mix_path.with_name("mix.json.lock").exists()

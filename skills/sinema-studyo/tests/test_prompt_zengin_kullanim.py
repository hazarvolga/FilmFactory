"""Zengin promptun kullanimi: prompt_kur onceligi (override > taze zengin > kurucu) ve FLUX keyframe istemi."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _prompt_zengin as pz  # noqa: E402
import cekim_kuyrugu  # noqa: E402
import mlx_medya  # noqa: E402
from test_prompt_zengin import _film, _plan, _yanit  # noqa: E402


def _zengin_film(tmp_path, **plan_ek):
    from test_prompt_zengin import PLAN
    film = _film(tmp_path, plan={**PLAN, **plan_ek})
    pz.kaydet(film, "sc01_sh01", pz.uret(film, "sc01_sh01", gonder=lambda g: _yanit()))
    return film


def _cont(film):
    return json.loads((film / "continuity.json").read_text(encoding="utf-8"))


def test_taze_zengin_prompt_h3_sarmalayicisiyla_kullanilir(tmp_path):
    film = _zengin_film(tmp_path)
    p = cekim_kuyrugu.prompt_kur(_plan(film), _cont(film), film=film)
    assert p.startswith("integrated_multimodal_description: [Shot 1] Continuity lock: character golgedeki_gozcu")
    assert "Close-up pushing slowly" in p and "\noverall_soundscape: " in p and "\nnon_diegetic_music: " in p


def test_keyframe_varsa_resim_basligi_eklenir(tmp_path):
    film = _zengin_film(tmp_path, keyframe="03_previz/keyframes/a.png")
    p = cekim_kuyrugu.prompt_kur(_plan(film), _cont(film), film=film)
    assert p.startswith("For the target video") and "integrated_multimodal_description: [Shot 1] Continuity lock:" in p


def test_override_zengin_prompttan_once_gelir(tmp_path):
    film = _zengin_film(tmp_path, prompt_override="Yonetmenin kendi metni.")
    p = cekim_kuyrugu.prompt_kur(_plan(film), _cont(film), film=film)
    assert "Yonetmenin kendi metni." in p and "Continuity lock:" not in p


def test_bayat_zengin_kullanilmaz_kurucuya_duser(tmp_path):
    film = _zengin_film(tmp_path)
    plan = {**_plan(film), "action": "Baska bir eylem."}
    p = cekim_kuyrugu.prompt_kur(plan, _cont(film), film=film)
    assert "Continuity lock:" not in p and "Baska bir eylem." in p


def test_film_verilmezse_kurucu_calisir(tmp_path):
    film = _zengin_film(tmp_path)
    assert "Continuity lock:" not in cekim_kuyrugu.prompt_kur(_plan(film), _cont(film))


def test_still_prompt_duragan_bolumleri_kullanir(tmp_path):
    film = _zengin_film(tmp_path)
    s = mlx_medya.still_prompt(film, "sc01_sh01")
    assert s.startswith("Cinematic film still.") and "Close-up pushing slowly" in s
    assert "Subject & Action" not in s and "eyes visible" in s and "Continuity lock:" in s
    assert "staring into the lens" not in s and "no LUT look" not in s            # eylem ve FLUX olumsuzlamasi girmez (I6, M9)
    assert "push-in toward the slit" not in s and "No glowing eyes" not in s


def test_still_prompt_zengin_yoksa_eski_bicim(tmp_path):
    film = _film(tmp_path)
    s = mlx_medya.still_prompt(film, "sc01_sh01")
    assert s.startswith("Cinematic film still.") and "Continuity lock:" not in s

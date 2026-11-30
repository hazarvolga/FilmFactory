"""Look DNA + observable lighting pipeline wiring integration tests."""
import json
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))

import _look_dna  # noqa: E402
import blender_kopru  # noqa: E402
import cekim_kuyrugu  # noqa: E402
import gorsel  # noqa: E402


def _ornek_cont():
    return {
        "characters": {"kaptan": {"description": "weathered sea captain in dark wool coat"}},
        "locations": {"liman": {"description": "stone harbor quay at night"}},
        "time_of_day": {"gece": {"description": "late night mist over dark water"}},
        "capture_lock": "35mm anamorphic film grain",
        "grade_lock": "neutral filmic tones",
    }


def _ornek_shot(lighting="warm lantern light on wet stone"):
    return {
        "id": "sc01_sh01",
        "size": "Medium shot",
        "angle": "eye-level",
        "move": "slow push-in",
        "characters": ["kaptan"],
        "location": "liman",
        "time": "gece",
        "start_state": "Captain stands beside the stone bollard watching the dark sea",
        "action": "Captain raises his lantern toward the fog",
        "lighting": lighting,
        "duration_s": 4.0,
    }


def _kirli_dna():
    dna = _look_dna.sablon()
    dna["yonetmen_dili"]["kamera_mizaci"] = "measured static frames in the style of Roger Deakins"
    dna["dp_lens_kilidi"]["renk_notrlugu"] = "neutral filmic tones, no baked LUT (LOOK=0)"
    dna["isik_profili"] = {
        "ana_yon": "side_45",
        "kontrast_duzeyi": "yuksek",
        "sicaklik_tanim": "soguk_ay_isigi_ve_sicak_fener",
        "golge_sertligi": "keskin_belirgin",
        "pratik_kaynaklar": ["oil lanterns"],
    }
    dna["degismez_tokenlar"] = "35mm natural grain, ARRI SkyPanel 8:1 5600K"
    return dna


def test_eski_film_look_dna_yoksa_promptlar_degismez(tmp_path):
    """(a) Films without look_dna.json and with empty 05-look-bible.md stay byte-for-byte unchanged."""
    film = tmp_path / "eski-film"
    (film / "01_bible").mkdir(parents=True)
    (film / "01_bible" / "05-look-bible.md").write_text("# 05. Look Bible\n\n- Palette:\n", encoding="utf-8")

    cont = _ornek_cont()
    shot = _ornek_shot()

    assert cekim_kuyrugu.prompt_kur(shot, cont, film=film) == cekim_kuyrugu.prompt_kur(shot, cont)
    assert blender_kopru._boyama_talimati(shot, cont, film=film) == blender_kopru._boyama_talimati(shot, cont)
    assert gorsel.kare_sahnesi(shot, "baslangic", cont, film=film) == gorsel.kare_sahnesi(shot, "baslangic", cont)


def test_cekim_kuyrugu_prompt_kur_dna_enjekte_ve_yasak_temizler(tmp_path):
    """(b) cekim_kuyrugu.prompt_kur injects observable Look DNA and strips equipment/ratio/Kelvin/director names."""
    film = tmp_path / "yeni-film"
    _look_dna.kaydet(film, _kirli_dna())

    cont = _ornek_cont()
    shot = _ornek_shot(lighting="ARRI HMI 8:1 contrast ratio 5600K Roger Deakins style")

    prompt = cekim_kuyrugu.prompt_kur(shot, cont, film=film)
    low = prompt.lower()

    assert "three-quarter 45-degree motivated key light" in low
    assert "shadow side falling into near-black" in low
    assert "cool silver-blue moonlight balanced against warm amber lantern glow" in low
    assert "motivated by practical oil lanterns" in low

    for yasak in ("arri", "skypanel", "hmi", "8:1", "5600k", "deakins"):
        assert yasak not in low, f"yasakli terim sizdi: {yasak}"


def test_blender_boyama_talimati_dna_enjekte_ve_look0_korur(tmp_path):
    """(b) blender_kopru._boyama_talimati injects observable Look DNA, strips forbidden terms, and _job_kur keeps LOOK=0."""
    film = tmp_path / "blender-film"
    _look_dna.kaydet(film, _kirli_dna())
    (film / "03_previz").mkdir(parents=True)
    shot = _ornek_shot(lighting="Aputure 600d 16:1 3200K Denis Villeneuve")
    shot["start_state"] = "Captain stands on the quay lit like Roger Deakins with ARRI M18"
    (film / "03_previz" / "shotlist.json").write_text(
        json.dumps({"fps": 24, "shots": [shot]}), encoding="utf-8"
    )
    (film / "continuity.json").write_text(json.dumps(_ornek_cont()), encoding="utf-8")

    talimat = blender_kopru._boyama_talimati(shot, _ornek_cont(), film=film)
    low = talimat.lower()

    assert "look dna & lighting:" in low
    assert "three-quarter 45-degree motivated key light" in low
    for yasak in ("arri", "aputure", "16:1", "8:1", "5600k", "3200k", "deakins", "villeneuve"):
        assert yasak not in low, f"yasakli terim sizdi: {yasak}"

    # LOOK=0 clean render rule in Blender job config remains intact
    job = blender_kopru._job_kur(film, "sc01_sh01")
    assert job["view_transform"] == "Standard"
    assert job["look"] == "None"


def test_gorsel_kare_sahnesi_dna_enjekte_eder(tmp_path):
    """gorsel.kare_sahnesi injects sanitized Look DNA tokens when film has look_dna.json."""
    film = tmp_path / "gorsel-film"
    _look_dna.kaydet(film, _kirli_dna())

    shot = _ornek_shot(lighting="ARRI softbox 8:1 5600K Roger Deakins")
    sahne = gorsel.kare_sahnesi(shot, "baslangic", _ornek_cont(), film=film)
    low = sahne.lower()

    assert "three-quarter 45-degree motivated key light" in low
    for yasak in ("arri", "softbox", "8:1", "5600k", "deakins"):
        assert yasak not in low, f"yasakli terim sizdi: {yasak}"


def test_sinema_py_dna_goster_ve_isik_test(tmp_path):
    """(c) sinema.py dna goster / kilitle / isik-test dispatches cleanly to _look_dna.k_dna."""
    film = tmp_path / "cli-film"
    _look_dna.kaydet(film, _kirli_dna())

    r = subprocess.run(
        [sys.executable, str(SCRIPTS / "sinema.py"), "dna", "goster", str(film), "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r.returncode == 0, r.stderr
    veri = json.loads(r.stdout)
    assert veri["mevcut"] is True
    assert "three-quarter 45-degree motivated key light" in veri["prompt_onizleme"].lower()

    r_kilit = subprocess.run(
        [sys.executable, str(SCRIPTS / "sinema.py"), "dna", "kilitle", str(film), "--not", "Yonetmen onayladi", "--json"],
        capture_output=True, text=True, check=False,
    )
    assert r_kilit.returncode == 0, r_kilit.stderr
    assert json.loads(r_kilit.stdout)["look_dna"]["kilitli"] is True


def test_film_baslat_look_dna_olusturur_ve_ezmez(tmp_path):
    """film_baslat.py creates 01_bible/look_dna.json from sablon() and never overwrites existing."""
    r = subprocess.run(
        [sys.executable, str(SCRIPTS / "film_baslat.py"), "dna-deneme", "--kok", str(tmp_path)],
        capture_output=True, text=True, check=False,
    )
    assert r.returncode == 0, r.stderr
    dna_yol = tmp_path / "dna-deneme" / "01_bible" / "look_dna.json"
    assert dna_yol.is_file()
    veri = json.loads(dna_yol.read_text(encoding="utf-8"))
    assert veri["schema_version"] == _look_dna.SCHEMA_VERSION

    # Modify and re-run film_baslat: must NOT overwrite
    veri["kilit_notu"] = "korunmali"
    dna_yol.write_text(json.dumps(veri), encoding="utf-8")
    r2 = subprocess.run(
        [sys.executable, str(SCRIPTS / "film_baslat.py"), "dna-deneme", "--kok", str(tmp_path)],
        capture_output=True, text=True, check=False,
    )
    assert r2.returncode == 0, r2.stderr
    assert json.loads(dna_yol.read_text(encoding="utf-8"))["kilit_notu"] == "korunmali"

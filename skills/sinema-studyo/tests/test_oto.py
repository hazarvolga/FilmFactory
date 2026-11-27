"""Unit tests for skills/sinema-studyo/scripts/oto.py and `sinema.py oto`."""
import json
import subprocess
import sys
from pathlib import Path

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import oto  # noqa: E402


def _seed_film(tmp_path: Path, h3_ok=False) -> Path:
    film = tmp_path / "oto-deneme"
    (film / "00_brief").mkdir(parents=True)
    (film / "02_senaryo").mkdir(parents=True)
    (film / "03_previz").mkdir(parents=True)
    (film / "06_ses").mkdir(parents=True)
    (film / "00_brief" / "brief.md").write_text(
        "# Brief\n- Amac: tanitim\n- Sure: 35 sn\n- Platform: YouTube 16:9\n"
        "- Bolge: TR\n- Ton: teknik\n- Muzik: elektronik\n",
        encoding="utf-8",
    )
    (film / "03_previz" / "shotlist.json").write_text(
        json.dumps({"film": "oto-deneme", "fps": 24, "territory": ["TR"], "h3_lisans_kabul": h3_ok, "shots": []}),
        encoding="utf-8",
    )
    (film / "continuity.json").write_text(json.dumps({"characters": {}, "locations": {}}), encoding="utf-8")
    return film


def _mock_runner_for(film: Path, baglanti_sorun=False):
    calls = []

    def run(komut, args):
        calls.append((komut, list(args)))
        if komut == "hikaye" and args[0] == "sinopsis":
            (film / "02_senaryo" / "sinopsis.md").write_text("# Sinopsis\nDeneme.\n", encoding="utf-8")
            (film / "02_senaryo" / "hikaye.json").write_text(
                json.dumps({"sinopsis": {"durum": "taslak"}}), encoding="utf-8"
            )
            return 0, "ok", ""
        if komut == "hikaye" and args[0] == "onayla":
            hedef = args[2]
            kaynak = args[args.index("--kaynak") + 1] if "--kaynak" in args else "yonetmen"
            h = json.loads((film / "02_senaryo" / "hikaye.json").read_text(encoding="utf-8"))
            h[hedef] = {"durum": "onayli", "kaynak": kaynak}
            (film / "02_senaryo" / "hikaye.json").write_text(json.dumps(h), encoding="utf-8")
            return 0, "onaylandi", ""
        if komut == "hikaye" and args[0] == "sahneler":
            (film / "02_senaryo" / "senaryo.json").write_text(
                json.dumps({"sahneler": [{"no": 1, "baslik": "Acilis"}]}), encoding="utf-8"
            )
            return 0, "ok", ""
        if komut == "hikaye" and args[0] == "senaryo":
            (film / "02_senaryo" / "senaryo.json").write_text(
                json.dumps({"sahneler": [{"no": 1, "baslik": "Acilis", "metin": "Detayli sahne"}]}), encoding="utf-8"
            )
            return 0, "ok", ""
        if komut == "hikaye" and args[0] == "baglanti":
            if baglanti_sorun:
                return 0, json.dumps({"temiz": False, "sorunlar": ["Tanimsiz mekan: ofis"]}), ""
            return 0, json.dumps({"temiz": True, "sorunlar": [], "yeni_oneriler": []}), ""
        if komut == "hikaye" and args[0] == "plan-taslagi":
            sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
            sl["shots"] = [{"id": "sc01_sh01", "engine": "h3", "duration_s": 4.0}]
            (film / "03_previz" / "shotlist.json").write_text(json.dumps(sl), encoding="utf-8")
            return 0, "ok", ""
        if komut == "hikaye" and args[0] == "ses-taslagi":
            (film / "06_ses" / "cue_sheet.json").write_text(
                json.dumps({"cues": [{"id": "1M1", "giris": 0, "cikis": 4}]}), encoding="utf-8"
            )
            return 0, "ok", ""
        if komut == "storyboard" and args[0] == "tahta":
            (film / "03_previz" / "storyboard_p01.png").write_bytes(b"\x89PNG\r\n\x1a\n")
            return 0, "ok", ""
        return 0, "ok", ""

    return run, calls


def test_sinema_oto_help_and_durum_cli(tmp_path):
    sinema_py = SCRIPTS_DIR / "sinema.py"
    r_help = subprocess.run([sys.executable, str(sinema_py), "oto", "--help"], capture_output=True, text=True)
    assert r_help.returncode == 0
    assert "baslat" in r_help.stdout and "durum" in r_help.stdout and "adim" in r_help.stdout

    film = _seed_film(tmp_path)
    r = subprocess.run([sys.executable, str(sinema_py), "oto", "durum", str(film), "--json"], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    data = json.loads(r.stdout)
    assert data["film"] == "oto-deneme"
    assert data["durum"] == "hazir"
    assert data["sonraki_adim"] == "sinopsis"
    assert data["sonraki_sekme"] == "brief"
    assert data["h3_lisans_gerekli"] is True


def test_baslat_durak1_full_sequence_and_auto_kaynak(tmp_path):
    film = _seed_film(tmp_path)
    run, calls = _mock_runner_for(film)

    rc, rapor = oto.baslat(film, durak=1, dry_run=False, calistir=run)
    assert rc == 0
    assert rapor["durum"] == "tamam"
    assert rapor["otomatik_onay_sayisi"] == 2
    # Never uses --kapi-atla and never sets h3_lisans_kabul
    assert all("--kapi-atla" not in args for _, args in calls)
    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    assert sl["h3_lisans_kabul"] is False
    # All Durak 1 steps are tamam
    assert all(x["durum"] == "tamam" for x in rapor["adimlar"] if x["durak"] == 1)


def test_baslat_stops_on_baglanti_error(tmp_path):
    film = _seed_film(tmp_path)
    run, _ = _mock_runner_for(film, baglanti_sorun=True)

    rc, rapor = oto.baslat(film, durak=1, dry_run=False, calistir=run)
    assert rc == 1
    assert rapor["durum"] == "hata"
    assert "sorun" in (rapor["son_hata"] or "").lower()
    # Did not proceed to plan_taslagi
    plan_step = next(x for x in rapor["adimlar"] if x["id"] == "plan_taslagi")
    assert plan_step["durum"] == "bekliyor"


def test_durdur_and_devam_resume(tmp_path):
    film = _seed_film(tmp_path)
    run, calls = _mock_runner_for(film)

    def run_and_pause(komut, args):
        rc, out, err = run(komut, args)
        # Request stop right after sahneler completes
        if komut == "hikaye" and args[0] == "sahneler":
            oto.durdur(film)
        return rc, out, err

    rc1, r1 = oto.baslat(film, durak=1, dry_run=False, calistir=run_and_pause)
    assert rc1 == 0
    assert r1["durum"] == "duraklatildi"
    assert r1["sonraki_adim"] == "senaryo"

    # Resume with devam completes the rest cleanly
    rc2, r2 = oto.devam(film, durak=1, dry_run=False, calistir=run)
    assert rc2 == 0
    assert r2["durum"] == "tamam"
    assert all(x["durum"] == "tamam" for x in r2["adimlar"] if x["durak"] == 1)


def test_durak2_refuses_without_h3_license(tmp_path):
    film = _seed_film(tmp_path, h3_ok=False)
    rc_dry, r_dry = oto.baslat(film, durak=2, dry_run=True)
    assert rc_dry == 0
    assert r_dry["h3_lisans_gerekli"] is True

    rc, r = oto.baslat(film, durak=2, dry_run=False)
    assert rc == 2
    assert "h3_lisans_kabul" in (r["son_hata"] or "")


def test_adim_runs_single_step_and_approves(tmp_path):
    film = _seed_film(tmp_path)
    run, _ = _mock_runner_for(film)

    # First adim generates sinopsis draft only
    rc1, r1 = oto.adim(film, onayla=False, calistir=run)
    assert rc1 == 0
    sin = next(x for x in r1["adimlar"] if x["id"] == "sinopsis")
    assert sin["durum"] == "hazir"

    # Second adim with --onayla approves sinopsis and prepares sahneler
    rc2, r2 = oto.adim(film, onayla=True, not_="Begendim", calistir=run)
    assert rc2 == 0
    sin2 = next(x for x in r2["adimlar"] if x["id"] == "sinopsis")
    sah2 = next(x for x in r2["adimlar"] if x["id"] == "sahneler")
    assert sin2["durum"] == "tamam"
    assert sin2["kaynak"] == "yonetmen"
    assert sah2["durum"] == "tamam"

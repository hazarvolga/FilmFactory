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
    (film / "00_brief" / "anlatim.md").write_text("Bir tanitim filmi: urun sahada calisiyor.", encoding="utf-8")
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
        if komut == "hikaye" and args[0] == "sureklilik":
            c = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
            c.setdefault("characters", {})["kahraman"] = {"description": "tall engineer in dark coat, natural lighting", "kaynak": "otomatik"}
            (film / "continuity.json").write_text(json.dumps(c), encoding="utf-8")
            return 0, json.dumps({"yazildi": True}), ""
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
            sl["shots"] = [{"id": "sc01_sh01", "engine": "h3", "duration_s": 4.0, "taslak": True, "notes_tr": "Acilis plani", "characters": ["kahraman"]}]
            (film / "03_previz" / "shotlist.json").write_text(json.dumps(sl), encoding="utf-8")
            return 0, "ok", ""
        if komut == "niyet" and args[0] == "yaz":
            sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
            for s in sl.get("shots", []):
                if s.get("id") == args[2]:
                    s["niyet"] = {"soz": args[3], "baslangic": "Opening shot"}
            (film / "03_previz" / "shotlist.json").write_text(json.dumps(sl), encoding="utf-8")
            return 0, json.dumps({"durum": "ok"}), ""
        if komut == "gorsel" and args[0] in ("karakter", "mekan", "nesne", "isik"):
            ad = args[args.index("--ad") + 1]
            p = film / "03_previz" / "keyframes" / "_ref" / f"{ad}__aday1.png"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b"\x89PNG\r\n\x1a\n")
            return 0, f"aday: {p}\n", ""
        if komut == "gorsel" and args[0] == "denetle":
            if "--karakter-tur" in args:
                return 0, json.dumps({"tur": "insan", "giysi": False}), ""
            if "--kisi" in args:
                return 0, json.dumps({"kisi": int(args[args.index("--kisi") + 1])}), ""
            return 0, json.dumps({"gecti": True, "maddeler": []}), ""
        if komut == "gorsel" and args[0] == "onayla":
            c = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
            dosya = args[args.index("--dosya") + 1]
            for flag, grp in (("--karakter", "characters"), ("--mekan", "locations"), ("--nesne", "objects"), ("--saat", "time_of_day")):
                if flag in args:
                    kid = args[args.index(flag) + 1]
                    c.setdefault(grp, {}).setdefault(kid, {})["ref"] = dosya
            (film / "continuity.json").write_text(json.dumps(c), encoding="utf-8")
            return 0, "ok", ""
        if komut == "gorsel" and args[0] == "kare":
            sid = args[args.index("--shot") + 1]
            p = film / "03_previz" / "keyframes" / f"{sid}__ref__s42.png"
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b"\x89PNG\r\n\x1a\n")
            return 0, f"keyframe adayi: {p}\n", ""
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


def test_baslat_durak1_full_sequence_and_auto_kaynak(tmp_path, tam_otomatik):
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


def test_durdur_and_devam_resume(tmp_path, tam_otomatik):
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

    # Second adim with --onayla approves sinopsis and prepares the next step: sahneler (sureklilik now runs inside the senaryo chain, Dalga B1)
    rc2, r2 = oto.adim(film, onayla=True, not_="Begendim", calistir=run)
    assert rc2 == 0
    sin2 = next(x for x in r2["adimlar"] if x["id"] == "sinopsis")
    sur2 = next(x for x in r2["adimlar"] if x["id"] == "sahneler")
    assert sin2["durum"] == "tamam"
    assert sin2["kaynak"] == "yonetmen"
    assert sur2["durum"] == "tamam"


def test_durak2_full_pipeline_mocked(tmp_path):
    film = _seed_film(tmp_path, h3_ok=True)
    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    sl["shots"] = [
        {"id": "sc01_sh01", "engine": "kod", "duration_s": 3.0},
        {"id": "sc01_sh02", "engine": "h3", "duration_s": 4.0},
    ]
    (film / "03_previz" / "shotlist.json").write_text(json.dumps(sl), encoding="utf-8")
    (film / "06_ses" / "cue_sheet.json").write_text(
        json.dumps({"cues": [{"id": "1M1", "tema": "A", "giris": 0, "cikis": 7, "adaylar": [], "secili": None}]}),
        encoding="utf-8",
    )
    (film / "03_previz" / "kod" / "overlays" / "sh02").mkdir(parents=True)
    (film / "03_previz" / "kod" / "overlays" / "sh02" / "000001.png").write_bytes(b"png")

    # Dry-run returns planned commands + GPU estimate
    rc_dry, r_dry = oto.baslat(film, durak=2, dry_run=True, katman="taslak")
    assert rc_dry == 0
    assert r_dry["gpu_tahmin_dk"] == round(2.5 + oto.MUZIK_ADAY * oto.MUZIK_ADAY_DK, 1)  # CX-3 tek kaynak H3 (4sn taslak=2.5dk) + 1 muzik cue
    assert any(x["adim"] == "h3_cekim" for x in r_dry["calistirilan"])
    assert any("--katman-bindir" in x["komut"] for x in r_dry["calistirilan"] if x["adim"] == "kurgu")

    unloaded = []
    calls = []

    def fake_run(komut, args):
        calls.append((komut, list(args)))
        if komut == "besteci" and args[0] == "uret":
            cdir = film / "06_ses" / "muzik" / "cues" / "1M1"
            cdir.mkdir(parents=True, exist_ok=True)
            (cdir / "aday_s42.wav").write_bytes(b"RIFF")
            (cdir / "aday_s43.wav").write_bytes(b"RIFF")
        elif komut == "besteci" and args[0] == "qc":
            cdir = film / "06_ses" / "muzik" / "cues" / "1M1"
            (cdir / "qc.json").write_text(
                json.dumps([
                    {"dosya": "06_ses/muzik/cues/1M1/aday_s42.wav", "puan": 75.0},
                    {"dosya": "06_ses/muzik/cues/1M1/aday_s43.wav", "puan": 92.5},
                ]),
                encoding="utf-8",
            )
        elif komut == "besteci" and args[0] == "birlestir":
            (film / "06_ses" / "muzik" / "MX_tam.wav").write_bytes(b"RIFF")
        elif komut == "kod":
            (film / "04_cekim" / "takes").mkdir(parents=True, exist_ok=True)
            (film / "04_cekim" / "takes" / "sc01_sh01__kod__s1.mp4").write_bytes(__import__("yardimci").gecerli_minik_mp4())
            p = film / "04_cekim" / "take-log.csv"
            p.write_text(
                "shot,katman,kapi,gurultu,take,karar,not\n"
                "sc01_sh01,kod,GECTI,0.00,sc01_sh01__kod__s1,,\n",
                encoding="utf-8",
            )
        elif komut == "cekim":
            (film / "04_cekim" / "takes").mkdir(parents=True, exist_ok=True)
            (film / "04_cekim" / "takes" / "sc01_sh02__taslak__s42.mp4").write_bytes(__import__("yardimci").gecerli_minik_mp4())
            p = film / "04_cekim" / "take-log.csv"
            with p.open("a", encoding="utf-8") as f:
                f.write("sc01_sh02,taslak,GECTI,0.40,sc01_sh02__taslak__s42,,\n")
        elif komut == "kurgu":
            (film / "05_kurgu" / "rough").mkdir(parents=True, exist_ok=True)
            __import__("yardimci").imzali_kaba_kurgu(film, "oto-deneme_rough_v1.mp4")   # gercek kurgu_cikar: bagli dosyalar + imza
        return 0, "ok", ""

    rc, rapor = oto.baslat(
        film,
        durak=2,
        dry_run=False,
        calistir=fake_run,
        katman="taslak",
        mlx_bosalt_fn=lambda: unloaded.append("ok"),
    )
    assert rc == 0
    assert rapor["durum"] == "tamam"
    assert unloaded == ["ok"]
    # Selected highest-QC music candidate (aday_s43.wav)
    assert any(k == "besteci" and a[0] == "sec" and any("aday_s43.wav" in x for x in a) for k, a in calls)
    # H3 called with --katman taslak --adim 4
    assert any(k == "cekim" and "--adim" in a and "4" in a for k, a in calls)
    # Kurgu called with --katman-bindir and edit.json has klip_sesi_db: None + music
    assert any(k == "kurgu" and "--katman-bindir" in a for k, a in calls)
    ed = json.loads((film / "05_kurgu" / "edit.json").read_text(encoding="utf-8"))
    assert len(ed["klipler"]) == 2
    assert ed["klip_sesi_db"] is None
    assert ed["ses"][0]["dosya"] == "06_ses/muzik/MX_tam.wav"
    # GECTI take auto-selected without fabricating notes on RED takes
    csv_text = (film / "04_cekim" / "take-log.csv").read_text(encoding="utf-8")
    assert "SECILDI" in csv_text and "Otomatik pilot secimi" not in csv_text


def test_durak3_master_qc_and_lisans_warning(tmp_path):
    film = _seed_film(tmp_path, h3_ok=True)
    (film / "05_kurgu" / "rough").mkdir(parents=True)
    __import__("yardimci").imzali_kaba_kurgu(film, "oto-deneme_rough_v1.mp4")   # gercek kurgu_cikar: bagli dosyalar + imza

    rc_dry, r_dry = oto.baslat(film, durak=3, dry_run=True, boyut="3840x2160")
    assert rc_dry == 0
    assert any("--master-boyut" in x["komut"] and "3840x2160" in x["komut"] and "--loudnorm" in x["komut"] for x in r_dry["calistirilan"])

    def fake_run(komut, args):
        if komut == "kurgu" and "--cikti" in args:
            out_p = Path(args[args.index("--cikti") + 1])
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_bytes(b"master")
            return 0, "ok", ""
        if komut == "bitir" and args[0] == "qc":
            return 0, "PASS", ""
        if komut == "lisans":
            (film / "08_teslim").mkdir(parents=True, exist_ok=True)
            (film / "08_teslim" / "LICENSE_REPORT.md").write_text("# Lisans\n", encoding="utf-8")
            return 2, "critical warning", ""
        return 0, "ok", ""

    rc, rapor = oto.baslat(film, durak=3, dry_run=False, calistir=fake_run, boyut="1920x1080")
    assert rc == 2
    assert rapor["durum"] == "hata"
    assert len([u for u in rapor["uyarilar"] if not u.startswith("[omurga:")]) == 1  # eski film: omurga yalniz uyarir (A3)
    assert any((film / "08_teslim" / "masters").glob("oto-deneme_1080p_*_LOOK0.mp4"))
    assert (film / "08_teslim" / "LICENSE_REPORT.md").exists()


def test_durak2_dry_run_muzik_gpu_tahmini_f14(tmp_path):
    """F14: yalniz muzik cue'su varken dry-run 'GPU gerektiren adim yok' dememeli; ACE-Step sayilmali."""
    film = _seed_film(tmp_path, h3_ok=True)
    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    sl["shots"] = [{"id": "sc01_sh01", "engine": "kod", "duration_s": 3.0}]
    (film / "03_previz" / "shotlist.json").write_text(json.dumps(sl), encoding="utf-8")
    (film / "06_ses" / "cue_sheet.json").write_text(
        json.dumps({"cues": [{"id": "1M1", "tema": "A", "giris": 0, "cikis": 7, "adaylar": [], "secili": None},
                             {"id": "1M2", "tema": "A", "giris": 7, "cikis": 14, "adaylar": [], "secili": None}]}),
        encoding="utf-8")
    rc, r = oto.baslat(film, durak=2, dry_run=True, katman="taslak")
    assert rc == 0
    beklenen = round(2 * oto.MUZIK_ADAY * oto.MUZIK_ADAY_DK, 1)
    assert r["gpu_tahmin_dk"] == beklenen > 0
    assert "GPU gerektiren adim yok" not in r["ozet"]
    assert "ACE-Step muzik: 2 cue" in r["ozet"]
    assert any("ACE-Step" in k for k in r["gpu_kalemleri"])


def test_durak2_dry_run_gpu_yoksa_durust_metin_f14(tmp_path):
    film = _seed_film(tmp_path, h3_ok=True)
    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    sl["shots"] = [{"id": "sc01_sh01", "engine": "kod", "duration_s": 3.0}]
    (film / "03_previz" / "shotlist.json").write_text(json.dumps(sl), encoding="utf-8")
    rc, r = oto.baslat(film, durak=2, dry_run=True, katman="taslak")
    assert r["gpu_tahmin_dk"] == 0.0 and r["gpu_kalemleri"] == []
    assert "GPU gerektiren adim yok" in r["ozet"]

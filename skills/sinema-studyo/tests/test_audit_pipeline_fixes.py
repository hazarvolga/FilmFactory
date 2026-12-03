"""Audit pipeline/media fixes: atomic JSON, 18-col take-log, timeline sync, ducking, RED TAKE,
Rec.709/10-bit mastering, Blender Eevee Next + stale frame cleanup, H3 end_keyframe gate,
cloud motor gates/endpoints/batch resilience, audio/CLI hygiene, kod, doctor."""
import csv
import json
import math
import shutil
import subprocess
import sys
import types
import urllib.error
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _ortak  # noqa: E402
import _ses_seviye as sv  # noqa: E402
import besteci  # noqa: E402
import blender_kopru as bko  # noqa: E402
import bulut_motor as bm  # noqa: E402
import cekim_kuyrugu as ck  # noqa: E402
import doctor  # noqa: E402
import finish  # noqa: E402
import kod  # noqa: E402
import kurgu_cikar as kc  # noqa: E402
import mix  # noqa: E402
import ses  # noqa: E402
import unity_kopru as uk  # noqa: E402

FF = shutil.which("ffmpeg") or "ffmpeg"
ffmpeg_gerekli = pytest.mark.ffmpeg_gerekli


# ---------------------------------------------------------------- 1. Atomic JSON & unified 18-col take-log.csv
def test_json_yaz_atomic_uses_fsync_and_replace_and_preserves_old_on_error(tmp_path, monkeypatch):
    hedef = tmp_path / "veri.json"
    _ortak.json_yaz(hedef, {"v": 1})
    assert json.loads(hedef.read_text(encoding="utf-8")) == {"v": 1}

    fsync_calls = []
    orig_fsync = _ortak.os.fsync
    monkeypatch.setattr(_ortak.os, "fsync", lambda fd: (fsync_calls.append(fd), orig_fsync(fd))[1])
    _ortak.json_yaz(hedef, {"v": 2})
    assert fsync_calls and json.loads(hedef.read_text(encoding="utf-8")) == {"v": 2}

    # If os.replace fails, original file stays intact and no temp file leaks
    monkeypatch.setattr(_ortak.os, "replace", lambda *a: (_ for _ in ()).throw(OSError("disk full")))
    with pytest.raises(OSError):
        _ortak.json_yaz(hedef, {"v": 3})
    assert json.loads(hedef.read_text(encoding="utf-8")) == {"v": 2}
    assert list(tmp_path.iterdir()) == [hedef]


def test_take_log_yaz_expands_8col_to_18col_without_losing_data(tmp_path):
    csv_yol = tmp_path / "04_cekim" / "take-log.csv"
    csv_yol.parent.mkdir(parents=True)
    # Write legacy 8-column header + row
    with csv_yol.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["shot", "take", "katman", "seed", "karar", "not", "izlendi", "kapi"])
        w.writeheader()
        w.writerow({"shot": "sc01_sh01", "take": "sc01_sh01__old__1", "katman": "unity",
                    "seed": "0", "karar": "SECILDI", "not": "eski", "izlendi": "evet", "kapi": "OK"})

    uk._take_log_ekle(tmp_path, "sc01_sh02", "sc01_sh02__unity__2")
    bm._take_log_ekle(tmp_path, "sc01_sh03", "sc01_sh03__omni__3", "omni")

    with csv_yol.open("r", encoding="utf-8", newline="") as f:
        r = csv.DictReader(f)
        assert r.fieldnames == _ortak.LOG_SUTUN
        assert len(r.fieldnames) == 19  # + gecis_farki (P3)
        rows = list(r)
    assert len(rows) == 3
    assert rows[0]["take"] == "sc01_sh01__old__1" and rows[0]["not"] == "eski" and rows[0]["karar"] == "SECILDI"
    # New rows never auto-select or auto-mark watched
    assert rows[1]["take"] == "sc01_sh02__unity__2" and rows[1]["karar"] == "" and rows[1]["izlendi"] == ""
    assert rows[2]["take"] == "sc01_sh03__omni__3" and rows[2]["karar"] == "" and rows[2]["izlendi"] == ""


# ---------------------------------------------------------------- 2. Timeline sync, dialogue ducking, RED TAKE, master clamp
def test_kesmeler_accounts_for_dissolve_and_fade_overlap(tmp_path):
    ed = {
        "fps": 24,
        "klipler": [
            {"shot": "sh01", "giris": 0, "cikis": 96},
            {"shot": "sh02", "giris": 0, "cikis": 96, "gecis": "dissolve", "gecis_sn": 0.5},
            {"shot": "sh03", "giris": 0, "cikis": 48, "gecis": "fade", "gecis_sn": 0.25},
        ],
    }
    kes, fps = _ortak.kesmeler(tmp_path, ed)
    assert fps == 24
    assert kes == [
        (0.0, 4.0, "sh01"),
        (3.5, 7.5, "sh02"),
        (7.25, 9.25, "sh03"),
    ]


def test_ses_seviye_ducks_music_for_dialogue_and_respects_zero_disable():
    sesler = [
        {"rol": "music", "yol": "m.wav", "at": 0.0, "kare": 240},
        {"rol": "dialogue", "yol": "d.wav", "at": 2.0, "sure": 1.5, "kare": 36},
    ]
    yeni = sv.seviyele(sesler, 24, tepe_olc=lambda y: -6.0)
    assert "kisma" in yeni[0]
    assert "norm_db" not in yeni[1]  # dialogue is not effect-normalized

    # Both effects and dialogue present -> min(ef, diy)
    sesler_both = sesler + [{"rol": "effects", "yol": "e.wav", "at": 0.5, "sure": 0.5, "kare": 12}]
    yeni_both = sv.seviyele(sesler_both, 24, tepe_olc=lambda y: -10.0)
    assert yeni_both[0]["kisma"].startswith("min(")
    assert yeni_both[2]["norm_db"] == 7.0

    # muzik_kisma_db == 0 disables ducking for both effects and dialogue
    yeni_off = sv.seviyele(sesler_both, 24, tepe_olc=lambda y: -10.0, kisma_db=0.0)
    assert "kisma" not in yeni_off[0]


def _make_mp4(yol, frames=24, with_audio=True):
    yol.parent.mkdir(parents=True, exist_ok=True)
    dur = frames / 24.0
    cmd = [FF, "-v", "error", "-y", "-f", "lavfi", "-i", f"color=c=blue:s=160x90:r=24:d={dur:.4f}"]
    if with_audio:
        cmd += ["-f", "lavfi", "-i", f"anullsrc=r=48000:cl=stereo:d={dur:.4f}", "-map", "0:v", "-map", "1:a", "-c:a", "aac"]
    else:
        cmd += ["-map", "0:v"]
    cmd += ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-frames:v", str(frames), str(yol)]
    subprocess.run(cmd, check=True, capture_output=True)


@ffmpeg_gerekli
def test_kurgu_cikar_red_take_check_covers_prefilled_take(tmp_path, monkeypatch, capsys):
    film = tmp_path / "red-film"
    (film / "05_kurgu").mkdir(parents=True)
    (film / "04_cekim" / "takes").mkdir(parents=True)
    (film / "00_brief").mkdir(parents=True)
    # 2.4+ hat surumu so RED TAKE gate is enforced
    _ortak.json_yaz(film / "onaylar.json", {"hat_surumu": "2.9.0", "onaylar": {}})
    mp4 = film / "04_cekim" / "takes" / "sc01_sh01__taslak__s42.mp4"
    _make_mp4(mp4, frames=24)
    _ortak.take_log_yaz(film, {
        "shot": "sc01_sh01", "take": "sc01_sh01__taslak__s42", "katman": "taslak",
        "kapi": "RED", "karar": "SECILDI", "not": "",
    })
    _ortak.json_yaz(film / "05_kurgu" / "edit.json", {
        "fps": 24, "cozunurluk": [160, 90],
        "klipler": [{"shot": "sc01_sh01", "take": "04_cekim/takes/sc01_sh01__taslak__s42.mp4", "giris": 0, "cikis": 24}],
    })
    (film / "03_previz").mkdir()
    _ortak.json_yaz(film / "03_previz" / "shotlist.json", {"fps": 24, "shots": [{"id": "sc01_sh01"}]})
    monkeypatch.setattr(sys, "argv", ["kurgu_cikar.py", str(film), "--render-yok"])
    try:
        kc.main()
    except SystemExit as exc:
        assert exc.code in (0, None)
    err = capsys.readouterr().err
    assert "RED TAKE KAPISI" in err and "engel degil" in err


@ffmpeg_gerekli
def test_kurgu_cikar_master_short_take_fails_without_clamp_onayla(tmp_path, monkeypatch):
    film = tmp_path / "clamp-film"
    (film / "05_kurgu").mkdir(parents=True)
    (film / "03_previz").mkdir(parents=True)
    (film / "04_cekim" / "takes").mkdir(parents=True)
    (film / "08_teslim" / "4k").mkdir(parents=True)
    _ortak.json_yaz(film / "onaylar.json", {"hat_surumu": "2.3.0", "onaylar": {}})
    _ortak.json_yaz(film / "03_previz" / "shotlist.json", {"fps": 24, "shots": [{"id": "sc01_sh01"}]})
    src = film / "04_cekim" / "takes" / "sc01_sh01__kilit__s42.mp4"
    m4k = film / "08_teslim" / "4k" / "sc01_sh01__kilit__s42.mp4"
    _make_mp4(src, frames=30)
    _make_mp4(m4k, frames=20)
    _ortak.json_yaz(film / "05_kurgu" / "edit.json", {
        "fps": 24, "cozunurluk": [1920, 1080],
        "klipler": [{"shot": "sc01_sh01", "take": "04_cekim/takes/sc01_sh01__kilit__s42.mp4", "giris": 0, "cikis": 30}],
    })

    # Without --clamp-onayla -> exit 2
    monkeypatch.setattr(sys, "argv", ["kurgu_cikar.py", str(film), "--surum", "master", "--motor", "optical", "--render-yok"])
    with pytest.raises(SystemExit) as exc:
        kc.main()
    assert exc.value.code == 2

    # With --clamp-onayla -> succeeds
    monkeypatch.setattr(sys, "argv", ["kurgu_cikar.py", str(film), "--surum", "master", "--motor", "optical", "--render-yok", "--clamp-onayla"])
    kc.main()


# ---------------------------------------------------------------- 3. Color/mastering, Blender, H3, Cloud
def test_unity_kareleri_paketle_rec709_and_codecs(tmp_path, monkeypatch):
    cmds = []
    monkeypatch.setattr(uk.subprocess, "run", lambda cmd, **kw: (cmds.append(cmd), types.SimpleNamespace(returncode=0, stderr=""))[1])
    uk._kareleri_paketle(tmp_path, tmp_path / "out_h264.mp4", 24)
    uk._kareleri_paketle(tmp_path, tmp_path / "out_hevc.mp4", 24, codec="hevc10")
    uk._kareleri_paketle(tmp_path, tmp_path / "out_prores.mov", 24, codec="prores")

    for cmd in cmds:
        assert "-vf" in cmd and "out_range=tv:out_color_matrix=bt709" in cmd[cmd.index("-vf") + 1]
    assert "libx264" in cmds[0]
    assert "libx265" in cmds[1] and "yuv420p10le" in cmds[1]
    assert "prores_ks" in cmds[2] and "yuv422p10le" in cmds[2]


def test_finish_rec709_conversion_and_master_codecs(tmp_path, monkeypatch):
    cmds = []
    monkeypatch.setattr(finish, "ff", lambda cmd: (cmds.append(cmd), types.SimpleNamespace(returncode=0, stdout="", stderr=""))[1])
    monkeypatch.setattr(finish, "_rife_bul", lambda model=None: (None, None))
    monkeypatch.setattr(finish, "probe", lambda p: {
        "streams": [{"codec_type": "video", "width": 1920, "height": 1080, "r_frame_rate": "24/1"}],
        "format": {"duration": "2.0"},
    })
    monkeypatch.setattr(finish, "text_png", lambda *a, **k: str(tmp_path / "lbl.png"))

    # interp --engine ffmpeg includes Rec.709 scale conversion
    finish.cmd_interp(types.SimpleNamespace(input="in.mp4", o="out.mp4", fps=48, engine="ffmpeg", model="rife-v4.6", codec="hevc10"))
    assert "scale=iw:ih:out_range=tv:out_color_matrix=bt709" in cmds[-1][cmds[-1].index("-vf") + 1]
    assert "libx265" in cmds[-1]

    # export with size=None (prores_master) includes Rec.709 scale conversion
    finish.cmd_export(types.SimpleNamespace(input="in.mp4", o=str(tmp_path / "exp"), preset="prores_master", loudnorm=False))
    assert "-vf" in cmds[-1] and "scale=iw:ih:out_range=tv:out_color_matrix=bt709" in cmds[-1][cmds[-1].index("-vf") + 1]

    # label with --codec hevc10 keeps 10-bit
    finish.cmd_label(types.SimpleNamespace(input="in.mp4", o="out.mp4", text="AI", seconds=0, font=None, codec="hevc10"))
    assert "libx265" in cmds[-1] and "yuv420p10le" in cmds[-1]

    # join with missing audio stream + --codec prores synthesizes silence and uses prores_ks
    finish.cmd_join(types.SimpleNamespace(inputs=["a.mp4", "b.mp4"], o="joined.mov", codec="prores"))
    fc = cmds[-1][cmds[-1].index("-filter_complex") + 1]
    assert "aevalsrc=0|0" in fc and "prores_ks" in cmds[-1] and "yuv422p10le" in cmds[-1]


def test_blender_kopru_cleans_stale_frames_before_render(tmp_path, monkeypatch):
    film = tmp_path / "bl-film"
    (film / "03_previz").mkdir(parents=True)
    _ortak.json_yaz(film / "continuity.json", {"objects": {}, "characters": {}, "locations": {}})
    _ortak.json_yaz(film / "03_previz" / "shotlist.json", {"fps": 24, "shots": [{"id": "sh01", "duration_s": 0.1}]})
    frames_dir = film / "04_cekim" / "blender" / "sh01" / "frames"
    frames_dir.mkdir(parents=True)
    stale = frames_dir / "frame_00099.png"
    stale.write_bytes(b"STALE")

    seen_before = {}

    def sahte(cmd, job):
        seen_before["stale_exists"] = stale.exists()
        (frames_dir / "frame_00001.png").write_bytes(b"\x89PNG")
        return 0, "", ""

    monkeypatch.setattr(bko, "_kareleri_paketle", lambda d, h, fps: Path(h).write_bytes(b"mp4"))
    bko.cekim(film, "sh01", onay=True, calistir=sahte, blender="/x/Blender")
    assert seen_before["stale_exists"] is False


def test_blender_eevee_dynamic_detection_in_render_and_donanim():
    for fname in ("_blender_render.py", "_blender_donanim.py"):
        src = (SCRIPTS_DIR / fname).read_text(encoding="utf-8")
        assert "BLENDER_EEVEE_NEXT" in src and "enum_items" in src
        # Execute _eevee_motoru in isolation with fake scene objects
        ns = {}
        start = src.index("def _eevee_motoru(")
        end = src.index("\ndef ", start + 1)
        exec(src[start:end], ns)
        fn = ns["_eevee_motoru"]

        def _fake_scene(ids):
            items = [types.SimpleNamespace(identifier=i) for i in ids]
            return types.SimpleNamespace(render=types.SimpleNamespace(
                bl_rna=types.SimpleNamespace(properties={"engine": types.SimpleNamespace(enum_items=items)})
            ))

        assert fn(_fake_scene(["CYCLES", "BLENDER_EEVEE_NEXT"])) == "BLENDER_EEVEE_NEXT"
        assert fn(_fake_scene(["CYCLES", "BLENDER_EEVEE"])) == "BLENDER_EEVEE"


def test_cekim_kuyrugu_end_keyframe_resolution_gate(monkeypatch):
    monkeypatch.setattr(ck, "goruntu_genislik", lambda yol: 640)
    with pytest.raises(SystemExit) as exc:
        ck.kilit_keyframe_kontrol("kilit", ("end_keyframe", "/tmp/small.png"), zorla=False)
    assert exc.value.code == 3
    # zorla=True bypasses
    ck.kilit_keyframe_kontrol("kilit", ("end_keyframe", "/tmp/small.png"), zorla=True)


def test_bulut_motor_h3_region_gate_fal_t2v_2xx_and_batch_catch(tmp_path, monkeypatch):
    film = tmp_path / "cloud-film"
    (film / "03_previz").mkdir(parents=True)
    _ortak.json_yaz(film / "continuity.json", {})
    _ortak.json_yaz(film / "03_previz" / "shotlist.json", {
        "aspect": "16:9", "territory": ["US"], "h3_lisans_kabul": True,
        "shots": [{"id": "sh01", "action": "test"}, {"id": "sh02", "action": "test 2"}],
    })
    depo = tmp_path / "cloud.json"
    _ortak.json_yaz(depo, {"minimax_h3": "k1", "fal_ai": "k2", "higgsfield": "k3"})
    monkeypatch.setattr(bm, "CLOUD_APIS_PATH", depo)
    monkeypatch.setattr(bm, "_bekle", lambda _s: None)

    # 1. minimax_h3 enforces territory gate
    with pytest.raises(RuntimeError, match="BOLGE/LISANS KAPISI"):
        bm.video_cek(film, "sh01", "minimax_h3")

    # 2. test_baglanti requires 2xx (rejects 400/500)
    monkeypatch.setattr(bm, "_http_json", lambda *a, **k: (500, {}))
    for prov in ("minimax_h3", "fal_ai", "higgsfield"):
        assert bm.test_baglanti(prov)["ok"] is False
    monkeypatch.setattr(bm, "_http_json", lambda *a, **k: (400, {}))
    assert bm.test_baglanti("minimax_h3")["ok"] is False

    # 3. fal_ai switches to /text-to-video when kf_yol is None
    urls = []
    def sahte_fal(url, method="GET", headers=None, body=None, timeout=30):
        urls.append(url)
        if method == "POST":
            return 200, {"status_url": "https://fal.ex/st", "response_url": "https://fal.ex/res"}
        if url.endswith("/st"):
            return 200, {"status": "COMPLETED"}
        return 200, {"video": {"url": "https://fal.ex/v.mp4"}}

    monkeypatch.setattr(bm, "_http_json", sahte_fal)
    monkeypatch.setattr(bm, "_http_istek", lambda *a, **k: (200, b"mp4bytes"))
    bm.video_cek(film, "sh01", "fal_ai", poll_aralik=0, max_poll=2)
    assert urls[0].endswith("/text-to-video")

    # 4. batch loop catches URLError/TimeoutError/OSError per shot and continues
    calls = []
    def flaky_cek(f, sid, motor, sure_sn=6):
        calls.append(sid)
        if sid == "sh01":
            raise urllib.error.URLError("timeout")
        return {"ok": True, "shot": sid}

    monkeypatch.setattr(bm, "video_cek", flaky_cek)
    with pytest.raises(SystemExit) as exc:
        bm.main(["cekim", str(film), "--motor", "fal_ai", "--json"])
    assert exc.value.code == 1
    assert calls == ["sh01", "sh02"]


# ---------------------------------------------------------------- 4. Audio/CLI hygiene, kod, doctor
@ffmpeg_gerekli
def test_mix_silent_audio_and_layer_without_audio_stream(tmp_path):
    # Silent wav for cmd_master (integrated_lufs == -inf) -> must not crash, creates parent dir
    silent = tmp_path / "silent.wav"
    subprocess.run([FF, "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo:d=1",
                    "-c:a", "pcm_s24le", str(silent)], check=True)
    out_wav = tmp_path / "nested" / "master.wav"
    mix.cmd_master(types.SimpleNamespace(input=str(silent), o=str(out_wav), target="youtube", audio_only=True))
    assert out_wav.is_file()

    # Video without audio stream + layer --add -> creates parent dir and mixes cleanly
    vid = tmp_path / "no_audio.mp4"
    _make_mp4(vid, frames=24, with_audio=False)
    sfx = tmp_path / "tone.wav"
    subprocess.run([FF, "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=440:d=0.5",
                    "-c:a", "pcm_s24le", str(sfx)], check=True)
    out_vid = tmp_path / "nested2" / "layered.mp4"
    mix.cmd_layer(types.SimpleNamespace(video=str(vid), add=[f"{sfx}@0.1:-3"], o=str(out_vid)))
    assert out_vid.is_file() and mix._video_ses_var(out_vid)


@ffmpeg_gerekli
def test_besteci_birlestir_creates_parent_dir_and_preserves_fades_and_sure(tmp_path):
    film = tmp_path / "score-film"
    (film / "05_kurgu").mkdir(parents=True)
    (film / "06_ses" / "cues" / "1M1").mkdir(parents=True)
    wav = film / "06_ses" / "cues" / "1M1" / "aday.wav"
    subprocess.run([FF, "-v", "error", "-y", "-f", "lavfi", "-i", "sine=f=220:d=5",
                    "-c:a", "pcm_s24le", str(wav)], check=True)
    _ortak.json_yaz(film / "05_kurgu" / "edit.json", {"fps": 24, "klipler": [], "ses": []})
    _ortak.json_yaz(film / "06_ses" / "cue_sheet.json", {
        "fps": 24,
        "cues": [{
            "id": "1M1", "giris": 0.0, "cikis": 3.0, "giris_bicimi": "yumusak",
            "cikis_bicimi": "yumusak", "kuyruk_sn": 1.5, "gain_db": -2,
            "secili": "06_ses/cues/1M1/aday.wav",
        }],
    })
    besteci.k_birlestir(types.SimpleNamespace(film=str(film)))
    assert (film / "06_ses" / "muzik" / "MX_tam.wav").is_file()
    ed = _ortak.json_oku(film / "05_kurgu" / "edit.json")
    mx = [s for s in ed["ses"] if s.get("rol") == "music"]
    assert len(mx) == 1
    assert mx[0]["fade_in"] == 1.5 and mx[0]["fade_out"] == 1.5 and mx[0]["sure"] == 4.5


def test_ses_tts_chatterbox_cleans_tempdir_on_error(tmp_path, monkeypatch):
    created = []
    orig_td = ses.tempfile.TemporaryDirectory

    class SpyTD(orig_td):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            created.append(Path(self.name))

    monkeypatch.setattr(ses.tempfile, "TemporaryDirectory", SpyTD)
    monkeypatch.setattr(ses.subprocess, "run", lambda *a, **k: types.SimpleNamespace(returncode=1, stdout="", stderr="boom"))
    with pytest.raises(SystemExit):
        ses.tts_chatterbox("merhaba", "tr", None, str(tmp_path / "vo.wav"), dry=False)
    assert created and not created[0].exists()


def test_kod_capture_bul_searches_all_agent_dirs_and_maps_21x9_4x5(tmp_path, monkeypatch):
    monkeypatch.delenv("CINECODE_CAPTURE", raising=False)
    monkeypatch.setattr(Path, "home", classmethod(lambda cls: tmp_path))
    assert kod.capture_bul() is None

    for rel in (".codex/skills", ".gemini/config/skills", ".agents/skills"):
        cap = tmp_path / rel / "cinecode" / "scripts" / "capture.mjs"
        cap.parent.mkdir(parents=True, exist_ok=True)
        cap.write_text("// ok\n", encoding="utf-8")
        assert kod.capture_bul() == cap
        cap.unlink()

    assert kod.ORAN_BOYUT["21:9"] == "1920x804"
    assert kod.ORAN_BOYUT["4:5"] == "1080x1350"


def test_doctor_includes_optional_blender_node_pysubs2_scenedetect(capsys, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["doctor.py", "--json"])
    with pytest.raises(SystemExit):
        doctor.main()
    data = json.loads(capsys.readouterr().out)
    by_name = {x["ad"]: x for x in data}
    for name in ("blender", "node", "pysubs2", "scenedetect"):
        assert name in by_name and by_name[name]["seviye"] == "OPSIYONEL"

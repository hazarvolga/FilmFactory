"""Regression tests for Track 2 top-button (`oto.adim`) Durak 2/3 & storyboard auto-approval fixes."""
import json
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import oto  # noqa: E402


def _make_durak1_complete_film(tmp_path: Path) -> Path:
    film = tmp_path / "top_btn_film"
    (film / "00_brief").mkdir(parents=True)
    (film / "02_senaryo").mkdir(parents=True)
    (film / "03_previz" / "keyframes").mkdir(parents=True)
    (film / "06_ses" / "muzik" / "cues" / "1M1").mkdir(parents=True)
    (film / "08_teslim" / "masters").mkdir(parents=True)
    (film / "00_brief" / "brief.md").write_text(
        "- Amac: test\n- Sure: 10s\n- Platform: YouTube\n- Gosterim bolgesi: TR\n- GPU butcesi: 1h\n",
        encoding="utf-8",
    )
    (film / "00_brief" / "anlatim.md").write_text("Firtinali denizde kalyon.", encoding="utf-8")
    (film / "02_senaryo" / "sinopsis.md").write_text("Sinopsis.", encoding="utf-8")
    (film / "02_senaryo" / "hikaye.json").write_text(
        json.dumps({"sinopsis": {"durum": "onayli"}, "senaryo": {"durum": "onayli"}}),
        encoding="utf-8",
    )
    (film / "02_senaryo" / "senaryo.json").write_text(
        json.dumps({"sahneler": [{"no": 1, "baslik": "S1", "metin": "Detay"}]}),
        encoding="utf-8",
    )
    (film / "continuity.json").write_text(
        json.dumps({"locations": {"deniz": {"description": "Stormy sea", "ref": "01_bible/ref.png"}}}),
        encoding="utf-8",
    )
    kf = film / "03_previz" / "keyframes" / "sc01_sh01__ref__s42.png"
    kf.write_bytes(b"\x89PNG\r\n\x1a\n")
    (film / "03_previz" / "shotlist.json").write_text(
        json.dumps({
            "film": "top_btn_film",
            "fps": 24,
            "aspect": "16:9",
            "shots": [
                {
                    "id": "sc01_sh01",
                    "engine": "h3",
                    "purpose": "Kalyon",
                    "keyframe": "03_previz/keyframes/sc01_sh01__ref__s42.png",
                    "niyet": {"soz": "Kalyon", "baslangic": "Galleon"},
                }
            ],
        }),
        encoding="utf-8",
    )
    (film / "06_ses" / "cue_sheet.json").write_text(
        json.dumps({"cues": [{"id": "1M1", "tema": "A"}]}),
        encoding="utf-8",
    )
    (film / "03_previz" / "storyboard_p01.png").write_bytes(b"\x89PNG\r\n\x1a\n")
    oto._oto_bayrak(film, baglanti_tamam=True)
    return film


def test_adim_executes_durak2_muzik_sfx_and_durak3_lisans(tmp_path):
    film = _make_durak1_complete_film(tmp_path)
    calls = []

    def fake_runner(komut, args):
        calls.append((komut, list(args)))
        if komut == "besteci" and args[0] == "uret":
            wav = film / "06_ses" / "muzik" / "cues" / "1M1" / "aday_01.wav"
            wav.write_bytes(b"RIFF")
        if komut == "besteci" and args[0] == "sec":
            cs_p = film / "06_ses" / "cue_sheet.json"
            cs = json.loads(cs_p.read_text(encoding="utf-8"))
            cs["cues"][0]["secili"] = "06_ses/muzik/cues/1M1/aday_01.wav"
            cs_p.write_text(json.dumps(cs), encoding="utf-8")
        if komut == "lisans":
            (film / "08_teslim" / "LICENSE_REPORT.md").write_text("# License\n", encoding="utf-8")
        return 0, "ok", ""

    # Step 1: Durak 2 `muzik`
    rc1, r1 = oto.adim(film, onayla=True, calistir=fake_runner)
    assert rc1 == 0
    assert any(k == "besteci" and a[0] == "uret" for k, a in calls)
    assert next(x for x in r1["adimlar"] if x["id"] == "muzik")["durum"] == "tamam"

    # Step 2: Durak 2 `sfx`
    rc2, r2 = oto.adim(film, onayla=True, calistir=fake_runner)
    assert rc2 == 0
    assert any(k == "hikaye" and a[0] == "sfx-oner" for k, a in calls)
    assert next(x for x in r2["adimlar"] if x["id"] == "sfx")["durum"] == "tamam"

    # Seed cekim, kurgu, master so next pending step is Durak 3 `lisans`
    (film / "04_cekim").mkdir(parents=True, exist_ok=True)
    (film / "04_cekim" / "take-log.csv").write_text("shot,katman,take,karar\nsc01_sh01,taslak,t1,SECILDI\n", encoding="utf-8")
    (film / "05_kurgu" / "rough").mkdir(parents=True, exist_ok=True)
    (film / "05_kurgu" / "edit.json").write_text(json.dumps({"klipler": [{"shot": "sc01_sh01", "take": "t1.mp4"}]}), encoding="utf-8")
    (film / "05_kurgu" / "rough" / "rough.mp4").write_bytes(b"mp4")
    (film / "08_teslim" / "masters" / "master.mp4").write_bytes(b"mp4")

    rc3, r3 = oto.adim(film, onayla=True, calistir=fake_runner)
    assert rc3 == 0
    assert any(k == "lisans" for k, _ in calls)
    assert next(x for x in r3["adimlar"] if x["id"] == "lisans")["durum"] == "tamam"


def test_storyboard_tahta_step_auto_approves_storyboard(tmp_path):
    film = _make_durak1_complete_film(tmp_path)
    (film / "03_previz" / "storyboard_p01.png").unlink()
    calls = []

    def fake_runner(komut, args):
        calls.append((komut, list(args)))
        if komut == "storyboard" and args[0] == "tahta":
            (film / "03_previz" / "storyboard_p01.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        return 0, "ok", ""

    err = oto._durak1_adim_yurut(film, "storyboard_tahta", "bekliyor", fake_runner, [], [])
    assert err is None
    onay_calls = [a for k, a in calls if k == "onay" and a[0] == "ver" and "storyboard" in a]
    assert len(onay_calls) == 1
    assert onay_calls[0][onay_calls[0].index("--kaynak") + 1] == "otomatik"


def test_adim_senaryo_recognizes_detay_and_auto_approves_without_looping(tmp_path):
    film = _make_durak1_complete_film(tmp_path)
    # Reset senaryo to detailed (detay=True, olay=...) but NOT yet approved in hikaye.json
    (film / "02_senaryo" / "hikaye.json").write_text(
        json.dumps({"sinopsis": {"durum": "onayli"}, "senaryo": {"durum": "taslak"}}),
        encoding="utf-8",
    )
    (film / "02_senaryo" / "senaryo.json").write_text(
        json.dumps({"sahneler": [{"no": 1, "baslik": "S1", "detay": True, "olay": "Kalyon dalgayi yarar."}]}),
        encoding="utf-8",
    )
    oto._oto_bayrak(film, baglanti_tamam=False)

    rapor0 = oto.durum_hesapla(film)
    assert next(x for x in rapor0["adimlar"] if x["id"] == "senaryo")["durum"] == "hazir"

    calls = []

    def fake_runner(komut, args):
        calls.append((komut, list(args)))
        if komut == "hikaye" and args[0] == "onayla" and args[2] == "senaryo":
            h = json.loads((film / "02_senaryo" / "hikaye.json").read_text(encoding="utf-8"))
            h["senaryo"] = {"durum": "onayli", "kaynak": "otomatik"}
            (film / "02_senaryo" / "hikaye.json").write_text(json.dumps(h), encoding="utf-8")
            return 0, "ok", ""
        if komut == "hikaye" and args[0] == "baglanti":
            return 0, json.dumps({"temiz": True, "sorunlar": [], "yeni_oneriler": []}), ""
        return 0, "ok", ""

    rc, r = oto.adim(film, onayla=True, otomatik_onay=True, calistir=fake_runner)    # acik izin: eski otomatik onay davranisi
    assert rc == 0
    assert next(x for x in r["adimlar"] if x["id"] == "senaryo")["durum"] == "tamam"
    assert next(x for x in r["adimlar"] if x["id"] == "baglanti")["durum"] == "tamam"


def test_kaynaklar_not_green_before_sureklilik_done(tmp_path):
    film = _make_durak1_complete_film(tmp_path)
    (film / "continuity.json").write_text(
        json.dumps({"characters": {}, "locations": {}, "objects": {}, "time_of_day": {}}),
        encoding="utf-8",
    )
    rapor = oto.durum_hesapla(film)
    assert next(x for x in rapor["adimlar"] if x["id"] == "sureklilik")["durum"] == "bekliyor"
    assert next(x for x in rapor["adimlar"] if x["id"] == "kaynaklar")["durum"] == "bekliyor"


def test_referanslar_all_failed_returns_error_and_preserves_uyarilar(tmp_path):
    film = _make_durak1_complete_film(tmp_path)
    (film / "continuity.json").write_text(
        json.dumps({"locations": {"deniz": {"description": "Vast stormy ocean swells at night under dark thunderclouds with heavy wind-driven rain and foam"}}}),
        encoding="utf-8",
    )

    def fail_503(komut, args):
        return 3, "", "503 Service Unavailable (OOM)"

    rc, r = oto.adim(film, onayla=True, calistir=fail_503)
    assert rc == 1
    assert r["durum"] == "hata"
    assert "0/1 referans" in (r["son_hata"] or "")
    assert any("503" in u for u in r["uyarilar"])


def test_mlx_dil_modellerini_bosalt_unloads_llm_but_keeps_flux(monkeypatch):
    import io
    import json as _json
    import urllib.request

    calls = []

    class _Resp(io.BytesIO):
        def __enter__(self):
            return self
        def __exit__(self, *a):
            return False

    def fake_urlopen(req, timeout=2.5):
        if isinstance(req, str) and req.endswith("/v1/models"):
            payload = {
                "data": [
                    {"id": "mlx-community/gemma-4-e4b-it-4bit", "loaded": True, "bytes_resident": 5_000_000_000},
                    {"id": "FLUX.2-klein-4B-mflux-4bit", "loaded": True, "bytes_resident": 4_000_000_000},
                    {"id": "mlx-community/unloaded-llm", "loaded": False, "bytes_resident": 0},
                ]
            }
            return _Resp(_json.dumps(payload).encode("utf-8"))
        body = _json.loads(req.data.decode("utf-8"))
        calls.append(body["model"])
        return _Resp(b'{"status":"ok"}')

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    unloaded = oto._mlx_dil_modellerini_bosalt(bekle_sn=0)
    assert unloaded == ["mlx-community/gemma-4-e4b-it-4bit"]
    assert calls == ["mlx-community/gemma-4-e4b-it-4bit"]


def test_durak2_onaylari_hazirla_approves_clean_kf_and_storyboard_skips_flagged(tmp_path):
    film = tmp_path / "f"
    (film / "03_previz" / "keyframes").mkdir(parents=True)
    kf1 = film / "03_previz" / "keyframes" / "sc01_sh01__ref__s42.png"
    kf2 = film / "03_previz" / "keyframes" / "sc01_sh02__ref__s42.png"
    kf1.write_bytes(b"png1")
    kf2.write_bytes(b"png2")
    (film / "03_previz" / "storyboard_p1.png").write_bytes(b"board")
    (film / "03_previz" / "shotlist.json").write_text(
        json.dumps({
            "shots": [
                {"id": "sc01_sh01", "engine": "h3", "keyframe": "03_previz/keyframes/sc01_sh01__ref__s42.png"},
                {"id": "sc01_sh02", "engine": "h3", "keyframe": "03_previz/keyframes/sc01_sh02__ref__s42.png", "keyframe_kontrol": "gerekli"},
            ]
        }),
        encoding="utf-8",
    )
    calls = []

    def fake_run(cmd, args):
        calls.append((cmd, args))
        return 0, "", ""

    oto._durak2_onaylari_hazirla(film, fake_run, [])
    kf_calls = [a for c, a in calls if c == "onay" and "keyframe" in a]
    sb_calls = [a for c, a in calls if c == "onay" and "storyboard" in a]
    assert len(kf_calls) == 0
    assert len(sb_calls) == 1 and "--kaynak" in sb_calls[0] and "otomatik" in sb_calls[0]


def test_durak2_onaylari_hazirla_generates_missing_flf2v_end_keyframe(tmp_path):
    film = tmp_path / "f"
    (film / "03_previz" / "keyframes").mkdir(parents=True)
    kf = film / "03_previz" / "keyframes" / "sc01_sh02__ref__s42.png"
    end_kf = film / "03_previz" / "keyframes" / "sc01_sh02_end__ref__s42.png"
    kf.write_bytes(b"png_start")
    (film / "03_previz" / "shotlist.json").write_text(
        json.dumps({
            "shots": [
                {
                    "id": "sc01_sh02",
                    "engine": "h3",
                    "keyframe": "03_previz/keyframes/sc01_sh02__ref__s42.png",
                    "niyet": {"plan_turu": "darbe"},
                },
            ]
        }),
        encoding="utf-8",
    )
    calls = []

    def fake_run(cmd, args):
        calls.append((cmd, args))
        if cmd == "gorsel" and "--hangi" in args and "bitis" in args:
            end_kf.write_bytes(b"png_end")
            return 0, f"keyframe adayi: {end_kf}\n", ""
        return 0, "", ""

    oto._durak2_onaylari_hazirla(film, fake_run, [], [])
    bitis_calls = [a for c, a in calls if c == "gorsel" and "bitis" in a]
    kf_onay_calls = [a for c, a in calls if c == "onay" and "keyframe" in a]
    assert len(bitis_calls) == 1
    assert len(kf_onay_calls) == 0
    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    assert sl["shots"][0]["end_keyframe"] == "03_previz/keyframes/sc01_sh02_end__ref__s42.png"


def test_mlx_bellek_sorunu_allows_idle_metal_cache_when_no_models_loaded(monkeypatch):
    import _kapi

    monkeypatch.setattr(_kapi, "_mlx_yuklu_model_var_mi", lambda: False)
    assert _kapi.mlx_bellek_sorunu(4.5) == ""
    assert _kapi.mlx_bellek_sorunu(20.0) == ""
    assert "20.5 GB" in _kapi.mlx_bellek_sorunu(20.5)

    monkeypatch.setattr(_kapi, "_mlx_yuklu_model_var_mi", lambda: True)
    assert "4.5 GB" in _kapi.mlx_bellek_sorunu(4.5)


def test_kesilemez_anlari_isaretle_marks_peak_frame_from_hareket(tmp_path):
    film = tmp_path / "f"
    (film / "03_previz").mkdir(parents=True)
    (film / "05_kurgu").mkdir(parents=True)
    (film / "03_previz" / "shotlist.json").write_text(
        json.dumps({
            "shots": [
                {"id": "sc01_sh02", "engine": "h3", "niyet": {"plan_turu": "darbe", "kesilemez": True}},
            ]
        }),
        encoding="utf-8",
    )
    (film / "05_kurgu" / "edit.json").write_text(
        json.dumps({
            "fps": 24,
            "klipler": [{"shot": "sc01_sh02", "take": "04_cekim/takes/sc01_sh02__taslak__s42.mp4"}],
        }),
        encoding="utf-8",
    )
    (film / "05_kurgu" / "hareket.json").write_text(
        json.dumps({
            "04_cekim/takes/sc01_sh02__taslak__s42.mp4": {"shot": "sc01_sh02", "tepe_sn": 0.5},
        }),
        encoding="utf-8",
    )
    calls = []

    def fake_run(cmd, args):
        calls.append((cmd, args))
        return 0, "", ""

    oto._kesilemez_anlari_isaretle(film, fake_run, [])
    assert len(calls) == 1
    cmd, args = calls[0]
    assert cmd == "niyet" and args[0] == "an" and "sc01_sh02" in args and "--kare" in args and "12" in args

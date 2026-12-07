"""7/7 Bulut Motoru (bulut_motor.py) + sinema.py bulut + colab notebook testleri (tamami mock HTTP)."""
import csv
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import bulut_motor as bm  # noqa: E402
import sinema  # noqa: E402


def _film_hazirla(tmp_path):
    film = tmp_path / "bulut-test"
    (film / "03_previz" / "keyframes").mkdir(parents=True)
    (film / "01_bible" / "referans" / "nesne").mkdir(parents=True)
    kf = film / "03_previz" / "keyframes" / "sc01_sh01__ref__s42.png"
    kf.write_bytes(b"\x89PNG\r\n\x1a\nfake")
    obj_ref = film / "01_bible" / "referans" / "nesne" / "fener__gorunum__s42.png"
    obj_ref.write_bytes(b"\x89PNG\r\n\x1a\nfake")
    (film / "continuity.json").write_text(json.dumps({
        "locations": {"sea": {"description": "dark foggy sea"}},
        "time_of_day": {"night": {"description": "foggy night"}},
        "objects": {"fener": {"description": "old stone lighthouse", "ref": "01_bible/referans/nesne/fener__gorunum__s42.png"}},
        "capture_lock": "35mm natural light",
        "grade_lock": "neutral cool tones",
    }), encoding="utf-8")
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({
        "aspect": "16:9",
        "territory": ["TR"],
        "h3_lisans_kabul": True,
        "shots": [{
            "id": "sc01_sh01", "size": "Wide shot", "angle": "eye level", "move": "static",
            "location": "sea", "time": "night", "props": ["fener"],
            "action": "Old stone lighthouse slowly rotates its golden beam across dark waves",
            "start_state": "Wide shot of stone lighthouse on foggy coast",
            "keyframe": "03_previz/keyframes/sc01_sh01__ref__s42.png",
        }],
    }), encoding="utf-8")
    return film


def _sahte_depo(tmp_path, monkeypatch, anahtarlar):
    p = tmp_path / "cloud_apis.json"
    p.write_text(json.dumps(anahtarlar), encoding="utf-8")
    monkeypatch.setattr(bm, "CLOUD_APIS_PATH", p)
    for env in bm.ENV_MAP.values():
        if env:
            monkeypatch.delenv(env, raising=False)


def test_sinema_bulut_komutu_ve_colab_notebook_gecerli():
    assert sinema.KOMUT["bulut"] == "bulut_motor.py"
    assert bm.COLAB_NOTEBOOK.is_file()
    nb = json.loads(bm.COLAB_NOTEBOOK.read_text(encoding="utf-8"))
    assert nb["nbformat"] == 4 and len(nb["cells"]) >= 5
    kaynak = "\n".join("".join(c.get("source") or []) for c in nb["cells"])
    assert "SeedVR2" in kaynak and "yuv420p10le" in kaynak and "bt709" in kaynak


def test_baglanti_tum_7_saglayici_dogrulanir(tmp_path, monkeypatch):
    _sahte_depo(tmp_path, monkeypatch, {
        "google_ai": "AIzaSyTestKey123456",
        "elevenlabs": "el_test_key_123456",
        "meshy_3d": "msy_test_key_123456",
        "minimax_h3": "mm_test_key_123456",
        "fal_ai": "fal_test_key_123456",
        "higgsfield": "hf_test_key_123456",
    })
    monkeypatch.setattr(bm, "_http_json", lambda url, method="GET", headers=None, body=None, timeout=30: (200, {"ok": True}))
    for prov in bm.ALL_PROVIDERS:
        res = bm.test_baglanti(prov)
        assert res["ok"] is True and res["provider"] == prov

    # 401/403 gecersiz anahtar olarak reddedilir
    monkeypatch.setattr(bm, "_http_json", lambda url, method="GET", headers=None, body=None, timeout=30: (401, {}))
    for prov in ("google_ai", "elevenlabs", "meshy_3d", "minimax_h3", "fal_ai", "higgsfield"):
        res = bm.test_baglanti(prov)
        assert res["ok"] is False and "401" in res["message"]


def test_video_cek_veo3_minimax_fal_higgsfield(tmp_path, monkeypatch):
    film = _film_hazirla(tmp_path)
    _sahte_depo(tmp_path, monkeypatch, {
        "google_ai": "AIzaSyTestKey123456",
        "minimax_h3": "mm_test_key_123456",
        "fal_ai": "fal_test_key_123456",
        "higgsfield": "hf_test_key_123456",
    })
    monkeypatch.setattr(bm, "_bekle", lambda _s: None)

    def sahte_json(url, method="GET", headers=None, body=None, timeout=30):
        if url.endswith("/v1beta/interactions"):
            return 200, {"status": "completed", "steps": [{"type": "model_output", "content": [
                {"type": "video", "mime_type": "video/mp4", "uri": "https://dl.example/omni.mp4"}]}]}
        if "v1/video_generation" in url:
            return 200, {"task_id": "mm-task-1"}
        if "query/video_generation" in url:
            return 200, {"status": "Success", "file_id": "mm-file-1"}
        if "files/retrieve" in url:
            return 200, {"file": {"download_url": "https://dl.example/mm.mp4"}}
        if "queue.fal.run" in url and method == "POST":
            return 200, {"status_url": "https://fal.example/status", "response_url": "https://fal.example/res"}
        if "fal.example/status" in url:
            return 200, {"status": "COMPLETED"}
        if "fal.example/res" in url:
            return 200, {"video": {"url": "https://dl.example/fal.mp4"}}
        if "platform.higgsfield.ai/v1/video/generations" in url and method == "POST":
            return 200, {"id": "hf-1"}
        if "platform.higgsfield.ai/v1/video/generations/hf-1" in url:
            return 200, {"status": "completed", "video_url": "https://dl.example/hf.mp4"}
        return 404, {}

    monkeypatch.setattr(bm, "_http_json", sahte_json)
    monkeypatch.setattr(bm, "_http_istek", lambda url, method="GET", headers=None, body=None, timeout=30: (200, b"\x00\x00\x00\x18ftypmp42"))

    for prov, beklenen_katman in (("google_ai", "omni"), ("minimax_h3", "minimax_h3"), ("fal_ai", "fal_ai"), ("higgsfield", "higgsfield")):
        res = bm.video_cek(film, "sc01_sh01", prov, sure_sn=6, poll_aralik=0, max_poll=3)
        assert res["ok"] is True and res["katman"] == beklenen_katman
        assert (film / res["rel_path"]).is_file()

    with (film / "04_cekim" / "take-log.csv").open("r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 4
    assert {r["katman"] for r in rows} == {"omni", "minimax_h3", "fal_ai", "higgsfield"}
    assert all(r["karar"] == "" and r["izlendi"] == "" for r in rows)


def test_glb_meshy_ve_ses_elevenlabs(tmp_path, monkeypatch):
    film = _film_hazirla(tmp_path)
    _sahte_depo(tmp_path, monkeypatch, {"meshy_3d": "msy_test_123456", "elevenlabs": "el_test_123456"})
    monkeypatch.setattr(bm, "_bekle", lambda _s: None)

    def sahte_json(url, method="GET", headers=None, body=None, timeout=30):
        if "image-to-3d" in url and method == "POST":
            return 200, {"result": "meshy-task-1"}
        if "image-to-3d/meshy-task-1" in url:
            return 200, {"status": "SUCCEEDED", "model_urls": {"glb": "https://dl.example/fener.glb"}}
        return 404, {}

    monkeypatch.setattr(bm, "_http_json", sahte_json)
    monkeypatch.setattr(bm, "_http_istek", lambda url, method="GET", headers=None, body=None, timeout=30: (200, b"glTFbinarydata"))

    g = bm.glb_uret_meshy(film, "fener", grup="objects", poll_aralik=0, max_poll=3)
    assert g["ok"] is True and (film / g["glb"]).is_file()
    cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    assert cont["objects"]["fener"]["glb"] == "01_bible/referans/nesne/fener.glb"
    assert cont["objects"]["fener"]["kaynak_glb"] == "meshy"

    s = bm.ses_uret_elevenlabs(film, "Merhaba sinema dunyasi.", cikti_ad="vo_test")
    assert s["ok"] is True and (film / s["rel_path"]).is_file()


def test_google_video_gemini_omni_flash_interactions_ile_cekilir(tmp_path, monkeypatch):
    """Veo, Gemini API'de 22.10.2026'da kapandi (veo-3.0-generate-001 -> HTTP 404, yanki-7 denemesi 29.11.2026). Google yolu
    gemini-omni-1.2-flash + Interactions API kullanir: anahtar baslikta (URL'de degil), keyframe ilk kare, sure 3-15 sn."""
    import base64
    film = _film_hazirla(tmp_path)
    _sahte_depo(tmp_path, monkeypatch, {"google_ai": "AIzaSyTestKey123456"})
    kf = film / "03_previz" / "keyframes" / "kf.png"
    kf.parent.mkdir(parents=True, exist_ok=True)
    kf.write_bytes(b"\x89PNG\r\n\x1a\n" + b"0" * 32)
    sl_yol = film / "03_previz" / "shotlist.json"
    sl = json.loads(sl_yol.read_text(encoding="utf-8"))
    sl["aspect"] = "21:9"
    sl["shots"][0]["keyframe"] = "03_previz/keyframes/kf.png"
    sl_yol.write_text(json.dumps(sl), encoding="utf-8")
    cagrilar = []

    def sahte_json(url, method="GET", headers=None, body=None, timeout=30):
        cagrilar.append((url, method, headers, body, timeout))
        return 200, {"status": "completed", "steps": [
            {"type": "thought", "content": [{"type": "thought", "text": "..."}]},
            {"type": "model_output", "content": [{"type": "video", "mime_type": "video/mp4",
                                                  "data": base64.b64encode(b"\x00\x00\x00\x18ftypmp42OMNI").decode()}]}]}
    monkeypatch.setattr(bm, "_http_json", sahte_json)
    res = bm.video_cek(film, "sc01_sh01", "google_ai", sure_sn=1.6)
    assert res["katman"] == "omni" and (film / res["rel_path"]).read_bytes().endswith(b"OMNI")
    url, method, headers, body, timeout = cagrilar[0]
    assert url == "https://generativelanguage.googleapis.com/v1beta/interactions" and method == "POST"
    assert headers["x-goog-api-key"] == "AIzaSyTestKey123456" and "AIzaSy" not in url          # anahtar URL'ye yazilmaz
    assert body["model"] == "gemini-omni-1.2-flash" and timeout >= 300
    assert body["response_format"] == {"type": "video", "aspect_ratio": "16:9", "duration": "3s", "resolution": "720p"}   # 21:9 desteklenmez
    assert body["input"][0]["type"] == "image" and body["input"][0]["mime_type"] == "image/png"
    assert body["input"][1]["type"] == "text" and "first frame" in body["input"][1]["text"]

    monkeypatch.setattr(bm, "_http_json", lambda *a, **k: (400, {"error": {"message": "Paid tier required"}}))
    try:
        bm.video_cek(film, "sc01_sh01", "google_ai", sure_sn=6)
        raise AssertionError("hata bekleniyordu")
    except RuntimeError as exc:
        assert "Paid tier required" in str(exc) and "AIzaSy" not in str(exc)


# --- paket-bulut1: _plan_istemi oncelik sirasi (prompt_override > taze prompt_zengin > ham birlestirme) ---

def _istem_hazirla(tmp_path):
    film = _film_hazirla(tmp_path)
    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    cont = json.loads((film / "continuity.json").read_text(encoding="utf-8"))
    return film, sl["shots"][0], cont


def test_plan_istemi_prompt_override_her_seyden_once_gelir(tmp_path, monkeypatch):
    film, shot, cont = _istem_hazirla(tmp_path)
    shot = {**shot, "prompt_override": "  Director override text.  ", "prompt_zengin": {"metin": "zengin metin"}}
    monkeypatch.setattr(bm._prompt_zengin, "taze_kayit", lambda f, s, c=None: s.get("prompt_zengin"))
    assert bm._plan_istemi(shot, cont, film) == "Director override text."


def test_plan_istemi_taze_prompt_zengin_metnini_kullanir(tmp_path, monkeypatch):
    film, shot, cont = _istem_hazirla(tmp_path)
    shot = {**shot, "prompt_zengin": {"metin": "  Enriched cinematic prompt for the lighthouse.  "}}
    cagri = []
    monkeypatch.setattr(bm._prompt_zengin, "taze_kayit",
                        lambda f, s, c=None: cagri.append((f, s.get("id"))) or s.get("prompt_zengin"))
    assert bm._plan_istemi(shot, cont, film) == "Enriched cinematic prompt for the lighthouse."
    assert cagri == [(film, "sc01_sh01")]


def test_plan_istemi_bayat_prompt_zengin_atlanir_ham_birlestirme_kullanilir(tmp_path, monkeypatch):
    film, shot, cont = _istem_hazirla(tmp_path)
    shot = {**shot, "prompt_zengin": {"metin": "eski bayat metin", "bayat": True}}
    monkeypatch.setattr(bm._prompt_zengin, "taze_kayit", lambda f, s, c=None: None)
    istem = bm._plan_istemi(shot, cont, film)
    assert "eski bayat metin" not in istem
    assert "Old stone lighthouse slowly rotates" in istem and "dark foggy sea" in istem


def test_plan_istemi_zengin_kaydi_yoksa_ham_birlestirme(tmp_path):
    film, shot, cont = _istem_hazirla(tmp_path)
    istem = bm._plan_istemi(shot, cont, film)
    assert istem.startswith("Wide shot, eye level, static")
    assert "neutral cool tones" in istem


def test_video_cek_taze_zengin_metni_saglayiciya_gider(tmp_path, monkeypatch):
    film, _, _ = _istem_hazirla(tmp_path)
    _sahte_depo(tmp_path, monkeypatch, {"google_ai": "test-anahtar"})
    monkeypatch.setattr(bm._prompt_zengin, "taze_kayit", lambda f, s, c=None: {"metin": "ZENGIN ISTEM"})
    giden = {}

    def sahte_omni(key, prompt, aspect, sure_sn, kf_yol, poll_aralik, max_poll):
        giden["prompt"] = prompt
        return b"\x00\x00\x00\x18ftypmp42fake"

    monkeypatch.setattr(bm, "_omni_cek", sahte_omni)
    bm.video_cek(film, "sc01_sh01", "google_ai", sure_sn=6)
    assert giden["prompt"] == "ZENGIN ISTEM"

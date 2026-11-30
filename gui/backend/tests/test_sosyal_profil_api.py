"""F20: brief kaydi sosyal medya profilini otomatik uygular; GET /story `sosyal_profil`; GET /sosyal/profiller."""
import json

from fastapi.testclient import TestClient

from gui.backend import readers
from gui.backend.app import app
from gui.backend.tests.film_root import ROOT

client = TestClient(app)
BRIEF = ("# Brief\n\n- Tür: Sosyal medya\n- Yayın hedefi: Instagram Reels\n- Amaç: tanıtım\n- Süre hedefi:\n"
         "- Platform ve en-boy oranı:\n- Gösterim bölgesi: TR\n- Ton: hızlı\n- GPU bütçesi: 1 saat\n")


def _film(slug, brief=BRIEF):
    film = ROOT / slug
    (film / "00_brief").mkdir(parents=True, exist_ok=True)
    (film / "03_previz").mkdir(parents=True, exist_ok=True)
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"film": slug, "fps": 24, "aspect": "16:9", "shots": []}), encoding="utf-8")
    (film / "00_brief" / "brief.md").write_text(brief, encoding="utf-8")
    return film


def _put(slug, md):
    return client.put(f"/api/projects/{slug}/brief", json={"brief_md": md, "territory": ["TR"], "h3_lisans_kabul": False})


def test_profil_tablosu_ve_ASPECT_SPECS_esit():
    d = client.get("/api/sosyal/profiller").json()
    assert d["dogrulama_tarihi"] and [p["hedef"] for p in d["profiller"]] == ["", "Instagram Reels", "YouTube Shorts", "TikTok", "X", "LinkedIn"]
    for p in d["profiller"]:
        spec = readers.ASPECT_SPECS[p["aspect"]]
        assert (p["master_res"], p["preview_res"], p["keyframe_res"]) == (spec["master_res"], spec["preview_res"], spec["keyframe_res"])


def test_brief_kaydi_otomatik_uygular_ve_story_alani_doner():
    film = _film("sp-taze")
    r = _put("sp-taze", BRIEF)
    assert r.status_code == 200, r.text
    assert r.json()["sosyal_uygulama"]["uygulandi"] is True
    sl = json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    assert sl["aspect"] == "9:16" and sl["territory"] == ["TR"]
    assert "Instagram Reels 9:16" in r.json()["brief"]["brief_md"] and "- Süre hedefi: 30 sn" in r.json()["brief"]["brief_md"]
    sp = client.get("/api/projects/sp-taze/story").json()["sosyal_profil"]
    assert sp["hedef"] == "Instagram Reels" and sp["aspect"] == "9:16" and sp["uygulandi"] is True and sp["uygulanmadi_nedeni"] is None
    for k in ("master_res", "preview_res", "max_sure_sn", "kanca_sn", "varsayilan_sure_sn", "guvenli_alan", "dogrulandi", "dogrulama_tarihi"):
        assert k in sp
    assert _put("sp-taze", r.json()["brief"]["brief_md"]).status_code == 200      # idempotent


def test_kare_varken_degismez_ve_neden_doner():
    film = _film("sp-kare")
    (film / "03_previz" / "keyframes").mkdir()
    (film / "03_previz" / "keyframes" / "a.png").write_bytes(b"x")
    r = _put("sp-kare", BRIEF)
    assert r.status_code == 200
    assert r.json()["sosyal_uygulama"]["uygulandi"] is False
    assert json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))["aspect"] == "16:9"
    sp = client.get("/api/projects/sp-kare/story").json()["sosyal_profil"]
    assert sp["uygulandi"] is False and "degistirilemez" in sp["uygulanmadi_nedeni"]


def test_sosyal_olmayan_film_ayni_kalir():
    film = _film("sp-eski", BRIEF.replace("- Tür: Sosyal medya", "- Tür: Reklam"))
    r = _put("sp-eski", BRIEF.replace("- Tür: Sosyal medya", "- Tür: Reklam"))
    assert r.status_code == 200 and "sosyal_uygulama" not in r.json()
    assert json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))["aspect"] == "16:9"
    assert client.get("/api/projects/sp-eski/story").json()["sosyal_profil"] is None

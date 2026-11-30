"""F20 sosyal medya profili: tablo, otomatik uygulama, dokunmama kurallari, olcek yumusak uyarilari, lint formati."""
import json
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _brief_temel  # noqa: E402
import _dramaturji_yuvasi  # noqa: E402
import _senaryo  # noqa: E402
import _sosyal_profil  # noqa: E402

BRIEF = ("# Brief\n\n- Tür: Sosyal medya\n- Yayın hedefi: {hedef}\n- Amaç: tanıtım\n- Süre hedefi: {sure}\n"
         "- Tahmini plan sayısı:\n- Platform ve en-boy oranı: {platform}\n- Ton: hızlı\n")


def _film(tmp_path, hedef="TikTok", sure="", platform="", tur_satiri=True, aspect="16:9", sureler=()):
    film = tmp_path / "f"
    for d in ("00_brief", "02_senaryo", "03_previz"):
        (film / d).mkdir(parents=True, exist_ok=True)
    brief = BRIEF.format(hedef=hedef, sure=sure, platform=platform)
    if not tur_satiri:
        brief = brief.replace("- Tür: Sosyal medya\n", "")
    (film / "00_brief" / "brief.md").write_text(brief, encoding="utf-8")
    shots = [{"id": f"sc01_sh{i:02d}", "scene": 1, "duration_s": s} for i, s in enumerate(sureler, 1)]
    (film / "03_previz" / "shotlist.json").write_text(json.dumps({"fps": 24, "aspect": aspect, "shots": shots}), encoding="utf-8")
    return film


def _aspect(film):
    return json.loads((film / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))["aspect"]


# ---------------------------------------------------------------- tablo
def test_tablo_tutarli_ve_yumusak():
    anahtarlar = {"hedef", "aspect", "master_res", "preview_res", "keyframe_res", "max_sure_sn", "kanca_sn",
                  "varsayilan_sure_sn", "guvenli_alan", "dogrulandi", "dogrulama_tarihi", "kaynak"}
    assert set(_sosyal_profil.SOSYAL_PROFILLER) == {"", "Instagram Reels", "YouTube Shorts", "TikTok", "X", "LinkedIn"}
    for p in _sosyal_profil.SOSYAL_PROFILLER.values():
        assert anahtarlar <= set(p)
        assert p["aspect"] == "9:16" and p["preview_res"] == "1080x1920" and p["keyframe_res"] == "768x1344"
        assert 0 < p["varsayilan_sure_sn"] <= p["max_sure_sn"] and p["kanca_sn"] < p["varsayilan_sure_sn"]
        assert p["dogrulama_tarihi"] and p["kaynak"] and isinstance(p["dogrulandi"], bool)
        assert 0 < p["guvenli_alan"]["ust"] < 0.5 and 0 < p["guvenli_alan"]["alt"] < 0.5


def test_profil_bul_esanlamlilar_ve_varsayilan():
    assert _sosyal_profil.profil_bul("tiktok")["hedef"] == "TikTok"
    assert _sosyal_profil.profil_bul(" Instagram  reels ")["hedef"] == "Instagram Reels"
    assert _sosyal_profil.profil_bul("twitter")["hedef"] == "X"
    assert _sosyal_profil.profil_bul("")["hedef"] == "" == _sosyal_profil.profil_bul("Bilinmez")["hedef"]
    kopya = _sosyal_profil.profil_bul("TikTok")
    kopya["guvenli_alan"]["ust"] = 9
    assert _sosyal_profil.SOSYAL_PROFILLER["TikTok"]["guvenli_alan"]["ust"] != 9


# ---------------------------------------------------------------- otomatik uygulama
def test_taze_filmde_aspect_platform_ve_sure_dolar(tmp_path):
    film = _film(tmp_path, "TikTok")
    r = _brief_temel.sosyal_uygula(film)
    assert r["uygulandi"] and r["aspect_degisti"] and r["uygulanmadi_nedeni"] is None
    assert set(r["doldurulan"]) == {"platform", "sure_hedefi"} and _aspect(film) == "9:16"
    assert _brief_temel.brief_alan(film, "platform") == "TikTok 9:16"
    assert _senaryo.brief_hedef_sure(film) == 30.0
    assert _brief_temel.brief_alan(film, "amac") == "tanıtım"      # baska satirlara dokunulmadi


def test_hedefsiz_varsayilan_profil(tmp_path):
    film = _film(tmp_path, "")
    _brief_temel.sosyal_uygula(film)
    assert _brief_temel.brief_alan(film, "platform") == "Sosyal medya 9:16" and _aspect(film) == "9:16"


def test_yonetmen_metnini_ezmez(tmp_path):
    film = _film(tmp_path, "TikTok", sure="45 sn", platform="TikTok dikey, benim yazim")
    r = _brief_temel.sosyal_uygula(film)
    assert r["doldurulan"] == [] and _aspect(film) == "9:16"
    assert _brief_temel.brief_alan(film, "platform") == "TikTok dikey, benim yazim"
    assert _senaryo.brief_hedef_sure(film) == 45.0


def test_idempotent(tmp_path):
    film = _film(tmp_path, "X")
    _brief_temel.sosyal_uygula(film)
    metin = (film / "00_brief" / "brief.md").read_text(encoding="utf-8")
    r = _brief_temel.sosyal_uygula(film)
    assert r["uygulandi"] and not r["aspect_degisti"] and r["doldurulan"] == []
    assert (film / "00_brief" / "brief.md").read_text(encoding="utf-8") == metin


@pytest.mark.parametrize("hazirla", ["keyframe", "take"])
def test_kare_ya_da_take_varsa_dokunmaz_nedeni_doner(tmp_path, hazirla):
    film = _film(tmp_path, "TikTok")
    if hazirla == "keyframe":
        (film / "03_previz" / "keyframes").mkdir()
        (film / "03_previz" / "keyframes" / "a.png").write_bytes(b"x")
    else:
        (film / "04_cekim").mkdir()
        (film / "04_cekim" / "take-log.csv").write_text("zaman,shot\n1,sc01_sh01\n", encoding="utf-8")
    r = _brief_temel.sosyal_uygula(film)
    assert r["uygulandi"] is False and "degistirilemez" in r["uygulanmadi_nedeni"] and not r["aspect_degisti"]
    assert _aspect(film) == "16:9"
    assert _brief_temel.brief_alan(film, "platform") == ""          # 9:16 yazilmadi (yaniltici olurdu)
    assert _brief_temel.brief_alan(film, "sure hedefi") == "30 sn"  # sure bagimsiz doldu
    d = _brief_temel.sosyal_durum(film)
    assert d["uygulandi"] is False and "degistirilemez" in d["uygulanmadi_nedeni"]


def test_sosyal_degilse_ve_eski_filmde_hicbir_sey_olmaz(tmp_path):
    film = _film(tmp_path, "TikTok", tur_satiri=False)
    once = (film / "00_brief" / "brief.md").read_text(encoding="utf-8")
    assert _brief_temel.sosyal_uygula(film) is None and _brief_temel.sosyal_durum(film) is None
    assert (film / "00_brief" / "brief.md").read_text(encoding="utf-8") == once and _aspect(film) == "16:9"
    assert _brief_temel.temel_durum(film)["sosyal_profil"] is None


def test_ai_telif_beyani_asla_yazilmaz(tmp_path):
    film = _film(tmp_path, "TikTok")
    _brief_temel.sosyal_uygula(film)
    assert not (film / "02_senaryo" / "senaryo.json").exists()
    uyari = _dramaturji_yuvasi.denetle(["ai-seffaflik"], _brief_temel.etkin_veri(film, {}))
    assert any(u.startswith("AI_BEYAN_YOK") for u in uyari)


# ---------------------------------------------------------------- lint
def test_dikey_lint_formati_aspect_ten_okur(tmp_path):
    film = _film(tmp_path, "TikTok")
    _brief_temel.sosyal_uygula(film)
    veri = _brief_temel.etkin_veri(film, {"sahneler": []})
    assert veri["dramaturji_ayar"]["format"] == "9:16"
    assert not any(u.startswith("DIKEY_ORAN") for u in _dramaturji_yuvasi.denetle(["dikey-9-16"], veri))
    donuk = _film(tmp_path / "d", "TikTok", aspect="16:9")                  # en-boy 16:9 kalmis (kare var)
    uyari = _dramaturji_yuvasi.denetle(["dikey-9-16"], _brief_temel.etkin_veri(donuk, {}))
    assert any(u.startswith("DIKEY_ORAN: format 16:9") for u in uyari)
    ayar = {"dramaturji_ayar": {"format": "9:16"}}                          # yonetmen yazdiysa o kazanir
    assert _brief_temel.etkin_veri(donuk, ayar)["dramaturji_ayar"]["format"] == "9:16"


def test_eski_filmde_format_turetilmez(tmp_path):
    film = _film(tmp_path, "TikTok", tur_satiri=False)
    assert "dramaturji_ayar" not in _brief_temel.etkin_veri(film, {"dramaturji_paket": ["dikey-9-16"]})


# ---------------------------------------------------------------- olcek
def test_olcek_sosyal_uyarilari(tmp_path):
    film = _film(tmp_path, "TikTok", sure="120 sn")
    u = _brief_temel.olcek(film)["uyari"]
    assert u.startswith("OLCEK_SAPMASI") and "TikTok icin onerilen en fazla 60 sn" in u
    kisa = _film(tmp_path / "k", "TikTok", sure="4 sn")
    assert "kancasina yetmeyecek" in _brief_temel.olcek(kisa)["uyari"]
    uzun_ilk = _film(tmp_path / "u", "TikTok", sure="30 sn", sureler=[10, 10, 10])
    assert "ilk plan 10 sn" in _brief_temel.olcek(uzun_ilk)["uyari"]
    iyi = _film(tmp_path / "i", "TikTok", sure="30 sn", sureler=[3, 4, 5, 6, 6, 6])
    assert _brief_temel.olcek(iyi)["uyari"] is None


def test_olcek_sosyal_olmayan_degismez(tmp_path):
    film = _film(tmp_path, "TikTok", sure="120 sn", tur_satiri=False)
    assert _brief_temel.olcek(film)["uyari"] is None

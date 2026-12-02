"""sinema-studyo _look_dna.py (Look DNA yonetimi, fallback ve CLI) birim testleri."""
import hashlib
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _look_dna  # noqa: E402
import _ortak  # noqa: E402


def _bos_film(tmp_path: Path) -> Path:
    film = tmp_path / "ornek-film"
    (film / "01_bible").mkdir(parents=True)
    (film / "03_previz").mkdir(parents=True)
    return film


# ---- sablon ve geriye donuk uyumluluk ----
def test_sablon_semasi_ve_derin_kopya():
    s1 = _look_dna.sablon()
    s2 = _look_dna.sablon()
    assert s1["schema_version"] == "1.0"
    assert s1["kilitli"] is False
    assert "yonetmen_dili" in s1 and "dp_lens_kilidi" in s1 and "isik_profili" in s1
    s1["yonetmen_dili"]["kamera_mizaci"] = "degisti"
    assert s2["yonetmen_dili"]["kamera_mizaci"] == ""


def test_dna_ve_look_bible_yokken_bos_doner(tmp_path):
    film = _bos_film(tmp_path)
    assert _look_dna.yukle(film) == {}
    assert _look_dna.dna_prompt_parca(film) == ""
    assert _look_dna.dna_prompt_parca(film, shot={"lighting": "soft moonlight", "time_of_day": "night"}) == ""


def test_bos_capp_look_bible_sablonu_bos_sayilir(tmp_path):
    film = _bos_film(tmp_path)
    (film / "01_bible" / "05-look-bible.md").write_text(
        "# Look Bible: Ornek\n\n"
        "> CAPP sablonu.\n\n"
        "- Capture format / camera feel:\n"
        "- Lens family:\n"
        "- Aspect ratio:\n"
        "- Lighting sources:\n"
        "- Immutable prompt tokens:\n",
        encoding="utf-8",
    )
    assert _look_dna.yukle(film) == {}
    assert _look_dna.dna_prompt_parca(film) == ""


# ---- 05-look-bible.md fallback okuyucusu ----
def test_dolu_look_bible_fallback_olarak_okunur(tmp_path):
    film = _bos_film(tmp_path)
    (film / "01_bible" / "05-look-bible.md").write_text(
        "# Look Bible: Kalyon\n\n"
        "- Capture format / camera feel: 35mm filmic texture, grounded locked frames\n"
        "- Lens family: vintage spherical 28mm, 35mm, 50mm\n"
        "- Aspect ratio: 2.39:1\n"
        "- Lighting sources: motivated oil lanterns and cold moonlight\n"
        "- Contrast and exposure: 8:1 low-key contrast\n"
        "- Forbidden aesthetics / negative constraints: neon glow, anime\n"
        "- Immutable prompt tokens: weathered oak hull, natural sea mist\n",
        encoding="utf-8",
    )
    veri = _look_dna.yukle(film)
    assert veri["schema_version"] == "1.0"
    assert veri["kaynak"] == "05-look-bible.md"
    assert veri["dp_lens_kilidi"]["en_boy_orani"] == "2.39:1"
    assert veri["dp_lens_kilidi"]["odak_araligi_mm"] == [28, 35, 50]
    assert veri["degismez_tokenlar"] == "weathered oak hull, natural sea mist"

    parca = _look_dna.dna_prompt_parca(film)
    assert "weathered oak hull" in parca
    assert "35mm filmic texture" in parca
    assert "oil lanterns" in parca
    assert "near-black" in parca
    assert "8:1" not in parca


# ---- kaydet, kilitle, dogrula ----
def test_kaydet_ve_yukle_roundtrip(tmp_path):
    film = _bos_film(tmp_path)
    veri = _look_dna.sablon()
    veri["yonetmen_dili"]["kamera_mizaci"] = "controlled slow dolly and locked architectural frames"
    veri["yonetmen_dili"]["alan_derinligi"] = "deep focus foreground-to-background clarity"
    veri["isik_profili"]["ana_yon"] = "side_45"
    veri["isik_profili"]["kontrast_duzeyi"] = "yuksek_dramatik"
    veri["isik_profili"]["sicaklik_tanim"] = "soguk_ay_isigi_ve_sicak_fener"
    veri["isik_profili"]["pratik_kaynaklar"] = ["oil lanterns", "hearth fire"]

    yol = _look_dna.kaydet(film, veri)
    assert yol == film / "01_bible" / "look_dna.json"
    okunan = _look_dna.yukle(film)
    assert okunan["schema_version"] == "1.0"
    assert okunan["yonetmen_dili"]["isim_yasagi_dogrulandi"] is True
    assert okunan["isik_profili"]["ana_yon"] == "side_45"


def test_kaydet_yonetmen_adi_varsa_isim_yasagini_false_isaretler_ve_dogrula_uyarir(tmp_path):
    film = _bos_film(tmp_path)
    veri = _look_dna.sablon()
    veri["yonetmen_dili"]["kamera_mizaci"] = "Kubrick symmetry with Roger Deakins lighting"
    _look_dna.kaydet(film, veri)

    okunan = _look_dna.yukle(film)
    assert okunan["yonetmen_dili"]["isim_yasagi_dogrulandi"] is False

    uyarilar = _look_dna.dogrula(okunan)
    assert any("Kubrick" in u for u in uyarilar)
    assert any("Deakins" in u for u in uyarilar)

    # Prompt derlenirken yonetmen adlari kesinlikle sizmaz
    parca = _look_dna.dna_prompt_parca(film)
    assert "kubrick" not in parca.lower()
    assert "deakins" not in parca.lower()


def test_kilitle_yonetmen_notunu_ve_tarihi_yazar(tmp_path):
    film = _bos_film(tmp_path)
    sonuc = _look_dna.kilitle(film, not_metni="Gece fener paleti onaylandi")
    assert sonuc["kilitli"] is True
    assert sonuc["kilit_notu"] == "Gece fener paleti onaylandi"
    assert sonuc["kilit_tarihi"]

    okunan = _look_dna.yukle(film)
    assert okunan["kilitli"] is True
    assert okunan["kilit_notu"] == "Gece fener paleti onaylandi"


def test_dna_prompt_parca_deterministik_hash_ve_temizlik(tmp_path):
    film = _bos_film(tmp_path)
    veri = _look_dna.sablon()
    veri["yonetmen_dili"]["kamera_mizaci"] = "controlled slow dolly"
    veri["dp_lens_kilidi"]["kamera_hareket_siniri"] = "single axis move per shot"
    veri["isik_profili"] = {
        "ana_yon": "side_45",
        "kontrast_duzeyi": "yuksek_dramatik",
        "sicaklik_tanim": "soguk_ay_isigi_ve_sicak_fener",
        "golge_sertligi": "keskin_belirgin",
        "pratik_kaynaklar": ["oil lanterns"],
    }
    _look_dna.kaydet(film, veri)

    shot = {"id": "s01", "lighting": "4:1 contrast, 3200K HMI through softbox", "time_of_day": "gece"}
    p1 = _look_dna.dna_prompt_parca(film, shot=shot)
    p2 = _look_dna.dna_prompt_parca(film, shot=shot)
    assert p1 == p2
    assert hashlib.sha256(p1.encode()).hexdigest() == hashlib.sha256(p2.encode()).hexdigest()
    assert "controlled slow dolly" in p1
    assert "LOOK=0" not in p1
    assert "baked LUT" not in p1
    assert "4:1" not in p1
    assert "3200K" not in p1
    assert "HMI" not in p1
    assert "softbox" not in p1


# ---- CLI handler (k_dna) ----
def test_cli_goster_json_ve_duz_metin(tmp_path, capsys):
    film = _bos_film(tmp_path)
    _look_dna.k_dna(["goster", str(film), "--json"])
    bos = json.loads(capsys.readouterr().out)
    assert bos["mevcut"] is False
    assert bos["look_dna"] == {}
    assert bos["prompt_onizleme"] == ""

    veri = _look_dna.sablon()
    veri["yonetmen_dili"]["kamera_mizaci"] = "locked architectural frames"
    _look_dna.kaydet(film, veri)

    _look_dna.k_dna(["goster", str(film), "--json"])
    dolu = json.loads(capsys.readouterr().out)
    assert dolu["mevcut"] is True
    assert "locked architectural frames" in dolu["prompt_onizleme"]

    _look_dna.k_dna(["goster", str(film)])
    metin = capsys.readouterr().out
    assert "Look DNA [ACIK]" in metin


def test_cli_kilitle(tmp_path, capsys):
    film = _bos_film(tmp_path)
    _look_dna.k_dna(["kilitle", str(film), "--not", "Anayasa kilitlendi", "--json"])
    out = json.loads(capsys.readouterr().out)
    assert out["look_dna"]["kilitli"] is True
    assert out["look_dna"]["kilit_notu"] == "Anayasa kilitlendi"


def test_cli_isik_test_shot_ile_ve_shotsuz(tmp_path, capsys):
    film = _bos_film(tmp_path)
    veri = _look_dna.sablon()
    veri["isik_profili"]["ana_yon"] = "side_90"
    _look_dna.kaydet(film, veri)
    _ortak.json_yaz(
        film / "03_previz" / "shotlist.json",
        {
            "shots": [
                {"id": "s01", "lighting": "8:1 Deakins 5600K softbox", "time_of_day": "gece"},
            ]
        },
    )

    _look_dna.k_dna(["isik-test", str(film), "--json"])
    genel = json.loads(capsys.readouterr().out)
    assert genel["shot_id"] is None
    assert "90-degree" in genel["prompt_en"]

    _look_dna.k_dna(["isik-test", str(film), "--shot", "s01", "--json"])
    plan = json.loads(capsys.readouterr().out)
    assert plan["shot_id"] == "s01"
    assert "near-black" in plan["prompt_en"]
    assert "8:1" not in plan["prompt_en"]
    assert "deakins" not in plan["prompt_en"].lower()
    assert plan["uyarilar"]


def test_cli_isik_test_bilinmeyen_shot_cikis_2(tmp_path):
    film = _bos_film(tmp_path)
    _ortak.json_yaz(film / "03_previz" / "shotlist.json", {"shots": []})
    with pytest.raises(SystemExit) as e:
        _look_dna.k_dna(["isik-test", str(film), "--shot", "yok99"])
    assert e.value.code == 2


# ---- B6: bos sablon -> bos prompt_eki; bible + JSON birlesimi ----
def test_yeni_film_sablonu_bos_prompt_eki_ve_looku_sizdirmaz(tmp_path):
    film = _bos_film(tmp_path)
    _look_dna.kaydet(film, _look_dna.sablon())
    assert _look_dna.dna_prompt_parca(film) == ""
    assert _look_dna.dna_prompt_parca(film, shot={"lighting": "", "time_of_day": ""}) == ""


def test_eski_json_renk_notrlugu_bayragi_prompta_girmez(tmp_path):
    film = _bos_film(tmp_path)
    veri = _look_dna.sablon()
    veri["dp_lens_kilidi"]["renk_notrlugu"] = "neutral filmic tones, no baked LUT (LOOK=0)"
    veri["yonetmen_dili"]["kamera_mizaci"] = "locked frames"
    _look_dna.kaydet(film, veri)
    parca = _look_dna.dna_prompt_parca(film)
    assert "locked frames" in parca
    assert "LOOK=0" not in parca and "LUT" not in parca


def test_json_ve_dolu_bible_birlesir_bible_golgelenmez(tmp_path):
    film = _bos_film(tmp_path)
    _look_dna.kaydet(film, _look_dna.sablon())  # bos sablon JSON
    (film / "01_bible" / "05-look-bible.md").write_text(
        "# Look Bible\n\n"
        "- Capture format / camera feel: 35mm filmic texture\n"
        "- Immutable prompt tokens: weathered oak hull\n",
        encoding="utf-8",
    )
    parca = _look_dna.dna_prompt_parca(film)
    assert "weathered oak hull" in parca
    assert "35mm filmic texture" in parca


def test_birlesimde_json_degeri_bible_degerini_ezer(tmp_path):
    film = _bos_film(tmp_path)
    veri = _look_dna.sablon()
    veri["degismez_tokenlar"] = "json tokens win"
    _look_dna.kaydet(film, veri)
    (film / "01_bible" / "05-look-bible.md").write_text(
        "- Immutable prompt tokens: bible tokens\n- Capture format / camera feel: bible camera\n",
        encoding="utf-8",
    )
    yuklu = _look_dna.yukle(film)
    assert yuklu["degismez_tokenlar"] == "json tokens win"
    assert yuklu["yonetmen_dili"]["kamera_mizaci"] == "bible camera"


def test_kilit_ac_yokken_bos_doner_ve_gerekce_zorunlu(tmp_path):
    film = _bos_film(tmp_path)
    with pytest.raises(ValueError):
        _look_dna.kilit_ac(film, "   ")
    assert _look_dna.kilit_ac(film, "dosya yokken acma") == {}


def test_kilit_ac_gecmise_yazar_ve_kilidi_kaldirir(tmp_path):
    film = _bos_film(tmp_path)
    veri = _look_dna.sablon()
    veri["yonetmen_dili"]["kamera_mizaci"] = "locked frames"
    _look_dna.kaydet(film, veri)
    _look_dna.kilitle(film, "ilk kilit")
    acik = _look_dna.kilit_ac(film, "lens revizyonu")
    assert acik["kilitli"] is False
    assert acik["kilit_notu"] == ""
    assert len(acik["kilit_gecmisi"]) == 1
    assert acik["kilit_gecmisi"][0]["acma_nedeni"] == "lens revizyonu"
    assert acik["kilit_gecmisi"][0]["kilit_notu"] == "ilk kilit"

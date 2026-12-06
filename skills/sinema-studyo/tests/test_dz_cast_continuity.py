"""DZ-3, DZ-4, DZ-11 skill birim testleri (sifir GPU/LLM)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import _karakter_sayfa as ks  # noqa: E402
import _kart_oner  # noqa: E402
import _kart_profil  # noqa: E402


# ---------------------------------------------------------------- DZ-3
def test_dz3_kilit_oneri_brief_isik_renk_dilini_okur_ve_yonetmen_kilidini_ezmez():
    import _kilit_oneri

    brief = (
        "# Brief: Karanlik Deniz\n"
        "- Format: Sinema 21:9\n"
        "- Ton: Karanlık sinematik, chiaroscuro ışık, düşük anahtar, yoğun gece sisi ve mum/fener ışığı.\n"
    )
    anlatim = "Gece yarısı dolunay altında sisli rıhtım, loş gaz lambası ve mum alevi."

    oneri = _kilit_oneri.kilit_oner(brief, anlatim)
    assert oneri["capture_lock"]
    assert oneri["grade_lock"]
    assert "realistic natural light" not in oneri["capture_lock"].lower()
    assert "neutral natural color, soft contrast" not in oneri["grade_lock"].lower()
    assert any(k in oneri["capture_lock"].lower() for k in ("low-key", "chiaroscuro", "candle", "lantern", "mist", "night"))
    assert any(k in oneri["grade_lock"].lower() for k in ("chiaroscuro", "shadow", "low-key", "contrast"))
    assert oneri["ipucular"]

    # Ipuclari olmayan sade brief uydurma kilit uretmez.
    bos = _kilit_oneri.kilit_oner("# Brief\n- Amaç: ürün tanıtımı\n", "")
    assert bos["capture_lock"] == "" and bos["grade_lock"] == ""

    # Sablon kilitli mevcut continuity'de taslaga uygular.
    sablon_cont = {
        "capture_lock": "Shot on a large-format digital cinema camera, 35mm lens feel, natural motion blur, realistic natural light",
        "grade_lock": "neutral natural color, soft contrast, no stylized color grade",
    }
    taslak = {"oneri": {"capture_lock": "", "grade_lock": ""}, "uyarilar": []}
    guncel = _kilit_oneri.taslaga_uygula(taslak, brief, anlatim, mevcut_continuity=sablon_cont)
    assert guncel["oneri"]["capture_lock"] == oneri["capture_lock"]
    assert guncel["oneri"]["grade_lock"] == oneri["grade_lock"]

    # KRITIK: Yonetmenin zaten kaydettigi ozel capture_lock / grade_lock ASLA ezilmez!
    ozel_cont = {
        "capture_lock": "Handheld 50mm anamorphic salt-spray maritime look",
        "grade_lock": "Deep Prussian blue night shadows with warm amber practicals",
    }
    taslak2 = {"oneri": {"capture_lock": "baska oneri", "grade_lock": "baska grade"}, "uyarilar": []}
    korunan = _kilit_oneri.taslaga_uygula(taslak2, brief, anlatim, mevcut_continuity=ozel_cont)
    assert korunan["oneri"]["capture_lock"] == ozel_cont["capture_lock"]
    assert korunan["oneri"]["grade_lock"] == ozel_cont["grade_lock"]


# ---------------------------------------------------------------- DZ-4
def test_dz4_mekan_denetim_halic_ve_rihtim_uydurmalarini_yakalar_ve_duzeltir():
    import _mekan_denetim

    duz1, not1 = _mekan_denetim.mekan_duzelt(
        "17th-century Ottoman cityscape featuring Galata Tower silhouette and the Sea of Marmara under moonlight",
        kaynak_metin="1670 Galata ve Haliç Dolunayı: Galata Kulesi silüeti.",
    )
    assert "Sea of Marmara" not in duz1
    assert "Golden Horn" in duz1 or "Halic" in duz1
    assert not1

    duz2, not2 = _mekan_denetim.mekan_duzelt(
        "Dry-docked wooden shipyard yard in Kasimpasa at midnight fog",
        kaynak_metin="Kasımpaşa tersane rıhtımında gece yarısı sise gömülü iskele.",
    )
    assert "dry-dock" not in duz2.lower() and "dry dock" not in duz2.lower()
    assert any(w in duz2.lower() for w in ("quay", "waterfront", "wharf", "pier"))
    assert not2

    # Kaynak metinde acikca Marmara veya kuru havuz geciyorsa dokunmaz.
    duz3, not3 = _mekan_denetim.mekan_duzelt(
        "Calm Sea of Marmara horizon at dusk",
        kaynak_metin="Marmara Denizi ufkunda gün batımı.",
    )
    assert "Sea of Marmara" in duz3 and not3 == []

    # BG ozel_ad_duzelt mantigi yeniden kullanilir (Arnavut kaldirimi -> cobblestone street).
    duz4, not4 = _mekan_denetim.mekan_duzelt(
        "Wet Albanian cobblestones winding up toward Galata",
        kaynak_metin="Islak Arnavut kaldırımlı Galata sokakları.",
    )
    assert "Albanian" not in duz4
    assert "cobblestone" in duz4.lower()
    assert not4


def test_dz4_kart_oner_locations_uydurma_yer_adini_duzeltir(tmp_path):
    film = tmp_path / "f"
    (film / "00_brief").mkdir(parents=True)
    (film / "02_senaryo").mkdir(parents=True)
    (film / "03_previz").mkdir(parents=True)
    (film / "00_brief" / "anlatim.md").write_text(
        "1. sc01_sh01 · 1670 Galata ve Haliç Dolunayı: Kasımpaşa tersane rıhtımında sise gömülü iskele.\n",
        encoding="utf-8",
    )
    cont = {
        "donem": "1670 Ottoman Istanbul",
        "locations": {
            "galata_rihtim": {
                "tr": "1670 Galata ve Haliç rıhtımı",
                "description": "17th-century Ottoman waterfront at Galata",
            }
        },
        "characters": {},
        "objects": {},
        "time_of_day": {},
    }

    def sahte_llm(_sistem, _kullanici, _sicaklik, _sema):
        alanlar = {a: f"{a} detail" for a, _ in _kart_profil.profil("locations").alanlar}
        alanlar["mimari"] = "Galata Tower overlooking the Sea of Marmara, dry-docked timber yard"
        tr_alanlar = {f"{a}_tr": f"{a} ayrıntı" for a, _ in _kart_profil.profil("locations").alanlar}
        return [{"title_tr": "Galata ve Haliç Rıhtımı", **alanlar, **tr_alanlar}]

    oneriler = _kart_oner.oner(film, cont, "locations", "galata_rihtim", "Haliç ve Kasımpaşa rıhtımı", llm=sahte_llm)
    assert oneriler
    desc_en = oneriler[0]["desc_en"]
    assert "Sea of Marmara" not in desc_en
    assert "dry-dock" not in desc_en.lower()
    assert "Golden Horn" in desc_en or "Halic" in desc_en


# ---------------------------------------------------------------- DZ-11
def test_dz11_yol_sec_glb_yoksa_sessiz_kod_doner_ve_filmde_glb_var(tmp_path):
    def glb_yok():
        raise ValueError("ayse kartinin .glb dosyasi yok")

    s = ks.yol_sec(tmp_path, "ayse", "otomatik", planla=glb_yok)
    assert s["yol"] == "flux"
    assert s["neden_kod"] == "glb_yok"
    assert ".glb" in s["neden"]
    assert "3B plan kurulamadi" not in s["neden"]

    # Filmde hic .glb yok -> False; bir .glb eklenince -> True
    assert ks.filmde_glb_var(tmp_path) is False
    glb = tmp_path / "01_bible" / "referans" / "nesne" / "_glb" / "gemi.glb"
    glb.parent.mkdir(parents=True)
    glb.write_bytes(b"glTF\x02\x00\x00\x00\x0c\x00\x00\x00")
    assert ks.filmde_glb_var(tmp_path) is True

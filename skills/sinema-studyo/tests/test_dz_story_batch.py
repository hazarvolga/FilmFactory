"""DZ-1, DZ-2, DZ-6, DZ-7 birim testleri (skill katmani, sifir GPU/LLM)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

SCRIPTS_DIR = Path(__file__).resolve().parent.parent / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import _girdi_turu  # noqa: E402
import _hazirlik  # noqa: E402
import _plan_ice  # noqa: E402
import _sahne_zengin  # noqa: E402
import _senaryo  # noqa: E402
import _kapi  # noqa: E402
import hikaye  # noqa: E402
from _ornek_anlatim import ORNEK_ANLATIM  # noqa: E402
from test_oto import _seed_film  # noqa: E402


# ---------------------------------------------------------------- DZ-1
def test_dz1_zaman_damgali_ve_numarali_17_pik_satiri_plan_listesi_algilanir():
    zamanli_17 = "\n".join(
        f"00:{i * 3:02d} - 00:{(i + 1) * 3:02d} · Plan {i + 1}: Fırtınalı gecede gemi güvertesinde hareket {i + 1}."
        for i in range(17)
    )
    r_z = _girdi_turu.girdi_turu(zamanli_17)
    assert r_z["tur"] == "plan_listesi"
    assert r_z["kanit"]["pik_satir"] == 17

    satirlar_z, _ = _plan_ice.satirlari_ayir(zamanli_17)
    assert len(satirlar_z) == 17
    assert satirlar_z[0]["sure_sn"] == 3.0

    numarali_17 = "\n".join(
        f"{i + 1}. Sahne Basligi {i + 1}: Karanlık rıhtımda sisli dalgalar ve adım sesleri {i + 1}."
        for i in range(17)
    )
    r_n = _girdi_turu.girdi_turu(numarali_17)
    assert r_n["tur"] == "plan_listesi"
    assert r_n["kanit"]["pik_satir"] == 17

    satirlar_n, _ = _plan_ice.satirlari_ayir(numarali_17)
    assert len(satirlar_n) == 17

    # Farkli ayiricili kimlikli 17 satir (en-dash, bold, parantez) -> pik_satir=17, kimlikli=17
    kimlikli_17 = "\n".join(
        f"{i + 1}) **sc0{(i // 5) + 1}_sh{(i % 5) + 1:02d}** – Baslik {i + 1}: Gece sisinde rıhtım ve dalga {i + 1}."
        for i in range(17)
    )
    r_k = _girdi_turu.girdi_turu(kimlikli_17)
    assert r_k["tur"] == "plan_listesi"
    assert r_k["kanit"]["pik_satir"] == 17
    assert r_k["kanit"]["kimlikli"] == 17
    satirlar_k, _ = _plan_ice.satirlari_ayir(kimlikli_17)
    assert len(satirlar_k) == 17
    assert satirlar_k[0]["id"] == "sc01_sh01"


def test_dz1_mevcut_fikir_sinopsis_tam_senaryo_bozulmaz():
    assert _girdi_turu.girdi_turu("Kısa bir film fikri.")["tur"] == "fikir"
    maddeli = "\n".join(f"- madde {i} " + "kelime " * 40 for i in range(4))
    assert _girdi_turu.girdi_turu(maddeli)["tur"] == "fikir"
    duz_sinopsis = " ".join(["bir gemi yola çıkar ve karanlık denizde bir sır bulur."] * 20)
    assert _girdi_turu.girdi_turu(duz_sinopsis)["tur"] == "sinopsis"
    slug_metin = "1. INT. EV - GECE\nKapı açılır.\n2. EXT. SOKAK - GÜN\nKoşar.\n3. DIŞ. LİMAN - GECE\nBekler.\n"
    assert _girdi_turu.girdi_turu(slug_metin)["tur"] == "tam_senaryo"


# ---------------------------------------------------------------- DZ-2
def test_dz2_plan_ice_aktar_model_ve_sinopsis_atlandi_kaydeder(tmp_path, capsys):
    film = _seed_film(tmp_path)
    (film / "00_brief" / "anlatim.md").write_text(ORNEK_ANLATIM, encoding="utf-8")
    hikaye.main(["plan-ice-aktar", str(film), "--yaz", "--json"])
    capsys.readouterr()

    h = json.loads((film / "02_senaryo" / "hikaye.json").read_text(encoding="utf-8"))
    sen = json.loads((film / "02_senaryo" / "senaryo.json").read_text(encoding="utf-8"))

    assert h["senaryo"]["model"] in ("plan_listesi", "kural_tabanli")
    assert sen.get("model") in ("plan_listesi", "kural_tabanli")
    assert h["sinopsis"]["durum"] == "atlandi"
    assert h["sinopsis"].get("neden")

    d = hikaye.durum_hesapla(film)
    assert d["senaryo"]["model"] == h["senaryo"]["model"]
    assert d["sinopsis"]["durum"] == "atlandi (plan_listesi)"
    assert d["sinopsis"]["neden"]


def test_dz2_senaryo_model_bos_kalmaz_llm_yolunda(tmp_path, capsys, monkeypatch):
    film = _seed_film(tmp_path)
    (film / "00_brief" / "anlatim.md").write_text("Gece limanda bir bekçi feneri yakar.", encoding="utf-8")
    (film / "02_senaryo" / "sinopsis.md").write_text("Gece limanda fener yanar.", encoding="utf-8")
    hikaye._yaz_durum(film, "Gece limanda fener yanar.", "onayli", model="test-model", onay={"not": "ok", "zaman": "2026-01-01", "kaynak": "yonetmen"})
    monkeypatch.setattr(hikaye._yorumcu, "hikaye_modeli", lambda model=None: "test-hikaye-modeli")

    def sahte_gonder(_g):
        return {"choices": [{"message": {"content": json.dumps({"sahneler": [{"baslik": "Liman", "ozet": "Fener yanar."}]})}}]}

    a = type("A", (), {"film": str(film), "yeniden": False, "json": True})()
    hikaye.k_sahneler(a, gonder=sahte_gonder)
    capsys.readouterr()

    h = json.loads((film / "02_senaryo" / "hikaye.json").read_text(encoding="utf-8"))
    sen = json.loads((film / "02_senaryo" / "senaryo.json").read_text(encoding="utf-8"))
    assert h["senaryo"]["model"] == "test-hikaye-modeli"
    assert sen.get("model") == "test-hikaye-modeli"


# ---------------------------------------------------------------- DZ-6
def test_dz6_plan_listesi_ses_notlari_hazirlik_ve_yedek_cue(tmp_path, capsys):
    film = _seed_film(tmp_path)
    (film / "00_brief" / "anlatim.md").write_text(ORNEK_ANLATIM, encoding="utf-8")
    hikaye.main(["plan-ice-aktar", str(film), "--yaz", "--json"])
    capsys.readouterr()

    sen = json.loads((film / "02_senaryo" / "senaryo.json").read_text(encoding="utf-8"))
    sahneler = sen["sahneler"]
    sesli_sayisi = sum(1 for s in sahneler if (s.get("ses") or {}).get("ortam") or (s.get("ses") or {}).get("efekt"))
    assert sesli_sayisi >= 12
    # Muzik alani bos kalmali ki bc08a03 perde basina yedek cue davranisi korunsun.
    assert all(not (s.get("ses") or {}).get("muzik") for s in sahneler)

    taslak = _senaryo.ses_taslagi(film)
    assert len(taslak["cues"]) >= 3
    assert all(c.get("otomatik_yedek") is True for c in taslak["cues"])

    hz = _hazirlik.hesapla(film)
    assert hz["ozet"]["toplam"] == 17
    assert hz["ozet"]["ses"] >= 12


# ---------------------------------------------------------------- DZ-7
def test_dz7_senaryo_onayi_geri_al_metni_ezmez_alt_halkalari_bayatlatir(tmp_path, capsys):
    film = _seed_film(tmp_path)
    (film / "00_brief" / "anlatim.md").write_text(ORNEK_ANLATIM, encoding="utf-8")
    hikaye.main(["plan-ice-aktar", str(film), "--yaz", "--json"])
    capsys.readouterr()
    hikaye.main(["onayla", str(film), "senaryo", "--not", "Ilk onay", "--json"])
    capsys.readouterr()

    # Onayliyken sahne-zenginlestir 409 vermeli.
    with pytest.raises(_sahne_zengin.ZenginHatasi) as exc_409:
        _sahne_zengin.uygula(film, {"s01": {"mekan": "", "saat": "", "karakterler": [], "nesneler": [], "ses": {}}})
    assert exc_409.value.kod == 409

    # Alt halka onaylari olustur (niyet, keyframe, storyboard, karar_a).
    onay_p = film / "onaylar.json"
    onay_veri = _kapi.onay_oku(film)
    onay_veri["onaylar"] = {
        "storyboard": {"ozet": "abc123", "not": "ok", "kaynak": "yonetmen"},
        "niyet": {"sc01_sh01": {"ozet": "def456", "not": "ok", "kaynak": "yonetmen"}},
        "keyframe": {"sc01_sh01": {"ozet": "ghi789", "bakis": "ok", "anatomi": "ok", "fizik": "ok", "kaynak": "yonetmen"}},
        "karar_a": {"ozet": "jkl012", "not": "ok", "kaynak": "yonetmen"},
    }
    onay_p.write_text(json.dumps(onay_veri, ensure_ascii=False), encoding="utf-8")
    sen_once = (film / "02_senaryo" / "senaryo.json").read_bytes()

    hikaye.main(["onay-geri-al", str(film), "senaryo", "--not", "Revize icin geri alindi", "--json"])
    sonuc = json.loads(capsys.readouterr().out.strip().splitlines()[-1])

    assert sonuc["senaryo"]["durum"] == "taslak"
    assert sonuc["senaryo"]["onay"] is None
    # senaryo.json sahne metinleri HIC EZILMEZ.
    assert (film / "02_senaryo" / "senaryo.json").read_bytes() == sen_once
    # Alt halkalar bayat isaretlenir.
    onay_sonra = _kapi.onay_oku(film)["onaylar"]
    assert onay_sonra["storyboard"]["ozet"] != "abc123"
    assert onay_sonra["niyet"]["sc01_sh01"]["ozet"] != "def456"
    assert onay_sonra["keyframe"]["sc01_sh01"]["ozet"] != "ghi789"
    assert onay_sonra["karar_a"]["ozet"] != "jkl012"
    # sahne-zenginlestir 409 engeli kalkar.
    _sahne_zengin.uygula(film, {"s01": {"mekan": "", "saat": "", "karakterler": [], "nesneler": [], "ses": {}}})

    # Zaten onayli degilken tekrar cagrilirsa kod 5 (HTTP 409) doner.
    with pytest.raises(SystemExit) as exc_5:
        hikaye.main(["onay-geri-al", str(film), "senaryo", "--json"])
    assert exc_5.value.code == 5

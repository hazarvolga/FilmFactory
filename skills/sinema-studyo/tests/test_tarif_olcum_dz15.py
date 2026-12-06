"""DZ-15: scripts/autoresearch_tarif/tarif_olcum.py bekci ve hedef dosya dogrulamasi."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

KOK = Path(__file__).resolve().parents[3]
TARIF_OLCUM_YOLU = KOK / "scripts" / "autoresearch_tarif" / "tarif_olcum.py"


def _yukle():
    spec = importlib.util.spec_from_file_location("tarif_olcum_dz15", TARIF_OLCUM_YOLU)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_tarif_olcum_sabitleri_ve_istem_blogu_guncel():
    mod = _yukle()
    assert mod.CAST_AI == "skills/sinema-studyo/scripts/_karakter_yapilandir.py"
    assert mod.TABAN_ETIKET == "bc08a03"
    hedef = KOK / mod.CAST_AI
    assert hedef.is_file()
    metin = hedef.read_text(encoding="utf-8")
    assert mod.ISTEM_BLOK.search(metin) is not None


def test_bekci_kontrol_yalniz_istem_blogu_degisince_gecer_disi_degisince_reddeder(monkeypatch, tmp_path):
    mod = _yukle()
    orijinal = (KOK / mod.CAST_AI).read_text(encoding="utf-8")
    sahte_kok = tmp_path / "repo"
    hedef = sahte_kok / mod.CAST_AI
    hedef.parent.mkdir(parents=True, exist_ok=True)
    degismis_istem = mod.ISTEM_BLOK.sub(
        'KARAKTER_YAPILANDIR_SISTEM = (\n    "deneme istem"\n)\n',
        orijinal,
        count=1,
    )
    assert degismis_istem != orijinal
    hedef.write_text(degismis_istem, encoding="utf-8")

    def sahte_git(*args: str) -> str:
        if args == ("diff", "--name-only", mod.TABAN_ETIKET):
            return f"{mod.CAST_AI}\nscripts/autoresearch_tarif/tarif_olcum.py\n"
        if args == ("status", "--porcelain", "-uall"):
            return ""
        if args == ("show", f"{mod.TABAN_ETIKET}:{mod.CAST_AI}"):
            return orijinal
        raise AssertionError(f"beklenmeyen git cagrisi: {args}")

    monkeypatch.setattr(mod, "KOK", sahte_kok)
    monkeypatch.setattr(mod, "_git", sahte_git)
    mod.bekci_kontrol()

    # Istem blogu disinda bir satir degisirse bekci sert reddetmeli (kural gevsetilmez).
    hedef.write_text(orijinal + "\n# izinsiz degisiklik\n", encoding="utf-8")
    with pytest.raises(SystemExit, match="BEKCI"):
        mod.bekci_kontrol()

    # Izin disi baska dosya degisirse bekci yine sert reddetmeli.
    hedef.write_text(degismis_istem, encoding="utf-8")
    monkeypatch.setattr(
        mod,
        "_git",
        lambda *args: "skills/sinema-studyo/scripts/oto.py\n" if args[:2] == ("diff", "--name-only") else sahte_git(*args),
    )
    with pytest.raises(SystemExit, match="BEKCI"):
        mod.bekci_kontrol()

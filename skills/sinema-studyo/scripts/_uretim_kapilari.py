#!/usr/bin/env python3
"""sinema-studyo 4 Uretim Kapisi degerlendiricisi (kutuphane/12 bolum 6).

Film projesinin uretim hazirligini 4 ayri kapida somut kontrol maddeleriyle degerlendirir:
  1. script_gate     : brief, senaryo/sinopsis, shotlist ve coverage map
  2. look_gate       : Look DNA kilidi, renk mirasi (LOOK=0 / HDR->SDR), keyframe goz denetimi
  3. production_gate : bolge/H3 lisansi, secili take kapsami, continuity.json kaydi (film kokunde)
  4. editorial_gate  : edit.json zaman cizelgesi, mix.json (-14 LUFS), lisans/haklar, teslim ciktisi

Her kapi ve her madde icin durum: "ok" | "uyari" | "blok".
Hicbir kapi "blok" degilse `hazir: True`.

CLI:
  sinema.py kapilar rapor <film> [--json]
"""
import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _kapi  # noqa: E402
import _look_dna  # noqa: E402
import _ortak  # noqa: E402
import _renk_mirasi  # noqa: E402

GECERLI_DURUMLAR = ("ok", "uyari", "blok")


def _madde(mid: str, ad: str, durum: str, detay: str) -> dict:
    return {"id": mid, "ad": ad, "durum": durum, "detay": detay}


def _kapi_ozetle(maddeler: list[dict]) -> dict:
    blok = sum(1 for m in maddeler if m["durum"] == "blok")
    uyari = sum(1 for m in maddeler if m["durum"] == "uyari")
    ok = sum(1 for m in maddeler if m["durum"] == "ok")
    if blok > 0:
        durum = "blok"
    elif uyari > 0:
        durum = "uyari"
    else:
        durum = "ok"
    return {
        "durum": durum,
        "maddeler": maddeler,
        "blok_sayisi": blok,
        "uyari_sayisi": uyari,
        "ok_sayisi": ok,
    }


def _script_gate(film: Path, sl: dict) -> dict:
    maddeler: list[dict] = []

    # 1. Brief
    brief_hata = _kapi.brief_sorunu(film)
    if brief_hata:
        maddeler.append(_madde("brief", "Brief (Asama 0)", "blok", brief_hata))
    else:
        maddeler.append(_madde("brief", "Brief (Asama 0)", "ok", "00_brief/brief.md dolu ve gecerli."))

    # 2. Senaryo veya sinopsis
    senaryo_json = film / "02_senaryo" / "senaryo.json"
    sinopsis_md = film / "02_senaryo" / "sinopsis.md"
    senaryo_var = senaryo_json.exists() and senaryo_json.stat().st_size > 2
    sinopsis_var = sinopsis_md.exists() and len(sinopsis_md.read_text(encoding="utf-8", errors="ignore").strip()) > 0
    if senaryo_var or sinopsis_var:
        kaynak = "senaryo.json" if senaryo_var else "sinopsis.md"
        maddeler.append(_madde("senaryo", "Senaryo / Sinopsis", "ok", f"02_senaryo/{kaynak} mevcut."))
    else:
        maddeler.append(_madde("senaryo", "Senaryo / Sinopsis", "blok", "02_senaryo/senaryo.json veya sinopsis.md bulunamadi."))

    # 3. Shotlist
    shots = [s for s in sl.get("shots", []) if isinstance(s, dict) and s.get("id")]
    if shots:
        maddeler.append(_madde("shotlist", "Plan Listesi (shotlist.json)", "ok", f"{len(shots)} plan tanimli."))
    else:
        maddeler.append(_madde("shotlist", "Plan Listesi (shotlist.json)", "blok", "03_previz/shotlist.json bos veya yok."))

    # 4. Coverage map
    cov_yol = film / "03_previz" / "coverage_map.json"
    if cov_yol.exists():
        cov = _ortak.json_oku(cov_yol, {})
        oran = cov.get("kapsama_orani")
        if isinstance(oran, (int, float)) and oran < 1.0:
            maddeler.append(_madde("coverage_map", "Script Lining / Coverage Map", "uyari", f"Beat kapsama orani %{oran * 100:.0f} (< %100)."))
        else:
            maddeler.append(_madde("coverage_map", "Script Lining / Coverage Map", "ok", "03_previz/coverage_map.json mevcut."))
    else:
        maddeler.append(_madde("coverage_map", "Script Lining / Coverage Map", "uyari", "03_previz/coverage_map.json henuz uretilmemis."))

    return _kapi_ozetle(maddeler)


def _look_gate(film: Path, sl: dict) -> dict:
    maddeler: list[dict] = []

    # 1. Look DNA
    dna = _look_dna.yukle(film)
    if not dna:
        maddeler.append(_madde("look_dna", "Look DNA (Gorsel Anayasa)", "blok", "01_bible/look_dna.json veya dolu 05-look-bible.md yok."))
    else:
        dna_uyari = _look_dna.dogrula(dna)
        if dna_uyari:
            maddeler.append(_madde("look_dna", "Look DNA (Gorsel Anayasa)", "uyari", f"Look DNA uyarilari: {'; '.join(dna_uyari[:2])}"))
        elif not dna.get("kilitli"):
            maddeler.append(_madde("look_dna", "Look DNA (Gorsel Anayasa)", "uyari", "Look DNA mevcut ancak henuz kilitlenmemis (dna kilitle)."))
        else:
            maddeler.append(_madde("look_dna", "Look DNA (Gorsel Anayasa)", "ok", "Look DNA kilitli ve temiz."))

    # 2. Renk mirasi & LOOK=0 / HDR->SDR kurali
    renk_rapor = _renk_mirasi.resolve_renk_raporu(film)
    if renk_rapor.get("uyarilar"):
        maddeler.append(_madde("renk_mirasi", "Renk Mirasi (LOOK=0 & ACES 2.0)", "uyari", "; ".join(renk_rapor["uyarilar"][:2])))
    else:
        maddeler.append(
            _madde(
                "renk_mirasi",
                "Renk Mirasi (LOOK=0 & ACES 2.0)",
                "ok",
                f"LOOK=0={renk_rapor['master_look_zero']}, HDR={renk_rapor['hdr_direction']}.",
            )
        )

    # 3. Keyframe 3 maddelik goz denetimi
    kf_hata = _kapi.keyframe_sorunu(film)
    shots = [s for s in sl.get("shots", []) if isinstance(s, dict) and s.get("id")]
    if kf_hata:
        maddeler.append(_madde("keyframe_goz", "Keyframe 3 Maddelik Goz Kapisi", "blok", kf_hata))
    elif shots and all(str(x.get("engine") or _ortak.varsayilan_motor()).strip().lower() != "h3" for x in shots):
        # Blender/kod/still planlarinda AI keyframe uretilmez: goz kapisi uygulanmaz (varsayilan motor h3 sayilir, karisik film etkilenmez).
        maddeler.append(_madde("keyframe_goz", "Keyframe 3 Maddelik Goz Kapisi", "ok", "H3 plani yok: keyframe goz denetimi gerekmez."))
    elif shots and not _kapi.keyframe_durumlari(film):
        maddeler.append(_madde("keyframe_goz", "Keyframe 3 Maddelik Goz Kapisi", "uyari", "Planlar icin henuz keyframe dosyasi uretilmemis."))
    else:
        maddeler.append(_madde("keyframe_goz", "Keyframe 3 Maddelik Goz Kapisi", "ok", "Tum keyframe goz denetimleri guncel."))

    return _kapi_ozetle(maddeler)


def _production_gate(film: Path, sl: dict) -> dict:
    maddeler: list[dict] = []
    shots = [s for s in sl.get("shots", []) if isinstance(s, dict) and s.get("id")]

    # 1. H3 Bolge & Lisans Kapisi
    h3_kullaniyor = any(str(s.get("engine") or "h3").lower() == "h3" for s in shots) if shots else False
    if h3_kullaniyor:
        bolge_hata = _ortak.h3_bolge_sorunu(sl)
        if bolge_hata:
            maddeler.append(_madde("h3_lisans", "Bolge & H3 Lisans Kapisi", "blok", bolge_hata))
        else:
            maddeler.append(_madde("h3_lisans", "Bolge & H3 Lisans Kapisi", "ok", "Gosterim bolgesi ve H3 lisans onayi gecerli."))
    else:
        maddeler.append(_madde("h3_lisans", "Bolge & H3 Lisans Kapisi", "ok", "H3 motoru kullanan plan yok veya shotlist bos."))

    # 2. Take secimi (04_cekim/take-log.csv)
    log = _ortak.take_log(film)
    if not shots:
        maddeler.append(_madde("take_secimi", "Secili Take Kapsami", "blok", "Plan olmadigi icin take kapsami dogrulanamiyor."))
    else:
        secili_planlar = [s["id"] for s in shots if _ortak.secili_take(log, s["id"])]
        if len(secili_planlar) == len(shots):
            maddeler.append(_madde("take_secimi", "Secili Take Kapsami", "ok", f"{len(secili_planlar)}/{len(shots)} planin secili take'i var."))
        elif len(secili_planlar) == 0:
            maddeler.append(_madde("take_secimi", "Secili Take Kapsami", "blok", f"0/{len(shots)} plan icin SECILDI take kaydi var."))
        else:
            maddeler.append(_madde("take_secimi", "Secili Take Kapsami", "uyari", f"{len(secili_planlar)}/{len(shots)} planin secili take'i tamam."))

    # 3. Sureklilik kaydi (film kokunde continuity.json)
    cont_yol = film / _ortak.CONTINUITY_DOSYA
    if cont_yol.exists() and cont_yol.stat().st_size > 2:
        maddeler.append(_madde("sureklilik", "Sureklilik Kaydi (continuity.json)", "ok", f"{_ortak.CONTINUITY_DOSYA} mevcut."))
    else:
        maddeler.append(_madde("sureklilik", "Sureklilik Kaydi (continuity.json)", "uyari", f"{_ortak.CONTINUITY_DOSYA} (film kokunde) bulunamadi."))

    return _kapi_ozetle(maddeler)


def _editorial_gate(film: Path) -> dict:
    maddeler: list[dict] = []

    # 1. Kurgu zaman cizelgesi (05_kurgu/edit.json)
    ed = _ortak.json_oku(film / "05_kurgu" / "edit.json", {})
    klipler = ed.get("klipler") if isinstance(ed, dict) else None
    if isinstance(klipler, list) and len(klipler) > 0:
        maddeler.append(_madde("edit_json", "Kurgu Zaman Cizelgesi (edit.json)", "ok", f"{len(klipler)} klip dizilmis."))
    else:
        maddeler.append(_madde("edit_json", "Kurgu Zaman Cizelgesi (edit.json)", "blok", "05_kurgu/edit.json bos veya klip yok."))

    # 2. Ses miksi (06_ses/mix/mix.json, -14 LUFS)
    mix_yol = film.joinpath(*_ortak.MIX_YOLU)
    mix_rel = "/".join(_ortak.MIX_YOLU)
    if mix_yol.exists():
        mix = _ortak.json_oku(mix_yol, {})
        hedef_lufs = mix.get("hedef_lufs", mix.get("target_lufs", -14.0))
        try:
            lufs_f = float(hedef_lufs)
        except (TypeError, ValueError):
            lufs_f = -14.0
        if abs(lufs_f - (-14.0)) > 2.0:
            maddeler.append(_madde("ses_miks", "Ses Miksi (-14 LUFS)", "uyari", f"Hedef LUFS {lufs_f:g} (-14 LUFS yayin standardindan farkli)."))
        else:
            maddeler.append(_madde("ses_miks", "Ses Miksi (-14 LUFS)", "ok", f"{mix_rel} mevcut (hedef {lufs_f:g} LUFS)."))
    else:
        maddeler.append(_madde("ses_miks", "Ses Miksi (-14 LUFS)", "uyari", f"{mix_rel} henuz olusturulmamis."))

    # 3. Lisans ve haklar raporu (08_teslim); Poly Haven/stok varliklari `stock` alanindan sayilir
    teslim_dir = film / _ortak.TESLIM_DIZINI
    lisans_md = teslim_dir / "LICENSE_REPORT.md"
    rights_json = film.joinpath(*_ortak.HAKLAR_YOLU)
    if lisans_md.exists() or rights_json.exists():
        detay = "08_teslim altinda lisans/hak kaydi mevcut."
        haklar = _ortak.json_oku(rights_json, {}) if rights_json.exists() else {}
        stok = haklar.get(_ortak.HAKLAR_STOK_ALANI) if isinstance(haklar, dict) else None
        ph = [k for k in (stok or []) if isinstance(k, dict) and k.get("source") == _ortak.HAKLAR_STOK_KAYNAK_POLYHAVEN]
        if ph:
            detay += f" Poly Haven (CC0) varligi: {len(ph)} kayit."
        maddeler.append(_madde("lisans_raporu", "Lisans & Haklar Raporu", "ok", detay))
    else:
        maddeler.append(_madde("lisans_raporu", "Lisans & Haklar Raporu", "uyari", "08_teslim/LICENSE_REPORT.md veya rights.json yok."))

    # 4. Teslim / kurgu ciktisi (masters/, 4k/ ... alt klasorler dahil)
    teslim_video = (
        [p for p in teslim_dir.rglob("*") if p.is_file() and p.suffix.lower() in _ortak.TESLIM_VIDEO_UZANTILARI]
        if teslim_dir.exists() else []
    )
    if teslim_video:
        maddeler.append(_madde("teslim_master", "Teslim Master Ciktisi", "ok", f"{len(teslim_video)} teslim videosu mevcut."))
    else:
        maddeler.append(_madde("teslim_master", "Teslim Master Ciktisi", "uyari", "08_teslim icinde henuz master video yok."))

    return _kapi_ozetle(maddeler)


def dort_kapi_raporu(film) -> dict:
    """4 uretim kapisini (script, look, production, editorial) degerlendirir ve yapilandirilmis rapor doner."""
    film_yol = Path(film)
    sl = _ortak.json_oku(film_yol / "03_previz" / "shotlist.json", {"shots": []})

    script_gate = _script_gate(film_yol, sl)
    look_gate = _look_gate(film_yol, sl)
    production_gate = _production_gate(film_yol, sl)
    editorial_gate = _editorial_gate(film_yol)

    kapilar = {
        "script_gate": script_gate,
        "look_gate": look_gate,
        "production_gate": production_gate,
        "editorial_gate": editorial_gate,
    }
    durumlar = [k["durum"] for k in kapilar.values()]
    if "blok" in durumlar:
        genel_durum = "blok"
    elif "uyari" in durumlar:
        genel_durum = "uyari"
    else:
        genel_durum = "ok"

    return {
        "film": str(film_yol),
        "durum": genel_durum,
        "hazir": genel_durum != "blok",
        "tam_hazir": genel_durum == "ok",
        "script_gate": script_gate,
        "look_gate": look_gate,
        "production_gate": production_gate,
        "editorial_gate": editorial_gate,
    }


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="sinema.py kapilar",
        description="4 Uretim Kapisi (script, look, production, editorial) hazirlik raporu.",
    )
    sub = p.add_subparsers(dest="komut", required=True)
    p_rapor = sub.add_parser("rapor", help="Film icin 4 uretim kapisi raporunu uret.")
    p_rapor.add_argument("film", help="Film klasoru veya adi")
    p_rapor.add_argument("--json", action="store_true", help="JSON cikti ver")
    return p


def k_kapilar(args=None) -> None:
    """CLI handler: rapor <film> [--json]."""
    if isinstance(args, argparse.Namespace):
        a = args
    else:
        a = _parser().parse_args(args)

    film = _ortak.film_yolu(a.film)
    if a.komut == "rapor":
        rapor = dort_kapi_raporu(film)
        if getattr(a, "json", False):
            print(json.dumps(rapor, ensure_ascii=False, indent=2))
            return
        etiket = "HAZIR" if rapor["hazir"] else "BLOKLU"
        print(f"4 Uretim Kapisi [{etiket} / {rapor['durum'].upper()}]: {film}")
        for ad in ("script_gate", "look_gate", "production_gate", "editorial_gate"):
            k = rapor[ad]
            print(f"  [{k['durum'].upper():5s}] {ad} (ok={k['ok_sayisi']}, uyari={k['uyari_sayisi']}, blok={k['blok_sayisi']})")
            for m in k["maddeler"]:
                print(f"      - [{m['durum'].upper():5s}] {m['ad']}: {m['detay']}")


if __name__ == "__main__":
    k_kapilar(sys.argv[1:])

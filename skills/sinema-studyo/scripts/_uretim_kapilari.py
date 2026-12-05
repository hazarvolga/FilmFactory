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
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _diyalog_kilidi  # noqa: E402
import _kapi  # noqa: E402
import _uzun_metraj  # noqa: E402
import _look_dna  # noqa: E402
import _ortak  # noqa: E402
import _miks_kaynak  # noqa: E402
import _pickup  # noqa: E402
import _senaryo  # noqa: E402
import hikaye  # noqa: E402
import mix  # noqa: E402
import _renk_mirasi  # noqa: E402

GECERLI_DURUMLAR = ("ok", "uyari", "blok")


# Raporda yalniz bu maddeler "blok" kalir (yonetmenin mandati); diger tum bloklar uyari olur.
# Sert kapilarla (_kapi_kademe.SERT_KAPILAR) uyumlu tutulur; kapi adi degil rapor madde kimligi oldugundan ayri durur.
# "lisans" kullanilmaz: gercek madde kimligi "lisans_raporu" hicbir zaman blok olmaz.
BLOK_MADDELERI = frozenset({"h3_lisans", "lisans", "teslim_master", "keyframe_goz"})


def _madde(mid: str, ad: str, durum: str, detay: str) -> dict:
    if durum == "blok" and mid not in BLOK_MADDELERI:
        durum = "uyari"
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

    hikaye_durumu = hikaye.durum_hesapla(film)
    senaryo = _senaryo.yukle(film)
    dogrudan = hikaye.dogrudan_mi(film)
    sorunlar = []
    for ad in (("senaryo",) if dogrudan else ("sinopsis", "senaryo")):
        halka = hikaye_durumu[ad]
        onay = halka["onay"]
        if halka["durum"] != "onayli":
            sorunlar.append(f"{ad}: {halka['durum']}")
        elif not isinstance(onay, dict) or not onay or onay.get("kaynak") != "yonetmen":
            sorunlar.append(f"{ad}: yonetmen onayi yok")
    sahneler = senaryo.get("sahneler") or []
    if not dogrudan and (senaryo.get("son_gecis") != 2 or any(s.get("kimlik_kilitli") is False for s in sahneler)):
        sorunlar.append("senaryo gecis 2 tamamlanmadi")
    eksik = _senaryo.yeni_oneri_topla(sahneler)
    if eksik:
        sorunlar.append(f"{len(eksik)} eksik kayit")
    maddeler.append(_madde("senaryo", "Senaryo / Sinopsis", "blok" if sorunlar else "ok",
                           "; ".join(sorunlar) if sorunlar else "Hikaye zinciri onayli ve guncel."))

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
    kf_hata, kf_uyari = _kapi.keyframe_sorunu_kademeli(film)
    shots = [s for s in sl.get("shots", []) if isinstance(s, dict) and s.get("id")]
    if kf_hata:
        maddeler.append(_madde("keyframe_goz", "Keyframe 3 Maddelik Goz Kapisi", "blok", kf_hata))
    elif kf_uyari:
        # Goz kaydi eksik/bayat her kipte uyaridir; yalniz "kontrol gerekli" kare blok (yukaridaki dal).
        # `otomatik` bayragi pilotun (otomatik kip) "onay bekliyor" ayrimi icin korunur.
        if _kapi.otomatik_kip_mi(film):
            maddeler.append({**_madde("keyframe_goz", "Keyframe 3 Maddelik Goz Kapisi", "uyari",
                                      f"Otomatik kip: {kf_uyari}"), "otomatik": True})
        else:
            maddeler.append(_madde("keyframe_goz", "Keyframe 3 Maddelik Goz Kapisi", "uyari", kf_uyari))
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
            madde = _madde("h3_lisans", "Bolge & H3 Lisans Kapisi", "blok", bolge_hata)
            if _ortak.h3_yalniz_lisans_eksik(sl):
                # Faz 1.5a: lisans ilk H3 cekiminden once istenir; on-hazirlik ve hikaye ilerler (cekim yine bloklu)
                madde = {**madde, "ertelenebilir": True}
            maddeler.append(madde)
        else:
            maddeler.append(_madde("h3_lisans", "Bolge & H3 Lisans Kapisi", "ok", "Gosterim bolgesi ve H3 lisans onayi gecerli."))
    else:
        maddeler.append(_madde("h3_lisans", "Bolge & H3 Lisans Kapisi", "ok", "H3 motoru kullanan plan yok veya shotlist bos."))

    # 2. Take secimi (04_cekim/take-log.csv)
    log = _ortak.take_log(film)
    if not shots:
        maddeler.append(_madde("take_secimi", "Secili Take Kapsami", "blok", "Plan olmadigi icin take kapsami dogrulanamiyor."))
    else:
        # secili_take gibi son SECILDI satirini esas al (eski loglarda ayni take yinelenebilir).
        secili = {r.get("shot"): r for r in log if r.get("karar", "").upper() == "SECILDI" and r.get("take")}
        eksik = [s["id"] for s in shots if s["id"] not in secili]
        # Eski take-log'larda izlendi sutunu hic yok: izleme kaniti olmadigi icin uyari, blok degil.
        sutunsuz = [secili[s["id"]]["take"] for s in shots if s["id"] in secili and "izlendi" not in secili[s["id"]]]
        izlenmemis = [secili[s["id"]]["take"] for s in shots if s["id"] in secili
                      and "izlendi" in secili[s["id"]]
                      and (secili[s["id"]].get("izlendi") or "").strip().lower() != "evet"]
        sorunlar = []
        if eksik:
            sorunlar.append("SECILDI kaydi yok: " + ", ".join(eksik))
        if izlenmemis:
            sorunlar.append("Secili take izlenmemis: " + ", ".join(izlenmemis))
        if sutunsuz:
            sorunlar.append(f"Eski take-log (izlendi sutunu yok), izleme dogrulanamadi: {len(sutunsuz)} take")
        durum = "blok" if len(eksik) == len(shots) or izlenmemis else "uyari" if eksik or sutunsuz else "ok"
        maddeler.append(_madde("take_secimi", "Secili Take Kapsami", durum,
                               "; ".join(sorunlar) if sorunlar else f"{len(shots)} planin secili take'i izlenmis."))

    # 3. Sureklilik kaydi (film kokunde continuity.json)
    cont_yol = film / _ortak.CONTINUITY_DOSYA
    if cont_yol.exists() and cont_yol.stat().st_size > 2:
        maddeler.append(_madde("sureklilik", "Sureklilik Kaydi (continuity.json)", "ok", f"{_ortak.CONTINUITY_DOSYA} mevcut."))
    else:
        maddeler.append(_madde("sureklilik", "Sureklilik Kaydi (continuity.json)", "uyari", f"{_ortak.CONTINUITY_DOSYA} (film kokunde) bulunamadi."))

    # 4. Diyalog ses kilidi (yalniz VO varsa; uyari, sert kapi degil)
    diyalog = _diyalog_kilidi.kapi_maddesi(film)
    if diyalog:
        maddeler.append(_madde(diyalog["id"], diyalog["ad"], diyalog["durum"], diyalog["detay"]))

    return _kapi_ozetle(maddeler)


def _miks_maddesi(film):
    dizin = film.joinpath(*_ortak.MIX_YOLU).parent
    dosya = next((p for p in (dizin / "mix_youtube_14lufs.wav", dizin / "master.wav") if p.is_file()), None)
    if dosya is None:
        surumler = [p for p in dizin.glob("mix-v*.wav") if p.stem[5:].isdigit() and p.is_file()]
        dosya = max(surumler, key=lambda p: int(p.stem[5:]), default=None)
    if dosya is None:
        dosya = _miks_kaynak.en_yeni_miks(film)
        if dosya is not None:
            durum, neden = _miks_kaynak.denetle(film, dosya)
            if durum != "tamam":
                return _madde("ses_miks", "Ses Miksi (-14 LUFS)", "uyari", f"{dosya.name}: {neden}")
    ad = "Ses Miksi (-14 LUFS)"
    if dosya is None:
        return _madde("ses_miks", ad, "uyari", "Olculecek final miks ciktisi yok.")
    lufs = mix.kayitli_lufs(dosya)
    if lufs is None:
        return _madde("ses_miks", ad, "uyari", f"{dosya.name}: guncel LUFS olcumu yok (miks measure).")
    return _madde("ses_miks", ad, "ok" if abs(lufs + 14) <= 1 else "uyari",
                  f"{dosya.name}: olculen {lufs:g} LUFS (hedef -14 +/- 1 LUFS).")


def _master_sorunu(dosya):
    ffprobe = Path("/opt/homebrew/bin/ffprobe")
    try:
        sonuc = subprocess.run([str(ffprobe) if ffprobe.is_file() else "ffprobe", "-v", "error",
                                "-show_entries", "stream=codec_type,codec_name,codec_tag_string,pix_fmt:stream_disposition=attached_pic",
                                "-of", "json", str(dosya)], check=True, capture_output=True, timeout=10)
        akislar = json.loads(sonuc.stdout)["streams"]
    except (OSError, subprocess.SubprocessError, ValueError, KeyError):
        return "ffprobe dosyayi acamadi"
    video = next((s for s in akislar if s.get("codec_type") == "video" and
                  not s.get("disposition", {}).get("attached_pic")), None)
    if not video:
        return "video akisi yok"
    if video.get("codec_name") != "hevc":
        return f"kodek {video.get('codec_name')} (HEVC gerekli)"
    if dosya.suffix.lower() in (".mp4", ".mov") and video.get("codec_tag_string") != "hvc1":
        return f"HEVC etiketi {video.get('codec_tag_string')} (hvc1 gerekli)"
    if "10" not in video.get("pix_fmt", ""):
        return f"{video.get('pix_fmt')} (10-bit gerekli)"
    if not any(s.get("codec_type") == "audio" for s in akislar):
        return "ses akisi yok"
    return None


def _editorial_gate(film: Path) -> dict:
    maddeler: list[dict] = []

    # 1. Kurgu zaman cizelgesi (05_kurgu/edit.json)
    ed = _ortak.json_oku(film / "05_kurgu" / "edit.json", {})
    klipler = ed.get("klipler") if isinstance(ed, dict) else None
    if isinstance(klipler, list) and len(klipler) > 0:
        maddeler.append(_madde("edit_json", "Kurgu Zaman Cizelgesi (edit.json)", "ok", f"{len(klipler)} klip dizilmis."))
    else:
        maddeler.append(_madde("edit_json", "Kurgu Zaman Cizelgesi (edit.json)", "blok", "05_kurgu/edit.json bos veya klip yok."))

    acik = [p for p in _pickup.pickup_listele(film) if p.get("durum") != "kabul"]
    detay = ", ".join(f"{p.get('pickup_id')} ({p.get('durum')})" for p in acik)
    maddeler.append(_madde("pickup", "Pickup Kuyrugu", "blok" if acik else "ok",
                           f"Acik pickup: {detay}" if acik else "Acik pickup yok."))
    maddeler.append(_miks_maddesi(film))

    # 3. Lisans ve haklar raporu (08_teslim); Poly Haven/stok varliklari `stock` alanindan sayilir
    teslim_dir = film / _ortak.TESLIM_DIZINI
    lisans_md = teslim_dir / "LICENSE_REPORT.md"
    rights_json = film.joinpath(*_ortak.HAKLAR_YOLU)
    haklar = _ortak.json_oku(rights_json, {}) if rights_json.exists() else {}
    # film_baslat'in iskelet rights.json'u (bos listeler + varsayilan other_models) lisans/hak kaydi sayilmaz.
    hak_kaydi = isinstance(haklar, dict) and any(isinstance(v, list) and v for k, v in haklar.items() if k != "other_models")
    if lisans_md.exists() or hak_kaydi:
        detay = "08_teslim altinda lisans/hak kaydi mevcut."
        stok = haklar.get(_ortak.HAKLAR_STOK_ALANI) if isinstance(haklar, dict) else None
        ph = [k for k in (stok or []) if isinstance(k, dict) and k.get("source") == _ortak.HAKLAR_STOK_KAYNAK_POLYHAVEN]
        if ph:
            detay += f" Poly Haven (CC0) varligi: {len(ph)} kayit."
        maddeler.append(_madde("lisans_raporu", "Lisans & Haklar Raporu", "ok", detay))
    else:
        neden = "rights.json yalniz iskelet, hak kaydi yok" if rights_json.exists() else "rights.json yok"
        maddeler.append(_madde("lisans_raporu", "Lisans & Haklar Raporu", "uyari",
                               f"08_teslim/LICENSE_REPORT.md yok; {neden} (sinema.py lisans)."))

    # Tekil upscale take'leri ve sosyal kesimler teslim master'i sayilmaz.
    teslim_video = sorted(p for klasor in (teslim_dir, teslim_dir / "masters") for p in klasor.glob("*")
                          if p.is_file() and p.suffix.lower() in _ortak.TESLIM_VIDEO_UZANTILARI)
    # Eski yerlesimde film toplami 4k/<film>_4k.mov veya .mp4 olarak da bulunur.
    teslim_video.extend(p for p in (teslim_dir / "4k").glob("*") if p.is_file()
                        and p.stem.lower() == f"{film.name.lower()}_4k" and p.suffix.lower() in _ortak.TESLIM_VIDEO_UZANTILARI)
    if teslim_video:
        sorunlar = [f"{p.name}: {neden}" for p in teslim_video if (neden := _master_sorunu(p))]
        maddeler.append(_madde("teslim_master", "Teslim Master Ciktisi", "blok" if sorunlar else "ok",
                               "; ".join(sorunlar) if sorunlar else f"{len(teslim_video)} HEVC 10-bit sesli master."))
    else:
        maddeler.append(_madde("teslim_master", "Teslim Master Ciktisi", "uyari", "08_teslim icinde henuz master video yok."))

    # Film tamamlanma ozeti (uyari; sert kapi degil): sahne take'i, tekrar, bosluk, hedef sure.
    tamam = _uzun_metraj.tamamlanma(film)
    eksikler = [f"{m['ad']}: {m['detay']}" for m in tamam["maddeler"] if m["durum"] != "ok"]
    maddeler.append(_madde("tamamlanma", "Film Tamamlanma Denetimi", tamam["durum"],
                           "; ".join(eksikler) if eksikler else "Her sahne secili, tekrar ve bosluk yok, sure hedefte."))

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

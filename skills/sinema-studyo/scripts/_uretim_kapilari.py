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
import math
import os
import re
import shutil
import subprocess
import sys
import time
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


MASTER_DOGRULAMA_ZAMAN_ASIMI_SN = 15.0
DEMUX_UST_ZAMAN_ASIMI_SN = 120.0
_SINIRLI_ARALIK = "%+#5"
_SON_ORNEK_KARE_SAYISI = 3
_PAKET_SAYISI_ORAN_TOLERANSI = 0.02
_PAKET_SAYISI_ASGARI_TOLERANS = 2
_SON_PAKET_ASGARI_SURE_TOLERANSI_SN = 0.25
_CODEC_TOKEN_RE = re.compile(r"(?:^|[_\-.])(hevc10|hevc|h265|prores|h264|x264|avc)(?=$|[_\-.])", re.IGNORECASE)
_CODEC_ESLEME = {
    "hevc10": "hevc10",
    "hevc": "hevc10",
    "h265": "hevc10",
    "prores": "prores",
    "prores_hw": "prores",
    "prores_ks": "prores",
    "h264": "h264",
    "x264": "h264",
    "avc": "h264",
}


def _ffprobe_yolu() -> str:
    bulunan = shutil.which("ffprobe")
    if bulunan:
        return bulunan
    homebrew = Path("/opt/homebrew/bin/ffprobe")
    if homebrew.is_file():
        return str(homebrew)
    return "ffprobe"


def _kapak_resmi_mi(akis: dict) -> bool:
    disp = akis.get("disposition")
    if not isinstance(disp, dict):
        return False
    deger = disp.get("attached_pic")
    if isinstance(deger, bool):
        return deger
    try:
        return int(deger or 0) == 1
    except (TypeError, ValueError):
        return str(deger).strip().lower() in ("1", "true", "yes")


def _sure_coz(deger) -> float | None:
    if deger is None or isinstance(deger, bool):
        return None
    try:
        sayi = float(deger)
    except (TypeError, ValueError):
        return None
    return sayi if math.isfinite(sayi) else None


def _codec_profili_norm(codec: str | None) -> str | None:
    if not codec:
        return None
    return _CODEC_ESLEME.get(str(codec).strip().lower())


def _dosya_codec_profili(dosya: Path, film_kok: Path | None = None) -> str | None:
    kok = dosya.stem
    if film_kok is not None:
        ad = film_kok.name
        if ad and kok.lower().startswith(ad.lower()):
            kalan = kok[len(ad):]
            if not kalan or kalan[0] in ("_", "-", "."):
                kok = kalan.lstrip("_-.")
    eslesmeler = _CODEC_TOKEN_RE.findall(kok)
    if not eslesmeler:
        return None
    return _codec_profili_norm(eslesmeler[-1])


def _film_koku_bul(dosya: Path, film: Path | str | None = None) -> Path | None:
    if film is not None:
        return Path(film)
    for ust in dosya.parents:
        if ust.name == _ortak.TESLIM_DIZINI:
            return ust.parent
    return None


def _pilot_teslim_codeci(film_kok: Path | None) -> str | None:
    if film_kok is None:
        return None
    pilot = _ortak.json_oku(film_kok / "pilot.json", {})
    teslim_cfg = pilot.get("teslim") if isinstance(pilot, dict) else None
    if not isinstance(teslim_cfg, dict):
        return None
    return _codec_profili_norm(teslim_cfg.get("codec"))


def _hevc10_sorunu(video: dict, uzanti: str) -> str | None:
    if video.get("codec_name") != "hevc":
        return f"kodek {video.get('codec_name')} (HEVC gerekli)"
    if uzanti in (".mp4", ".mov") and video.get("codec_tag_string") != "hvc1":
        return f"HEVC etiketi {video.get('codec_tag_string')} (hvc1 gerekli)"
    if "10" not in (video.get("pix_fmt") or ""):
        return f"{video.get('pix_fmt')} (10-bit gerekli)"
    return None


def _prores_sorunu(video: dict, uzanti: str) -> str | None:
    if uzanti != ".mov":
        return f"ProRes master .mov uzantili olmali ({uzanti or 'uzantisiz'})"
    if video.get("codec_name") != "prores":
        return f"kodek {video.get('codec_name')} (ProRes gerekli)"
    pix_fmt = video.get("pix_fmt") or ""
    if pix_fmt and not any(bit in pix_fmt for bit in ("10", "12")):
        return f"{pix_fmt} (ProRes 10-bit gerekli)"
    return None


def _h264_sorunu(video: dict, uzanti: str) -> str | None:
    if uzanti != ".mp4":
        return f"H.264 master .mp4 uzantili olmali ({uzanti or 'uzantisiz'})"
    if video.get("codec_name") != "h264":
        return f"kodek {video.get('codec_name')} (H.264 gerekli)"
    return None


def _codec_profil_sorunu(
    dosya: Path,
    video: dict,
    *,
    film: Path | str | None = None,
    beklenen_codec: str | None = None,
) -> str | None:
    uzanti = dosya.suffix.lower()
    film_kok = _film_koku_bul(dosya, film)
    hedef = _codec_profili_norm(beklenen_codec) or _dosya_codec_profili(dosya, film_kok)
    if hedef == "prores":
        return _prores_sorunu(video, uzanti)
    if hedef == "h264":
        return _h264_sorunu(video, uzanti)
    if hedef == "hevc10":
        return _hevc10_sorunu(video, uzanti)

    pilot_codec = _pilot_teslim_codeci(film_kok)
    kodek = video.get("codec_name")
    if uzanti == ".mov":
        if kodek == "prores":
            return _prores_sorunu(video, uzanti)
        if pilot_codec == "prores":
            return _prores_sorunu(video, uzanti)
        return _hevc10_sorunu(video, uzanti)

    if pilot_codec == "h264":
        if kodek == "h264":
            return _h264_sorunu(video, uzanti)
        if kodek == "hevc":
            return _hevc10_sorunu(video, uzanti)
        return f"kodek {kodek} (H.264 veya HEVC 10-bit gerekli)"

    return _hevc10_sorunu(video, uzanti)


def _pozitif_tam_sayi(deger) -> int | None:
    if deger is None or isinstance(deger, bool):
        return None
    try:
        sayi = int(str(deger).strip())
    except (TypeError, ValueError):
        return None
    return sayi if sayi > 0 else None


def _medya_sonuc(
    *,
    gecerli: bool,
    hata: str | None = None,
    sure: float = 0.0,
    kare_sayisi: int | None = None,
    video_akisi: dict | None = None,
    ses_akisi: dict | None = None,
    stderr: str = "",
) -> dict:
    return {
        "gecerli": gecerli,
        "hata": hata,
        "sure": sure,
        "kare_sayisi": kare_sayisi,
        "video_akisi": video_akisi,
        "ses_akisi": ses_akisi,
        "stderr": stderr,
    }


def _ffprobe_calistir(cmd: list[str], zaman_asimi: float) -> tuple[dict | None, str | None, str]:
    """ffprobe komutunu zaman sinirli calistirir; (json_veri, hata, stderr) doner."""
    try:
        sonuc = subprocess.run(
            cmd,
            check=False,
            capture_output=True,
            text=True,
            timeout=zaman_asimi,
        )
    except FileNotFoundError:
        return None, "ffprobe bulunamadi (medya dogrulanamadi)", ""
    except subprocess.TimeoutExpired:
        return None, f"ffprobe zaman asimina ugradi ({zaman_asimi:g} sn)", ""
    except (OSError, subprocess.SubprocessError):
        return None, "ffprobe dosyayi acamadi", ""

    stderr = (sonuc.stderr or "").strip()
    ilk_satir = stderr.splitlines()[0].strip() if stderr else ""
    if sonuc.returncode != 0:
        detay = f": {ilk_satir}" if ilk_satir else ""
        return None, f"ffprobe dosyayi acamadi{detay}", stderr
    if stderr:
        return None, f"ffprobe medya hatasi: {ilk_satir}", stderr
    try:
        veri = json.loads(sonuc.stdout or "")
    except ValueError:
        return None, "ffprobe ciktisi gecersiz", stderr
    if not isinstance(veri, dict):
        return None, "ffprobe ciktisi gecersiz", stderr
    return veri, None, stderr


def _akis_ornek_var_mi(veri: dict, akis: dict, beklenen_tur: str) -> bool:
    akis_idx = akis.get("index")
    for anahtar, tur_alani in (("frames", "media_type"), ("packets", "codec_type")):
        ogeler = veri.get(anahtar)
        if not isinstance(ogeler, list):
            continue
        for oge in ogeler:
            if not isinstance(oge, dict):
                continue
            if akis_idx is not None and oge.get("stream_index") is not None:
                if oge.get("stream_index") != akis_idx:
                    continue
            elif oge.get(tur_alani) != beklenen_tur:
                continue
            if anahtar == "packets":
                boyut = _sure_coz(oge.get("size"))
                if boyut is not None and boyut <= 0:
                    continue
            return True
    return False


def _fps_coz(video: dict) -> float | None:
    for alan in ("avg_frame_rate", "r_frame_rate"):
        ham = video.get(alan)
        if not ham or str(ham).strip() in ("0/0", "N/A"):
            continue
        try:
            metin = str(ham).strip()
            if "/" in metin:
                pay, payda = metin.split("/", 1)
                p_f, d_f = float(pay), float(payda)
                if d_f <= 0 or p_f <= 0:
                    continue
                oran = p_f / d_f
            else:
                oran = float(metin)
        except (TypeError, ValueError):
            continue
        if math.isfinite(oran) and 0.1 <= oran <= 1000.0:
            return oran
    return None


def _son_paket_toleransi_sn(fps: float | None) -> float:
    return max(_SON_PAKET_ASGARI_SURE_TOLERANSI_SN, 2.0 / fps) if fps else 0.5


def _asgari_video_paketi(sure: float, fps: float | None) -> int | None:
    if fps is None or sure <= 0:
        return None
    beklenen = sure * fps
    tolerans = max(_PAKET_SAYISI_ASGARI_TOLERANS, math.ceil(beklenen * _PAKET_SAYISI_ORAN_TOLERANSI))
    return max(1, math.floor(beklenen) - tolerans)


def _demux_zaman_asimi(zaman_asimi: float, sure: float) -> float:
    taban = float(zaman_asimi)
    if taban < MASTER_DOGRULAMA_ZAMAN_ASIMI_SN:
        return taban
    return min(DEMUX_UST_ZAMAN_ASIMI_SN, max(taban, 15.0 + max(0.0, sure) * 0.05))


def _akis_eslestir(akislar: list[dict], hedef: dict, beklenen_tur: str) -> dict | None:
    hedef_idx = hedef.get("index")
    if hedef_idx is not None:
        for a in akislar:
            if a.get("index") == hedef_idx:
                return a
    if beklenen_tur == "video":
        return next((a for a in akislar if a.get("codec_type") == "video" and not _kapak_resmi_mi(a)), None)
    return next((a for a in akislar if a.get("codec_type") == beklenen_tur), None)


def _akis_son_bitis_sn(paketler: list[dict], akis: dict, beklenen_tur: str) -> float | None:
    akis_idx = akis.get("index")
    en_buyuk: float | None = None
    for pkt in paketler:
        if not isinstance(pkt, dict):
            continue
        if akis_idx is not None and pkt.get("stream_index") is not None:
            if pkt.get("stream_index") != akis_idx:
                continue
        elif pkt.get("codec_type") != beklenen_tur:
            continue
        boyut = _sure_coz(pkt.get("size"))
        if boyut is not None and boyut <= 0:
            continue
        ts = _sure_coz(pkt.get("pts_time"))
        if ts is None:
            ts = _sure_coz(pkt.get("dts_time"))
        if ts is None:
            continue
        dur = _sure_coz(pkt.get("duration_time"))
        bitis = ts + (dur if dur is not None and dur > 0 else 0.0)
        if en_buyuk is None or bitis > en_buyuk:
            en_buyuk = bitis
    return en_buyuk


def _tek_akis_okunur_mu(
    dosya: Path,
    akis: dict,
    beklenen_tur: str,
    zaman_asimi: float,
    *,
    aralik: str = "%+#1",
) -> tuple[bool, str | None, str]:
    """Tek akis icin sinirli decode dogrulamasi (baslangic yedegi ve son ~1 sn orneklemesi)."""
    secici = str(akis["index"]) if akis.get("index") is not None else ("v:0" if beklenen_tur == "video" else "a:0")
    cmd = [
        _ffprobe_yolu(),
        "-v",
        "error",
        "-select_streams",
        secici,
        "-read_intervals",
        aralik,
        "-show_entries",
        "frame=stream_index,media_type",
        "-of",
        "json",
        str(dosya),
    ]
    veri, hata, stderr = _ffprobe_calistir(cmd, zaman_asimi)
    if hata:
        return False, hata, stderr
    if not _akis_ornek_var_mi(veri or {}, akis, beklenen_tur):
        tur_etiket = "video karesi" if beklenen_tur == "video" else "ses paketi"
        return False, f"gercek {tur_etiket} okunamadi", stderr
    return True, None, stderr


def video_medya_dogrula(
    dosya,
    *,
    ses_gerekli: bool = False,
    kare_sayisi_gerekli: bool = False,
    zaman_asimi: float = 15.0,
) -> dict:
    """Ortak medya dogrulayicisi (CX-1 teslim master + CX-4 cekim/olcum tek kaynagi).

    3 katmanli kontrol:
      1. Baslangic sinirli decode (%+#5) + akis/sure/stderr denetimi.
      2. Tam dosya paket duzeyi demux (-count_packets; kare_sayisi_gerekli ise -count_frames) + paket sayisi butunlugu.
      3. Son ~1 sn paket zaman damgasi (pts+sure >= sure - max(0.25, 2/fps)) ve son ~1 sn gercek decode orneklemesi.

    Donus: {"gecerli": bool, "hata": str | None, "sure": float,
            "kare_sayisi": int | None, "video_akisi": dict | None,
            "ses_akisi": dict | None, "stderr": str}
    """
    p = Path(dosya)
    if not p.is_file():
        return _medya_sonuc(gecerli=False, hata="medya dosyasi bulunamadi")
    try:
        boyut = p.stat().st_size
    except OSError:
        return _medya_sonuc(gecerli=False, hata="medya dosyasi okunamadi")
    if boyut <= 0:
        return _medya_sonuc(gecerli=False, hata="medya dosyasi bos (0 bayt)")

    baslangic = time.monotonic()

    # 1. Baslangic sinirli decode + ust veri / sure / stderr kontrolu
    bas_cmd = [
        _ffprobe_yolu(),
        "-v",
        "error",
        "-read_intervals",
        _SINIRLI_ARALIK,
        "-show_entries",
        "format=duration:stream=index,codec_type,codec_name,codec_tag_string,pix_fmt,duration,avg_frame_rate,r_frame_rate:stream_disposition=attached_pic:frame=stream_index,media_type",
        "-of",
        "json",
        str(p),
    ]
    veri, hata, stderr = _ffprobe_calistir(bas_cmd, float(zaman_asimi))
    if hata:
        return _medya_sonuc(gecerli=False, hata=hata, stderr=stderr)
    if not isinstance(veri.get("streams"), list):
        return _medya_sonuc(gecerli=False, hata="ffprobe ciktisi gecersiz", stderr=stderr)

    akislar = [s for s in veri["streams"] if isinstance(s, dict)]
    video = next((s for s in akislar if s.get("codec_type") == "video" and not _kapak_resmi_mi(s)), None)
    ses = next((s for s in akislar if s.get("codec_type") == "audio"), None)
    if not video:
        if any(s.get("codec_type") == "video" and _kapak_resmi_mi(s) for s in akislar):
            return _medya_sonuc(gecerli=False, hata="gercek video akisi yok (yalniz kapak resmi)", ses_akisi=ses, stderr=stderr)
        return _medya_sonuc(gecerli=False, hata="video akisi yok", ses_akisi=ses, stderr=stderr)

    v_sure = _sure_coz(video.get("duration"))
    fmt = veri.get("format") if isinstance(veri.get("format"), dict) else {}
    f_sure = _sure_coz(fmt.get("duration"))
    if v_sure is not None:
        if v_sure <= 0:
            return _medya_sonuc(gecerli=False, hata="video suresi gecersiz (sure <= 0)", video_akisi=video, ses_akisi=ses, stderr=stderr)
        if f_sure is not None and f_sure <= 0:
            return _medya_sonuc(gecerli=False, hata="dosya suresi gecersiz (sure <= 0)", video_akisi=video, ses_akisi=ses, stderr=stderr)
        sure = v_sure
    elif f_sure is None or f_sure <= 0:
        return _medya_sonuc(gecerli=False, hata="gecerli sure bilgisi yok (sure <= 0)", video_akisi=video, ses_akisi=ses, stderr=stderr)
    else:
        sure = f_sure

    if ses_gerekli:
        if not ses:
            return _medya_sonuc(gecerli=False, hata="ses akisi yok", sure=sure, video_akisi=video, stderr=stderr)
        s_sure = _sure_coz(ses.get("duration"))
        if s_sure is not None and s_sure <= 0:
            return _medya_sonuc(gecerli=False, hata="ses akisi suresi gecersiz (sure <= 0)", sure=sure, video_akisi=video, ses_akisi=ses, stderr=stderr)

    toplam_butce = _demux_zaman_asimi(zaman_asimi, sure)

    def _kalan_sure() -> float:
        return max(0.0, toplam_butce - (time.monotonic() - baslangic))

    def _tek_akis_denetle(akis: dict, beklenen_tur: str, *, aralik: str = "%+#1", kare: int | None = None, konum: str = "") -> dict | None:
        kalan = _kalan_sure()
        if kalan <= 0:
            return _medya_sonuc(
                gecerli=False,
                hata=f"ffprobe zaman asimina ugradi ({toplam_butce:g} sn)",
                sure=sure,
                kare_sayisi=kare,
                video_akisi=video,
                ses_akisi=ses,
                stderr=stderr,
            )
        ok, akis_hata, akis_err = _tek_akis_okunur_mu(p, akis, beklenen_tur, kalan, aralik=aralik)
        if not ok:
            onek = f"{konum}: " if konum else ""
            return _medya_sonuc(
                gecerli=False,
                hata=f"{onek}{akis_hata}",
                sure=sure,
                kare_sayisi=kare,
                video_akisi=video,
                ses_akisi=ses,
                stderr=akis_err or stderr,
            )
        return None

    # Baslangic decode orneklemesi (ilk %+#5 icinde yoksa tek akista dogrula)
    if not _akis_ornek_var_mi(veri, video, "video"):
        hata_sonuc = _tek_akis_denetle(video, "video")
        if hata_sonuc is not None:
            return hata_sonuc
    if ses_gerekli and not _akis_ornek_var_mi(veri, ses, "audio"):
        hata_sonuc = _tek_akis_denetle(ses, "audio")
        if hata_sonuc is not None:
            return hata_sonuc

    # 2. Tam dosya paket duzeyi demux (decode yok; kare_sayisi_gerekli ise -count_frames eklenir)
    kalan = _kalan_sure()
    if kalan <= 0:
        return _medya_sonuc(gecerli=False, hata=f"ffprobe zaman asimina ugradi ({toplam_butce:g} sn)", sure=sure, video_akisi=video, ses_akisi=ses, stderr=stderr)
    demux_alan = "index,codec_type,duration,avg_frame_rate,r_frame_rate,nb_read_packets"
    demux_cmd = [_ffprobe_yolu(), "-v", "error"]
    if kare_sayisi_gerekli:
        demux_cmd.append("-count_frames")
        demux_alan += ",nb_read_frames"
    demux_cmd += [
        "-count_packets",
        "-show_entries",
        f"format=duration:stream={demux_alan}:stream_disposition=attached_pic",
        "-of",
        "json",
        str(p),
    ]
    demux_veri, demux_hata, demux_err = _ffprobe_calistir(demux_cmd, kalan)
    if demux_hata:
        return _medya_sonuc(gecerli=False, hata=demux_hata, sure=sure, video_akisi=video, ses_akisi=ses, stderr=demux_err)
    if not isinstance(demux_veri.get("streams"), list):
        return _medya_sonuc(gecerli=False, hata="ffprobe demux ciktisi gecersiz", sure=sure, video_akisi=video, ses_akisi=ses, stderr=demux_err)

    demux_akislar = [s for s in demux_veri["streams"] if isinstance(s, dict)]
    v_demux = _akis_eslestir(demux_akislar, video, "video")
    if not v_demux:
        return _medya_sonuc(gecerli=False, hata="demux sirasinda video akisi bulunamadi", sure=sure, video_akisi=video, ses_akisi=ses, stderr=demux_err)
    v_paket = _pozitif_tam_sayi(v_demux.get("nb_read_packets"))
    if v_paket is None:
        return _medya_sonuc(gecerli=False, hata="video paketi okunamadi (nb_read_packets yok/0)", sure=sure, video_akisi=video, ses_akisi=ses, stderr=demux_err)

    fps = _fps_coz(v_demux) or _fps_coz(video)
    asgari_paket = _asgari_video_paketi(sure, fps)
    if asgari_paket is not None and v_paket < asgari_paket:
        return _medya_sonuc(
            gecerli=False,
            hata=f"video paket sayisi beyan edilen sureyle uyumsuz ({v_paket} < beklenen en az {asgari_paket})",
            sure=sure,
            video_akisi=video,
            ses_akisi=ses,
            stderr=demux_err,
        )

    kare_sayisi: int | None = None
    if kare_sayisi_gerekli:
        kare_sayisi = _pozitif_tam_sayi(v_demux.get("nb_read_frames"))
        if kare_sayisi is None:
            return _medya_sonuc(
                gecerli=False,
                hata="gercek video karesi okunamadi (nb_read_frames yok/0)",
                sure=sure,
                video_akisi=video,
                ses_akisi=ses,
                stderr=demux_err,
            )

    if ses_gerekli:
        a_demux = _akis_eslestir(demux_akislar, ses, "audio")
        if not a_demux or _pozitif_tam_sayi(a_demux.get("nb_read_packets")) is None:
            return _medya_sonuc(
                gecerli=False,
                hata="ses paketi okunamadi (nb_read_packets yok/0)",
                sure=sure,
                kare_sayisi=kare_sayisi,
                video_akisi=video,
                ses_akisi=ses,
                stderr=demux_err,
            )

    # 3a. Son ~1 sn paket zaman damgasi butunlugu (son paket pts + sure >= sure - max(0.25, 2/fps))
    son_baslangic = max(0.0, sure - 1.0)
    kalan = _kalan_sure()
    if kalan <= 0:
        return _medya_sonuc(gecerli=False, hata=f"ffprobe zaman asimina ugradi ({toplam_butce:g} sn)", sure=sure, kare_sayisi=kare_sayisi, video_akisi=video, ses_akisi=ses, stderr=demux_err)
    son_pkt_cmd = [
        _ffprobe_yolu(),
        "-v",
        "error",
        "-read_intervals",
        f"{son_baslangic:.3f}%",
        "-show_entries",
        "packet=stream_index,codec_type,pts_time,dts_time,duration_time,size",
        "-of",
        "json",
        str(p),
    ]
    son_pkt_veri, son_pkt_hata, son_pkt_err = _ffprobe_calistir(son_pkt_cmd, kalan)
    if son_pkt_hata:
        return _medya_sonuc(gecerli=False, hata=son_pkt_hata, sure=sure, kare_sayisi=kare_sayisi, video_akisi=video, ses_akisi=ses, stderr=son_pkt_err)
    son_paketler = son_pkt_veri.get("packets") if isinstance(son_pkt_veri.get("packets"), list) else []
    tol_sn = _son_paket_toleransi_sn(fps)
    hedef_bitis = max(0.0, sure - tol_sn)

    v_son = _akis_son_bitis_sn(son_paketler, video, "video")
    if v_son is None or v_son <= 0 or v_son < hedef_bitis:
        detay_v = f"{v_son:.2f} sn" if v_son is not None else "yok"
        return _medya_sonuc(
            gecerli=False,
            hata=f"video son paket zamani beyan edilen sureye ulasmiyor ({detay_v} < {hedef_bitis:.2f} sn)",
            sure=sure,
            kare_sayisi=kare_sayisi,
            video_akisi=video,
            ses_akisi=ses,
            stderr=son_pkt_err,
        )
    if ses_gerekli:
        a_son = _akis_son_bitis_sn(son_paketler, ses, "audio")
        if a_son is None or a_son <= 0 or a_son < hedef_bitis:
            detay_a = f"{a_son:.2f} sn" if a_son is not None else "yok"
            return _medya_sonuc(
                gecerli=False,
                hata=f"ses son paket zamani beyan edilen sureye ulasmiyor ({detay_a} < {hedef_bitis:.2f} sn)",
                sure=sure,
                kare_sayisi=kare_sayisi,
                video_akisi=video,
                ses_akisi=ses,
                stderr=son_pkt_err,
            )

    # 3b. Son ~1 sn sinirli gercek decode orneklemesi (video ve ses_gerekli ise ses)
    son_aralik = f"{son_baslangic:.3f}%+#{_SON_ORNEK_KARE_SAYISI}"
    hata_sonuc = _tek_akis_denetle(video, "video", aralik=son_aralik, kare=kare_sayisi, konum="son bolum")
    if hata_sonuc is not None:
        return hata_sonuc
    if ses_gerekli:
        hata_sonuc = _tek_akis_denetle(ses, "audio", aralik=son_aralik, kare=kare_sayisi, konum="son bolum")
        if hata_sonuc is not None:
            return hata_sonuc

    return _medya_sonuc(gecerli=True, sure=sure, kare_sayisi=kare_sayisi, video_akisi=video, ses_akisi=ses, stderr="")


def master_dogrula(
    dosya: Path | str,
    *,
    film: Path | str | None = None,
    beklenen_codec: str | None = None,
    zaman_asimi: float = MASTER_DOGRULAMA_ZAMAN_ASIMI_SN,
) -> str | None:
    """Teslim master dosyasini ortak video_medya_dogrula + codec profiliyle dogrular.
    Gecerliyse None, degilse acik Turkce hata metni doner."""
    sonuc = video_medya_dogrula(
        dosya,
        ses_gerekli=True,
        kare_sayisi_gerekli=False,
        zaman_asimi=zaman_asimi,
    )
    if not sonuc["gecerli"]:
        return sonuc["hata"] or "gecersiz master medya dosyasi"
    return _codec_profil_sorunu(
        Path(dosya),
        sonuc["video_akisi"],
        film=film,
        beklenen_codec=beklenen_codec,
    )


def _master_sorunu(dosya, *, film=None, beklenen_codec=None):
    return master_dogrula(dosya, film=film, beklenen_codec=beklenen_codec)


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
                               "; ".join(sorunlar) if sorunlar else f"{len(teslim_video)} gecerli sesli master."))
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

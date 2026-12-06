#!/usr/bin/env python3
"""sinema-studyo pilot: karar kuyrugu durum makinesi.

  sinema.py pilot durum <film> [--json]
  sinema.py pilot olay  <film> <ad> [--veri '<json>'] [--json]
  sinema.py pilot yurut <film> [--json]

Omurga adimlari (_adim_durumu) ve saf karar fonksiyonu (_kuyruk) uzerinde yurur.
Kaydi film kokundeki pilot.json dosyasindadir; oto.json'a dokunulmaz.
"""
import argparse
import contextvars
import copy
import json
import os
import re
import shutil
import sys
import uuid
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _adim_durumu  # noqa: E402
import _h3_tahmin  # noqa: E402
import _kapi  # noqa: E402
import _kuyruk  # noqa: E402
import _ortak  # noqa: E402
import _pilot_kayit  # noqa: E402
import _pilot_uretici  # noqa: E402
import _surec_agaci  # noqa: E402
import oto  # noqa: E402

_AKTIF_YURUTUM: contextvars.ContextVar[tuple[int, str] | None] = contextvars.ContextVar(
    "_AKTIF_YURUTUM", default=None
)

H3_LISANS_HATA = "H3 çekimi bekliyor: H3 lisansı kabul edilmedi (h3_lisans_kabul onaylanmadı)"
H3_BEKLIYOR_ONEK = "H3 çekimi bekliyor:"
MUZIK_BEKLIYOR_ONEK = oto.MUZIK_BEKLIYOR_ONEK
BELLEK_ENGELI = "Bellek yetmiyor"
KABUL_GEREKLI_KODU = _pilot_uretici._pilot_kare.KABUL_GEREKLI_KODU


# ---------------------------------------------------------------- yardimcilar

def _gecilmis(kayit):
    """Pilot gecmisindeki karar adimlari (R6: onay_bekliyor adimlar gecilebilir sayilir)."""
    return frozenset(g["adim"] for g in kayit.get("gecmis") or [] if isinstance(g, dict) and g.get("adim"))


def _gecilmis_film(film, kayit):
    """_gecilmis + (yalniz H3 lisansi eksikse) bolge_lisans: lisans ilk H3 cekiminden once istenir (Faz 1.5a).
    Lisans otomatik kabul edilmez; cekim adiminda pilot bekler."""
    sl = _ortak.json_oku(Path(film) / "03_previz" / "shotlist.json", {"shots": []}) or {}
    ek = {"bolge_lisans"} if _ortak.h3_yalniz_lisans_eksik(sl) else set()
    return _gecilmis(kayit) | ek


def _ekran_no_ekle(omurga, tan):
    """Her adima tamsayi 'ekran' (no; karar adimlarinda bir onceki adimin no'su) ekler."""
    girdiler = {a["id"]: a.get("girdiler", []) for a in tan["adimlar"]}
    adimlar, son_no = [], 1
    for a in omurga.get("adimlar") or []:
        no = a.get("no")
        if no is not None:
            son_no = int(no)
        adimlar.append({**a, "ekran": son_no, "girdiler": girdiler.get(a["id"], [])})
    return {**omurga, "adimlar": adimlar}


def _adim_durumu_bul(omurga, adim):
    return next((a.get("durum") for a in omurga.get("adimlar") or [] if a.get("id") == adim), None)


def _uyari_ekle_tek(kayit, adim, metin):
    if not metin or any(u.get("metin") == metin for u in kayit.get("uyarilar") or []):
        return kayit
    return _pilot_kayit.uyari_ekle(kayit, adim, metin)


def _tanimsiz_uyarilari(kayit, omurga):
    for a in omurga.get("adimlar") or []:
        if a.get("durum") == "tanimsiz":
            kayit = _uyari_ekle_tek(kayit, a["id"], f"{a['ad']}: kaynağı tanımsız, tamam sayılmaz.")
    return kayit


def _beklenen_yurutum(kayit=None):
    """Aktif yurutucu kimligi: (yurutucu_pid, yurutum_id) veya None."""
    aktif = _AKTIF_YURUTUM.get()
    if aktif is not None:
        return aktif
    if isinstance(kayit, dict) and (kayit.get("yurutucu_pid") is not None or kayit.get("yurutum_id") is not None):
        return (kayit.get("yurutucu_pid"), kayit.get("yurutum_id"))
    return None


def _yurutum_gecerli_mi(guncel, beklenen=None):
    """Diskteki kaydin hala bu yurutucuye ait olup olmadigini denetler.
    `yurutucu_pid` veya `yurutum_id` degismisse (baska surec devraldiysa ya da `durdur` temizlediyse) False."""
    hedef = _AKTIF_YURUTUM.get() if beklenen is None else beklenen
    disk_pid = guncel.get("yurutucu_pid")
    disk_id = guncel.get("yurutum_id")
    if hedef is None:
        return disk_pid is None and disk_id is None
    bek_pid, bek_id = hedef
    if bek_pid is not None and disk_pid != bek_pid:
        return False
    if bek_id is not None and disk_id != bek_id:
        return False
    if bek_id is None and disk_id is not None:
        return False
    return True


def _yurutucu_yaz(film, kayit, *, beklenen=None):
    """Yurutucu tarafindan guvenli yazma: sahiplik kaybedildiyse eski surec yeni kaydi ASLA ezmez.
    Donus: (yazildi_mi: bool, etkin_kayit: dict)."""
    guncel = _pilot_kayit.oku(film)
    hedef = _beklenen_yurutum(kayit) if beklenen is None else beklenen
    if not _yurutum_gecerli_mi(guncel, hedef):
        return False, guncel
    yeni = dict(kayit)
    if hedef is not None:
        bek_pid, bek_id = hedef
        if bek_pid is not None:
            yeni["yurutucu_pid"] = bek_pid
        if bek_id is not None:
            yeni["yurutum_id"] = bek_id
    return True, _pilot_kayit.yaz(film, yeni)


def _uyarilari_birlestir(taban, ek_kayit):
    """Diskteki guncel uyarilari temel alip yurutucudeki yeni uyarilari tekrarsiz ekler."""
    sonuc = taban
    for u in (ek_kayit or {}).get("uyarilar") or []:
        if isinstance(u, dict) and u.get("metin"):
            sonuc = _uyari_ekle_tek(sonuc, u.get("adim"), u["metin"])
    return sonuc


def _hata_yaz(film, kayit, adim, neden, hata_ayrinti=None):
    ayrinti = oto.stderr_ozetle(hata_ayrinti) if hata_ayrinti else None
    temiz_neden = oto._gizli_maskele(neden) if neden else neden
    return _pilot_kayit.yaz(film, {**kayit, "durum": "hata", "adim": adim, "karar": None,
                                   "is": None, "son_hata": temiz_neden, "hata_ayrinti": ayrinti})


def _hata_veya_niyet_yaz(film, kayit, adim, neden, hata_ayrinti=None, *, beklenen=None, durdur_koru=False):
    """Yurutucu hata yolunda once sahiplik ve duraklat/durdur niyetini korur.
    1. Diskteki yurutucu_pid/yurutum_id degismisse eski surec kaydi ASLA ezmez.
    2. Diskteki durum duraklatildi (veya calisan adim sonrasinda bosta/durdur) ise durum ezilmez;
       bekleyen_geri_sar korunur, hata tani/uyari olarak saklanir.
    3. Aksi halde normal hata kaydi yazilir (diskteki bekleyen_geri_sar yine korunur)."""
    guncel = _pilot_kayit.oku(film)
    hedef = _beklenen_yurutum(kayit) if beklenen is None else beklenen
    if not _yurutum_gecerli_mi(guncel, hedef):
        return guncel
    ayrinti = oto.stderr_ozetle(hata_ayrinti) if hata_ayrinti else None
    temiz_neden = oto._gizli_maskele(neden) if neden else neden
    taban = _uyarilari_birlestir(
        {
            **kayit,
            "uyarilar": list(guncel.get("uyarilar") or []),
            "is": None,
            "karar": None,
            "bekleyen_geri_sar": guncel.get("bekleyen_geri_sar"),
        },
        kayit,
    )
    korunan = ("duraklatildi", "bosta") if durdur_koru else ("duraklatildi",)
    if guncel.get("durum") in korunan:
        taban["durum"] = guncel["durum"]
        taban["adim"] = guncel.get("adim") if guncel["durum"] == "bosta" else adim
        taban["son_hata"] = None
        taban["hata_ayrinti"] = ayrinti
        if temiz_neden:
            etiket = "Durduruldu" if guncel["durum"] == "bosta" else "Duraklatıldı"
            taban = _uyari_ekle_tek(taban, adim, f"{etiket}; çalışan adım hata ile bitti: {temiz_neden}")
        _, yazilan = _yurutucu_yaz(film, taban, beklenen=hedef)
        return yazilan
    yeni = {
        **taban,
        "durum": "hata",
        "adim": adim,
        "son_hata": temiz_neden,
        "hata_ayrinti": ayrinti,
    }
    _, yazilan = _yurutucu_yaz(film, yeni, beklenen=hedef)
    return yazilan


def _bellek_engeli(film):
    """Paket1 G5: H3 cekimine gecmeden bos RAM denetimi (cekim_kuyrugu BELLEK kapisiyla ayni olcum ve esik).
    Yalniz cekilecek H3 plani kaldiysa (oto ile ortak kural `oto.cekilecek_h3`, cekim katmani take-log'u): cekim
    bittiyse kurgu/miks gibi adimlar dusuk RAM'de beklemez.
    Pilot `--bellek-devri` kullanmaz: oto yalniz yuklu modelleri bosaltir; 2026-12-04 olayinda bosaltilan modelden
    kalan 11.7 GB MLX onbellegi geri donmedi. Bu yuzden MLX bellegi bos sayilmaz, yalniz olculen bos RAM esas alinir."""
    if not oto.cekilecek_h3(film, _pilot_uretici.CEKIM_KATMANI):
        return None
    esik = _kapi.h3_bos_ram_esigi()
    bos = _kapi.bos_ram_gb()
    if not _kapi.bos_ram_sorunu(bos, esik):
        return None
    if bos is None:   # olcum yoksa guvenli taraf: bekle (hata degil)
        return (f"{BELLEK_ENGELI}: {_kapi.BOS_RAM_OLCULEMEDI}. "
                "RAM / Modelleri Boşalt ile denetleyip yeniden deneyin.")
    return (f"{BELLEK_ENGELI}: boş {bos:.1f} GB (en az {esik:g} GB); MLX-Serve {_kapi.mlx_rss_gb():.1f} GB. "
            "RAM / Modelleri Boşalt ile boşaltıp yeniden deneyin.")


def _bellek_bekle(film, kayit, adim, neden):
    """Bellek yetmezligi hata degil: pilot 'bekliyor' durumuna gecer, neden gosterilir; is baslamaz, donguye girmez."""
    return _pilot_kayit.yaz(film, {**kayit, "durum": "bekliyor", "adim": adim, "karar": None, "is": None,
                                   "son_hata": None, "hata_ayrinti": None, "bekleme_nedeni": neden})


def _bellek_bekle_guvenli(film, kayit, adim, neden, *, beklenen=None, durdur_koru=False):
    """Yurutucu icinden bekleme yazimi: sahiplik kaybedildiyse veya duraklat/durdur geldiyse onu korur."""
    guncel = _pilot_kayit.oku(film)
    hedef = _beklenen_yurutum(kayit) if beklenen is None else beklenen
    if not _yurutum_gecerli_mi(guncel, hedef):
        return guncel
    taban = _uyarilari_birlestir(
        {
            **kayit,
            "uyarilar": list(guncel.get("uyarilar") or []),
            "is": None,
            "karar": None,
            "son_hata": None,
            "hata_ayrinti": None,
            "bekleyen_geri_sar": guncel.get("bekleyen_geri_sar"),
        },
        kayit,
    )
    korunan = ("duraklatildi", "bosta") if durdur_koru else ("duraklatildi",)
    if guncel.get("durum") in korunan:
        taban["durum"] = guncel["durum"]
        taban["adim"] = guncel.get("adim") if guncel["durum"] == "bosta" else adim
        _, yazilan = _yurutucu_yaz(film, taban, beklenen=hedef)
        return yazilan
    yeni = {**taban, "durum": "bekliyor", "adim": adim, "bekleme_nedeni": neden}
    _, yazilan = _yurutucu_yaz(film, yeni, beklenen=hedef)
    return yazilan


def _cekim_h3_ozeti(film, plan, katman, etkin_guvenli):
    """Durak 2 planindaki H3 kalemi icin tek kaynak tahmin ozeti (planda H3 yoksa None)."""
    h3_args = next((a for ad, k, a in (plan or ()) if ad == "h3_cekim" and k == "cekim"), None)
    if not h3_args:
        return None
    if "--sadece" in h3_args and h3_args.index("--sadece") + 1 < len(h3_args):
        sadece_ids = [x.strip() for x in str(h3_args[h3_args.index("--sadece") + 1]).split(",") if x.strip()]
    else:
        sadece_ids = list(oto.cekilecek_h3(film, katman))
        sl = _ortak.json_oku(Path(film) / "03_previz" / "shotlist.json", {"shots": []}) or {}
        raw = list(sl.get("shots") or []) if isinstance(sl, dict) else []
        for pid in _h3_tahmin.eksik_pickup_idleri(film, raw, oto._take_log_satirlari(film), katman):
            if pid not in sadece_ids:
                sadece_ids.append(pid)
    seed_arg = (
        str(h3_args[h3_args.index("--seed") + 1])
        if ("--seed" in h3_args and h3_args.index("--seed") + 1 < len(h3_args))
        else None
    )
    oncelik_arg = (
        str(h3_args[h3_args.index("--oncelik") + 1])
        if ("--oncelik" in h3_args and h3_args.index("--oncelik") + 1 < len(h3_args))
        else None
    )
    return _h3_tahmin.h3_plani_tahmin(
        film,
        katman,
        guvenli_mod=etkin_guvenli,
        sadece=sadece_ids,
        oncelik=oncelik_arg,
        seed=seed_arg,
        secilenler="--secilenler" in h3_args,
        zorla="--zorla" in h3_args,
        pickup_dahil=True,
        hata_firlat=True,
    )


def _cekim_yeniden_deneme_uyarisi(film, *, katman=None, guvenli_mod=None):
    """Taban tahmin butceye sigsa da yeniden deneme payi butceyi asiyorsa gorunur uyari metni doner."""
    katman = katman or _pilot_uretici.CEKIM_KATMANI
    adim_val = oto._adim_varsayilan(katman, None)
    etkin_guvenli = oto._etkin_guvenli_mod(film, False) if guvenli_mod is None else bool(guvenli_mod)
    butce = _pilot_uretici.gpu_butcesi_dk(film)
    if butce is None:
        return None
    try:
        plan, tahmin = oto._durak2_plan(film, katman, adim_val, guvenli_mod=etkin_guvenli)
        h3_ozet = _cekim_h3_ozeti(film, plan, katman, etkin_guvenli)
    except _h3_tahmin.H3TahminHatasi:
        return None
    if not h3_ozet or h3_ozet["ust_dk"] <= h3_ozet["toplam_dk"]:
        return None
    ust_toplam = round(tahmin + (h3_ozet["ust_dk"] - h3_ozet["toplam_dk"]), 1)
    if tahmin <= butce < ust_toplam:
        return (
            f"GPU bütçesi uyarısı: taban tahmin ~{tahmin:g} dk ({butce:g} dk bütçeye sığıyor), "
            f"ancak yeniden deneme payıyla ~{ust_toplam:g} dk bütçeyi aşabilir "
            f"({h3_ozet['toplam_parca_sayisi']} parça)."
        )
    return None


def _cekim_butce_engeli(film, *, katman=None, guvenli_mod=None):
    """Durak 2 (cekim) oncesi butce ve H3 plan gecerliligi denetimi (RAM/bolge haric)."""
    katman = katman or _pilot_uretici.CEKIM_KATMANI
    adim_val = oto._adim_varsayilan(katman, None)
    etkin_guvenli = oto._etkin_guvenli_mod(film, False) if guvenli_mod is None else bool(guvenli_mod)
    butce = _pilot_uretici.gpu_butcesi_dk(film)
    if butce is None:
        return "Brief'teki GPU bütçesi yetmiyor: brief.md'de GPU bütçesi (saat) okunamadı."
    try:
        plan, tahmin = oto._durak2_plan(film, katman, adim_val, guvenli_mod=etkin_guvenli)
        h3_ozet = _cekim_h3_ozeti(film, plan, katman, etkin_guvenli)
    except _h3_tahmin.H3TahminHatasi as exc:
        return f"H3 çekim planı geçersiz: {exc}"
    if tahmin > butce:
        pay_ek = ""
        if h3_ozet and h3_ozet["ust_dk"] > h3_ozet["toplam_dk"]:
            ust_toplam = round(tahmin + (h3_ozet["ust_dk"] - h3_ozet["toplam_dk"]), 1)
            pay_ek = f", yeniden deneme payıyla ~{ust_toplam:g} dk"
        return f"Brief'teki GPU bütçesi yetmiyor ({butce / 60:g} saat, tahmin ~{tahmin:g} dk{pay_ek})."
    return None


def _cekim_engeli(film, *, katman=None, guvenli_mod=None):
    """Durak 2 (cekim) oncesi zorunlu koruma: brief GPU butcesi, gecersiz H3 plani ve bos RAM (en son).
    H3 lisansi adim basinda denetlenmez (Faz 1.5a inceleme I1): H3 disi kalemler (kod, Blender) once cekilir, oto H3
    cekim kaleminin hemen onunde durur. Lisans yokken H3 bu turda calismayacagi icin H3 RAM esigi de beklenmez."""
    katman = katman or _pilot_uretici.CEKIM_KATMANI
    lisans_yok = bool(oto.durum_hesapla(film).get("h3_lisans_gerekli"))
    butce_engel = _cekim_butce_engeli(film, katman=katman, guvenli_mod=guvenli_mod)
    if butce_engel:
        return butce_engel
    if not lisans_yok and oto.cekilecek_h3(film, katman):
        sl = _ortak.json_oku(Path(film) / "03_previz" / "shotlist.json", {"shots": []}) or {}
        bolge_engel = oto._h3_bolge_sorunu(sl)
        if bolge_engel:
            return f"{H3_BEKLIYOR_ONEK} {bolge_engel}"
    return None if lisans_yok else _bellek_engeli(film)


_VARSAYILAN_CEKIM_ENGELI = _cekim_engeli


def _etkin_omurga(omurga, kayit, sira):
    """P1: gercek hesapla'da gecti/onayli secim adimi siradaki olmaz; sor/yonetmen icin siradakiyi o adima ceker."""
    siradaki = omurga.get("siradaki")
    sinir = sira.index(siradaki) if siradaki in sira else len(sira)
    sor = set(kayit.get("sor") or [])
    gecmis = _gecilmis(kayit)
    yonetmen = omurga.get("kip") != "otomatik"
    durumlar = {a["id"]: a.get("durum") for a in omurga.get("adimlar") or []}

    for aid in sira[:sinir]:
        d = durumlar.get(aid)
        if d not in _adim_durumu.URETILMIS or d == "kaldi":
            continue
        if aid in sor:
            if aid in _kuyruk.SECIM_ADIMLARI or d == "onay_bekliyor":
                return {**omurga, "siradaki": aid}
            # geri_sar ile sor'a giren sinopsis vb. diskte onayli ise yeniden karar beklet
            adimlar = [{**a, "durum": "onay_bekliyor"} if a["id"] == aid else a for a in omurga["adimlar"]]
            return {**omurga, "adimlar": adimlar, "siradaki": aid}
        if yonetmen and aid in _kuyruk.SECIM_ADIMLARI and aid not in gecmis:
            return {**omurga, "siradaki": aid}
    return omurga


def _sinopsis_sifirla(film):
    """Sinopsis yeniden uretilmek uzere sinopsis.md ve hikaye.json sinopsis kaydini sifirlar.

    Eski metin silinmeden once `sinopsis.md.bak`a kopyalanir (`hikaye._sinopsis_yaz` ile ayni yedek).
    """
    sin_p = Path(film) / "02_senaryo" / "sinopsis.md"
    if sin_p.exists():
        shutil.copy2(sin_p, sin_p.with_name(sin_p.name + ".bak"))
        sin_p.unlink()
    js_p = Path(film) / "02_senaryo" / "hikaye.json"
    if js_p.exists():
        def _temizle(veri):
            if not isinstance(veri, dict):
                return {}
            yeni = dict(veri)
            yeni.pop("sinopsis", None)
            return yeni

        _ortak.json_guncelle(js_p, _temizle, varsayilan={})


_OTO_ADIM_BAYRAKLARI = {
    "sureklilik": ("sureklilik_tamam",),
    "referanslar": ("referanslar_tamam", "referans_bekliyor", "referans_onay"),
    "baglanti": ("baglanti_tamam",),
    "niyet": ("niyet_tamam",),
    "keyframes": ("keyframes_tamam",),
    "cekim": ("h3_bekleme_nedeni", "blender_cekim_bekliyor", "blender_cekim_onay",
              "blender_sahne_bekliyor", "blender_sahne_yapildi"),
    "muzik": ("muzik_tamam", "muzik_bekleme_nedeni"),
    "sfx": ("sfx_tamam",),
}


def _oto_geri_sar_temizle(film, hedef, sira):
    """oto.json mevcutsa hedef adimdan sonraki asagi-akis bayrak/hata/tamam kayitlarini sifirlar."""
    if hedef not in sira or not (Path(film) / "oto.json").is_file():
        return
    sonrasi = set(sira[sira.index(hedef):])
    veri = oto._oto_oku(film)
    if not isinstance(veri, dict):
        return
    for adim_id in sonrasi:
        for anahtar in _OTO_ADIM_BAYRAKLARI.get(adim_id, ()):
            veri.pop(anahtar, None)
    pz = veri.get("prompt_zengin")
    if isinstance(pz, dict):
        pz_adim = pz.get("adim")
        if pz_adim in sonrasi or (pz_adim == "h3_cekim" and "cekim" in sonrasi):
            veri.pop("prompt_zengin", None)
    veri["son_hata"] = None
    veri["hata_ayrinti"] = None
    veri["durdur_istendi"] = False
    if veri.get("durum") in ("hata", "duraklatildi", "tamam"):
        veri["durum"] = "hazir"
    oto._oto_yaz(film, veri)


def _geri_sar_uygula(film, kayit, hedef, sira):
    """Hem aninda geri_sar hem bekleyen_geri_sar icin ortak sifirlama: pilot.json + oto.json."""
    if hedef == "sinopsis":
        _sinopsis_sifirla(film)
    _oto_geri_sar_temizle(film, hedef, sira)
    yeni = _pilot_kayit.olay(kayit, "geri_sar", {"adim": hedef}, sira)
    yeni["adim"] = hedef
    yeni["bekleyen_geri_sar"] = None
    yeni["karar"] = None
    yeni["is"] = None
    yeni["son_hata"] = None
    yeni["hata_ayrinti"] = None
    yeni["bekleme_nedeni"] = None
    return _pilot_kayit.yaz(film, yeni)


def _bekleyen_geri_sar_uygula(film, kayit, sira):
    guncel = _pilot_kayit.oku(film)
    if not _yurutum_gecerli_mi(guncel, _beklenen_yurutum(kayit)):
        return guncel
    return _geri_sar_uygula(film, kayit, kayit.get("bekleyen_geri_sar"), sira)


def _asagi_akis_adimi_mi(adim, siradaki, sira):
    return adim in sira and siradaki in sira and sira.index(adim) > sira.index(siradaki)


# ---------------------------------------------------------------- kamu API

def durum(film):
    """Pilot kaydi, ekran numarali omurga, ekranlar sozlugu ve (bekliyorsa) karar_verisi."""
    film = Path(film)
    kayit = _pilot_kayit.oku(film)
    tan = _adim_durumu.tanim()
    omurga = _ekran_no_ekle(_adim_durumu.hesapla(film, gecilmis=_gecilmis_film(film, kayit)), tan)
    kv = None
    if kayit.get("durum") == "karar_bekliyor" and kayit.get("karar"):
        try:
            kv = _pilot_uretici.karar_verisi(film, kayit["karar"])
        except KeyError:
            kv = None
    return {"pilot": kayit, "omurga": omurga, "ekranlar": tan["ekranlar"], "karar_verisi": kv,
            "onizleme": oto.onizleme_kaynagi(film), "guvenli_mod": oto.cekim_guvenli_mod(film)}


def _karar_ver(film, kayit, veri, runner):
    karar = veri.get("karar") or kayit.get("karar")
    if not karar:
        raise ValueError("karar belirtilmedi")
    ad, soz = _pilot_uretici.karar_uygula(film, karar, veri, runner)
    yeni = copy.deepcopy(kayit)
    if karar == "master_teslim":
        codec, boyut = veri.get("codec"), veri.get("boyut")
        rc = _pilot_uretici.teslim(film, codec, boyut, runner)
        if rc != 0:
            _hata_yaz(film, kayit, "k3", f"Master teslim başarısız (çıkış {rc})")
            raise RuntimeError(f"Master teslim başarısız (çıkış {rc})")
        yeni["teslim"] = {"codec": codec, "boyut": boyut}
    adim = "k3" if karar == "master_teslim" else (veri.get("adim") or karar)
    yeni = _pilot_kayit.karar_ekle(yeni, adim, ad, soz, "yonetmen")
    yeni["sor"] = [s for s in yeni.get("sor") or [] if s not in (adim, karar)]
    yeni["durum"] = "calisiyor"
    yeni["adim"] = adim
    yeni["karar"] = None
    yeni["son_hata"] = None
    yeni["hata_ayrinti"] = None
    return _pilot_kayit.yaz(film, yeni)


def _kip_sec(film, kayit, veri):
    kip = (veri or {}).get("kip")
    if kip not in _adim_durumu.KARAR_KIPLERI:
        raise ValueError(f"geçersiz kip: {kip} (otomatik veya yonetmen olmalı)")
    _ortak.json_guncelle(
        Path(film) / "onaylar.json",
        lambda v: {**(v if isinstance(v, dict) else {}), "kip": kip},
        varsayilan={},
    )
    return kayit


def _onizleme_sec(film, kayit, veri):
    """Yonetmenin keyframe onizleme secimi (flux | 3b | ikisi): onaylar.json `onizleme`, kip ile ayni yer."""
    secim = (veri or {}).get("onizleme")
    if secim not in oto.ONIZLEME_KAYNAKLARI:
        raise ValueError(f"geçersiz önizleme: {secim} ({' | '.join(oto.ONIZLEME_KAYNAKLARI)} olmalı)")
    _ortak.json_guncelle(
        Path(film) / "onaylar.json",
        lambda v: {**(v if isinstance(v, dict) else {}), "onizleme": secim},
        varsayilan={},
    )
    return kayit


def _guvenli_mod_sec(film, kayit, veri):
    """Yonetmenin H3 cekim guvenli mod secimi (bool): onaylar.json `guvenli_mod`, kip/onizleme ile ayni yer."""
    secim = (veri or {}).get("guvenli_mod")
    if not isinstance(secim, bool):
        raise ValueError("geçersiz guvenli_mod: true veya false (bool) olmalı")
    _ortak.json_guncelle(
        Path(film) / "onaylar.json",
        lambda v: {**(v if isinstance(v, dict) else {}), "guvenli_mod": secim},
        varsayilan={},
    )
    return kayit


def _geri_sar_olayi(film, kayit, veri, sira):
    hedef = (veri or {}).get("adim")
    if hedef not in sira:
        raise ValueError(f"bilinmeyen adim: {hedef}")
    omurga = _adim_durumu.hesapla(film, gecilmis=_gecilmis_film(film, kayit))
    siradaki = omurga.get("siradaki")
    karar_adimi_ayni = kayit.get("durum") == "karar_bekliyor" and kayit.get("adim") == hedef
    if not karar_adimi_ayni and siradaki in sira and sira.index(hedef) > sira.index(siradaki):
        raise ValueError(f"gelecekteki adıma geri sarılamaz: {hedef}")
    if (kayit.get("is") or {}).get("gpu"):
        return _pilot_kayit.yaz(film, {**copy.deepcopy(kayit), "bekleyen_geri_sar": hedef})
    return _geri_sar_uygula(film, kayit, hedef, sira)


def olay_isle(film, ad, veri=None, calistir=None):
    """Olayi uygular, pilot.json'a yazar ve kaydi doner; yurut'u kendisi baslatmaz."""
    film = Path(film)
    veri = dict(veri or {})
    runner = calistir or oto._sinema_calistir
    kayit = _pilot_kayit.oku(film)
    sira = [a["id"] for a in _adim_durumu.tanim()["adimlar"]]

    if ad == "kip_sec":
        return _kip_sec(film, kayit, veri)
    if ad == "onizleme_sec":
        return _onizleme_sec(film, kayit, veri)
    if ad == "guvenli_mod_sec":
        return _guvenli_mod_sec(film, kayit, veri)
    if ad == "karar_ver":
        return _karar_ver(film, kayit, veri, runner)
    if ad == "geri_sar":
        return _geri_sar_olayi(film, kayit, veri, sira)
    if ad == "bekle":
        return _bekle_olayi(film, kayit, veri)
    yeni = _pilot_kayit.olay(kayit, ad, veri, sira)
    if ad in ("basla", "devam"):
        yeni["son_hata"] = None
        yeni["hata_ayrinti"] = None
        omurga = _adim_durumu.hesapla(film, gecilmis=_gecilmis_film(film, kayit))
        siradaki = omurga.get("siradaki")
        if kayit.get("durum") == "hata" or _asagi_akis_adimi_mi(kayit.get("adim"), siradaki, sira):
            yeni["adim"] = siradaki
    elif ad == "durdur":
        yeni["karar"] = None
        yeni["is"] = None
        yeni["bekleyen_geri_sar"] = None
        yeni["bekleme_nedeni"] = None
        yeni["hata_ayrinti"] = None
        yeni["yurutucu_pid"] = None
        yeni["yurutum_id"] = None
        yazilan = _pilot_kayit.yaz(film, yeni)   # once bosta: yurutucu sonraki adima gecmez
        _yurutucuyu_durdur(kayit.get("yurutucu_pid"), film)
        return yazilan
    return _pilot_kayit.yaz(film, yeni)


_YURUTUCU_RE = re.compile(r"\bpilot(?:\.py)?\s+yurut\b")


def _yurutucu_eslesmesi(film):
    """Komut satiri bu filmin `pilot yurut` sureci mi: hem `pilot yurut` hem film yolu gecmeli (eski PID baska
    filmin yurutucusune ya da ilgisiz bir surece gecmis olabilir)."""
    yollar = {str(Path(film)), str(Path(film).resolve())}

    def eslesir(komut):
        return bool(_YURUTUCU_RE.search(komut)) and any(y in komut for y in yollar)

    return eslesir


def _yurutucuyu_durdur(pid, film):
    """Faz 1.4: pilot yurutucusu ve alt surecleri (sinema.py cekim, sd-cli) SIGTERM, 10 sn sonra SIGKILL.
    Kendi sureci (yurut icinden durdur) ve komut satiri bu filmin `pilot yurut` sureci olmayan eski PID atlanir."""
    if not pid or pid == os.getpid():
        return None
    return _surec_agaci.agaci_durdur(pid, isaret=_yurutucu_eslesmesi(film))


def _bekle_olayi(film, kayit, veri):
    """Paket1 fix 5: GUI 'Yeniden dene' isi baslatamazsa (or. bellek on kontrolu 412) bekleme durumunu geri yukler.
    Yalniz arka uc geri almasi icindir; nedeni basla olayinin dondurdugu kayittan alir."""
    neden = veri.get("neden")
    if not isinstance(neden, str) or not neden.strip():
        raise ValueError("bekle olayi bos olmayan 'neden' ister")
    return _bellek_bekle(film, kayit, kayit.get("adim"), neden.strip())


def _kare_karari_bekle(film, kayit, *, beklenen=None, durdur_koru=False):
    """'Kontrol gerekli' kare sert kapidir ama hata degil: yonetmen kareyi kabul eder ya da degistirir
    (kare secimi isareti kaldirir). Pilot keyframe kararinda durur; neden uyarilara yazilmaz, karar kartinda
    (karar_verisi: neden, ozet, planlar) durur. Pilot kareyi kendisi kabul etmez."""
    guncel = _pilot_kayit.oku(film)
    hedef = _beklenen_yurutum(kayit) if beklenen is None else beklenen
    if not _yurutum_gecerli_mi(guncel, hedef):
        return guncel
    korunan = ("duraklatildi", "bosta") if durdur_koru else ("duraklatildi",)
    if guncel.get("durum") in korunan:
        _, yazilan = _yurutucu_yaz(
            film,
            {**kayit, "durum": guncel["durum"], "is": None, "karar": None,
             "bekleyen_geri_sar": guncel.get("bekleyen_geri_sar")},
            beklenen=hedef,
        )
        return yazilan
    _, yazilan = _yurutucu_yaz(
        film,
        {**kayit, "durum": "karar_bekliyor", "adim": "keyframes", "karar": "keyframes",
         "is": None, "son_hata": None, "hata_ayrinti": None,
         "bekleyen_geri_sar": guncel.get("bekleyen_geri_sar")},
        beklenen=hedef,
    )
    return yazilan


def _oto_karar_adimi(film, kayit, adim, ad_metin, runner):
    beklenen = _beklenen_yurutum(kayit)
    yazildi, kayit = _yurutucu_yaz(
        film,
        {**kayit, "durum": "calisiyor", "adim": adim, "karar": None, "son_hata": None, "hata_ayrinti": None},
        beklenen=beklenen,
    )
    if not yazildi:
        return None
    try:
        ad, soz = _pilot_uretici.oto_karar(film, adim, runner)
    except _pilot_uretici.KareKarariGerekli:
        _kare_karari_bekle(film, kayit, beklenen=beklenen, durdur_koru=True)
        return None
    except (RuntimeError, ValueError, KeyError) as e:
        _hata_veya_niyet_yaz(film, kayit, adim, str(e), hata_ayrinti=str(e), beklenen=beklenen, durdur_koru=True)
        return None
    guncel = _pilot_kayit.oku(film)
    if not _yurutum_gecerli_mi(guncel, beklenen):
        return None
    if guncel.get("durum") in ("duraklatildi", "bosta"):
        kayit = {**kayit, "durum": guncel["durum"], "bekleyen_geri_sar": guncel.get("bekleyen_geri_sar")}
    kayit = _pilot_kayit.karar_ekle(kayit, adim, ad, soz, "otomatik")
    kayit = _uyari_ekle_tek(kayit, adim, f"Pilot karar verdi: {ad}: {soz}")
    yazildi, sonuc = _yurutucu_yaz(film, kayit, beklenen=beklenen)
    return sonuc if yazildi else None


def _calistir_adimi(film, kayit, adim, ad_metin, sira, runner, stderr_kayit=None, uyari_kayit=None):
    """Tek adimi calistirir. Donus: ('devam'|'dur'|'geri_sar', guncel_kayit)."""
    beklenen = _beklenen_yurutum(kayit)
    gpu_isi = _pilot_uretici.SEGMENT.get(adim) == "durak2"
    if gpu_isi and adim != "muzik":
        engel = _cekim_engeli(film)
        if engel and (engel.startswith(BELLEK_ENGELI) or engel == H3_LISANS_HATA or engel.startswith(H3_BEKLIYOR_ONEK)):
            # Bellek, H3 lisansi ve H3 bolge/take engeli hata degil bekleme: lisansi yalniz yonetmen kabul eder (Faz 1.5a)
            return "dur", _bellek_bekle_guvenli(film, kayit, adim, engel, beklenen=beklenen)
        if engel:
            return "dur", _hata_veya_niyet_yaz(film, kayit, adim, engel, hata_ayrinti=engel, beklenen=beklenen)
        pay_uyari = _cekim_yeniden_deneme_uyarisi(film)
        if pay_uyari:
            kayit = _uyari_ekle_tek(kayit, adim, pay_uyari)
    yazildi, kayit = _yurutucu_yaz(
        film,
        {**kayit, "durum": "calisiyor", "adim": adim, "karar": None,
         "is": {"adim": adim, "gpu": True} if gpu_isi else None, "son_hata": None,
         "hata_ayrinti": None, "bekleme_nedeni": None},
        beklenen=beklenen,
    )
    if not yazildi:
        return "dur", kayit

    def _cekim_korumali_runner(komut, args):
        if gpu_isi and adim != "muzik" and komut == "cekim":
            a_list = [str(x) for x in args]
            c_katman = (
                a_list[a_list.index("--katman") + 1]
                if "--katman" in a_list and a_list.index("--katman") + 1 < len(a_list)
                else _pilot_uretici.CEKIM_KATMANI
            )
            c_guvenli = oto._etkin_guvenli_mod(film, "--guvenli-mod" in a_list)
            anlik_engel = (
                _cekim_butce_engeli(film, katman=c_katman, guvenli_mod=c_guvenli)
                if _cekim_engeli is _VARSAYILAN_CEKIM_ENGELI
                else _cekim_engeli(film)
            )
            if anlik_engel:
                return 2, "", anlik_engel
        return runner(komut, args)

    try:
        rc, uyarilar = _pilot_uretici.calistir(film, adim, _cekim_korumali_runner)
    except _pilot_uretici.LisansBekliyor as e:
        # H3 disi planlar cekildi; H3 cekimi lisans bekliyor: hata degil bekleme, lisansi yalniz yonetmen kabul eder
        for u in e.uyarilar:
            kayit = _uyari_ekle_tek(kayit, adim, str(u))
        return "dur", _bellek_bekle_guvenli(
            film, {**kayit, "is": None}, adim, H3_LISANS_HATA, beklenen=beklenen, durdur_koru=True
        )
    except _pilot_uretici.MuzikBekliyor as e:
        # MLX-Serve kapali/ulasilamaz: sert hata degil acik bekleme kapisi (DZ-10)
        for u in e.uyarilar:
            kayit = _uyari_ekle_tek(kayit, adim, str(u))
        return "dur", _bellek_bekle_guvenli(
            film, {**kayit, "is": None}, adim, e.neden, beklenen=beklenen, durdur_koru=True
        )
    except (RuntimeError, ValueError, KeyError) as e:
        ayrinti = "\n".join(stderr_kayit or ()) or str(e)
        return "dur", _hata_veya_niyet_yaz(
            film, {**kayit, "is": None}, adim, str(e), hata_ayrinti=ayrinti, beklenen=beklenen, durdur_koru=True
        )

    guncel = _pilot_kayit.oku(film)
    if not _yurutum_gecerli_mi(guncel, beklenen):
        return "dur", guncel
    kayit = _uyarilari_birlestir(
        {
            **kayit,
            "uyarilar": list(guncel.get("uyarilar") or []),
            "is": None,
            "bekleyen_geri_sar": guncel.get("bekleyen_geri_sar"),
        },
        kayit,
    )
    for u in uyarilar or []:
        kayit = _uyari_ekle_tek(kayit, adim, str(u))
        if uyari_kayit is not None:
            uyari_kayit.append(str(u))

    if rc != 0:
        neden = str(uyarilar[-1]) if uyarilar else f"{ad_metin}: çıkış {rc}"
        ayrinti = "\n".join(stderr_kayit or ()) or neden
        return "dur", _hata_veya_niyet_yaz(
            film, kayit, adim, neden, hata_ayrinti=ayrinti, beklenen=beklenen, durdur_koru=True
        )
    if guncel.get("durum") in ("duraklatildi", "bosta"):
        kayit["durum"] = guncel["durum"]
        _, sonuc = _yurutucu_yaz(film, kayit, beklenen=beklenen)
        return "dur", sonuc
    if gpu_isi:
        oto_kayit = oto._oto_oku(film) or {}
        h3_bekleme = oto_kayit.get("h3_bekleme_nedeni")
        if h3_bekleme:
            return "dur", _bellek_bekle_guvenli(
                film, kayit, adim, str(h3_bekleme), beklenen=beklenen, durdur_koru=True
            )
        muzik_bekleme = oto_kayit.get("muzik_bekleme_nedeni")
        if muzik_bekleme:
            return "dur", _bellek_bekle_guvenli(
                film, kayit, adim, str(muzik_bekleme), beklenen=beklenen, durdur_koru=True
            )
    if kayit.get("bekleyen_geri_sar"):
        return "geri_sar", _bekleyen_geri_sar_uygula(film, kayit, sira)
    yazildi, sonuc = _yurutucu_yaz(film, kayit, beklenen=beklenen)
    return ("devam" if yazildi else "dur"), sonuc


def yurut(film, calistir=None, en_fazla=200):
    """Karar, hata, duraklatma ya da bitise kadar omurga uzerinde ilerler; guncel durum() doner.
    Yurutucunun PID'i ve benzersiz yurutum_id belirteci pilot kaydina yazilir (Durdur sureci agaciyla kapatir,
    eski surec baska bir yurutumun kaydini asla ezmez); bitiste yalniz kendi belirteciyse temizlenir."""
    film = Path(film)
    pid = os.getpid()
    yurutum_id = uuid.uuid4().hex
    _pilot_kayit.yaz(film, {**_pilot_kayit.oku(film), "yurutucu_pid": pid, "yurutum_id": yurutum_id})
    belirtec = _AKTIF_YURUTUM.set((pid, yurutum_id))
    sonuc = None
    try:
        sonuc = _yurut_ic(film, calistir, en_fazla)
    finally:
        _AKTIF_YURUTUM.reset(belirtec)
        guncel = _pilot_kayit.oku(film)
        if guncel.get("yurutucu_pid") == pid and guncel.get("yurutum_id") == yurutum_id:
            temiz = _pilot_kayit.yaz(film, {**guncel, "yurutucu_pid": None, "yurutum_id": None})
            if isinstance(sonuc, dict) and isinstance(sonuc.get("pilot"), dict):
                sonuc = {**sonuc, "pilot": temiz}
    return sonuc


def _yurut_ic(film, calistir=None, en_fazla=200):
    film = Path(film)
    runner = calistir or oto._sinema_calistir
    tan = _adim_durumu.tanim()
    sira = [a["id"] for a in tan["adimlar"]]
    adlar = {a["id"]: a["ad"] for a in tan["adimlar"]}

    # Faz 1.5a: H3 lisansi pilot basinda degil, ilk H3 cekiminden once (_cekim_engeli) denetlenir.
    kayit = _pilot_kayit.oku(film)
    if not _yurutum_gecerli_mi(kayit) or kayit.get("durum") == "duraklatildi":
        return durum(film)

    for _ in range(en_fazla):
        kayit = _pilot_kayit.oku(film)
        if not _yurutum_gecerli_mi(kayit) or kayit.get("durum") == "duraklatildi":
            return durum(film)
        if kayit.get("bekleyen_geri_sar") and not (kayit.get("is") or {}).get("gpu"):
            kayit = _bekleyen_geri_sar_uygula(film, kayit, sira)

        omurga = _adim_durumu.hesapla(film, gecilmis=_gecilmis_film(film, kayit))
        etkin = _etkin_omurga(omurga, kayit, sira)
        if kayit.get("durum") == "hata" and _asagi_akis_adimi_mi(kayit.get("adim"), etkin.get("siradaki"), sira):
            kayit = {**kayit, "durum": "calisiyor", "adim": etkin.get("siradaki"),
                     "son_hata": None, "hata_ayrinti": None}
        eylem = _kuyruk.sonraki_eylem(etkin, kayit, tan)
        tur = eylem["tur"]

        if tur == "bekle":
            _yurutucu_yaz(film, kayit)
            return durum(film)
        if tur == "hata":
            kontrol = _pilot_uretici._kapi.keyframe_sorunu_kademeli(film)[0] if eylem["adim"] == "goz_denetimi" else ""
            if kontrol:
                _kare_karari_bekle(film, kayit)
                return durum(film)
            _hata_veya_niyet_yaz(film, kayit, eylem["adim"], eylem["neden"] or "Adım kaldı.")
            return durum(film)
        if tur == "bitti":
            _yurutucu_yaz(film, {**kayit, "durum": "bitti", "adim": None, "karar": None, "is": None,
                                 "son_hata": None, "hata_ayrinti": None})
            return durum(film)
        if tur == "karar_bekle":
            _yurutucu_yaz(film, {**kayit, "durum": "karar_bekliyor", "adim": eylem["adim"],
                                 "karar": eylem["karar"], "is": None, "son_hata": None, "hata_ayrinti": None})
            return durum(film)

        # P2 ve R6: siradaki None ve omurga["bitti"] False -> teslim yapildiysa bitti, yoksa adli hata
        if tur == "calistir" and eylem["adim"] is None:
            if kayit.get("teslim"):
                _yurutucu_yaz(film, {**kayit, "durum": "bitti", "adim": None, "karar": None, "is": None,
                                     "son_hata": None, "hata_ayrinti": None})
                return durum(film)
            tanimsiz = [a["id"] for a in omurga.get("adimlar") or [] if a.get("durum") == "tanimsiz"]
            neden = (f"Omurga tamamlanamadı; kaynağı tanımsız adımlar: {', '.join(tanimsiz)}"
                     if tanimsiz else "Teslim biçimi seçilmeden omurga tamamlanamadı.")
            _hata_veya_niyet_yaz(film, kayit, tanimsiz[0] if tanimsiz else None, neden)
            return durum(film)

        adim = eylem["adim"]
        ad_metin = adlar.get(adim, adim)
        onceki = (etkin.get("siradaki"), _adim_durumu_bul(etkin, adim))
        son_stderr = []
        adim_uyarilari = []

        def _izleyen_runner(komut, args):
            rc_i, out_i, err_i = runner(komut, args)
            if err_i and str(err_i).strip():
                son_stderr.append(str(err_i))
            elif rc_i != 0 and out_i and str(out_i).strip():
                son_stderr.append(str(out_i))
            return rc_i, out_i, err_i

        if tur == "oto_karar":
            kayit = _oto_karar_adimi(film, kayit, adim, ad_metin, _izleyen_runner)
            if kayit is None or kayit.get("durum") in ("duraklatildi", "bosta"):
                return durum(film)
        else:
            sonuc, kayit = _calistir_adimi(
                film, kayit, adim, ad_metin, sira, _izleyen_runner,
                stderr_kayit=son_stderr, uyari_kayit=adim_uyarilari,
            )
            if sonuc == "dur":
                return durum(film)
            if sonuc == "geri_sar":
                continue

        yeni_omurga = _adim_durumu.hesapla(film, gecilmis=_gecilmis_film(film, kayit))
        yazildi, kayit = _yurutucu_yaz(film, _tanimsiz_uyarilari(kayit, yeni_omurga))
        if not yazildi:
            return durum(film)
        yeni_etkin = _etkin_omurga(yeni_omurga, kayit, sira)
        if (yeni_etkin.get("siradaki"), _adim_durumu_bul(yeni_etkin, adim)) == onceki:
            oto_kayit = oto._oto_oku(film) or {}
            ham_neden = (
                "\n".join(son_stderr)
                or str(oto_kayit.get("hata_ayrinti") or oto_kayit.get("son_hata") or "").strip()
                or (adim_uyarilari[-1] if adim_uyarilari else "")
            )
            neden_ozet = oto.stderr_ozetle(ham_neden)
            hata_metni = f"{ad_metin}: adım üretilemedi ({neden_ozet})" if neden_ozet else f"{ad_metin}: adım üretilemedi"
            _hata_veya_niyet_yaz(film, kayit, adim, hata_metni, hata_ayrinti=neden_ozet or None)
            return durum(film)

    _hata_veya_niyet_yaz(film, _pilot_kayit.oku(film), None, f"En fazla adım sınırı ({en_fazla}) aşıldı.")
    return durum(film)


# ---------------------------------------------------------------- CLI

def _yazdir(veri, as_json):
    if as_json:
        print(json.dumps(veri, ensure_ascii=False, indent=2))
        return
    p = veri.get("pilot") if isinstance(veri, dict) and "pilot" in veri else veri
    print(f"Durum: {p.get('durum')}  Adım: {p.get('adim') or '-'}  Karar: {p.get('karar') or '-'}")
    if p.get("son_hata"):
        print(f"Hata: {p['son_hata']}", file=sys.stderr)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    alt = ap.add_subparsers(dest="komut", required=True)

    p = alt.add_parser("durum")
    p.add_argument("film")
    p.add_argument("--json", dest="as_json", action="store_true")

    p = alt.add_parser("olay")
    p.add_argument("film")
    p.add_argument("ad")
    p.add_argument("--veri", default="{}")
    p.add_argument("--json", dest="as_json", action="store_true")

    p = alt.add_parser("yurut")
    p.add_argument("film")
    p.add_argument("--json", dest="as_json", action="store_true")

    a = ap.parse_args(argv)
    film = _ortak.film_yolu(a.film)
    if not film.exists():
        _ortak.hata(f"film klasoru bulunamadi: {film}", 2)

    if a.komut == "durum":
        _yazdir(durum(film), a.as_json)
        return
    if a.komut == "olay":
        try:
            veri = json.loads(a.veri)
        except ValueError as e:
            _ortak.hata(f"gecersiz --veri JSON: {e}", 2)
        if not isinstance(veri, dict):
            _ortak.hata("--veri JSON nesnesi olmali", 2)
        try:
            sonuc = olay_isle(film, a.ad, veri)
        except _pilot_uretici._pilot_kare.KabulGerekli as e:
            _ortak.hata(str(e), KABUL_GEREKLI_KODU)
        except (ValueError, KeyError, RuntimeError) as e:
            _ortak.hata(str(e), 2)
        _yazdir(sonuc, a.as_json)
        return
    _yazdir(yurut(film), a.as_json)


if __name__ == "__main__":
    main()

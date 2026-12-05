#!/usr/bin/env python3
"""sinema-studyo onay: yonetmen onaylarini ve keyframe goz denetimini <film>/onaylar.json'a yazar.

  onay.py ver <film> --kapi keyframe --shot sc01_sh01 --bakis ok --anatomi ok --fizik ok [--not "..."]
  onay.py ver <film> --kapi storyboard --not "<yonetmenin onay sozu>"
  onay.py ver <film> --kapi tema --tema A --not "<yonetmenin onay sozu>"
  onay.py ver <film> --kapi niyet --shot sc01_sh01 --not "<yonetmenin onay sozu>"
  onay.py ver <film> --kapi picture_lock --not "<yonetmenin onay sozu>"   (KILIT 2; yalniz yonetmen, danisma)
  onay.py liste <film> [--json]
  onay.py geri-al <film> --kapi keyframe|niyet --shot sc01_sh01 | --kapi storyboard | --kapi picture_lock | --kapi tema --tema A

Onay, onaylanan seyin ozetiyle (sha256) saklanir: tahta, kare veya tema sonradan degisirse onay bayatlar.
Storyboard ve tema onayi yonetmenin kendi sozuyle (--not) verilir; ajan onun adina onay uyduramaz.
Onay akisi kilitlemez: eksik ya da bayat onay cogunlukla uyaridir (sert kapilar: _kapi_kademe.py). Ekrandan onayda not istege bagli.
Keyframe denetiminde uc madde de 'ok' olmali (ogrenilenler.md 4): kusurlu kare once bolgesel duzeltilir.
Cekim, muzik uretimi, kurgu ve arsiv bu kayitlari okur (_kapi.py).
"""
import argparse
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _gramer  # noqa: E402
import _kapi  # noqa: E402
import _kapi_kademe  # noqa: E402
import _miks_kaynak  # noqa: E402
import _niyet  # noqa: E402
import _ortak  # noqa: E402

MADDELER = ("bakis", "anatomi", "fizik")
KAPI_SECENEKLERI = ["keyframe", "niyet", "storyboard", "tema", "picture_lock", "karar_a"]


def _kaydet(film, alan, anahtar, kayit):
    """onaylar.json'a tek kayit ekler; alan 'storyboard' ise anahtar None'dir."""
    veri = _kapi.onay_oku(film)
    onaylar = dict(veri["onaylar"])
    onaylar[alan] = kayit if anahtar is None else {**onaylar.get(alan, {}), anahtar: kayit}
    _ortak.json_yaz(_kapi.onay_yolu(film), {**veri, "onaylar": onaylar})


def _kaynak_dogrula(kaynak):
    k = str(kaynak or "yonetmen").strip().lower()
    if k not in _kapi.ONAY_KAYNAKLARI:
        _ortak.hata(f"gecersiz onay kaynagi: {kaynak!r} (beklenen: {', '.join(_kapi.ONAY_KAYNAKLARI)})", 2)
    return k


def ver_keyframe(film, shot_id, bakis, anatomi, fizik, not_="", kaynak="yonetmen"):
    film = Path(film)
    kyn = _kaynak_dogrula(kaynak)
    sl = _ortak.json_oku(film / "03_previz" / "shotlist.json", {"shots": []})
    shot = next((s for s in sl.get("shots", []) if s.get("id") == shot_id), None)
    if not shot:
        return f"shotlist'te plan yok: {shot_id}"
    dosyalar = [p for p in _kapi.keyframe_dosyalari(film, shot) if p.exists()]
    if not dosyalar:
        return f"{shot_id}: keyframe dosyasi yok"
    kusur = [ad for ad, deger in zip(MADDELER, (bakis, anatomi, fizik)) if str(deger).strip().lower() != "ok"]
    if kusur:
        return f"{shot_id}: {', '.join(kusur)} 'ok' degil; kareyi 'gorsel duzelt --bolge' ile duzelt, sonra yeniden denetle"
    _kaydet(film, "keyframe", shot_id, {"ozet": _kapi.dosya_ozeti(dosyalar), "bakis": "ok", "anatomi": "ok",
                                         "fizik": "ok", "not": not_.strip(), "kaynak": kyn, "zaman": _kapi.simdi()})
    return ""


def ver_storyboard(film, not_, kaynak="yonetmen"):
    film = Path(film)
    kyn = _kaynak_dogrula(kaynak)
    if not (not_ or "").strip():
        return "storyboard onayi yonetmenin sozuyle verilir: --not \"<yonetmenin onay sozu>\""
    tahta = _kapi.storyboard_dosyalari(film)
    if not tahta:
        return "storyboard tahtasi yok ('storyboard tahta' ile uret)"
    kontrol, kayit = _kapi.keyframe_sorunu_kademeli(film)
    if kontrol:
        return f"once keyframe kontrolu: {kontrol}"
    # NIYET ve goz denetimi kaydi uyari kademesidir: onay engellenmez, yonetmen isterse sonra onaylar.
    for uyari in (_kapi.niyet_sorunu(film), kayit):
        if uyari:
            print(f"STORYBOARD ONAYI UYARISI: {uyari}. (uyari: engel degil; yonetmen isterse sonra onaylar)",
                  file=sys.stderr)
    _kaydet(film, "storyboard", None, {"ozet": _kapi.dosya_ozeti(tahta), "sayfa": len(tahta),
                                       "not": not_.strip(), "kaynak": kyn, "zaman": _kapi.simdi()})
    return ""


def ver_tema(film, ad, not_, kaynak="yonetmen"):
    film = Path(film)
    kyn = _kaynak_dogrula(kaynak)
    if not (not_ or "").strip():
        return "tema onayi yonetmenin sozuyle verilir: --not \"<yonetmenin onay sozu>\""
    tema = _kapi.tema_oku(film, ad)
    if not tema:
        return f"score_plan.json temalar.{ad} yok"
    _kaydet(film, "tema", ad, {"ozet": _kapi.tema_ozeti(tema), "not": not_.strip(), "kaynak": kyn, "zaman": _kapi.simdi()})
    return ""


def ver_niyet(film, shot_id, not_, kaynak="yonetmen"):
    """Plan niyet kartini yonetmenin sozuyle onaylar; kart yoksa, eksikse veya soz bossa reddeder."""
    kyn = _kaynak_dogrula(kaynak)
    if not (not_ or "").strip():
        return "niyet onayi yonetmenin sozuyle verilir: --not \"<yonetmenin onay sozu>\""
    durum = _kapi.niyet_durumlari(film).get(shot_id)
    if durum is None:
        # H3 olmayan planda niyet onayi zorunlu degil ama yonetmen isterse sozuyle kaydedilir (kapiyi etkilemez).
        durum = _kapi.niyet_istege_bagli_durumlari(film).get(shot_id)
    if durum is None:
        return f"{shot_id}: plan yok veya film 2.6 oncesi hatta"
    if durum == "yok":
        return f"{shot_id}: niyet karti yok ('niyet yaz' ile yaz)"
    if durum == "eksik":
        return f"{shot_id}: niyet karti eksik ('niyet duzelt' ile tamamla)"
    kart = _niyet.kart_oku(film, shot_id)
    _kaydet(film, "niyet", shot_id, {"ozet": _niyet.icerik_ozeti(kart), "not": not_.strip(),
                                     "kaynak": kyn, "zaman": _kapi.simdi()})
    return ""


def ver_picture_lock(film, not_, kaynak="yonetmen"):
    """KILIT 2: kurgunun yonetmen kilidi. Yalniz yonetmenin sozuyle; otomatik kaynak reddedilir.
    Danisma niteligindedir: kapi_satirlari'na girmez, hicbir komutu engellemez. Ozet = _miks_kaynak.imza(film)."""
    film = Path(film)
    if str(kaynak or "").strip().lower() != "yonetmen":
        return "picture lock yalniz yonetmenin sozuyle verilir"
    if not (not_ or "").strip():
        return "picture lock yonetmenin sozuyle verilir: --not \"<yonetmenin onay sozu>\""
    klipler = _ortak.json_oku(film / "05_kurgu" / "edit.json", {}).get("klipler") or []
    if not klipler:
        return "kurgu bos: 05_kurgu/edit.json icinde klip yok"
    imza = _miks_kaynak.imza(film)
    eksik = sorted(rel for rel, ozet in imza["dosyalar"].items() if ozet == "yok")
    if eksik:
        return f"kurgunun bağlı dosyası bulunamadı: {', '.join(eksik)} (picture lock eksik kurguya verilmez)"
    _kaydet(film, "picture_lock", None, {"ozet": imza, "klip": len(klipler), "not": not_.strip(),
                                         "kaynak": "yonetmen", "zaman": _kapi.simdi()})
    return ""


TEK_KAYITLI_KAPILAR = ("storyboard", "picture_lock", "karar_a")


def ver_karar_a(film, not_, kaynak="yonetmen"):
    """Karar A (Omurga A4): hikaye + look + kimlikler tek yonetmen karari. Yalniz yonetmen sozuyle yazilir; pilotun
    otomatik on-onayi bu karari veremez. Ayni soz Look DNA'yi kilitler (look onayi Karar A'nin parcasi)."""
    import _adim_durumu
    import _look_dna
    film = Path(film)
    if str(kaynak or "").strip().lower() != "yonetmen":
        return "Karar A yalniz yonetmen sozuyle verilir (kaynak: yonetmen)."
    if not (not_ or "").strip():
        return "Karar A icin yonetmenin sozu gerekli (--not)."
    if not _look_dna.yukle(film).get("kilitli"):
        _look_dna.kilitle(film, not_.strip())
    _kaydet(film, "karar_a", None, {"ozet": _adim_durumu.karar_a_ozeti(film), "not": not_.strip(),
                                    "kaynak": "yonetmen", "zaman": _kapi.simdi()})
    return ""


def geri_al(film, kapi, anahtar=None):
    """Bir onay kaydini siler (yonetmen fikrini degistirdi). Kayit yoksa sorun metni doner."""
    veri = _kapi.onay_oku(film)
    onaylar = dict(veri["onaylar"])
    if kapi in TEK_KAYITLI_KAPILAR:
        if kapi not in onaylar:
            return f"geri alinacak {kapi} onayi yok"
        onaylar = {k: v for k, v in onaylar.items() if k != kapi}
    else:
        if anahtar not in onaylar.get(kapi, {}):
            return f"geri alinacak {kapi} onayi yok: {anahtar}"
        onaylar[kapi] = {k: v for k, v in onaylar[kapi].items() if k != anahtar}
    _ortak.json_yaz(_kapi.onay_yolu(film), {**veri, "onaylar": onaylar})
    return ""


def kapi_kayitlari(film):
    """(ad, sorun, kademe) uclulari: niyet, keyframe kontrol (sert), keyframe goz kaydi, storyboard ve score_plan'daki
    her tema. Kademe tek kaynaktan (_kapi_kademe.kademe) gelir; sorun metni kademeden bagimsiz tam metindir."""
    kontrol, kayit = _kapi.keyframe_sorunu_kademeli(film)
    niyet = [("niyet", _kapi.niyet_sorunu(film))] if _kapi.zorunlu_mu(film, en_az=_kapi.NIYET_SURUM) else []
    satirlar = niyet + [("keyframe kontrol", kontrol), ("keyframe", kayit),
                        ("storyboard", _kapi.storyboard_sorunu(film))]
    sp = _ortak.json_oku(Path(film) / "06_ses" / "score_plan.json", {"temalar": {}})
    satirlar += [(f"tema {ad}", _kapi.tema_sorunu(film, ad)) for ad in sp.get("temalar", {})]
    return [(ad, sorun, _kapi_kademe.kademe(ad)) for ad, sorun in satirlar]


def kapi_satirlari(film):
    """(ad, sorun) ciftleri; kademe icin kapi_kayitlari."""
    return [(ad, sorun) for ad, sorun, _ in kapi_kayitlari(film)]


def kapi_uyarilari(film):
    """(ad, uyari) ciftleri: sorunu olan uyari kademeli kapilar (engel degil; yonetmen isterse sonra onaylar)."""
    return [(ad, sorun) for ad, sorun, kademe in kapi_kayitlari(film) if sorun and kademe == "uyari"]


def durum_ozeti(film):
    """Arayuzler icin tek sozluk: kapilar, plan bazinda keyframe durumu, atlamalar, kurgu kilidi (yok|ok|bayat), gramer."""
    veri = _kapi.onay_oku(film)
    zorunlu = _kapi.zorunlu_mu(film)
    return {"hat_surumu": veri["hat_surumu"], "zorunlu": zorunlu, "brief": _kapi.brief_sorunu(film),
            "kapilar": [{"ad": ad, "sorun": sorun, "kademe": kademe} for ad, sorun, kademe in kapi_kayitlari(film)],
            "uyarilar": [{"ad": ad, "sorun": u} for ad, u in kapi_uyarilari(film)],
            "keyframe": _kapi.keyframe_durumlari(film), "niyet": _kapi.niyet_durumlari(film),
            "niyet_istege_bagli": _kapi.niyet_istege_bagli_durumlari(film),
            "kaynaklar": _kapi.onay_kaynaklari_ozeti(film),
            "atlamalar": veri["atlamalar"],
            "picture_lock": _kapi.picture_lock_durumu(film),
            "gramer": _gramer.film_uyarilari(film, stres=zorunlu)}


def k_geri_al(a):
    film = _ortak.film_yolu(a.film)
    anahtar = {"keyframe": a.shot, "niyet": a.shot, "tema": a.tema, "storyboard": None, "picture_lock": None,
               "karar_a": None}[a.kapi]
    sorun = geri_al(film, a.kapi, anahtar)
    if sorun:
        _ortak.hata(sorun, 2)
    print(f"ONAY GERI ALINDI: {a.kapi}{' ' + anahtar if anahtar else ''}")


def k_ver(a):
    film = _ortak.film_yolu(a.film)
    kaynak = getattr(a, "kaynak", "yonetmen") or "yonetmen"
    if a.kapi == "keyframe":
        if not a.shot:
            _ortak.hata("--kapi keyframe icin --shot gerekli", 2)
        sorun = ver_keyframe(film, a.shot, a.bakis, a.anatomi, a.fizik, a.not_ or "", kaynak=kaynak)
        hedef = f"keyframe {a.shot}"
    elif a.kapi == "niyet":
        if not a.shot:
            _ortak.hata("--kapi niyet icin --shot gerekli", 2)
        sorun, hedef = ver_niyet(film, a.shot, a.not_, kaynak=kaynak), f"niyet {a.shot}"
    elif a.kapi == "storyboard":
        sorun, hedef = ver_storyboard(film, a.not_, kaynak=kaynak), "storyboard"
    elif a.kapi == "picture_lock":
        sorun, hedef = ver_picture_lock(film, a.not_, kaynak=kaynak), "picture_lock"
    elif a.kapi == "karar_a":
        sorun, hedef = ver_karar_a(film, a.not_, kaynak=kaynak), "karar_a"
    else:
        sorun, hedef = ver_tema(film, a.tema, a.not_, kaynak=kaynak), f"tema {a.tema}"
    if sorun:
        _ortak.hata(sorun, 2)
    print(f"ONAY KAYDEDILDI: {hedef} -> {_kapi.onay_yolu(film)}")


def k_kip(a):
    """Karar kipi: otomatik (kararlar uyari olur) | yonetmen (kararlar durak). Kullanicinin kendi secimidir."""
    film = _ortak.film_yolu(a.film)
    yol = _kapi.onay_yolu(film)
    with _ortak.dosya_kilidi(yol):
        veri = _kapi.onay_oku(film)
        _ortak.json_yaz(yol, {**veri, "kip": a.kip})
    print(f"KIP: {a.kip} -> {yol}")


def k_liste(a):
    film = _ortak.film_yolu(a.film)
    if a.json:
        print(json.dumps(durum_ozeti(film), ensure_ascii=False))
        return
    veri = _kapi.onay_oku(film)
    hat = veri["hat_surumu"] or "yok (2.4.0 oncesi film: kapilar yalniz uyarir)"
    print(f"Hat surumu: {hat}")
    for ad, sorun, kademe in kapi_kayitlari(film):
        if not sorun:
            print(f"  OK    {ad}")
        elif kademe == "sert":
            print(f"  EKSIK {ad}: {sorun}")
        else:
            print(f"  UYARI (engel degil) {ad}: {sorun}")
    for x in veri["atlamalar"]:
        print(f"  ATLANDI {x['kapi']} ({x.get('komut', '')}, {x['zaman']}): {x['gerekce']}")
    _gramer.yazdir(_gramer.film_uyarilari(film, stres=_kapi.zorunlu_mu(film)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    alt = ap.add_subparsers(dest="komut", required=True)
    p = alt.add_parser("ver")
    p.add_argument("film")
    p.add_argument("--kapi", required=True, choices=KAPI_SECENEKLERI)
    p.add_argument("--shot")
    p.add_argument("--tema", default="A")
    for m in MADDELER:
        p.add_argument(f"--{m}", default="", help="ok | kusur")
    p.add_argument("--not", dest="not_", default="", help="yonetmenin onay sozu veya denetim notu")
    p.add_argument("--kaynak", choices=list(_kapi.ONAY_KAYNAKLARI), default="yonetmen",
                   help="onay kaynagi: yonetmen (varsayilan) | otomatik (yalniz sinema.py oto)")
    p = alt.add_parser("liste")
    p.add_argument("film")
    p.add_argument("--json", action="store_true", help="arayuzler icin tek satir JSON")
    p = alt.add_parser("geri-al")
    p.add_argument("film")
    p.add_argument("--kapi", required=True, choices=KAPI_SECENEKLERI)
    p.add_argument("--shot")
    p.add_argument("--tema", default="A")
    p = alt.add_parser("kip", help="karar kipi: otomatik | yonetmen")
    p.add_argument("film")
    p.add_argument("--kip", required=True, choices=["otomatik", "yonetmen"])
    a = ap.parse_args()
    {"ver": k_ver, "liste": k_liste, "geri-al": k_geri_al, "kip": k_kip}[a.komut](a)


if __name__ == "__main__":
    main()

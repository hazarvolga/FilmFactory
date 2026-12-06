#!/usr/bin/env python3
"""sinema-studyo niyet: yonetmenin plan cumlesini niyet kartina cevirir ve tarifle Ingilizce plan alanlarini uretir.

  niyet.py yaz <film> <shot> "<yonetmenin cumlesi>" [--kart kart.json] [--yeniden] [--json]
  niyet.py goster <film> [<shot>] [--json]
  niyet.py duzelt <film> <shot> "<duzeltme cumlesi>" | --alan <alan> --deger <deger> [--json]
  niyet.py an <film> <shot> --take <take> --kare <n> [--json]

`yaz` karti yerel modelle (ya da --kart dosyasiyla) kurar; eksik varsa tek soru basar, cikis kodu yine 0.
Var olan kart yalniz --yeniden ile ezilir; yonetmenin ilk sozu `duzelt` ile de degismez. Model kapaliysa
shotlist.json'a dokunulmaz ve --kart ile elle kart verilebilir.
"""
import argparse
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _niyet  # noqa: E402
import _ortak  # noqa: E402
import _tarif  # noqa: E402
import _yorumcu  # noqa: E402

EVET = ("evet", "true")
HAYIR = ("hayir", "false")
VARSAYILAN_FPS = 24
VARSAYILAN_TASLAK_NEDEN = "Dil modeli niyet kartını yazamadı; otomatik taslak kullanıldı."
HEX_RENK = re.compile(r"#[0-9a-fA-F]{3,8}\b")
GORSEL_IPUCU = (
    (("koyu grafit", "dark graphite"), "dark graphite background"),
    (("teknik mavi", "technical blue"), "technical blue"),
    (("amber",), "amber accent"),
    (("teknik pafta", "technical board", "technical drafting"), "technical drafting sheet"),
    (("tel kafes", "wireframe"), "wireframe"),
    (("izometrik", "isometric"), "isometric"),
    (("düz grafik", "duz grafik", "grafik tasarım", "grafik tasarim", "flat graphic"), "flat graphic design"),
    (("motion graphic", "motion graphics"), "motion graphic"),
    (("hairline", "ince ızgara", "ince izgara", "ızgara çizgi", "izgara cizgi"), "fine hairline grid"),
    (("vektörel", "vektorel", "flat vector"), "clean vector"),
    (("3b ifc", "3d ifc", "kolon-kiriş-döşeme", "kolon-kiris-doseme"), "3D IFC structural model"),
    (("revizyon bulut", "revision cloud"), "revision cloud"),
    (("sıfır fotogerçekçi", "sifir fotogercekci", "fotogerçekçi değil", "fotogercekci degil", "zero photorealistic"),
     "non-photorealistic"),
)


def _gorsel_ipucu_koru(shot, kart):
    """Turkce niyet sozundeki renk/hex/grafik tasarim niteleyicileri `start_state` icinde kaybolduysa korur."""
    if "start_state" not in (shot.get("niyet_urettigi") or []):
        return shot
    start = str(shot.get("start_state") or "").strip()
    soz = str((kart or {}).get("soz") or "")
    if not start or not soz:
        return shot
    soz_k = soz.lower()
    start_k = start.lower()
    ekler = []
    # Hex renk kodlarini birebir koru (#0F1115, #38BDF8 vb.)
    for hx in HEX_RENK.findall(soz):
        if hx.lower() not in start_k:
            ekler.append(hx)
    # Grafik/teknik tasarim niteleyicilerini koru
    for anahtarlar, en_etiket in GORSEL_IPUCU:
        if any(a in soz_k for a in anahtarlar) and en_etiket.lower() not in start_k:
            ekler.append(en_etiket)
    # start_state cok kisa ve grafik/renk ipucu tasirken ozne/hedef dusmusse ekle
    if ekler and len(start.split()) <= 6:
        en = (kart or {}).get("en") or {}
        for k in ("ozne", "hedef"):
            v = str(en.get(k) or "").strip()
            if v and v.lower() not in start_k and len(v.split()) >= 2:
                ekler.insert(0, v)
                break
    if not ekler:
        return shot
    return {**shot, "start_state": f"{start.rstrip('., ')}, {', '.join(ekler)}"}


def _plan_bul(film, shot_id):
    """(shotlist yolu, veri, plan) doner; plan yoksa fatal hata."""
    yol = _niyet.shotlist_yolu(film)
    veri = _ortak.json_oku(yol)
    plan = next((s for s in veri.get("shots", []) if s.get("id") == shot_id), None)
    if plan is None:
        _ortak.hata(f"plan yok: {shot_id} ({yol})", 2)
    return yol, veri, plan


def _durumla(kart, taslak=False):
    """Karti sema denetiminden gecirir, soru ve durumu hesaplar; (kart, soru) doner."""
    sorun = _niyet.kart_sorunu(kart)
    if sorun:
        _ortak.hata(f"kart gecersiz: {sorun}", 2)
    soru = _tarif.eksik_soru(kart)
    durum = "eksik" if soru else ("taslak" if taslak else "tamam")
    return {**kart, "durum": durum}, soru


def _sahne_bul(film, plan):
    sen = _ortak.json_oku(Path(film) / "02_senaryo" / "senaryo.json", {}) or {}
    sahneler = sen.get("sahneler") or []
    sid = plan.get("id")
    sno = plan.get("scene")
    return next((s for s in sahneler if sid in (s.get("planlar") or []) or str(s.get("no")) == str(sno)), {})


def _yorumla_cagir(yorumla, film, plan, soz, mevcut=None):
    """yorumla 'baglam' parametresi kabul ediyorsa continuity baglamini aktarir; test ikizlerinin imzasini bozmaz."""
    import inspect
    params = inspect.signature(yorumla).parameters
    if "baglam" in params:
        baglam = _yorumcu.baglam_hazirla(film, plan)
        return yorumla(soz, mevcut=mevcut, baglam=baglam)
    return yorumla(soz, mevcut=mevcut) if mevcut is not None else yorumla(soz)


def _yedek_kart(film, plan, soz, neden):
    cont = _ortak.json_oku(Path(film) / "continuity.json", {}) or {}
    sahne = _sahne_bul(film, plan)
    temiz_neden = str(neden or "").strip() or VARSAYILAN_TASLAK_NEDEN
    uyari = f"UYARI: niyet modeli kullanilamadi ({temiz_neden}); sahne verisinden deterministik taslak kart kuruldu."
    print(uyari, file=sys.stderr)
    kart = _tarif.varsayilan_niyet_karti(plan, sahne=sahne, cont=cont, soz=soz)
    kart["taslak_neden"] = temiz_neden
    return kart, uyari


def _niyet_kaynak_ve_neden(plan, kart=None, pilot_uyarilari=None):
    """Planin niyet kaynagini ('taslak'|'yonetmen'|'model'|'') ve taslak ise okunur nedenini dondurur."""
    k = kart if isinstance(kart, dict) else (plan.get("niyet") if isinstance(plan, dict) else None)
    if not isinstance(k, dict):
        return "", ""
    kaynak_harita = k.get("kaynak") if isinstance(k.get("kaynak"), dict) else {}
    degerler = {str(v).strip().lower() for v in kaynak_harita.values() if v}
    taslak_mi = (
        str(k.get("durum") or "").strip().lower() == "taslak"
        or "taslak" in degerler
        or (isinstance(plan, dict) and str(plan.get("niyet_kaynak") or "").strip().lower() == "taslak")
    )
    if taslak_mi:
        for aday in (
            k.get("taslak_neden"),
            k.get("niyet_neden"),
            k.get("niyet_hata"),
            plan.get("niyet_neden") if isinstance(plan, dict) else "",
            plan.get("niyet_hata") if isinstance(plan, dict) else "",
        ):
            if isinstance(aday, str) and aday.strip():
                return "taslak", aday.strip()
        sid = str(plan.get("id") or "") if isinstance(plan, dict) else ""
        if sid and pilot_uyarilari:
            for u in pilot_uyarilari:
                if sid in u and ("niyet" in u.lower() or "taslak" in u.lower() or "model" in u.lower()):
                    return "taslak", u
        return "taslak", VARSAYILAN_TASLAK_NEDEN
    if "yonetmen" in degerler:
        return "yonetmen", ""
    return "model", ""


def _pilot_uyarilari_oku(film):
    uyarilar = []
    for ad in ("oto.json", "pilot.json"):
        veri = _ortak.json_oku(Path(film) / ad, {}) or {}
        if not isinstance(veri, dict):
            continue
        for u in veri.get("uyarilar") or []:
            if isinstance(u, str) and u.strip():
                uyarilar.append(u.strip())
        for g in veri.get("gecmis") or []:
            if isinstance(g, dict):
                for u in g.get("uyarilar") or []:
                    if isinstance(u, str) and u.strip():
                        uyarilar.append(u.strip())
    return uyarilar


def _kaydet(film, shot_id, kart, uyari="", taslak=False):
    """Karti durumlayip plana uygular ve shotlist.json'a TEK yazimla kaydeder."""
    yol, veri, plan = _plan_bul(film, shot_id)
    if taslak:
        if not str(kart.get("taslak_neden") or "").strip():
            kart = {**kart, "taslak_neden": str(uyari or "").strip() or VARSAYILAN_TASLAK_NEDEN}
    else:
        kart = {k: v for k, v in kart.items() if k not in ("taslak_neden", "niyet_neden", "niyet_hata")}
    kart, soru = _durumla(kart, taslak=taslak)
    cont = _ortak.json_oku(Path(film) / "continuity.json", {}) or {}
    sahne = _sahne_bul(film, plan)

    def _uygula(s):
        yeni = _gorsel_ipucu_koru({**_tarif.plana_uygula(s, kart), "niyet": kart}, kart)
        if _tarif.yer_tutucu_mu(yeni.get("start_state")):
            yedek = _tarif.varsayilan_niyet_karti(yeni, sahne=sahne, cont=cont, soz=kart.get("soz", ""))
            yeni["start_state"] = yedek["en"]["baslangic"]
            uretilen = list(yeni.get("niyet_urettigi") or [])
            if "start_state" not in uretilen:
                uretilen.append("start_state")
            yeni["niyet_urettigi"] = uretilen
        if taslak:
            yeni["niyet_kaynak"] = "taslak"
            yeni["niyet_neden"] = str(kart.get("taslak_neden") or VARSAYILAN_TASLAK_NEDEN)
        else:
            kaynak_turu, _ = _niyet_kaynak_ve_neden(yeni, kart)
            yeni["niyet_kaynak"] = kaynak_turu or "model"
            yeni.pop("niyet_neden", None)
            yeni.pop("niyet_hata", None)
        return yeni

    veri["shots"] = [_uygula(s) if s.get("id") == shot_id else s for s in veri["shots"]]
    _ortak.json_yaz(yol, veri)
    sonuc = {"kart": kart, "soru": soru, "durum": kart["durum"]}
    if uyari:
        sonuc["uyari"] = uyari
    return sonuc


def _alanlar(film, plan, film_soz, kart_dosyasi, yorumla, yedek_taslak=False):
    """(alanlar, kaynak, uyari): kart dosyasindan 'yonetmen', yorumlayicidan 'model'.
    YorumHatasi durumunda varsayilan olarak cikis 3 ile durur (shotlist.json degismez);
    yalniz yedek_taslak=True verilirse deterministik 'taslak' kart kurar."""
    if kart_dosyasi:
        alanlar = _ortak.json_oku(kart_dosyasi)
        if not isinstance(alanlar, dict):
            _ortak.hata(f"kart dosyasi bir sozluk degil: {kart_dosyasi}", 2)
        return alanlar, "yonetmen", ""
    try:
        alanlar = _yorumla_cagir(yorumla, film, plan, film_soz)
        en = (alanlar or {}).get("en") or {}
        if _tarif.yer_tutucu_mu(en.get("baslangic")) and not str(en.get("eylem") or "").strip():
            if not yedek_taslak:
                _ortak.hata("model bos veya yer tutucu kart dondurdu; shotlist.json degistirilmedi "
                            "(deterministik taslak icin --yedek-taslak)", 3)
            yedek, uyari = _yedek_kart(film, plan, film_soz, "model bos veya yer tutucu kart dondurdu")
            return yedek, "taslak", uyari
        return alanlar, "model", ""
    except _yorumcu.YorumHatasi as e:
        if not yedek_taslak:
            _ortak.hata(f"{e} (shotlist.json degistirilmedi; deterministik taslak icin --yedek-taslak)", 3)
        yedek, uyari = _yedek_kart(film, plan, film_soz, str(e))
        return yedek, "taslak", uyari


def yaz(film, shot_id, soz, kart_dosyasi=None, yorumla=_yorumcu.yorumla, yeniden=False, yedek_taslak=False):
    """Karti kurar ve plana yazar; var olan kart yalniz yeniden=True ile ezilir."""
    _, _, plan = _plan_bul(film, shot_id)
    if plan.get("niyet") and not yeniden:
        _ortak.hata(f"{shot_id} planinin karti var; sozu degistirmek icin 'niyet duzelt', "
                    "bastan kurmak icin --yeniden", 2)
    alanlar, kaynak, uyari = _alanlar(film, plan, soz, kart_dosyasi, yorumla, yedek_taslak=yedek_taslak)
    kart = alanlar if kaynak == "taslak" and alanlar.get("soz") else _niyet.yeni_kart(soz, alanlar, kaynak)
    return _kaydet(film, shot_id, kart, uyari=uyari, taslak=(kaynak == "taslak"))


def _mevcut_kart(film, shot_id):
    kart = _plan_bul(film, shot_id)[2].get("niyet")
    if not kart:
        _ortak.hata(f"{shot_id} planinin karti yok; once 'niyet yaz'", 2)
    return kart


def _alan_degeri(alan, deger):
    if alan not in _niyet.KART_ALANLARI:
        _ortak.hata(f"bilinmeyen alan: {alan} (beklenen: {', '.join(_niyet.KART_ALANLARI)})", 2)
    if alan != "kesilemez":
        return str(deger)
    kucuk = str(deger).strip().lower()
    if kucuk in EVET:
        return True
    if kucuk in HAYIR:
        return False
    _ortak.hata("kesilemez icin evet/hayir (ya da true/false) verin", 2)


def _degisenler(kart, yeni):
    return {a: yeni[a] for a in (*_niyet.KART_ALANLARI, "en") if a in yeni and yeni[a] != kart.get(a)}


def duzelt(film, shot_id, soz=None, alan=None, deger=None, yorumla=_yorumcu.yorumla):
    """Soz ile (model) ya da alan/deger ile (modelsiz) karti duzeltir; ilk soz korunur."""
    kart = _mevcut_kart(film, shot_id)
    if alan is not None:
        degisen, duzeltme_sozu = {alan: _alan_degeri(alan, deger)}, ""
    elif soz and soz.strip():
        _, _, plan = _plan_bul(film, shot_id)
        mevcut = {a: kart[a] for a in (*_niyet.KART_ALANLARI, "en") if a in kart}
        try:
            yeni = _yorumla_cagir(yorumla, film, plan, soz, mevcut=mevcut)
        except _yorumcu.YorumHatasi as e:
            _ortak.hata(str(e), 2)
        degisen, duzeltme_sozu = _degisenler(kart, yeni), soz
    else:
        _ortak.hata("duzelt icin bir soz ya da --alan/--deger verin", 2)
    if degisen:
        kart = _niyet.duzeltme_ekle(kart, duzeltme_sozu, degisen, "yonetmen")
        if alan is not None and alan in _niyet.METIN_ALANLARI:
            kart["en_bayat"] = True
        elif "en" in degisen:
            kart.pop("en_bayat", None)
    return _kaydet(film, shot_id, kart)


def _kare_hizi(klip, plan, veri):
    kare, sure = _ortak.ffprobe_kare(klip), _ortak.ffprobe_sure(klip)
    fps = float(plan.get("fps") or veri.get("fps") or VARSAYILAN_FPS)
    return kare, (kare / sure if kare and sure else fps)


def an_isaretle(film, shot_id, take, kare):
    """Asil an'i bir take'in karesine baglar. Sorun yoksa '', varsa gerekce doner."""
    yol, veri, plan = _plan_bul(film, shot_id)
    kart = plan.get("niyet")
    if not kart:
        return f"{shot_id} planinin karti yok; once 'niyet yaz'"
    klip = Path(film) / "04_cekim" / "takes" / f"{take}.mp4"
    if not take or Path(take).name != take or not klip.exists():
        return f"take yok: {take} ({klip})"
    toplam, hiz = _kare_hizi(klip, plan, veri)
    if not toplam:
        return f"klip okunamadi (0 kare): {klip}; kare dogrulanamadigi icin an isaretlenmedi"
    if isinstance(kare, bool) or not isinstance(kare, int) or kare < 0 or (toplam and kare >= toplam):
        return f"kare klibin disinda: {kare} (klip {toplam} kare)"
    _niyet.kart_yaz(film, shot_id, {**kart, "an": {"take": take, "kare": kare, "sn": round(kare / hiz, 3)}})
    return ""


def goster(film, shot_id=None):
    """Kartli planlari [{id, kart, soru, durum, niyet_kaynak, niyet_neden, niyet_hata}] olarak doner."""
    planlar = _ortak.json_oku(_niyet.shotlist_yolu(film)).get("shots", [])
    if shot_id is not None:
        _plan_bul(film, shot_id)
        planlar = [p for p in planlar if p.get("id") == shot_id]
    pilot_uyarilari = _pilot_uyarilari_oku(film)
    out = []
    for p in planlar:
        if not p.get("niyet"):
            continue
        nk, nn = _niyet_kaynak_ve_neden(p, p["niyet"], pilot_uyarilari=pilot_uyarilari)
        out.append({
            "id": p["id"],
            "kart": p["niyet"],
            "soru": _tarif.eksik_soru(p["niyet"]),
            "durum": p["niyet"].get("durum", ""),
            "niyet_kaynak": nk,
            "niyet_neden": nn,
            "niyet_hata": nn,
        })
    return out


def _ozet_yazdir(shot_id, kart, soru):
    kaynak = kart.get("kaynak", {})

    def isaret(alan):
        k = kaynak.get(alan, "")
        return f"  [{k}]" if k else ""

    print(f"{shot_id}: \"{kart['soz']}\"")
    for etiket, alan in (("tur", "plan_turu"), ("asil an", "asil_an"), ("baslangic", "baslangic"),
                         ("bitis", "bitis"), ("ses", "ses_olayi"), ("kesilemez", "kesilemez")):
        deger = kart.get(alan, "")
        deger = ("evet" if deger else "hayir") if alan == "kesilemez" else deger
        print(f"  {etiket:<10}{deger or '-'}{isaret(alan)}")
    if kart.get("an"):
        an = kart["an"]
        print(f"  an        {an['take']} kare {an['kare']} ({an['sn']} sn)")
    print(f"  durum     {kart.get('durum', '')}")
    if soru:
        print(f"  SORU: {soru}")


def _yazdir(sonuc, cikti_json, shot_id=None):
    if cikti_json:
        print(json.dumps(sonuc, ensure_ascii=False))
    elif isinstance(sonuc, list):
        for s in sonuc:
            _ozet_yazdir(s["id"], s["kart"], s["soru"])
    else:
        _ozet_yazdir(shot_id, sonuc["kart"], sonuc["soru"])


def k_yaz(a):
    film = _ortak.film_yolu(a.film)
    try:
        sonuc = yaz(film, a.shot, a.soz, a.kart, yorumla=_yorumcu.yorumla,
                    yeniden=a.yeniden, yedek_taslak=getattr(a, "yedek_taslak", False))
    finally:
        if not a.kart:
            _yorumcu.bosalt()
    _yazdir(sonuc, a.json, a.shot)


def k_goster(a):
    _yazdir(goster(_ortak.film_yolu(a.film), a.shot), a.json)


def k_duzelt(a):
    film = _ortak.film_yolu(a.film)
    modelli = a.alan is None
    try:
        sonuc = duzelt(film, a.shot, soz=a.soz, alan=a.alan, deger=a.deger, yorumla=_yorumcu.yorumla)
    finally:
        if modelli and a.soz:
            _yorumcu.bosalt()
    _yazdir(sonuc, a.json, a.shot)


def k_an(a):
    film = _ortak.film_yolu(a.film)
    sorun = an_isaretle(film, a.shot, a.take, a.kare)
    if sorun:
        _ortak.hata(sorun, 2)
    kayit = {"shot": a.shot, "an": _niyet.kart_oku(film, a.shot)["an"]}
    print(json.dumps(kayit, ensure_ascii=False) if a.json else
          f"AN ISARETLENDI: {a.shot} -> {kayit['an']['take']} kare {kayit['an']['kare']} ({kayit['an']['sn']} sn)")


def _parser():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    alt = ap.add_subparsers(dest="komut", required=True)
    p = alt.add_parser("yaz")
    p.add_argument("film")
    p.add_argument("shot")
    p.add_argument("soz")
    p.add_argument("--kart", help="modeli atlar: alanlari iceren JSON dosyasi")
    p.add_argument("--yeniden", action="store_true", help="var olan karti ez")
    p.add_argument("--yedek-taslak", action="store_true",
                   help="model hatasinda sahne verisinden taslak kart kur (varsayilan: kapali, hata verir)")
    p = alt.add_parser("goster")
    p.add_argument("film")
    p.add_argument("shot", nargs="?")
    p = alt.add_parser("duzelt")
    p.add_argument("film")
    p.add_argument("shot")
    p.add_argument("soz", nargs="?")
    p.add_argument("--alan", help="modelsiz dogrudan duzeltme: " + " | ".join(_niyet.KART_ALANLARI))
    p.add_argument("--deger")
    p = alt.add_parser("an")
    p.add_argument("film")
    p.add_argument("shot")
    p.add_argument("--take", required=True)
    p.add_argument("--kare", required=True, type=int)
    for p in alt.choices.values():
        p.add_argument("--json", action="store_true", help="tek satir JSON")
    return ap


def main():
    ap = _parser()
    a = ap.parse_args()
    if a.komut == "duzelt" and (a.alan is None) == (not a.soz):
        ap.error("duzelt icin ya bir soz ya da --alan ile --deger verin")
    if a.komut == "duzelt" and a.alan is not None and a.deger is None:
        ap.error("--alan icin --deger gerekli")
    {"yaz": k_yaz, "goster": k_goster, "duzelt": k_duzelt, "an": k_an}[a.komut](a)


if __name__ == "__main__":
    main()

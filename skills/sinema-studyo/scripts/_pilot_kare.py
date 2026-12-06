"""Goz denetimi karar karti (Faz D): plan bazinda nedenler, ozet ve yonetmen kabulunun sozu.

Karar turu yine `keyframes`. Bu modul yalniz veri hazirlar; kabul yalniz yonetmen kararindan (`karar_ver`,
`kabul: true`) gelir, pilot buradan hicbir sey yazmaz. Ekrana giden metinlerde CLI bayragi (`--kapi-atla` vb.) yoktur.
"""
import _kapi

OZET_KALIBI = ("{n} planın karesi kontrol istiyor. Kareyi yeniden üretin, bölgesel düzeltin "
               "ya da kendi sözünüzle kabul edin.")
KONTROL_METNI = "Otomatik denetim kareyi kontrol gerekli işaretledi."
VLM_METNI = "Görü modeli yanıt vermedi; kareyi gözle kontrol edin."
CLI_IPUCLARI = (_kapi.KONTROL_IPUCU, _kapi.KEYFRAME_IPUCU)
KABUL_GEREKLI_METNI = "Bu kare kontrol istiyor; kabul için yönetmen onay penceresini kullanın."
KABUL_GEREKLI_KODU = 4   # `pilot olay` cikis kodu; GUI arka ucu 409'a cevirir


class KabulGerekli(ValueError):
    """Kontrol isteyen secili kare `kabul` olmadan yeniden secildi: sessiz kabul (izleri silme) reddedilir."""


def _kisi_nedeni(iz):
    durum = iz.get("durum")
    if durum == "vlm_yok":
        return {"tur": "vlm_yok", "metin": VLM_METNI}
    kesik = bool(iz.get("kesik"))
    if durum == "belirsiz" and kesik:
        return {"tur": "belirsiz",
                "metin": f"Kişi sayımı belirsiz: kare kalabalık, sayım tamamlanamadı (en az {iz.get('bulunan')} net kişi)."}
    if durum == "belirsiz":
        return {"tur": "belirsiz", "metin": f"Kişi sayımı belirsiz ({iz.get('belirsiz')} net olmayan figür)."}
    if durum == "uyusmuyor" and kesik:
        return {"tur": "kisi", "metin": f"Karede en az {iz.get('bulunan')} kişi görüldü, plan {iz.get('beklenen')} bekliyor."}
    if durum == "uyusmuyor":
        ek = f" ({iz.get('belirsiz')} belirsiz)" if iz.get("belirsiz") else ""
        return {"tur": "kisi", "metin": f"Karede {iz.get('bulunan')} kişi görüldü{ek}, plan {iz.get('beklenen')} bekliyor."}
    return None


def _nesne_nedenleri(denetim):
    nedenler = []
    for nid, sonuc in (denetim or {}).items():
        if not isinstance(sonuc, dict):
            continue
        kotu = [str(m.get("ad")) for m in sonuc.get("maddeler") or [] if isinstance(m, dict) and not m.get("uygun")]
        if kotu:
            nedenler.append({"tur": "nesne", "metin": f"{nid}: {', '.join(kotu)} uymuyor."})
        elif sonuc.get("gecti") is False:
            nedenler.append({"tur": "nesne", "metin": f"{nid}: yapı kartına uyum düşük."})
    return nedenler


def kare_nedenleri(shot):
    """Kontrol gerekli planin kisa Turkce nedenleri: [{tur: kisi|belirsiz|vlm_yok|nesne|kontrol, metin}].
    Kontrol gerekmeyen planda bos liste; iz yoksa tek 'kontrol' maddesi."""
    if shot.get("keyframe_kontrol") != "gerekli":
        return []
    iz = shot.get("keyframe_kisi")
    kisi = _kisi_nedeni(iz) if isinstance(iz, dict) else None
    nedenler = [*([kisi] if kisi else []), *_nesne_nedenleri(shot.get("keyframe_denetim"))]
    return nedenler or [{"tur": "kontrol", "metin": KONTROL_METNI}]


def planlar(shots):
    """Yalniz keyframe_kontrol == 'gerekli' planlar: [{shot, kare, nedenler}]."""
    return [{"shot": s["id"], "kare": s.get("keyframe") or "", "nedenler": kare_nedenleri(s)}
            for s in shots or [] if s.get("id") and s.get("keyframe_kontrol") == "gerekli"]


def ozet(plan_listesi):
    return OZET_KALIBI.format(n=len(plan_listesi)) if plan_listesi else ""


def ipucusuz(metin):
    """Kapi metninden CLI ipuclarini (onay komutu, --kapi-atla) cikarir; ekranda yalniz sorun kalir."""
    temiz = str(metin or "")
    for ipucu in CLI_IPUCLARI:
        temiz = temiz.replace(ipucu, "")
    return temiz.strip()


def kabul_dogrula(veri, shot, rel):
    """`kabul` alani: yoksa False; yalniz bool. True ise aday planin su anki karesi olmali. Kontrol isteyen su anki
    kare `kabul` olmadan yeniden secilirse KabulGerekli (denetim izleri yalniz yonetmen kabuluyle ya da baska kareyle kalkar)."""
    kabul = veri.get("kabul", False)
    if not isinstance(kabul, bool):
        raise ValueError(f"kabul alanı true ya da false olmalı: {kabul!r}")
    ayni_kare = shot.get("keyframe") == rel
    if kabul and not ayni_kare:
        raise ValueError("kabul yalnız seçili kare için")
    if not kabul and ayni_kare and kare_nedenleri(shot):
        raise KabulGerekli(KABUL_GEREKLI_METNI)
    return kabul


def kabul_sozu(shot_id, ad, nedenler):
    metinler = "; ".join(n["metin"] for n in nedenler) or "kontrol işareti yoktu"
    return f"{shot_id}: {ad} (yönetmen kabul etti: {metinler})"


def goz_denetimi_ozeti(shot, *, approval_status=None, gates_kayitli=None, gates_kaynak=None):
    """Tek planin goz denetimi durumunu siniflandirir.
    gates_kayitli False/yok iken asla gecti sayilmaz; gates_kaynak == 'otomatik' yonetmen onayi sayilmaz."""
    if isinstance(shot, dict) and shot.get("keyframe_kontrol") == "gerekli":
        return {"durum": "kontrol_gerekli", "gecti": False, "kaynak": gates_kaynak, "etiket": "Kontrol gerekli"}
    kayitli = bool(gates_kayitli) if gates_kayitli is not None else (approval_status in ("ok", "bayat"))
    if not kayitli or approval_status in (None, "eksik"):
        return {"durum": "eksik", "gecti": False, "kaynak": None, "etiket": "Denetlenmedi"}
    if approval_status == "bayat":
        return {"durum": "bayat", "gecti": False, "kaynak": gates_kaynak, "etiket": "Bayat (kare değişti)"}
    if gates_kaynak == "otomatik":
        return {"durum": "otomatik", "gecti": False, "kaynak": "otomatik", "etiket": "Otomatik, yönetmen bakmadı"}
    return {"durum": "ok", "gecti": True, "kaynak": gates_kaynak or "yonetmen", "etiket": "Yönetmen onaylı"}

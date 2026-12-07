#!/usr/bin/env python3
"""sinema-studyo yorumlayici (2.6.0): yonetmenin Turkce cumlesini yerel dil modeliyle niyet karti alanlarina cevirir.

MLX-Serve'e (OpenAI uyumlu) tek istek atar: sicaklik 0, `json_schema`. Soru uretmez; eksik soru ve iki kare
karari tarif defterindendir (`_tarif`). Tum hatalar (ag, HTTP, JSON, sema) `YorumHatasi` olur.
`yorumla` modeli bosaltmaz; cagiran is bitince `bosalt()` calistirir.
"""
import http.client
import json
import time
import re
import sys
import urllib.error
import urllib.request

import _bulut_kip
import _bulut_kullanim
import _google_bulut
import _mlx_istemci
import _niyet
import _ortak
import _prompt_saglayici

ZAMAN_ASIMI_SN = 180
MAX_TOKEN = 900
SEMA_ADI = "niyet_karti"
EN_SEMA_ADI = "niyet_ingilizce"
EN_ANAHTARLARI = ("ozne", "hedef", "eylem", "baslangic", "bitis", "ses")
EN_GORSEL_ANAHTARLARI = ("staging", "gaze_direction", "lighting", "relative_scale", "camera_size", "camera_angle", "camera_move")
TURKCE_HARF = set("çğıöşüÇĞİÖŞÜ")
# Harf denetiminin kacirdigi ASCII-only Turkce sozcukler (Ingilizce ile cakismayanlar).
ASCII_TURKCE = frozenset({
    "kedi", "fare", "orman", "gemi", "gece", "sokak", "kadin", "oda", "masa", "kapi", "pencere", "yol",
    "deniz", "dalga", "firtina", "yelken", "kurt", "kopek", "agac", "yaprak", "bulut", "yagmur", "ates",
    "duman", "golge", "isik", "karanlik", "aydinlik", "sabah", "aksam", "gunes", "yildiz", "goz", "ayak",
    "ciglik", "adim", "kosar", "yurur", "bakar", "durur", "duser", "kalkar", "acar", "kapatir", "tutar",
    "vurur", "kirar", "parlar", "titrer", "fincan", "kahve", "bardak", "tabak", "bicak", "kilic", "silah",
    "araba", "tren", "ucak", "bina", "duvar", "tavan", "zemin", "merdiven", "kopru", "liman", "saray",
    "koy", "sehir", "meydan", "bahce", "tarla", "dag", "tepe", "nehir", "magara", "kuyu", "sandik",
    "anahtar", "mektup", "kitap", "harita", "saat", "ayna", "lamba", "fener", "halat", "zincir", "demir",
    "tahta", "kumas", "deri", "altin", "gumus", "siyah", "beyaz", "kirmizi", "mavi", "yesil", "sari",
    "kahverengi", "kucuk", "buyuk", "uzun", "kisa", "eski", "yeni", "karanlikta", "icinde", "ustunde",
    "altinda", "yaninda", "arkasinda", "onunde", "arasinda", "boyunca", "dogru", "hizla", "yavasca",
    "sessizce", "aniden", "ve", "ile", "icin", "gibi", "kadar", "olarak", "ama", "fakat", "sonra",
    "simdi", "burada", "orada",
})
KART_IPUCU = "Modele ulasilamadi; karti elle verin: --kart <kart.json>"

SISTEM = """Sen bir film yonetmeninin asistanisin. Yonetmen bir plani kendi cumlesiyle anlatir; sen plan niyet kartini doldurursun.

1. plan_turu, su yedi degerden biri:
   duragan   = sabit ya da cok yavas kamera; mekan, nesne ya da portre; belirli bir "an" yok
   takip     = kamera yuruyen ya da kosan birini/bir seyi izler
   yaklasma  = kamera yavasca bir yuze, goze ya da nesneye yaklasir
   acilis    = plan bir seyi gizleyerek baslar, sonunda gosterir (sisten cikma, ayaktan yuze cikma)
   darbe     = tek bir fiziksel temas ani vardir (cekic civiye iner, kapi carpar, kilic vurur)
   zirve     = sekansin doruk ani: patlama, carpisma, kameraya hucum
   kalabalik = birden cok kisi ya da nesne ayni anda hareket eder (tayfa, topcular, suru)
   acilis ile yaklasma farki: ilk karede ozne tam gorunmuyorsa (sisin, karanligin, bir seyin ardinda; ya da
   yalniz bir parcasi, ornegin ayaklari gorunuyorsa) ve plan onu sonunda ortaya cikariyorsa acilis'tir.
   "beliren", "ortaya cikan", "yarilarak gelen", "...dan baslayip ...a cikan" acilis isaretidir.
   yaklasma'da ozne ilk karede zaten gorunur; kamera yalniz ona yaklasir.
2. asil_an: planin var olus sebebi olan tek an, bir kisa Turkce cumle. duragan planda "".
3. baslangic ve bitis: ilk ve son karede ne gorunur, somut sahneleme ve mekan detayiyla birer Turkce cumle.
4. ses_olayi: asil ana bagli tek ses, Turkce. Yonetmen soylemediyse "".
5. kesilemez: kurgu asil ani kesemez ise true (darbe ve zirve icin true).
6. Soru uretme. Yonetmenin soylemedigi ayrinti uydurma; bilmedigin alani bos birak.
Yalniz istenen JSON'u dondur."""

_METIN = {"type": "string"}
SEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["plan_turu", "asil_an", "baslangic", "bitis", "ses_olayi", "kesilemez"],
    "properties": {
        "plan_turu": {"type": "string", "enum": list(_niyet.PLAN_TURLERI)},
        "asil_an": _METIN,
        "baslangic": _METIN,
        "bitis": _METIN,
        "ses_olayi": _METIN,
        "kesilemez": {"type": "boolean"},
    },
}


# Ingilizce alanlar ayri bir ceviri cagrisiyla uretilir: tek cagrida model `en`'i sik sik Turkce birakti
# (2026-11-26 kabul denemesi: "Kahve / Yukseliyor / Fincan"); harf denetimi tek basina "Fincan"i yakalayamaz.
EN_SISTEM = """You turn a Turkish film shot card (and optional continuity context) into a concrete English visual shot specification.
Write ONLY English. Never leave a Turkish word; translate every noun and verb EXCEPT locked proper names.
PROPER NAME LOCK: Never idiomatically mistranslate proper names, titles, nicknames or registered continuity identity names.
For example, keep "Deli Marangoz" or "the carpenter Deli Marangoz" (NEVER translate it as "Mad Hatter"); keep "Diyavol Pasa" or "Captain Diyavol Pasa" (NEVER "Devil Pasha"); keep "Suleyman Reis", "Galata", "AMAT". When `proper_name_lock` is provided, use the locked proper name or its English continuity description faithfully.
ozne: the main subject as a concrete noun phrase grounded in continuity species/description if provided.
hedef: what the action is directed at, as a concrete noun phrase, or "" if nothing.
eylem: what the subject does, a vivid physical verb phrase in present simple, third person.
baslangic: 25 to 60 words concrete visual staging of the OPENING frame: subject posture, exact spatial position in the environment, foreground/background elements, lighting mood, and any explicit colors, hex codes (e.g. #0F1115) or graphic/wireframe descriptors stated in soz. Never write a 2-word stub.
bitis: 15 to 40 words concrete visual staging of the CLOSING frame if state changes, or "" if static.
ses: the sound event in English, or "" if the card has none.
staging: exact spatial placement of subjects and props in frame (e.g. "kitten crouched low in foreground left, mouse darting across mossy roots on right"), or "".
gaze_direction: physical facing/gaze direction (e.g. "viewed from side-profile facing right", "seen from behind"), or "".
lighting: light quality and direction (e.g. "dappled moonlight filtering through dense pine canopy"), or "".
relative_scale: real-world size relation when multiple subjects/props appear (e.g. "small palm-sized kitten towering over tiny field mouse"), or "".
camera_size: shot scale matching the beat (e.g. "Wide shot", "Medium shot", "Medium close-up", "Close-up", "Extreme wide shot"), or "".
camera_angle: camera angle (e.g. "eye level", "low angle", "high angle"), or "".
camera_move: single camera movement matching plan_turu (e.g. "locked-off static frame", "slow dolly in", "tracking shot"), or "".
Keep explicit visual/graphic design descriptors from soz. If a Turkish field is empty, leave the matching English field empty.
Return only the JSON."""

EN_SEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": list(EN_ANAHTARLARI) + list(EN_GORSEL_ANAHTARLARI),
    "properties": {k: {"type": "string"} for k in (*EN_ANAHTARLARI, *EN_GORSEL_ANAHTARLARI)},
}


class YorumHatasi(Exception):
    """Yorumlama basarisiz: ag, HTTP, JSON ya da sema hatasi."""


def _model(model=None):
    return model or _ortak.ayarlar().get("niyet_modeli")


def hikaye_uc():
    """hikaye_modeli BYOK ('openai_uyumlu') seciliyse ve FF_PROMPT_* hazirsa UcAyari, degilse None."""
    secili = str(_ortak.ayarlar().get("hikaye_modeli") or "").strip()
    if secili != _prompt_saglayici.BYOK_ID:
        return None
    return _prompt_saglayici.ayar()


def hikaye_modeli(model=None):
    """Hikaye yazimi modeli (sinopsis, senaryo, sahne ayrintisi, sureklilik): ayar hikaye_modeli > niyet_modeli."""
    if model:
        return model
    secili = str(_ortak.ayarlar().get("hikaye_modeli") or "").strip()
    if not secili:
        return _model()
    if secili == _prompt_saglayici.BYOK_ID:
        try:
            uc = _prompt_saglayici.ayar()
        except _prompt_saglayici.SaglayiciHatasi:
            return _model()
        return uc.model if uc else _model()
    return secili


def hikaye_sohbet(govde, timeout=None, film=""):
    """Hikaye zinciri sohbet cagrisi: hikaye_modeli BYOK ise _prompt_saglayici, degilse yerel MLX-Serve."""
    if isinstance(govde, dict) and _google_bulut.secim_mi(govde.get("model")):
        return _google_bulut.sohbet(govde, govde["model"], is_turu="hikaye", film=_bulut_kullanim.aktif_film(film))
    uc = hikaye_uc()
    if uc is not None:
        return _prompt_saglayici.sohbet(govde, uc, is_turu="hikaye", film=_bulut_kullanim.aktif_film(film))
    return _post("/v1/chat/completions", govde, timeout=timeout)


UC_DENEME = 8          # MLX-Serve model soguk/yukleniyorken 502/503/504 ya da kopma verebilir; bekleyip yeniden dene
UC_BEKLEME_SN = 4
GECICI_HTTP = frozenset({502, 503, 504})
_bekle = time.sleep


def _gecici_ag_hatasi_mi(exc):
    """MLX-Serve soguk yukleme / gecici kopma / zaman asimi mi? (ConnectionRefusedError degil)."""
    if isinstance(exc, (http.client.RemoteDisconnected, ConnectionResetError, TimeoutError)):
        return True
    if isinstance(exc, urllib.error.URLError):
        neden = exc.reason
        if isinstance(neden, ConnectionRefusedError):
            return False
        return isinstance(neden, (http.client.RemoteDisconnected, ConnectionResetError, TimeoutError))
    return False


def _post(yol, govde, timeout=None):
    zaman_asimi = ZAMAN_ASIMI_SN if timeout is None else timeout
    hedef = govde.get("model") if isinstance(govde, dict) else None
    if yol == "/v1/unload-model" and _bulut_kip.zorunlu_mu():
        return {}  # yalniz-bulut kipinde yerel bellek durumu degistirilmez
    if _google_bulut.secim_mi(hedef) and yol == "/v1/chat/completions":
        return _google_bulut.sohbet(govde, hedef)  # google: modeli yerel MLX-Serve'e hic gitmez
    gercek_ag = urllib.request.urlopen is _mlx_istemci._ORIJINAL_URLOPEN
    adimlar = _mlx_istemci.BEKLEME_ADIMLARI[: max(0, UC_DENEME - 1)]
    veri, _ = _mlx_istemci.post_json(
        yol,
        govde,
        hedef_model=hedef,
        timeout=zaman_asimi,
        kilit=gercek_ag,
        bekleme_adimlari=adimlar,
        bosalt_acik=gercek_ag,
        urlopen_fn=urllib.request.urlopen,
        bekle_fn=_bekle,
    )
    return json.loads(veri)


def _govde(soz, mevcut):
    kullanici = soz.strip()
    if mevcut:
        kart = {k: mevcut[k] for k in (*_niyet.KART_ALANLARI, "en") if k in mevcut}
        kullanici = ("Mevcut kart:\n" + json.dumps(kart, ensure_ascii=False)
                     + "\nYonetmenin duzeltmesi: " + kullanici
                     + "\nDuzeltmeyi uygulayip kartin tamamini dondur.")
    return {
        "model": _model(), "temperature": 0, "max_tokens": MAX_TOKEN,
        "messages": [{"role": "system", "content": SISTEM}, {"role": "user", "content": kullanici}],
        "response_format": {"type": "json_schema",
                            "json_schema": {"name": SEMA_ADI, "strict": True, "schema": SEMA}},
    }


def _dogrula(alanlar):
    """Donen alanlari denetler; kart alanlari ile temiz bir sozluk doner (Call 1'de bosa `en` zorunlu degil)."""
    if not isinstance(alanlar, dict):
        raise YorumHatasi("model yaniti bir sozluk degil")
    if alanlar.get("plan_turu") not in _niyet.PLAN_TURLERI:
        raise YorumHatasi(f"model gecersiz plan_turu dondurdu: {alanlar.get('plan_turu')!r}")
    for alan in _niyet.METIN_ALANLARI:
        if not isinstance(alanlar.get(alan), str):
            raise YorumHatasi(f"model yaniti: {alan} metin olmali")
    if not isinstance(alanlar.get("kesilemez"), bool):
        raise YorumHatasi("model yaniti: kesilemez true/false olmali")
    return {k: alanlar[k] for k in _niyet.KART_ALANLARI}


def _icerik(yanit):
    return json.loads(yanit["choices"][0]["message"]["content"])


def baglam_hazirla(film, shot):
    """continuity.json'dan planin karakter (tur+tarif), mekan, saat ve nesne baglamini derler."""
    from pathlib import Path
    cont = _ortak.json_oku(Path(film) / "continuity.json", {}) or {}
    if not isinstance(cont, dict) or not isinstance(shot, dict):
        return None
    out = {}
    karakterler = {}
    for cid in shot.get("characters") or []:
        kayit = (cont.get("characters") or {}).get(cid)
        if kayit is not None:
            tarif = _ortak.sureklilik_tarifi(kayit)
            tur = kayit.get("tur", "") if isinstance(kayit, dict) else ""
            karakterler[cid] = {"tur": tur, "description": tarif} if tur else tarif
    if karakterler:
        out["characters"] = karakterler
    loc_id = shot.get("location") or ""
    if loc_id and loc_id in (cont.get("locations") or {}):
        out["location"] = {loc_id: _ortak.sureklilik_tarifi(cont["locations"][loc_id])}
    time_id = shot.get("time") or ""
    if time_id and time_id in (cont.get("time_of_day") or {}):
        out["time_of_day"] = {time_id: _ortak.sureklilik_tarifi(cont["time_of_day"][time_id])}
    nesneler = {}
    for pid in shot.get("props") or []:
        if pid in (cont.get("objects") or {}):
            nesneler[pid] = _ortak.sureklilik_tarifi(cont["objects"][pid])
    if nesneler:
        out["props"] = nesneler
    if shot.get("form_transition"):
        out["form_transition"] = shot["form_transition"]
    return out or None


_TR_ASCII = str.maketrans("çğıöşüâîûÇĞİÖŞÜÂÎÛ", "cgiosuaiuCGIOSUAIU")
_OZEL_AD_OBEK_RE = re.compile(r"\b([A-ZÇĞİÖŞÜ][a-zçğıöşüA-ZÇĞİÖŞÜ]{1,}(?:\s+[A-ZÇĞİÖŞÜ][a-zçğıöşüA-ZÇĞİÖŞÜ]{1,}){1,2})\b")

# Bilinen yanlis deyim cevirileri: (kaynak/baglam tetikleyici regex, yanlis cikti regex, hedef ad, aciklama)
_YANLIS_OZEL_AD_KURALLARI = (
    (
        re.compile(r"\b(?:deli[\s_]+marangoz)\b", re.IGNORECASE),
        re.compile(r"\b(?:the\s+)?(?:mad|crazy|insane)\s+hatter('s)?\b", re.IGNORECASE),
        "Deli Marangoz",
        "the carpenter Deli Marangoz",
    ),
    (
        re.compile(r"\b(?:deli[\s_]+marangoz)\b", re.IGNORECASE),
        re.compile(r"\b(?:the\s+)?hatter('s)?\b", re.IGNORECASE),
        "Deli Marangoz",
        "Deli Marangoz",
    ),
    (
        re.compile(r"\b(?:diyavol[\s_]+pa[sş]a|diyavol)\b", re.IGNORECASE),
        re.compile(r"\b(?:devil|satan)\s+pasha('s)?\b", re.IGNORECASE),
        "Diyavol Pasa",
        "Diyavol Pasa",
    ),
    (
        re.compile(r"\barnavut\s+kald[iı]r[iı]m\w*\b", re.IGNORECASE),
        re.compile(r"\balbanian\s+cobblestones?\b", re.IGNORECASE),
        "cobblestone street",
        "cobblestone street",
    ),
)


def _kimlik_adi_ascii(oid, tr_label=""):
    """Kimlik id'sinden veya kisa TR etiketinden ASCII ozel ad uretir (or. deli_marangoz -> Deli Marangoz)."""
    tr_temiz = str(tr_label or "").split(":")[0].split(",")[0].strip()
    if tr_temiz and 1 <= len(tr_temiz.split()) <= 4 and any(w[:1].isupper() for w in tr_temiz.split()):
        return tr_temiz.translate(_TR_ASCII)
    parcalar = [p for p in str(oid or "").strip().split("_") if p]
    if not parcalar:
        return ""
    return " ".join(p.upper() if (p.isupper() and len(p) >= 2) else p.capitalize() for p in parcalar)


def _baglam_kayitlari(baglam):
    """Hem _yorumcu.baglam_hazirla hem _prompt_zengin.girdi['kimlikler'] bicimini ortak listeye acar."""
    if not isinstance(baglam, dict):
        return []
    out = []
    # 1) characters
    chars = baglam.get("characters")
    if isinstance(chars, dict):
        for cid, val in chars.items():
            tarif = val.get("description", "") if isinstance(val, dict) else str(val or "")
            tr_val = val.get("tr", "") if isinstance(val, dict) else ""
            out.append(("character", str(cid), str(tarif).strip(), str(tr_val).strip()))
    elif isinstance(chars, list):
        for item in chars:
            if isinstance(item, dict) and item.get("id"):
                out.append(("character", str(item["id"]), str(item.get("tarif") or item.get("description") or "").strip(), str(item.get("tr") or "").strip()))
    # 2) location
    loc = baglam.get("location")
    if isinstance(loc, dict):
        if "id" in loc and ("tarif" in loc or "description" in loc):
            out.append(("location", str(loc["id"]), str(loc.get("tarif") or loc.get("description") or "").strip(), str(loc.get("tr") or "").strip()))
        else:
            for lid, val in loc.items():
                tarif = val.get("description", "") if isinstance(val, dict) else str(val or "")
                tr_val = val.get("tr", "") if isinstance(val, dict) else ""
                out.append(("location", str(lid), str(tarif).strip(), str(tr_val).strip()))
    # 3) props / objects
    for anahtar in ("props", "objects"):
        objs = baglam.get(anahtar)
        if isinstance(objs, dict):
            for oid, val in objs.items():
                tarif = val.get("description", "") if isinstance(val, dict) else str(val or "")
                tr_val = val.get("tr", "") if isinstance(val, dict) else ""
                out.append(("object", str(oid), str(tarif).strip(), str(tr_val).strip()))
        elif isinstance(objs, list):
            for item in objs:
                if isinstance(item, dict) and item.get("id"):
                    out.append(("object", str(item["id"]), str(item.get("tarif") or item.get("description") or "").strip(), str(item.get("tr") or "").strip()))
    return out


def ozel_ad_kilitleri(soz="", baglam=None):
    """LLM'e iletilecek PROPER NAME LOCK listesi: continuity kimlik adlari/tarifleri + sozdeki ozel ad obekleri."""
    kilitler = []
    gorulen = set()
    for rol, oid, tarif, tr_val in _baglam_kayitlari(baglam):
        ad = _kimlik_adi_ascii(oid, tr_val)
        if not ad:
            continue
        anahtar = ad.lower()
        if anahtar in gorulen:
            continue
        gorulen.add(anahtar)
        kayit = {"role": rol, "id": oid, "keep_name": ad}
        if tarif:
            kayit["description"] = tarif
        kilitler.append(kayit)
    for m in _OZEL_AD_OBEK_RE.finditer(str(soz or "")):
        ham = m.group(1).strip()
        ascii_ad = ham.translate(_TR_ASCII)
        anahtar = ascii_ad.lower()
        if anahtar not in gorulen:
            gorulen.add(anahtar)
            kilitler.append({"role": "proper_name", "keep_name": ascii_ad, "source": ham})
    return kilitler


def ozel_ad_duzelt(metin, soz="", baglam=None):
    """Deterministik cikti korumasi: kaynak/baglamda ozel ad varken uretilen yanlis deyim cevirilerini duzeltir.
    Donus: (duzeltilmis_metin, duzeltme_notlari)."""
    s = str(metin or "")
    if not s:
        return s, []
    baglam_parcalari = [str(soz or "")]
    for _, oid, tarif, tr_val in _baglam_kayitlari(baglam):
        baglam_parcalari.extend([oid, oid.replace("_", " "), tarif, tr_val])
    kaynak_metin = " ".join(p for p in baglam_parcalari if p).translate(_TR_ASCII)
    notlar = []
    for tetik_re, yanlis_re, kisa_ad, uzun_ad in _YANLIS_OZEL_AD_KURALLARI:
        if not tetik_re.search(kaynak_metin):
            continue
        if yanlis_re.search(kaynak_metin):
            continue  # kaynak metnin kendisinde acikca geciyorsa dokunma
        if not yanlis_re.search(s):
            continue

        def _degistir(m, _kisa=kisa_ad, _uzun=uzun_ad):
            iyelik = (m.group(1) or "") if (m.lastindex or 0) >= 1 else ""
            eslesen = m.group(0)
            once = s[:m.start()].lower().rstrip()
            if eslesen.lower().startswith("the ") and not once.endswith("carpenter"):
                hedef = _uzun
            else:
                hedef = _kisa
            return f"{hedef}{iyelik}"

        yeni = yanlis_re.sub(_degistir, s)
        if yeni != s:
            notlar.append(f"{yanlis_re.pattern} -> {kisa_ad}")
            s = yeni
    return s, notlar


def _en_govde(soz, kart, baglam=None):
    kaynak = {"soz": soz.strip(), **{k: kart[k] for k in _niyet.KART_ALANLARI}}
    if baglam:
        kaynak["continuity"] = baglam
    kilitler = ozel_ad_kilitleri(soz, baglam=baglam)
    if kilitler:
        kaynak["proper_name_lock"] = kilitler
    return {
        "model": _model(), "temperature": 0, "max_tokens": MAX_TOKEN,
        "messages": [{"role": "system", "content": EN_SISTEM},
                     {"role": "user", "content": json.dumps(kaynak, ensure_ascii=False)}],
        "response_format": {"type": "json_schema",
                            "json_schema": {"name": EN_SEMA_ADI, "strict": True, "schema": EN_SEMA}},
    }


def _ozel_adlar(soz, baglam=None):
    """Yonetmenin cumlesinde buyuk harfle baslayan sozcukler ve kilitli kimlik adlari: ceviride kalabilir."""
    adlar = {w for w in re.findall(r"[^\W\d_]+", str(soz or "")) if w[:1].isupper()}
    for k in ozel_ad_kilitleri(soz, baglam=baglam):
        for alan in ("keep_name", "source"):
            for w in re.findall(r"[^\W\d_]+", str(k.get(alan) or "")):
                if w[:1].isupper():
                    adlar.add(w)
                    adlar.add(w.translate(_TR_ASCII))
    return adlar


def _turkce_kalan(metin, adlar):
    """Turkce harf tasiyan ya da yaygin ASCII Turkce olan ve ozel ad olmayan sozcukler."""
    kalan = []
    for w in re.findall(r"[^\W\d_]+", metin):
        if w in adlar:
            continue
        if (TURKCE_HARF & set(w)) or (w.lower() in ASCII_TURKCE):
            kalan.append(w)
    return kalan


def _ingilizce(soz, kart, gonder, baglam=None):
    """Kartin `en` sozlugunu ayri ceviri cagrisiyla kurar; Turkce sozcuk kalirsa YorumHatasi."""
    try:
        en = _icerik(gonder(_en_govde(soz, kart, baglam=baglam)))
    except _mlx_istemci.MlxHatasi as e:
        raise YorumHatasi(f"{e.mesaj} {KART_IPUCU}") from e
    except (urllib.error.URLError, OSError) as e:
        raise YorumHatasi(f"ceviri cagrisi basarisiz ({e}). {KART_IPUCU}") from e
    except (KeyError, IndexError, TypeError, ValueError) as e:
        raise YorumHatasi(f"ceviri yaniti okunamadi ({e}). {KART_IPUCU}") from e
    if not isinstance(en, dict) or any(not isinstance(en.get(k), str) for k in EN_ANAHTARLARI):
        raise YorumHatasi(f"ceviri yaniti eksik: {', '.join(EN_ANAHTARLARI)} metin olmali")
    # Deterministik ozel ad korumasi: bilinen yanlis deyim cevirilerini ("Mad Hatter" -> "Deli Marangoz") duzelt
    duz_en = dict(en)
    for k in (*EN_ANAHTARLARI, *EN_GORSEL_ANAHTARLARI):
        if isinstance(duz_en.get(k), str) and duz_en[k].strip():
            duz_en[k], _ = ozel_ad_duzelt(duz_en[k], soz=soz, baglam=baglam)
    adlar = _ozel_adlar(soz, baglam=baglam)
    kontrol_alanlari = list(EN_ANAHTARLARI) + [k for k in EN_GORSEL_ANAHTARLARI if isinstance(duz_en.get(k), str) and duz_en.get(k).strip()]
    turkce = {k: _turkce_kalan(duz_en[k], adlar) for k in kontrol_alanlari}
    turkce = {k: v for k, v in turkce.items() if v}
    if turkce:
        ayrinti = "; ".join(f"{k}: {' '.join(v)}" for k, v in turkce.items())
        raise YorumHatasi(f"Ingilizce alanlarda Turkce kaldi ({ayrinti}); tekrar deneyin ya da karti "
                          "--kart <kart.json> ile elle verin")
    if str(duz_en.get("baslangic") or "").strip().lower().rstrip(".") in ("establish the place and the scale", "establish the scene"):
        raise YorumHatasi("model yer tutucu baslangic dondurdu ('establish the place and the scale')")
    sonuc = {k: duz_en[k].strip() for k in EN_ANAHTARLARI}
    for k in EN_GORSEL_ANAHTARLARI:
        if isinstance(duz_en.get(k), str) and duz_en[k].strip():
            sonuc[k] = duz_en[k].strip()
    return sonuc


def yorumla(soz, mevcut=None, gonder=None, baglam=None):
    """Yonetmenin sozunu kart alanlarina cevirir. `gonder(govde) -> dict` test icin enjekte edilir."""
    if not isinstance(soz, str) or not soz.strip():
        raise YorumHatasi("soz bos: yorumlanacak bir cumle verin")
    gonder = gonder or (lambda govde: _post("/v1/chat/completions", govde))
    try:
        yanit = gonder(_govde(soz, mevcut))
    except _mlx_istemci.MlxHatasi as e:
        raise YorumHatasi(f"{e.mesaj} {KART_IPUCU}") from e
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise YorumHatasi(f"model cagrisi basarisiz ({e}). {KART_IPUCU}") from e
    try:
        alanlar = _icerik(yanit)
    except (KeyError, IndexError, TypeError, ValueError) as e:
        raise YorumHatasi(f"model yaniti okunamadi ({e}). {KART_IPUCU}") from e
    kart = _dogrula(alanlar)
    return {**kart, "en": _ingilizce(soz, kart, gonder, baglam=baglam)}


def bosalt(model=None):
    """Modeli bellekten bosaltir (POST /v1/unload-model); hata yutulur, uyari basilir."""
    hedef = _model(model)
    if not _mlx_istemci.model_bosalt(hedef, urlopen_fn=urllib.request.urlopen):
        print(f"UYARI: model bosaltilamadi ({hedef})", file=sys.stderr)


def hikaye_bosalt(model=None):
    """Yerel hikaye modelini bellekten bosaltir; BYOK seciliyse MLX-Serve'e dokunmaz."""
    try:
        if not model and hikaye_uc() is not None:
            return
    except _prompt_saglayici.SaglayiciHatasi:
        return
    bosalt(hikaye_modeli(model))

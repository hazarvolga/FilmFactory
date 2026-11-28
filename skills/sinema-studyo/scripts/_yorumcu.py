#!/usr/bin/env python3
"""sinema-studyo yorumlayici (2.6.0): yonetmenin Turkce cumlesini yerel dil modeliyle niyet karti alanlarina cevirir.

MLX-Serve'e (OpenAI uyumlu) tek istek atar: sicaklik 0, `json_schema`. Soru uretmez; eksik soru ve iki kare
karari tarif defterindendir (`_tarif`). Tum hatalar (ag, HTTP, JSON, sema) `YorumHatasi` olur.
`yorumla` modeli bosaltmaz; cagiran is bitince `bosalt()` calistirir.
"""
import json
import time
import re
import sys
import urllib.error
import urllib.request

import _niyet
import _ortak

ZAMAN_ASIMI_SN = 120
MAX_TOKEN = 700
SEMA_ADI = "niyet_karti"
EN_SEMA_ADI = "niyet_ingilizce"
EN_ANAHTARLARI = ("ozne", "hedef", "eylem", "baslangic", "bitis", "ses")
TURKCE_HARF = set("çğıöşüÇĞİÖŞÜ")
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
3. baslangic ve bitis: ilk ve son karede ne gorunur, birer kisa Turkce cumle.
4. ses_olayi: asil ana bagli tek ses, Turkce. Yonetmen soylemediyse "".
5. kesilemez: kurgu asil ani kesemez ise true (darbe ve zirve icin true).
6. en: yukaridaki alanlarin kisa Ingilizce karsiliklari: ozne, hedef, eylem, baslangic, bitis, ses.
   Yalniz kisa ad ve eylem obegi yaz, cumle kurma, kamera ya da stil terimi ekleme.
   Yonetmenin soylemedigi sesi yazma; ses yoksa "".
7. Soru uretme. Yonetmenin soylemedigi ayrinti uydurma; bilmedigin alani bos birak.
Yalniz istenen JSON'u dondur."""

_METIN = {"type": "string"}
SEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["plan_turu", "asil_an", "baslangic", "bitis", "ses_olayi", "kesilemez", "en"],
    "properties": {
        "plan_turu": {"type": "string", "enum": list(_niyet.PLAN_TURLERI)},
        "asil_an": _METIN,
        "baslangic": _METIN,
        "bitis": _METIN,
        "ses_olayi": _METIN,
        "kesilemez": {"type": "boolean"},
        "en": {
            "type": "object",
            "additionalProperties": False,
            "required": ["ozne", "hedef", "eylem", "baslangic", "bitis", "ses"],
            "properties": {k: _METIN for k in ("ozne", "hedef", "eylem", "baslangic", "bitis", "ses")},
        },
    },
}


# Ingilizce alanlar ayri bir ceviri cagrisiyla uretilir: tek cagrida model `en`'i sik sik Turkce birakti
# (2026-11-26 kabul denemesi: "Kahve / Yukseliyor / Fincan"); harf denetimi tek basina "Fincan"i yakalayamaz.
EN_SISTEM = """You turn a Turkish film shot card into short English phrases for an image and video prompt.
Write ONLY English. Never leave a Turkish word; translate every noun and verb.
ozne: the main subject as a short noun phrase (e.g. "a steaming coffee cup", "the old wooden door").
hedef: what the action is directed at, as a short noun phrase, or "" if nothing.
eylem: what the subject does, a verb phrase in present simple, third person (e.g. "slams shut in the wind").
baslangic: what the first frame shows, preserving explicit colors, hex codes (e.g. #0F1115), key subject details, and graphic/wireframe/isometric descriptors if the director stated them in soz.
bitis: what the last frame shows, a short noun phrase preserving explicit visual details.
ses: the sound event in English, or "" if the card has none.
No invented camera words. Keep explicit visual/graphic design descriptors from soz. If a Turkish field is empty, leave the English one empty.
Return only the JSON."""

EN_SEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": list(EN_ANAHTARLARI),
    "properties": {k: {"type": "string"} for k in EN_ANAHTARLARI},
}


class YorumHatasi(Exception):
    """Yorumlama basarisiz: ag, HTTP, JSON ya da sema hatasi."""


def _model(model=None):
    return model or _ortak.ayarlar().get("niyet_modeli")


UC_DENEME = 8          # MLX-Serve model soguk/yukleniyorken ilk istege 503 verir (28.11.2026 uctan uca test); bekleyip yeniden dene
UC_BEKLEME_SN = 4
_bekle = time.sleep


def _post(yol, govde):
    istek = urllib.request.Request(
        _ortak.mlx_url() + yol, json.dumps(govde).encode("utf-8"), {"Content-Type": "application/json"})
    for deneme in range(UC_DENEME):
        try:
            with urllib.request.urlopen(istek, timeout=ZAMAN_ASIMI_SN) as r:
                return json.load(r)
        except urllib.error.HTTPError as exc:
            if exc.code != 503 or deneme == UC_DENEME - 1:
                raise
            _bekle(UC_BEKLEME_SN)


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
    """Donen alanlari denetler; kart alanlari ve `en` sozlugu ile temiz bir sozluk doner."""
    if not isinstance(alanlar, dict):
        raise YorumHatasi("model yaniti bir sozluk degil")
    if alanlar.get("plan_turu") not in _niyet.PLAN_TURLERI:
        raise YorumHatasi(f"model gecersiz plan_turu dondurdu: {alanlar.get('plan_turu')!r}")
    for alan in _niyet.METIN_ALANLARI:
        if not isinstance(alanlar.get(alan), str):
            raise YorumHatasi(f"model yaniti: {alan} metin olmali")
    if not isinstance(alanlar.get("kesilemez"), bool):
        raise YorumHatasi("model yaniti: kesilemez true/false olmali")
    if not isinstance(alanlar.get("en"), dict):
        raise YorumHatasi("model yaniti: en sozluk olmali")
    return {k: alanlar[k] for k in (*_niyet.KART_ALANLARI, "en")}


def _icerik(yanit):
    return json.loads(yanit["choices"][0]["message"]["content"])


def _en_govde(soz, kart):
    kaynak = {"soz": soz.strip(), **{k: kart[k] for k in _niyet.KART_ALANLARI}}
    return {
        "model": _model(), "temperature": 0, "max_tokens": MAX_TOKEN,
        "messages": [{"role": "system", "content": EN_SISTEM},
                     {"role": "user", "content": json.dumps(kaynak, ensure_ascii=False)}],
        "response_format": {"type": "json_schema",
                            "json_schema": {"name": EN_SEMA_ADI, "strict": True, "schema": EN_SEMA}},
    }


def _ozel_adlar(soz):
    """Yonetmenin cumlesinde buyuk harfle baslayan sozcukler (Suleyman, Kasimpasa): ceviride kalabilir."""
    return {w for w in re.findall(r"[^\W\d_]+", soz) if w[:1].isupper()}


def _turkce_kalan(metin, adlar):
    """Turkce harf tasiyan ve ozel ad olmayan sozcukler."""
    return [w for w in re.findall(r"[^\W\d_]+", metin) if TURKCE_HARF & set(w) and w not in adlar]


def _ingilizce(soz, kart, gonder):
    """Kartin `en` sozlugunu ayri ceviri cagrisiyla kurar; Turkce harf kalirsa YorumHatasi."""
    try:
        en = _icerik(gonder(_en_govde(soz, kart)))
    except (urllib.error.URLError, OSError) as e:
        raise YorumHatasi(f"ceviri cagrisi basarisiz ({e}). {KART_IPUCU}") from e
    except (KeyError, IndexError, TypeError, ValueError) as e:
        raise YorumHatasi(f"ceviri yaniti okunamadi ({e}). {KART_IPUCU}") from e
    if not isinstance(en, dict) or any(not isinstance(en.get(k), str) for k in EN_ANAHTARLARI):
        raise YorumHatasi(f"ceviri yaniti eksik: {', '.join(EN_ANAHTARLARI)} metin olmali")
    adlar = _ozel_adlar(soz)
    turkce = {k: _turkce_kalan(en[k], adlar) for k in EN_ANAHTARLARI}
    turkce = {k: v for k, v in turkce.items() if v}
    if turkce:
        ayrinti = "; ".join(f"{k}: {' '.join(v)}" for k, v in turkce.items())
        raise YorumHatasi(f"Ingilizce alanlarda Turkce kaldi ({ayrinti}); tekrar deneyin ya da karti "
                          "--kart <kart.json> ile elle verin")
    return {k: en[k].strip() for k in EN_ANAHTARLARI}


def yorumla(soz, mevcut=None, gonder=None):
    """Yonetmenin sozunu kart alanlarina cevirir. `gonder(govde) -> dict` test icin enjekte edilir."""
    if not isinstance(soz, str) or not soz.strip():
        raise YorumHatasi("soz bos: yorumlanacak bir cumle verin")
    gonder = gonder or (lambda govde: _post("/v1/chat/completions", govde))
    try:
        yanit = gonder(_govde(soz, mevcut))
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise YorumHatasi(f"model cagrisi basarisiz ({e}). {KART_IPUCU}") from e
    try:
        alanlar = _icerik(yanit)
    except (KeyError, IndexError, TypeError, ValueError) as e:
        raise YorumHatasi(f"model yaniti okunamadi ({e}). {KART_IPUCU}") from e
    kart = _dogrula(alanlar)
    return {**kart, "en": _ingilizce(soz, kart, gonder)}


def bosalt(model=None):
    """Modeli bellekten bosaltir (POST /v1/unload-model); hata yutulur, uyari basilir."""
    try:
        _post("/v1/unload-model", {"model": _model(model)})
    except (urllib.error.URLError, OSError, ValueError) as e:
        print(f"UYARI: model bosaltilamadi ({e})", file=sys.stderr)

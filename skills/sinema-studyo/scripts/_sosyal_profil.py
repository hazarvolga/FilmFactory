"""Sosyal medya profilleri (F20): Yayin hedefi -> en-boy, cozunurluk, sure, kanca, guvenli alan. TEK KAYNAK tablo.

Sayilar YUMUSAK varsayilandir: asilinca yalniz uyari uretilir, hicbir sey engellenmez. Platform kurallari sik degisir;
`dogrulandi` yalniz resmi bir sayfadan teyit edilen satirlarda True'dur, digerleri ucuncu taraf kaynaklara dayanir.
Bu modul dosyaya dokunmaz ve agir bagimlilik icermez (yalniz _ortak.KARE_BOYUT).

Acik API:
  SOSYAL_PROFILLER            hedef -> profil sozlugu ("" anahtari: hedefsiz Sosyal medya varsayilani)
  profil_bul(hedef)           bilinmeyen/bos hedefte varsayilan profil (kopya)
  tablo()                     UI icin sirali liste (kopya)
  sade(metin)                 hedef adi normalizasyonu
"""
import re

import _ortak

DOGRULAMA_TARIHI = "2026-11-30"
_DIKEY = "9:16"
_KARE_W, _KARE_H = _ortak.KARE_BOYUT[_DIKEY]
# gui/backend/readers/_core.py ASPECT_SPECS['9:16'] ile ayni (gui testi esitligi denetler)
MASTER_RES_9_16 = "2160x3840"          # DaVinci icin temiz 4K master (LOOK=0)
PREVIEW_RES_9_16 = "1080x1920"
KEYFRAME_RES_9_16 = f"{_KARE_W}x{_KARE_H}"
TESLIM_RES_9_16 = "1080x1920"          # platformlarin istedigi yayin cozunurlugu (4K master bundan uretilir)

# dikey-9-16 paketinin GUVENLI_ALAN metninden (ustten 160, alttan 440, yanlardan 80, sagda 120x720 eylem sutunu; 1080x1920) kesirler.
GUVENLI_ALAN = {"ust": 0.083, "alt": 0.229, "yan": 0.074, "sag_eylem_genislik": 0.111, "sag_eylem_yukseklik": 0.375,
                "kaynak": "dikey-9-16 paketi (platform bazinda teyit edilmedi)"}


def _p(hedef, max_sure, limit, kanca, varsayilan, dogrulandi, kaynak, not_):
    return {"hedef": hedef, "aspect": _DIKEY, "master_res": MASTER_RES_9_16, "preview_res": PREVIEW_RES_9_16,
            "keyframe_res": KEYFRAME_RES_9_16, "teslim_res": TESLIM_RES_9_16,
            "max_sure_sn": max_sure, "platform_limit_sn": limit, "kanca_sn": kanca, "varsayilan_sure_sn": varsayilan,
            "guvenli_alan": dict(GUVENLI_ALAN), "fps": 30, "fps_notu": "30 fps onerilir (en az 24); film 24 fps uretilir, teslimde 30'a cevrilebilir",
            "dogrulandi": dogrulandi, "dogrulama_tarihi": DOGRULAMA_TARIHI, "kaynak": kaynak, "dogrulama_notu": not_}


SOSYAL_PROFILLER = {
    "": _p("", 60, None, 3, 30, False, "genel varsayilan (hedef secilmedi)",
           "Platform secilmedi: kisa dikey icin muhafazakar degerler (en cok 60 sn, ilk 3 sn kanca)."),
    "Instagram Reels": _p("Instagram Reels", 90, 180, 3, 30, False,
                          "ucuncu taraf rehberler (influencermarketinghub, socialpilot, metricool); resmi Meta sayfasi dogrulanamadi",
                          "Uygulama ici 3 dk, yukleme 20 dk'ya kadar bildiriliyor (kaynaklar celisiyor); 3 dk ustu yeni kitleye onerilmiyor. "
                          "En iyi erisim 7-30 sn. 1080x1920, 9:16."),
    "YouTube Shorts": _p("YouTube Shorts", 60, 180, 3, 30, True,
                         "support.google.com/youtube/answer/15424877 (resmi; 15.10.2024 sonrasi kare/dikey en fazla 3 dk Shorts sayilir)",
                         "Resmi sinir 3 dk (kare ya da dikey). 60 sn onerilen yumusak ust sinirdir (kisa Shorts daha iyi tutunur)."),
    "TikTok": _p("TikTok", 60, 600, 3, 30, False,
                 "ucuncu taraf haberler (metricool, androidauthority, searchengineland); resmi TikTok yardim sayfasi dogrulanamadi",
                 "Uygulama ici kayit 10 dk; 60 dk yukleme bazi kullanicilarda deneme asamasinda. 60 sn altini oneririz."),
    "X": _p("X", 140, 140, 3, 30, False,
            "ucuncu taraf rehberler (routenote, adaptlypost, postfa.st); X yardim merkezi dogrulanamadi",
            "Premium olmayan hesap icin 140 sn / 512 MB yaygin bildirim (bazi raporlar daha uzun deniyor). "
            "1:3 ile 3:1 arasi oran kabul; 9:16 (1080x1920) destekli."),
    "LinkedIn": _p("LinkedIn", 90, 600, 5, 45, False,
                   "ucuncu taraf rehberler (kapwing, brandwatch, dashsocial); LinkedIn yardim sayfasinda uzunluk degeri gorulmedi",
                   "Yerel video masaustunde 15 dk, mobilde 10 dk bildiriliyor; dikey 9:16 yuklenebilir ama akista kirpilabilir "
                   "(uzun akis kirpmasi bildirildi). Dikey icin 30-90 sn onerilir."),
}


def sade(metin):
    """Kucuk harf, Turkce karaktersiz, bosluklar tekil, noktalama yok."""
    s = str(metin or "").translate(_ortak._TR_ASCII).lower()
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", s)).strip()


_ANAHTAR = {sade(k): k for k in SOSYAL_PROFILLER if k}
_ANAHTAR.update({"reels": "Instagram Reels", "instagram": "Instagram Reels", "shorts": "YouTube Shorts",
                 "youtube": "YouTube Shorts", "twitter": "X"})


def hedef_adi(hedef):
    """Serbest yazilmis yayin hedefini tablo anahtarina cevirir; taninmazsa ''."""
    return _ANAHTAR.get(sade(hedef), "")


def profil_bul(hedef):
    """Yayin hedefine gore profil kopyasi; bos ya da bilinmeyen hedefte hedefsiz varsayilan."""
    p = SOSYAL_PROFILLER[hedef_adi(hedef)]
    return {**p, "guvenli_alan": dict(p["guvenli_alan"])}


def tablo():
    """UI icin: once varsayilan, sonra platformlar (kopya)."""
    return [profil_bul(k) for k in SOSYAL_PROFILLER]

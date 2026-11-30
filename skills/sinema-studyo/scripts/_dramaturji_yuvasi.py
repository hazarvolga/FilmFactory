#!/usr/bin/env python3
"""sinema-studyo dramaturji yuvasi (Faz 5, B16): takilabilir senaryo kural paketleri.

Kaynak bilgi references/kutuphane/14-film-ve-reklam-senaryo-yazimi.md dosyasindan elle damitilip
asagidaki PAKETLER sozlugune gomuldu; calisma zamaninda o dosya YUKLENMEZ (B15 karari).

Bir paket = {id, ad, tur, surum, aciklama, kurallar, prompt, dahil}. Yeni paket eklemek icin PAKETLER'e
bir sozluk yazmak ve (gerekirse) KURALLAR'a bir lint fonksiyonu eklemek yeter.

Senaryo verisi (02_senaryo/senaryo.json) uzerinde okunan alanlar:
  dramaturji_paket   paket kimligi ya da listesi (secilmediyse hicbir sey degismez)
  dramaturji_ayar    {hedef_sure_sn, marka, cta, format, altyazi, guvenli_alan, ai_kullanimi,
                      ai_etiket_onay, telif_onay}  hepsi yonetmen beyanidir

Tum bulgular UYARIDIR (engellemez). AI/telif kapisi hicbir sey otomatik gecmez: onay alanlari yalniz
yonetmenin elle yazdigi beyandir; bu modul onlari asla yazmaz. h3_lisans_kabul ve --kapi-atla ile ilgisi yoktur.
"""
import re

KELIME_SN_TAVAN = 2.8      # dis ses tavani: sn basina kelime (sicak ~2.2, enerjik ~3.0)
SURE_TOLERANS = 0.10       # hedef sureden +-%10 sapma
KANCA_SN = 5               # ABCD: marka ve kanca ilk 5 saniyede
DIKEY_KANCA_SN = 6
DIKEY_MAX_SN = 60
GUVENLI_ALAN = "ustten 160 px, alttan 440 px, yanlardan 80 px, sagda 120x720 px eylem sutunu bos"
CTA_RE = re.compile(r"\b(cta|cagri|ara|indir|al|satin|ziyaret|kesfet|dene|katil|kaydol|incele)\b|www\.|\.com|\.com\.tr", re.I)


# ---------------------------------------------------------------- yardimcilar
def _sahneler(veri):
    return [s for s in (veri.get("sahneler") or []) if isinstance(s, dict)]


def _ayar(veri):
    a = veri.get("dramaturji_ayar")
    return a if isinstance(a, dict) else {}


def _sure(s):
    try:
        return float(s.get("sure_sn") or 0)
    except (TypeError, ValueError):
        return 0.0


def _kelime(metin):
    return len(re.findall(r"\w+", str(metin or ""), re.UNICODE))


def _sahne_kelime(s):
    return sum(_kelime(r.get("soz")) for r in (s.get("replik") or []) if isinstance(r, dict))


def _no(s):
    return s.get("no", s.get("id", "?"))


def _metin(s):
    ses = s.get("ses") if isinstance(s.get("ses"), dict) else {}
    parca = [s.get("baslik"), s.get("ozet"), s.get("olay"), *ses.values(), *(s.get("nesneler") or [])]
    parca += [r.get("soz") for r in (s.get("replik") or []) if isinstance(r, dict)]
    return " ".join(str(p) for p in parca if p).lower()


# ---------------------------------------------------------------- kurallar (her biri list[str] doner)
def _film_yapi(veri):
    sh = _sahneler(veri)
    if not sh:
        return []
    uyari = []
    if len(sh) < 3:
        uyari.append(f"FILM_YAPI_KISA: {len(sh)} sahne var; uc perde (kurulum, catisma, doruk) icin en az 3 sahne gerekir")
    toplam = sum(_sure(s) for s in sh)
    ilk = sh[:max(1, round(len(sh) / 4))]
    if toplam and len(sh) >= 4 and sum(_sure(s) for s in ilk) / toplam > 0.40:
        uyari.append("FILM_PERDE1_UZUN: ilk perde (ilk ceyrek sahne) toplam surenin %40'ini asiyor; kurulum cok uzun")
    return uyari


def _film_diyalog(veri):
    uyari = []
    for s in _sahneler(veri):
        for r in s.get("replik") or []:
            if isinstance(r, dict) and _kelime(r.get("soz")) > 30:
                uyari.append(f"FILM_DIYALOG_UZUN: sahne {_no(s)} {r.get('kim', '?')} replikleri 30 kelimeyi asiyor; "
                             "alt metin yerine acik anlatim riski, kisalt ya da goruntuye dok")
    return uyari


def _reklam_sure_kelime(veri):
    uyari = []
    sh = _sahneler(veri)
    for s in sh:
        sure, kel = _sure(s), _sahne_kelime(s)
        if sure > 0 and kel > sure * KELIME_SN_TAVAN:
            uyari.append(f"REKLAM_SURE_KELIME: sahne {_no(s)} {kel} kelime, {sure:g} sn icin tavan "
                         f"{int(sure * KELIME_SN_TAVAN)} kelime (sn basina {KELIME_SN_TAVAN}); dis ses sigmaz")
    hedef = _ayar(veri).get("hedef_sure_sn")
    toplam = sum(_sure(s) for s in sh)
    if isinstance(hedef, (int, float)) and hedef > 0 and toplam:
        if abs(toplam - hedef) > hedef * SURE_TOLERANS:
            uyari.append(f"REKLAM_SURE_TOPLAM: sahne sureleri toplami {toplam:g} sn, hedef {hedef:g} sn (+-%10 asildi)")
        kel = sum(_sahne_kelime(s) for s in sh)
        if kel > hedef * KELIME_SN_TAVAN:
            uyari.append(f"REKLAM_SURE_KELIME: toplam {kel} kelime, {hedef:g} sn icin tavan {int(hedef * KELIME_SN_TAVAN)} kelime")
    return uyari


def _reklam_iki_sutun(veri):
    uyari = []
    for s in _sahneler(veri):
        gorsel = str(s.get("olay") or s.get("ozet") or "").strip()
        ses = s.get("ses") if isinstance(s.get("ses"), dict) else {}
        isitsel = bool(s.get("replik")) or any(str(v or "").strip() for v in ses.values())
        if not gorsel:
            uyari.append(f"REKLAM_IKI_SUTUN: sahne {_no(s)} gorsel sutun (olay) bos")
        if not isitsel:
            uyari.append(f"REKLAM_IKI_SUTUN: sahne {_no(s)} isitsel sutun (replik/ses) bos")
        if not _sure(s):
            uyari.append(f"REKLAM_IKI_SUTUN: sahne {_no(s)} zaman kodu (sure_sn) yok")
    return uyari


def _reklam_abcd(veri):
    sh = _sahneler(veri)
    if not sh:
        return []
    ayar, eksik = _ayar(veri), []
    ilk = sh[0]
    if not str(ilk.get("olay") or ilk.get("ozet") or "").strip() or _sure(ilk) > KANCA_SN * 2:
        eksik.append("A (Attention): ilk sahne kanca degil (bos ya da cok uzun)")
    marka = str(ayar.get("marka") or "").strip().lower()
    gecen, bulundu = 0.0, False
    for s in sh:
        if gecen >= KANCA_SN and gecen > 0:
            break
        if marka and marka in _metin(s):
            bulundu = True
            break
        gecen += _sure(s) or KANCA_SN
    if not bulundu:
        eksik.append(f"B (Branding): marka{'' if marka else ' (dramaturji_ayar.marka tanimsiz)'} ilk {KANCA_SN} sn icinde gorunmuyor/duyulmuyor")
    if not any(s.get("karakterler") for s in sh):
        eksik.append("C (Connection): hicbir sahnede insan/karakter yok")
    son = sh[-1]
    cta = str(ayar.get("cta") or "").strip()
    if not (cta or CTA_RE.search(_metin(son))):
        eksik.append("D (Direction): son sahnede eylem cagrisi (CTA) yok")
    return [f"REKLAM_ABCD_EKSIK: {e}" for e in eksik]


def _dikey(veri):
    sh = _sahneler(veri)
    ayar, uyari = _ayar(veri), []
    fmt = str(ayar.get("format") or "").strip()
    if fmt and fmt != "9:16":
        uyari.append(f"DIKEY_ORAN: format {fmt}; bu paket 9:16 dikey icindir")
    if sh and _sure(sh[0]) > DIKEY_KANCA_SN:
        uyari.append(f"DIKEY_KANCA: ilk sahne {_sure(sh[0]):g} sn; deger onerisi ilk 3, kanca {DIKEY_KANCA_SN} sn icinde oturmali")
    toplam = sum(_sure(s) for s in sh)
    if toplam > DIKEY_MAX_SN:
        uyari.append(f"DIKEY_SURE: toplam {toplam:g} sn; dikey formatta 15-30 sn onerilir (>{DIKEY_MAX_SN} sn uzun)")
    if any(s.get("replik") for s in sh) and ayar.get("altyazi") is not True:
        uyari.append("DIKEY_ALTYAZI: replik var ama altyazi beyan edilmedi; izleyici cogu zaman sessiz baslatir")
    if ayar.get("guvenli_alan") is not True:
        uyari.append(f"DIKEY_GUVENLI_ALAN: yazi/logo guvenli alana beyan edilmedi ({GUVENLI_ALAN})")
    return uyari


def _ai_seffaflik(veri):
    """AI beyani/telif kapisi. Hicbir sey otomatik gecmez: beyan yoksa uyari, varsa yalniz yonetmen alani okunur."""
    ayar = _ayar(veri)
    ai = ayar.get("ai_kullanimi")
    if ai is None:
        return ["AI_BEYAN_YOK: yapay zeka kullanimi beyan edilmedi (dramaturji_ayar.ai_kullanimi); yonetmen evet/hayir demeli"]
    uyari = []
    if ai is True and ayar.get("ai_etiket_onay") is not True:
        uyari.append("AI_ETIKET_ONAYSIZ: AI kullanildi; izleyiciye gorunur 'yapay zeka ile uretildi' etiketi yonetmence onaylanmadi")
    if ai is True and ayar.get("telif_onay") is not True:
        uyari.append("AI_TELIF_ONAYSIZ: AI ciktilarinin telif/lisans durumu yonetmence onaylanmadi (insan yazarlik katkisi, model sartlari)")
    return uyari


KURALLAR = {
    "film-yapi": _film_yapi,
    "film-diyalog": _film_diyalog,
    "reklam-sure-kelime": _reklam_sure_kelime,
    "reklam-iki-sutun": _reklam_iki_sutun,
    "reklam-abcd": _reklam_abcd,
    "dikey-9-16": _dikey,
    "ai-seffaflik": _ai_seffaflik,
}

PAKETLER = {
    "film-3-perde": {
        "id": "film-3-perde", "ad": "Film: uc perde ve diyalog alt metni", "tur": "film", "surum": "1.0",
        "aciklama": "Uc perdeli yapi dengesi, kisa ve alt metinli replikler.",
        "kurallar": ["film-yapi", "film-diyalog"], "dahil": [],
        "prompt": "Dramaturji: uc perdeli yapi (kurulum, catisma, doruk) dengesini koru; repliklerde duyguyu acikca soyletme, alt metin kullan; "
                  "her sahne bir deger degisimi tasisin.",
    },
    "reklam-av": {
        "id": "reklam-av", "ad": "Reklam: iki sutunlu AV, ABCD, saniye-kelime", "tur": "reklam", "surum": "1.0",
        "aciklama": "Gorsel/isitsel sutun, zaman kodu, sn basina en cok 2.8 kelime, ABCD (kanca, marka, baglanti, cagri), AI beyan kapisi.",
        "kurallar": ["reklam-sure-kelime", "reklam-iki-sutun", "reklam-abcd"], "dahil": ["ai-seffaflik"],
        "prompt": "Reklam modu: her sahne iki sutun yazilir (gorsel = olay, isitsel = replik/ses) ve zaman kodu icin sure_sn dolu olur. "
                  "Dis ses sn basina en cok 2.8 kelime. ABCD: ilk 5 sn icinde hareketin ortasinda kanca ve marka, tek odak mesaj "
                  "insan hikayesiyle, sonda acik eylem cagrisi. Kisa surumleri (15/6 sn) bastan dusun.",
    },
    "dikey-9-16": {
        "id": "dikey-9-16", "ad": "Dikey 9:16 kurallari", "tur": "reklam", "surum": "1.0",
        "aciklama": "Ilk 3-6 sn kanca, 15-30 sn hedef, sessiz izleme icin altyazi, guvenli alan.",
        "kurallar": ["dikey-9-16"], "dahil": [],
        "prompt": "Dikey 9:16: bastan dikey tasarla (yatay kirpma degil); deger onerisi ilk 3 sn, kanca 6 sn icinde; yakin plan; "
                  "sessiz izleyiciye yuksek kontrastli altyazi; yazi ve logo platform guvenli alaninda.",
    },
    "ai-seffaflik": {
        "id": "ai-seffaflik", "ad": "AI beyani ve telif kapisi", "tur": "kapi", "surum": "1.0",
        "aciklama": "AI kullanim beyani, izleyici etiketi ve telif onayi yonetmende; hicbiri otomatik gecilmez.",
        "kurallar": ["ai-seffaflik"], "dahil": [],
        "prompt": "",
    },
}


# ---------------------------------------------------------------- acik API
def paketler():
    """Kayitli paketler (kopya), kimlik sirasiyla."""
    return [{**p, "kurallar": list(p["kurallar"]), "dahil": list(p["dahil"])} for _, p in sorted(PAKETLER.items())]


def secili(veri):
    """senaryo verisinde secili paket kimlikleri (str ya da liste kabul edilir; bilinmeyenler ayiklanir, sira korunur)."""
    ham = (veri or {}).get("dramaturji_paket")
    if isinstance(ham, str):
        ham = [x.strip() for x in ham.split(",")]
    sonuc = []
    for k in ham if isinstance(ham, list) else []:
        if isinstance(k, str) and k in PAKETLER and k not in sonuc:
            sonuc.append(k)
    return sonuc


TUR_PAKET = {"fragman": "film-3-perde", "kisa film": "film-3-perde", "belgesel": "film-3-perde", "klip": "film-3-perde",
             "reklam": "reklam-av", "sosyal medya": "dikey-9-16"}
VARSAYILAN_PAKET = "film-3-perde"


def paket_icin_tur(tur):
    """Brief Tur degerinden dramaturji paketi (F7); bos ya da bilinmeyen -> film-3-perde."""
    sade = re.sub(r"\s+", " ", str(tur or "").translate(str.maketrans("çğıöşüâîÇĞİÖŞÜÂÎ", "cgiosuaiCGIOSUAI")).lower()).strip()
    return TUR_PAKET.get(sade, VARSAYILAN_PAKET)


def coz(kimlikler):
    """Kimlikleri 'dahil' paketlerle genisletir, tekil ve sirali doner."""
    out = []
    for k in kimlikler:
        for x in [k, *PAKETLER.get(k, {}).get("dahil", [])]:
            if x in PAKETLER and x not in out:
                out.append(x)
    return out


def denetle(kimlikler, veri):
    """Verilen paket kimliklerinin kurallarini senaryo verisinde calistirir; list[str] uyari."""
    uyari = []
    for pid in coz(kimlikler):
        for kural in PAKETLER[pid]["kurallar"]:
            fn = KURALLAR.get(kural)
            if fn:
                uyari += [u for u in fn(veri or {}) if u not in uyari]
    return uyari


def prompt_eki(dramaturji_ek):
    """Sahnenin dramaturji_ek'inden (paket kimlikleri) prompt ekini uretir; paket yoksa ''."""
    ek = dramaturji_ek if isinstance(dramaturji_ek, dict) else {}
    ham = ek.get("paket")
    ham = [ham] if isinstance(ham, str) else (ham if isinstance(ham, list) else [])
    parca = [PAKETLER[k]["prompt"] for k in coz([x for x in ham if x in PAKETLER]) if PAKETLER[k]["prompt"]]
    return ("\nDRAMATURJI PAKETI:\n" + "\n".join(parca) + "\n") if parca else ""


def sahne_ek(veri):
    """Secili paketten sahnelere tasinacak dramaturji_ek ({} = paket yok)."""
    s = secili(veri)
    if not s:
        return {}
    return {"paket": s, "paket_surum": "1.0", "ozel_alanlar": {}}

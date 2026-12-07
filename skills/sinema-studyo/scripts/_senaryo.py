"""Senaryo halkasi (hikaye.py): sahneler, kayitli kimliklerle sinirli uretim, baglanti denetimi, mevcut filmden ice aktarma.

Veri: 02_senaryo/senaryo.json. Sahne mekan/saat/karakter/nesne alanlari yalniz continuity.json kimlikleridir; kayitta
olmayan bir sey 'yeni_oneriler'e gider (modelin ayri ogeleri birbirine karistirmasini yapi ile engeller)."""
import fcntl
import glob
import http.client
import json
import os
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path

import _brief_temel
import _bulut_kullanim
import _dramaturji_yuvasi
import _gramer
import _kimlik_ad
import _sahne_bagla
import _ortak
import _prompt_saglayici
import _senaryo_denetim
import _tarif
import _yorumcu

SCHEMA_VERSION = "2.0"
KIMLIK_GRUPLARI = {"karakterler": "characters", "mekan": "locations", "saat": "time_of_day", "nesneler": "objects"}
TUR_ETIKET = {"karakterler": "karakter", "mekan": "mekan", "saat": "saat", "nesneler": "nesne"}
MAX_SAHNE = 24
MIN_SAHNE_SN = 2  # brief olcegi: bir sahne ortalama en az bu kadar surmeli
H3_PLAN_MIN_SN = 1.0  # videoturko-h3 min 22 kare @ 24fps (0.5 sn izgarasi)
H3_PLAN_MAX_SN = 8.0  # videoturko-h3 i2v tavan 192 kare @ 24fps
SURE_ADIM_SN = 0.5
PIK = re.compile(
    r"^\s*(?:\d+[.)]\s*|\[\d{1,2}:\d{2}(?:\s*[-–\u2014]\s*\d{1,2}:\d{2})?\]\s*|"
    r"\d{1,2}:\d{2}(?:\s*[-–\u2014]\s*\d{1,2}:\d{2})?\s*[-–\u2014·|:]?\s*)"
    r"(?:`|\*\*)?(sc\d+_sh\w+?)(?:`|\*\*)?\s*(?:\([^)]*\))?\s*[·\-–\u2014|]\s*([^:]+?)\s*:\s*(.+)$"
)
PIK_ZAMAN = re.compile(
    r"^\s*(?:\d+[.)]\s*)?(?:\[\s*(\d{1,2}:\d{2})(?:\s*[-–\u2014]\s*(\d{1,2}:\d{2}))?\s*\]|"
    r"(\d{1,2}:\d{2})(?:\s*[-–\u2014]\s*(\d{1,2}:\d{2}))?)\s*(?:[·\-–\u2014|:]\s*)?(.+)$"
)
PIK_NUMARA = re.compile(
    r"^\s*(\d+)[.)]\s*(?:\*\*|`)?([^:.\n]{2,80}?)(?:\*\*|`)?\s*:\s*(.+)$"
)

SISTEM_LISTE = """Sen bir film yapimcisinin yazi asistanisin. Onayli sinopsisten SAHNE LISTESI cikar.
Her sahne tek bir hikaye ani: kisa Turkce baslik ve tek cumlelik ozet. Yalniz sinopsis ve anlatimda olanlardan; yeni olay uydurma.
Sirayi hikaye akisina gore ver. Sahne sayisi anlatimdaki ana anlara uysun (en fazla 24). Sadece JSON dondur."""
SISTEM_SAHNE = """Sen bir film yapimcisinin yazi asistanisin. Verilen SAHNE icin senaryo ayrintisini yaz (Turkce).
Kurallar: yalniz sinopsis ve anlatimda olanlardan yaz; yeni olay uydurma. `olay` yalniz BU sahnede olanlari anlatir: onceki
sahnelerde anlatilan cumleleri (ozellikle acilis cumlesini) tekrar etme. mekan, saat, karakterler ve nesneler yalniz
verilen kayitli kimliklerden secilir. Kayitta olmayan bir yer, kisi ya da nesne gerekiyorsa onu alanlara degil
'yeni_oneriler'e yaz (tur, ad, neden). Replik yoksa bos birak. Ses notlari kisa: ortam, muzik, efekt.
Her sahnede deger_degisimi, mizansen, blocking ve chion_ses alanlarini da doldur.
sure_sn YALNIZ bu tek sahnenin suresi olsun (saniye; tum filmin toplam suresini tek sahneye yazma). Sadece JSON dondur."""
SISTEM_SAHNE_GECIS1 = """Sen bir film yapimcisinin yazi asistanisin. Verilen SAHNE icin GECIS 1 (serbest yapisal) senaryo ayrintisini yaz (Turkce).
Kurallar: yalniz sinopsis ve anlatimda olanlardan yaz; yeni olay uydurma. `olay` yalniz BU sahnede olanlari anlatir: onceki
sahnelerde anlatilan cumleleri tekrar etme.
Bu GECIS 1 asamasinda mekan, saat, karakterler ve nesneler mevcut kayitli kimliklere ZORLA sikistirilmaz: sahne yeni bir mekan
(ornegin acik deniz) gerektiriyorsa `serbest_beyan` icinde serbestce beyan et ve kayitli olmayan her varligi `yeni_oneriler`e ekle (tur, ad, neden).
Her sahnede deger_degisimi (giris, cikis, kutuplasma), mizansen (alan_derinligi, isik_kontrasti, kompozisyon_notu),
blocking (ozne_hareketi, kamera_iliskisi, eksen_180) ve chion_ses (diegetik, non_diegetik, akuzmatik, synchresis_ani, eklenen_deger) alanlarini doldur.
Replik yoksa bos birak. Ses notlari kisa: ortam, muzik, efekt.
sure_sn YALNIZ bu tek sahnenin suresi olsun. Sadece JSON dondur."""


def yol(film):
    return Path(film) / "02_senaryo" / "senaryo.json"


def kimlikler(film):
    c = _ortak.json_oku(Path(film) / "continuity.json", {}) or {}
    return {g: list((c.get(src) or {}).keys()) for g, src in KIMLIK_GRUPLARI.items()}, c


def yukle(film):
    return _ortak.json_oku(yol(film), {}) or {}


def yedekler(dosya_yolu):
    """'<ad>.<zaman>.v1.bak' yedeklerini (eski tek-slot '<ad>.v1.bak' dahil) eskiden yeniye dondurur."""
    p = Path(dosya_yolu)
    zamanli = sorted(p.parent.glob(f"{glob.escape(p.name)}.*.v1.bak"), key=lambda y: y.name)
    eski = p.with_name(p.name + ".v1.bak")
    return ([eski] if eski.exists() else []) + zamanli


def yedekle_v1(dosya_yolu):
    """Verilen dosya varsa ayni dizinde zaman damgali '<ad>.<UTC>.v1.bak' yedegi alir (oncekilere dokunmaz) ve yolunu dondurur."""
    p = Path(dosya_yolu)
    if not p.exists():
        return None
    damga = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    sayac = 0
    yedek = p.with_name(f"{p.name}.{damga}-{sayac:02d}.v1.bak")
    while yedek.exists():
        sayac += 1
        yedek = p.with_name(f"{p.name}.{damga}-{sayac:02d}.v1.bak")
    shutil.copy2(p, yedek)
    return yedek


def kaydet(film, veri, yedek_v1=False):
    p = yol(film)
    if yedek_v1 and p.exists():
        yedekle_v1(p)
    _ortak.json_yaz(p, veri)


def kimlikleri_sahnelere_yay(film, plan_baglari):
    """Plana baglanan mekan/saat/karakter kimliklerini planlarini iceren sahnelerin BOS alanlarina yazar (plan listesi girdisinde
    sahne kartlari yalniz metin tasir). Yonetmenin dolu alanina ve onayli senaryoya dokunmaz. Guncellenen sahne idlerini doner."""
    veri = yukle(film)
    sahneler = veri.get("sahneler") or []
    hikaye = _ortak.json_oku(Path(film) / "02_senaryo" / "hikaye.json", {}) or {}
    if not sahneler or (hikaye.get("senaryo") or {}).get("onay"):
        return []
    baglar = {b["shot"]: b for b in plan_baglari or [] if isinstance(b, dict) and b.get("shot")}
    yeni, degisen = [], []
    for sahne in sahneler:
        bagli = [baglar[p] for p in sahne.get("planlar") or [] if p in baglar]
        guncel = {}
        for alan, kaynak in (("mekan", "location"), ("saat", "time")):
            deger = next((b[kaynak] for b in bagli if b.get(kaynak)), "")
            if deger and not sahne.get(alan):
                guncel[alan] = deger
        kisiler = list(dict.fromkeys(c for b in bagli for c in b.get("characters") or []))
        if kisiler and not sahne.get("karakterler"):
            guncel["karakterler"] = kisiler
        nesneler = list(dict.fromkeys(n for b in bagli for n in b.get("props") or []))
        if nesneler and not sahne.get("nesneler"):
            guncel["nesneler"] = nesneler
        yeni.append({**sahne, **guncel} if guncel else sahne)
        if guncel:
            degisen.append(sahne.get("id"))
    if degisen:
        kaydet(film, {**veri, "sahneler": yeni}, yedek_v1=True)
    return degisen


def geri_al(film, hedef="senaryo"):
    """senaryo.json veya continuity.json icin en yeni *.v1.bak yedegini atomik flock ile geri yukler."""
    film = Path(film)
    if hedef == "senaryo":
        hedef_yol = yol(film)
    elif hedef == "continuity":
        hedef_yol = film / "continuity.json"
    else:
        raise ValueError(f"gecersiz geri-al hedefi: {hedef!r} (beklenen: 'senaryo' veya 'continuity')")
    mevcut = yedekler(hedef_yol)
    if not mevcut:
        raise FileNotFoundError(f"geri alinacak yedek bulunamadi: {hedef_yol.name}.<zaman>.v1.bak")
    yedek_yol = mevcut[-1]
    hedef_yol.parent.mkdir(parents=True, exist_ok=True)
    kilit_yol = hedef_yol.with_name(hedef_yol.name + ".lock")
    with open(kilit_yol, "a+", encoding="utf-8") as kf:
        fcntl.flock(kf.fileno(), fcntl.LOCK_EX)
        try:
            veri_bytes = yedek_yol.read_bytes()
            tmp = hedef_yol.with_name(f".{hedef_yol.name}.restore.{os.getpid()}.tmp")
            tmp.write_bytes(veri_bytes)
            os.replace(tmp, hedef_yol)
        finally:
            fcntl.flock(kf.fileno(), fcntl.LOCK_UN)
    return {"hedef": hedef, "dosya": str(hedef_yol), "yedek": str(yedek_yol), "geri_yuklendi": True}


def _sema_liste():
    return {"type": "object", "additionalProperties": False, "required": ["sahneler"], "properties": {"sahneler": {
        "type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["baslik", "ozet"],
                                   "properties": {"baslik": {"type": "string"}, "ozet": {"type": "string"}}}}}}


def _sema_v2_zengin():
    return {
        "deger_degisimi": {
            "type": "object", "additionalProperties": False,
            "required": ["giris", "cikis", "kutuplasma"],
            "properties": {k: {"type": "string"} for k in ("giris", "cikis", "kutuplasma")},
        },
        "mizansen": {
            "type": "object", "additionalProperties": False,
            "required": ["alan_derinligi", "isik_kontrasti", "kompozisyon_notu"],
            "properties": {k: {"type": "string"} for k in ("alan_derinligi", "isik_kontrasti", "kompozisyon_notu")},
        },
        "blocking": {
            "type": "object", "additionalProperties": False,
            "required": ["ozne_hareketi", "kamera_iliskisi", "eksen_180"],
            "properties": {k: {"type": "string"} for k in ("ozne_hareketi", "kamera_iliskisi", "eksen_180")},
        },
        "chion_ses": {
            "type": "object", "additionalProperties": False,
            "required": ["diegetik", "non_diegetik", "akuzmatik", "synchresis_ani", "eklenen_deger"],
            "properties": {k: {"type": "string"} for k in ("diegetik", "non_diegetik", "akuzmatik", "synchresis_ani", "eklenen_deger")},
        },
    }


def _sema_sahne_gecis1():
    """Gecis 1 (serbest yapisal cikarim) JSON semasi: mekan/saat/karakter/nesne icin kati enum kilidi YOKTUR."""
    ses = {"type": "object", "additionalProperties": False, "required": ["ortam", "muzik", "efekt"],
           "properties": {k: {"type": "string"} for k in ("ortam", "muzik", "efekt")}}
    replik = {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["kim", "soz"],
                                         "properties": {"kim": {"type": "string"}, "soz": {"type": "string"}}}}
    yeni = {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["tur", "ad", "neden"],
                                       "properties": {"tur": {"type": "string", "enum": list(TUR_ETIKET.values())},
                                                      "ad": {"type": "string"}, "neden": {"type": "string"}}}}
    donusum = {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["from_id", "to_id"],
                                          "properties": {"from_id": {"type": "string"}, "to_id": {"type": "string"}}}}
    serbest = {
        "type": "object", "additionalProperties": False,
        "required": ["mekan", "saat", "karakterler", "nesneler"],
        "properties": {
            "mekan": {"type": "string"},
            "saat": {"type": "string"},
            "karakterler": {"type": "array", "items": {"type": "string"}},
            "nesneler": {"type": "array", "items": {"type": "string"}},
        },
    }
    props = {
        "slugline": {"type": "string"},
        "mekan": {"type": "string"},
        "saat": {"type": "string"},
        "karakterler": {"type": "array", "items": {"type": "string"}},
        "nesneler": {"type": "array", "items": {"type": "string"}},
        "olay": {"type": "string"},
        "replik": replik,
        "ses": ses,
        "sure_sn": {"type": "number"},
        "yeni_oneriler": yeni,
        "form_transition": donusum,
        "serbest_beyan": serbest,
        **_sema_v2_zengin(),
    }
    return {"type": "object", "additionalProperties": False, "required": list(props), "properties": props}


def _sema_sahne(ids):
    def enum_dizi(g):
        return {"type": "array", "items": {"type": "string", "enum": ids[g] or ["_yok"]}}
    ses = {"type": "object", "additionalProperties": False, "required": ["ortam", "muzik", "efekt"],
           "properties": {k: {"type": "string"} for k in ("ortam", "muzik", "efekt")}}
    replik = {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["kim", "soz"],
                                         "properties": {"kim": {"type": "string"}, "soz": {"type": "string"}}}}
    yeni = {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["tur", "ad", "neden"],
                                       "properties": {"tur": {"type": "string", "enum": list(TUR_ETIKET.values())},
                                                      "ad": {"type": "string"}, "neden": {"type": "string"}}}}
    donusum = {"type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["from_id", "to_id"],
                                          "properties": {"from_id": {"type": "string", "enum": ids["karakterler"] or ["_yok"]},
                                                         "to_id": {"type": "string", "enum": ids["karakterler"] or ["_yok"]}}}}
    props = {"slugline": {"type": "string"}, "mekan": {"type": "string", "enum": ids["mekan"] or ["_yok"]},
             "saat": {"type": "string", "enum": ids["saat"] or ["_yok"]}, "karakterler": enum_dizi("karakterler"),
             "nesneler": enum_dizi("nesneler"), "olay": {"type": "string"}, "replik": replik, "ses": ses,
             "sure_sn": {"type": "number"}, "yeni_oneriler": yeni, "form_transition": donusum, **_sema_v2_zengin()}
    return {"type": "object", "additionalProperties": False, "required": list(props), "properties": props}


def _model(govde_mesajlar, sema, ad, gonder, max_tokens):
    govde = {"model": _yorumcu.hikaye_modeli(), "temperature": 0, "max_tokens": max_tokens, "messages": govde_mesajlar,
             "response_format": {"type": "json_schema", "json_schema": {"name": ad, "strict": True, "schema": sema}}}
    gonder = gonder or (lambda g: _yorumcu.hikaye_sohbet(g, timeout=_yorumcu.ZAMAN_ASIMI_SN))
    try:
        return json.loads(gonder(govde)["choices"][0]["message"]["content"]), govde["model"]
    except _prompt_saglayici.SaglayiciHatasi as e:
        _ortak.hata(e.mesaj, 3 if e.kod == 503 else (2 if e.kod == 2 else 4))
    except _yorumcu._mlx_istemci.MlxHatasi as e:
        _ortak.hata(e.mesaj, 3)
    except (OSError, http.client.HTTPException, ValueError, KeyError, IndexError, TypeError) as e:
        if isinstance(e, (OSError, http.client.HTTPException)):
            _ortak.hata("yerel dil modeline ulasilamadi (MLX-Serve kapali olabilir); hicbir dosyaya dokunulmadi", 3)
        _ortak.hata("dil modelinin yaniti okunamadi; tekrar deneyin", 4)


def _v2_zengin_normalize(s):
    """v2 sahne zengin alanlarini geriye donuk uyumlu bicimde normalize eder."""
    dd = s.get("deger_degisimi") if isinstance(s.get("deger_degisimi"), dict) else {}
    s["deger_degisimi"] = {
        "giris": str(dd.get("giris") or "").strip(),
        "cikis": str(dd.get("cikis") or "").strip(),
        "kutuplasma": str(dd.get("kutuplasma") or "").strip(),
    }
    mz = s.get("mizansen") if isinstance(s.get("mizansen"), dict) else {}
    s["mizansen"] = {
        "alan_derinligi": str(mz.get("alan_derinligi") or "").strip(),
        "isik_kontrasti": str(mz.get("isik_kontrasti") or "").strip(),
        "kompozisyon_notu": str(mz.get("kompozisyon_notu") or "").strip(),
    }
    bl = s.get("blocking") if isinstance(s.get("blocking"), dict) else {}
    s["blocking"] = {
        "ozne_hareketi": str(bl.get("ozne_hareketi") or "").strip(),
        "kamera_iliskisi": str(bl.get("kamera_iliskisi") or "").strip(),
        "eksen_180": str(bl.get("eksen_180") or "").strip(),
    }
    cs = s.get("chion_ses") if isinstance(s.get("chion_ses"), dict) else {}
    s["chion_ses"] = {
        "diegetik": str(cs.get("diegetik") or "").strip(),
        "non_diegetik": str(cs.get("non_diegetik") or "").strip(),
        "akuzmatik": str(cs.get("akuzmatik") or "").strip(),
        "synchresis_ani": str(cs.get("synchresis_ani") or "").strip(),
        "eklenen_deger": str(cs.get("eklenen_deger") or "").strip(),
    }
    s["dramaturji_ek"] = dict(s.get("dramaturji_ek")) if isinstance(s.get("dramaturji_ek"), dict) else {}


def _serbest_beyan_normalize(ham_sb, ham_sahne=None):
    """serbest_beyan yapisini {mekan, saat, karakterler, nesneler} olarak normalize eder."""
    sb = ham_sb if isinstance(ham_sb, dict) else {}
    kaynak = ham_sahne if isinstance(ham_sahne, dict) else {}
    mekan = str(sb.get("mekan") or "").strip()
    if not mekan and kaynak:
        m = str(kaynak.get("mekan") or "").strip()
        if m and m != "_yok":
            mekan = m
    saat = str(sb.get("saat") or "").strip()
    if not saat and kaynak:
        st = str(kaynak.get("saat") or "").strip()
        if st and st != "_yok":
            saat = st
    kar = [str(x).strip() for x in (sb.get("karakterler") or []) if str(x).strip() and str(x).strip() != "_yok"]
    if not kar and kaynak and isinstance(kaynak.get("karakterler"), list):
        kar = [str(x).strip() for x in kaynak.get("karakterler") if str(x).strip() and str(x).strip() != "_yok"]
    nes = [str(x).strip() for x in (sb.get("nesneler") or []) if str(x).strip() and str(x).strip() != "_yok"]
    if not nes and kaynak and isinstance(kaynak.get("nesneler"), list):
        nes = [str(x).strip() for x in kaynak.get("nesneler") if str(x).strip() and str(x).strip() != "_yok"]
    return {"mekan": mekan, "saat": saat, "karakterler": kar, "nesneler": nes}


def _yeni_oneri_ekle(yeni, gorulen, tur, ad, neden):
    ad_temiz = str(ad or "").strip()
    if not ad_temiz or ad_temiz == "_yok":
        return
    anahtar = (tur, ad_temiz.lower())
    if anahtar in gorulen:
        return
    gorulen.add(anahtar)
    yeni.append({"tur": tur, "ad": ad_temiz, "neden": neden})


def temizle_sahne(ham, ids, gecis=2):
    """Modelin sahnesini dogrular.
    gecis=1: serbest_beyan korunur, kayitsiz her varlik yeni_oneriler'e eklenir, alakasiz mevcut mekan ZORLANMAZ, kimlik_kilitli=False.
    gecis=2: continuity.json kimliklerine kilitlenir, bilinmeyenler yeni_oneriler'e gecer, hepsi cozulduyse kimlik_kilitli=True."""
    s = dict(ham or {})
    yeni = []
    gorulen = set()
    for y in s.get("yeni_oneriler") or []:
        if isinstance(y, dict) and y.get("ad"):
            _yeni_oneri_ekle(yeni, gorulen, y.get("tur"), y.get("ad"), str(y.get("neden") or ""))

    if gecis == 1:
        serbest = _serbest_beyan_normalize(s.get("serbest_beyan"), s)
        s["serbest_beyan"] = serbest
        for g, tur in TUR_ETIKET.items():
            kayitli_set = set(ids.get(g) or [])
            if g in ("karakterler", "nesneler"):
                adaylar = list(dict.fromkeys(
                    [str(x).strip() for x in (s.get(g) or []) if str(x).strip() and str(x).strip() != "_yok"]
                    + list(serbest.get(g) or [])
                ))
                iyi = [x for x in adaylar if x in kayitli_set]
                for x in adaylar:
                    if x not in kayitli_set:
                        _yeni_oneri_ekle(yeni, gorulen, tur, x, "kayitli degil (gecis 1)")
                s[g] = iyi
            else:
                ham_v = str(s.get(g) or "").strip()
                sb_v = str(serbest.get(g) or "").strip()
                # Serbest beyan farkli bir yeni yer/saat bildirdiyse mevcut alakasiz kaydi zorlama.
                if sb_v and sb_v not in kayitli_set:
                    _yeni_oneri_ekle(yeni, gorulen, tur, sb_v, "kayitli degil (gecis 1)")
                    s[g] = ""
                elif ham_v and ham_v != "_yok" and ham_v not in kayitli_set:
                    _yeni_oneri_ekle(yeni, gorulen, tur, ham_v, "kayitli degil (gecis 1)")
                    if not sb_v:
                        serbest[g] = ham_v
                    s[g] = ""
                elif sb_v and sb_v in kayitli_set:
                    s[g] = sb_v
                elif ham_v and ham_v in kayitli_set:
                    s[g] = ham_v
                else:
                    s[g] = ""
        gecisler = []
        for ft in s.get("form_transition") or []:
            if not isinstance(ft, dict):
                continue
            f_id, t_id = str(ft.get("from_id") or "").strip(), str(ft.get("to_id") or "").strip()
            if f_id and t_id and f_id != t_id and f_id != "_yok" and t_id != "_yok":
                gecisler.append({"from_id": f_id, "to_id": t_id})
        if gecisler:
            s["form_transition"] = gecisler
        elif "form_transition" in s:
            s["form_transition"] = []
        s["kimlik_kilitli"] = False
    else:
        for g, tur in TUR_ETIKET.items():
            deger = s.get(g)
            liste = deger if isinstance(deger, list) else ([deger] if deger else [])
            iyi = [x for x in liste if x in ids[g]]
            for x in liste:
                if x not in iyi and x != "_yok":
                    _yeni_oneri_ekle(yeni, gorulen, tur, x, "kayitli degil")
            s[g] = iyi if g in ("karakterler", "nesneler") else (iyi[0] if iyi else "")
        gecisler = []
        for ft in s.get("form_transition") or []:
            if not isinstance(ft, dict):
                continue
            f_id, t_id = str(ft.get("from_id") or "").strip(), str(ft.get("to_id") or "").strip()
            if f_id in ids["karakterler"] and t_id in ids["karakterler"] and f_id != t_id:
                gecisler.append({"from_id": f_id, "to_id": t_id})
        if gecisler:
            s["form_transition"] = gecisler
        elif "form_transition" in s:
            s["form_transition"] = []
        if "serbest_beyan" in s and isinstance(s.get("serbest_beyan"), dict):
            s["serbest_beyan"] = _serbest_beyan_normalize(s.get("serbest_beyan"))
        else:
            s.setdefault("serbest_beyan", {"mekan": "", "saat": "", "karakterler": [], "nesneler": []})
        s["kimlik_kilitli"] = len(yeni) == 0

    _v2_zengin_normalize(s)
    s["yeni_oneriler"] = yeni
    s.setdefault("replik", [])
    s.setdefault("ses", {"ortam": "", "muzik": "", "efekt": ""})
    return s


def sahne_tavani(olcek):
    """Brief olcegine gore sahne sayisi tavani: tahmini plan sayisi varsa o, yoksa sure/2 sn (en az 1); olcek yoksa MAX_SAHNE."""
    olcek = olcek or {}
    plan = olcek.get("plan_sayisi")
    if isinstance(plan, int) and plan > 0:
        return min(plan, MAX_SAHNE)
    sure = olcek.get("sure_sn")
    if isinstance(sure, (int, float)) and sure > 0:
        return max(1, min(int(sure // MIN_SAHNE_SN), MAX_SAHNE))
    return MAX_SAHNE


def sahne_listesi_uret(sinopsis, anlatim, bilinen, gonder=None, olcek=None, film=None):
    """Anlatimda en az iki numarali pik satiri varsa liste BIREBIR onlardan kurulur (model kisaltip baslik uydurmasin);
    yoksa model yazar. Donus: (liste, model); satirlardan kurulduysa model 'anlatim'."""
    pik = pik_satirlari(anlatim)
    if len(pik) >= 2:
        return [{"baslik": baslik, "ozet": aciklama} for baslik, aciklama in pik.values()][:MAX_SAHNE], "anlatim"
    tavan = sahne_tavani(olcek)
    mesaj = f"SINOPSIS:\n{sinopsis.strip()}\n\nANLATIM:\n{anlatim.strip()[:12000]}" + (f"\n\nKAYITLI OGELER:\n{bilinen}" if bilinen else "")
    if olcek and tavan < MAX_SAHNE:
        sure = olcek.get("sure_sn")
        mesaj += ("\n\nOLCEK (yonetmenin brief'i): " + (f"filmin toplam suresi {sure:g} sn; " if sure else "")
                  + (f"tahmini plan sayisi {olcek['plan_sayisi']}; " if olcek.get("plan_sayisi") else "")
                  + f"EN FAZLA {tavan} sahne yaz, her sahne ortalama en az {MIN_SAHNE_SN} sn surmeli.")
    with _bulut_kullanim.film_baglami(film):
        d, model = _model([{"role": "system", "content": SISTEM_LISTE}, {"role": "user", "content": mesaj}], _sema_liste(), "sahne_listesi",
                          gonder, 1500)
    liste = [x for x in (d.get("sahneler") or []) if isinstance(x, dict) and str(x.get("baslik", "")).strip()][:tavan]
    if not liste:
        _ortak.hata("model sahne listesi uretemedi; tekrar deneyin", 4)
    return liste, model


def sahne_detay_uret(sahne, tum, sinopsis, anlatim, ids, bilinen, gonder=None, gecis=2, film=None):
    ozetler = "\n".join(f"{x['no']}. {x['baslik']}: {x.get('ozet', '')}" for x in tum)
    onceki = next((x for x in reversed(tum) if x.get("no", 0) < sahne["no"] and str(x.get("olay") or "").strip()), None)
    onceki_blok = f"\nONCEKI SAHNE OLAYI (tekrar etme): {str(onceki['olay']).strip()[:400]}\n" if onceki else ""
    # Sinopsis doluysa 8000 karakterlik ham anlatimi her sahnede tekrarlama; yalniz kisa not/eksik varsa kisa ozet ekle.
    anlatim_temiz = anlatim.strip()
    anlatim_blok = f"\nANLATIM (kisa):\n{anlatim_temiz[:2500]}\n" if (anlatim_temiz and anlatim_temiz != sinopsis.strip()) else ""
    kimlik_blok = (f"KAYITLI KIMLIKLER:\nmekan: {ids['mekan']} | saat: {ids['saat']} | "
                   f"karakterler: {ids['karakterler']} | nesneler: {ids['nesneler']}\n"
                   + (f"TARIFLER:\n{bilinen}\n" if bilinen else ""))
    sb_blok = ""
    if gecis == 2 and isinstance(sahne.get("serbest_beyan"), dict):
        sb = sahne["serbest_beyan"]
        if any(sb.get(k) for k in ("mekan", "saat", "karakterler", "nesneler")):
            sb_blok = f"\nGECIS 1 SERBEST BEYAN (uygun kayitli kimliklere kilitle): {json.dumps(sb, ensure_ascii=False)}\n"
    mesaj = (f"SINOPSIS:\n{sinopsis.strip()}\n{anlatim_blok}\nTUM SAHNELER (akis):\n{ozetler}\n{onceki_blok}\n"
             f"{kimlik_blok}{sb_blok}\nYAZILACAK SAHNE {sahne['no']}: {sahne['baslik']} - {sahne.get('ozet', '')}"
             + _dramaturji_yuvasi.prompt_eki(sahne.get("dramaturji_ek")))
    with _bulut_kullanim.film_baglami(film):
        if gecis == 1:
            d, model = _model(
                [{"role": "system", "content": SISTEM_SAHNE_GECIS1}, {"role": "user", "content": mesaj}],
                _sema_sahne_gecis1(), "sahne_gecis1", gonder, 1800,
            )
            return temizle_sahne(d, ids, gecis=1), model
        mesajlar = [{"role": "system", "content": SISTEM_SAHNE}, {"role": "user", "content": mesaj}]
        d, model = _model(mesajlar, _sema_sahne(ids), "sahne", gonder, 1600)
        sahne_ham = temizle_sahne(d, ids, gecis=2)
        # B14: bos derinlik alani sessizce kabul edilmez; bir kez yeniden uretim istenir, yine bossa uyari baglanti'da kalir.
        eksik = _gramer.sahne_derinlik_eksikleri({**sahne_ham, "detay": True})
        if eksik:
            mesajlar = mesajlar[:1] + [{"role": "user", "content": mesaj + "\nONCEKI DENEMEDE BOS KALAN ALANLAR (mutlaka doldur): "
                                        + ", ".join(eksik)}]
            try:
                d2, model2 = _model(mesajlar, _sema_sahne(ids), "sahne", gonder, 1600)
            except SystemExit:
                return sahne_ham, model   # yeniden uretim basarisiz: ilk sahne korunur, uyari baglanti'da kalir
            yeniden = temizle_sahne(d2, ids, gecis=2)
            if len(_gramer.sahne_derinlik_eksikleri({**yeniden, "detay": True})) < len(eksik):
                sahne_ham, model = yeniden, model2
        return sahne_ham, model


def birlestir(sahne, detay):
    sonuc = {**sahne, **{k: v for k, v in detay.items() if k != "yeni_oneriler"}, "detay": True}
    if isinstance(sahne.get("dramaturji_ek"), dict) and sahne["dramaturji_ek"] and not sonuc.get("dramaturji_ek"):
        sonuc["dramaturji_ek"] = dict(sahne["dramaturji_ek"])
    return sonuc


def yeni_oneri_topla(sahneler, ek=None):
    """Sahnelerdeki 'yeni_oneriler' + ust duzey/ek kayitsiz kimlikler -> tek liste (ad+tur tekil, hangi sahnelerde)."""
    toplam = {}
    for s in sahneler or []:
        if not isinstance(s, dict):
            continue
        sid = str(s.get("id") or "").strip()
        sno = s.get("no")
        for y in s.get("yeni_oneriler") or []:
            if not isinstance(y, dict):
                continue
            tur = str(y.get("tur") or "").strip().lower()
            ad = str(y.get("ad") or "").strip()
            if not ad:
                continue
            k = (tur, ad.casefold())
            e = toplam.setdefault(k, {
                "tur": y.get("tur"),
                "ad": ad,
                "neden": y.get("neden", ""),
                "sahneler": [],
                **({"sahne_id": sid} if sid else {}),
            })
            if sno is not None and sno not in e["sahneler"]:
                e["sahneler"].append(sno)
            if sid and not e.get("sahne_id"):
                e["sahne_id"] = sid
    for y in ek or []:
        if not isinstance(y, dict):
            continue
        if y.get("kaynak") == "sureklilik_suzgec":
            continue
        tur = str(y.get("tur") or "").strip().lower()
        ad = str(y.get("ad") or "").strip()
        if not ad:
            continue
        k = (tur, ad.casefold())
        sid = str(y.get("sahne_id") or "").strip()
        if not sid and isinstance(y.get("sahneler"), list) and y["sahneler"]:
            ilk = str(y["sahneler"][0] or "").strip()
            if ilk and not ilk.isdigit():
                sid = ilk
        if k not in toplam:
            toplam[k] = {
                "tur": y.get("tur"),
                "ad": ad,
                "neden": y.get("neden", ""),
                "sahneler": [],
                **({"sahne_id": sid} if sid else {}),
            }
        elif sid and not toplam[k].get("sahne_id"):
            toplam[k]["sahne_id"] = sid
    return list(toplam.values())


# K25/K27: kayitli ya da yonetmenin "yok say" dedigi oneri bir daha "kayitsiz" sayilmaz (dongu kapanir).
TUR_KIMLIK_GRUBU = {"karakter": "characters", "mekan": "locations", "saat": "time_of_day", "nesne": "objects"}


def yok_sayilan_yolu(film):
    """Ayri dosya: senaryo.json'a yazmak senaryo onayini bayatlatirdi."""
    return Path(film) / "02_senaryo" / "yok_sayilan_oneriler.json"


def yok_sayilanlar(film):
    veri = _ortak.json_oku(yok_sayilan_yolu(film), {"oneriler": []}) or {}
    liste = veri.get("oneriler") if isinstance(veri, dict) else None
    return [o for o in liste or [] if isinstance(o, dict) and o.get("ad")]


def oneri_yok_say(film, ad, tur=None):
    """Yonetmen bir oneriyi kayda almadan gecer (olay, gecici oge). Tekrar cagri tek kayit birakir."""
    ad = str(ad or "").strip()
    if not ad:
        raise ValueError("yok sayilacak onerinin adi bos")
    yol = yok_sayilan_yolu(film)
    yol.parent.mkdir(parents=True, exist_ok=True)
    yeni = {"tur": tur, "ad": ad} if tur else {"ad": ad}
    with open(yol.with_name(yol.name + ".lock"), "a+", encoding="utf-8") as kf:
        fcntl.flock(kf.fileno(), fcntl.LOCK_EX)  # oku-ekle-yaz tek parca: es zamanli tiklamada kayit kaybolmaz
        try:
            mevcut = yok_sayilanlar(film)
            if any(_oneri_eslesir(o, yeni) for o in mevcut):
                return mevcut
            liste = [*mevcut, yeni]
            _ortak.json_yaz(yol, {"oneriler": liste})
            return liste
        finally:
            fcntl.flock(kf.fileno(), fcntl.LOCK_UN)


def oneri_yok_say_kaldir(film, ad, tur=None):
    """Yonetmen yok sayilmis bir oneriyi acikca terfi ettiginde yok_sayilan_oneriler.json'dan cikarir."""
    ad_s = str(ad or "").strip()
    if not ad_s:
        return yok_sayilanlar(film)
    yol = yok_sayilan_yolu(film)
    if not yol.exists():
        return []
    hedef = {"tur": tur, "ad": ad_s} if tur else {"ad": ad_s}
    with open(yol.with_name(yol.name + ".lock"), "a+", encoding="utf-8") as kf:
        fcntl.flock(kf.fileno(), fcntl.LOCK_EX)
        try:
            mevcut = yok_sayilanlar(film)
            kalan = [o for o in mevcut if not _oneri_eslesir(o, hedef)]
            if len(kalan) != len(mevcut):
                _ortak.json_yaz(yol, {"oneriler": kalan})
            return kalan
        finally:
            fcntl.flock(kf.fileno(), fcntl.LOCK_UN)


def _oneri_eslesir(a, b):
    ad_a = str(a.get("ad", "")).strip()
    ad_b = str(b.get("ad", "")).strip()
    ayni_ad = ad_a.casefold() == ad_b.casefold()
    if not ayni_ad and ad_a and ad_b:
        ka, kb = _kimlik_ad.katla(ad_a), _kimlik_ad.katla(ad_b)
        ayni_ad = bool(ka and ka == kb)
    return ayni_ad and (not a.get("tur") or not b.get("tur") or a.get("tur") == b.get("tur"))


def oneri_yok_sayildi_mi(oneri, yok_sayilan):
    """Tek bir onerinin yok_sayilanlar listesinde olup olmadigini ortak kuralla denetler."""
    return any(_oneri_eslesir(y, oneri) for y in yok_sayilan or [])


def _kayitli_mi(oneri, cont):
    """Turu bilinen oneri kendi grubunda genis eslesir (amat ~ amat_kalyonu); turu bilinmeyen yalniz birebir
    (ayni belirtecler) eslesir, yoksa 'gemi' baska gruptaki 'gemi_kaptani'na yutulurdu."""
    turlu = oneri.get("tur") in TUR_KIMLIK_GRUBU
    gruplar = [TUR_KIMLIK_GRUBU[oneri["tur"]]] if turlu else list(TUR_KIMLIK_GRUBU.values())
    ad = oneri.get("ad")
    belirtec = _ortak.kimlik_belirtecleri(ad)
    for g in gruplar:
        for kid, kayit in (cont.get(g) or {}).items():
            tr = (kayit or {}).get("tr") if isinstance(kayit, dict) else None
            ayni_kimlik = _ortak.ayni_varlik(ad, kid) if turlu else belirtec == _ortak.kimlik_belirtecleri(kid)
            if ayni_kimlik or (tr and belirtec == _ortak.kimlik_belirtecleri(tr)):
                return True
        if turlu and _kimlik_ad.kayitli_esini_bul(g, ad, cont.get(g) if isinstance(cont.get(g), dict) else {}):
            return True     # ek farki (saat/saati), Turkce harf (Hüsnü/husnu), saat dilimi (aksam/evening)
    return False


def kayitsiz_oneriler(oneriler, cont, yok_sayilan):
    """Gercekten kayitsiz kalan oneriler: continuity'de kayitli (kimlik ya da TR ad) ve yok sayilanlar duser."""
    cont = cont if isinstance(cont, dict) else {}
    return [o for o in oneriler or []
            if not _kayitli_mi(o, cont) and not oneri_yok_sayildi_mi(o, yok_sayilan)]


def senaryo_uyarilari(film, sahneler=None):
    """H3 senaryo denetimleri (yalniz uyari): sure sapmasi (>%25), kopya sahne (>=%90), bos sure/mekan."""
    liste = sahneler if sahneler is not None else (yukle(film).get("sahneler") or [])
    return _senaryo_denetim.senaryo_uyarilari(liste, brief_hedef_sure(film))


def baglanti(film):
    """Kuralla (modelsiz) baglanti denetimi: sahne <-> kayit <-> plan <-> ses."""
    ids, cont = kimlikler(film)
    veri = yukle(film)
    sahneler = veri.get("sahneler") or []
    sl = _ortak.json_oku(film / "03_previz" / "shotlist.json", {}) or {}
    planlar = sl.get("shots") or []
    kullanilan = {g: set() for g in ids}
    for s in sahneler:
        for g in ids:
            v = s.get(g)
            kullanilan[g].update(v if isinstance(v, list) else ([v] if v else []))
    nolar = {str(s.get("no")): s for s in sahneler}
    sahne_planlari = {s["id"]: set(s.get("planlar") or []) for s in sahneler}
    sahnesiz = []
    for p in planlar:
        bagli = [sid for sid, ps in sahne_planlari.items() if p.get("id") in ps]
        if not bagli and str(p.get("scene")) not in nolar:
            sahnesiz.append(p.get("id"))
        elif not bagli:
            sahne_planlari[nolar[str(p.get("scene"))]["id"]].add(p.get("id"))
    planli = {sid for sid, ps in sahne_planlari.items() if ps}
    olcek = _brief_temel.olcek(film)
    import _plan_bagla
    plan_bag = _plan_bagla.planlari_bagla(film, yaz=False)
    ek_oneriler = [
        *(veri.get("yeni_oneriler") or []),
        *(plan_bag.get("yeni_oneriler") or []),
    ]
    return {
        "gercek_plan": sum(1 for p in planlar if not sablon_plan_mi(p)),
        "sayilar": {"sahne": len(sahneler), "plan": len(planlar), **{TUR_ETIKET[g]: len(ids[g]) for g in ids}},
        "eksik_kayit": kayitsiz_oneriler(yeni_oneri_topla(sahneler, ek=ek_oneriler), cont, yok_sayilanlar(film)),
        "kullanilmayan": {TUR_ETIKET[g]: sorted(set(ids[g]) - kullanilan[g]) for g in ids},
        "planlar_sahnesiz": sahnesiz,
        "sahne_planisiz": [s["id"] for s in sahneler if s["id"] not in planli],
        "sahne_sessiz": [s["id"] for s in sahneler if not any((s.get("ses") or {}).values())],
        "detaysiz": [s["id"] for s in sahneler if not s.get("detay")],
        "derinlik_eksik": {s["id"]: e for s in sahneler if (e := _gramer.sahne_derinlik_eksikleri(s))},
        "derinlik_uyarilari": _gramer.sahne_derinligi_uyarilari(film),
        **({"dramaturji_uyarilari": ek} if (ek := _gramer.ek_dramaturji_uyarilari(_brief_temel.etkin_veri(film, veri))) else {}),
        "olcek": olcek,
        **({"olcek_uyarilari": [olcek["uyari"]]} if olcek["uyari"] else {}),
        # yalniz uyari (pilotu durdurmaz, kayitlari birlestirmez): yonetmen Sureklilik/Hikaye ekranindan karar verir
        "olasi_kopyalar": _kimlik_ad.olasi_kopyalar(cont),
        "baglanmamis_karakter": _sahne_bagla.baglanmamis_karakterler(sahneler, cont),
        "baglanmamis_planlar": plan_bag["bagsiz_planlar"],
        "plan_eslesmeyen": plan_bag["eslesmeyen"],
        "sekans_yok": bool(_sahne_bagla.perde_oner(sahneler)),
        "senaryo_uyarilari": senaryo_uyarilari(film, sahneler),
    }


def pik_satirlari(anlatim):
    """Anlatimdaki '12. sc03_sh01 (Revize) · Baslik: aciklama' satirlari -> {plan_id: (baslik, aciklama)}."""
    out = {}
    for satir in anlatim.splitlines():
        m = PIK.match(satir)
        if m:
            out[m.group(1)] = (m.group(2).strip(), m.group(3).strip())
    return out


def ice_aktar(film):
    """Mevcut shotlist + continuity + anlatimdaki pik satirlarindan sahneler kurar (sifirdan yazmaz)."""
    sl = _ortak.json_oku(film / "03_previz" / "shotlist.json", {}) or {}
    ids, _ = kimlikler(film)
    anlatim_p = film / "00_brief" / "anlatim.md"
    pik = pik_satirlari(anlatim_p.read_text(encoding="utf-8") if anlatim_p.exists() else "")
    sahneler = []
    for i, p in enumerate(sl.get("shots") or [], 1):
        baslik, aciklama = pik.get(p.get("id"), (re.sub(r"^\d+\.\s*", "", str(p.get("purpose") or p.get("id"))), ""))
        sahneler.append({
            "id": f"s{i:02d}", "no": i, "perde": p.get("scene"), "baslik": baslik, "ozet": aciklama, "slugline": "",
            "mekan": p.get("location") or "", "saat": p.get("time") or "",
            "karakterler": [c for c in (p.get("characters") or []) if c in ids["karakterler"]],
            "nesneler": [c for c in (p.get("props") or []) if c in ids["nesneler"]],
            "olay": aciklama, "replik": [], "ses": {"ortam": str(p.get("audio") or ""), "muzik": "", "efekt": ""},
            "sure_sn": float(p.get("duration_s") or 0), "planlar": [p.get("id")], "detay": True, "kaynak": "shotlist",
            "yeni_oneriler": [],
        })
    return sahneler


SURE_SATIR = re.compile(r"(?i)^\s*-\s*s[uü]re\s+hedefi\s*:\s*(.+)$")


def brief_hedef_sure(film):
    """00_brief/brief.md icindeki 'Süre hedefi' satirini saniyeye cevirir; yoksa None."""
    p = film / "00_brief" / "brief.md"
    if not p.exists():
        return None
    for satir in p.read_text(encoding="utf-8").splitlines():
        m = SURE_SATIR.match(satir)
        if not m:
            continue
        deger = m.group(1).strip().lower()
        if not deger:
            return None
        mmss = re.search(r"(\d+)\s*:\s*(\d{1,2})", deger)
        if mmss:
            sn = int(mmss.group(1)) * 60 + int(mmss.group(2))
            return float(sn) if sn > 0 else None
        aralik = re.search(r"(\d+(?:[.,]\d+)?)\s*[-–]\s*(\d+(?:[.,]\d+)?)\s*(dk|dakika|min|sn|saniye|sec|s)?\b", deger)
        if aralik:
            a = float(aralik.group(1).replace(",", "."))
            b = float(aralik.group(2).replace(",", "."))
            carpan = 60.0 if (aralik.group(3) or "") in ("dk", "dakika", "min") else 1.0
            return round(((a + b) / 2.0) * carpan, 2) if (a + b) > 0 else None
        dk = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:dk|dakika|min)\b", deger)
        sn_m = re.search(r"(\d+(?:[.,]\d+)?)\s*(?:sn|saniye|sec|s)\b", deger)
        if dk or sn_m:
            toplam = (float(dk.group(1).replace(",", ".")) * 60.0 if dk else 0.0) + (
                float(sn_m.group(1).replace(",", ".")) if sn_m else 0.0
            )
            return round(toplam, 2) if toplam > 0 else None
        tek = re.search(r"(\d+(?:[.,]\d+)?)", deger)
        if tek:
            v = float(tek.group(1).replace(",", "."))
            return v if v > 0 else None
    return None


def _yarim_yuvarla(v):
    """Sureyi en yakin 0.5 saniye katina yuvarlar."""
    return round(float(v) * 2.0) / 2.0


def _sure(s):
    try:
        v = float(s.get("sure_sn") or 0)
    except (TypeError, ValueError):
        v = 0.0
    return v if v > 0 else 2.5


def _sinirli_dagit(agirliklar, butce, min_sn, max_sn):
    """Agirliklara gore butceyi [min_sn, max_sn] sinirlarinda 0.5 sn izgarasina dagitir, toplam hedefi korur."""
    k = len(agirliklar)
    if k == 0:
        return []
    hedef_butce = _yarim_yuvarla(butce)
    hedef_butce = max(k * min_sn, hedef_butce)
    if max_sn is not None:
        hedef_butce = min(k * max_sn, hedef_butce)

    sabit = {}
    serbest = set(range(k))
    for _ in range(k + 2):
        if not serbest:
            break
        kalan = hedef_butce - sum(sabit.values())
        top_w = sum(agirliklar[i] for i in serbest) or len(serbest)
        degisti = False
        for i in list(serbest):
            aday = kalan * (agirliklar[i] / top_w)
            if aday < min_sn:
                sabit[i] = min_sn
                serbest.remove(i)
                degisti = True
            elif max_sn is not None and aday > max_sn:
                sabit[i] = max_sn
                serbest.remove(i)
                degisti = True
        if not degisti:
            for i in serbest:
                sabit[i] = kalan * (agirliklar[i] / top_w)
            break

    ham_dagitim = [sabit[i] for i in range(k)]
    yuvarlak = [
        min(max_sn, max(min_sn, _yarim_yuvarla(v))) if max_sn is not None else max(min_sn, _yarim_yuvarla(v))
        for v in ham_dagitim
    ]
    adim_fark = round((hedef_butce - sum(yuvarlak)) * 2)
    while adim_fark != 0:
        yon = SURE_ADIM_SN if adim_fark > 0 else -SURE_ADIM_SN
        adaylar = [
            i for i in range(k)
            if yuvarlak[i] + yon >= min_sn - 1e-9 and (max_sn is None or yuvarlak[i] + yon <= max_sn + 1e-9)
        ]
        if not adaylar:
            break
        if yon > 0:
            sec = max(adaylar, key=lambda i: (ham_dagitim[i] - yuvarlak[i], agirliklar[i]))
        else:
            sec = min(adaylar, key=lambda i: (ham_dagitim[i] - yuvarlak[i], -agirliklar[i]))
        yuvarlak[sec] = round(yuvarlak[sec] + yon, 2)
        adim_fark += -1 if yon > 0 else 1
    return yuvarlak


def _sahne_sureleri(film, sahneler, hedef_sahneler=None, mevcut_sure=0.0, h3_sinir=False):
    """Sahne surelerini {sahne_id: sn} olarak hesaplar (0.5 sn izgarasi; h3_sinir=True iken [1.0, 8.0] sn).
    Brief'te sure hedefi varsa sismeyi duzeltir ve hedef butceyi korur."""
    hedef_liste = list(sahneler if hedef_sahneler is None else hedef_sahneler)
    if not hedef_liste:
        return {}
    min_sn = H3_PLAN_MIN_SN if h3_sinir else 0.5
    max_sn = H3_PLAN_MAX_SN if h3_sinir else None
    toplam_sahne = len(sahneler)
    hedef = brief_hedef_sure(film)
    if not hedef or hedef <= 0:
        out = {}
        for s in hedef_liste:
            v = _yarim_yuvarla(_sure(s))
            v = max(min_sn, v)
            if max_sn is not None:
                v = min(max_sn, v)
            out[s["id"]] = v
        return out

    ham = []
    for s in hedef_liste:
        try:
            v = float(s.get("sure_sn") or 0)
        except (TypeError, ValueError):
            v = 0.0
        # Cok sahneli filmde tek sahne toplam hedefin %60'ini veya fazlasini aliyorsa (model toplam sureyi yazdiysa) gecersiz say.
        if toplam_sahne >= 2 and v >= hedef * 0.6:
            v = 0.0
        ham.append(v if v > 0 else 0.0)

    esit = max(min_sn, hedef / max(toplam_sahne, 1))
    kalan = hedef - max(0.0, float(mevcut_sure or 0.0))
    agirlik = [v if v > 0 else round(esit, 2) for v in ham]
    toplam_agirlik = sum(agirlik)
    sinir_icinde = all(v >= min_sn and (max_sn is None or v <= max_sn) for v in agirlik)
    # Mevcut + yeni toplam Brief hedefini %15'ten fazla asmiyorsa, eksik/sisme yoksa ve sinir icindeyse 0.5'e yuvarla.
    if all(v > 0 for v in ham) and sinir_icinde and (mevcut_sure + toplam_agirlik) <= hedef * 1.15:
        return {s["id"]: _yarim_yuvarla(v) for s, v in zip(hedef_liste, agirlik)}

    taban_min = min(1.5, esit) if not h3_sinir else min_sn
    butce = kalan if kalan >= len(hedef_liste) * taban_min else min(hedef, len(hedef_liste) * min(esit, 4.0))
    if mevcut_sure + toplam_agirlik <= hedef * 1.15 and butce >= toplam_agirlik and sinir_icinde:
        sonuc = [_yarim_yuvarla(v) for v in agirlik]
    else:
        sonuc = _sinirli_dagit(agirlik, butce, min_sn, max_sn)
    return {s["id"]: d for s, d in zip(hedef_liste, sonuc)}


# Plan iskeletine varsayilan kapsama (2026-11-27 kalyon denemesi: bos size/angle/move dort ayni onden kadraj verdi).
# Sira klasik kapsama: kurulum genisi -> orta -> yakin -> cok genis; ardisik iki plan ayni olcekte olmaz. Yonetmen degistirir.
KAPSAMA = (
    ("Wide shot", "high angle establishing view", "slow push-in"),
    ("Medium shot", "low angle three-quarter side view", "tracking shot, truck alongside the subject"),
    ("Close-up detail shot", "dramatic low angle", "subtle handheld drift"),
    ("Extreme wide shot", "rear three-quarter high angle", "slow dolly out"),
)


def varsayilan_kapsama(sira):
    """sira (0'dan) -> {size, angle, move}; dongusel, ardisik iki plan ayni olcekte degil (fallback)."""
    size, angle, move = KAPSAMA[sira % len(KAPSAMA)]
    return {"size": size, "angle": angle, "move": move}


_DONUSUM_RE = re.compile(r"\b(d[oö]n[uü][sş][uü]m|d[oö]n[uü][sş][uü]r|d[oö]n[uü][sş]t[uü]|transform|turns?\s+into|becomes?\s+a|evrim|metamorfoz)\w*", re.I)
_TAKIP_RE = re.compile(r"\b(kovala|ko[sş]|ka[cç]|takip|pe[sş]inden|chase|run|flee|pursu)\w*", re.I)
_YAKIN_RE = re.compile(r"\b(yak[iı]n|y[uü]z[uü]|g[oö]z[uü]|bak[iı][sş]|f[iı]s[iı]lt|elini|pen[cç]e|di[sş]|close|face|eye|whisper|detail)\w*", re.I)
_DARBE_RE = re.compile(r"\b(sald[iı]r|vuru[sş]|vurur|[cç]arp|patla|at[iı]l|s[iı][cç]ra|yakala|impact|strike|pounce|attack|slam)\w*", re.I)
_SESSIZ_RE = re.compile(r"\b(sessiz|yaln[iı]z|uzakla[sş]|bo[sş]|son|silence|empty|still|alone|depart)\w*", re.I)


# Yonetmenin acik olcek sozcukleri tahminden once gelir (K13: 'carp' darbe sanildi, 'uzaktan genis' ezildi).
_ACIK_GENIS_RE = re.compile(r"\b(uzaktan|geni[sş]\s+(?:bir\s+)?(?:plan|a[cç][iı]|perspektif|kadraj)\w*|genel\s+plan|"
                            r"wide\s+shot|establishing|panoram)\w*", re.I)
_ACIK_YAKIN_RE = re.compile(r"\b(yak[iı]n\s+(?:plan|[cç]ekim|detay)\w*|yak[iı]ndan|detay\w*|close[- ]?up)", re.I)
_ACIK_OLCEK = (("Wide shot", _ACIK_GENIS_RE), ("Close-up", _ACIK_YAKIN_RE))


def acik_olcekler(metin):
    """Metinde acikca yazilan plan olcekleri, metindeki sirasiyla: 'once uzaktan genis, ardindan yakin' -> [Wide, Close-up]."""
    bulunan = [(m.start(), size) for size, desen in _ACIK_OLCEK for m in [desen.search(metin or "")] if m]
    return [size for _, size in sorted(bulunan)]


def sahne_metni(sahne):
    return " ".join(str(sahne.get(k) or "") for k in ("baslik", "ozet", "olay"))


def sahne_kapsama(sahne, sira=0, toplam=1, onceki_size="", olcek_sirasi=0):
    """Sahne iceriginden (aksiyon, replik, donusum, konum) anlamli {size, angle, move} secer; kor sira%4 yapmaz.
    Metinde acik olcek varsa o kazanir; birden coksa (once genis, ardindan yakin) `olcek_sirasi`'nci secilir."""
    metin = sahne_metni(sahne)
    replik_var = bool(sahne.get("replik"))
    karakterler = sahne.get("karakterler") or []
    donusum = bool(sahne.get("form_transition") or _DONUSUM_RE.search(metin))
    if donusum:
        size, angle, move = "Medium close-up", "low angle", "slow push-in"
    elif _DARBE_RE.search(metin):
        size, angle, move = "Close-up", "low angle", "locked-off static frame"
    elif _TAKIP_RE.search(metin):
        size, angle, move = "Medium shot", "eye level", "tracking shot, truck alongside the subject"
    elif replik_var or _YAKIN_RE.search(metin):
        size, angle, move = "Close-up", "eye level", "slow push-in"
    elif sira == 0 and toplam > 1:
        size, angle, move = "Wide shot", "eye level", "slow push-in"
    elif (sira == toplam - 1 and toplam > 1) or (_SESSIZ_RE.search(metin) and not karakterler):
        size, angle, move = "Wide shot", "high angle", "locked-off static frame"
    else:
        return varsayilan_kapsama(sira)
    if onceki_size and size == onceki_size:
        alt_size, alt_angle, _ = KAPSAMA[(sira + 1) % len(KAPSAMA)]
        size = alt_size if alt_size != onceki_size else ("Medium shot" if size in ("Wide shot", "Close-up") else "Medium close-up")
        if angle == "eye level":
            angle = alt_angle
    acik = acik_olcekler(metin)
    if acik:
        size = acik[min(olcek_sirasi, len(acik) - 1)]
    return {"size": size, "angle": angle, "move": move}


def _donusum_ayir(sahne, cont):
    """Sahnedeki karakter donusumunu (form_transition) cozer -> (form_transition, start_characters, end_characters)."""
    karakterler = list(sahne.get("karakterler") or [])
    gecisler = [dict(ft) for ft in (sahne.get("form_transition") or [])
                if isinstance(ft, dict) and ft.get("from_id") and ft.get("to_id") and ft["from_id"] != ft["to_id"]]
    if not gecisler and len(karakterler) >= 2:
        metin = " ".join(str(sahne.get(k) or "") for k in ("baslik", "ozet", "olay"))
        if _DONUSUM_RE.search(metin):
            kayitlar = (cont or {}).get("characters") or {}
            yaratiklar = [c for c in karakterler if isinstance(kayitlar.get(c), dict) and kayitlar[c].get("tur") == "yaratik"]
            normal = [c for c in karakterler if c not in yaratiklar]
            if len(yaratiklar) == 1 and normal:
                gecisler = [{"from_id": normal[0], "to_id": yaratiklar[0]}]
    if not gecisler:
        return [], karakterler, []
    hedefler = {ft["to_id"] for ft in gecisler}
    kaynaklar = {ft["from_id"] for ft in gecisler}
    baslangic = [c for c in karakterler if c not in hedefler] or karakterler[:1]
    bitis = [c for c in karakterler if c not in kaynaklar] or [ft["to_id"] for ft in gecisler]
    return gecisler, baslangic, bitis


_SABLON_AMAC = frozenset({"establish the place and the scale", "establish the place and scale"})


def sablon_plan_mi(shot):
    """film_baslat.py'nin biraktigi dokunulmamis sc01_sh01 sablon planiysa True."""
    if not isinstance(shot, dict):
        return False
    if shot.get("keyframe") or shot.get("niyet"):
        return False
    if shot.get("characters") or shot.get("location") or shot.get("time") or shot.get("props"):
        return False
    amac = str(shot.get("purpose") or "").strip().lower()
    if amac in _SABLON_AMAC:
        return True
    return (
        not str(shot.get("start_state") or "").strip()
        and not str(shot.get("action") or "").strip()
        and str(shot.get("size") or "").strip() == "Extreme wide shot"
    )


def plan_taslagi(film):
    """Plani olmayan sahneler icin plan iskeleti (kimlikler, sahne-temelli kamera, sure, audio_tr; dokunulmamis sablon plani dislanir)."""
    sl = _ortak.json_oku(film / "03_previz" / "shotlist.json", {}) or {}
    cont = _ortak.json_oku(film / "continuity.json", {}) or {}
    mevcut_shots = [p for p in (sl.get("shots") or []) if not sablon_plan_mi(p)]
    var = {p.get("id") for p in mevcut_shots}
    sahne_no_ile = {str(p.get("scene")) for p in mevcut_shots}
    sahneler = yukle(film).get("sahneler") or []
    plansiz = [s for s in sahneler if not (s.get("planlar") or str(s.get("no")) in sahne_no_ile)]
    mevcut_sure = 0.0
    for p in mevcut_shots:
        try:
            mevcut_sure += max(0.0, float(p.get("duration_s") or 0))
        except (TypeError, ValueError):
            pass
    motor = _ortak.varsayilan_motor()
    sureler = _sahne_sureleri(film, sahneler, hedef_sahneler=plansiz, mevcut_sure=mevcut_sure, h3_sinir=(motor == "h3"))
    out = []
    onceki_size = str(mevcut_shots[-1].get("size") or "") if mevcut_shots else ""
    toplam_plan = len(mevcut_shots) + len(plansiz)
    coklu_olcek = 0  # 'once genis, ardindan yakin' gibi sirali olcek tasiyan kacinci sahne
    for s in plansiz:
        try:
            sahne_no = int(s.get("no") or 1)
        except (TypeError, ValueError):
            sahne_no = 1
        n = 1
        while f"sc{sahne_no:02d}_sh{n:02d}" in var | {o["id"] for o in out}:
            n += 1
        ses = s.get("ses") or {}
        kamera = sahne_kapsama(s, len(mevcut_shots) + len(out), toplam_plan, onceki_size=onceki_size,
                               olcek_sirasi=coklu_olcek)
        coklu_olcek += len(acik_olcekler(sahne_metni(s))) > 1
        onceki_size = kamera["size"]
        gecisler, bas_kar, bit_kar = _donusum_ayir(s, cont)
        plan = {
            **kamera, "kamera_kaynak": "taslak",
            "id": f"sc{sahne_no:02d}_sh{n:02d}", "scene": s["no"], "priority": "ESSENTIAL", "engine": motor,
            "purpose": f"{int(s['no']):02d}. {s.get('baslik', '')}", "characters": bas_kar,
            "location": s.get("mekan") or "", "time": s.get("saat") or "", "props": list(s.get("nesneler") or []),
            "duration_s": sureler[s["id"]], "audio": "",
            "audio_tr": ", ".join(v for v in (ses.get("ortam"), ses.get("efekt")) if v),
            "notes_tr": s.get("olay") or s.get("ozet") or "", "sahne_id": s["id"], "taslak": True,
        }
        if str(s.get("slugline") or "").strip():
            plan["slugline"] = str(s["slugline"]).strip()
        if s.get("replik"):
            plan["dialogue"] = list(s["replik"])
        mood = str(s.get("mood") or ses.get("muzik") or "").strip()
        if mood:
            plan["mood"] = mood
        if gecisler:
            plan["form_transition"] = gecisler
            plan["start_characters"] = bas_kar
            plan["end_characters"] = bit_kar
        kart = _tarif.niyet_tekrar_temizle(_tarif.varsayilan_niyet_karti(plan, sahne=s, cont=cont))
        plan = {**_tarif.plana_uygula(plan, kart), "niyet": kart}
        out.append(plan)
    return out


def plan_taslagi_yaz(film, planlar, state_guncelle=True):
    """Plan iskeletlerini shotlist'e ekler (dokunulmamis sablon plani temizler, shotlist.json.bak alir), sahnelerin
    'planlar' alanini gunceller ve STATE.md'yi mevcut durum yazicisiyla yeniler."""
    yol_sl = film / "03_previz" / "shotlist.json"
    sl = _ortak.json_oku(yol_sl, {"shots": []}) or {"shots": []}
    import shutil
    if yol_sl.exists():
        shutil.copy2(yol_sl, yol_sl.with_name("shotlist.json.bak"))
    kalan = [p for p in (sl.get("shots") or []) if not sablon_plan_mi(p)]
    sl["shots"] = kalan + [{k: v for k, v in p.items() if k != "sahne_id"} for p in planlar]
    _ortak.json_yaz(yol_sl, sl)
    veri = yukle(film)
    by = {p["sahne_id"]: p["id"] for p in planlar}
    veri["sahneler"] = [{**s, "planlar": list(s.get("planlar") or []) + [by[s["id"]]]} if s["id"] in by else s for s in veri.get("sahneler") or []]
    kaydet(film, veri)
    if state_guncelle:
        import durum
        durum.guncelle(film)


def ses_taslagi(film):
    """Sahne notlarindan ses plani (ortam, efekt, zaman) ve muzik cue taslagi. Mevcut cue_sheet'e dokunmaz."""
    sahneler = yukle(film).get("sahneler") or []
    sureler = _sahne_sureleri(film, sahneler)
    t, ses, cues = 0.0, [], []
    for s in sahneler:
        d = sureler[s["id"]]
        n = s.get("ses") or {}
        ses.append({"sahne": s["no"], "id": s["id"], "baslik": s.get("baslik", ""), "giris": round(t, 2), "cikis": round(t + d, 2),
                    "ortam": n.get("ortam", ""), "efekt": n.get("efekt", "")})
        muzik = (n.get("muzik") or "").strip()
        if muzik and (not cues or cues[-1]["gorev"].lower() != muzik.lower()):
            cues.append({"id": f"1M{len(cues) + 1}", "giris": round(t, 2), "cikis": round(t + d, 2), "sahne": s.get("baslik", ""),
                         "gorev": muzik, "sahneler": [s["id"]]})
        elif cues:
            cues[-1]["cikis"] = round(t + d, 2)
            if muzik:
                cues[-1]["sahneler"].append(s["id"])
        t += d
    if not cues:
        cues = _perde_yedek_cueleri(ses, sahneler)
    return {"fps": 24, "toplam_sn": round(t, 2), "sahneler": ses, "cues": cues,
            "not": "Senaryo sahne notlarindan uretilen TASLAK; cue_sheet.json'a dokunmaz."}


def _perde_yedek_cueleri(ses, sahneler):
    """Hicbir sahnede muzik notu yoksa perde basina bir yedek cue (gorev: perdedeki sahne basliklari).
    Plan listesinden kurulan filmlerde muzik notu bos kalir; film muziksiz kalmasin diye `otomatik_yedek` isaretlenir."""
    cues = []
    for satir, s in zip(ses, sahneler):
        perde = s.get("perde") or 1
        if cues and cues[-1]["_perde"] == perde:
            cues[-1]["cikis"] = satir["cikis"]
            cues[-1]["sahneler"].append(s["id"])
            cues[-1]["_basliklar"].append(s.get("baslik", ""))
            continue
        cues.append({"_perde": perde, "giris": satir["giris"], "cikis": satir["cikis"], "sahne": s.get("baslik", ""),
                     "sahneler": [s["id"]], "_basliklar": [s.get("baslik", "")]})
    return [{"id": f"1M{i}", "giris": c["giris"], "cikis": c["cikis"], "sahne": c["sahne"],
             "gorev": f"Perde {c['_perde']} muzigi: " + "; ".join(b for b in c["_basliklar"] if b),
             "sahneler": c["sahneler"], "otomatik_yedek": True}
            for i, c in enumerate(cues, start=1)]

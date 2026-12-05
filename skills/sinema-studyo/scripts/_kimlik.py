"""Yinelenen sureklilik kimlikleri (F13): ayni varligin iki kimlikle (TR + EN) kaydedilmesini bulur ve tek kimlikte birlestirir.

Kok neden: gecis 1 serbest beyanlari `oneri-terfi` ile TR kimlikle (`turuncu_kure`) kaydolur; LLM `sureklilik` adimi bunlari
bilmeden EN kimlik (`orange_sphere`) ekler. Burada iki katman var:
  1. `kayitli_ozet`: LLM'e kayitli kimlikleri gosterir (yeniden kullan kurali, `_sureklilik.SISTEM`).
  2. `esles` / `yinelenenleri_bul`: guvenlik agi; yalniz GUCLU kanitta birlestirir (TR-EN sozluk kelime kelime tam ortusme,
     ya da serbest beyan kokenli kaydin kisa adinin bire bir esitligi). Kismi ortusme yalniz raporlanir ("olasi").
Iki gercekten ayri varlik ('iki ayri gemi iki ayri nesne kaydidir') asla otomatik birlestirilmez.
Saf fonksiyonlar girdiyi degistirmez; dosya yazimi `kimlik_birlestir` icindedir."""
import copy
import re
from pathlib import Path

import _ortak
import _senaryo

GRUPLAR = ("characters", "locations", "objects", "time_of_day")
GRUP_ETIKET = {"characters": "karakter", "locations": "mekan", "objects": "nesne", "time_of_day": "saat"}
SAHNE_ALANI = {"characters": ("karakterler", True), "locations": ("mekan", False),
               "objects": ("nesneler", True), "time_of_day": ("saat", False)}
PLAN_ALANI = {"characters": ("characters", True), "locations": ("location", False),
              "objects": ("props", True), "time_of_day": ("time", False)}

_KATLA = str.maketrans("çğıöşüâîÇĞİÖŞÜ", "cgiosuaicgiosu")
# Kisa TR -> EN sozluk (kimlik/ad kelimeleri). Yalniz kesin karsiliklar; belirsiz kelime burada yok.
SOZLUK = {
    "gece": {"night"}, "gunduz": {"day", "daytime"}, "sabah": {"morning"}, "aksam": {"evening"}, "ogle": {"noon", "midday"},
    "alacakaranlik": {"dusk", "twilight"}, "gun": {"day"}, "batimi": {"sunset"}, "dogumu": {"sunrise"},
    "yagmur": {"rain"}, "yagmurlu": {"rainy"}, "kar": {"snow"}, "sis": {"fog", "mist"}, "sisli": {"foggy", "misty"},
    "karanlik": {"dark"}, "aydinlik": {"bright", "lit"}, "studyo": {"studio"}, "oda": {"room"}, "salon": {"hall", "lounge"},
    "mutfak": {"kitchen"}, "banyo": {"bathroom"}, "ev": {"house", "home"}, "bina": {"building"}, "santiye": {"construction", "site"},
    "sokak": {"street"}, "cadde": {"avenue", "street"}, "yol": {"road"}, "sehir": {"city"}, "kasaba": {"town"}, "koy": {"village"},
    "orman": {"forest"}, "dag": {"mountain"}, "deniz": {"sea"}, "okyanus": {"ocean"}, "nehir": {"river"}, "col": {"desert"},
    "kule": {"tower"}, "kale": {"castle", "fortress"}, "sarayi": {"palace"}, "saray": {"palace"}, "kopru": {"bridge"},
    "fabrika": {"factory"}, "depo": {"warehouse"}, "ofis": {"office"}, "bahce": {"garden"}, "park": {"park"},
    "kure": {"sphere", "ball", "orb"}, "kup": {"cube"}, "kutu": {"box"}, "masa": {"table"}, "sandalye": {"chair"}, "kapi": {"door"},
    "pencere": {"window"}, "lamba": {"lamp", "light"}, "isik": {"light"}, "ayna": {"mirror"}, "kitap": {"book"}, "anahtar": {"key"},
    "tablet": {"tablet"}, "telefon": {"phone"}, "bilgisayar": {"computer"}, "kamera": {"camera"}, "araba": {"car"}, "otomobil": {"car"},
    "gemi": {"ship"}, "kalyon": {"galleon"}, "tekne": {"boat"}, "ucak": {"airplane", "aircraft", "plane"}, "tren": {"train"},
    "kedi": {"cat"}, "kopek": {"dog"}, "fare": {"mouse"}, "at": {"horse"}, "kus": {"bird"}, "kurt": {"wolf"},
    "adam": {"man"}, "kadin": {"woman"}, "cocuk": {"child", "kid"}, "kiz": {"girl"}, "erkek": {"boy", "male"},
    "kaptan": {"captain"}, "denizci": {"sailor"}, "asker": {"soldier"}, "mimar": {"architect"}, "muhendis": {"engineer"},
    "isci": {"worker"}, "doktor": {"doctor"}, "polis": {"police", "policeman"}, "yasli": {"old", "elderly"}, "genc": {"young"},
    "turuncu": {"orange"}, "kirmizi": {"red"}, "mavi": {"blue"}, "yesil": {"green"}, "sari": {"yellow"}, "siyah": {"black"},
    "beyaz": {"white"}, "gri": {"grey", "gray"}, "kahverengi": {"brown"}, "mor": {"purple"}, "pembe": {"pink"},
    "altin": {"gold", "golden"}, "gumus": {"silver"}, "buyuk": {"big", "large"}, "kucuk": {"small", "little"},
    "bos": {"empty"}, "eski": {"old"}, "yeni": {"new"}, "icinde": {"inside"},
}
_DURAK_EN = {"the", "an", "of", "in", "at", "on", "and", "with"}
_DURAK_TR = {"bir", "ve", "ile", "da", "de"}


def norm(metin):
    """Kucuk harf, TR harfleri ASCII, harf/rakam disi kaldirilir; kelime listesi dondurur."""
    s = re.sub(r"[^a-z0-9]+", " ", str(metin or "").replace("İ", "i").replace("I", "i").lower().translate(_KATLA))
    return s.split()


def _kok(kelime):
    """Basit TR/EN tekil: sondaki 's' (EN cogul) atilir; sozlukte yoksa dokunulmaz."""
    return kelime[:-1] if len(kelime) > 3 and kelime.endswith("s") and kelime not in SOZLUK else kelime


def _en_kelimeler(oid):
    return [_kok(k) for k in norm(oid) if k not in _DURAK_EN]


def _tr_kelimeler(metin):
    return [k for k in norm(metin) if k not in _DURAK_TR]


def _kisa_ad(kayit, oid):
    """Kayittaki kisa Turkce ad (<=4 kelime): `tr` alani, yoksa kimligin kendisi. Cumle halindeki `tr` ad degildir."""
    tr = str((kayit or {}).get("tr") or "").strip()
    return tr if tr and len(norm(tr)) <= 4 else str(oid).replace("_", " ")


def _serbest_kokenli(kayit, oid):
    """Gecis 1 serbest beyandan (oneri-terfi) gelmis kayit: kaynak/not izi ya da kimlik kendi TR adinin dilimi."""
    kayit = kayit or {}
    if str(kayit.get("kaynak") or "") == "senaryo_terfi" or str(kayit.get("not") or "").startswith("kayitli degil"):
        return True
    tr = str(kayit.get("tr") or "")
    return bool(tr) and "_".join(norm(tr)) == oid


def _tur_catisiyor(a, b):
    ta, tb = str((a or {}).get("tur") or ""), str((b or {}).get("tur") or "")
    return bool(ta and tb and ta != tb and "diger" not in (ta, tb))


def _sozluk_kapsama(tr_kel, en_kel):
    """(tam, kismi): tam = her TR kelimesi bir EN kelimeyi, her EN kelimesi bir TR kelimesi karsiliyor."""
    if not tr_kel or not en_kel:
        return False, False
    tr_ok = all(any(e in SOZLUK.get(t, ()) or e == t for e in en_kel) for t in tr_kel)
    en_ok = all(any(e in SOZLUK.get(t, ()) or e == t for t in tr_kel) for e in en_kel)
    kismi = any(e in SOZLUK.get(t, ()) or e == t for t in tr_kel for e in en_kel)
    return tr_ok and en_ok, kismi


def esles(a_id, a_kayit, b_id, b_kayit):
    """Iki kayit ayni varlik mi? -> ("kesin" | "olasi" | None, neden). Kayitlar ayni grupta olmali (cagiran garanti eder)."""
    if a_id == b_id or _tur_catisiyor(a_kayit, b_kayit):
        return None, ""
    en_a, en_b = _en_kelimeler(a_id), _en_kelimeler(b_id)
    # TR taraf yalniz gecis 1 serbest beyan kokenli (kimligi kendi TR adindan turemis) kayit olabilir; iki EN kimlik
    # ayni TR etiketi tasisa da (ship_a / ship_b = 'Gemi') ayri varliktir.
    tam_a, kismi_a = _sozluk_kapsama(_tr_kelimeler(_kisa_ad(a_kayit, a_id)) if _serbest_kokenli(a_kayit, a_id) else [], en_b)
    tam_b, kismi_b = _sozluk_kapsama(_tr_kelimeler(_kisa_ad(b_kayit, b_id)) if _serbest_kokenli(b_kayit, b_id) else [], en_a)
    if tam_a or tam_b:
        return "kesin", f"TR-EN sozluk: '{_kisa_ad(a_kayit if tam_a else b_kayit, a_id if tam_a else b_id)}' = '{b_id if tam_a else a_id}'"
    tr_a, tr_b = norm(_kisa_ad(a_kayit, a_id)), norm(_kisa_ad(b_kayit, b_id))
    if tr_a and tr_a == tr_b and _serbest_kokenli(a_kayit, a_id) != _serbest_kokenli(b_kayit, b_id):
        return "kesin", f"ayni Turkce ad '{' '.join(tr_a)}' (biri serbest beyan kokenli)"
    if kismi_a or kismi_b:
        return "olasi", f"kismi sozluk ortusmesi: {a_id} ~ {b_id}"
    return None, ""


def _atif_say(sahneler, planlar, grup, oid):
    sa, sliste = SAHNE_ALANI[grup]
    pa, pliste = PLAN_ALANI[grup]

    def var(v):
        return oid in v if isinstance(v, list) else v == oid
    return sum(1 for s in sahneler if isinstance(s, dict) and var(s.get(sa))) \
        + sum(1 for p in planlar if isinstance(p, dict) and var(p.get(pa)))


def _kanonik_sec(grup, a, b, cont, sahneler, planlar):
    """Kanonik kimlik: daha cok sahne/plan atfi olan; esitse gorseli (ref) olan; esitse TR kokenli (sahnelerde zaten TR kullanilir)."""
    kayit = cont[grup]

    def anahtar(oid):
        k = kayit[oid]
        return (_atif_say(sahneler, planlar, grup, oid), 1 if k.get("ref") else 0, 1 if _serbest_kokenli(k, oid) else 0)
    return (a, b) if anahtar(a) >= anahtar(b) else (b, a)


def yinelenenleri_bul(cont, sen=None, shotlist=None):
    """continuity grubu icinde yinelenen ciftler: {"birlestirilecek": [{grup, kanonik, silinen, neden}], "olasi": [...]}.
    Bir kimlik yalniz tek birlesmeye girer (zincirleme: silinen kimlik baska birlesmenin kanonigi olamaz)."""
    sahneler = (sen or {}).get("sahneler") or []
    planlar = (shotlist or {}).get("shots") or []
    kesin, olasi, silindi = [], [], set()
    for g in GRUPLAR:
        grup = (cont or {}).get(g) or {}
        idler = [i for i, v in grup.items() if isinstance(v, dict)]
        for i, a in enumerate(idler):
            for b in idler[i + 1:]:
                if a in silindi or b in silindi:
                    continue
                sinif, neden = esles(a, grup[a], b, grup[b])
                if sinif == "kesin":
                    kanon, sil = _kanonik_sec(g, a, b, cont, sahneler, planlar)
                    silindi.add(sil)
                    kesin.append({"grup": g, "kanonik": kanon, "silinen": sil, "neden": neden})
                elif sinif == "olasi":
                    olasi.append({"grup": g, "kimlikler": [a, b], "neden": neden})
    return {"birlestirilecek": kesin, "olasi": olasi}


def _zengin_mi(kayit):
    """Tarif Ingilizce uzun mu (>=5 kelime) ve kendi TR adindan farkli mi."""
    d = str((kayit or {}).get("description") or "")
    return len(d.split()) >= 5 and norm(d) != norm((kayit or {}).get("tr"))


def _terse_mi(kayit, oid):
    d = str((kayit or {}).get("description") or "").strip()
    return not d or norm(d) == norm((kayit or {}).get("tr")) or "_".join(norm(d)) == oid or len(d.split()) < 4


def _kayit_birlestir(kanon, silinen):
    """Yeni kayit dondurur: kanonik alanlar korunur; eksik/yetersiz olan silinenden tamamlanir; silinenin TR metni `tr` bos ise tasinir."""
    yeni = copy.deepcopy(kanon)
    if _terse_mi(kanon, "") and _zengin_mi(silinen):
        yeni["tarif_onceki"] = kanon.get("description", "")
        yeni["description"] = silinen["description"]
    for k in ("tur", "kritik", "kritik_kaynak", "ref", "glb"):
        if k not in yeni and k in silinen:
            yeni[k] = silinen[k]
    if not str(yeni.get("tr") or "").strip() and str(silinen.get("tr") or "").strip():
        yeni["tr"] = silinen["tr"]
    return yeni


def _liste_haritala(deger, harita, liste):
    if liste:
        gorulen, cikti = set(), []
        for x in deger if isinstance(deger, list) else []:
            y = harita.get(x, x)
            if y not in gorulen:
                gorulen.add(y)
                cikti.append(y)
        return cikti
    return harita.get(deger, deger) if isinstance(deger, str) else deger


def harita_uygula_continuity(cont, birlesmeler):
    yeni = copy.deepcopy(cont)
    for b in birlesmeler:
        grup = yeni[b["grup"]]
        if b["silinen"] in grup and b["kanonik"] in grup:
            kayit = _kayit_birlestir(grup[b["kanonik"]], grup.pop(b["silinen"]))
            kayit["birlestirilen_kimlikler"] = sorted({*(kayit.get("birlestirilen_kimlikler") or []), b["silinen"]})
            grup[b["kanonik"]] = kayit
    return yeni


def _gruplara_gore(birlesmeler):
    harita = {g: {} for g in GRUPLAR}
    for b in birlesmeler:
        harita[b["grup"]][b["silinen"]] = b["kanonik"]
    return harita


def harita_uygula_senaryo(sen, birlesmeler):
    harita = _gruplara_gore(birlesmeler)
    yeni = copy.deepcopy(sen)
    for s in yeni.get("sahneler") or []:
        if not isinstance(s, dict):
            continue
        kapsam = [s] + ([s["serbest_beyan"]] if isinstance(s.get("serbest_beyan"), dict) else [])
        for g, (alan, liste) in SAHNE_ALANI.items():
            for k in kapsam:
                if alan in k:
                    k[alan] = _liste_haritala(k[alan], harita[g], liste)
    return yeni


def harita_uygula_shotlist(sl, birlesmeler):
    harita = _gruplara_gore(birlesmeler)
    yeni = copy.deepcopy(sl)
    for p in yeni.get("shots") or []:
        if isinstance(p, dict):
            for g, (alan, liste) in PLAN_ALANI.items():
                if alan in p:
                    p[alan] = _liste_haritala(p[alan], harita[g], liste)
    return yeni


def kimlik_birlestir(film, yaz=False):
    """Mevcut filmde yinelenen kimlikleri listeler; yaz=True ise continuity/senaryo/shotlist'te birlestirir (zaman damgali yedek + kilit).
    Varsayilan salt okunur."""
    film = Path(film)
    yollar = {"continuity": film / "continuity.json", "senaryo": film / "02_senaryo" / "senaryo.json",
              "shotlist": film / "03_previz" / "shotlist.json"}
    cont = _ortak.json_oku(yollar["continuity"], {}) or {}
    sen = _ortak.json_oku(yollar["senaryo"], {}) or {}
    sl = _ortak.json_oku(yollar["shotlist"], {}) or {}
    bulgu = yinelenenleri_bul(cont, sen, sl)
    birlesmeler = bulgu["birlestirilecek"]
    sonuc = {**bulgu, "yazildi": False, "yedekler": []}
    if not yaz or not birlesmeler:
        return sonuc
    for ad, yol in yollar.items():
        if yol.exists():
            sonuc["yedekler"].append(str(_senaryo.yedekle_v1(yol)))
    uygula = {"continuity": harita_uygula_continuity, "senaryo": harita_uygula_senaryo, "shotlist": harita_uygula_shotlist}
    for ad, yol in yollar.items():
        if yol.exists():
            _ortak.json_guncelle(yol, lambda v, f=uygula[ad]: f(v, birlesmeler))
    sonuc["yazildi"] = True
    return sonuc


def kayitli_ozet(cont):
    """LLM'e verilen KAYITLI kimlik blogu: 'grup: id = Turkce ad' satirlari; kayit yoksa ''."""
    satirlar = []
    for g in GRUPLAR:
        parcalar = [f"{oid} = {_kisa_ad(k if isinstance(k, dict) else {}, oid)}" for oid, k in ((cont or {}).get(g) or {}).items()]
        if parcalar:
            satirlar.append(f"{g}: " + "; ".join(parcalar))
    return "\n".join(satirlar)

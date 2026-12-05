"""Sureklilik kimlik adlarinin normallestirilmesi ve eslenmesi (arka-sokak canli testi, 05.12.2026).

Ayni varlik farkli yazimla ikinci kez kaydolmasin diye kimlik taslagi, oneri terfisi ve senaryo temizligi buradaki
kurallari kullanir:
  - plan/sahne kimligi (`sc01_sh01`, `s01`) asla karakter, mekan, nesne ya da saat kimligi olmaz;
  - `ayni_ad`: Turkce harf katlama, kesme isaretinden sonra gelen ek sozcuklerin atilmasi, sozcuk sonundaki bilinen
    Turkce/Ingilizce ekler (iyelik, hal, cogul) farki; sozcuk sayisi ayni olmali (fazladan sozcuk ayri varlik olabilir);
  - `saat_dilimi`: TR ve EN saat adlari tek sozlukte (aksam = evening);
  - `olasi_kopyalar`: kayitli verideki olasi ciftleri yalniz RAPORLAR, birlestirmez (yonetmen verisi).
Saf fonksiyonlar; dosya okumaz, yazmaz."""
import re

PLAN_KIMLIGI = re.compile(r"^(?:sc\d+_sh\d+[a-z0-9_]*|s\d+)$")
_KATLA = str.maketrans("çğıöşüâîûÇĞİÖŞÜÂÎÛ", "cgiosuaiucgiosuaiu")
# Kesme isaretinden sonra ayri sozcuk olarak kalan ekler ve anlamsiz baglaclar (katlanmis bicimde).
_DURAK = frozenset({"un", "in", "nin", "nun", "u", "i", "ni", "nu", "deki", "daki", "teki", "taki", "de", "da", "te",
                    "ta", "den", "dan", "ten", "tan", "e", "a", "ye", "ya", "ki", "ve", "ile", "bir",
                    "the", "an", "of", "at", "on", "and", "with"})
# Sozcuk sonunda kalan fark bu eklerden biriyse ayni sozcuktur (saat/saati/saatler, dukkan/dukkanin).
_EKLER = frozenset({"i", "u", "si", "su", "in", "un", "nin", "nun", "ni", "nu", "ler", "lar", "leri", "lari", "lerin",
                    "larin", "lerini", "larini", "e", "a", "ye", "ya", "de", "da", "te", "ta", "den", "dan", "ten",
                    "tan", "deki", "daki", "teki", "taki", "nde", "nda", "ndeki", "ndaki", "s", "es"})
SAAT_DILIMLERI = {
    # gece yarisi ve aksamustu ayri birer an: gece/aksam ile birlestirilmez (asiri birlestirme)
    "aksam": ("aksam", "evening"), "gece": ("gece", "night"),
    "sabah": ("sabah", "morning"), "ogle": ("ogle", "ogleyin", "noon", "midday"),
    "gunduz": ("gunduz", "day", "daytime"), "alacakaranlik": ("alacakaranlik", "dusk", "twilight"),
    "gun_batimi": ("gun batimi", "gunbatimi", "sunset"), "safak": ("safak", "gun dogumu", "dawn", "sunrise"),
    "ikindi": ("ikindi", "afternoon", "ogleden sonra"),
}
_SAAT_ESLEME = {ad: dilim for dilim, adlar in SAAT_DILIMLERI.items() for ad in adlar}
KISA_AD_SOZCUK = 6
TEK_HARF_EK_MIN_KOK = 4
OLASI_MIN_HARF = 4


def katla(metin):
    """Kucuk harf, Turkce harfler ASCII, harf/rakam disi bosluk: sozcuk listesi."""
    s = str(metin or "").replace("İ", "i").replace("I", "ı").lower().translate(_KATLA)
    return re.sub(r"[^a-z0-9]+", " ", s.replace("_", " ")).split()


def ad_sozcukleri(metin):
    return [s for s in katla(metin) if s not in _DURAK]


def plan_kimligi_mi(oid):
    return bool(PLAN_KIMLIGI.match(str(oid or "").strip().lower()))


def saat_dilimi(ad):
    return _SAAT_ESLEME.get(" ".join(ad_sozcukleri(ad)))


def sozcuk_es(a, b):
    """Ayni sozcuk mu? Birebir ya da kisasi uzununun basi ve kalan kisim bilinen bir ek."""
    if a == b:
        return True
    kisa, uzun = (a, b) if len(a) < len(b) else (b, a)
    ek = uzun[len(kisa):]
    # tek harfli ekte kok en az 4 harf: kar/kara, bal/bale ayri sozcuk; saat/saati, dukkan/dukkani ayni
    return len(kisa) >= (TEK_HARF_EK_MIN_KOK if len(ek) == 1 else 3) and uzun.startswith(kisa) and ek in _EKLER


def ayni_ad(a, b):
    sa, sb = ad_sozcukleri(a), ad_sozcukleri(b)
    return bool(sa) and len(sa) == len(sb) and all(sozcuk_es(x, y) for x, y in zip(sa, sb))


def kayit_adlari(oid, kayit):
    """Kaydin eslesmede kullanilan adlari: kimlik ve (cumle degilse) Turkce `tr` adi."""
    adlar = [str(oid)]
    tr = str((kayit or {}).get("tr") or "") if isinstance(kayit, dict) else ""
    if tr and len(ad_sozcukleri(tr)) <= KISA_AD_SOZCUK:
        adlar.append(tr)
    return adlar


def _saat_es(ad, oid, kayit):
    dilim = saat_dilimi(ad)
    return bool(dilim) and any(saat_dilimi(x) == dilim for x in kayit_adlari(oid, kayit))


def kayitli_esini_bul(grup, ad, kayitlar):
    """`ad` ayni gruptaki kayitli bir kimligin ayni varligi ise o kimlik, degilse None."""
    for oid, kayit in (kayitlar or {}).items():
        if any(ayni_ad(ad, x) for x in kayit_adlari(oid, kayit)):
            return oid
        if grup == "time_of_day" and _saat_es(ad, oid, kayit):
            return oid
    return None


def _gevsek_kapsar(kisa, uzun):
    """Kisa addaki her sozcuk uzun adda birebir ya da onek olarak geciyor (en az iki sozcuk)."""
    def es(x, y):
        k, u = (x, y) if len(x) <= len(y) else (y, x)
        return x == y or (len(k) >= OLASI_MIN_HARF and u.startswith(k))
    return len(kisa) >= 2 and all(any(es(x, y) for y in uzun) for x in kisa)


def _cift_nedeni(grup, a, ka, b, kb):
    adlar_a, adlar_b = kayit_adlari(a, ka), kayit_adlari(b, kb)
    if any(ayni_ad(x, y) for x in adlar_a for y in adlar_b):
        return "ayni ad (ek farki)"
    if grup == "time_of_day" and any(_saat_es(x, b, kb) for x in adlar_a):
        return "ayni saat dilimi"
    for x in adlar_a:
        for y in adlar_b:
            sx, sy = ad_sozcukleri(x), ad_sozcukleri(y)
            if _gevsek_kapsar(sx, sy) or _gevsek_kapsar(sy, sx):
                return f"ad ortusmesi: '{' '.join(sx)}' ~ '{' '.join(sy)}'"
    return ""


def olasi_kopyalar(cont):
    """{"ciftler": [{grup, kimlikler, neden}], "plan_kimligi": [{grup, kimlik}]}; hicbir seyi degistirmez."""
    ciftler, plan = [], []
    for grup in ("characters", "locations", "objects", "time_of_day"):
        kayitlar = {k: v for k, v in ((cont or {}).get(grup) or {}).items() if isinstance(v, dict)}
        plan += [{"grup": grup, "kimlik": k} for k in kayitlar if plan_kimligi_mi(k)]
        idler = [k for k in kayitlar if not plan_kimligi_mi(k)]
        for i, a in enumerate(idler):
            for b in idler[i + 1:]:
                neden = _cift_nedeni(grup, a, kayitlar[a], b, kayitlar[b])
                if neden:
                    ciftler.append({"grup": grup, "kimlikler": [a, b], "neden": neden})
    return {"ciftler": ciftler, "plan_kimligi": plan}


def kimlik_kes(kimlik, uzunluk=40):
    """Uzun kimlik sozcuk sinirinda kesilir; `_` ile bitmez. Sinir yoksa sert kesilir."""
    s = str(kimlik or "").strip("_")
    if len(s) <= uzunluk:
        return s
    kesik = s[:uzunluk + 1]
    sinir = kesik.rfind("_")
    return (s[:sinir] if sinir > 0 else s[:uzunluk]).strip("_")

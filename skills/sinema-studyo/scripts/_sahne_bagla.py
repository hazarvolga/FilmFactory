"""Senaryo sahnelerini kayitli kimliklere kuralla (modelsiz) baglar ve sekans (perde) onerir (arka-sokak, 05.12.2026).

Kucuk yerel model gecis 2'de `karakterler: []` dondurebiliyor ve kayitli varligi yeni oneri diye yaziyordu. Burada:
  - `kimlikleri_coz`: kayitli bir kimligin ayni varligi olan yeni oneri o kimlige baglanir; sahne metninde (baslik, ozet,
    olay, replik sahibi) adi gecen kayitli karakter `karakterler`e eklenir. Yonetmenin dolu alani ezilmez.
  - `baglanmamis_karakterler`: mevcut senaryo icin rapor (baglanti denetimi uyarisi).
  - `perde_oner`: hicbir sahnede perde yoksa uc perde (ilk ceyrek kurulum, son ceyrek doruk); varsa bos doner.
Saf fonksiyonlar; girdi degismez."""
import re

import _kimlik_ad

GRUP = {"karakter": "characters", "mekan": "locations", "saat": "time_of_day", "nesne": "objects"}
SAHNE_ALANI = {"characters": ("karakterler", True), "locations": ("mekan", False),
               "objects": ("nesneler", True), "time_of_day": ("saat", False)}
PERDE_KURULUM, PERDE_CATISMA, PERDE_DORUK = 1, 2, 3
MIN_UC_PERDE_SAHNE = 3


_SOZCUK = re.compile(r"[^\W\d_]+|\d+")
_CUMLE_SONU = ".!?…:;"


def _parcalar(sahne):
    """(metin, ad_alani, baslik_mi): ad alanlari (replik sahibi, serbest beyan karakteri) yalniz ad tasir, ilk sozcugu de
    kanittir. Baslik her sozcugu buyuk harfle yazar: buyuk harfi kanit sayilmaz, yalniz cok sozcuklu ad eslesmesine katilir."""
    out = [(sahne.get("baslik"), False, True)] + [(sahne.get(k), False, False) for k in ("ozet", "olay")]
    out += [(r.get("kim"), True, False) for r in sahne.get("replik") or [] if isinstance(r, dict)]
    sb = sahne.get("serbest_beyan") if isinstance(sahne.get("serbest_beyan"), dict) else {}
    out += [(x, True, False) for x in sb.get("karakterler") or [] if isinstance(x, str)]
    return [(str(m), ad, baslik) for m, ad, baslik in out if m]


def metin_sozcukleri(sahne):
    """[(katlanmis_sozcuk, buyuk_harf, cumle_basi, ad_alani)] sahne metni sirasiyla."""
    sozcukler = []
    for metin, ad_alani, baslik_mi in _parcalar(sahne):
        for m in _SOZCUK.finditer(metin):
            onceki = metin[:m.start()].rstrip()
            cumle_basi = not onceki or onceki[-1] in _CUMLE_SONU
            for w in _kimlik_ad.ad_sozcukleri(m.group()):
                sozcukler.append((w, m.group()[0].isupper() and not baslik_mi, cumle_basi, ad_alani))
    return sozcukler


def _tek_sozcuk_kanit(eslesen, oid_mi):
    """Tek sozcuklu ad icin kanit. Kimlik (oid) yalniz ad alaninda (replik sahibi, serbest beyan karakteri) eslesir.
    TR adi: ad alaninda, cumle icinde buyuk harfle ya da en az iki buyuk harfli geciste kanittir; cumle basindaki
    tek buyuk harf belirsizdir ("Deniz kenarinda yurur.")."""
    if any(ad_alani for _, _, _, ad_alani in eslesen):
        return True
    if oid_mi:
        return False
    buyuk = [t for t in eslesen if t[1]]
    return any(not cumle_basi for _, _, cumle_basi, _ in buyuk) or len(buyuk) >= 2


def _adi_geciyor(sozcukler, ad, oid_mi=False):
    """Cok sozcuklu ad: sozcukler sirayla gecmeli. Tek sozcuklu ad: `_tek_sozcuk_kanit`."""
    ad_s = _kimlik_ad.ad_sozcukleri(ad)
    if not ad_s or sum(len(s) for s in ad_s) < 3:
        return False
    if len(ad_s) == 1:
        return _tek_sozcuk_kanit([t for t in sozcukler if _kimlik_ad.sozcuk_es(ad_s[0], t[0])], oid_mi)
    n = len(ad_s)
    duz = [t[0] for t in sozcukler]
    return any(all(_kimlik_ad.sozcuk_es(a, m) for a, m in zip(ad_s, duz[i:i + n])) for i in range(len(duz) - n + 1))


def metinde_gecen_karakterler(sahne, karakterler):
    """Sahne metninde adi (kimlik ya da kisa TR adi) gecen kayitli karakter kimlikleri, kayit sirasiyla."""
    sozcukler = metin_sozcukleri(sahne)
    return [kid for kid, kayit in (karakterler or {}).items()
            if any(_adi_geciyor(sozcukler, ad, oid_mi=(k == 0))
                   for k, ad in enumerate(_kimlik_ad.kayit_adlari(kid, kayit)))]


def _ekle(sahne, grup, kid):
    alan, liste = SAHNE_ALANI[grup]
    if liste:
        mevcut = list(sahne.get(alan) or [])
        return {**sahne, alan: mevcut if kid in mevcut else [*mevcut, kid]}
    return sahne if sahne.get(alan) else {**sahne, alan: kid}


def kimlikleri_coz(sahne, cont, gecis=2):
    """Yeni sahne: kayitli esi olan oneriler baglanir, metinde gecen kayitli karakterler eklenir."""
    yeni = dict(sahne)
    kalan = []
    for y in sahne.get("yeni_oneriler") or []:
        grup = GRUP.get(str((y or {}).get("tur") or "")) if isinstance(y, dict) else None
        kayitlar = (cont or {}).get(grup) if grup else None
        es = _kimlik_ad.kayitli_esini_bul(grup, y.get("ad"), kayitlar) if isinstance(kayitlar, dict) else None
        if es:
            yeni = _ekle(yeni, grup, es)
        else:
            kalan.append(y)
    for kid in metinde_gecen_karakterler(yeni, (cont or {}).get("characters")):
        yeni = _ekle(yeni, "characters", kid)
    if isinstance(cont, dict):
        import _plan_bagla
        bag = _plan_bagla.sahneyi_bagla(yeni, cont)
        if bag["mekan"] and not yeni.get("mekan"):
            yeni["mekan"] = bag["mekan"]
        if bag["saat"] and not yeni.get("saat"):
            yeni["saat"] = bag["saat"]
        for nid in bag["nesneler"]:
            yeni = _ekle(yeni, "objects", nid)
    yeni["yeni_oneriler"] = kalan
    if gecis == 2:
        yeni["kimlik_kilitli"] = not kalan
    return yeni


def baglanmamis_karakterler(sahneler, cont):
    """{sahne_id: [kimlik]}: metinde gecen ama `karakterler`e baglanmamis kayitli karakterler."""
    rapor = {}
    for s in sahneler or []:
        if not isinstance(s, dict) or not s.get("id"):
            continue
        bagli = set(s.get("karakterler") or [])
        eksik = [k for k in metinde_gecen_karakterler(s, (cont or {}).get("characters")) if k not in bagli]
        if eksik:
            rapor[s["id"]] = eksik
    return rapor


def cozulen_karakter_onerileri(sahne, karakterler, eklenen=()):
    """Sahnenin `yeni_oneriler`indeki karakter onerilerinden, sahneye bagli (ya da eklenecek) kayitli karaktere
    cozulenlerin adlari. Mekan/saat/nesne onerilerine bakilmaz."""
    bagli = {*(sahne.get("karakterler") or []), *eklenen}
    return [y.get("ad") for y in sahne.get("yeni_oneriler") or []
            if isinstance(y, dict) and y.get("tur") == "karakter"
            and _kimlik_ad.kayitli_esini_bul("characters", y.get("ad"), karakterler or {}) in bagli]


def perde_oner(sahneler):
    """{sahne_id: perde}; bir sahnede bile perde varsa (yonetmen ya da plan listesi) bos: var olana dokunulmaz."""
    gecerli = [s for s in sahneler or [] if isinstance(s, dict) and s.get("id")]
    if not gecerli or any(str(s.get("perde") or "").strip() for s in gecerli):
        return {}
    n = len(gecerli)
    if n < MIN_UC_PERDE_SAHNE:
        return {s["id"]: PERDE_KURULUM for s in gecerli}
    ceyrek = max(1, int(n / 4 + 0.5))
    return {s["id"]: PERDE_KURULUM if i < ceyrek else PERDE_DORUK if i >= n - ceyrek else PERDE_CATISMA
            for i, s in enumerate(gecerli)}

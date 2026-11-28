"""Gerceklik kritik nesne: gercek kaynak gorsel bulma (Wikimedia Commons), lisans suzgeci ve goru modeliyle eleme.

Gemi, arac, yapi, silah, donem esyasi gibi nesnelerde gorsel model yapiyi bilmedigi icin referans sifirdan cizilince karikatur
kopyalanir (27.11 Kalyon denemesi). Bu modul referansin TURETILECEGI gercek gorseli bulur:
  sorgular     yerel dil modeli 1-3 Ingilizce arama sorgusu uretir
  ara/ayikla   Commons API (generator=search, ns=6, extmetadata); PDF, kucuk gorsel ve lisanssiz kayit elenir
  puanla       yerel goru modeli 0-10 puan + Turkce gerekce (tek nesne, net, tarife uygun)
  kaynak_bul   indirir (1024 px onizleme), puanlar, kunyeyi yanina yazar, en fazla EN_FAZLA aday birakir
  kaynak_sec   yonetmen ya da pilot secer (`kaynak: yonetmen|otomatik`)
Lisans: yalniz Public Domain / CC0 / CC BY / CC BY-SA (NC ve ND yok). Kunye `<dosya>.kaynak.json`: baslik, sayfa, yazar, lisans.
Gizlilik: dis servise yalniz nesne sorgusu gider (film adi ya da kullanici bilgisi gitmez); istemci adi geneldir.
"""
import html
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import _ortak
import _referans
import _yorumcu

API = "https://commons.wikimedia.org/w/api.php"
SAYFA = "https://commons.wikimedia.org/wiki/File:"
UA = "FilmFactoryReferenceSearch/1.0"
IZINLI_MIME = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
MIN_GENISLIK = 700
MAKS_BAYT = 12 * 1024 * 1024
ESIK_SEC = 6          # pilot yalniz bu puan ve ustunu otomatik secer
ESIK_GOSTER = 4       # bunun altindaki aday galeride gosterilmez, dosyasi silinir
EN_FAZLA = 4
MAKS_PUANLANAN = 9    # goru modeli cagrisi siniri (olculdu: ~0,3-1 sn/gorsel)
KLASOR = "01_bible/referans/nesne"
UZANTILAR = ("jpg", "jpeg", "png", "webp")


class KaynakHatasi(Exception):
    """Ag ya da model erisilemedi; uygun aday olmamasi hata degil (bos liste + kaynak_yok)."""


def lisans_uygun(ad):
    k = str(ad or "").strip().lower()
    if not k or re.search(r"(^|[\s-])(nc|nd)([\s-]|$)", k):
        return False
    return k.startswith(("public domain", "cc0", "cc by", "cc-by", "pd"))


def _duz(metin):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", str(metin or "")))).strip()


def ayikla(ham):
    """Commons yanitindan uygun adaylar (sira korunur): yalniz JPEG/PNG/WebP, >= MIN_GENISLIK, izinli lisans, onizleme var."""
    sayfalar = ((ham or {}).get("query") or {}).get("pages") or {}
    out = []
    for p in sorted(sayfalar.values(), key=lambda x: x.get("index", 10 ** 6)):
        ii = (p.get("imageinfo") or [{}])[0]
        if ii.get("mime") not in IZINLI_MIME or int(ii.get("width") or 0) < MIN_GENISLIK or not ii.get("thumburl"):
            continue
        em = ii.get("extmetadata") or {}

        def v(k, em=em):
            return str((em.get(k) or {}).get("value") or "")

        if not lisans_uygun(v("LicenseShortName")):
            continue
        baslik = str(p.get("title") or "").removeprefix("File:")
        out.append({"baslik": baslik, "sayfa_url": SAYFA + urllib.parse.quote(baslik.replace(" ", "_"), safe="_().,-'!"),
                    "dosya_url": ii["thumburl"], "mime": ii["mime"], "genislik": int(ii.get("width") or 0),
                    "yazar": _duz(v("Artist")), "lisans": v("LicenseShortName").strip(), "lisans_url": v("LicenseUrl").strip(),
                    "aciklama": _duz(v("ImageDescription"))[:300]})
    return out


def _getir(url, timeout=25):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310  (yalniz https, sabit alan adlari)
        return r.read(MAKS_BAYT + 1)


def ara(sorgu, limit=8, getir=None):
    params = {"action": "query", "format": "json", "generator": "search", "gsrsearch": sorgu, "gsrnamespace": 6,
              "gsrlimit": limit, "prop": "imageinfo", "iiprop": "url|size|mime|extmetadata", "iiurlwidth": 1024,
              "iiextmetadatafilter": "LicenseShortName|LicenseUrl|Artist|ImageDescription"}
    try:
        return ayikla(json.loads((getir or _getir)(API + "?" + urllib.parse.urlencode(params))))
    except (OSError, ValueError) as exc:
        raise KaynakHatasi(f"Commons erisilemedi: {exc}") from exc


SORGU_SISTEM = """You help find real reference images on Wikimedia Commons. From the object description write 3 short ENGLISH
search queries that would find real photographs, museum models, paintings or engravings of this kind of object. Commons search
matches file descriptions, so SHORT plain queries work best (2-3 words: the plain object name plus a medium, for example
"galleon ship painting", "galleon model museum", "warship engraving"). Put an era or a nation in at most ONE query: long or very
specific queries return nothing and adjectives such as Ottoman match unrelated places. English only. Return only the JSON."""
SORGU_SEMA = {"type": "object", "additionalProperties": False, "required": ["sorgular"],
              "properties": {"sorgular": {"type": "array", "items": {"type": "string"}}}}


def sorgular(tarif, gonder=None):
    govde = {"model": _yorumcu._model(), "temperature": 0, "max_tokens": 200,
             "messages": [{"role": "system", "content": SORGU_SISTEM}, {"role": "user", "content": str(tarif)}],
             "response_format": {"type": "json_schema", "json_schema": {"name": "sorgular", "strict": True, "schema": SORGU_SEMA}}}
    gonder = gonder or (lambda g: _yorumcu._post("/v1/chat/completions", g))
    try:
        ham = json.loads(gonder(govde)["choices"][0]["message"]["content"]).get("sorgular") or []
    except (OSError, ValueError, KeyError, IndexError, TypeError) as exc:
        raise KaynakHatasi(f"Yerel dil modeli sorgu uretemedi: {exc}") from exc
    out = []
    for q in [str(x).strip() for x in ham][:3]:
        if q and q not in out and not _yorumcu._turkce_kalan(q, set()):
            out.append(q)
    return out


PUAN_SEMA = {"type": "object", "additionalProperties": False, "required": ["puan", "gerekce"],
             "properties": {"puan": {"type": "integer"}, "gerekce": {"type": "string"}}}


def puanla(yol, tarif, gonder=None):
    istem = (f"Rate from 0 to 10 how well this image can serve as a realistic visual reference for: {tarif}. "
             "Reward: one clear main subject that matches the description, realistic photograph, museum model or accurate "
             "illustration, subject large and sharp. Penalise: scanned book pages or text, collages, cartoons, toys, wrong or "
             "different subject, tiny or cropped subject. Reply as JSON; gerekce = one short sentence in Turkish.")
    ham = _referans.goru_json(yol, istem, PUAN_SEMA, "kaynak_puani", gonder=gonder, max_tokens=120)
    return {"puan": max(0, min(10, int(ham["puan"]))), "gerekce": str(ham.get("gerekce") or "").strip()[:200]}


def _cont(film):
    return _ortak.json_oku(Path(film) / "continuity.json", {}) or {}


def _nesne_guncelle(film, nesne, **alanlar):
    """continuity.json objects.<nesne> alanlarini gunceller; None deger alani siler."""
    cont = _cont(film)
    kayit = (cont.get("objects") or {}).get(nesne)
    if kayit is None:
        raise ValueError(f"nesne kayitli degil: {nesne}")
    kayit = dict(kayit) if isinstance(kayit, dict) else {"description": str(kayit)}
    for k, v in alanlar.items():
        if v is None:
            kayit.pop(k, None)
        else:
            kayit[k] = v
    _ortak.json_yaz(Path(film) / "continuity.json", {**cont, "objects": {**cont["objects"], nesne: kayit}})


def kritik_isaretle(film, nesne, kritik, kaynak="yonetmen"):
    """Gerceklik kritik isaretini yazar (yonetmen karari modelinkinin ustundedir)."""
    _nesne_guncelle(film, nesne, kritik=bool(kritik), kritik_kaynak=kaynak)


def tarif_yaz(film, nesne, metin):
    """Yonetmenin onayladigi Ingilizce tarifi nesnenin `description` alanina yazar (diger alanlar korunur)."""
    _nesne_guncelle(film, nesne, description=str(metin).strip())


def yok_isaretle(film, nesne, neden):
    _nesne_guncelle(film, nesne, kaynak_yok=neden)


def _sonraki_no(klasor, nesne):
    n = 1
    while any((klasor / f"{nesne}__foto__{n}.{e}").exists() for e in UZANTILAR):
        n += 1
    return n


def _sil(yol):
    for p in (yol, yol.with_name(yol.name + ".kaynak.json")):
        p.unlink(missing_ok=True)


def donusumlu(listeler):
    """Sorgu listelerini donusumlu birlestirir (a1 b1 c1 a2 ...): gurultulu ilk sorgu puanlama butcesini doldurmasin."""
    out = []
    for i in range(max((len(x) for x in listeler), default=0)):
        out.extend(x[i] for x in listeler if i < len(x))
    return out


def kaynak_bul(film, nesne, tarif, getir=None, gonder=None, sorgu=None):
    """Adaylari indirir, puanlar; puani yuksekten dusuge EN_FAZLA kayit doner ([] = uygun aday yok, kaynak_yok yazilir).
    Ag ya da goru modeli erisilemezse KaynakHatasi (diskte aday birakmaz)."""
    film = Path(film).resolve()
    liste = [sorgu] if sorgu else sorgular(tarif, gonder=gonder)
    if not liste:
        raise KaynakHatasi("Arama sorgusu uretilemedi.")
    por_sorgu, gorulen, hatalar = [], set(), []
    for q in liste:
        try:
            bulunan = ara(q, getir=getir)
        except KaynakHatasi as exc:
            hatalar.append(str(exc))
            continue
        yeni = []
        for a in bulunan:
            if a["baslik"] not in gorulen:
                gorulen.add(a["baslik"])
                yeni.append({**a, "sorgu": q})
        por_sorgu.append(yeni)
    adaylar = donusumlu(por_sorgu)
    if not adaylar and len(hatalar) == len(liste):
        raise KaynakHatasi(hatalar[0])
    klasor = film / KLASOR
    kayitlar, yazilan = [], []
    try:
        for a in adaylar[:MAKS_PUANLANAN]:
            try:
                veri = (getir or _getir)(a["dosya_url"])
            except (OSError, ValueError):
                continue
            if not veri or len(veri) > MAKS_BAYT:
                continue
            klasor.mkdir(parents=True, exist_ok=True)
            yol = klasor / f"{nesne}__foto__{_sonraki_no(klasor, nesne)}.{IZINLI_MIME[a['mime']]}"
            yol.write_bytes(veri)
            yazilan.append(yol)
            try:
                puan = puanla(yol, tarif, gonder=gonder)
            except OSError as exc:
                raise KaynakHatasi(f"Yerel goru modeline ulasilamadi: {exc}") from exc
            except (ValueError, KeyError, TypeError):
                puan = {"puan": 0, "gerekce": "goru modeli puanlayamadi"}
            kunye = {k: a[k] for k in ("baslik", "sayfa_url", "dosya_url", "yazar", "lisans", "lisans_url", "aciklama", "sorgu")}
            kunye.update(puan=puan["puan"], gerekce=puan["gerekce"], durum="aday")
            _ortak.json_yaz(yol.with_name(yol.name + ".kaynak.json"), kunye)
            kayitlar.append({"dosya": yol.relative_to(film).as_posix(), **kunye})
    except KaynakHatasi:
        for y in yazilan:
            _sil(y)
        raise
    kayitlar.sort(key=lambda k: k["puan"], reverse=True)
    tutulan = [k for k in kayitlar if k["puan"] >= ESIK_GOSTER][:EN_FAZLA]
    for k in kayitlar:
        if k not in tutulan:
            _sil(film / k["dosya"])
    if not tutulan:
        yok_isaretle(film, nesne, "uygun aday bulunamadi")
        return []
    _nesne_guncelle(film, nesne, kaynak_yok=None)
    return tutulan


def en_iyi(kayitlar):
    uygun = [k for k in kayitlar if k.get("puan", 0) >= ESIK_SEC]
    return max(uygun, key=lambda k: k["puan"]) if uygun else None


def kaynaklari_oku(film, nesne):
    film = Path(film).resolve()
    out = []
    for p in sorted((film / KLASOR).glob(f"{nesne}__foto__*.kaynak.json")):
        kunye = _ortak.json_oku(p, {}) or {}
        out.append({"dosya": p.with_name(p.name.removesuffix(".kaynak.json")).relative_to(film).as_posix(), **kunye})
    return sorted(out, key=lambda k: k.get("puan", 0), reverse=True)


def kaynak_sec(film, nesne, dosya, kaynak):
    """Secili kaynagi sureklilige yazar, kunyede durum=secili isaretler. Baska nesnenin ya da klasor disi dosya reddedilir."""
    film = Path(film).resolve()
    if kaynak not in ("otomatik", "yonetmen"):
        raise ValueError("kaynak otomatik ya da yonetmen olmali")
    p = (film / dosya).resolve()
    if (film / KLASOR).resolve() not in p.parents or not p.name.startswith(f"{nesne}__foto__") or not p.exists() \
            or not p.with_name(p.name + ".kaynak.json").exists():
        raise ValueError("secilen dosya bu nesnenin kaynak adaylarindan biri degil")
    for k in kaynaklari_oku(film, nesne):
        yol = film / k["dosya"]
        kunye = _ortak.json_oku(yol.with_name(yol.name + ".kaynak.json"), {})
        _ortak.json_yaz(yol.with_name(yol.name + ".kaynak.json"), {**kunye, "durum": "secili" if yol == p else "aday"})
    rel = p.relative_to(film).as_posix()
    _nesne_guncelle(film, nesne, kaynak_secili=rel, kaynak_secim=kaynak, kaynak_yok=None)
    return next(k for k in kaynaklari_oku(film, nesne) if k["dosya"] == rel)

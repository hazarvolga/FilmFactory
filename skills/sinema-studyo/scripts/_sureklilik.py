"""Sureklilik onerisi (yerel dil modeli): brief + anlatim + (varsa) senaryo -> karakter, mekan, nesne, saat, kilitler.

Pilot (`hikaye sureklilik --yaz`) ve GUI (`/continuity/draft`) ayni cekirdegi kullanir. Senaryo yalniz
continuity.json kimliklerini kullanabildigi icin bu oneri senaryodan ONCE calisir (ogrenilenler.md, debug Faz A).
Tarifler goruntu ve video istemlerine gider: Ingilizce olmayan tarif alinmaz ve uyari olarak doner.
Hatalar `OneriHatasi(kod, mesaj)` ile doner; kod HTTP benzeridir (422 girdi, 502 yanit, 503 model kapali).
"""
import json
import re
import urllib.error
from pathlib import Path

import _muhendislik
import _ortak
import _yorumcu

GRUPLAR = ("characters", "locations", "objects", "time_of_day")
KILITLER = ("capture_lock", "grade_lock")
NESNE_TURLERI = ("tasit", "yapi", "silah", "donem_esya", "urun", "arac_gerec", "diger")
# gercekcilik kritik: gorsel model yapiyi bilmedigi icin sifirdan cizim karikatur verir (27.11 Kalyon denemesi);
# referans gercek bir kaynaktan turetilir (_kaynak.py). Karar modele degil bu listeye aittir: model yalniz turu secer.
KRITIK_TURLER = {"tasit", "yapi", "silah", "donem_esya"}
ID_TEMIZ = str.maketrans("çğıöşüâîÇĞİÖŞÜ", "cgiosuaicgiosu")
MAX_GIRDI = 12000
MAX_ANLATIM = 8000

SISTEM = """You are a film continuity supervisor. From the brief (Turkish), the director's story and the shot list,
propose what must stay the same in every shot. Write every description in ENGLISH, short (one noun phrase, max 25 words),
concrete and visual.
- characters: every person or creature that appears on screen (named or described in the story); none if the brief forbids people.
- locations: each distinct place, including its built parts (columns, walls, floors, beams, scaffolding, landscape):
  those belong to the location description, never to objects.
- objects: each distinct hero object the story handles or shows: product, hand-held tool, device, vehicle, scale model
  or diagram. For every object also pick tur: tasit (ship, car, aircraft, train), yapi (a standalone landmark or building
  shown as the subject), silah (weapon), donem_esya (historical artifact or period costume piece), urun (consumer product),
  arac_gerec (hand tool, gadget, device), diger. Always state its real-world size and how it is held or placed (e.g. "hand-held 11-inch rugged tablet",
  "A1 printed drawing sheet on a table").
  EXCEPTION to the short-description rule: for tur tasit, yapi, silah or donem_esya the image model does not know the exact
  structure, so write a 30 to 60 words visual specification instead: exact counts (masts, gun ports, wheels, towers),
  main colours, materials, silhouette and proportions, the distinctive details, and the era or nation. Example: "colossal
  pitch-black 58-gun three-masted 17th-century Ottoman war galleon with clean symmetrical square rigging, tall straight
  wooden masts, billowed dark reefed sails, a high carved stern castle with warm glowing lanterns and a long bowsprit".
- time_of_day: each distinct time and weather.
- id: short lowercase snake_case (e.g. "rainy_kitchen", "early_morning_rain", "ifc_wireframe_model").
- capture_lock: camera and lens language for every frame. grade_lock: neutral colour and contrast (no stylized look).
- plan_baglari: for each shot id, the location id, the time id and the character ids it uses ("" or [] if none).
Return only the JSON."""

_OGE = {"type": "object", "additionalProperties": False, "required": ["id", "tarif"],
        "properties": {"id": {"type": "string"}, "tarif": {"type": "string"}}}
_OGE_NESNE = {"type": "object", "additionalProperties": False, "required": ["id", "tarif", "tur"],
              "properties": {"id": {"type": "string"}, "tarif": {"type": "string"},
                             "tur": {"type": "string", "enum": list(NESNE_TURLERI)}}}
SEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": [*GRUPLAR, *KILITLER, "plan_baglari"],
    "properties": {
        **{g: {"type": "array", "items": _OGE_NESNE if g == "objects" else _OGE} for g in GRUPLAR},
        **{k: {"type": "string"} for k in KILITLER},
        "plan_baglari": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "required": ["shot", "location", "time", "characters"],
            "properties": {"shot": {"type": "string"}, "location": {"type": "string"}, "time": {"type": "string"},
                           "characters": {"type": "array", "items": {"type": "string"}}}}},
    },
}


class OneriHatasi(Exception):
    def __init__(self, kod, mesaj):
        super().__init__(mesaj)
        self.kod = kod
        self.mesaj = mesaj


def temiz_id(deger):
    s = re.sub(r"[^a-z0-9]+", "_", str(deger).translate(ID_TEMIZ).lower()).strip("_")
    return s[:40]


def _girdi(brief_md, shots, anlatim=""):
    planlar = [{k: s.get(k, "") for k in ("id", "purpose", "size", "location", "time", "characters", "lighting", "mood")}
               for s in shots]
    hikaye = f"STORY (director's own words):\n{anlatim.strip()[:MAX_ANLATIM]}\n\n" if anlatim.strip() else ""
    metin = f"BRIEF:\n{brief_md.strip()}\n\n{hikaye}SHOTS:\n{json.dumps(planlar, ensure_ascii=False)}"
    return metin[:MAX_GIRDI + MAX_ANLATIM]


def _ingilizce_mi(metin, adlar):
    return not _yorumcu._turkce_kalan(metin, adlar)


def oner(brief_md, shots, gonder=None, anlatim=""):
    """{oneri: {...}, uyarilar: [...]} doner; hicbir sey kaydetmez."""
    if not brief_md.strip():
        raise OneriHatasi(422, "Once brief'i doldurun; oneri briefden hazirlanir.")
    govde = {
        "model": _yorumcu._model(), "temperature": 0, "max_tokens": 2400,
        "messages": [{"role": "system", "content": SISTEM}, {"role": "user", "content": _girdi(brief_md, shots, anlatim)}],
        "response_format": {"type": "json_schema",
                            "json_schema": {"name": "sureklilik_onerisi", "strict": True, "schema": SEMA}},
    }
    gonder = gonder or (lambda g: _yorumcu._post("/v1/chat/completions", g))
    try:
        ham = json.loads(gonder(govde)["choices"][0]["message"]["content"])
    except (urllib.error.URLError, OSError) as exc:
        raise OneriHatasi(503, "Yerel dil modeline ulasilamadi (MLX-Serve kapali olabilir).") from exc
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise OneriHatasi(502, "Dil modelinin yaniti okunamadi; tekrar deneyin.") from exc
    return temizle(ham, brief_md, {s.get("id") for s in shots})


def temizle(ham, brief_md, plan_idleri):
    if not isinstance(ham, dict):
        raise OneriHatasi(502, "Dil modelinin yaniti beklenen bicimde degil.")
    adlar = _yorumcu._ozel_adlar(brief_md)
    uyarilar = []
    oneri = {}
    for g in GRUPLAR:
        ogeler = {}
        for oge in ham.get(g) or []:
            oid, tarif = temiz_id((oge or {}).get("id", "")), str((oge or {}).get("tarif", "")).strip()
            if not oid or not tarif or oid in ogeler:
                continue
            if not _ingilizce_mi(tarif, adlar):
                uyarilar.append(f"{oid}: tarif Ingilizce degil, alinmadi")
                continue
            ogeler[oid] = tarif
        oneri[g] = ogeler
        if g == "objects":
            turler = {}
            for oge in ham.get(g) or []:
                oid = temiz_id((oge or {}).get("id", ""))
                tur = str((oge or {}).get("tur") or "").strip()
                if oid in ogeler and tur:
                    turler[oid] = tur if tur in NESNE_TURLERI else "diger"
            oneri["nesne_turleri"] = turler
    for kilit in KILITLER:
        deger = str(ham.get(kilit, "")).strip()
        oneri[kilit] = deger if deger and _ingilizce_mi(deger, adlar) else ""
    baglar = []
    for b in ham.get("plan_baglari") or []:
        if not isinstance(b, dict) or b.get("shot") not in plan_idleri:
            continue
        loc, zaman = temiz_id(b.get("location", "")), temiz_id(b.get("time", ""))
        karakter = [temiz_id(c) for c in b.get("characters") or [] if temiz_id(c) in oneri["characters"]]
        baglar.append({"shot": b["shot"],
                       "location": loc if loc in oneri["locations"] else "",
                       "time": zaman if zaman in oneri["time_of_day"] else "",
                       "characters": karakter})
    oneri["plan_baglari"] = baglar
    return {"oneri": oneri, "uyarilar": uyarilar}


ZENGIN_MIN_KELIME, ZENGIN_MAKS_KELIME = 15, 120

ZENGIN_SISTEM = """You are a film production designer. Rewrite the object description as a 30 to 60 words visual specification in ENGLISH
(50 to 80 words for a ship or vehicle) for an image model that does not know this kind of object. Include exact counts, main
colours, materials, shape and proportions, the distinctive details and the era or nation. Cover every item of the engineering
checklist below when one is given. Never use the word silhouette: it makes the model draw a flat shape instead of the object.
Keep every fact already in the current description or the structure card; never add weather, lighting, sea, smoke or any scene
element. One flowing noun phrase, no list, no sentence about the film. Return only the JSON."""
ZENGIN_SEMA = {"type": "object", "additionalProperties": False, "required": ["tarif"], "properties": {"tarif": {"type": "string"}}}


def tarif_kelime(kayit):
    """Nesne girdisinin (metin ya da sozluk) Ingilizce tarif kelime sayisi."""
    if isinstance(kayit, dict):
        kayit = kayit.get("description") or kayit.get("lock_tokens") or kayit.get("tarif") or ""
    return len(str(kayit or "").split())


GEMI = ("ship", "galleon", "boat", "vessel", "frigate", "gemi*", "kalyon*", "tekne*")
ZENGIN_DENEME = 3


def gemi_mi(*metinler):
    t = " ".join(str(m or "") for m in metinler)
    return any(_muhendislik.sozcuk_var(k, t) for k in GEMI)


def _tablo_turleri():
    """Muhendislik tablosunun turleri; tablo okunamazsa (elle duzenleme hatasi) bos: kontrol listesi olmadan devam edilir."""
    try:
        return _muhendislik.yukle()["turler"]
    except (ValueError, OSError):
        return {}


def tur_cikar(tur, *metinler):
    """Kayitli tur tabloda varsa o; tur BOSSA (eski filmler) gemi sozcuklerinden 'tasit'; baska turde ya da eslesme yoksa None."""
    tablo = _tablo_turleri()
    if tur in tablo:
        return tur
    if tur:                      # siniflandirici baska bir tur secti (urun, arac_gerec, diger): metinden tur uydurulmaz
        return None
    return "tasit" if gemi_mi(*metinler) else None


def alt_tur(tur, nesne, tarif, kart=""):
    cikarilan = tur_cikar(tur, nesne, tarif, kart)
    if not cikarilan:
        return None
    try:
        return _muhendislik.alt_tur(_muhendislik.yukle(), cikarilan, nesne, tarif, kart)
    except (ValueError, OSError):
        return None


def zengin_sistem(tur, nesne="", tarif="", kart=""):
    """Temel kural + (varsa) tur/alt tur muhendislik kontrol listesi ve dogrulanmis gercekler."""
    alt = alt_tur(tur, nesne, tarif, kart)
    return ZENGIN_SISTEM + ("\n\n" + _muhendislik.istem_blogu(alt) if alt else "")


def _tarif_iste(govde, gonder):
    try:
        metin = str(json.loads(gonder(govde)["choices"][0]["message"]["content"]).get("tarif") or "").strip()
    except (urllib.error.URLError, OSError) as exc:
        raise OneriHatasi(503, "Yerel dil modeline ulasilamadi (MLX-Serve kapali olabilir).") from exc
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise OneriHatasi(502, "Dil modelinin yaniti okunamadi; tekrar deneyin.") from exc
    if _yorumcu._turkce_kalan(metin, set()):
        raise OneriHatasi(502, "Model Turkce harf iceren bir tarif yazdi; tekrar deneyin.")
    kelime = tarif_kelime(metin)
    if not ZENGIN_MIN_KELIME <= kelime <= ZENGIN_MAKS_KELIME:
        raise OneriHatasi(502, f"Model beklenmedik uzunlukta tarif yazdi ({kelime} kelime); tekrar deneyin.")
    return metin


def zenginlestir(nesne, tarif, tur="", yapi=None, gonder=None):
    """Mevcut kisa tarifi gorsel sartnameye genisletir (kayit YAPMAZ; yonetmen onaylar). Tasitta (gemi: kic, yelken, donanim)
    eksik sartname geri bildirimle en fazla ZENGIN_DENEME kez yeniden istenir; hala zayifsa en uzun aday doner.
    OneriHatasi: 502 yanit, 503 model."""
    kart = "; ".join(f"{o['ad']}: {o['deger']}" for o in yapi or [])
    mesaj = (f"OBJECT: {nesne}\nKIND: {tur or 'unknown'}\nCURRENT DESCRIPTION: {tarif}\n"
             + (f"STRUCTURE CARD (must stay true): {kart}\n" if kart else ""))
    alt = alt_tur(tur, nesne, tarif, kart)
    sistem = zengin_sistem(tur, nesne, tarif, kart)
    mesajlar = [{"role": "system", "content": sistem}, {"role": "user", "content": mesaj}]
    gonder = gonder or (lambda g: _yorumcu._post("/v1/chat/completions", g))
    en_iyi, en_iyi_eksik = "", None
    for deneme in range(ZENGIN_DENEME):
        govde = {"model": _yorumcu._model(), "temperature": 0, "max_tokens": 700, "messages": mesajlar,
                 "response_format": {"type": "json_schema", "json_schema": {"name": "zengin_tarif", "strict": True, "schema": ZENGIN_SEMA}}}
        try:
            metin = _tarif_iste(govde, gonder)
        except OneriHatasi:
            if en_iyi:           # onceki yeterli yanit varsa sonraki denemenin hatasi onu bozmaz
                break
            raise
        eksik = _muhendislik.eksikler(metin, alt) if alt else []
        if en_iyi_eksik is None or (len(eksik), -tarif_kelime(metin)) < (len(en_iyi_eksik), -tarif_kelime(en_iyi)):
            en_iyi, en_iyi_eksik = metin, eksik
        if not eksik:
            break
        mesajlar = mesajlar + [{"role": "assistant", "content": json.dumps({"tarif": metin})},
                               {"role": "user", "content": "That specification is too weak: " + "; ".join(eksik)
                                + ". Rewrite it fixing exactly that; keep every fact already given. Return only the JSON."}]
    return en_iyi


def yaz(film, oneri, kaynak="otomatik"):
    """Oneriyi continuity.json'a ekler: var olan kimlik ve dolu kilit ASLA ezilmez. Eklenen (grup, id) listesi doner."""
    film = Path(film)
    yol = film / "continuity.json"
    cont = _ortak.json_oku(yol, {}) or {}
    eklenen = []
    yeni = dict(cont)
    for g in GRUPLAR:
        grup = dict(cont.get(g) or {})
        for oid, tarif in (oneri.get(g) or {}).items():
            if oid in grup:
                continue
            grup[oid] = {"description": tarif, "kaynak": kaynak}
            tur = (oneri.get("nesne_turleri") or {}).get(oid) if g == "objects" else None
            if tur:
                grup[oid].update(tur=tur, kritik=tur in KRITIK_TURLER, kritik_kaynak="model")
            eklenen.append((g, oid))
        yeni[g] = grup
    for k in KILITLER:
        if oneri.get(k) and not str(cont.get(k) or "").strip():
            yeni[k] = oneri[k]
    _ortak.json_yaz(yol, yeni)
    return eklenen


def senaryo_ozeti(film):
    """Senaryo sahneleri varsa oneriye baglam olarak eklenir (kayitsiz ogeler ikinci turda yakalanir)."""
    sen = _ortak.json_oku(Path(film) / "02_senaryo" / "senaryo.json", {}) or {}
    satirlar = [f"{s.get('no')}. {s.get('baslik', '')}: {s.get('olay') or s.get('ozet') or ''}"
                + "".join(f" [new: {y.get('ad')}]" for y in s.get("yeni_oneriler") or [] if isinstance(y, dict))
                for s in sen.get("sahneler") or [] if isinstance(s, dict)]
    return ("\n\nSCREENPLAY SCENES:\n" + "\n".join(satirlar)) if satirlar else ""

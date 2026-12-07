"""Sureklilik onerisi (yerel dil modeli): brief + anlatim + (varsa) senaryo -> karakter, mekan, nesne, saat, kilitler.

Pilot (`hikaye sureklilik --yaz`) ve GUI (`/continuity/draft`) ayni cekirdegi kullanir. Senaryo yalniz
continuity.json kimliklerini kullanabildigi icin bu oneri senaryodan ONCE calisir (ogrenilenler.md, debug Faz A).
Tarifler goruntu ve video istemlerine gider: Ingilizce olmayan tarif alinmaz ve uyari olarak doner.
Hatalar `OneriHatasi(kod, mesaj)` ile doner; kod HTTP benzeridir (422 girdi, 502 yanit, 503 model kapali).
"""
import hashlib
import hmac
import json
import re
import urllib.error
from pathlib import Path

import _karakter
import _kimlik_ad
import _mlx_istemci
import _muhendislik
import _ortak
import _prompt_saglayici
import _sureklilik_kalite
import _yorumcu

GRUPLAR = ("characters", "locations", "objects", "time_of_day")
KILITLER = ("capture_lock", "grade_lock", "kacinilacaklar", "kacinilacaklar_en", "donem")
GORSEL_KURAL_ALANLARI = ("bakis_yonu", "anatomi", "fizik")
NESNE_TURLERI = ("tasit", "yapi", "silah", "donem_esya", "urun", "arac_gerec", "diger")
# templates/continuity.json varsayilan sablon metinleri: yonetmen degistirmediyse otomatik doldurma bunlari ezebilir.
_SABLON_KILIT_ISARETLERI = (
    "shot on a large-format digital cinema camera, 35mm lens feel",
    "neutral natural color, soft contrast, no stylized color grade",
    "single consistent photographic style",
    "natural filmic tones",
    "lock character",
    "all doors, wheels",
    "e.g.",
)
_INSAN_YOK_RE = re.compile(
    r"\b(insan\s+yok|insans[iı]z|no\s+people|no\s+humans?|without\s+people|zero\s+people|kimse\s+yok)\b",
    re.IGNORECASE,
)
_INSAN_TARIF_RE = re.compile(r"\b(human|person|man|woman|figure|sailor|soldier|captain|crew)\b", re.IGNORECASE)
# gercekcilik kritik: gorsel model yapiyi bilmedigi icin sifirdan cizim karikatur verir (27.11 Kalyon denemesi);
# referans gercek bir kaynaktan turetilir (_kaynak.py). Karar modele degil bu listeye aittir: model yalniz turu secer.
KRITIK_TURLER = {"tasit", "yapi", "silah", "donem_esya"}
YER_TUTUCU_ID = {"none", "null", "nil", "na", "n_a", "nothing", "unknown", "undefined", "unspecified", "placeholder", "yok", "belirtilmedi"}
YER_TUTUCU_TARIF = re.compile(
    r"^\W*(none|n/?a|null|unspecified|undefined|not specified|nothing)\b|\b(undefined|unspecified|not specified|belirtilmedi|"
    r"tanimlanmamis|tanımlanmamış)\b|^\W*unknown\W*(setting|object|character|location|place)?\W*$", re.IGNORECASE)
ID_TEMIZ = str.maketrans("çğıöşüâîÇĞİÖŞÜ", "cgiosuaicgiosu")
MAX_GIRDI = 12000
MAX_ANLATIM = 8000
# Cikti butcesi: kimlik tarifleri (EN + TR) ve her plan icin bir plan_baglari satiri tokeni tuketir; sabit 2400 17 planlik filmde
# yaniti yarida kesiyordu (debug F25). Butce plan sayisiyla buyur, ustten sinirlidir.
TABAN_CIKTI_TOKEN = 2400
PLAN_BASI_TOKEN = 130
TABAN_PLAN_SAYISI = 6
MAX_CIKTI_TOKEN = 8000
_PLAN_BAGLARI_BASLANGICI = re.compile(r',\s*"plan_baglari"\s*:')

SISTEM = """You are a film continuity supervisor. From the brief (Turkish), the director's story and the shot list,
propose what must stay the same in every shot. Write every description in ENGLISH, short (one noun phrase, max 25 words),
concrete and visual.
- characters: every person, human group (such as a couple, family, owner or crew), animal or creature that appears on screen (named or described in the story); none if the brief forbids people.
  EXCEPTION to the short-description rule: for a person or human group write 25 to 45 words: age and build, face and hair, and the clothing
  piece by piece with its material and colour, exactly as the era and place of the story require (a 17th-century Ottoman sea
  captain, pasha or carpenter wears a kaftan, entari, loose shalwar/salvar, woven sash/kusak, wool aba, turban/kavuk/sarik,
  yemeni or curved-toe leather boots; NEVER Western European buttoned coats, heavy dark wool coats, fitted breeches, ornate
  brass buttons, tailored suits, modern shirts, jackets or trousers). NEVER invent unmentioned age/build labels like
  'in his middle years', 'middle-aged', 'lean frame' or role-based fake ages like 'captain's age'. Two different named people must differ visibly
  (rank, age, clothing); never describe two characters with the same words.
  A ghost ship, phantom ship, ghost town or haunted house is a vehicle, place or object, never a character.
  For every character also pick tur: insan (a human person or human group), hayvan (an ordinary animal such as a cat, dog, mouse or horse), yaratik
  (a monster, hybrid or transformed form such as a werewolf). When the story transforms a character (a cat becomes a werewolf), add
  one separate character entry for EACH distinct form. Never write a placeholder entry (none, unknown, n/a).
- locations: each distinct place, including its built parts (columns, walls, floors, beams, scaffolding, landscape):
  those belong to the location description, never to objects.
  ARCHITECTURAL SET RULE: describe ONLY permanent built geometry, layout and materials — NEVER put weather, fog, smoke,
  clouds, moon, rain, fire or time of day into a location description (those belong to time_of_day). When the camera shoots
  inside a room, cabin or ship deck, describe the interior floor, walls/bulkheads, fixed furniture/cannons and their exact
  facing direction (e.g. cannons aimed outward through side gunports) — NEVER the full exterior ship hull or building.
  ACTION-LOCATION COMPATIBILITY: the location geometry MUST physically fit the story's action. Whenever the story involves a car
  chase, police pursuit, speeding or fleeing vehicles, ALWAYS describe wide multi-lane urban avenues, boulevards or open asphalt
  highways with room for high-speed vehicles — NEVER narrow alleys, cobblestone lanes or pedestrian streets.
- objects: each distinct hero object the story handles or shows: product, hand-held tool, device, vehicle, scale model
  or diagram. INDUSTRIAL PROP RULE: ALWAYS start the description with the exact concrete English functional object noun
  (e.g. "17th-century brass-and-glass hourglass with fine golden sand", never omit the object name or write ambiguous words
  like "upper bulb" without naming "hourglass"). For every object also pick tur: tasit (ship, car, aircraft, train), yapi (a standalone landmark or building
  shown as the subject), silah (weapon), donem_esya (historical artifact or period costume piece), urun (consumer product),
  arac_gerec (hand tool, gadget, device), diger. Always state its real-world size and how it is held or placed (e.g. "hand-held 11-inch rugged tablet",
  "A1 printed drawing sheet on a table").
  EXCEPTION to the short-description rule: for tur tasit, yapi, silah or donem_esya the image model does not know the exact
  structure, so write a 30 to 60 words visual specification instead: exact counts (masts, gun ports, wheels, towers),
  main colours, materials, silhouette and proportions, the distinctive details, and the era or nation. Example: "colossal
  pitch-black 58-gun three-masted 17th-century Ottoman war galleon with clean symmetrical square rigging, tall straight
  wooden masts, billowed dark reefed sails, a high carved stern castle with warm glowing lanterns and a long bowsprit".
  Always say whether the place is open-air or enclosed and name its defining built parts (masts, rigging and open deck for a
  ship deck; stone walls for a tower); never describe a ship deck as a corridor or an enclosed hall.
- time_of_day: each distinct time and weather matching the story's mood (light, sky, air ONLY; never write camera angles like "high angle" or dark/harsh stock phrases for a bright/warm daytime story).
- REUSE: when the input has a REGISTERED block, every thing listed there is already in the film under that exact id (id = Turkish name).
  If a character, place, object or time is the same thing as a registered one, use THAT id (never invent a second id for it, never
  translate the id) and give it a full English description. Add a new id only for something that is not registered.
- id: short lowercase snake_case (e.g. "rainy_kitchen", "early_morning_rain", "ifc_wireframe_model").
- donem: ONE English line naming the era, place and look of the story world (e.g. "1670 Ottoman Istanbul, period-accurate
  costumes, architecture and objects, no modern elements"), or "" when the story is contemporary or the era is not stated.
- capture_lock: film-specific camera and lens language derived strictly from the brief/story, or "" when not stated.
- grade_lock: film-specific neutral colour and contrast derived from the brief/story (no stylized look), or "" when not stated.
- gorsel_kurallar: object with ENGLISH film-specific rules derived from the brief/story: bakis_yonu (subject framing/gaze direction, or "" if not stated), anatomi (for humans: natural human posture; if ONLY animals appear, natural animal posture on four legs, never bipedal/humanoid or clothes; "" if no characters), fizik (physical grounding for vehicles/props, or "" if not stated). Never copy generic stock phrases.
- kurallar_tr: concise TURKISH equivalents for the 6 rule cards (capture_lock, grade_lock, audio_default, bakis_yonu, anatomi, fizik); return "" for any card not stated in the brief/story.
- kacinilacaklar: concise Turkish comma-separated list ONLY of bans explicitly written in the brief/story; return "" if the brief bans section is empty or no bans are stated.
- kacinilacaklar_en: concise ENGLISH negative-prompt avoidance list matching ONLY bans explicitly written in the brief/story; return "" if the brief bans section is empty or no bans are stated. NEVER forbid people when characters appear in the story.
- plan_baglari: for each shot id, the location id, the time id and the character ids it uses ("" or [] if none).
Return only the JSON."""

_OGE = {"type": "object", "additionalProperties": False, "required": ["id", "tarif", "tr"],
        "properties": {"id": {"type": "string"}, "tarif": {"type": "string"}, "tr": {"type": "string"}}}
_OGE_KARAKTER = {"type": "object", "additionalProperties": False, "required": ["id", "tarif", "tr", "tur"],
                 "properties": {"id": {"type": "string"}, "tarif": {"type": "string"}, "tr": {"type": "string"},
                                "tur": {"type": "string", "enum": list(_karakter.TURLER)}}}
_OGE_NESNE = {"type": "object", "additionalProperties": False, "required": ["id", "tarif", "tr", "tur"],
              "properties": {"id": {"type": "string"}, "tarif": {"type": "string"}, "tr": {"type": "string"},
                             "tur": {"type": "string", "enum": list(NESNE_TURLERI)}}}
_OGE_KURALLAR = {
    "type": "object",
    "additionalProperties": False,
    "required": ["bakis_yonu", "anatomi", "fizik"],
    "properties": {"bakis_yonu": {"type": "string"}, "anatomi": {"type": "string"}, "fizik": {"type": "string"}},
}
KURALLAR_TR_ALANLARI = ("capture_lock", "grade_lock", "audio_default", "bakis_yonu", "anatomi", "fizik")
_OGE_KURALLAR_TR = {
    "type": "object",
    "additionalProperties": False,
    "required": list(KURALLAR_TR_ALANLARI),
    "properties": {k: {"type": "string"} for k in KURALLAR_TR_ALANLARI},
}
SEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": [*GRUPLAR, *KILITLER, "gorsel_kurallar", "kurallar_tr", "plan_baglari"],
    "properties": {
        **{g: {"type": "array", "items": _OGE_NESNE if g == "objects" else _OGE_KARAKTER if g == "characters" else _OGE} for g in GRUPLAR},
        **{k: {"type": "string"} for k in KILITLER},
        "gorsel_kurallar": _OGE_KURALLAR,
        "kurallar_tr": _OGE_KURALLAR_TR,
        "plan_baglari": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "required": ["shot", "location", "time", "characters"],
            "properties": {"shot": {"type": "string"}, "location": {"type": "string"}, "time": {"type": "string"},
                           "characters": {"type": "array", "items": {"type": "string"}}}}},
    },
}


_CANLI_INSAN = ("boy", "girl", "child", "youth", "youthful", "kid", "man", "woman", "person", "teenager", "infant", "baby", "figure", "figures")
# "Silhouette of a young boy", "The eyes of a shadowed figure": asil konu "of" sonrasindadir.
_TEMSIL_ONEKI = re.compile(r"^\W*(?:the |a |an )?(?:silhouette|shadow|profile|face|eyes|eye|hands|hand|voice|reflection|outline|image) of (?:a |an |the )?",
                           re.IGNORECASE)
# "bird cage", "mouse trap", "boy statue" gibi canli olmayan nesne adlari: konu sozcugunden sonra bunlardan biri geliyorsa nesnedir.
_CANSIZ_ESLIK = ("cage", "statue", "figurine", "toy", "painting", "carving", "model", "mask", "skin", "fur", "feather", "pelt",
                 "bone", "bones", "nest", "house", "trap", "doll", "puppet", "portrait", "sculpture", "sized", "size", "height", "carved",
                 "head", "headed")


def _canli_tur(oid, tarif):
    """Nesne diye gelen kayit aslinda canli bir varlik mi? 'insan' | 'hayvan' | None. Konu, tarifin ilk uc sozcugudur
    (govdede gecen 'lion prow' ya da 'human scale' canli saymaz); hayvan icin kimlik sozcukleri de bakilir."""
    sozcukler = re.findall(r"[A-Za-z']+", _TEMSIL_ONEKI.sub("", str(tarif), count=1))
    ilk = " ".join(sozcukler[:3])
    if any(_muhendislik.sozcuk_var(k, " ".join(sozcukler[:4])) for k in _CANSIZ_ESLIK):
        return None
    if any(_muhendislik.sozcuk_var(k, ilk) for k in _CANLI_INSAN):
        return "insan"
    kimlik = str(oid).replace("_", " ")
    if any(_muhendislik.sozcuk_var(k, ilk) or _muhendislik.sozcuk_var(k, kimlik) for k in _karakter.HAYVAN + ("rodent*", "rodents")):
        return "hayvan"
    return None


def _canlilari_karaktere_tasi(oneri, tr_etiketler, uyarilar):
    """Modelin nesne diye verdigi cocuk/hayvan kayitlarini karakterlere tasir (tur ile); ayni kimlik zaten karakterse nesne kopyasi atilir."""
    for oid, tarif in list(oneri["objects"].items()):
        tur = _canli_tur(oid, tarif)
        if not tur:
            continue
        oneri["objects"].pop(oid)
        oneri.get("nesne_turleri", {}).pop(oid, None)
        tr = (tr_etiketler.get("objects") or {}).pop(oid, "")
        if oid in oneri["characters"]:
            uyarilar.append(f"{oid}: karakter olarak zaten var, nesne kopyası atıldı")
            continue
        oneri["characters"][oid] = tarif
        oneri.setdefault("karakter_turleri", {})[oid] = tur
        if tr:
            tr_etiketler.setdefault("characters", {})[oid] = tr
        uyarilar.append(f"{oid}: nesne olarak çıkmıştı, canlı varlık ({tur}) olduğu için karakter olarak alındı")
    if not tr_etiketler.get("objects"):
        tr_etiketler.pop("objects", None)


def cikti_butcesi(plan_sayisi):
    """Modelin uretebilecegi azami token: plan sayisi arttikca buyur, MAX_CIKTI_TOKEN'da durur."""
    return min(MAX_CIKTI_TOKEN, TABAN_CIKTI_TOKEN + PLAN_BASI_TOKEN * max(0, int(plan_sayisi) - TABAN_PLAN_SAYISI))


class _Kesildi(Exception):
    """Model yaniti token sinirinda kesildi ve kurtarilamadi."""


def _yaniti_oku(yanit):
    """(ham_sozluk, uyarilar). finish_reason=length ise: kimlik gruplari tamsa plan_baglari atilarak kurtarilir, degilse _Kesildi."""
    secim = yanit["choices"][0]
    metin = secim["message"]["content"]
    if secim.get("finish_reason") != "length":
        return json.loads(metin), []
    eslesme = _PLAN_BAGLARI_BASLANGICI.search(metin)
    if not eslesme:
        raise _Kesildi()
    try:
        ham = json.loads(metin[:eslesme.start()] + "}")
    except ValueError as exc:
        raise _Kesildi() from exc
    ham["plan_baglari"] = []
    return ham, ["yanit kesildi (cok fazla plan): kimlikler alindi, planlari kimliklere elle baglayin"]


class OneriHatasi(Exception):
    def __init__(self, kod, mesaj):
        super().__init__(mesaj)
        self.kod = kod
        self.mesaj = mesaj


def temiz_id(deger):
    """Kimlik: ASCII, alt cizgili, en cok 40 karakter; uzun ad sozcuk sinirinda kesilir ve `_` ile bitmez."""
    s = re.sub(r"[^a-z0-9]+", "_", str(deger).translate(ID_TEMIZ).lower()).strip("_")
    return _kimlik_ad.kimlik_kes(s, 40)


def _girdi(brief_md, shots, anlatim="", kayitli=""):
    import _tarif_denetim
    planlar = [{k: s.get(k, "") for k in ("id", "purpose", "size", "location", "time", "characters", "lighting", "mood")}
               for s in shots if not _sureklilik_kalite.sablon_plan_mi(s)]
    donem_ipucu = donem_cikar(brief_md, anlatim)
    kiyafet_kural = _tarif_denetim.donem_kiyafet_yonergesi(donem_ipucu) if donem_ipucu else ""
    donem_blok = (
        f"FILM ERA: {donem_ipucu}\nPERIOD COSTUME LAYER (MANDATORY): {kiyafet_kural}\n\n"
        if kiyafet_kural else ""
    )
    hikaye = f"STORY (director's own words):\n{anlatim.strip()[:MAX_ANLATIM]}\n\n" if anlatim.strip() else ""
    kayit = f"REGISTERED (reuse these exact ids):\n{kayitli.strip()}\n\n" if kayitli.strip() else ""
    metin = f"BRIEF:\n{brief_md.strip()}\n\n{donem_blok}{kayit}{hikaye}SHOTS:\n{json.dumps(planlar, ensure_ascii=False)}"
    return metin[:MAX_GIRDI + MAX_ANLATIM]


def placeholder_mi(oid, tarif):
    """Model 'bilmiyorum' yerine dolgu kaydi yazarsa (none, unknown_setting, 'None specified') true: bunlar icin gorsel uretilmez."""
    kimlik = str(oid or "").strip().lower()
    if kimlik in YER_TUTUCU_ID or kimlik.startswith(("unknown_", "undefined_", "unspecified_", "none_")) \
            or kimlik.endswith(("_unknown", "_undefined", "_unspecified")):
        return True
    return bool(YER_TUTUCU_TARIF.search(str(tarif or "")))


def _ingilizce_mi(metin, adlar):
    return not _yorumcu._turkce_kalan(metin, adlar)


HIKAYE_YARATIK = {
    "kurtadam*": "werewolf", "kurt adam*": "werewolf", "werewolf": "werewolf",
    "vampir*": "vampire", "vampire": "vampire",
    "canavar*": "monster", "monster": "monster",
    "ejderha*": "dragon", "dragon": "dragon",
    "hayalet*": "ghost", "ghost": "ghost",
    "zombi*": "zombie", "zombie": "zombie",
    "iblis*": "demon", "seytan*": "demon", "şeytan*": "demon", "demon": "demon",
    "uzayli*": "alien", "uzaylı*": "alien", "alien": "alien",
    "goblin*": "goblin", "troll*": "troll",
    "giant": "giant",
    "yaratik*": "creature", "yaratık*": "creature", "beast": "beast",
}
YARATIK_VARSAYILAN = {
    "werewolf": "a tall werewolf, upright wolf-headed creature with thick grey fur, sharp claws and glowing amber eyes",
    "vampire": "a pale vampire with sharp fangs, gaunt features and dark eyes",
    "monster": "a huge menacing monster with rough dark skin and heavy limbs",
    "dragon": "a huge winged dragon with dark scales and long claws",
    "ghost": "a pale translucent ghost drifting in misty outline",
    "zombie": "a decaying zombie with pale grey skin and hollow eyes",
    "demon": "a horned dark-skinned demon with sharp claws and glowing eyes",
    "alien": "a tall slender alien creature with smooth grey skin and large dark eyes",
    "goblin": "a hunched green-skinned goblin with pointed ears and sharp teeth",
    "troll": "a massive stone-skinned troll with broad shoulders and heavy fists",
    "giant": "a towering giant creature with rugged features and immense build",
    "creature": "a strange menacing creature with rough dark hide and sharp claws",
    "beast": "a massive wild beast with thick dark fur and sharp fangs",
}
DONUSUM_IPUCU = re.compile(r"\b(d[oö]n[uü][sş]|transform|turns?\s+into|becomes?\s+a)\w*", re.IGNORECASE)
_ARAC_SOZCUK_RE = re.compile(
    r"\b(car|cars|vehicle|vehicles|sedan|coupe|suv|truck|automobile|"
    r"araba\w*|otomobil\w*|ara[cç]\w*|kamyon\w*|motosiklet\w*)\b",
    re.IGNORECASE,
)
_KOVALAMACA_EYLEM_RE = re.compile(
    r"\b(car\s+chase|police\s+pursuit|vehicle\s+pursuit|high[- ]speed\s+(?:pursuit|chase)|"
    r"speeding\s+(?:car|vehicle)|pursuit|chase|"
    r"kovalamaca\w*|kovala\w*|s[uü]ratle\s+ka[cç]\w*|h[iı]zla\s+(?:ka[cç]|kovala|takip)\w*)\b",
    re.IGNORECASE,
)
_DAR_SOKAK_RE = re.compile(
    r"\b(narrow|alley|alleyway|cobblestone|cobble|pedestrian|footpath|tight\s+lane|cramped\s+street|dar\s+sokak|arnavut)\w*",
    re.IGNORECASE,
)
_YOL_MEKAN_RE = re.compile(
    r"\b(street|streets|road|roads|alley|alleyway|lane|avenue|boulevard|city|urban|downtown|district|sokak|cadde|yol|sehir|şehir)\b",
    re.IGNORECASE,
)


def aksiyon_mekan_uyumu_duzelt(oneri, hikaye, uyarilar=None):
    """Arac kovalamacasi / polis takibi iceren hikayelerde dar/arnavut kaldirimli sokak tariflerini genis asfalt bulvara yukseltir.
    Tek basina 'polis' veya 'araba' gecmesi yetmez: hem arac hem de kovalamaca/takip eylemi birlikte olmali."""
    locs = oneri.get("locations") or {}
    if not locs:
        return []
    varlik_metni = " ".join(
        str(v) for g in ("objects", "characters") for v in (oneri.get(g) or {}).values()
    )
    baglam = f"{hikaye or ''}\n{varlik_metni}"
    if not (_ARAC_SOZCUK_RE.search(baglam) and _KOVALAMACA_EYLEM_RE.search(baglam)):
        return []
    duzeltilen = []
    for oid, tarif in list(locs.items()):
        birlesik = f"{oid.replace('_', ' ')} {tarif}"
        if not (_YOL_MEKAN_RE.search(birlesik) and _DAR_SOKAK_RE.search(birlesik)):
            continue
        yeni = re.sub(r"\b(very\s+)?narrow\b", "wide multi-lane", str(tarif), flags=re.IGNORECASE)
        yeni = re.sub(r"\b(cobblestone|cobble)\b", "smooth asphalt", yeni, flags=re.IGNORECASE)
        yeni = re.sub(r"\b(alleyways?|alleys?|footpaths?|tight\s+lanes?|cramped\s+streets?|pedestrian\s+(?:streets?|lanes?|zones?))\b",
                      "urban asphalt boulevards", yeni, flags=re.IGNORECASE)
        yeni = re.sub(r"\bdar\s+sokak\w*\b", "wide multi-lane urban avenue", yeni, flags=re.IGNORECASE)
        yeni = re.sub(r"\barnavut\w*\b", "asphalt", yeni, flags=re.IGNORECASE)
        yeni = re.sub(r"\s+", " ", yeni).strip().rstrip(".")
        if "multi-lane" not in yeni.lower() and "boulevard" not in yeni.lower() and "avenue" not in yeni.lower():
            yeni = f"wide multi-lane urban asphalt avenue, {yeni}"
        if "asphalt" not in yeni.lower():
            yeni = f"{yeni}, wide smooth asphalt road for high-speed vehicle pursuit"
        locs[oid] = yeni
        duzeltilen.append(oid)
        if uyarilar is not None:
            uyarilar.append(f"{oid}: arac kovalamacasi icin dar/tas sokak tarifi genis cok seritli asfalt bulvara yukseltildi")
    return duzeltilen


# "hayalet gemi/kalyon/ev" bir yaratik degil mekan ya da tasit sifatidir (amat-v2: uydurma `ghost` karakteri, 29.11.2026).
_HAYALET_BILESIK_RE = re.compile(
    r"\b(hayalet\s+(gemi\w*|kalyon\w*|tekne\w*|ev\w*|[sş]ehir\w*|kasaba\w*|kale\w*|konak\w*|orman\w*)"
    r"|(ghost|phantom)\s+(ship|galleon|boat|town|house|city|castle|forest))\b", re.IGNORECASE)


_YARATIK_OLUMSUZ_ONCE = re.compile(
    r"\b(?:no|not|without|avoid|never|zero|non|hi[çc]|yasak)\b(?:\s+\w+|\s*[,/]\s*){0,3}\W*$",
    re.IGNORECASE,
)
_YARATIK_OLUMSUZ_SONRA = re.compile(
    r"^\W*(?:(?:,|/|ve|veya|or|and)\s+\w+){0,2}\s*(?:yok|yoktur|olmas[ıi]n|de[ğg]il|bulunmaz|i[çc]ermez|hari[çc]|yasak)\b",
    re.IGNORECASE,
)


def _yaratik_olumlu_geciyor_mu(anahtar, metin):
    """Anahtar sozcuk metinde olumsuzlanmamis ('yaratik yok', 'no monster/creature' disinda) geciyor mu?"""
    if anahtar.endswith("*"):
        desen = re.compile(r"\b" + re.escape(anahtar[:-1]) + r"\w*", re.IGNORECASE)
    else:
        desen = re.compile(r"\b" + re.escape(anahtar) + r"\b", re.IGNORECASE)
    for m in desen.finditer(metin):
        once = metin[max(0, m.start() - 36):m.start()]
        sonra = metin[m.end():m.end() + 36]
        if not _YARATIK_OLUMSUZ_ONCE.search(once) and not _YARATIK_OLUMSUZ_SONRA.search(sonra):
            return True
    return False


def eksik_yaratiklar(oneri, hikaye, *, brief_md="", anlatim="", shots=None):
    """Hikayede olumlu bicimde adi gecen yaratik (kurtadam, vampir, iblis ...) karakter olarak yoksa Ingilizce adlari."""
    hikaye = _HAYALET_BILESIK_RE.sub(" ", str(hikaye or ""))
    insansiz = (
        _sureklilik_kalite.film_insansiz_mi(brief_md=brief_md, anlatim=anlatim, shots=shots, oneri=oneri)
        if (brief_md or anlatim or shots is not None)
        else _sureklilik_kalite.film_insansiz_mi(anlatim=hikaye, oneri=oneri)
    )
    bulunan = []
    for anahtar, en in HIKAYE_YARATIK.items():
        if insansiz and en == "giant":
            continue
        if en in bulunan or not _yaratik_olumlu_geciyor_mu(anahtar, hikaye):
            continue
        var = any(_muhendislik.sozcuk_var(en, f"{oid.replace('_', ' ')} {tarif}") for oid, tarif in (oneri.get("characters") or {}).items())
        if not var:
            bulunan.append(en)
    return bulunan


def _kapsa(oneri, uyarilar, eksik):
    """Eksik yaratiklari sessizce uydurma sablonla enjekte etmez; yalniz uyari olarak bildirir."""
    for en in eksik:
        uyarilar.append(f"{en}: hikayede gecen yaratik modelin onerisinde yok; gerekirse Sureklilik'ten elle ekleyin")


_GRUP_TUR_TR = {
    "characters": "karakter",
    "locations": "mekan",
    "objects": "nesne",
    "time_of_day": "saat",
}


def _oneri_cont_gorunumu(oneri):
    """oneri sozlugunu _plan_bagla icin continuity.json gorunumune cevirir."""
    tr_etiketler = oneri.get("tr_etiketler") if isinstance(oneri.get("tr_etiketler"), dict) else {}
    kt = oneri.get("karakter_turleri") if isinstance(oneri.get("karakter_turleri"), dict) else {}
    out = {}
    for g in GRUPLAR:
        grup = {}
        grup_tr = tr_etiketler.get(g) if isinstance(tr_etiketler.get(g), dict) else {}
        for oid, tarif in (oneri.get(g) or {}).items():
            kayit = {"description": str(tarif or "").strip()}
            if grup_tr.get(oid):
                kayit["tr"] = str(grup_tr[oid]).strip()
            if g == "characters" and kt.get(oid):
                kayit["tur"] = kt[oid]
            grup[oid] = kayit
        out[g] = grup
    return out


def uydurma_kimlikleri_suz(oneri, brief_md, shots, anlatim="", uyarilar=None):
    """Hicbir plana baglanamayan ve metinde gecmeyen uydurma kimlikleri (ve tarihsel donemle celisen modern nesneleri)
    oneri'den cikarip yeni_oneriler biciminde dondurur. continuity.json'a yazilmazlar."""
    import _plan_bagla

    uy = uyarilar if uyarilar is not None else []
    tr_etiketler = oneri.get("tr_etiketler") if isinstance(oneri.get("tr_etiketler"), dict) else {}
    donem = str(oneri.get("donem") or "").strip()
    hikaye = f"{brief_md or ''}\n{anlatim or ''}"
    tarihsel = _sureklilik_kalite.tarihsel_donem_mi(f"{donem}\n{hikaye}")

    gercek_planlar = [
        s for s in (shots or [])
        if isinstance(s, dict) and s.get("id") and not _sureklilik_kalite.sablon_plan_mi(s)
    ]
    zengin_plan_var = bool(gercek_planlar) and (
        bool(str(anlatim or "").strip())
        or any(
            str(s.get(k) or "").strip()
            for s in gercek_planlar
            for k in ("kaynak_satir", "action", "notes_tr", "start_state")
        )
    )

    plan_metin_parcalari = [_plan_bagla.plan_metinleri(s)["tam"] for s in gercek_planlar]
    kaynak_metin = "\n".join(p for p in [brief_md or "", anlatim or "", *plan_metin_parcalari] if str(p).strip())

    cont_gorunum = _oneri_cont_gorunumu(oneri)
    det_bagli = {g: set() for g in GRUPLAR}
    if zengin_plan_var:
        for s in gercek_planlar:
            r = _plan_bagla.plani_bagla(s, cont_gorunum)
            det_bagli["characters"].update(r["characters"])
            if r["location"]:
                det_bagli["locations"].add(r["location"])
            if r["time"]:
                det_bagli["time_of_day"].add(r["time"])
            det_bagli["objects"].update(r["props"])

    elendi = []
    elenen_idler = {g: set() for g in GRUPLAR}
    for g in GRUPLAR:
        grup = oneri.get(g)
        if not isinstance(grup, dict) or not grup:
            continue
        grup_tr = tr_etiketler.get(g) if isinstance(tr_etiketler.get(g), dict) else {}
        for oid, tarif in list(grup.items()):
            tr_metin = str(grup_tr.get(oid) or "").strip()
            kayit = cont_gorunum[g].get(oid, {"description": str(tarif or "")})

            # A) Tarihsel donemle celisen modern elektronik/kamera nesnesi
            if tarihsel and g == "objects" and _sureklilik_kalite.modern_nesne_mi(oid, str(tarif or ""), tr_metin):
                if not _sureklilik_kalite.acik_modern_cihaz_geciyor_mu(kaynak_metin):
                    neden = (
                        f"Tarihsel dönemle çelişen modern nesne ({oid}); anlatımda veya plan metinlerinde geçmiyor. "
                        "continuity.json'a yazılmadı."
                    )
                    elendi.append({"tur": _GRUP_TUR_TR[g], "ad": oid, "neden": neden, "kaynak": "sureklilik_suzgec", "tarif": str(tarif or "")})
                    elenen_idler[g].add(oid)
                    uy.append(f"{oid}: tarihsel dönemle çelişen modern nesne continuity.json'a yazılmadı, yeni_oneriler listesine alındı")
                    continue

            # B) Hicbir plana baglanamayan VE anlatim/brief/plan metinlerinde gecmeyen uydurma kimlik
            if zengin_plan_var and oid not in det_bagli[g]:
                if not _plan_bagla.kimlik_metinde_geciyor_mu(g, oid, kayit, kaynak_metin):
                    neden = (
                        f"Hiçbir plana bağlanamayan ve anlatım/brief/plan metinlerinde geçmeyen {_GRUP_TUR_TR[g]} ({oid}); "
                        "continuity.json'a yazılmadı."
                    )
                    elendi.append({"tur": _GRUP_TUR_TR[g], "ad": oid, "neden": neden, "kaynak": "sureklilik_suzgec", "tarif": str(tarif or "")})
                    elenen_idler[g].add(oid)
                    uy.append(f"{oid}: hiçbir plana bağlanmadığı ve anlatımda geçmediği için continuity.json'a yazılmadı, yeni_oneriler listesine alındı")

        for oid in elenen_idler[g]:
            grup.pop(oid, None)
            if isinstance(grup_tr, dict):
                grup_tr.pop(oid, None)
            if g == "characters" and isinstance(oneri.get("karakter_turleri"), dict):
                oneri["karakter_turleri"].pop(oid, None)
            if g == "objects" and isinstance(oneri.get("nesne_turleri"), dict):
                oneri["nesne_turleri"].pop(oid, None)

    if isinstance(tr_etiketler, dict):
        for g in list(tr_etiketler):
            if not tr_etiketler[g]:
                tr_etiketler.pop(g, None)
        if not tr_etiketler:
            oneri.pop("tr_etiketler", None)

    if any(elenen_idler.values()) and isinstance(oneri.get("plan_baglari"), list):
        temiz_baglar = []
        for b in oneri["plan_baglari"]:
            if not isinstance(b, dict):
                continue
            temiz_baglar.append({
                **b,
                "location": "" if b.get("location") in elenen_idler["locations"] else b.get("location", ""),
                "time": "" if b.get("time") in elenen_idler["time_of_day"] else b.get("time", ""),
                "characters": [c for c in (b.get("characters") or []) if c not in elenen_idler["characters"]],
            })
        oneri["plan_baglari"] = temiz_baglar

    return elendi


def yeni_onerileri_kaydet(film, yeni_oneriler):
    """Sureklilik suzgecinden veya kapsama kontrolunden cikan yeni_oneriler kayitlarini 02_senaryo/senaryo.json'a ekler.
    `sahneler` alanina dokunmaz (senaryo onay ozetini bozmaz). Bos liste gelirse hicbir dosyaya dokunmaz."""
    liste = [y for y in (yeni_oneriler or []) if isinstance(y, dict) and str(y.get("ad") or "").strip()]
    if not liste:
        return []
    yol = Path(film) / "02_senaryo" / "senaryo.json"
    yol.parent.mkdir(parents=True, exist_ok=True)
    eklenen = []

    def _guncelle(veri):
        mevcut = list(veri.get("yeni_oneriler") or []) if isinstance(veri, dict) else []
        gorulen = {
            (str(x.get("tur") or "").strip().lower(), str(x.get("ad") or "").strip().lower())
            for x in mevcut if isinstance(x, dict)
        }
        for y in liste:
            anahtar = (str(y.get("tur") or "").strip().lower(), str(y.get("ad") or "").strip().lower())
            if anahtar in gorulen:
                continue
            gorulen.add(anahtar)
            mevcut.append(y)
            eklenen.append(y)
        taban = dict(veri) if isinstance(veri, dict) else {}
        taban.setdefault("sahneler", [])
        taban["yeni_oneriler"] = mevcut
        return taban

    _ortak.json_guncelle(yol, _guncelle, varsayilan={"sahneler": [], "yeni_oneriler": []})
    return eklenen


def oner(brief_md, shots, gonder=None, anlatim="", kayitli=""):
    """{oneri: {...}, uyarilar: [...]} doner; hicbir sey kaydetmez."""
    if not brief_md.strip():
        raise OneriHatasi(422, "Once brief'i doldurun; oneri briefden hazirlanir.")
    govde = {
        "model": _yorumcu.hikaye_modeli(), "temperature": 0, "max_tokens": cikti_butcesi(len(shots)),
        "messages": [{"role": "system", "content": SISTEM}, {"role": "user", "content": _girdi(brief_md, shots, anlatim, kayitli)}],
        "response_format": {"type": "json_schema",
                            "json_schema": {"name": "sureklilik_onerisi", "strict": True, "schema": SEMA}},
    }
    gonder = gonder or _yorumcu.hikaye_sohbet
    try:
        try:
            ham, kesme_uyarilari = _yaniti_oku(gonder(govde))
        except _Kesildi:     # kimlikler bile tamamlanmadi: butceyi ikiye katlayip bir kez daha dene
            govde = {**govde, "max_tokens": min(MAX_CIKTI_TOKEN, govde["max_tokens"] * 2)}
            ham, kesme_uyarilari = _yaniti_oku(gonder(govde))
    except _Kesildi as exc:
        raise OneriHatasi(502, "Dil modelinin yaniti kesildi (cok fazla plan veya kimlik). Kimlikleri 'Karakter ekle' gibi "
                               "dugmelerle elle ekleyebilir ya da plan sayisini azaltabilirsiniz.") from exc
    except _prompt_saglayici.SaglayiciHatasi as exc:
        raise OneriHatasi(422 if exc.kod == 2 else exc.kod, exc.mesaj) from None
    except (_mlx_istemci.MlxHatasi, _yorumcu.YorumHatasi) as exc:
        raise OneriHatasi(503, getattr(exc, "mesaj", None) or str(exc)) from exc
    except (urllib.error.URLError, OSError) as exc:
        raise OneriHatasi(503, "Yerel dil modeline ulasilamadi (MLX-Serve kapali olabilir).") from exc
    except (KeyError, IndexError, TypeError, ValueError) as exc:
        raise OneriHatasi(502, "Dil modelinin yaniti okunamadi; tekrar deneyin.") from exc
    sonuc = temizle(ham, brief_md, {s.get("id") for s in shots}, anlatim=anlatim, shots=shots)
    sonuc["uyarilar"].extend(kesme_uyarilari)
    hikaye = f"{anlatim}\n{brief_md}"
    insan_yasak = _sureklilik_kalite.film_insansiz_mi(
        brief_md=brief_md, anlatim=anlatim, shots=shots, oneri=sonuc["oneri"],
    )
    kayitli_karakter_var = bool(re.search(r"(?m)^\s*characters\s*:\s*\S", str(kayitli or "")))
    adli_kisiler = [] if (insan_yasak or kayitli_karakter_var) else _sureklilik_kalite.hikayedeki_kisi_adlari(anlatim=anlatim, brief_md=brief_md, shots=shots)
    donem_ipucu = str(sonuc["oneri"].get("donem") or "")
    eksik_yaratik = eksik_yaratiklar(sonuc["oneri"], hikaye, brief_md=brief_md, anlatim=anlatim, shots=shots)
    eksik_ogeler = _sureklilik_kalite.eksik_hikaye_ogeleri(
        sonuc["oneri"], hikaye, donem=donem_ipucu, brief_md=brief_md, anlatim=anlatim, shots=shots,
    )
    bos_kadro = (not insan_yasak) and (not kayitli_karakter_var) and bool(adli_kisiler) and not (sonuc["oneri"].get("characters") or {})
    if eksik_yaratik or eksik_ogeler or bos_kadro:       # anlatimdaki yaratik, adli kisi, insan grubu, arac veya nesne atlandi: tek tur yeniden iste
        parcalar = []
        if bos_kadro:
            kisi_liste = ", ".join(adli_kisiler)
            kayitli_ek = f" Reuse matching ids from REGISTERED ({kayitli.strip()}) when present." if kayitli.strip() else ""
            parcalar.append(
                f"The characters list is EMPTY, but the story/shots explicitly name people: {kisi_liste}. "
                f"Add a character entry (tur insan) for each named person with era-accurate visual appearance and clothing.{kayitli_ek}"
            )
        if eksik_yaratik:
            parcalar.append(
                "Add a separate character entry for each creature: "
                + ", ".join(eksik_yaratik) + " (tur yaratik)."
            )
        eksik_kar = [e for e in eksik_ogeler if e["tur"] == "karakter"]
        eksik_nes = [e for e in eksik_ogeler if e["tur"] == "nesne"]
        if eksik_kar:
            parcalar.append(
                "Add a character entry (tur insan) for each human/group mentioned in the story: "
                + ", ".join(f"{e['id_en']} ({e['ad']})" for e in eksik_kar) + "."
            )
        if eksik_nes:
            parcalar.append(
                "Add an object entry for each vehicle/object mentioned in the story: "
                + ", ".join(f"{e['id_en']} ({e['ad']}, tur {e['alt_tur']})" for e in eksik_nes) + "."
            )
        ipucu = "COVERAGE: " + " ".join(parcalar) + " Keep existing items and return the full JSON again."
        govde2 = {**govde, "messages": [*govde["messages"], {"role": "assistant", "content": json.dumps(ham)}, {"role": "user", "content": ipucu}]}
        try:
            ham2, kesme_uyarilari2 = _yaniti_oku(gonder(govde2))
            sonuc2 = temizle(ham2, brief_md, {s.get("id") for s in shots}, anlatim=anlatim, shots=shots)
            sonuc2["uyarilar"].extend(kesme_uyarilari2)
            sonuc = sonuc2
        except (_Kesildi, _prompt_saglayici.SaglayiciHatasi, _mlx_istemci.MlxHatasi, _yorumcu.YorumHatasi, urllib.error.URLError, OSError, KeyError, IndexError, TypeError, ValueError, OneriHatasi):
            pass
        _kapsa(sonuc["oneri"], sonuc["uyarilar"], eksik_yaratiklar(sonuc["oneri"], hikaye, brief_md=brief_md, anlatim=anlatim, shots=shots))
        eksik_ogeler = _sureklilik_kalite.eksik_hikaye_ogeleri(
            sonuc["oneri"], hikaye, donem=str(sonuc["oneri"].get("donem") or ""),
            brief_md=brief_md, anlatim=anlatim, shots=shots,
        )
    if (not insan_yasak) and adli_kisiler and not (sonuc["oneri"].get("characters") or {}):
        kisi_str = ", ".join(adli_kisiler)
        sonuc["uyarilar"].append(
            f"Boş kadro uyarısı: anlatımda/planlarda adı geçen kişiler ({kisi_str}) tespit edildi ancak model hiç karakter üretmedi. "
            "Kadro ve mekânlar > Karakter ekle üzerinden karakterleri ekleyin veya öneriyi yeniden çalıştırın."
        )
    yeni_oneriler = [
        {"tur": e["tur"], "ad": e["ad"], "neden": e["neden"]}
        for e in eksik_ogeler
    ]
    for e in yeni_oneriler:
        sonuc["uyarilar"].append(f"{e['ad']}: anlatımda geçen {e['tur']} modelin önerisinde yok; yeni_oneriler listesine eklendi")
    suzulen = uydurma_kimlikleri_suz(sonuc["oneri"], brief_md, shots, anlatim=anlatim, uyarilar=sonuc["uyarilar"])
    yeni_oneriler.extend(suzulen)
    import _plan_bagla
    var_oneri = {(str(y.get("tur") or "").lower(), temiz_id(y.get("ad") or "")) for y in yeni_oneriler if isinstance(y, dict)}
    for o in _plan_bagla.eksik_kimlik_onerileri(shots, _oneri_cont_gorunumu(sonuc["oneri"]), anlatim=anlatim, brief_md=brief_md):
        anahtar = (str(o.get("tur") or "").lower(), temiz_id(o.get("ad") or ""))
        if anahtar not in var_oneri:
            var_oneri.add(anahtar)
            yeni_oneriler.append({"tur": o["tur"], "ad": o["ad"], "neden": o["neden"]})
            sonuc["uyarilar"].append(f"{o['ad']}: anlatımda geçen {o['tur']} modelin önerisinde yok; yeni_oneriler listesine eklendi")
    sonuc["yeni_oneriler"] = yeni_oneriler
    if DONUSUM_IPUCU.search(hikaye) and len(sonuc["oneri"].get("characters") or {}) < 2:
        sonuc["uyarilar"].append(
            "Dönüşüm: hikâyede bir dönüşüm geçiyor ama 2'den az karakter kayıtlı. "
            "Dönüşüm sonrası biçimi ayrı bir karakter olarak ekleyin "
            "(Kadro ve mekânlar > Karakter ekle). Zorunlu değil, öneridir.")
    aksiyon_mekan_uyumu_duzelt(sonuc["oneri"], hikaye, sonuc["uyarilar"])
    return sonuc


_DONEM_TEMIZ_RE = re.compile(
    r"\b\d{3,4}\s*[x×]\s*\d{3,4}\b|\b\d{3,4}\s*(?:p|px|mm|fps|khz|hz|gb|mb|lufs|db)\b",
    re.IGNORECASE,
)
_DONEM_YIL_RE = re.compile(r"(?<!\d)(1[0-8]\d\d|19[0-5]\d)(?!\d)")
_DONEM_YY_TR_RE = re.compile(r"\b(1[0-9]|[1-9])\.\s*(?:yy|y[uü]zy[iı]l)\w*\b", re.IGNORECASE)
_DONEM_YY_EN_RE = re.compile(r"\b(1[0-9]|[1-9])(?:st|nd|rd|th)[-\s]+century\b", re.IGNORECASE)
_DONEM_YY_AD_MAP = {
    "twelfth": 12, "thirteenth": 13, "fourteenth": 14, "fifteenth": 15,
    "sixteenth": 16, "seventeenth": 17, "eighteenth": 18, "nineteenth": 19,
}
_DONEM_YY_AD_RE = re.compile(
    r"\b(" + "|".join(_DONEM_YY_AD_MAP) + r")[-\s]+century\b",
    re.IGNORECASE,
)
_DONEM_KULTURLER: tuple[tuple[str, re.Pattern], ...] = (
    ("Ottoman", re.compile(r"\b(?:osmanl[iı]\w*|ottoman\w*|tersane-?i\s+amire|yeni[cç]eri\w*|kaptan-?[iı]\s+derya|kostantiniyye)\b", re.IGNORECASE)),
    ("Byzantine", re.compile(r"\b(?:bizans\w*|byzantine\w*)\b", re.IGNORECASE)),
    ("Seljuk", re.compile(r"\b(?:sel[cç]uklu\w*|seljuk\w*)\b", re.IGNORECASE)),
    ("Victorian", re.compile(r"\b(?:viktorya\w*|victorian\w*)\b", re.IGNORECASE)),
    ("Renaissance", re.compile(r"\b(?:r[oö]nesans\w*|renaissance)\b", re.IGNORECASE)),
    ("Medieval", re.compile(r"\b(?:orta\s*[cç]a[gğ]\w*|medieval|middle\s+ages)\b", re.IGNORECASE)),
    ("Baroque", re.compile(r"\b(?:barok|baroque)\b", re.IGNORECASE)),
    ("Viking", re.compile(r"\b(?:viking\w*)\b", re.IGNORECASE)),
    ("Ancient", re.compile(r"\b(?:antik\s+[cç]a[gğ]\w*|ancient|antiquity)\b", re.IGNORECASE)),
)
_DONEM_YERLER: tuple[tuple[str, re.Pattern], ...] = (
    ("Istanbul", re.compile(r"\b(?:[iİ]stanbul\w*|galata\w*|kas[iı]mpa[sş]a\w*|hali[cç]\w*|kostantiniyye\w*|constantinople)\b", re.IGNORECASE)),
    ("Anatolia", re.compile(r"\b(?:anadolu\w*|anatolia\w*)\b", re.IGNORECASE)),
    ("Venice", re.compile(r"\b(?:venedik\w*|venice)\b", re.IGNORECASE)),
    ("London", re.compile(r"\b(?:londra\w*|london)\b", re.IGNORECASE)),
    ("Paris", re.compile(r"\b(?:paris\w*)\b", re.IGNORECASE)),
    ("Rome", re.compile(r"\b(?:roma\w*|rome)\b", re.IGNORECASE)),
)


def _sira_eki(n):
    if 10 <= (n % 100) <= 20:
        return "th"
    return {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")


def donem_cikar(brief_md="", anlatim=""):
    """brief.md ve anlatim.md metninden belirlenimci olarak tarihsel donem + kultur baglami cikarir.
    Cagdas / tarihsel belirteci olmayan hikayelerde '' doner."""
    ham = f"{brief_md or ''}\n{anlatim or ''}".strip()
    if not ham:
        return ""
    temiz = _DONEM_TEMIZ_RE.sub(" ", ham)
    yil_m = _DONEM_YIL_RE.search(temiz)
    yil = yil_m.group(1) if yil_m else ""
    yuzyil = None
    for rx in (_DONEM_YY_TR_RE, _DONEM_YY_EN_RE):
        m = rx.search(temiz)
        if m:
            yuzyil = int(m.group(1))
            break
    if yuzyil is None:
        m_ad = _DONEM_YY_AD_RE.search(temiz)
        if m_ad:
            yuzyil = _DONEM_YY_AD_MAP.get(m_ad.group(1).lower())
    kultur = next((ad for ad, rx in _DONEM_KULTURLER if rx.search(temiz)), "")
    if not (yil or yuzyil or kultur):
        return ""
    yer = next((ad for ad, rx in _DONEM_YERLER if rx.search(temiz)), "")
    zaman = yil or (f"{yuzyil}{_sira_eki(yuzyil)}-century" if yuzyil else "")
    baslik = " ".join(p for p in (zaman, kultur, yer) if p)
    return f"{baslik}, period-accurate costumes, architecture and objects, no modern elements"


def donem_doldur(film, yaz=True):
    """continuity.json icinde donem bossa brief.md / anlatim.md metninden cikarip doldurur.
    Var olan dolu (yonetmen veya model) donemi ASLA ezmez."""
    film = Path(film)
    yol = film / "continuity.json"
    cont = _ortak.json_oku(yol, {}) or {}
    mevcut = _ortak.donem(cont)
    if mevcut and not _sablon_kilit_mi(mevcut):
        return mevcut
    brief_p = film / "00_brief" / "brief.md"
    anlatim_p = film / "00_brief" / "anlatim.md"
    brief_md = brief_p.read_text(encoding="utf-8") if brief_p.is_file() else ""
    anlatim = anlatim_p.read_text(encoding="utf-8") if anlatim_p.is_file() else ""
    cikarilan = donem_cikar(brief_md, anlatim)
    if cikarilan and yaz:
        _ortak.json_yaz(yol, {**cont, "donem": cikarilan})
    return cikarilan


_WHIP_PAN_YASAK_RE = re.compile(r"\b(?:whip\s*pan|h[ıi]zl[ıi]\s+[cç]evirme)\b", re.IGNORECASE)
_MUZIK_YASAK_RE = re.compile(
    r"\b(?:m[uü]zik\s+yok|m[uü]ziksiz|m[uü]zik\s+olmas[ıi]n|no\s+music|without\s+music)\b"
    r"|(?:\bm[uü]zik\s*:\s*yok\b|\byasaklar\s*:[^\n]*\bm[uü]zik\b)",
    re.IGNORECASE,
)
_YASAKLAR_BOLUM_RE = re.compile(r"(?im)^[ \t]*(?:#{1,4}[ \t]*yasaklar\b|[-*][ \t]*yasaklar\s*:|yasaklar\s*:)")
_YASAK_MUZIK_KELIME_RE = re.compile(r"\b(?:m[uü]zik|music)\b", re.IGNORECASE)


def _brief_muzik_yasak_mi(hikaye):
    """Brief/anlatimda muzik yasagi (satir ici veya cok satirli '## Yasaklar\\n- Müzik') acikca yaziliysa True."""
    metin = str(hikaye or "")
    if _MUZIK_YASAK_RE.search(metin):
        return True
    satirlar = metin.splitlines()
    for i, satir in enumerate(satirlar):
        if not _YASAKLAR_BOLUM_RE.match(satir):
            continue
        baslik_mi = satir.lstrip().startswith("#")
        for sonraki in satirlar[i + 1 : i + 12]:
            s = sonraki.strip()
            if not s:
                if not baslik_mi:
                    break
                continue
            if s.startswith("#"):
                break
            if not baslik_mi and re.match(r"^[-*]\s*[^:\n]{2,40}:", s) and not sonraki.startswith((" ", "\t")):
                break
            if _YASAK_MUZIK_KELIME_RE.search(s):
                return True
    return False
_GOZ_TEMASI_RE = re.compile(
    r"\b(?:direct\s+eye\s+contact|eye\s+contact|g[oö]z\s+temas[ıi]\w*|kameraya\s+bak\w*)\b",
    re.IGNORECASE,
)
_SEA_LEVEL_RE = re.compile(
    r"\b(?:sea[- ]level\s+handheld|deniz\s+seviyesinden\s+el\s+kameras[ıi])\b",
    re.IGNORECASE,
)

# SK-10: Eski SISTEM/sablon ornek dizelerinin normalize bicimleri (kucuk harf, TR->ASCII, noktalama/bosluk temiz).
_ORNEK_SIZINTI_KACIN_TR = frozenset({
    "insan hizli cevirme muzik",
    "insan hizli cevirme",
    "no people no humans no crew no whip pan",
    "no people no humans no whip pan",
    "no music",
    "muzik yok",
})
_ORNEK_SIZINTI_KACIN_EN = frozenset({
    "no people no humans no crew no whip pan",
    "no people no humans no whip pan",
    "no people no humans no crew",
    "no music",
})
_ORNEK_SIZINTI_CAPTURE = frozenset({
    "sea level handheld swell no whip pan",
    "deniz seviyesinden el kamerasi hizli cevirme yok",
    "film specific camera and lens language for every frame",
})
_ORNEK_SIZINTI_GRADE = frozenset({
    "neutral natural color soft contrast no stylized color grade",
    "film specific neutral colour and contrast no stylized look",
    "no stylized look",
})
_ORNEK_SIZINTI_BAKIS = frozenset({
    "direct eye contact",
    "no direct eye contact",
    "dogrudan goz temasi",
    "dogrudan goz temasi yok",
    "subject framing gaze direction",
})
_ORNEK_SIZINTI_AUDIO = frozenset({
    "no music",
    "muzik yok",
    "natural ambience only no music",
    "natural ambience only no dialogue no speech no voices no music",
})
_ORNEK_SIZINTI_FIZIK = frozenset({
    "physical grounding for ships vehicles props",
    "physical grounding for vehicles props",
})

_TEKIL_INSAN_YASAK_RE = re.compile(
    r"^\s*(?:"
    r"(?:no|without|zero|avoid)\s+(?:people|humans?|crew|persons?|extras?)"
    r"|insan(?:lar|s[ıi]z)?(?:\s+yok)?"
    r"|ekip(?:\s+yok)?"
    r"|fig[uü]ran(?:lar)?(?:\s+yok)?"
    r"|kimse\s+yok"
    r")\s*$",
    re.IGNORECASE,
)
_ACIK_OLUMSUZ_INSAN_RE = re.compile(
    r"\b(?:"
    r"(?:no|without|zero|avoid)\s+(?:people|humans?|crew|persons?|extras?)"
    r"|insan(?:lar)?\s+yok|insans[ıi]z|ekip\s+yok|fig[uü]ran(?:lar)?\s+yok|kimse\s+yok"
    r")\b",
    re.IGNORECASE,
)
_SATIR_ICI_INSAN_YASAK_RE = re.compile(
    r"\b(?:"
    r"(?:no|without|zero|avoid)\s+(?:people|humans?|crew|persons?|extras?)"
    r"|insan(?:lar|s[ıi]z)?(?:\s+yok)?"
    r"|ekip(?:\s+yok)?"
    r"|fig[uü]ran(?:lar)?(?:\s+yok)?"
    r"|kimse\s+yok"
    r")\b",
    re.IGNORECASE,
)


def _ornek_norm(deger):
    return " ".join(_kimlik_ad.katla(deger))


def _ornek_acikca_isteniyor_mu(alan, norm, hikaye, *, insan_yasak=None):
    if insan_yasak is None:
        insan_yasak = _sureklilik_kalite.film_insansiz_mi(anlatim=hikaye)
    if alan == "kacinilacaklar":
        # Brief/anlatim insani acikca yasakliyorsa ('İnsan yok') TR insan yasagi kopya sizinti sayilmaz (Kalyon uyumu).
        if norm == "insan hizli cevirme muzik":
            return insan_yasak
        if norm in ("no music", "muzik yok"):
            return _brief_muzik_yasak_mi(hikaye)
        return insan_yasak and bool(_WHIP_PAN_YASAK_RE.search(hikaye))
    if alan == "kacinilacaklar_en":
        if norm == "no people no humans no crew":
            return insan_yasak
        if norm == "no music":
            return _brief_muzik_yasak_mi(hikaye)
        return insan_yasak and bool(_WHIP_PAN_YASAK_RE.search(hikaye))
    if alan in ("capture_lock", "kurallar_tr.capture_lock"):
        if "sea level" in norm or "deniz seviyesinden" in norm:
            return bool(_SEA_LEVEL_RE.search(hikaye)) and bool(_WHIP_PAN_YASAK_RE.search(hikaye))
        return False
    if alan in ("gorsel_kurallar.bakis_yonu", "kurallar_tr.bakis_yonu"):
        if "eye contact" in norm or "goz temasi" in norm:
            return bool(_GOZ_TEMASI_RE.search(hikaye))
        return False
    if alan in ("audio_default", "kurallar_tr.audio_default"):
        return _brief_muzik_yasak_mi(hikaye)
    return False


def _ornek_sizintisi_temizle(oneri, hikaye, uyarilar, ham=None, *, film_insansiz=None):
    """SK-10: Modelin SISTEM/sablon ornek dizelerini birebir kopyaladigi alanlari (mevcut _INSAN_YOK_RE oncesi) temizler."""
    ust_kontroller = (
        ("kacinilacaklar", _ORNEK_SIZINTI_KACIN_TR),
        ("kacinilacaklar_en", _ORNEK_SIZINTI_KACIN_EN),
        ("capture_lock", _ORNEK_SIZINTI_CAPTURE),
        ("grade_lock", _ORNEK_SIZINTI_GRADE),
        ("audio_default", _ORNEK_SIZINTI_AUDIO),
    )
    uyarilan_audio = False
    for alan, ornekler in ust_kontroller:
        deger = str(oneri.get(alan) or "").strip()
        if not deger:
            continue
        norm = _ornek_norm(deger)
        if norm in ornekler and not _ornek_acikca_isteniyor_mu(alan, norm, hikaye, insan_yasak=film_insansiz):
            if alan in oneri:
                oneri[alan] = ""
            uyarilar.append(f"{alan}: sistem istemi örneği birebir kopyalandığı için temizlendi ({deger})")
            if alan == "audio_default":
                uyarilan_audio = True

    sozluk_kontroller = (
        ("gorsel_kurallar", (
            ("bakis_yonu", _ORNEK_SIZINTI_BAKIS),
            ("fizik", _ORNEK_SIZINTI_FIZIK),
        )),
        ("kurallar_tr", (
            ("audio_default", _ORNEK_SIZINTI_AUDIO),
            ("bakis_yonu", _ORNEK_SIZINTI_BAKIS),
            ("capture_lock", _ORNEK_SIZINTI_CAPTURE),
            ("grade_lock", _ORNEK_SIZINTI_GRADE),
            ("fizik", _ORNEK_SIZINTI_FIZIK),
        )),
    )
    for sozluk_adi, alanlar in sozluk_kontroller:
        sozluk = oneri.get(sozluk_adi)
        if not isinstance(sozluk, dict):
            continue
        for k, ornekler in alanlar:
            deger = str(sozluk.get(k) or "").strip()
            if not deger:
                continue
            norm = _ornek_norm(deger)
            tam_ad = f"{sozluk_adi}.{k}"
            if norm in ornekler and not _ornek_acikca_isteniyor_mu(tam_ad, norm, hikaye, insan_yasak=film_insansiz):
                sozluk.pop(k, None)
                uyarilar.append(f"{tam_ad}: sistem istemi örneği birebir kopyalandığı için temizlendi ({deger})")
                if k == "audio_default":
                    uyarilan_audio = True
        if not sozluk:
            oneri.pop(sozluk_adi, None)

    if isinstance(ham, dict) and not uyarilan_audio:
        ham_audio = str(ham.get("audio_default") or "").strip()
        if ham_audio:
            norm_a = _ornek_norm(ham_audio)
            if norm_a in _ORNEK_SIZINTI_AUDIO and not _ornek_acikca_isteniyor_mu("audio_default", norm_a, hikaye, insan_yasak=film_insansiz):
                uyarilar.append(f"audio_default: sistem istemi örneği birebir kopyalandığı için temizlendi ({ham_audio})")


def _insan_yasagi_temizle(metin, *, yalniz_olumsuz=False):
    """Insan yasak ifadelerini diger gecerli yasaklari/pozitif kurallari bozmadan ve artik virgul birakmadan temizler."""
    ham = str(metin or "").strip()
    if not ham:
        return "", False
    parcalar = re.split(r"\s*[,;]\s*", ham)
    kalan = []
    degisti = False
    satir_re = _ACIK_OLUMSUZ_INSAN_RE if yalniz_olumsuz else _SATIR_ICI_INSAN_YASAK_RE
    for p in parcalar:
        parca = p.strip()
        if not parca:
            continue
        if (not yalniz_olumsuz and _TEKIL_INSAN_YASAK_RE.fullmatch(parca)) or (
            yalniz_olumsuz and _ACIK_OLUMSUZ_INSAN_RE.fullmatch(parca)
        ):
            degisti = True
            continue
        yeni_p = satir_re.sub("", parca)
        if yeni_p != parca:
            degisti = True
            yeni_p = re.sub(r"\s*(?:/|\band\b|\bor\b|\bve\b|\bveya\b)\s*(?=(?:/|\band\b|\bor\b|\bve\b|\bveya\b|$))", " ", yeni_p, flags=re.IGNORECASE)
            yeni_p = re.sub(r"^\s*(?:/|\band\b|\bor\b|\bve\b|\bveya\b)\s+", "", yeni_p, flags=re.IGNORECASE)
            yeni_p = re.sub(r"\s*(?:/|\band\b|\bor\b|\bve\b|\bveya\b)\s*$", "", yeni_p, flags=re.IGNORECASE)
            yeni_p = re.sub(r"\s+", " ", yeni_p).strip(" ,;/-")
        if yeni_p:
            kalan.append(yeni_p)
    temiz = ", ".join(kalan)
    return temiz, degisti


def _hikayede_insan_var_mi(oneri, brief_md, anlatim="", shots=None):
    """Karakterlerde insan varsa veya anlatim/plan/brief metninde insan geciyorsa True."""
    kt = oneri.get("karakter_turleri") or {}
    for oid, tarif in (oneri.get("characters") or {}).items():
        if kt.get(oid) == "insan" or _karakter.karakter_turu(tarif) == "insan" or _INSAN_TARIF_RE.search(str(tarif or "")):
            return True
    plan_satirlari = _sureklilik_kalite._plan_satir_metinleri(shots)
    tum = "\n".join(p for p in [anlatim or "", *plan_satirlari, brief_md or ""] if str(p).strip())
    return _sureklilik_kalite.metinde_insan_geciyor_mu(tum)


def bos_kadro_uyarisi_film(film):
    """SK-10 ortak bos kadro kapisi: filmde adli/unvanli kisi geciyor, brief insani yasaklamiyor ve
    continuity.json['characters'] bossa acik Turkce durdurma mesaji dondurur; aksi halde None."""
    film = Path(film)
    cont = _ortak.json_oku(film / "continuity.json", {}) or {}
    chars = cont.get("characters") if isinstance(cont.get("characters"), dict) else {}
    if chars:
        return None
    brief_p = film / "00_brief" / "brief.md"
    anlatim_p = film / "00_brief" / "anlatim.md"
    brief_md = brief_p.read_text(encoding="utf-8") if brief_p.is_file() else ""
    anlatim = anlatim_p.read_text(encoding="utf-8") if anlatim_p.is_file() else ""
    sl = _ortak.json_oku(film / "03_previz" / "shotlist.json", {}) or {}
    shots = sl.get("shots") if isinstance(sl.get("shots"), list) else []
    if _sureklilik_kalite.film_insansiz_mi(brief_md=brief_md, anlatim=anlatim, shots=shots):
        return None
    sen = _ortak.json_oku(film / "02_senaryo" / "senaryo.json", {}) or {}
    kisiler = _sureklilik_kalite.hikayedeki_kisi_adlari(anlatim=anlatim, brief_md=brief_md, shots=shots, senaryo=sen)
    if not kisiler:
        return None
    kisi_str = ", ".join(kisiler)
    return (
        f"Boş kadro kapısı: anlatımda/planlarda kişi ({kisi_str}) geçiyor ancak continuity.json'da hiç karakter yok. "
        "Süreklilik adımı tamamlanmadı; Kadro ve mekânlar > Karakter ekle bölümünden karakterleri ekleyip yeniden deneyin."
    )


def temizle(ham, brief_md, plan_idleri, anlatim="", shots=None):
    if not isinstance(ham, dict):
        raise OneriHatasi(502, "Dil modelinin yaniti beklenen bicimde degil.")
    adlar = _yorumcu._ozel_adlar(f"{brief_md}\n{anlatim}")
    uyarilar = []
    oneri = {}
    tr_etiketler = {}
    for g in GRUPLAR:
        ogeler = {}
        grup_tr = {}
        for oge in ham.get(g) or []:
            oid, tarif = temiz_id((oge or {}).get("id", "")), str((oge or {}).get("tarif", "")).strip()
            if not oid or not tarif or oid in ogeler:
                continue
            if placeholder_mi(oid, tarif):
                uyarilar.append(f"{oid}: yer tutucu kayit, alinmadi")
                continue
            if _kimlik_ad.plan_kimligi_mi(oid) or oid in plan_idleri:
                uyarilar.append(f"{oid}: plan/sahne kimligi, sureklilik kaydi olarak alinmadi")
                continue
            if not _ingilizce_mi(tarif, adlar):
                uyarilar.append(f"{oid}: tarif Ingilizce degil, alinmadi")
                continue
            ogeler[oid] = tarif
            tr_val = str((oge or {}).get("tr") or "").strip()
            if tr_val:
                grup_tr[oid] = tr_val
        oneri[g] = ogeler
        if grup_tr:
            tr_etiketler[g] = grup_tr
        if g == "characters":
            kt = {}
            for oge in ham.get(g) or []:
                oid = temiz_id((oge or {}).get("id", ""))
                tur = str((oge or {}).get("tur") or "").strip()
                if oid in ogeler:
                    kt[oid] = tur if tur in _karakter.TURLER else _karakter.karakter_turu(ogeler[oid])
            oneri["karakter_turleri"] = kt
        if g == "objects":
            turler = {}
            for oge in ham.get(g) or []:
                oid = temiz_id((oge or {}).get("id", ""))
                tur = str((oge or {}).get("tur") or "").strip()
                if oid in ogeler and tur:
                    turler[oid] = tur if tur in NESNE_TURLERI else "diger"
            oneri["nesne_turleri"] = turler
    _canlilari_karaktere_tasi(oneri, tr_etiketler, uyarilar)
    if tr_etiketler:
        oneri["tr_etiketler"] = tr_etiketler
    for kilit in KILITLER:
        deger = str(ham.get(kilit, "")).strip()
        if kilit == "kacinilacaklar":
            oneri[kilit] = deger
        else:
            oneri[kilit] = deger if deger and _ingilizce_mi(deger, adlar) else ""
    if not oneri.get("donem"):
        cikarilan_donem = donem_cikar(brief_md, anlatim)
        if cikarilan_donem:
            oneri["donem"] = cikarilan_donem
    gk_ham = ham.get("gorsel_kurallar") if isinstance(ham.get("gorsel_kurallar"), dict) else {}
    gk = {}
    for hedef_k, kaynak_k in (("bakis_yonu", "bakis_yonu"), ("anatomi", "anatomi"), ("fizik", "fizik")):
        val = str(gk_ham.get(kaynak_k) or (gk_ham.get("prop_fizik") if hedef_k == "fizik" else "") or "").strip()
        if val and _ingilizce_mi(val, adlar):
            gk[hedef_k] = val
    if gk:
        oneri["gorsel_kurallar"] = gk
    ktr_ham = ham.get("kurallar_tr") if isinstance(ham.get("kurallar_tr"), dict) else {}
    ktr = {k: str(ktr_ham.get(k) or "").strip() for k in KURALLAR_TR_ALANLARI if str(ktr_ham.get(k) or "").strip()}
    if ktr:
        oneri["kurallar_tr"] = ktr
    hikaye = f"{brief_md}\n{anlatim}"
    film_insansiz = _sureklilik_kalite.film_insansiz_mi(
        brief_md=brief_md, anlatim=anlatim, shots=shots, oneri=oneri,
    )
    _ornek_sizintisi_temizle(oneri, hikaye, uyarilar, ham=ham, film_insansiz=film_insansiz)
    if film_insansiz:
        kt = oneri.get("karakter_turleri") or {}
        silinen = [
            oid for oid, tarif in list(oneri["characters"].items())
            if oid == "giant" or kt.get(oid) == "insan" or _INSAN_TARIF_RE.search(tarif)
        ]
        for oid in silinen:
            oneri["characters"].pop(oid, None)
            kt.pop(oid, None)
            uyarilar.append(f"{oid}: hikaye/brief 'insan yok' dedigi icin insan/dev karakter cikarildi")
        if "no people" not in (oneri.get("kacinilacaklar_en") or "").lower():
            mevcut_en = (oneri.get("kacinilacaklar_en") or "").strip().rstrip(",")
            oneri["kacinilacaklar_en"] = f"{mevcut_en}, no people, no humans, no crew" if mevcut_en else "no people, no humans, no crew"
        if not (oneri.get("kacinilacaklar") or "").strip():
            oneri["kacinilacaklar"] = "insan, ekip, figüran yok"
    elif _hikayede_insan_var_mi(oneri, brief_md, anlatim=anlatim, shots=shots):
        for alan in ("kacinilacaklar", "kacinilacaklar_en"):
            temiz_v, degisti = _insan_yasagi_temizle(oneri.get(alan, ""), yalniz_olumsuz=False)
            if degisti:
                oneri[alan] = temiz_v
                uyarilar.append(f"{alan}: anlatımda/planlarda insan geçtiği ve brief insanı yasaklamadığı için insan yasağı temizlendi")
        ktr_cur = oneri.get("kurallar_tr")
        if isinstance(ktr_cur, dict):
            for k in list(ktr_cur):
                temiz_v, degisti = _insan_yasagi_temizle(ktr_cur.get(k, ""), yalniz_olumsuz=True)
                if degisti:
                    if temiz_v:
                        ktr_cur[k] = temiz_v
                    else:
                        ktr_cur.pop(k, None)
                    uyarilar.append(f"kurallar_tr.{k}: anlatımda/planlarda insan geçtiği ve brief insanı yasaklamadığı için insan yasağı temizlendi")
            if not ktr_cur:
                oneri.pop("kurallar_tr", None)
    _sureklilik_kalite.sablon_celiski_temizle(oneri, tr_etiketler, hikaye, uyarilar)
    _sureklilik_kalite.hayvan_anatomisi_duzelt(oneri, uyarilar)
    # SK-2: Karakter tariflerindeki sahte meslek yasi / uydurma ozellik temizligi
    import _mekan_denetim
    import _tarif_denetim
    kt_map = oneri.get("karakter_turleri") or {}
    for cid, tarif in list((oneri.get("characters") or {}).items()):
        if kt_map.get(cid, _karakter.karakter_turu(tarif)) != "insan":
            continue
        tr_c = str((tr_etiketler.get("characters") or {}).get(cid) or "")
        temiz_c, ayik_c = _tarif_denetim.uydurma_temizle(tarif, kaynak_tarif=f"{hikaye}\n{tr_c}")
        if temiz_c and ayik_c:
            oneri["characters"][cid] = temiz_c
            uyarilar.append(f"{cid}: kaynakta olmayan yas/beden uydurmasi temizlendi ({', '.join(ayik_c[:4])})")
    sirali_plan_idleri = []
    for sh in shots or []:
        if isinstance(sh, dict) and sh.get("id") and not _sureklilik_kalite.sablon_plan_mi(sh):
            sid_s = str(sh["id"]).strip()
            if sid_s and sid_s not in sirali_plan_idleri:
                sirali_plan_idleri.append(sid_s)
    for b in ham.get("plan_baglari") or []:
        if isinstance(b, dict) and b.get("shot") in plan_idleri:
            sid_b = str(b["shot"]).strip()
            if sid_b and sid_b not in sirali_plan_idleri:
                sirali_plan_idleri.append(sid_b)
    for pid in sorted(str(x).strip() for x in (plan_idleri or ()) if x):
        if pid not in sirali_plan_idleri:
            sirali_plan_idleri.append(pid)

    insansiz_planlar = (
        set()
        if film_insansiz
        else _sureklilik_kalite.insansiz_plan_kimlikleri(
            anlatim=anlatim, shots=shots, plan_idleri=sirali_plan_idleri,
        )
    )
    baglar = []
    bag_gorulen = set()
    for b in ham.get("plan_baglari") or []:
        if not isinstance(b, dict) or b.get("shot") not in plan_idleri:
            continue
        sid = b["shot"]
        bag_gorulen.add(sid)
        loc, zaman = temiz_id(b.get("location", "")), temiz_id(b.get("time", ""))
        karakter = [temiz_id(c) for c in b.get("characters") or [] if temiz_id(c) in oneri["characters"]]
        kayit = {
            "shot": sid,
            "location": loc if loc in oneri["locations"] else "",
            "time": zaman if zaman in oneri["time_of_day"] else "",
            "characters": karakter,
        }
        if sid in insansiz_planlar:
            onceki_kar = list(karakter)
            kayit["characters"] = []
            kayit["insan_yok"] = True
            kayit["kacinilacaklar_en"] = _sureklilik_kalite.INSAN_YOK_NEGATIF_EN
            if onceki_kar:
                uyarilar.append(
                    f"{sid}: planda 'insan yok' belirtildiği için karakter bağı boşaltıldı ve "
                    f"plan düzeyinde '{_sureklilik_kalite.INSAN_YOK_NEGATIF_EN}' eklendi"
                )
        baglar.append(kayit)
    for sid in sirali_plan_idleri:
        if sid in insansiz_planlar and sid in plan_idleri and sid not in bag_gorulen:
            baglar.append({
                "shot": sid,
                "location": "",
                "time": "",
                "characters": [],
                "insan_yok": True,
                "kacinilacaklar_en": _sureklilik_kalite.INSAN_YOK_NEGATIF_EN,
            })
    # SK-3 & SK-3 P2: Mekan yer adi celiskisi (kimlige/bagli plana ozgu kanit) ve tarihi Osmanli/Istanbul silueti korumasi
    donem_etkin = str(oneri.get("donem") or "").strip()
    for lid, ltarif in list((oneri.get("locations") or {}).items()):
        tr_l = str((tr_etiketler.get("locations") or {}).get(lid) or "")
        kimlik_l, bagli_l = _mekan_denetim.mekan_kaynagi_topla(
            lid, {"tr": tr_l}, shots=shots or [], plan_baglari=baglar,
        )
        duz_l, notlar_l = _mekan_denetim.mekan_duzelt(
            ltarif,
            kimlik_metni=kimlik_l,
            bagli_metin=bagli_l,
            film_metni=hikaye,
            dil="en",
            donem=donem_etkin,
            loc_id=lid,
        )
        if notlar_l:
            oneri["locations"][lid] = duz_l
            for nl in notlar_l:
                uyarilar.append(f"{lid}: {nl}")
        if tr_l:
            duz_tr, _ = _mekan_denetim.mekan_duzelt(
                tr_l,
                kimlik_metni=kimlik_l,
                bagli_metin=bagli_l,
                film_metni=hikaye,
                dil="tr",
                donem=donem_etkin,
                siluet_koru=False,
                loc_id=lid,
            )
            if duz_tr != tr_l:
                tr_etiketler.setdefault("locations", {})[lid] = duz_tr
    if tr_etiketler:
        oneri["tr_etiketler"] = tr_etiketler
    oneri["plan_baglari"] = baglar
    return {"oneri": oneri, "uyarilar": uyarilar}


ZENGIN_MIN_KELIME, ZENGIN_MAKS_KELIME = 15, 120

ZENGIN_SISTEM = """You are an industrial product and film prop designer. Rewrite the object description as a 30 to 60 words visual specification in ENGLISH
(50 to 80 words for a ship or vehicle) for an image/3D model that does not know this kind of object. ALWAYS begin with the exact
concrete English functional name of the object (e.g. "antique brass-and-glass hourglass", "cast-bronze naval cannon") — never omit
the object noun or use ambiguous words like "bulb" alone. Include working anatomy, exact counts, symmetry, joinery, main colours,
materials, shape and proportions, the distinctive details and the era or nation. Cover every item of the engineering checklist below
when one is given. Never use the word silhouette: it makes the model draw a flat shape instead of the object. Keep every fact already
in the current description or the structure card; never add weather, lighting, sea, smoke or any scene element. One flowing noun
phrase, no list, no sentence about the film. Return only the JSON."""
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
    except _prompt_saglayici.SaglayiciHatasi as exc:
        raise OneriHatasi(422 if exc.kod == 2 else exc.kod, exc.mesaj) from None
    except (_mlx_istemci.MlxHatasi, _yorumcu.YorumHatasi) as exc:
        raise OneriHatasi(503, getattr(exc, "mesaj", None) or str(exc)) from exc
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


ZENGIN_GENEL = {
    "characters": """You are a film production designer. Rewrite the character description as a 25 to 45 words visual specification in ENGLISH
for an image model: species or age and sex, build, fur or skin colour and pattern, hair or mane, eyes, distinctive markings and expression.
Keep every fact already given. {tur} Never add scene elements, weather, lighting, other characters or story events. One flowing noun
phrase, no list, no sentence about the film. Return only the JSON.""",
    "locations": """You are an architectural set designer. Rewrite the location description as a 25 to 45 words visual specification in ENGLISH
for an image/3D model: whether it is an interior cutaway or exterior environment, permanent built structures, floor/wall layout,
orientation of repeating fixtures (e.g. cannons facing outward through side gunports), dominant colours and materials. Keep every
fact already given; never add characters, animals, people or unnamed vehicles, and NEVER add weather, fog, smoke, clouds, moon,
rain, fire or time of day. One flowing noun phrase, no list. Return only the JSON.""",
}
TUR_KURAL = {"hayvan": "This is an ordinary animal: describe natural animal anatomy and coat only; never describe clothing, a human body or human features.",
             "yaratik": "This is a creature: describe its anatomy and surface exactly as given; clothing only if the description names it.",
             "insan": "This is a human: age, build, face, hair and era-accurate clothing piece by piece with material and colour matching the story's setting."}
# "coat" tek basina YASAK DEGIL: hayvanda kurk demektir ve TUR_KURAL bunu ister; yalniz giysi olan bilesikler ve insan anatomisi yasak.
HAYVANA_YASAK = re.compile(
    r"\b(clothing|clothes|shirt|jeans|wearing|dressed|jacket|raincoat|overcoat|waistcoat|"
    r"(?:winter|rain|trench|lab)\s+coat|trousers|pants|vest|scarf|boots?|shoes?|hat|cap|glasses|"
    r"human|person|man|woman|hands?|fingers?|bipedal|upright|anthropomorphic)\b",
    re.IGNORECASE,
)


def zenginlestir_genel(grup, nesne, tarif, tur="", gonder=None):
    """Kisa karakter/mekan tarifini gorsel sartnameye genisletir (kayit YAPMAZ). Cok kisa kalirsa ya da hayvana giysi/insan ozelligi
    yazarsa geri bildirimle en fazla ZENGIN_DENEME kez yeniden istenir; sonunda hata verir. [olculdu] yerel model ilk denemede 3-11 kelime yazabiliyor."""
    sistem = ZENGIN_GENEL[grup].replace("{tur}", TUR_KURAL.get(tur, ""))
    mesajlar = [{"role": "system", "content": sistem},
                {"role": "user", "content": f"NAME: {nesne}\nKIND: {tur or 'unknown'}\nCURRENT DESCRIPTION: {tarif}\n"}]
    gonder = gonder or _yorumcu.hikaye_sohbet
    son = None
    for _ in range(ZENGIN_DENEME):
        govde = {"model": _yorumcu.hikaye_modeli(), "temperature": 0, "max_tokens": 400, "messages": mesajlar,
                 "response_format": {"type": "json_schema", "json_schema": {"name": "zengin_tarif", "strict": True, "schema": ZENGIN_SEMA}}}
        ham_icerik = None
        try:
            yanit = gonder(govde)
            ham_icerik = yanit["choices"][0]["message"]["content"]
            metin = _tarif_iste(govde, lambda _g, _y=yanit: _y)
            if tur == "hayvan" and grup == "characters" and HAYVANA_YASAK.search(metin):
                raise OneriHatasi(502, "Model hayvana giysi ya da insan ozelligi yazdi; tarif alinmadi.")
            return metin
        except _prompt_saglayici.SaglayiciHatasi as exc:
            raise OneriHatasi(422 if exc.kod == 2 else exc.kod, exc.mesaj) from None
        except (_mlx_istemci.MlxHatasi, _yorumcu.YorumHatasi) as exc:
            raise OneriHatasi(503, getattr(exc, "mesaj", None) or str(exc)) from exc
        except (urllib.error.URLError, OSError) as exc:
            raise OneriHatasi(503, "Yerel dil modeline ulasilamadi (MLX-Serve kapali olabilir).") from exc
        except (KeyError, IndexError, TypeError, ValueError):
            son = OneriHatasi(502, "Dil modelinin yaniti okunamadi; tekrar deneyin.")
            ham_icerik = str(ham_icerik or "{}")
            mesajlar = mesajlar + [
                {"role": "assistant", "content": ham_icerik},
                {"role": "user", "content": f"Rejected: {son.mesaj} Write 25 to 45 words in ENGLISH, as one flowing noun "
                 "phrase with concrete visual details, no clothing for animals. Return only the JSON."},
            ]
        except OneriHatasi as exc:
            if exc.kod != 502:
                raise
            son = exc
            mesajlar = mesajlar + [
                {"role": "assistant", "content": str(ham_icerik or "{}")},
                {"role": "user", "content": f"Rejected: {exc.mesaj} Write 25 to 45 words in ENGLISH, as one flowing noun "
                 "phrase with concrete visual details, no clothing for animals. Return only the JSON."},
            ]
    raise son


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
    gonder = gonder or _yorumcu.hikaye_sohbet
    en_iyi, en_iyi_eksik = "", None
    for deneme in range(ZENGIN_DENEME):
        govde = {"model": _yorumcu.hikaye_modeli(), "temperature": 0, "max_tokens": 700, "messages": mesajlar,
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


def _sablon_kilit_mi(deger):
    """Deger bossa ya da templates/continuity.json varsayilan sablon metniyse True (otomatik doldurma ezebilir)."""
    s = str(deger or "").strip().lower()
    if not s:
        return True
    return any(isaret in s for isaret in _SABLON_KILIT_ISARETLERI)


def _kayitli_es(grup_adi, grup, oid, tr_metin, tarif):
    """Yeni kimligin kayitli esi: ortak TR/EN eslestirici (`_kimlik_eslestir`) tek kaynaktir."""
    import _kimlik_eslestir
    kayitlar = dict(grup)
    es, _ = _kimlik_eslestir.eslesen_kimlik(
        grup_adi, oid, kayitlar, tr=str(tr_metin or "").strip(), description=str(tarif or "")
    )
    return es


def kayitlilari_ayikla_ayrintili(oneri, cont):
    """GUI taslagi icin: kayitli kimliklerin farkli yazim ve TR/EN kopyalarini cikarir.
    Donus: (yeni_oneri, zaten_kayitli, uyarilar). Girdi degismez."""
    import _kimlik_eslestir
    return _kimlik_eslestir.adaylari_tekillestir(oneri, cont)


def kayitlilari_ayikla(oneri, cont):
    """GUI taslagi icin: kayitli bir kimligin ayni varligi olan (farkli yazimli/TR-EN) oneri kimliklerini cikarir.
    Birebir ayni kimlik kalir (on yuz var olani ezmez). Girdi degismez; (yeni_oneri, uyarilar) doner."""
    yeni, _zaten, uyarilar = kayitlilari_ayikla_ayrintili(oneri, cont)
    return yeni, uyarilar


def yaz(film, oneri, kaynak="otomatik"):
    """Oneriyi continuity.json'a ekler: var olan kimlik ve yonetmenin ozel kilidi ASLA ezilmez; dokunulmamis sablon kilitleri guncellenir.
    Kayitli bir kimlikle ayni varlik olan (guclu kanit, `_kimlik.esles`) yeni kimlik EKLENMEZ (F13)."""
    return yaz_ayrintili(film, oneri, kaynak)[0]


def yaz_ayrintili(film, oneri, kaynak="otomatik"):
    """(eklenen, es_sayilan): es_sayilan = [(grup, yeni_id, kayitli_id)] yeni kimligi kayitliyla ayni sayilip eklenmeyenler."""
    import _kimlik
    film = Path(film)
    yol = film / "continuity.json"
    cont = _ortak.json_oku(yol, {}) or {}
    eklenen = []
    es_sayilan = []
    yeni = dict(cont)
    tr_etiketler = oneri.get("tr_etiketler") if isinstance(oneri.get("tr_etiketler"), dict) else {}
    brief_m = (film / "00_brief" / "brief.md").read_text(encoding="utf-8") if (film / "00_brief" / "brief.md").is_file() else ""
    anlatim_m = (film / "00_brief" / "anlatim.md").read_text(encoding="utf-8") if (film / "00_brief" / "anlatim.md").is_file() else ""
    donem_tum = f"{cont.get('donem') or ''} {oneri.get('donem') or ''} {brief_m} {anlatim_m}"
    tarihsel = _sureklilik_kalite.tarihsel_donem_mi(donem_tum)
    acik_modern = _sureklilik_kalite.acik_modern_cihaz_geciyor_mu(f"{brief_m}\n{anlatim_m}") if tarihsel else True
    for g in GRUPLAR:
        grup = dict(cont.get(g) or {})
        grup_tr = tr_etiketler.get(g) if isinstance(tr_etiketler.get(g), dict) else {}
        for oid, tarif in (oneri.get(g) or {}).items():
            if oid in grup or _kimlik_ad.plan_kimligi_mi(oid):
                continue
            tr_metin = str(grup_tr.get(oid) or "").strip()
            if (kaynak == "otomatik" and tarihsel and g == "objects" and not acik_modern
                    and _sureklilik_kalite.modern_nesne_mi(oid, str(tarif or ""), tr_metin)):
                continue
            kayitli = _kayitli_es(g, grup, oid, tr_metin, tarif)
            if kayitli:
                es_sayilan.append((g, oid, kayitli))
                if _kimlik._terse_mi(grup[kayitli], kayitli):
                    grup[kayitli] = {**grup[kayitli], "tarif_onceki": grup[kayitli].get("description", ""), "description": tarif}
                continue
            grup[oid] = {"description": tarif, "kaynak": kaynak}
            if tr_metin:
                grup[oid]["tr"] = tr_metin
            if g == "characters" and (oneri.get("karakter_turleri") or {}).get(oid):
                grup[oid]["tur"] = oneri["karakter_turleri"][oid]
            tur = (oneri.get("nesne_turleri") or {}).get(oid) if g == "objects" else None
            if tur:
                grup[oid].update(tur=tur, kritik=tur in KRITIK_TURLER, kritik_kaynak="model")
            eklenen.append((g, oid))
        yeni[g] = grup
    for k in KILITLER:
        if oneri.get(k) and _sablon_kilit_mi(cont.get(k)):
            yeni[k] = oneri[k]
    if _sablon_kilit_mi(yeni.get("donem")):
        brief_p = film / "00_brief" / "brief.md"
        anlatim_p = film / "00_brief" / "anlatim.md"
        cikarilan = donem_cikar(
            brief_p.read_text(encoding="utf-8") if brief_p.is_file() else "",
            anlatim_p.read_text(encoding="utf-8") if anlatim_p.is_file() else "",
        )
        if cikarilan:
            yeni["donem"] = cikarilan
    if isinstance(oneri.get("gorsel_kurallar"), dict):
        mevcut_gk = dict(cont.get("gorsel_kurallar") or {}) if isinstance(cont.get("gorsel_kurallar"), dict) else {}
        for gk_k, gk_v in oneri["gorsel_kurallar"].items():
            hedef_k = "fizik" if gk_k == "prop_fizik" else gk_k
            if gk_v and _sablon_kilit_mi(mevcut_gk.get(hedef_k)):
                mevcut_gk[hedef_k] = gk_v
        if mevcut_gk:
            yeni["gorsel_kurallar"] = mevcut_gk
    # H4(b)/(c): yalniz hayvan karakter varsa sablon/insansi anatomi yerine HAYVAN_ANATOMI yaz; karaktersiz filmde sablon insansi anatomiyi tasima.
    son_gk = dict(yeni.get("gorsel_kurallar") or {}) if isinstance(yeni.get("gorsel_kurallar"), dict) else {}
    if _sureklilik_kalite.hayvan_yalniz_mi(yeni.get("characters") or {}):
        mevcut_an = str(son_gk.get("anatomi") or "").strip()
        if not mevcut_an or _sablon_kilit_mi(mevcut_an) or _sureklilik_kalite.insansi_anatomi_mi(mevcut_an):
            son_gk["anatomi"] = _karakter.HAYVAN_ANATOMI
            yeni["gorsel_kurallar"] = son_gk
    elif not (yeni.get("characters") or {}) and _sablon_kilit_mi(son_gk.get("anatomi")):
        son_gk.pop("anatomi", None)
        if son_gk:
            yeni["gorsel_kurallar"] = son_gk
        else:
            yeni.pop("gorsel_kurallar", None)
    mevcut_ktr = dict(cont.get("kurallar_tr") or {}) if isinstance(cont.get("kurallar_tr"), dict) else {}
    oneri_ktr = oneri.get("kurallar_tr") if isinstance(oneri.get("kurallar_tr"), dict) else {}
    gk_son = yeni.get("gorsel_kurallar") if isinstance(yeni.get("gorsel_kurallar"), dict) else {}
    if _sureklilik_kalite.hayvan_yalniz_mi(yeni.get("characters") or {}):
        if _sureklilik_kalite.insansi_anatomi_mi(mevcut_ktr.get("anatomi")) or _sablon_kilit_mi(mevcut_ktr.get("anatomi")):
            mevcut_ktr["anatomi"] = _sureklilik_kalite.HAYVAN_ANATOMI_TR
    for k in KURALLAR_TR_ALANLARI:
        if str(mevcut_ktr.get(k) or "").strip():
            continue
        if str(oneri_ktr.get(k) or "").strip():
            mevcut_ktr[k] = str(oneri_ktr[k]).strip()
        else:
            yedek = str(yeni.get(k) or "") if k in ("capture_lock", "grade_lock", "audio_default") else str(gk_son.get(k) or "")
            if yedek.strip():
                mevcut_ktr[k] = yedek.strip()
    if mevcut_ktr:
        yeni["kurallar_tr"] = mevcut_ktr
    _ortak.json_yaz(yol, yeni)
    return eklenen, es_sayilan


def senaryo_ozeti(film):
    """Senaryo sahneleri varsa oneriye baglam olarak eklenir (kayitsiz ogeler ikinci turda yakalanir)."""
    sen = _ortak.json_oku(Path(film) / "02_senaryo" / "senaryo.json", {}) or {}
    satirlar = [f"{s.get('no')}. {s.get('baslik', '')}: {s.get('olay') or s.get('ozet') or ''}"
                + "".join(f" [new: {y.get('ad')}]" for y in s.get("yeni_oneriler") or [] if isinstance(y, dict))
                for s in sen.get("sahneler") or [] if isinstance(s, dict)]
    return ("\n\nSCREENPLAY SCENES:\n" + "\n".join(satirlar)) if satirlar else ""


TUR_GRUP = {
    "karakter": "characters",
    "karakterler": "characters",
    "characters": "characters",
    "mekan": "locations",
    "locations": "locations",
    "nesne": "objects",
    "nesneler": "objects",
    "objects": "objects",
    "saat": "time_of_day",
    "time_of_day": "time_of_day",
}
_SERBEST_GRUP = (
    ("mekan", "locations", False),
    ("saat", "time_of_day", False),
    ("karakterler", "characters", True),
    ("nesneler", "objects", True),
)


def onerileri_terfi_et(film, adlar=None, yaz=False, *, kaynak="senaryo_terfi", tumu=False, ek_oneriler=None):
    """Kilitli giris: yaz=True iken continuity.json oku-degistir-yaz dongusu flock altinda calisir."""
    if not yaz:
        return _onerileri_terfi_et_ic(film, adlar, yaz, kaynak=kaynak, tumu=tumu, ek_oneriler=ek_oneriler)
    with _ortak.dosya_kilidi(Path(film) / "continuity.json"):
        return _onerileri_terfi_et_ic(film, adlar, yaz, kaynak=kaynak, tumu=tumu, ek_oneriler=ek_oneriler)


def _onerileri_terfi_et_ic(film, adlar=None, yaz=False, *, kaynak="senaryo_terfi", tumu=False, ek_oneriler=None):
    """02_senaryo/senaryo.json icindeki yeni_oneriler ve kayitsiz serbest_beyan ogelerini continuity.json'a terfi ettirir.
    yaz=True iken mevcut continuity.json icin zaman damgali continuity.json.<zaman>.v1.bak yedegi alir (oncekiler korunur); asset_states ve spatial_layouts alanlarini korur.
    SK-4/SK-6 P2: Otomatik (kaynak='otomatik') ve toplu (tumu=True / adlar=None) terfi, yok sayilmis onerileri
    _senaryo.kayitsiz_oneriler ortak yardimcisi uzerinden suzer; yonetmenin acik tekil secimi (kaynak!='otomatik',
    adlar verilmis, tumu=False) izinli olur ve terfi edilen ogeyi yok_sayilanlar listesinden cikarir."""
    import _plan_bagla
    import _senaryo
    film = Path(film)
    sen_yol = film / "02_senaryo" / "senaryo.json"
    cont_yol = film / "continuity.json"
    sen = _ortak.json_oku(sen_yol, {}) or {}
    cont = _ortak.json_oku(cont_yol, {}) or {}

    kaynak_deger = str(kaynak or "senaryo_terfi").strip() or "senaryo_terfi"
    filtre = None
    if adlar is not None and not tumu:
        ham_filtre = [adlar] if isinstance(adlar, str) else list(adlar)
        filtre = set()
        for x in ham_filtre:
            xs = str(x or "").strip()
            if xs:
                filtre.add(xs.lower())
                tid = temiz_id(xs)
                if tid:
                    filtre.add(tid)

    # Yonetmenin acik tekil terfi secimi (kaynak != 'otomatik', belirli adlar secili, tumu=False)
    acik_tekil_yonetmen = bool((not tumu) and filtre and kaynak_deger != "otomatik")
    yok_sayilan = _senaryo.yok_sayilanlar(film)
    grup_tur = {g: t for t, g in _senaryo.TUR_KIMLIK_GRUBU.items()}

    brief_m = (film / "00_brief" / "brief.md").read_text(encoding="utf-8") if (film / "00_brief" / "brief.md").is_file() else ""
    anlatim_m = (film / "00_brief" / "anlatim.md").read_text(encoding="utf-8") if (film / "00_brief" / "anlatim.md").is_file() else ""
    donem_tum = f"{cont.get('donem') or ''} {brief_m} {anlatim_m}"
    tarihsel = _sureklilik_kalite.tarihsel_donem_mi(donem_tum)
    acik_modern = _sureklilik_kalite.acik_modern_cihaz_geciyor_mu(f"{brief_m}\n{anlatim_m}") if tarihsel else True

    adaylar = []
    atlanan = []
    gorulen = set()

    def _aday_ekle(grup, ham_ad, neden="", kaynak_etiket="", id_en=""):
        ad_str = str(ham_ad or "").strip()
        if not ad_str or ad_str == "_yok":
            return
        oid = temiz_id(id_en) if str(id_en or "").strip() else temiz_id(ad_str)
        if not oid or placeholder_mi(oid, ad_str) or _kimlik_ad.plan_kimligi_mi(oid):
            return
        if filtre is not None and oid not in filtre and temiz_id(ad_str) not in filtre and ad_str.lower() not in filtre:
            return
        if kaynak_etiket == "sureklilik_suzgec" and filtre is None:
            atlanan.append({"grup": grup, "id": oid, "ad": ad_str, "neden": "sureklilik_suzgec_elendi"})
            return
        if tarihsel and grup == "objects" and not acik_modern and _sureklilik_kalite.modern_nesne_mi(oid, ad_str, neden):
            atlanan.append({"grup": grup, "id": oid, "ad": ad_str, "neden": "tarihsel_donem_modern_nesne"})
            return
        anahtar = (grup, oid)
        if anahtar in gorulen:
            return
        gorulen.add(anahtar)
        adaylar.append((grup, oid, ad_str, str(neden or "").strip()))

    ek_liste = list(ek_oneriler or [])
    if ek_oneriler is None and (film / "03_previz" / "shotlist.json").is_file():
        ek_liste = list((_plan_bagla.planlari_bagla(film, yaz=False) or {}).get("yeni_oneriler") or [])

    for y in [*(sen.get("yeni_oneriler") or []), *ek_liste]:
        if not isinstance(y, dict):
            continue
        grup = TUR_GRUP.get(str(y.get("tur") or "").strip().lower())
        if grup:
            _aday_ekle(grup, y.get("ad"), y.get("neden") or "", str(y.get("kaynak") or "").strip(), str(y.get("id_en") or ""))

    for s in sen.get("sahneler") or []:
        if not isinstance(s, dict):
            continue
        for y in s.get("yeni_oneriler") or []:
            if not isinstance(y, dict):
                continue
            grup = TUR_GRUP.get(str(y.get("tur") or "").strip().lower())
            if grup:
                _aday_ekle(grup, y.get("ad"), y.get("neden") or "", str(y.get("kaynak") or "").strip(), str(y.get("id_en") or ""))
        sb = s.get("serbest_beyan")
        if isinstance(sb, dict):
            for alan, grup, liste_mi in _SERBEST_GRUP:
                deger = sb.get(alan)
                ogeler = deger if (liste_mi and isinstance(deger, list)) else ([deger] if deger else [])
                for oge in ogeler:
                    _aday_ekle(grup, oge, "gecis 1 serbest_beyan")

    # SK-4/SK-6 P2: Otomatik ve toplu yolda yok sayilan oneriler _senaryo.kayitsiz_oneriler ortak yardimcisiyla suzulur
    if not acik_tekil_yonetmen and yok_sayilan and adaylar:
        aday_kayitlari = [
            {"tur": grup_tur.get(g, ""), "ad": ham_ad, "_idx": idx}
            for idx, (g, _oid, ham_ad, _neden) in enumerate(adaylar)
        ]
        kalan_idx = {o["_idx"] for o in _senaryo.kayitsiz_oneriler(aday_kayitlari, {}, yok_sayilan)}
        suzulen = []
        for idx, oge in enumerate(adaylar):
            g, oid, ham_ad, _neden = oge
            if idx not in kalan_idx:
                atlanan.append({"grup": g, "id": oid, "ad": ham_ad, "neden": "yok_sayildi"})
            else:
                suzulen.append(oge)
        adaylar = suzulen

    yeni = dict(cont)
    for g in GRUPLAR:
        yeni[g] = dict(cont.get(g) or {})
    if "asset_states" in cont:
        yeni["asset_states"] = dict(cont["asset_states"]) if isinstance(cont["asset_states"], dict) else cont["asset_states"]
    if "spatial_layouts" in cont:
        yeni["spatial_layouts"] = dict(cont["spatial_layouts"]) if isinstance(cont["spatial_layouts"], dict) else cont["spatial_layouts"]

    eklenen = []
    for grup, oid, ham_ad, neden in adaylar:
        if oid in yeni[grup]:
            atlanan.append({"grup": grup, "id": oid, "ad": ham_ad, "neden": "zaten_kayitli"})
            continue
        kayitlar = {k: v for k, v in yeni[grup].items() if isinstance(v, dict)}
        import _kimlik_eslestir
        es, _ = _kimlik_eslestir.eslesen_kimlik(grup, oid, kayitlar, tr=ham_ad, description=ham_ad)
        if es:
            atlanan.append({"grup": grup, "id": oid, "ad": ham_ad, "neden": "ayni_varlik", "kayitli": es})
            continue
        sablon = _plan_bagla.terfi_sablonu(grup, oid, ham_ad=ham_ad)
        kayit = {
            "description": (sablon["description"] if sablon and sablon.get("description") else ham_ad),
            "tr": ham_ad,
            "kaynak": kaynak_deger,
        }
        if neden:
            kayit["not"] = neden
        if grup == "characters":
            kayit["tur"] = (sablon.get("tur") if sablon else None) or _karakter.karakter_turu(ham_ad)
        elif grup == "objects":
            obj_tur = (sablon.get("tur") if sablon else None) or "diger"
            kayit["tur"] = obj_tur
            if obj_tur in KRITIK_TURLER:
                kayit["kritik"] = True
                kayit["kritik_kaynak"] = "kural"
        yeni[grup][oid] = kayit
        eklenen.append({"grup": grup, "id": oid, "ad": ham_ad, "neden": neden})

    yedek_str = ""
    if yaz and eklenen:
        yeni["schema_version"] = "2.0"
        if cont_yol.exists():
            yedek_str = str(_senaryo.yedekle_v1(cont_yol))
        _ortak.json_yaz(cont_yol, yeni)
        if acik_tekil_yonetmen and yok_sayilan:
            for item in eklenen:
                tur_k = grup_tur.get(item["grup"])
                _senaryo.oneri_yok_say_kaldir(film, item["ad"], tur=tur_k)
                if item["id"] != item["ad"]:
                    _senaryo.oneri_yok_say_kaldir(film, item["id"], tur=tur_k)

    return {"eklenen": eklenen, "atlanan": atlanan, "yedek": yedek_str, "yazildi": bool(yaz and eklenen)}


# =============================================================================
# SK-7a: Mevcut continuity kimligi icin "Tarif Duzelt" (onizleme + kosullu uygulama)
# =============================================================================

_DUZELT_KIMLIK_RE = re.compile(r"^[a-z0-9_]{1,64}$")
_TEKIL_LEAN_RE = re.compile(r"\b(?:lean|slender|skinny)(?:\s+(?:build|physique|body|frame))?\b", re.IGNORECASE)
_KISI_BAS_RE = re.compile(r"\b(?:man|woman|boy|girl|child|youth|person|figure|adult|elderly|captain|pasha|sailor|carpenter)\b", re.IGNORECASE)

_OSMANLI_KOSTUM_DEGISIM: tuple[tuple[re.Pattern, str, str], ...] = (
    (
        re.compile(r"\b(?:ornate\s+)?brass\s+buttons?\s+on\s+coat\s+cuffs?\b", re.IGNORECASE),
        "braided silk cord fastenings on kaftan cuffs",
        "braided",
    ),
    (
        re.compile(r"\bcoat\s+cuffs?\b", re.IGNORECASE),
        "kaftan cuffs",
        "kaftan cuffs",
    ),
    (
        re.compile(r"\b(?:(?:long|dark|heavy|thick|coarse|wool|leather|worn|weathered),?\s+)*(?:buttoned\s+|double[- ]breasted\s+|tailored\s+|frock\s+|pea\s*|trench\s*|over|rain|business\s+|modern\s+)?coats?\b", re.IGNORECASE),
        "dark wool Ottoman kaftan over coarse linen entari",
        "kaftan",
    ),
    (
        re.compile(r"\b(?:fitted\s+|dark\s+(?:wool\s+)?)?breeches\b", re.IGNORECASE),
        "loose dark Ottoman salvar and woven waist sash",
        "salvar",
    ),
    (
        re.compile(r"\b(?:ornate\s+)?brass\s+buttons?\b", re.IGNORECASE),
        "braided silk cord fastenings",
        "braided",
    ),
    (
        re.compile(r"\bwaistcoats?\b", re.IGNORECASE),
        "woven Ottoman wool yelek",
        "yelek",
    ),
    (
        re.compile(r"\b(?:cravat|necktie)\b", re.IGNORECASE),
        "woven cloth neck wrap",
        "neck wrap",
    ),
    (
        re.compile(r"\b(?:top\s+hat|bowler\s+hat|tricorne?|fedora|cowboy\s+hat|wide-brimmed\s+western\s+hat|western\s+hat|stetson|trilby|baseball\s+cap|beanie)\b", re.IGNORECASE),
        "wrapped dark cloth kavuk turban over felt cap",
        "kavuk",
    ),
    (
        re.compile(r"\b(?:tailored\s+suit|business\s+suit|suit\s+jacket|tuxedo|blazers?|tailcoat)\b|\bsuit(?!\s+of\s+armou?r)\b", re.IGNORECASE),
        "dark wool Ottoman kaftan with woven waist sash",
        "kaftan",
    ),
    (
        re.compile(r"\b(?:modern\s+shirt|polo\s+shirt|t-?shirt|tee\s+shirt|hoodies?|sweatshirts?)\b", re.IGNORECASE),
        "coarse hand-woven linen entari tunic",
        "entari",
    ),
    (
        re.compile(r"\b(?:puffer\s+|bomber\s+|leather\s+)?jackets?\b|\b(?:parka|windbreaker|tracksuit|mackintosh)\b", re.IGNORECASE),
        "coarse wool Ottoman aba",
        "aba",
    ),
    (
        re.compile(r"\b(?:trousers|jeans|denim|sweatpants|leggings)\b", re.IGNORECASE),
        "loose dark Ottoman salvar",
        "salvar",
    ),
    (
        re.compile(r"\b(?:sneakers?|cowboy\s+boots?)\b", re.IGNORECASE),
        "worn curved-toe leather boots",
        "curved-toe",
    ),
    (
        re.compile(r"\bwide\s+lapels?\b", re.IGNORECASE),
        "trimmed kaftan collar",
        "kaftan collar",
    ),
    (
        re.compile(r"\b(?:zippers?|zipped|velcro)\b", re.IGNORECASE),
        "woven cord ties",
        "cord ties",
    ),
    (
        re.compile(r"\b(?:plastic|nylon|polyester|acrylic|vinyl|spandex|kevlar|gore-tex)\b", re.IGNORECASE),
        "coarse hand-woven wool",
        "wool",
    ),
    (
        re.compile(r"\b(?:sunglasses|wristwatch|smartwatch|smartphone|cellphone|mobile\s+phone|headphones|earbuds|neon)\b", re.IGNORECASE),
        "",
        "",
    ),
)

_GENEL_TARIHSEL_DEGISIM: tuple[tuple[re.Pattern, str, str], ...] = (
    (
        re.compile(r"\b(?:tailored\s+suit|business\s+suit|suit\s+jacket|tuxedo|blazers?)\b|\bsuit(?!\s+of\s+armou?r)\b", re.IGNORECASE),
        "heavy period wool garment",
        "period wool",
    ),
    (
        re.compile(r"\b(?:modern\s+shirt|polo\s+shirt|t-?shirt|tee\s+shirt|hoodies?|sweatshirts?)\b", re.IGNORECASE),
        "coarse hand-woven linen tunic",
        "linen tunic",
    ),
    (
        re.compile(r"\b(?:puffer\s+|bomber\s+)?jackets?\b|\b(?:parka|windbreaker|tracksuit)\b", re.IGNORECASE),
        "heavy period wool cloak",
        "wool cloak",
    ),
    (
        re.compile(r"\b(?:trousers|jeans|denim|sweatpants|leggings)\b", re.IGNORECASE),
        "coarse woven period hose",
        "period hose",
    ),
    (
        re.compile(r"\bsneakers?\b", re.IGNORECASE),
        "worn period leather boots",
        "leather boots",
    ),
    (
        re.compile(r"\b(?:zippers?|zipped|velcro)\b", re.IGNORECASE),
        "woven cord ties",
        "cord ties",
    ),
    (
        re.compile(r"\b(?:plastic|nylon|polyester|acrylic|vinyl|spandex|kevlar|gore-tex)\b", re.IGNORECASE),
        "hand-woven wool",
        "wool",
    ),
    (
        re.compile(r"\b(?:sunglasses|wristwatch|smartwatch|smartphone|cellphone|mobile\s+phone|headphones|earbuds|neon)\b", re.IGNORECASE),
        "",
        "",
    ),
)

_NESNE_MODERN_DEGISIM: tuple[tuple[re.Pattern, str], ...] = (
    (re.compile(r"\bplastic\b", re.IGNORECASE), "carved dark wood"),
    (re.compile(r"\bnylon\b", re.IGNORECASE), "braided hemp cord"),
    (re.compile(r"\b(?:polyester|acrylic|vinyl)\b", re.IGNORECASE), "coarse woven wool"),
    (re.compile(r"\b(?:zippers?|zipped|velcro)\b", re.IGNORECASE), "leather lacing"),
    (re.compile(r"\bflashlight\b", re.IGNORECASE), "brass oil lantern"),
    (re.compile(r"\bneon\b", re.IGNORECASE), "warm candlelit"),
)

_DUZELT_LLM_SISTEM = (
    "You are a film continuity supervisor fixing period anachronisms, cross-character leaks and invented stock "
    "attributes in an existing character description. Rewrite ONLY what contradicts the film era or THIS character's "
    "own source evidence while preserving every concrete visual detail stated for THIS character only. "
    "NEVER copy clothing, footwear or traits from sibling characters in the film. "
    "`description` MUST describe ONLY permanent physical appearance and garments for a neutral studio turnaround sheet: "
    "NEVER write shot actions, framing, camera angles, lighting or composition (e.g. 'profile', 'against twilight mist', "
    "'holding ... to his lips', 'silhouette against', 'camera', 'framing'), and NEVER drop valid existing period clothing from `description`. "
    "NEVER write placeholder filler strings like 'Not specified', 'Not visible', 'unspecified', 'unknown', 'N/A', '(boş)', "
    "'belirtilmemiş' or 'görünmüyor' in `alanlar` or `alanlar_tr` (use empty string '' when unknown). "
    "Write ENGLISH ONLY in `description` and `alanlar` values. Keep Turkish `tr` and `alanlar_tr` concise, natural "
    "and fully aligned with the exact English garment types (entari->entari NEVER kaftan, kaftan->kaftan, aba->aba, "
    "salvar->şalvar, sash->kuşak, yemeni->yemeni; no em dashes, no stale European garment terms). "
    "Preserve valid age and role context from the source in Turkish `tr`. "
    "NEVER invent stock labels like 'lean', 'middle-aged', 'in his middle years' or 'captain's age', and NEVER "
    "write meaningless single-word placeholders like 'build' or unmentioned 'scars'/'beard' in `ayirt`. "
    "Return only JSON matching the schema."
)

_ELLE_DUZENLE_MESAJI = "Otomatik düzeltilemedi, elle düzenle."

_TR_AVRUPA_KALINTI_RE = re.compile(
    r"\b(?:"
    r"a[gğ][iı]r\s+koyu\s+y[uü]n\s+ceket\w*|"
    r"koyu,?\s+a[gğ][iı]r\s+y[uü]n\s+(?:c[uü]bbe|ceket|palto)\w*|"
    r"y[uü]n\s+ceket\w*|"
    r"v[uü]cuda\s+oturan\s+pantolon\w*|"
    r"pantolon\w*|"
    r"pirin[cç]\s+d[uü][gğ]me\w*|"
    r"d[uü][gğ]meli\s+(?:palto|ceket)\w*|"
    r"kaptan[iı]n\s+ya[sş][iı]"
    r")\b",
    re.IGNORECASE,
)

_EN_TR_PARCA_SOZLUK: tuple[tuple[re.Pattern, str], ...] = (
    (re.compile(r"^dark\s+wool\s+ottoman\s+kaftan\s+over\s+coarse\s+linen\s+entari$", re.IGNORECASE), "kaba keten entari üzerine koyu yün Osmanlı kaftanı"),
    (re.compile(r"^dark\s+ottoman\s+wool\s+kaftan$", re.IGNORECASE), "koyu yün Osmanlı kaftanı"),
    (re.compile(r"^dark\s+wool\s+ottoman\s+kaftan\s+with\s+woven\s+waist\s+sash$", re.IGNORECASE), "dokuma bel kuşaklı koyu yün Osmanlı kaftanı"),
    (re.compile(r"^dark\s+wool\s+ottoman\s+kaftan$", re.IGNORECASE), "koyu yün Osmanlı kaftanı"),
    (re.compile(r"^ottoman\s+kaftan$", re.IGNORECASE), "Osmanlı kaftanı"),
    (re.compile(r"^loose\s+dark\s+ottoman\s+salvar\s+and\s+woven\s+waist\s+sash$", re.IGNORECASE), "bol koyu Osmanlı şalvarı ve dokuma bel kuşağı"),
    (re.compile(r"^loose\s+dark\s+ottoman\s+salvar$", re.IGNORECASE), "bol koyu Osmanlı şalvarı"),
    (re.compile(r"^loose\s+dark\s+(?:salvar|shalwar)$", re.IGNORECASE), "bol koyu şalvar"),
    (re.compile(r"^loose\s+(?:salvar|shalwar)$", re.IGNORECASE), "bol şalvar"),
    (re.compile(r"^(?:salvar|shalwar)$", re.IGNORECASE), "şalvar"),
    (re.compile(r"^wide\s+woven\s+crimson\s+sash$", re.IGNORECASE), "geniş dokuma kızıl kuşak"),
    (re.compile(r"^crimson\s+woven\s+sash$", re.IGNORECASE), "kızıl dokuma kuşak"),
    (re.compile(r"^woven\s+woolen\s+waist\s+sash$", re.IGNORECASE), "dokuma yün bel kuşağı"),
    (re.compile(r"^woven\s+waist\s+sash$", re.IGNORECASE), "dokuma bel kuşağı"),
    (re.compile(r"^waist\s+sash$|^sash$", re.IGNORECASE), "bel kuşağı"),
    (re.compile(r"^coarse\s+dark\s+linen\s+entari\s+tunic$", re.IGNORECASE), "kaba koyu keten entari"),
    (re.compile(r"^coarse\s+hand-woven\s+linen\s+entari\s+tunic$", re.IGNORECASE), "kaba el dokuması keten entari"),
    (re.compile(r"^coarse\s+linen\s+entari$", re.IGNORECASE), "kaba keten entari"),
    (re.compile(r"^entari(?:\s+tunic)?$", re.IGNORECASE), "entari"),
    (re.compile(r"^coarse\s+wool\s+ottoman\s+aba$", re.IGNORECASE), "kaba yün Osmanlı abası"),
    (re.compile(r"^torn\s+black\s+wool\s+aba\s+over\s+coarse\s+linen\s+entari$", re.IGNORECASE), "kaba keten entari üzerine yırtık kara yün aba"),
    (re.compile(r"^torn\s+black\s+wool\s+aba$", re.IGNORECASE), "yırtık kara yün aba"),
    (re.compile(r"^torn\s+black\s+aba$", re.IGNORECASE), "yırtık kara aba"),
    (re.compile(r"^aba\s+cloak$", re.IGNORECASE), "aba cübbe"),
    (re.compile(r"^wool\s+aba$|^aba$", re.IGNORECASE), "yün aba"),
    (re.compile(r"^woven\s+ottoman\s+wool\s+yelek$", re.IGNORECASE), "dokuma Osmanlı yün yeleği"),
    (re.compile(r"^woven\s+cloth\s+neck\s+wrap$", re.IGNORECASE), "dokuma bez boyun bağı"),
    (re.compile(r"^wrapped\s+dark\s+cloth\s+kavuk\s+turban\s+over\s+felt\s+cap$", re.IGNORECASE), "keçe külah üzerine sarılı koyu kumaş kavuk"),
    (re.compile(r"^leather\s+belt$", re.IGNORECASE), "deri kemer"),
    (re.compile(r"^weathered\s+bare\s+feet\s+or\s+worn\s+leather\s+yemeni$", re.IGNORECASE), "yıpranmış çıplak ayaklar veya aşınmış deri yemeni"),
    (re.compile(r"^worn\s+leather\s+yemeni$", re.IGNORECASE), "aşınmış deri yemeni"),
    (re.compile(r"^leather\s+yemeni$|^yemeni$", re.IGNORECASE), "deri yemeni"),
    (re.compile(r"^barefoot,\s*weathered\s+bare\s+feet$", re.IGNORECASE), "yalınayak, yıpranmış çıplak ayaklar"),
    (re.compile(r"^barefoot$|^bare\s+feet$", re.IGNORECASE), "yalınayak"),
    (re.compile(r"^simple\s+worn\s+curved-toe\s+leather\s+boots$", re.IGNORECASE), "basit aşınmış kıvrık burunlu deri çizmeler"),
    (re.compile(r"^worn\s+curved-toe\s+leather\s+boots$", re.IGNORECASE), "aşınmış kıvrık burunlu deri çizmeler"),
    (re.compile(r"^curved-toe\s+leather\s+boots$", re.IGNORECASE), "kıvrık burunlu deri çizmeler"),
    (re.compile(r"^sturdy\s+dark\s+leather\s+boots$", re.IGNORECASE), "sağlam koyu deri çizmeler"),
    (re.compile(r"^dark\s+leather\s+boots$", re.IGNORECASE), "koyu deri çizmeler"),
    (re.compile(r"^simple,\s*worn\s+leather\s+boots$|^worn\s+leather\s+boots$", re.IGNORECASE), "aşınmış deri çizmeler"),
    (re.compile(r"^leather\s+boots$", re.IGNORECASE), "deri çizmeler"),
    (re.compile(r"^braided\s+silk\s+cord\s+fastenings\s+on\s+kaftan\s+cuffs?$", re.IGNORECASE), "kaftan manşetlerinde örgülü ipek kordon bağlar"),
    (re.compile(r"^braided\s+silk\s+cord\s+fastenings$", re.IGNORECASE), "örgülü ipek kordon bağlar"),
    (re.compile(r"^braided\s+cord\s+fastenings$", re.IGNORECASE), "örgülü kordon bağlar"),
    (re.compile(r"^woven\s+cord\s+ties$", re.IGNORECASE), "dokuma kordon bağlar"),
    (re.compile(r"^trimmed\s+kaftan\s+collar$", re.IGNORECASE), "şeritli kaftan yakası"),
    (re.compile(r"^captain'?s\s+ring\s+on\s+left\s+hand$", re.IGNORECASE), "sol elde kaptan yüzüğü"),
    (re.compile(r"^weathered\s+sailor\s+hands$", re.IGNORECASE), "yıpranmış denizci elleri"),
    (re.compile(r"^heavy\s+period\s+wool\s+garment$", re.IGNORECASE), "ağır dönem yün giysisi"),
    (re.compile(r"^heavy\s+period\s+wool\s+cloak$", re.IGNORECASE), "ağır dönem yün pelerini"),
    (re.compile(r"^coarse\s+hand-woven\s+linen\s+tunic$", re.IGNORECASE), "kaba dokuma keten gömlek"),
    (re.compile(r"^coarse\s+woven\s+period\s+hose$", re.IGNORECASE), "kaba dokuma dönem çorabı"),
    (re.compile(r"^worn\s+period\s+leather\s+boots$", re.IGNORECASE), "aşınmış dönem deri çizmeleri"),
    (re.compile(r"^young\s+cabin\s+boy$", re.IGNORECASE), "genç miço"),
    (re.compile(r"^cabin\s+boy$", re.IGNORECASE), "miço"),
    (re.compile(r"^young\s+boy$", re.IGNORECASE), "genç çocuk"),
    (re.compile(r"^slender\s+youthful\s+(?:build|frame)$", re.IGNORECASE), "ince genç yapı"),
    (re.compile(r"^adult\s+man$", re.IGNORECASE), "yetişkin adam"),
    (re.compile(r"^adult\s+woman$", re.IGNORECASE), "yetişkin kadın"),
    (re.compile(r"^adult\s+figure$", re.IGNORECASE), "yetişkin figür"),
    (re.compile(r"^man$", re.IGNORECASE), "adam"),
    (re.compile(r"^woman$", re.IGNORECASE), "kadın"),
    (re.compile(r"^average\s+build$", re.IGNORECASE), "orta yapı"),
    (re.compile(r"^slight\s+stoop(?:\s+in\s+posture)?$", re.IGNORECASE), "hafif kamburluk"),
    (re.compile(r"^stooped\s+shoulders$", re.IGNORECASE), "düşük omuzlar"),
    (re.compile(r"^sturdy\s+build$", re.IGNORECASE), "sağlam yapı"),
    (re.compile(r"^upright\s+stance$", re.IGNORECASE), "dik duruş"),
    (re.compile(r"^short\s+dark\s+hair$", re.IGNORECASE), "kısa koyu saç"),
    (re.compile(r"^deep\s+browns$", re.IGNORECASE), "derin kahveler"),
    (re.compile(r"^faded\s+blacks$", re.IGNORECASE), "soluk siyahlar"),
    (re.compile(r"^dark\s+charcoal$", re.IGNORECASE), "koyu kömür"),
    (re.compile(r"^burnt\s+ochre$", re.IGNORECASE), "yanık okra"),
    (re.compile(r"^ochre$", re.IGNORECASE), "okra"),
    (re.compile(r"^weathered,?\s+wind-beaten\s+skin$|^wind-beaten\s+skin$", re.IGNORECASE), "rüzgârda yıpranmış ten"),
)

_TR_OSMANLI_GIYIM_RE = re.compile(r"\b(?:kaftan\w*|aba\w*|entari\w*|[sş]alvar\w*|ku[sş]ak\w*|kavuk\w*|yelek\w*|yemeni\w*)\b", re.IGNORECASE)
_TR_ORTA_YASLI_RE = re.compile(r"\borta\s+ya[sş]l[iı]\b|\borta\s+ya[sş]lar[iı]nda\b", re.IGNORECASE)
_TR_INCE_YAPI_RE = re.compile(r"\b(?:ince\s+yap[iı]l[iı]|ince,?\s*y[iı]pranm[iı][sş]\s+yap[iı]|y[iı]pranm[iı][sş]\s+yap[iı]|ince)\b", re.IGNORECASE)
_KIYAFET_KATMANI_RE = re.compile(
    r"\b(?:wearing|kaftan|caftan|entari|salvar|shalwar|sash|kusak|aba|yelek|kavuk|turban|sarik|"
    r"yemeni|cloak|robe|tunic|cape|mantle|garment|coat|jacket|shirt|trousers|breeches|vest|"
    r"dress|gown|boots?|shoes?|sandals?|slippers?|barefoot|bare\s+feet)\b",
    re.IGNORECASE,
)


def _kiyafet_katmani_dusmus_mu(eski_desc, eski_alanlar, yeni_desc, tur):
    """SK-9 P1: Insan karakterde onceki tarif/kiyafet alaninda mevcut kiyafet katmani varken yeni `description`
    icinde hic giysi/kiyafet kalmadiysa True doner (plan eylemiyle kiyafet katmaninin dusmesini engeller)."""
    if tur and tur != "insan":
        return False
    eski_kiyafet_var = bool(
        _KIYAFET_KATMANI_RE.search(str(eski_desc or ""))
        or _KIYAFET_KATMANI_RE.search(str((eski_alanlar or {}).get("kiyafet") or ""))
    )
    if not eski_kiyafet_var:
        return False
    return not bool(_KIYAFET_KATMANI_RE.search(str(yeni_desc or "")))


def _en_desc_kiyafet_tr(yeni_desc, yeni_alanlar=None):
    """SK-9 P3: EN tarif/kiyafet alanindan birebir eslesen Osmanli Turkce kiyafet ozeti uretir (entari->entari, kaftan->kaftan)."""
    import _tarif_denetim

    alan_k = str((yeni_alanlar or {}).get("kiyafet") or "").strip()
    if alan_k and not _tarif_denetim.dolgu_deger_mi(alan_k):
        cev = _en_alani_tr_cevir("kiyafet", alan_k)
        if cev:
            return cev
    low = str(yeni_desc or "").lower()
    parcalar = []
    if re.search(r"\b(?:kaftan|caftan)\b", low):
        if re.search(r"\bentari\b", low):
            parcalar.append("kaba keten entari üzerine koyu yün Osmanlı kaftanı")
        else:
            parcalar.append("koyu yün Osmanlı kaftanı")
    elif re.search(r"\bentari\b", low):
        parcalar.append("kaba koyu keten entari" if "dark" in low else "kaba keten entari")
    if re.search(r"\baba\b", low):
        if re.search(r"\b(?:torn|tattered|ragged)\b", low) and re.search(r"\b(?:black|dark)\b", low):
            parcalar.append("yırtık kara yün aba")
        else:
            parcalar.append("yün aba")
    if re.search(r"\byelek\b", low):
        parcalar.append("dokuma yün yelek")
    if re.search(r"\b(?:sash|kusak)\b", low):
        parcalar.append("dokuma yün bel kuşağı" if "wool" in low else "dokuma bel kuşağı")
    if re.search(r"\b(?:salvar|shalwar)\b", low):
        parcalar.append("bol koyu şalvar" if "dark" in low else "bol şalvar")
    if re.search(r"\byemeni\b", low):
        parcalar.append("aşınmış deri yemeni" if "worn" in low else "deri yemeni")
    return ", ".join(parcalar)


def _en_alani_tr_cevir(alan_adi, yeni_en, *, eski_en="", eski_tr="", izinli_adlar=()):
    """Guncellenen tek bir Ingilizce gorsel alani belirlenimci olarak dogal Turkceye esler."""
    import _tarif_denetim

    y = str(yeni_en or "").strip()
    if _tarif_denetim.dolgu_deger_mi(y):
        return ""
    eski_tr_temiz = (
        str(eski_tr).strip()
        if eski_tr
        and not _tarif_denetim.dolgu_deger_mi(eski_tr)
        and not _tarif_denetim._DOLGU_IC_RE.search(str(eski_tr))
        and not _tarif_denetim.tr_bozuk_sozcukler(str(eski_tr), izinli_adlar=izinli_adlar)
        else ""
    )
    if alan_adi == "yapi" and eski_tr_temiz and "stoop" in y.lower() and "slender" not in y.lower() and "worn frame" not in y.lower():
        temiz_tr = _TR_INCE_YAPI_RE.sub(" ", eski_tr_temiz)
        temiz_tr = _metin_duzenle(temiz_tr)
        if temiz_tr:
            return temiz_tr

    parcalar = [p.strip() for p in re.split(r"\s*[,;]\s*", y) if p.strip()]
    cevrilen = []
    for p in parcalar:
        if _tarif_denetim.dolgu_deger_mi(p):
            continue
        eslesti = None
        for desen, tr_karsilik in _EN_TR_PARCA_SOZLUK:
            if desen.match(p):
                eslesti = tr_karsilik
                break
        if eslesti is None:
            # Kismi kelime eslemeleri ile fallback (eski Avrupa terimleri asla tasinmaz)
            low_p = p.lower()
            if "cord" in low_p or "braided" in low_p:
                eslesti = "kaftan manşetlerinde örgülü ipek kordon bağlar" if "cuff" in low_p else "örgülü kordon bağlar"
            elif "kaftan" in low_p and "entari" in low_p:
                eslesti = "kaba keten entari üzerine koyu yün Osmanlı kaftanı"
            elif "kaftan" in low_p:
                eslesti = "koyu yün Osmanlı kaftanı"
            elif "entari" in low_p:
                eslesti = "kaba koyu keten entari" if "dark" in low_p else "kaba keten entari"
            elif "salvar" in low_p or "shalwar" in low_p:
                eslesti = "bol koyu şalvar"
            elif "sash" in low_p or "kusak" in low_p:
                eslesti = "dokuma yün bel kuşağı" if "wool" in low_p else "dokuma bel kuşağı"
            elif "aba" in low_p:
                eslesti = "aba cübbe"
            elif ("barefoot" in low_p or "bare feet" in low_p) and "yemeni" in low_p:
                eslesti = "yıpranmış çıplak ayaklar veya aşınmış deri yemeni"
            elif "yemeni" in low_p:
                eslesti = "aşınmış deri yemeni" if "worn" in low_p else "deri yemeni"
            elif "boot" in low_p:
                eslesti = "kıvrık burunlu deri çizmeler" if "curved" in low_p else "deri çizmeler"
            elif "barefoot" in low_p or "bare feet" in low_p:
                eslesti = "yalınayak"
            elif "belt" in low_p:
                eslesti = "deri kemer"
            elif "kavuk" in low_p or "turban" in low_p:
                eslesti = "kumaş kavuk"
            elif "ring" in low_p:
                eslesti = "sol elde kaptan yüzüğü" if "captain" in low_p else "yüzük"
            elif "stoop" in low_p:
                eslesti = "hafif kamburluk"
            elif eski_tr_temiz and not _TR_AVRUPA_KALINTI_RE.search(eski_tr_temiz) and alan_adi not in ("kiyafet", "ayakkabi", "ayirt", "yas", "yapi"):
                eslesti = eski_tr_temiz
            else:
                eslesti = p
        if eslesti and eslesti.lower() not in {x.lower() for x in cevrilen}:
            cevrilen.append(eslesti)
    return _temiz_not_tr(", ".join(cevrilen))


def _alanlar_tr_senkronize(
    eski_alanlar,
    yeni_alanlar,
    eski_alanlar_tr,
    llm_alanlar_tr=None,
    *,
    osmanli_mi=False,
    orta_yasli_kaldir=False,
    izinli_adlar=(),
    kardes_kaynaklar=None,
    kaynak_kar="",
    item_id="",
    eski_tr="",
    donem="",
    tur="insan",
):
    """yeni.alanlar_tr sozlugunu yeni.alanlar ile senkron tutar;
    SK-9 EK-2: EN degeri degismeyen temiz alanlarin eski TR degeri BYTE-ESIT korunur (LLM bozsa bile);
    yalniz EN degisen veya eski TR eksik/dolgu/kirli/bozuk olan alanlar yeniden cevrilir."""
    import _tarif_denetim

    if not eski_alanlar_tr and not llm_alanlar_tr:
        return {}
    anahtarlar = list(dict.fromkeys([
        *(eski_alanlar_tr or {}).keys(),
        *(yeni_alanlar or {}).keys(),
        *(llm_alanlar_tr or {}).keys(),
    ]))
    son = {}
    for k in anahtarlar:
        y_en = str((yeni_alanlar or {}).get(k) or "").strip()
        e_en = str((eski_alanlar or {}).get(k) or "").strip()
        e_tr_raw = (eski_alanlar_tr or {}).get(k)
        e_tr = e_tr_raw if isinstance(e_tr_raw, str) else ""
        l_tr = str((llm_alanlar_tr or {}).get(k) or "").strip()
        if _tarif_denetim.dolgu_deger_mi(y_en):
            son[k] = ""
            continue

        def _tr_gecerli(val):
            s_val = str(val or "").strip()
            if not s_val or _tarif_denetim.dolgu_deger_mi(s_val) or _tarif_denetim._DOLGU_IC_RE.search(s_val):
                return False
            if osmanli_mi and _TR_AVRUPA_KALINTI_RE.search(s_val):
                return False
            if k == "yas" and orta_yasli_kaldir and _TR_ORTA_YASLI_RE.search(s_val):
                return False
            if k in ("kiyafet", "ayakkabi") and _tarif_denetim.en_tr_kiyafet_uyumsuzluklari(
                desc_en="", alanlar={k: y_en}, desc_tr="", alanlar_tr={k: s_val},
            ):
                return False
            if _tarif_denetim.tr_bozuk_sozcukler(s_val, izinli_adlar=izinli_adlar):
                return False
            if kardes_kaynaklar and _tarif_denetim.karakter_sizintilari(
                desc_tr=s_val,
                kardes_kaynaklar=kardes_kaynaklar,
                kaynak_tarif=kaynak_kar,
                item_id=item_id,
                etiket_tr=eski_tr,
                donem=donem,
                tur=tur,
            ):
                return False
            return True

        # SK-9 EK-2 Madde 1: EN degismediyse temiz eski TR degeri BYTE-ESIT korunur (LLM yeniden yazimi ezmez).
        # Kirli/bozuk eski TR ise `_en_alani_tr_cevir` icine ASLA gecilmez!
        eski_tr_gecerli = _tr_gecerli(e_tr)
        if y_en == e_en and eski_tr_gecerli:
            son[k] = e_tr
        elif _tr_gecerli(l_tr):
            son[k] = _temiz_not_tr(l_tr)
        else:
            son[k] = _en_alani_tr_cevir(
                k,
                y_en,
                eski_en=e_en,
                eski_tr=(e_tr if eski_tr_gecerli else ""),
                izinli_adlar=izinli_adlar,
            )
    return son


def _tr_serbest_turet(
    yeni_desc,
    yeni_alanlar,
    yeni_alanlar_tr,
    *,
    yas_koru_orta=False,
    izinli_adlar=(),
):
    """SK-9 EK-2: Serbest `tr` metnini EN kimlik ozelliklerinden ve senkron `alanlar_tr` alanlarindan
    kalici fiziksel gorunum olarak turetilmis bicimde kurar (plan eylemi, uydurma yas, bozuk sozcuk yok)."""
    import _tarif_denetim

    parcalar = []
    gorulen = set()

    def _ekle(parca):
        p = _temiz_not_tr(str(parca or "").strip(" .,:;"))
        if not p or _tarif_denetim.dolgu_deger_mi(p):
            return
        if _tarif_denetim.tr_bozuk_sozcukler(p, izinli_adlar=izinli_adlar):
            return
        low = p.lower()
        if low in gorulen or any(low in g for g in gorulen):
            return
        gorulen.add(low)
        parcalar.append(p)

    al_tr = yeni_alanlar_tr if isinstance(yeni_alanlar_tr, dict) else {}
    al_en = yeni_alanlar if isinstance(yeni_alanlar, dict) else {}

    yas_val = str(al_tr.get("yas") or "").strip()
    if yas_koru_orta:
        if not yas_val or not _TR_ORTA_YASLI_RE.search(yas_val):
            yas_val = "orta yaşlı kadın" if re.search(r"\bwoman|female\b", str(yeni_desc or ""), re.IGNORECASE) else "orta yaşlı adam"
    elif not yas_val and al_en.get("yas"):
        yas_val = _en_alani_tr_cevir("yas", al_en["yas"])
    elif not yas_val:
        d_low = str(yeni_desc or "").lower()
        if re.search(r"\byoung\s+cabin\s+boy\b", d_low):
            yas_val = "genç miço"
        elif re.search(r"\badult\s+woman\b", d_low):
            yas_val = "yetişkin kadın"
        elif re.search(r"\badult\s+man\b", d_low):
            yas_val = "yetişkin erkek"
        elif re.search(r"\bman\b", d_low):
            yas_val = "adam"
    _ekle(yas_val)

    for k in ("yapi", "kiyafet", "ayakkabi", "ayirt"):
        v_tr = str(al_tr.get(k) or "").strip()
        if v_tr and not _tarif_denetim.tr_bozuk_sozcukler(v_tr, izinli_adlar=izinli_adlar):
            _ekle(v_tr)
        elif k == "kiyafet":
            _ekle(_en_desc_kiyafet_tr(yeni_desc, al_en))
        elif k == "ayakkabi" and al_en.get("ayakkabi"):
            _ekle(_en_alani_tr_cevir("ayakkabi", al_en["ayakkabi"]))
        elif k == "yapi" and al_en.get("yapi"):
            _ekle(_en_alani_tr_cevir("yapi", al_en["yapi"]))
        elif k == "ayirt" and al_en.get("ayirt"):
            _ekle(_en_alani_tr_cevir("ayirt", al_en["ayirt"]))

    sonuc = ", ".join(parcalar)
    if _tarif_denetim.en_tr_yalinayak_eksik_mi(yeni_desc, al_en, sonuc, al_tr):
        sonuc = f"{sonuc}, yalınayak" if sonuc else "yalınayak"
    sonuc = _metin_duzenle(sonuc)
    if sonuc:
        sonuc = sonuc[0].upper() + sonuc[1:]
        if not sonuc.endswith("."):
            sonuc = f"{sonuc}."
    return sonuc


def _tr_metin_senkronize(
    eski_tr,
    yeni_tr,
    *,
    kaynak_kar,
    orta_yasli_silindi,
    ince_silindi,
    sahte_yas_silindi,
    kostum_degisti,
    yeni_alanlar_tr,
    osmanli_mi,
    yeni_desc="",
    yeni_alanlar=None,
    izinli_adlar=(),
):
    """Karakter `yeni.tr` metnini guncellenen gorsel icerikle hizalar; gecerli yas/baglami korur,
    kaynaksiz yas celiskisini ve TR plan eylemini kaldirir, EN bare feet -> yalinayak ve kiyafet paritesini saglar."""
    import _tarif_denetim

    s = _temiz_not_tr(yeni_tr or eski_tr)
    if not s:
        return s
    nokta_var = s.endswith(".")

    if _tarif_denetim._DOLGU_IC_RE.search(s):
        s = _metin_duzenle(_tarif_denetim._DOLGU_IC_RE.sub(" ", s))

    kaynakta_orta_yas = bool(_tarif_denetim._MIDDLE_AGED_KAYNAK_RE.search(str(kaynak_kar or "")))
    notr_en_yas = bool(
        re.search(
            r"\b(?:adult\s+(?:man|woman|figure)|young\s+(?:boy|girl|cabin\s+boy|man|woman))\b",
            f"{(yeni_alanlar or {}).get('yas') or ''} {yeni_desc or ''}",
            re.IGNORECASE,
        )
    )
    alan_tr_yetiskin = bool(
        _tarif_denetim._TR_YAS_YETISKIN_RE.search(str((yeni_alanlar_tr or {}).get("yas") or ""))
        and not _TR_ORTA_YASLI_RE.search(str((yeni_alanlar_tr or {}).get("yas") or ""))
    )
    orta_yasli_kaldir = (not kaynakta_orta_yas) and (
        orta_yasli_silindi
        or sahte_yas_silindi
        or notr_en_yas
        or alan_tr_yetiskin
        or (not _TR_ORTA_YASLI_RE.search(str(eski_tr or "")) and bool(_TR_ORTA_YASLI_RE.search(str(yeni_tr or ""))))
    )
    yas_koru = (
        not orta_yasli_kaldir
        and (
            kaynakta_orta_yas
            or (not sahte_yas_silindi and bool(_TR_ORTA_YASLI_RE.search(str(eski_tr or ""))))
        )
    )

    # SK-9 EK-2 Madde 2: TR plan eylemi veya bozuk TR sozcuk varsa serbest `tr` kalici alanlardan temiz turetilir!
    if _tarif_denetim.tr_plan_eylemleri(s) or _tarif_denetim.tr_bozuk_sozcukler(s, izinli_adlar=izinli_adlar):
        turetilmis = _tr_serbest_turet(
            yeni_desc,
            yeni_alanlar,
            yeni_alanlar_tr,
            yas_koru_orta=yas_koru,
            izinli_adlar=izinli_adlar,
        )
        if turetilmis:
            return turetilmis

    if orta_yasli_kaldir and _TR_ORTA_YASLI_RE.search(s):
        s = _metin_duzenle(_TR_ORTA_YASLI_RE.sub(" ", s))
    if ince_silindi and _TR_INCE_YAPI_RE.search(s):
        s = _metin_duzenle(_TR_INCE_YAPI_RE.sub(" ", s))
    if sahte_yas_silindi:
        s = _metin_duzenle(re.sub(r"\bkaptan[iı]n\s+ya[sş][iı]\b", " ", s, flags=re.IGNORECASE))

    en_kiyafet_birlesik = " ".join(
        p for p in (
            str(yeni_desc or ""),
            str((yeni_alanlar or {}).get("kiyafet") or ""),
            str((yeni_alanlar or {}).get("ayakkabi") or ""),
        )
        if p
    )
    en_giyim_tr = _en_desc_kiyafet_tr(yeni_desc, yeni_alanlar)

    if kostum_degisti and osmanli_mi:
        ust_tr = "koyu yün Osmanlı kaftanı"
        if en_kiyafet_birlesik and not re.search(r"\b(?:kaftan|caftan)\b", en_kiyafet_birlesik, re.IGNORECASE):
            if re.search(r"\bentari\b", en_kiyafet_birlesik, re.IGNORECASE):
                ust_tr = "kaba koyu keten entari" if "dark" in en_kiyafet_birlesik.lower() else "kaba keten entari"
            elif re.search(r"\baba\b", en_kiyafet_birlesik, re.IGNORECASE):
                ust_tr = "yün aba"
        s = _metin_duzenle(re.sub(r"\ba[gğ][iı]r\s+koyu\s+y[uü]n\s+ceket\w*\b", ust_tr, s, flags=re.IGNORECASE))
        s = _metin_duzenle(re.sub(r"\bv[uü]cuda\s+oturan\s+pantolon\w*\b", "bol koyu şalvar", s, flags=re.IGNORECASE))
        s = _metin_duzenle(re.sub(r"\b(?:[oö]zenli\s+)?pirin[cç]\s+d[uü][gğ]me\w*\b", "örgülü kordon bağlar", s, flags=re.IGNORECASE))
        if not _TR_OSMANLI_GIYIM_RE.search(s) and ("," in s or len(s.split()) >= 5):
            giyim_tr = str((yeni_alanlar_tr or {}).get("kiyafet") or "").strip()
            if giyim_tr and _tarif_denetim.en_tr_kiyafet_uyumsuzluklari(
                desc_en=yeni_desc, alanlar=yeni_alanlar, desc_tr=giyim_tr,
            ):
                giyim_tr = ""
            if not giyim_tr:
                giyim_tr = en_giyim_tr or "koyu yün Osmanlı kaftanı ve bol şalvar"
            if re.search(r"\bd[oö]neme\s+uygun\s+k[iı]yafet\w*\b", s, re.IGNORECASE):
                s = re.sub(r"\bd[oö]neme\s+uygun\s+k[iı]yafet\w*\b", f"{giyim_tr} ile", s, flags=re.IGNORECASE)
            else:
                s = f"{s.rstrip(' .')}, {giyim_tr}"

    # SK-9 P3: TR serbest metinde EN ile celisen kiyafet adini hizala (EN entari -> TR entari, asla kaftan degil!)
    if en_kiyafet_birlesik and _tarif_denetim.en_tr_kiyafet_uyumsuzluklari(
        desc_en=yeni_desc, alanlar=yeni_alanlar, desc_tr=s,
    ):
        en_low = en_kiyafet_birlesik.lower()
        if not re.search(r"\b(?:kaftan|caftan)\b", en_low) and re.search(r"\bkaftan\w*\b", s, re.IGNORECASE):
            if re.search(r"\bentari\b", en_low):
                hedef_ust = "kaba koyu keten entari" if "dark" in en_low else "kaba keten entari"
                s = _metin_duzenle(
                    re.sub(r"\b(?:koyu\s+y[uü]n\s+)?(?:osmanl[iı]\s+)?kaftan\w*\b", hedef_ust, s, flags=re.IGNORECASE)
                )
            elif re.search(r"\baba\b", en_low):
                s = _metin_duzenle(
                    re.sub(r"\b(?:koyu\s+y[uü]n\s+)?(?:osmanl[iı]\s+)?kaftan\w*\b", "yün aba", s, flags=re.IGNORECASE)
                )
        if re.search(r"\byemeni\b", en_low) and not re.search(r"\bboots?\b", en_low):
            s = _metin_duzenle(re.sub(r"\b(?:deri\s+)?(?:bot\w*|[cç]izme\w*)\b", "deri yemeni", s, flags=re.IGNORECASE))

    # Gecerli yas bilgisini (Orta yasli vb.) koru: uydurma/sahte yas silinmediyse kaynakta veya gecerli eski TR'de varsa dusurme
    if yas_koru and not _TR_ORTA_YASLI_RE.search(s):
        if re.match(r"^(?:yetişkin\s+)?adam\b", s, re.IGNORECASE):
            s = re.sub(r"^(?:yetişkin\s+)?adam\b", "Orta yaşlı adam", s, count=1, flags=re.IGNORECASE)
        elif re.match(r"^(?:yetişkin\s+)?kad[iı]n\b", s, re.IGNORECASE):
            s = re.sub(r"^(?:yetişkin\s+)?kad[iı]n\b", "Orta yaşlı kadın", s, count=1, flags=re.IGNORECASE)
        elif re.match(r"^yetişkin\s+", s, re.IGNORECASE):
            s = re.sub(r"^yetişkin\s+", "Orta yaşlı ", s, count=1, flags=re.IGNORECASE)
        else:
            kalan = s[0].lower() + s[1:] if len(s) > 1 and not s[:2].isupper() else s
            s = f"Orta yaşlı, {kalan}"

    # SK-9 EK-2 Madde 2: Kalan yas celiskisi varsa temizle / turetilmis metne gec
    if _tarif_denetim.en_tr_yas_uyumsuzluklari(yeni_desc, yeni_alanlar, s, yeni_alanlar_tr, kaynak_tarif=kaynak_kar):
        turetilmis_yas = _tr_serbest_turet(
            yeni_desc,
            yeni_alanlar,
            yeni_alanlar_tr,
            yas_koru_orta=yas_koru,
            izinli_adlar=izinli_adlar,
        )
        if turetilmis_yas:
            s = turetilmis_yas

    # SK-9 EK-2 Madde 2: EN 'bare feet' / 'barefoot' varsa aciklayici serbest TR mutlaka 'yalınayak' tasir!
    if _tarif_denetim.en_tr_yalinayak_eksik_mi(yeni_desc, yeni_alanlar, s, yeni_alanlar_tr):
        s = f"{s.rstrip(' .')}, yalınayak"

    s = _metin_duzenle(s)
    if s:
        s = s[0].upper() + s[1:]
        if nokta_var and not s.endswith("."):
            s = f"{s}."
    return s


def _gercekten_temizlenen(adaylar, eski_metin, yeni_metin):
    """Rapor-sonuc tutarliligi: yalniz eski metinde olup yeni metinden gercekten cikarilan ifadeleri dondurur."""
    eski_low = str(eski_metin or "").lower()
    yeni_low = str(yeni_metin or "").lower()
    temiz = []
    gorulen = set()

    def _var(parca, metin_low):
        return bool(re.search(rf"(?<!\w){re.escape(parca.lower())}(?!\w)", metin_low))

    for tok in adaylar or ():
        s = str(tok or "").strip()
        if not s:
            continue
        parcalar = [p.strip() for p in re.split(r"\s*[,;]\s*", s) if p.strip()]
        if not parcalar:
            continue
        if all(_var(p, eski_low) and not _var(p, yeni_low) for p in parcalar):
            if s.lower() not in gorulen:
                gorulen.add(s.lower())
                temiz.append(s)
        else:
            for p in parcalar:
                pl = p.lower()
                if pl not in gorulen and _var(p, eski_low) and not _var(p, yeni_low):
                    gorulen.add(pl)
                    temiz.append(p)
    return temiz


def kimlik_imzasi(grup, kimlik, kayit):
    """Tek bir continuity kimlik kaydinin deterministik 64 karakterlik sha256 imzasi (if_match / onceki_imza)."""
    norm = kayit if isinstance(kayit, dict) else {"description": str(kayit or "")}
    ham = json.dumps(
        {"grup": str(grup), "kimlik": str(kimlik), "kayit": norm},
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(ham.encode("utf-8")).hexdigest()


def _temiz_not_tr(metin):
    s = str(metin or "").replace("\u2014", "-").strip()
    return re.sub(r"\s+", " ", s)


def _metin_duzenle(metin):
    s = re.sub(r"\bwearing\s*,\s*", "wearing ", str(metin or ""), flags=re.IGNORECASE)
    s = re.sub(r"\s*,\s*,+", ", ", s)
    s = re.sub(r"\s+", " ", s).strip(" ,;.-")
    return s


def _tekil_lean_temizle(metin, kaynak_tarif, td):
    """Kaynakta zayiflik ipucu yoksa tekil 'lean'/'slender'/'skinny' uydurmasini da ayiklar."""
    ham = str(metin or "").strip()
    if not ham or td._SLIM_IPUCU_RE.search(str(kaynak_tarif or "")):
        return ham, []
    ayik = []

    def _cikar(m):
        tok = m.group(0).strip()
        if tok.lower() not in {x.lower() for x in ayik}:
            ayik.append(tok)
        return " "

    if not _TEKIL_LEAN_RE.search(ham):
        return ham, []
    son = _TEKIL_LEAN_RE.sub(_cikar, ham)
    son = _metin_duzenle(son)
    while True:
        yeni = td._OKSUZ_KENAR_RE.sub("", son).strip(" ,;.-")
        if yeni == son:
            break
        son = yeni
    return son, ayik


def _donem_metin_degistir(metin, kurallar, *, yalinayak=False):
    s = str(metin or "").strip()
    if not s:
        return s, False
    degisti = False
    for desen, hedef, koru_anahtar in kurallar:
        if not desen.search(s):
            continue
        etkin_hedef = hedef
        if yalinayak and "boots" in hedef.lower():
            etkin_hedef = "barefoot, weathered bare feet"
        if koru_anahtar and koru_anahtar.lower() in s.lower():
            etkin_hedef = ""
        yeni = desen.sub(etkin_hedef, s)
        if yeni != s:
            s = _metin_duzenle(yeni)
            degisti = True
    if degisti and s:
        s = s[0].upper() + s[1:]
    return s, degisti


def _donem_kostum_deterministik_duzelt(desc_en, alanlar, *, donem, kaynak_tarif, td):
    """LLM cevrimdisi veya basarisiz oldugunda tarihsel doneme uygun belirlenimci kostum duzeltmesi."""
    osmanli_mi = bool(td._OSMANLI_DONEM_RE.search(str(donem or "")))
    kurallar = _OSMANLI_KOSTUM_DEGISIM if osmanli_mi else _GENEL_TARIHSEL_DEGISIM
    yalinayak = bool(re.search(r"\b(?:yal[iı]nayak\w*|[cç][iı]plak\s+ayak\w*|barefoot|bare\s+feet)\b", str(kaynak_tarif or ""), re.IGNORECASE))

    yeni_desc, desc_degisti = _donem_metin_degistir(desc_en, kurallar, yalinayak=yalinayak)
    yeni_alanlar = dict(alanlar) if isinstance(alanlar, dict) else {}
    alan_degisti = False
    for k, v in list(yeni_alanlar.items()):
        if not isinstance(v, str) or not v.strip():
            continue
        nv, deg = _donem_metin_degistir(v, kurallar, yalinayak=yalinayak)
        if deg:
            yeni_alanlar[k] = nv.lower()[:1] + nv[1:] if nv else nv
            alan_degisti = True
    return yeni_desc, yeni_alanlar, (desc_degisti or alan_degisti), osmanli_mi


def _duzelt_llm_sema(alan_anahtarlari, *, alanlar_tr_dahil=False):
    alan_props = {k: {"type": "string"} for k in alan_anahtarlari}
    req = ["description", "tr", "alanlar"]
    props = {
        "description": {"type": "string"},
        "tr": {"type": "string"},
        "alanlar": {
            "type": "object",
            "additionalProperties": False,
            "required": list(alan_anahtarlari),
            "properties": alan_props,
        },
    }
    if alanlar_tr_dahil:
        req.append("alanlar_tr")
        props["alanlar_tr"] = {
            "type": "object",
            "additionalProperties": False,
            "required": list(alan_anahtarlari),
            "properties": alan_props,
        }
    return {
        "type": "object",
        "additionalProperties": False,
        "required": req,
        "properties": props,
    }


def _donem_tarif_llm_yeniden_yaz(
    kimlik,
    eski_desc,
    eski_tr,
    eski_alanlar,
    *,
    tur,
    donem,
    kaynak_kar,
    sorunlar,
    mekan_kartlari,
    kardes_kartlar=None,
    kardes_kaynaklar=None,
    eski_alanlar_tr=None,
    yasakli_terimler=(),
    gonder,
    td,
):
    """Yerel + BYOK ortak `gonder` yoluyla donem kostumu yeniden yazimi ve `_tarif_denetim` oz-denetimi.
    Donus: (sonuc_dict | None, llm_cagrildi, hata_neden_tr)."""
    import _kart_profil
    cagir = gonder or _yorumcu.hikaye_sohbet
    try:
        byok_mi = _yorumcu.hikaye_uc() is not None
    except _prompt_saglayici.SaglayiciHatasi:
        byok_mi = True
    kiyafet_kural = td.donem_kiyafet_yonergesi(donem)
    alan_anahtarlari = list(eski_alanlar.keys()) if eski_alanlar else ["yas", "yapi", "kiyafet", "ayakkabi", "ayirt"]
    alanlar_tr_iste = bool(eski_alanlar_tr)
    sema = _duzelt_llm_sema(alan_anahtarlari, alanlar_tr_dahil=alanlar_tr_iste)

    kardes_ozet = []
    for sid, sk in list((kardes_kartlar or {}).items())[:6]:
        if sid != kimlik:
            kardes_ozet.append(f"{sid}: {_ortak.sureklilik_tarifi(sk)[:90]}")

    sorun_metni = "; ".join(s.get("mesaj_en") or s.get("kural") or "" for s in sorunlar)
    kullanici_satirlari = [
        f"CHARACTER ID: {kimlik} | Turkish label: {eski_tr or '-'} | kind: {tur}",
        f"FILM ERA: {donem}",
        f"PERIOD COSTUME LAYER (MANDATORY): {kiyafet_kural}" if kiyafet_kural else "",
        f"CURRENT ENGLISH DESCRIPTION: {eski_desc}",
        f"CURRENT FIELDS: {json.dumps(eski_alanlar, ensure_ascii=False)}" if eski_alanlar else "",
        f"CURRENT TURKISH FIELDS (preserve verbatim for every field whose English value did NOT change): {json.dumps(eski_alanlar_tr, ensure_ascii=False)}"
        if eski_alanlar_tr
        else "",
        f"SOURCE EVIDENCE (THIS CHARACTER ONLY; preserve every concrete detail): {kaynak_kar}" if kaynak_kar else "",
        ("SIBLING CHARACTERS (NEVER copy clothing, footwear or distinguishing traits from these):\n- " + "\n- ".join(kardes_ozet))
        if kardes_ozet
        else "",
        f"ISSUES TO FIX: {sorun_metni}",
        (
            "Rewrite the description, fields and `alanlar_tr` to fix all issues while keeping ONLY this character's "
            "source traits faithful. Copy `alanlar_tr` verbatim for every field whose English value did NOT change; "
            "write clean natural Turkish `tr` describing ONLY permanent appearance (no scene actions, match English age band, "
            "include 'yalınayak' if English has bare feet/barefoot). Return only JSON."
            if alanlar_tr_iste
            else "Rewrite the description and fields to fix all issues while keeping ONLY this character's source traits faithful. "
            "Write clean natural Turkish `tr` describing ONLY permanent appearance (no scene actions, match English age band, "
            "include 'yalınayak' if English has bare feet/barefoot). Return only JSON."
        ),
    ]
    mesajlar = [
        {"role": "system", "content": _DUZELT_LLM_SISTEM},
        {"role": "user", "content": "\n\n".join(s for s in kullanici_satirlari if s)},
    ]
    yerel_mlx_yuklendi = False
    kritik_kurallar = td._DONEM_UYARI_KURALLARI | {
        "turkce_sizinti",
        "hayvan_hijyeni",
        "mekan_eylem_hava",
        "poz_sizintisi",
        "plan_kompozisyon",
        "dolgu_alan",
        "tr_kiyafet_uyumsuzlugu",
        "tr_bozuk_sozcuk",
        "tr_yas_uyumsuzlugu",
        "tr_yalinayak_eksik",
        "tr_plan_eylemi",
    }
    for _deneme in range(2):
        govde = {
            "model": _yorumcu.hikaye_modeli(),
            "temperature": 0,
            "max_tokens": 900,
            "messages": mesajlar,
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "sureklilik_tarif_duzelt", "strict": True, "schema": sema},
            },
        }
        try:
            yanit = cagir(govde)
            if not byok_mi:
                yerel_mlx_yuklendi = True
            ham_icerik = yanit["choices"][0]["message"]["content"]
            ham = json.loads(ham_icerik)
        except (_prompt_saglayici.SaglayiciHatasi, _mlx_istemci.MlxHatasi, _yorumcu.YorumHatasi, urllib.error.URLError, OSError):
            return None, yerel_mlx_yuklendi, "Dil modeli çevrimdışı"
        except (KeyError, IndexError, TypeError, ValueError, RuntimeError):
            return None, yerel_mlx_yuklendi, "Dil modeli yanıtı okunamadı"

        if not isinstance(ham, dict):
            return None, yerel_mlx_yuklendi, "Dil modeli yanıtı geçersiz"

        aday_desc = str(ham.get("description") or "").strip()
        aday_tr = str(ham.get("tr") or "").strip() or eski_tr
        aday_alanlar_ham = ham.get("alanlar") if isinstance(ham.get("alanlar"), dict) else {}
        aday_alanlar = (
            {str(k): str(v).strip() for k, v in aday_alanlar_ham.items()}
            if (eski_alanlar or aday_alanlar_ham)
            else {}
        )
        aday_alanlar_tr_ham = ham.get("alanlar_tr") if isinstance(ham.get("alanlar_tr"), dict) else {}
        aday_alanlar_tr = {str(k): str(v).strip() for k, v in aday_alanlar_tr_ham.items()} if aday_alanlar_tr_ham else {}

        # SK-9 EK-2 Madde 1: EN degeri degismeyen alanlarda temiz eski `alanlar_tr` degerini byte-esit koru
        # (boylece degismeyen alan LLM tarafindan bozulsa bile eski temiz TR geri konur; degisen alandaki bozuk TR ise denetime takilir!).
        if eski_alanlar_tr and aday_alanlar:
            izinli_llm = (kimlik.replace("_", " "), eski_tr)
            for k_koru, e_tr_ham in eski_alanlar_tr.items():
                if not isinstance(e_tr_ham, str) or not e_tr_ham.strip():
                    continue
                e_en_k = str((eski_alanlar or {}).get(k_koru) or "").strip()
                a_en_k = str(aday_alanlar.get(k_koru) or "").strip()
                if e_en_k and a_en_k == e_en_k:
                    if (
                        not td.dolgu_deger_mi(e_tr_ham)
                        and not td._DOLGU_IC_RE.search(e_tr_ham)
                        and not td.tr_bozuk_sozcukler(e_tr_ham, izinli_adlar=izinli_llm)
                        and not (bool(td._OSMANLI_DONEM_RE.search(str(donem or ""))) and _TR_AVRUPA_KALINTI_RE.search(e_tr_ham))
                        and not (
                            k_koru in ("kiyafet", "ayakkabi")
                            and td.en_tr_kiyafet_uyumsuzluklari(
                                desc_en="", alanlar={k_koru: a_en_k}, desc_tr="", alanlar_tr={k_koru: e_tr_ham},
                            )
                        )
                        and not (
                            k_koru == "yas"
                            and not td._MIDDLE_AGED_KAYNAK_RE.search(str(kaynak_kar or ""))
                            and _TR_ORTA_YASLI_RE.search(e_tr_ham)
                            and td._EN_YAS_NOTR_YETISKIN_RE.search(a_en_k)
                        )
                        and not (
                            kardes_kaynaklar
                            and td.karakter_sizintilari(
                                desc_tr=e_tr_ham,
                                kardes_kaynaklar=kardes_kaynaklar,
                                kaynak_tarif=kaynak_kar,
                                item_id=kimlik,
                                etiket_tr=eski_tr,
                                donem=donem,
                                tur=tur,
                            )
                        )
                    ):
                        aday_alanlar_tr[k_koru] = e_tr_ham

        if not aday_desc or _kart_profil.TURKCE_HARF.search(aday_desc):
            geri = "Write a non-empty ENGLISH-ONLY description with zero Turkish characters."
            mesajlar = [*mesajlar, {"role": "assistant", "content": ham_icerik}, {"role": "user", "content": geri}]
            continue

        # 1) Ham LLM yanitini 3 kanalda (EN + tr + alanlar_tr) plan/eylem, dolgu, sizinti, donem ve kiyafet kaybi acisindan ONCE oz-denetimden gecir!
        ham_denetim = td.denetle(
            {
                "desc_en": aday_desc,
                "alanlar": aday_alanlar or {},
                "alanlar_tr": aday_alanlar_tr or {},
                "tur": tur,
                "tr": aday_tr,
            },
            tur=tur,
            alanlar=(aday_alanlar or None),
            alanlar_tr=(aday_alanlar_tr or None),
            donem=donem,
            yasakli_terimler=yasakli_terimler,
            mekan_kartlari=mekan_kartlari,
            kardes_kartlar=kardes_kartlar,
            kardes_kaynaklar=kardes_kaynaklar,
            kaynak_tarif=kaynak_kar,
            item_id=kimlik,
            etiket_tr=eski_tr,
            desc_tr=aday_tr,
        )
        ham_sorun = [s for s in (ham_denetim.get("sorunlar") or []) if s.get("kural") in kritik_kurallar]
        if _kiyafet_katmani_dusmus_mu(eski_desc, eski_alanlar, aday_desc, tur):
            ham_sorun.append({
                "kural": "kiyafet_kaybi",
                "mesaj_en": (
                    "Candidate description dropped the character's permanent clothing layer (or replaced it with shot action/framing). "
                    "Keep the character's permanent physical appearance and period garments in `description`."
                ),
                "mesaj_tr": "Mevcut geçerli kıyafet katmanı tariften düştü",
            })
        if ham_sorun:
            geri_en = "Self-check failed. Fix every issue below and return JSON again:\n" + "\n".join(
                f"- {s.get('mesaj_en', s.get('kural', ''))}" for s in ham_sorun
            )
            mesajlar = [*mesajlar, {"role": "assistant", "content": ham_icerik}, {"role": "user", "content": geri_en}]
            continue

        # 2) Oz-denetimden gecen aday uzerinde hafif deterministik hijyen + dolgu temizligi + son 3-kanal dogrulama
        kaynak_etkin = kaynak_kar or kimlik.replace("_", " ")
        aday_desc, _ = td.tarif_temizle(aday_desc, mekan_kartlari=mekan_kartlari, kaynak_tarif=kaynak_etkin)
        aday_desc, _ = _tekil_lean_temizle(aday_desc, kaynak_etkin, td)
        if aday_alanlar:
            aday_alanlar, _ = td.alanlari_temizle(
                aday_alanlar, mekan_kartlari=mekan_kartlari, kaynak_tarif=kaynak_etkin, tasinan_none_koru=False
            )
            for ak in list(aday_alanlar):
                temiz_a, _ = _tekil_lean_temizle(aday_alanlar[ak], kaynak_etkin, td)
                aday_alanlar[ak] = temiz_a
        if aday_alanlar_tr:
            aday_alanlar_tr = {
                ak: ("" if td.dolgu_deger_mi(av) else av)
                for ak, av in aday_alanlar_tr.items()
            }

        denetim = td.denetle(
            {
                "desc_en": aday_desc,
                "alanlar": aday_alanlar or {},
                "alanlar_tr": aday_alanlar_tr or {},
                "tur": tur,
                "tr": aday_tr,
            },
            tur=tur,
            alanlar=(aday_alanlar or None),
            alanlar_tr=(aday_alanlar_tr or None),
            donem=donem,
            yasakli_terimler=yasakli_terimler,
            mekan_kartlari=mekan_kartlari,
            kardes_kartlar=kardes_kartlar,
            kardes_kaynaklar=kardes_kaynaklar,
            kaynak_tarif=kaynak_kar,
            item_id=kimlik,
            etiket_tr=eski_tr,
            desc_tr=aday_tr,
        )
        kalan_sorun = [s for s in (denetim.get("sorunlar") or []) if s.get("kural") in kritik_kurallar]
        if _kiyafet_katmani_dusmus_mu(eski_desc, eski_alanlar, aday_desc, tur):
            kalan_sorun.append({
                "kural": "kiyafet_kaybi",
                "mesaj_en": "Candidate description dropped the character's permanent clothing layer.",
                "mesaj_tr": "Mevcut geçerli kıyafet katmanı tariften düştü",
            })
        if not kalan_sorun:
            return {
                "description": aday_desc,
                "tr": aday_tr,
                "alanlar": aday_alanlar if eski_alanlar else ({k: v for k, v in aday_alanlar.items() if v} if aday_alanlar else {}),
                "alanlar_tr": aday_alanlar_tr,
            }, yerel_mlx_yuklendi, ""
        geri_en = "Self-check failed. Fix every issue below and return JSON again:\n" + "\n".join(
            f"- {s.get('mesaj_en', s.get('kural', ''))}" for s in kalan_sorun
        )
        mesajlar = [*mesajlar, {"role": "assistant", "content": ham_icerik}, {"role": "user", "content": geri_en}]
    return None, yerel_mlx_yuklendi, "Dil modeli yanıtı öz-denetimden geçemedi"


def _planda_kare_var(film, shot):
    if str(shot.get("keyframe") or "").strip() or str(shot.get("end_keyframe") or "").strip():
        return True
    sid = str(shot.get("id") or "").strip()
    if not sid:
        return False
    kf_dir = Path(film) / "03_previz" / "keyframes"
    return kf_dir.is_dir() and any(kf_dir.glob(f"{sid}__*.png"))


def _kayitli_kare_imzasi(film, shot):
    imza = str(shot.get("keyframe_girdi_imzasi") or "").strip()
    if imza:
        return imza
    kf = str(shot.get("keyframe") or "").strip()
    if not kf:
        sid = str(shot.get("id") or "").strip()
        kf_dir = Path(film) / "03_previz" / "keyframes"
        if sid and kf_dir.is_dir():
            adaylar = sorted(kf_dir.glob(f"{sid}__*.png"), key=lambda p: p.stat().st_mtime, reverse=True)
            if adaylar:
                kf = str(adaylar[0].relative_to(Path(film)))
    if not kf:
        return ""
    yan_yol = Path(film) / f"{kf}.json"
    if not yan_yol.is_file():
        return ""
    try:
        yan = json.loads(yan_yol.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return ""
    return str(yan.get("girdi_imzasi") or "").strip() if isinstance(yan, dict) else ""


def _etkilenen_kareler(film, shots, cont_eski, cont_yeni):
    """_plan_bagla.keyframe_girdi_imzasi uzerinden etkilenen keyframe'li plan ID'leri.
    Imzasiz eski kareler de bagli kimlik degistiginde acikca bayat sayilir; ilgisiz planlar etkilenmez."""
    import _plan_bagla
    etkilenen = []
    for s in shots or []:
        if not isinstance(s, dict):
            continue
        sid = str(s.get("id") or "").strip()
        if not sid or not _planda_kare_var(film, s):
            continue
        imza_eski = _plan_bagla.keyframe_girdi_imzasi(s, cont_eski)
        imza_yeni = _plan_bagla.keyframe_girdi_imzasi(s, cont_yeni)
        if imza_eski == imza_yeni:
            continue
        kayitli_imza = _kayitli_kare_imzasi(film, s)
        if kayitli_imza and kayitli_imza == imza_yeni:
            continue
        etkilenen.append(sid)
    return etkilenen


def _kimlik_kilitli_mi(film, kayit):
    if isinstance(kayit, dict) and kayit.get("kilitli") is True:
        return True
    ref = str(_ortak.sureklilik_ref(kayit) or "").strip()
    if not ref:
        return False
    return True


def _bayatlik_uyari_metni(*, degisti, onizleme, kilitli, kare_sayisi):
    if not degisti:
        return ""
    if onizleme:
        if kilitli and kare_sayisi > 0:
            return f"Uygularsan kilit ve {kare_sayisi} kare bayat olur."
        if kilitli:
            return "Uygularsan kilit bayat olur."
        if kare_sayisi > 0:
            return f"Uygularsan {kare_sayisi} kare bayat olur."
        return ""
    if kilitli and kare_sayisi > 0:
        return f"Kilit ve {kare_sayisi} kare bayat işaretlendi."
    if kilitli:
        return "Kilit bayat işaretlendi."
    if kare_sayisi > 0:
        return f"{kare_sayisi} kare bayat işaretlendi."
    return ""


def _kimlik_bul(cont, kimlik, grup=None):
    kimlik_s = str(kimlik or "").strip()
    if not _DUZELT_KIMLIK_RE.match(kimlik_s):
        raise OneriHatasi(422, "Kimlik yalnız küçük harf, rakam ve alt çizgi içermeli.")
    if grup is not None:
        if grup not in GRUPLAR:
            raise OneriHatasi(422, f"Bilinmeyen süreklilik grubu: {grup}")
        g_map = cont.get(grup) if isinstance(cont.get(grup), dict) else {}
        if kimlik_s not in g_map:
            raise OneriHatasi(404, f"Kimlik bulunamadı: {grup}/{kimlik_s}")
        return grup, kimlik_s, g_map[kimlik_s]
    bulunan = [g for g in GRUPLAR if isinstance(cont.get(g), dict) and kimlik_s in cont[g]]
    if not bulunan:
        raise OneriHatasi(404, f"Kimlik bulunamadı: {kimlik_s}")
    if len(bulunan) > 1:
        raise OneriHatasi(422, f"'{kimlik_s}' birden fazla grupta kayıtlı; grup belirtin.")
    hedef_g = bulunan[0]
    return hedef_g, kimlik_s, cont[hedef_g][kimlik_s]


def _kayit_gorunumu(kayit):
    desc = _ortak.sureklilik_tarifi(kayit).strip()
    tr = str(kayit.get("tr") or "").strip() if isinstance(kayit, dict) else ""
    alanlar = dict(kayit.get("alanlar")) if isinstance(kayit, dict) and isinstance(kayit.get("alanlar"), dict) else {}
    out = {"description": desc, "tr": tr, "alanlar": alanlar}
    if isinstance(kayit, dict) and isinstance(kayit.get("alanlar_tr"), dict) and kayit["alanlar_tr"]:
        out["alanlar_tr"] = dict(kayit["alanlar_tr"])
    return out


def _tarif_hesapla(film, cont, hedef_grup, kimlik_s, kayit, *, brief_md, anlatim, senaryo, shots, gonder=None):
    import _mekan_denetim
    import _tarif_denetim

    donem = _ortak.donem(cont) or donem_cikar(brief_md, anlatim)
    film_metni = "\n".join(p for p in (brief_md, anlatim) if p.strip())
    eski = _kayit_gorunumu(kayit)
    yeni_desc = eski["description"]
    yeni_tr = eski["tr"]
    yeni_alanlar = dict(eski["alanlar"])
    yeni_alanlar_tr = dict(eski.get("alanlar_tr") or {})
    duzeltmeler = []
    llm_cagrildi = False

    if hedef_grup == "characters":
        tur = (str(kayit.get("tur") or "").strip() if isinstance(kayit, dict) else "") or _karakter.karakter_turu(kayit)
        kaynak_kar = _tarif_denetim.karakter_kaynagi_topla(
            kimlik_s, kayit, anlatim=anlatim, senaryo=senaryo, shots=shots,
        )
        kaynak_etkin = kaynak_kar or kimlik_s.replace("_", " ")
        mekanlar = cont.get("locations") if isinstance(cont.get("locations"), dict) else {}
        chars = cont.get("characters") if isinstance(cont.get("characters"), dict) else {}
        kardes_kartlar = {k: v for k, v in chars.items() if k != kimlik_s}
        kardes_kaynaklar = _tarif_denetim.diger_karakter_kaynaklari(
            kimlik_s, cont, anlatim=anlatim, senaryo=senaryo, shots=shots,
        )
        yasakli_terimler = _tarif_denetim._look_dna_yasakli_oku(film)
        osmanli_mi_kar = bool(_tarif_denetim._OSMANLI_DONEM_RE.search(str(donem or "")))

        ayik_alan_aday = []
        ayik_desc_aday = []
        llm_alanlar_tr = None
        kostum_degisti = False
        kostum_not = ""
        yalinayak_not = False

        # 1) Deterministik temizleyiciler ONCE calisir (uyari denetimiyle ayni kaynak kanitini kullanir)
        if tur == "insan":
            if yeni_alanlar:
                temiz_a, ayik_a = _tarif_denetim.alanlari_temizle(
                    yeni_alanlar, mekan_kartlari=mekanlar, kaynak_tarif=kaynak_etkin, tasinan_none_koru=False
                )
                for ak in list(temiz_a):
                    eski_ak_val = str(yeni_alanlar.get(ak) or "").strip()
                    eski_dolguydu = _tarif_denetim.dolgu_deger_mi(eski_ak_val)
                    temiz_v, lean_ayik = _tekil_lean_temizle(temiz_a[ak], kaynak_etkin, _tarif_denetim)
                    if lean_ayik:
                        ayik_a.extend(x for x in lean_ayik if x not in ayik_a)
                    if not eski_dolguydu:
                        if ak == "yas" and not temiz_v:
                            temiz_v = _tarif_denetim._notr_yas_yedegi(kaynak_etkin)
                        elif ak == "yapi" and not temiz_v:
                            temiz_v = "average build"
                    temiz_a[ak] = temiz_v
                if temiz_a != yeni_alanlar:
                    yeni_alanlar = temiz_a
                ayik_alan_aday.extend(ayik_a)

            temiz_d, ayik_d = _tarif_denetim.tarif_temizle(
                yeni_desc, mekan_kartlari=mekanlar, kaynak_tarif=kaynak_etkin
            )
            temiz_d, lean_d = _tekil_lean_temizle(temiz_d, kaynak_etkin, _tarif_denetim)
            if lean_d:
                ayik_d.extend(x for x in lean_d if x not in ayik_d)
            if ayik_d:
                if temiz_d and not _KISI_BAS_RE.search(" ".join(temiz_d.split()[:6])):
                    temiz_d = f"{_tarif_denetim._notr_yas_yedegi(kaynak_etkin).capitalize()}, {temiz_d}"
                elif temiz_d:
                    temiz_d = temiz_d[0].upper() + temiz_d[1:]
                if temiz_d != yeni_desc:
                    yeni_desc = temiz_d
                ayik_desc_aday.extend(ayik_d)

            # Plan/eylem temizligi sonrasi `description` kiyafet katmanini kaybettiyse alanlar.kiyafet ile koru
            if _kiyafet_katmani_dusmus_mu(eski["description"], yeni_alanlar, yeni_desc, tur):
                kiyafet_yedek = str(yeni_alanlar.get("kiyafet") or "").strip()
                if kiyafet_yedek and not _tarif_denetim.dolgu_deger_mi(kiyafet_yedek):
                    on_ek = f"{yeni_desc.rstrip(' ,.')}, wearing " if yeni_desc else "Wearing "
                    yeni_desc = f"{on_ek}{kiyafet_yedek}"
                    ayak_yedek = str(yeni_alanlar.get("ayakkabi") or "").strip()
                    if ayak_yedek and not _tarif_denetim.dolgu_deger_mi(ayak_yedek):
                        yeni_desc = f"{yeni_desc}, {ayak_yedek}"

            # Yalınayak kaynak detayı korunumu (yalniz bu karakterin kendi kaynagi yalinayak diyorsa!)
            yalinayak_kaynak = bool(
                re.search(r"\b(?:yal[iı]nayak\w*|[cç][iı]plak\s+ayak\w*|barefoot|bare\s+feet)\b", kaynak_kar, re.IGNORECASE)
            )
            ayakkabi_yasak_re = re.compile(r"\b(?:boots?|shoes?|sandals?|slippers?|clogs?|moccasins?)\b", re.IGNORECASE)
            if yalinayak_kaynak:
                if yeni_alanlar.get("ayakkabi") and ayakkabi_yasak_re.search(yeni_alanlar["ayakkabi"]):
                    yeni_alanlar["ayakkabi"] = "barefoot, weathered bare feet"
                    yalinayak_not = True
                if ayakkabi_yasak_re.search(yeni_desc):
                    yeni_desc = _metin_duzenle(ayakkabi_yasak_re.sub("bare feet", yeni_desc))
                    yalinayak_not = True

            # 2) Donem giyimi/anakronizm, plan/kompozisyon veya 3-kanal karakter sizintisi gerekiyorsa LLM yeniden yazimi + deterministik yedek
            denetim_son = _tarif_denetim.denetle(
                {
                    "desc_en": yeni_desc,
                    "alanlar": yeni_alanlar or {},
                    "alanlar_tr": yeni_alanlar_tr or {},
                    "tur": tur,
                    "tr": yeni_tr,
                },
                tur=tur,
                alanlar=(yeni_alanlar or None),
                alanlar_tr=(yeni_alanlar_tr or None),
                donem=donem,
                yasakli_terimler=yasakli_terimler,
                mekan_kartlari=mekanlar,
                kardes_kartlar=kardes_kartlar,
                kardes_kaynaklar=kardes_kaynaklar,
                kaynak_tarif=kaynak_kar,
                item_id=kimlik_s,
                etiket_tr=eski["tr"],
                desc_tr=yeni_tr,
            )
            donem_sorunlari = [
                s for s in (denetim_son.get("sorunlar") or [])
                if s.get("kural") in (
                    "donem_celiskisi",
                    "yasakli_terim",
                    "kaynak_detay_kaybi",
                    "karakter_sizintisi",
                    "uydurma_ayirt",
                    "plan_kompozisyon",
                    "tr_bozuk_sozcuk",
                    "tr_yas_uyumsuzlugu",
                    "tr_yalinayak_eksik",
                    "tr_plan_eylemi",
                )
            ]
            llm_gerekli = bool(
                donem_sorunlari
                and (
                    _tarif_denetim.tarihsel_donem_mi(donem)
                    or any(
                        s.get("kural") in (
                            "karakter_sizintisi",
                            "uydurma_ayirt",
                            "plan_kompozisyon",
                            "tr_bozuk_sozcuk",
                            "tr_yas_uyumsuzlugu",
                            "tr_yalinayak_eksik",
                            "tr_plan_eylemi",
                        )
                        for s in donem_sorunlari
                    )
                )
            )
            if llm_gerekli:
                llm_sonuc, llm_cagrildi, llm_hata = _donem_tarif_llm_yeniden_yaz(
                    kimlik_s,
                    yeni_desc,
                    yeni_tr,
                    yeni_alanlar,
                    tur=tur,
                    donem=donem,
                    kaynak_kar=kaynak_kar,
                    sorunlar=donem_sorunlari,
                    mekan_kartlari=mekanlar,
                    kardes_kartlar=kardes_kartlar,
                    kardes_kaynaklar=kardes_kaynaklar,
                    eski_alanlar_tr=yeni_alanlar_tr,
                    yasakli_terimler=yasakli_terimler,
                    gonder=gonder,
                    td=_tarif_denetim,
                )
                if llm_sonuc is not None:
                    yeni_desc = llm_sonuc["description"]
                    yeni_tr = llm_sonuc["tr"] or yeni_tr
                    if llm_sonuc.get("alanlar"):
                        yeni_alanlar = {**yeni_alanlar, **llm_sonuc["alanlar"]} if yeni_alanlar else llm_sonuc["alanlar"]
                    if llm_sonuc.get("alanlar_tr"):
                        llm_alanlar_tr = llm_sonuc["alanlar_tr"]
                    kostum_degisti = True
                    kostum_not = "Dönem kostüm katmanı dil modeli ve öz-denetim ile güncellendi."
                else:
                    det_desc, det_alan, det_deg, osmanli_mi = _donem_kostum_deterministik_duzelt(
                        yeni_desc, yeni_alanlar, donem=donem, kaynak_tarif=kaynak_kar, td=_tarif_denetim
                    )
                    if det_deg:
                        yeni_desc = det_desc
                        yeni_alanlar = det_alan
                        kostum_degisti = True
                        katman_adi = "Osmanlı giyim katmanıyla" if osmanli_mi else "tarihsel dönem katmanıyla"
                        kostum_not = f"{llm_hata}; dönem kostümü belirlenimci {katman_adi} düzeltildi."

            # 3) Rapor-sonuc tutarliligi: yalniz eski -> yeni arasinda gercekten cikarilan ifadeleri raporla
            eski_alan_str = " ".join(str(v) for v in eski["alanlar"].values() if v)
            yeni_alan_str = " ".join(str(v) for v in yeni_alanlar.values() if v)
            gercek_alan_temiz = _gercekten_temizlenen(ayik_alan_aday, eski_alan_str, yeni_alan_str)
            gercek_desc_temiz = _gercekten_temizlenen(ayik_desc_aday, eski["description"], yeni_desc)
            if gercek_alan_temiz:
                duzeltmeler.append(f"Alanlardaki uydurma veya sızıntı ifadeler temizlendi ({', '.join(gercek_alan_temiz[:4])}).")
            if gercek_desc_temiz:
                duzeltmeler.append(f"Kaynakta olmayan yaş/yapı veya sızıntı ifadeleri temizlendi ({', '.join(gercek_desc_temiz[:4])}).")
            if yalinayak_not and (yeni_desc != eski["description"] or yeni_alanlar != eski["alanlar"]):
                duzeltmeler.append("Kaynak metindeki yalınayak ayrıntısı korundu.")
            if kostum_not and (
                yeni_desc != eski["description"]
                or yeni_alanlar != eski["alanlar"]
                or yeni_tr != eski["tr"]
                or (llm_alanlar_tr and llm_alanlar_tr != (eski.get("alanlar_tr") or {}))
            ):
                duzeltmeler.append(kostum_not)

            # 4) P3 + EK-2 + 3-kanal TR hijyeni: alanlar_tr + tr senkronizasyonu (byte-esit koruma, bozuk sozcuk, yas/yalinayak/eylem ve sizinti)
            izinli_adlar_kar = (kimlik_s.replace("_", " "), eski["tr"])
            tr_dolgu_var = bool(
                _tarif_denetim._DOLGU_IC_RE.search(str(yeni_tr or ""))
                or any(_tarif_denetim.acik_dolgu_mu(v) for v in (yeni_alanlar_tr or {}).values())
            )
            tr_kiyafet_uyumsuz = bool(
                _tarif_denetim.en_tr_kiyafet_uyumsuzluklari(yeni_desc, yeni_alanlar, yeni_tr, yeni_alanlar_tr)
            )
            tr_ek2_sorunlar = _tarif_denetim.tr_tutarlilik_sorunlari(
                desc_en=yeni_desc,
                alanlar=yeni_alanlar,
                desc_tr=yeni_tr,
                alanlar_tr=yeni_alanlar_tr,
                kaynak_tarif=kaynak_kar,
                item_id=kimlik_s,
                etiket_tr=eski["tr"],
                tur=tur,
            )
            tr_ek2_kodlar = {s["kod"] for s in tr_ek2_sorunlar}
            kaynakta_orta_yas = bool(_tarif_denetim._MIDDLE_AGED_KAYNAK_RE.search(str(kaynak_kar or "")))
            tum_temiz = " ".join((*gercek_alan_temiz, *gercek_desc_temiz)).lower()
            orta_yasli_silindi = bool(re.search(r"middle[- ]aged|middle\s+years", tum_temiz))
            ince_silindi = bool(re.search(r"\b(?:lean|slender|skinny|slim)\b", tum_temiz))
            sahte_yas_silindi = bool(re.search(r"captain'?s\s+age|age\s+of", tum_temiz))
            notr_en_yas = bool(
                re.search(
                    r"\b(?:adult\s+(?:man|woman|figure)|young\s+(?:boy|girl|cabin\s+boy|man|woman))\b",
                    f"{(yeni_alanlar or {}).get('yas') or ''} {yeni_desc or ''}",
                    re.IGNORECASE,
                )
            )
            tr_orta_yas_kaldir = (not kaynakta_orta_yas) and (
                orta_yasli_silindi
                or sahte_yas_silindi
                or notr_en_yas
                or "tr_yas_uyumsuzlugu" in tr_ek2_kodlar
                or bool(_TR_ORTA_YASLI_RE.search(str((yeni_alanlar_tr or {}).get("yas") or "")))
            )
            tr_orta_yas_var = bool(
                tr_orta_yas_kaldir
                and (
                    _TR_ORTA_YASLI_RE.search(str(yeni_tr or ""))
                    or _TR_ORTA_YASLI_RE.search(str((yeni_alanlar_tr or {}).get("yas") or ""))
                )
            )
            if (
                yeni_desc != eski["description"]
                or yeni_alanlar != eski["alanlar"]
                or yeni_tr != eski["tr"]
                or llm_alanlar_tr
                or tr_dolgu_var
                or tr_kiyafet_uyumsuz
                or tr_orta_yas_var
                or tr_ek2_kodlar
            ):
                yeni_alanlar_tr = _alanlar_tr_senkronize(
                    eski["alanlar"],
                    yeni_alanlar,
                    eski.get("alanlar_tr") or {},
                    llm_alanlar_tr=llm_alanlar_tr,
                    osmanli_mi=osmanli_mi_kar,
                    orta_yasli_kaldir=tr_orta_yas_kaldir,
                    izinli_adlar=izinli_adlar_kar,
                    kardes_kaynaklar=kardes_kaynaklar,
                    kaynak_kar=kaynak_kar,
                    item_id=kimlik_s,
                    eski_tr=eski["tr"],
                    donem=donem,
                    tur=tur,
                )
                yeni_tr = _tr_metin_senkronize(
                    eski["tr"],
                    yeni_tr,
                    kaynak_kar=kaynak_kar,
                    orta_yasli_silindi=orta_yasli_silindi,
                    ince_silindi=ince_silindi,
                    sahte_yas_silindi=sahte_yas_silindi,
                    kostum_degisti=kostum_degisti,
                    yeni_alanlar_tr=yeni_alanlar_tr,
                    osmanli_mi=osmanli_mi_kar,
                    yeni_desc=yeni_desc,
                    yeni_alanlar=yeni_alanlar,
                    izinli_adlar=izinli_adlar_kar,
                )
                if tr_kiyafet_uyumsuz and (yeni_tr != eski["tr"] or yeni_alanlar_tr != (eski.get("alanlar_tr") or {})):
                    duzeltmeler.append("Türkçe kıyafet ifadeleri İngilizce tarifle hizalandı.")
                if tr_dolgu_var and (yeni_tr != eski["tr"] or yeni_alanlar_tr != (eski.get("alanlar_tr") or {})):
                    duzeltmeler.append("Türkçe alanlardaki dolgu yer-tutucu değerler temizlendi.")
                if "tr_bozuk_sozcuk" in tr_ek2_kodlar and (yeni_tr != eski["tr"] or yeni_alanlar_tr != (eski.get("alanlar_tr") or {})):
                    duzeltmeler.append("Türkçe alanlardaki bozuk veya çevrilmemiş sözcükler düzeltildi.")
                if ("tr_yas_uyumsuzlugu" in tr_ek2_kodlar or "tr_plan_eylemi" in tr_ek2_kodlar) and yeni_tr != eski["tr"]:
                    duzeltmeler.append("Türkçe serbest tarif kalıcı kimlik özellikleriyle hizalandı.")
                if "tr_yalinayak_eksik" in tr_ek2_kodlar and yeni_tr != eski["tr"]:
                    duzeltmeler.append("Türkçe serbest tarife yalınayak bilgisi eklendi.")

            # 4b) Cevrimdisi veya senkron sonrasi TR / alanlar_tr kanallarinda kardes sizintisi kaldiysa belirlenimci temizle
            if kardes_kaynaklar:
                tr_sizinti_temizlendi = []
                if yeni_alanlar_tr:
                    for ak, av in list(yeni_alanlar_tr.items()):
                        if not av:
                            continue
                        alan_bulgu = _tarif_denetim.karakter_sizintilari(
                            desc_tr=av,
                            kardes_kaynaklar=kardes_kaynaklar,
                            kaynak_tarif=kaynak_kar,
                            item_id=kimlik_s,
                            etiket_tr=eski["tr"],
                            donem=donem,
                            tur=tur,
                        )
                        if not alan_bulgu:
                            continue
                        en_val = str(yeni_alanlar.get(ak) or "").strip()
                        en_temiz_mi = bool(
                            en_val
                            and not _tarif_denetim.karakter_sizintilari(
                                desc_en=en_val,
                                kardes_kaynaklar=kardes_kaynaklar,
                                kaynak_tarif=kaynak_kar,
                                item_id=kimlik_s,
                                etiket_tr=eski["tr"],
                                donem=donem,
                                tur=tur,
                            )
                        )
                        if en_temiz_mi:
                            yeni_v = _en_alani_tr_cevir(ak, en_val, eski_en="", eski_tr="")
                        else:
                            yeni_v, _ = _tarif_denetim.karakter_tr_sizinti_temizle(
                                av,
                                kardes_kaynaklar=kardes_kaynaklar,
                                kaynak_tarif=kaynak_kar,
                                item_id=kimlik_s,
                                etiket_tr=eski["tr"],
                                donem=donem,
                                tur=tur,
                            )
                        if yeni_v != av:
                            yeni_alanlar_tr[ak] = yeni_v
                            for b in alan_bulgu:
                                if b["etiket_tr"] not in tr_sizinti_temizlendi:
                                    tr_sizinti_temizlendi.append(b["etiket_tr"])
                if yeni_tr:
                    temiz_tr_son, tr_ayik = _tarif_denetim.karakter_tr_sizinti_temizle(
                        yeni_tr,
                        kardes_kaynaklar=kardes_kaynaklar,
                        kaynak_tarif=kaynak_kar,
                        item_id=kimlik_s,
                        etiket_tr=eski["tr"],
                        donem=donem,
                        tur=tur,
                    )
                    if tr_ayik and temiz_tr_son != yeni_tr:
                        if not temiz_tr_son and yeni_alanlar_tr:
                            parca_tr = [
                                str(yeni_alanlar_tr.get(k) or "").strip()
                                for k in ("yas", "yapi", "kiyafet", "ayirt")
                                if str(yeni_alanlar_tr.get(k) or "").strip()
                            ]
                            if parca_tr:
                                temiz_tr_son = ", ".join(parca_tr)
                                temiz_tr_son = temiz_tr_son[0].upper() + temiz_tr_son[1:]
                        yeni_tr = temiz_tr_son
                        for et in tr_ayik:
                            if et not in tr_sizinti_temizlendi:
                                tr_sizinti_temizlendi.append(et)
                if tr_sizinti_temizlendi and (
                    yeni_tr != eski["tr"] or yeni_alanlar_tr != (eski.get("alanlar_tr") or {})
                ):
                    duzeltmeler.append(
                        f"Türkçe alanlardaki karakter sızıntısı temizlendi ({', '.join(tr_sizinti_temizlendi[:4])})."
                    )

    elif hedef_grup == "locations":
        kimlik_m, bagli_m = _mekan_denetim.mekan_kaynagi_topla(kimlik_s, kayit, senaryo=senaryo, shots=shots)
        duz_en, notlar_en = _mekan_denetim.mekan_duzelt(
            yeni_desc,
            kimlik_metni=kimlik_m,
            bagli_metin=bagli_m,
            film_metni=film_metni,
            dil="en",
            donem=donem,
            siluet_koru=True,
            loc_id=kimlik_s,
        )
        en_degisti = duz_en != yeni_desc
        en_siluet_eklendi = any("silüet" in n.lower() and "eklendi" in n.lower() for n in notlar_en)
        if en_degisti:
            yeni_desc = duz_en
            duzeltmeler.extend(_temiz_not_tr(n) for n in notlar_en if _temiz_not_tr(n))
        if yeni_tr:
            duz_tr, notlar_tr = _mekan_denetim.mekan_duzelt(
                yeni_tr,
                kimlik_metni=kimlik_m,
                bagli_metin=bagli_m,
                film_metni=film_metni,
                dil="tr",
                donem=donem,
                siluet_koru=en_siluet_eklendi,
                loc_id=kimlik_s,
            )
            if duz_tr != yeni_tr:
                yeni_tr = duz_tr
                duzeltmeler.extend(_temiz_not_tr(n) for n in notlar_tr if _temiz_not_tr(n))
            elif (
                en_degisti
                and "golden horn" in yeni_desc.lower()
                and "golden horn" not in eski["description"].lower()
                and not _mekan_denetim._HALIC_RE.search(yeni_tr)
            ):
                nokta = "." if yeni_tr.endswith(".") else ""
                yeni_tr = f"{yeni_tr.rstrip(' .')}, Haliç{nokta}"

    elif hedef_grup == "objects":
        if _tarif_denetim.tarihsel_donem_mi(donem) and not _sureklilik_kalite.acik_modern_cihaz_geciyor_mu(film_metni):
            s = yeni_desc
            deg = False
            for desen, hedef in _NESNE_MODERN_DEGISIM:
                if desen.search(s):
                    s = _metin_duzenle(desen.sub(hedef, s))
                    deg = True
            if deg:
                yeni_desc = s[0].upper() + s[1:] if s else s
                duzeltmeler.append("Tarihsel dönemle çelişen modern malzeme ifadeleri düzeltildi.")

    yeni_gorunum = {"description": yeni_desc, "tr": yeni_tr, "alanlar": yeni_alanlar}
    if yeni_alanlar_tr:
        yeni_gorunum["alanlar_tr"] = yeni_alanlar_tr
    duzeltmeler = list(dict.fromkeys(_temiz_not_tr(x) for x in duzeltmeler if _temiz_not_tr(x)))
    return eski, yeni_gorunum, duzeltmeler, llm_cagrildi


_ADAY_DIZIN = ("01_bible", ".duzeltme_adaylari")
_ADAY_TOKEN_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9:_-]{0,127}$")


def _aday_yolu(film, grup, kimlik):
    return Path(film) / _ADAY_DIZIN[0] / _ADAY_DIZIN[1] / f"{grup}__{kimlik}.json"


def _aday_token_hesapla(grup, kimlik, onceki_imza, yeni_gorunum):
    """Onizlenen adayi (grup + kimlik + onceki_imza + aday_icerik) 64-hex SHA-256 tokena baglar."""
    aday_icerik = json.dumps(
        {
            "grup": str(grup),
            "kimlik": str(kimlik),
            "onceki_imza": str(onceki_imza),
            "yeni": yeni_gorunum,
        },
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    )
    ham = f"{grup}:{kimlik}:{onceki_imza}:{aday_icerik}"
    return hashlib.sha256(ham.encode("utf-8")).hexdigest()


def _aday_kaydet(
    film,
    grup,
    kimlik,
    *,
    onceki_imza,
    aday_token,
    degisti,
    eski,
    yeni_gorunum,
    duzeltmeler,
    otomatik_duzeltilemedi=False,
    elle_duzenle_mesaji="",
):
    aday_yol = _aday_yolu(film, grup, kimlik)
    _ortak.json_yaz(
        aday_yol,
        {
            "surum": 1,
            "aday_token": aday_token,
            "kimlik": kimlik,
            "grup": grup,
            "onceki_imza": onceki_imza,
            "degisti": bool(degisti),
            "otomatik_duzeltilemedi": bool(otomatik_duzeltilemedi),
            "elle_duzenle_mesaji": str(elle_duzenle_mesaji or ""),
            "eski": eski,
            "yeni": yeni_gorunum,
            "duzeltmeler": list(duzeltmeler or []),
        },
    )
    return aday_yol


def _aday_dogrula_ve_oku(film, grup, kimlik, *, aday_token, disk_imza, if_match):
    """Uygulama asamasinda saklanan onizleme adayini token ve mevcut disk imzasiyla dogrular."""
    aday_yol = _aday_yolu(film, grup, kimlik)
    if not aday_yol.is_file():
        raise OneriHatasi(409, "Önizleme adayı bulunamadı veya zaten uygulandı; önce yeniden önizleyin.")
    try:
        aday = json.loads(aday_yol.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise OneriHatasi(409, "Önizleme adayı okunamadı; önce yeniden önizleyin.") from exc
    if not isinstance(aday, dict):
        raise OneriHatasi(409, "Önizleme adayı geçersiz; önce yeniden önizleyin.")
    if aday.get("kimlik") != kimlik or aday.get("grup") != grup:
        raise OneriHatasi(409, "Önizleme adayı başka bir kimliğe ait; önce yeniden önizleyin.")
    aday_onceki_imza = str(aday.get("onceki_imza") or "").strip()
    yeni_gorunum = aday.get("yeni")
    if (
        not aday_onceki_imza
        or not isinstance(yeni_gorunum, dict)
        or not isinstance(yeni_gorunum.get("description"), str)
        or not isinstance(yeni_gorunum.get("tr"), str)
        or not isinstance(yeni_gorunum.get("alanlar"), dict)
        or ("alanlar_tr" in yeni_gorunum and not isinstance(yeni_gorunum.get("alanlar_tr"), dict))
    ):
        raise OneriHatasi(409, "Önizleme adayı bozulmuş; önce yeniden önizleyin.")

    beklenen_token = _aday_token_hesapla(grup, kimlik, aday_onceki_imza, yeni_gorunum)
    kayitli_token = str(aday.get("aday_token") or "").strip()
    if kayitli_token != beklenen_token:
        raise OneriHatasi(409, "Önizleme adayı değişmiş veya bütünlüğü bozulmuş; önce yeniden önizleyin.")
    if not hmac.compare_digest(aday_token, beklenen_token):
        raise OneriHatasi(409, "Önizleme tokeni bu kimlik veya güncel önizleme ile uyuşmuyor; önce yeniden önizleyin.")
    if disk_imza != aday_onceki_imza:
        raise OneriHatasi(409, "Kimlik araya giren bir değişiklikle güncellendi; önce yeniden önizleyin.")
    if if_match is not None and str(if_match).strip() != disk_imza:
        raise OneriHatasi(409, "Kimlik araya giren bir değişiklikle güncellendi; önce yeniden önizleyin.")
    duzeltmeler = [str(x) for x in (aday.get("duzeltmeler") or []) if str(x or "").strip()]
    oto_yok = bool(aday.get("otomatik_duzeltilemedi", False))
    elle_msj = str(aday.get("elle_duzenle_mesaji") or "")
    return yeni_gorunum, duzeltmeler, aday_yol, oto_yok, elle_msj


def kimlik_tarif_duzelt(
    film,
    kimlik,
    *,
    grup=None,
    onizle=True,
    if_match=None,
    aday_token=None,
    gonder=None,
):
    """SK-7a: Mevcut bir continuity.json kimliginin tarifini duzeltir.
    - onizle=True: continuity.json/shotlist.json/onaylar.json/yedeklere HIC dokunmaz; adayi
      `01_bible/.duzeltme_adaylari/<grup>__<kimlik>.json` altinda saklar ve 64-hex `aday_token` +
      `onceki_imza` doner.
    - onizle=False: `aday_token` zorunludur (eksik -> 422); ikinci dil modeli cagrisi YAPILMAZ.
      Ortak continuity kilidi altinda aday tokeni + mevcut disk imzasi (+ varsa `if_match`)
      denetlenir (uyusmazsa 409), saklanan aday birebir yazilir ve tuketilen aday silinir."""
    import _adim_durumu
    import _senaryo
    import _tarif_denetim

    film = Path(film)
    cont_yol = film / "continuity.json"
    sl_yol = film / "03_previz" / "shotlist.json"

    if onizle:
        cont = _ortak.json_oku(cont_yol, {}) or {}
        hedef_grup, kimlik_s, kayit = _kimlik_bul(cont, kimlik, grup=grup)
        baslangic_imza = kimlik_imzasi(hedef_grup, kimlik_s, kayit)

        brief_p = film / "00_brief" / "brief.md"
        anlatim_p = film / "00_brief" / "anlatim.md"
        brief_md = brief_p.read_text(encoding="utf-8", errors="replace") if brief_p.is_file() else ""
        anlatim = anlatim_p.read_text(encoding="utf-8", errors="replace") if anlatim_p.is_file() else ""
        senaryo = _ortak.json_oku(film / "02_senaryo" / "senaryo.json", {}) or {}
        shotlist = _ortak.json_oku(sl_yol, {}) or {}
        shots = shotlist.get("shots") if isinstance(shotlist.get("shots"), list) else []

        aktif_uyarilar = _tarif_denetim.kimlik_aktif_uyarilari(
            film, cont, hedef_grup, kimlik_s, kayit,
            brief_md=brief_md, anlatim=anlatim, senaryo=senaryo, shots=shots,
        )
        eski, yeni_gorunum, duzeltmeler, yerel_mlx_yuklendi = _tarif_hesapla(
            film, cont, hedef_grup, kimlik_s, kayit,
            brief_md=brief_md, anlatim=anlatim, senaryo=senaryo, shots=shots, gonder=gonder,
        )
        degisti = (
            yeni_gorunum["description"] != eski["description"]
            or yeni_gorunum["tr"] != eski["tr"]
            or yeni_gorunum["alanlar"] != eski["alanlar"]
            or yeni_gorunum.get("alanlar_tr", {}) != eski.get("alanlar_tr", {})
        )
        if not degisti:
            duzeltmeler = []
        otomatik_duzeltilemedi = bool((not degisti) and aktif_uyarilar)
        elle_duzenle_mesaji = _ELLE_DUZENLE_MESAJI if otomatik_duzeltilemedi else ""
        tr_uyarilari: list[str] = []
        tr_kalan_uyarilar: list[dict[str, str]] = []
        if hedef_grup == "characters":
            tur_on = (
                (str(kayit.get("tur") or "").strip() if isinstance(kayit, dict) else "")
                or _karakter.karakter_turu(kayit)
            )
            kaynak_on = _tarif_denetim.karakter_kaynagi_topla(
                kimlik_s, kayit, anlatim=anlatim, senaryo=senaryo, shots=shots,
            )
            tr_eski_uy = _tarif_denetim.tr_tutarlilik_sorunlari(
                eski,
                kaynak_tarif=kaynak_on,
                item_id=kimlik_s,
                etiket_tr=eski["tr"],
                tur=tur_on,
            )
            tr_kalan_uyarilar = _tarif_denetim.tr_tutarlilik_sorunlari(
                yeni_gorunum,
                kaynak_tarif=kaynak_on,
                item_id=kimlik_s,
                etiket_tr=eski["tr"],
                tur=tur_on,
            )
            tr_uyarilari = list(dict.fromkeys(
                u["mesaj"] for u in (*tr_eski_uy, *tr_kalan_uyarilar) if u.get("mesaj")
            ))
            if tr_eski_uy and not tr_kalan_uyarilar and degisti:
                for u_tr in tr_eski_uy:
                    msj_tr = str(u_tr.get("mesaj") or "").strip()
                    if msj_tr and msj_tr not in duzeltmeler:
                        duzeltmeler.append(msj_tr)
            if tr_kalan_uyarilar:
                otomatik_duzeltilemedi = True
                if not elle_duzenle_mesaji:
                    elle_duzenle_mesaji = (
                        "Türkçe tarifte elle onay gereken uyarılar kaldı: "
                        + "; ".join(u["mesaj"] for u in tr_kalan_uyarilar[:3])
                    )
        kilitli = _kimlik_kilitli_mi(film, kayit)

        aday_kayit = _ortak.sureklilik_sozluk(kayit)
        aday_kayit["description"] = yeni_gorunum["description"]
        if yeni_gorunum["tr"] or "tr" in aday_kayit:
            aday_kayit["tr"] = yeni_gorunum["tr"]
        if yeni_gorunum["alanlar"]:
            aday_kayit["alanlar"] = yeni_gorunum["alanlar"]
        elif "alanlar" in aday_kayit:
            aday_kayit["alanlar"] = {}
        if yeni_gorunum.get("alanlar_tr"):
            aday_kayit["alanlar_tr"] = yeni_gorunum["alanlar_tr"]
        cont_aday = {**cont, hedef_grup: {**(cont.get(hedef_grup) or {}), kimlik_s: aday_kayit}}

        etkilenen = _etkilenen_kareler(film, shots, cont, cont_aday) if degisti else []
        karar_a_onceki = _adim_durumu.karar_durumu(film)["karar_a"]["durum"]
        karar_a_bayat = bool(
            degisti
            and karar_a_onceki == "ok"
            and (yeni_gorunum["description"] != eski["description"] or yeni_gorunum["tr"] != eski["tr"])
        )
        if tr_kalan_uyarilar:
            token = ""
            _aday_yolu(film, hedef_grup, kimlik_s).unlink(missing_ok=True)
        else:
            token = _aday_token_hesapla(hedef_grup, kimlik_s, baslangic_imza, yeni_gorunum)
            _aday_kaydet(
                film,
                hedef_grup,
                kimlik_s,
                onceki_imza=baslangic_imza,
                aday_token=token,
                degisti=degisti,
                eski=eski,
                yeni_gorunum=yeni_gorunum,
                duzeltmeler=duzeltmeler,
                otomatik_duzeltilemedi=otomatik_duzeltilemedi,
                elle_duzenle_mesaji=elle_duzenle_mesaji,
            )
        uyari_metni = (
            _bayatlik_uyari_metni(degisti=degisti, onizleme=True, kilitli=kilitli, kare_sayisi=len(etkilenen))
            if degisti
            else ""
        )
        if tr_kalan_uyarilar:
            ek_tr_uyari = "Türkçe tarifte elle onay gereken uyarılar var: " + "; ".join(
                u["mesaj"] for u in tr_kalan_uyarilar[:3]
            )
            uyari_metni = f"{uyari_metni} {ek_tr_uyari}".strip() if uyari_metni else ek_tr_uyari
        return {
            "kimlik": kimlik_s,
            "grup": hedef_grup,
            "yazildi": False,
            "onizleme": True,
            "degisti": degisti,
            "otomatik_duzeltilemedi": otomatik_duzeltilemedi,
            "elle_duzenle_mesaji": elle_duzenle_mesaji,
            "onceki_imza": baslangic_imza,
            "aday_token": token,
            "eski": eski,
            "yeni": yeni_gorunum,
            "duzeltmeler": duzeltmeler,
            "tr_uyarilari": tr_uyarilari,
            "kilitli": kilitli,
            "etkilenen_kare_sayisi": len(etkilenen) if degisti else 0,
            "etkilenen_kareler": etkilenen if degisti else [],
            "karar_a_bayat": karar_a_bayat,
            "uyari": uyari_metni,
            "yedek": "",
            "donem_uyarilari": _tarif_denetim.donem_uyarilari_hesapla(film),
            "_llm_kullanildi": yerel_mlx_yuklendi,
        }

    # Uygulama: aday_token ZORUNLU, ikinci dil modeli cagrisi YOK!
    token_s = str(aday_token or "").strip() if aday_token is not None else ""
    if not token_s:
        raise OneriHatasi(422, "Uygulama için önizlemeden gelen aday_token zorunludur.")
    if not _ADAY_TOKEN_RE.fullmatch(token_s):
        raise OneriHatasi(422, "Geçersiz aday_token biçimi.")

    yedek_str = ""
    yazildi = False
    etkilenen = []
    with _ortak.dosya_kilidi(cont_yol):
        cont_disk = _ortak.json_oku(cont_yol, {}) or {}
        hedef_grup, kimlik_s, disk_kayit = _kimlik_bul(cont_disk, kimlik, grup=grup)
        disk_imza = kimlik_imzasi(hedef_grup, kimlik_s, disk_kayit)
        yeni_gorunum, duzeltmeler, aday_yol, aday_oto_yok, aday_elle_msj = _aday_dogrula_ve_oku(
            film,
            hedef_grup,
            kimlik_s,
            aday_token=token_s,
            disk_imza=disk_imza,
            if_match=if_match,
        )
        disk_eski = _kayit_gorunumu(disk_kayit)
        disk_degisti = (
            yeni_gorunum["description"] != disk_eski["description"]
            or yeni_gorunum["tr"] != disk_eski["tr"]
            or yeni_gorunum["alanlar"] != disk_eski["alanlar"]
            or yeni_gorunum.get("alanlar_tr", {}) != disk_eski.get("alanlar_tr", {})
        )
        disk_kilitli = _kimlik_kilitli_mi(film, disk_kayit)
        if not disk_degisti:
            aday_yol.unlink(missing_ok=True)
            return {
                "kimlik": kimlik_s,
                "grup": hedef_grup,
                "yazildi": False,
                "onizleme": False,
                "degisti": False,
                "otomatik_duzeltilemedi": aday_oto_yok,
                "elle_duzenle_mesaji": aday_elle_msj,
                "onceki_imza": disk_imza,
                "aday_token": "",
                "eski": disk_eski,
                "yeni": disk_eski,
                "duzeltmeler": [],
                "kilitli": disk_kilitli,
                "etkilenen_kare_sayisi": 0,
                "etkilenen_kareler": [],
                "karar_a_bayat": False,
                "uyari": "",
                "yedek": "",
                "donem_uyarilari": _tarif_denetim.donem_uyarilari_hesapla(film),
                "_llm_kullanildi": False,
            }

        shotlist = _ortak.json_oku(sl_yol, {}) or {}
        shots = shotlist.get("shots") if isinstance(shotlist.get("shots"), list) else []

        # SK-8 P1-a / SK-9 savunma derinligi: uygulama oncesinde 3 kanalda kardes sizintisi ve yeni plan/kompozisyon dili denetimi
        if hedef_grup == "characters":
            brief_p_d = film / "00_brief" / "brief.md"
            brief_disk = brief_p_d.read_text(encoding="utf-8", errors="replace") if brief_p_d.is_file() else ""
            anlatim_p = film / "00_brief" / "anlatim.md"
            anlatim_disk = anlatim_p.read_text(encoding="utf-8", errors="replace") if anlatim_p.is_file() else ""
            senaryo_disk = _ortak.json_oku(film / "02_senaryo" / "senaryo.json", {}) or {}
            donem_disk = _ortak.donem(cont_disk) or donem_cikar(brief_disk, anlatim_disk)
            disk_tur = (
                (str(disk_kayit.get("tur") or "").strip() if isinstance(disk_kayit, dict) else "")
                or _karakter.karakter_turu(disk_kayit)
            )
            kaynak_kar_disk = _tarif_denetim.karakter_kaynagi_topla(
                kimlik_s, disk_kayit, anlatim=anlatim_disk, senaryo=senaryo_disk, shots=shots,
            )
            kardes_kaynak_disk = _tarif_denetim.diger_karakter_kaynaklari(
                kimlik_s, cont_disk, anlatim=anlatim_disk, senaryo=senaryo_disk, shots=shots,
            )
            sizintilar = _tarif_denetim.karakter_sizintilari(
                yeni_gorunum,
                kardes_kaynaklar=kardes_kaynak_disk,
                kaynak_tarif=kaynak_kar_disk,
                item_id=kimlik_s,
                etiket_tr=str(disk_eski.get("tr") or ""),
                donem=donem_disk,
                tur=disk_tur,
            )
            if sizintilar:
                ozet = ", ".join(f"{s['etiket_tr']} ({s['kanallar_tr']})" for s in sizintilar[:4])
                raise OneriHatasi(
                    409,
                    f"Başka karaktere ait özellik sızıntısı tespit edildi ({ozet}); kayıt yazılmadı, yeniden önizleyin.",
                )
            if disk_tur == "insan":
                yeni_d_disk = str(yeni_gorunum.get("description") or "")
                eski_d_disk = str(disk_eski.get("description") or "")
                if (
                    (
                        _tarif_denetim._PLAN_KOMPOZISYON_RE.search(yeni_d_disk)
                        and not _tarif_denetim._PLAN_KOMPOZISYON_RE.search(eski_d_disk)
                    )
                    or (
                        _tarif_denetim._EYLEM_RE.search(yeni_d_disk)
                        and not _tarif_denetim._EYLEM_RE.search(eski_d_disk)
                    )
                ):
                    raise OneriHatasi(
                        409,
                        "Tarifte plan/eylem veya kompozisyon dili tespit edildi; kayıt yazılmadı.",
                    )
                if _kiyafet_katmani_dusmus_mu(eski_d_disk, disk_eski.get("alanlar"), yeni_d_disk, disk_tur):
                    raise OneriHatasi(
                        409,
                        "Tarifte mevcut geçerli kıyafet katmanı kayboldu; kayıt yazılmadı.",
                    )
                tr_sorun_disk = _tarif_denetim.tr_tutarlilik_sorunlari(
                    yeni_gorunum,
                    kaynak_tarif=kaynak_kar_disk,
                    item_id=kimlik_s,
                    etiket_tr=str(disk_eski.get("tr") or ""),
                    tur=disk_tur,
                )
                if tr_sorun_disk:
                    ozet_tr_s = "; ".join(s["mesaj"] for s in tr_sorun_disk[:3])
                    raise OneriHatasi(
                        409,
                        f"Türkçe tarif doğrulaması başarısız; kayıt yazılmadı: {ozet_tr_s}",
                    )

        # SK-9 P1-2: 4 yuzeyde (description, tr, alanlar, alanlar_tr) acik dolgu yer-tutucu savunma derinligi
        dolgu_yuzeyler: list[str] = []
        for yuzey_ad in ("description", "tr"):
            yuzey_val = str(yeni_gorunum.get(yuzey_ad) or "")
            if _tarif_denetim.acik_dolgu_mu(yuzey_val) or _tarif_denetim._DOLGU_IC_RE.search(yuzey_val):
                dolgu_yuzeyler.append(yuzey_ad)
        for tablo_ad in ("alanlar", "alanlar_tr"):
            tablo_v = yeni_gorunum.get(tablo_ad)
            if isinstance(tablo_v, dict):
                for k_a, v_a in tablo_v.items():
                    if _tarif_denetim.acik_dolgu_mu(v_a) or _tarif_denetim._DOLGU_IC_RE.search(str(v_a or "")):
                        dolgu_yuzeyler.append(f"{tablo_ad}.{k_a}")
        if dolgu_yuzeyler:
            raise OneriHatasi(
                409,
                f"Tarifte dolgu yer-tutucu değer tespit edildi ({', '.join(dolgu_yuzeyler[:4])}); kayıt yazılmadı.",
            )

        # Yalniz tarif alanlari guncellenir; ID, ref, stres, glb, tur, onay, kritik vb. korunur.
        yazilacak = _ortak.sureklilik_sozluk(disk_kayit)
        yazilacak["tarif_onceki"] = disk_eski["description"]
        yazilacak["description"] = yeni_gorunum["description"]
        if yeni_gorunum["tr"] or "tr" in yazilacak:
            yazilacak["tr"] = yeni_gorunum["tr"]
        if yeni_gorunum["alanlar"]:
            yazilacak["alanlar"] = yeni_gorunum["alanlar"]
        elif "alanlar" in yazilacak:
            yazilacak["alanlar"] = {}
        if yeni_gorunum.get("alanlar_tr"):
            yazilacak["alanlar_tr"] = yeni_gorunum["alanlar_tr"]
        yazilacak["tarif_kaynak"] = "duzeltme"
        yazilacak["kaynak"] = "duzeltme"
        if disk_kilitli:
            yazilacak["ref_bayat"] = True
            yazilacak["ref_bayat_neden"] = "tarif duzeltildi"

        yeni_cont = {
            **cont_disk,
            hedef_grup: {**(cont_disk.get(hedef_grup) or {}), kimlik_s: yazilacak},
        }
        etkilenen = _etkilenen_kareler(film, shots, cont_disk, yeni_cont)
        import _plan_bagla

        etkilenen_promptlar = [
            str(s.get("id") or "").strip()
            for s in shots
            if isinstance(s, dict)
            and str(s.get("id") or "").strip()
            and isinstance(s.get("prompt_zengin"), dict)
            and str(s["prompt_zengin"].get("metin") or "").strip()
            and _plan_bagla.prompt_zengin_girdi_imzasi(s, cont_disk) != _plan_bagla.prompt_zengin_girdi_imzasi(s, yeni_cont)
        ]
        if cont_yol.exists():
            yedek_yol = _senaryo.yedekle_v1(cont_yol)
            yedek_str = str(yedek_yol) if yedek_yol else ""
        _ortak.json_yaz(cont_yol, yeni_cont)
        aday_yol.unlink(missing_ok=True)
        yazildi = True
        kilitli = disk_kilitli
        eski = disk_eski
        baslangic_imza = disk_imza

    # continuity kilidi serbest birakildiktan sonra yalniz etkilenen kareleri ve prompt_zengin kayitlarini bayat isaretle
    if yazildi and (etkilenen or etkilenen_promptlar) and sl_yol.exists():
        etkilenen_kume = set(etkilenen)
        etkilenen_prompt_kume = set(etkilenen_promptlar)

        def _bayat_isaretle(veri):
            yeni_shots = []
            for x in veri.get("shots") or []:
                if isinstance(x, dict):
                    xid = str(x.get("id") or "").strip()
                    if xid in etkilenen_kume:
                        x = {
                            **x,
                            "keyframe_bayat": True,
                            "keyframe_durum": "bayat",
                            "keyframe_bayat_neden": "kimlik tarifi duzeltildi",
                        }
                    if xid in etkilenen_prompt_kume and isinstance(x.get("prompt_zengin"), dict):
                        x = {
                            **x,
                            "prompt_zengin": {
                                **x["prompt_zengin"],
                                "bayat": True,
                                "bayat_neden": f"kimlik tarifi duzeltildi ({kimlik_s})",
                            },
                        }
                yeni_shots.append(x)
            return {**veri, "shots": yeni_shots}

        _ortak.json_guncelle(sl_yol, _bayat_isaretle, varsayilan={"shots": []})

    karar_a_son = _adim_durumu.karar_durumu(film)["karar_a"]["durum"]
    return {
        "kimlik": kimlik_s,
        "grup": hedef_grup,
        "yazildi": yazildi,
        "onizleme": False,
        "degisti": True,
        "otomatik_duzeltilemedi": False,
        "elle_duzenle_mesaji": "",
        "onceki_imza": baslangic_imza,
        "aday_token": "",
        "eski": eski,
        "yeni": yeni_gorunum,
        "duzeltmeler": duzeltmeler,
        "kilitli": kilitli,
        "etkilenen_kare_sayisi": len(etkilenen),
        "etkilenen_kareler": etkilenen,
        "karar_a_bayat": bool(karar_a_son == "bayat"),
        "uyari": _bayatlik_uyari_metni(degisti=True, onizleme=False, kilitli=kilitli, kare_sayisi=len(etkilenen)),
        "yedek": yedek_str,
        "donem_uyarilari": _tarif_denetim.donem_uyarilari_hesapla(film),
        "_llm_kullanildi": False,
    }

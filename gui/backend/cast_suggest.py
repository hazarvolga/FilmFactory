"""'AI ile Oner': bir surekilik kartinin (karakter, mekan, nesne, gunun saati) KENDISINE ozel 3 tarif onerisi.

Eski istem modele yalniz brief + hikaye + kimlik veriyordu; kucuk model her karta hikayenin en gurultulu uc anini yazdi
(amat-v2, 29.11.2026). Simdi istem kartin baglamini tasir (mevcut tarif, planlarda ne yaptigi, hikayede adinin gectigi
cumleler, donem, kardes kartlar), cevap alaka icin dogrulanir, yetmezse bir kez daha sorulur, o da olmazsa kartin kendi
tarifinden turetilen yedek gelir."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

SEMA = {
    "type": "object", "additionalProperties": False, "required": ["suggestions"],
    "properties": {"suggestions": {"type": "array", "items": {
        "type": "object", "additionalProperties": False, "required": ["title_tr", "desc_tr", "desc_en"],
        "properties": {"title_tr": {"type": "string"}, "desc_tr": {"type": "string"}, "desc_en": {"type": "string"}}}}},
}

SISTEM = (
    "You are a film production designer writing continuity specs for FLUX image generation. "
    "Write about the ONE item named in the request and ONLY that item: never describe other characters, places, objects or "
    "scenes, even if the story mentions them, and never write a scene summary. Stay faithful to the item's current description, "
    "the plan lines where it appears and the story sentences about it; respect the film's era if one is given and never add "
    "modern elements. For a character, name the clothing piece by piece with its material and colour, exactly as the film era "
    "requires (never plain modern clothes). Make the three suggestions differ from each other in a visual detail (clothing, material, build, light) "
    "but all three describe the same item. Return EXACTLY 3 suggestions in JSON matching the schema: "
    "title_tr (short Turkish title, 2-5 words), desc_tr (Turkish visual description, 15-30 words), "
    "desc_en (FLUX-ready English noun-phrase, 25-50 words: materials, colors, proportions, textures, clothing; no camera jargon). "
    "Return only the JSON."
)
ROL = {"characters": "character", "locations": "location", "objects": "hero object", "time_of_day": "time of day and lighting"}
PLAN_ALANI = {"characters": "characters", "locations": "location", "objects": "props", "time_of_day": "time"}
DURAK = {"bir", "ile", "icin", "gibi", "kadar", "olan", "ve", "the", "and", "with", "from", "into", "that", "this", "ama", "daha"}
MAX_PLAN, MAX_HIKAYE, MAX_KARDES = 5, 4, 6

_TR_KATLA = str.maketrans("çğıöşüâîÇĞİÖŞÜ", "cgiosuaicgiosu")


def _kelimeler(*metinler: str) -> set[str]:
    """Anlamli (4+ harf) kucuk harfli, Turkce karakterleri sadelestirilmis sozcuk kumesi."""
    sade = " ".join(str(m or "") for m in metinler).translate(_TR_KATLA).lower()
    return {w for w in re.findall(r"[a-z0-9]{4,}", sade) if w not in DURAK}


def _kayit(cont: dict[str, Any], group: str, item_id: str) -> dict[str, Any]:
    k = (cont.get(group) or {}).get(item_id)
    return k if isinstance(k, dict) else {"description": str(k or "")}


def _okunur(yol: Path) -> str:
    return yol.read_text(encoding="utf-8", errors="replace") if yol.is_file() else ""


def baglam_topla(film: Path, cont: dict[str, Any], group: str, item_id: str) -> dict[str, Any]:
    """Kartin kimligi, plan satirlari, hikaye cumleleri, donem ve kardes kartlar."""
    kayit = _kayit(cont, group, item_id)
    etiket = str(kayit.get("tr") or "").split(",")[0]
    kardes_adlari = set().union(*[_kelimeler(k.replace("_", " "), str(_kayit(cont, group, k).get("tr") or "").split(",")[0])
                                  for k in cont.get(group) or {} if k != item_id] or [set()])
    adlar = (_kelimeler(item_id.replace("_", " "), etiket) - _kelimeler(*kardes_adlari)) or _kelimeler(item_id.replace("_", " "))
    planlar = []
    sl = json.loads(_okunur(film / "03_previz" / "shotlist.json") or "{}")
    alan = PLAN_ALANI[group]
    for s in sl.get("shots") or []:
        deger = s.get(alan)
        if item_id in ([deger] if isinstance(deger, str) else deger or []):
            satir = f"{s.get('purpose', s.get('id', ''))}: {s.get('action') or s.get('start_state') or ''}".strip(": ")
            planlar.append(satir[:200])
    metin = "\n".join(_okunur(film / "00_brief" / "anlatim.md").splitlines() + re.split(r"(?<=[.!?])\s+", _okunur(film / "02_senaryo" / "sinopsis.md")))
    hikaye = [c.strip()[:220] for c in metin.splitlines() if c.strip() and adlar & _kelimeler(c)][:MAX_HIKAYE]
    kardes = {k: str(_kayit(cont, group, k).get("description") or "")[:80] for k in (cont.get(group) or {}) if k != item_id}
    return {"planlar": planlar[:MAX_PLAN], "hikaye": hikaye, "donem": str(cont.get("donem") or "").strip(),
            "mevcut_en": str(kayit.get("description") or "").strip(), "etiket_tr": etiket.strip(),
            "kardesler": dict(list(kardes.items())[:MAX_KARDES])}


def kullanici_mesaji(group: str, item_id: str, b: dict[str, Any], uyari: str = "") -> str:
    satirlar = [f"ITEM: {item_id} ({ROL.get(group, group)}) | Turkish label: {b['etiket_tr'] or '-'}",
                f"CURRENT ENGLISH DESCRIPTION: {b['mevcut_en'] or '(empty)'}"]
    if b["donem"]:
        satirlar.append(f"FILM ERA: {b['donem']}")
    if b["planlar"]:
        satirlar.append("PLANS WHERE THIS ITEM APPEARS:\n- " + "\n- ".join(b["planlar"]))
    if b["hikaye"]:
        satirlar.append("STORY SENTENCES ABOUT THIS ITEM:\n- " + "\n- ".join(b["hikaye"]))
    if b["kardesler"]:
        satirlar.append("OTHER ITEMS IN THE SAME GROUP (do NOT describe these, stay clearly different from them):\n- "
                        + "\n- ".join(f"{k}: {v}" for k, v in b["kardesler"].items()))
    satirlar.append(f"Write the 3 suggestions for {item_id} ONLY.")
    return "\n\n".join(satirlar + ([uyari] if uyari else []))


def _govde(kelimeler: set[str]) -> set[str]:
    """Turkce ekleri tolere etmek icin ilk 5 harf (kalyon ~ kalyonu ~ kalyonun)."""
    return {w[:5] for w in kelimeler}


def _yabanci(cont: dict[str, Any], group: str, item_id: str, kendi: set[str]) -> set[str]:
    """Baska kartlarin kimlik (id) sozcukleri - bu kartin kendi sozcukleri. Turkce etiketler kullanilmaz: 'Osmanli' gibi sifatlar
    baska bir kartin etiketinde gecse de ortak dilin parcasidir."""
    adlar: set[str] = set()
    for g in ("characters", "locations", "objects", "time_of_day"):
        for k in cont.get(g) or {}:
            if (g, k) != (group, item_id):
                adlar |= _kelimeler(k.replace("_", " "))
    return _govde(adlar) - _govde(kendi)


def _alakali(oneri: dict[str, str], kimlik: set[str], anahtar: set[str], yabanci: set[str]) -> bool:
    """Baska bir kartin adini anmamali; ve ya bu kartin adini tasimali ya da tarif/plan sozcuklerinden en az ikisini kullanmali
    (tek ortak sozcuk 'black' gibi genel sifat olabilir ve hikaye anlarini gecirir)."""
    sozcuk = _kelimeler(oneri["title_tr"], oneri["desc_tr"], oneri["desc_en"])
    if _govde(sozcuk) & yabanci:
        return False
    return bool(kimlik & sozcuk) or len(anahtar & sozcuk) >= 2


def _temiz(ham: Any) -> list[dict[str, str]]:
    cikti = []
    for s in ham or []:
        if isinstance(s, dict) and all(str(s.get(k) or "").strip() for k in ("title_tr", "desc_tr", "desc_en")):
            cikti.append({k: str(s[k]).strip() for k in ("title_tr", "desc_tr", "desc_en")})
    return cikti


def oner(film: Path, cont: dict[str, Any], group: str, item_id: str, current_text: str,
         llm: Callable[[str, str, float], list[dict[str, str]]]) -> list[dict[str, str]]:
    """3 oneri doner. `llm(sistem, kullanici, sicaklik)` ham oneri listesi verir (hata: OSError/ValueError...)."""
    b = baglam_topla(film, cont, group, item_id)
    anahtar = _kelimeler(item_id.replace("_", " "), b["etiket_tr"], b["mevcut_en"], current_text)   # plan sozcukleri sahneyi anlatir, ogeyi degil
    kimlik = _kelimeler(item_id.replace("_", " "), b["etiket_tr"])
    kendi = anahtar | _kelimeler(str(_kayit(cont, group, item_id).get("tr") or ""), b["donem"])
    yabanci = _yabanci(cont, group, item_id, kendi)
    gecerli: list[dict[str, str]] = []
    for deneme in range(2):
        uyari = "" if deneme == 0 else (f"Your previous answer was about other subjects. Describe ONLY {item_id}: "
                                        f"{b['mevcut_en'] or b['etiket_tr']}. Do not mention other places, characters or scenes.")
        try:
            ham = _temiz(llm(SISTEM, kullanici_mesaji(group, item_id, b, uyari), 0.4 if deneme == 0 else 0.2))
        except (OSError, ValueError, KeyError, IndexError, TypeError, RuntimeError):
            break
        gecerli = [o for o in ham if _alakali(o, kimlik, anahtar, yabanci)]
        if len(gecerli) >= 3:
            break
    yedekler = yedek(group, item_id, current_text, b["mevcut_en"], _donem_kisa(b["donem"]))
    return (gecerli + yedekler)[:3]


def _donem_kisa(donem: str) -> str:
    """Donem anahtarinin ilk iki parcasi (cag + yer/donem), kostum ve genel ifadeler olmadan."""
    return ", ".join(p.strip() for p in donem.split(",")[:2] if p.strip())


def yedek(group: str, item_id: str, current_text: str, mevcut_en: str = "", donem: str = "") -> list[dict[str, str]]:
    """Model yoksa/alakasizsa: kartin KENDI tarifinden tureyen 3 oneri (genel hikaye anlari degil)."""
    label = item_id.replace("_", " ").strip() or "oge"
    base = current_text.strip()
    en_ad = ", ".join(p for p in (mevcut_en.strip().rstrip(".") or label, donem.strip()) if p)
    if group == "characters":
        return [
            {
                "title_tr": "Doğal Gerçekçi Portre",
                "desc_tr": f"{base or label}: belirgin yüz hatları, doğal doku, döneme uygun sade kıyafet ve dengeli duruş.",
                "desc_en": f"{en_ad}, natural realistic anatomy and build, distinctive weathered features, layered period-accurate clothing in worn natural fabrics, grounded posture and authentic skin details",
            },
            {
                "title_tr": "Yıpranmış Sinematik Detay",
                "desc_tr": f"{base or label}: ince doku izleri, rüzgâr ve zamanın yıprattığı yüzeyler, güçlü karakter ifadesi.",
                "desc_en": f"{en_ad}, cinematic lived-in details, subtle weathering and fine surface textures, focused natural expression, cohesive colour palette and true proportions",
            },
            {
                "title_tr": "Net Silüet ve Duruş",
                "desc_tr": f"{base or label}: uzaktan bile seçilen net gövde oranları, tutarlı renk blokları ve sade aksesuarlar.",
                "desc_en": f"{en_ad}, unmistakable clean physical proportions, restrained tonal palette, consistent hair or coat markings and grounded natural stance",
            },
        ]
    if group == "locations":
        return [
            {
                "title_tr": "Derinlikli Doğal Mekân",
                "desc_tr": f"{base or label}: ön, orta ve arka plan katmanları belirgin, gerçekçi malzeme ve doğal atmosfer.",
                "desc_en": f"{en_ad}, expansive cinematic environment with layered foreground and distant horizon, authentic weathered architectural or natural materials, realistic spatial depth",
            },
            {
                "title_tr": "Dokulu Sinematik Yüzeyler",
                "desc_tr": f"{base or label}: ıslak/mat yüzey dokuları, gerçekçi ölçek referansları ve sade mimari bütünlük.",
                "desc_en": f"{en_ad}, tactile authentic surfaces and weathered ground textures, cohesive period-accurate structures, grounded real-world scale without clutter",
            },
            {
                "title_tr": "Geniş Aksiyon Alanı",
                "desc_tr": f"{base or label}: kamera ve özne hareketine elverişli ferah yerleşim, net perspektif çizgileri.",
                "desc_en": f"{en_ad}, open unobstructed cinematic geography with clear leading lines, balanced architectural massing and natural environmental realism",
            },
        ]
    if group == "time_of_day":
        return [
            {
                "title_tr": "Doğal Yönlü Işık",
                "desc_tr": f"{base or label}: yumuşak yönlü ana ışık, gerçekçi gölge düşümü ve nötr renk sıcaklığı.",
                "desc_en": f"{en_ad}, directional natural key light with realistic shadow falloff, subtle atmospheric haze and neutral filmic colour balance",
            },
            {
                "title_tr": "Yüksek Kontrast Atmosfer",
                "desc_tr": f"{base or label}: dramatik ışık-gölge ayrımı, nemli yüzeylerde doğal yansımalar ve derin gökyüzü.",
                "desc_en": f"{en_ad}, dramatic moody atmospheric illumination, crisp specular highlights on textured surfaces, deep natural shadows and realistic sky tone",
            },
            {
                "title_tr": "Yumuşak Dağınık Gün/Gece",
                "desc_tr": f"{base or label}: sert parlama olmadan eşit dağılmış ortam ışığı, yumuşak geçişli tonlar.",
                "desc_en": f"{en_ad}, diffused overcast or ambient illumination, gentle tonal roll-off, subtle air perspective and clean neutral exposure",
            },
        ]
    return [
        {
            "title_tr": "Mühendislik Detaylı Ana Nesne",
            "desc_tr": f"{base or label}: gerçekçi malzeme, oran, birleşim yerleri ve yıpranma izleriyle tam görsel şartname.",
            "desc_en": f"{en_ad}, finely detailed hero object with accurate real-world proportions, authentic wood or metal craftsmanship, subtle wear and clean structural geometry",
        },
        {
            "title_tr": "Yakın Plan Doku Odaklı",
            "desc_tr": f"{base or label}: yakın çekimde bozulmayan yüzey dokusu, net kenar işçiliği ve gerçekçi renk tonu.",
            "desc_en": f"{en_ad}, tactile close-up-ready surface finishes, realistic fasteners and seams, muted natural patina and physically grounded form",
        },
        {
            "title_tr": "Sade ve Tutarlı Form",
            "desc_tr": f"{base or label}: her açıdan tutarlı kalan temiz yapısal hatlar, abartısız renk ve sahne dışı sade tasarım.",
            "desc_en": f"{en_ad}, clean symmetrical structural lines, consistent material palette across all viewing angles, realistic scale and zero extraneous scene clutter",
        },
    ]

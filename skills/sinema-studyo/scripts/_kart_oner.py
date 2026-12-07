"""'AI ile Oner': bir sureklilik kartinin (karakter, mekan, nesne, gunun saati) KENDISINE ozel en cok 3 tarif onerisi.

Her sekme kendi isine gore calisir (`_kart_profil`): kanit senaryo sahnelerinden (senaryo.json), plan satirlarindan
ve hikaye cumlelerinden toplanir; model yalniz grubun kisa alanlarini doldurur, Ingilizce tarif alanlardan kodla birlesir.
Tarif Motoru v2 (06.12.2026): `characters` grubunda 13 alanli Karakter Kimlik Kilidi semasi, altin ornek few-shot ve
`_tarif_denetim.denetle(...)` belirlenimci oz-denetimi uygulanir; duserse modele bir kez Ingilizce geri bildirimle
tekrar sorulur, yine duserse elenir ve neden dondurulur."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

import _bulut_kullanim
import _kart_profil as profil
import _look_dna
import _mekan_denetim
import _sureklilik
import _sureklilik_kalite
import _tarif_denetim
import _yorumcu

Llm = Callable[[str, str, float, dict[str, Any]], list[dict[str, Any]]]

GRUPLAR = _sureklilik.GRUPLAR
MAX_TOKEN = 3200          # 3 secenek x (baslik + tur + 12 gorsel alan, her biri Ingilizce + Turkce)
ZAMAN_ASIMI_SN = 90       # ilk cagri dil modelini yukler (~1 dk)

PLAN_ALANI = {"characters": "characters", "locations": "location", "objects": "props", "time_of_day": "time"}
# senaryo.json sahnesinde her grubun alani ve istemde gorunen adi
SAHNE_ALANI = {"locations": ("mekan", "location"), "time_of_day": ("saat", "time"),
               "characters": ("karakterler", "characters"), "objects": ("nesneler", "objects")}
DURAK = {"bir", "ile", "icin", "gibi", "kadar", "olan", "ve", "the", "and", "with", "from", "into", "that", "this", "ama", "daha"}
MAX_PLAN, MAX_HIKAYE, MAX_KARDES, MAX_SAHNE, MAX_ONERI = 5, 4, 6, 6, 3
MAX_AD_SOZCUK = 4      # daha uzun etiket bir ad degil cumledir
MIN_KISI_ADI_SOZCUK = 2   # karakterde tek sozcuk unvandir ('Kaptan'): ad kimlikten turetilir
SICAKLIKLAR = (0.5, 0.8, 0.9)
GEMI_ADLARI = ("ship", "vessel", "hull", "warship", "galleon", "boat")      # plakada gemi anilmaz (bagli nesne gemiyse)
GEMI_KOKLERI_TR = ("gemi", "kalyon", "tekne")
GIYSI = re.compile(r"\b(cloth\w*|wear\w*|dress\w*|robe\w*|cloak\w*|shroud\w*|armou?r\w*|coat|kaftan|caftan|uniform\w*|tunic\w*|"
                   r"giy\w*|giysi\w*|kiyafet\w*|kıyafet\w*|zirh\w*|zırh\w*|pelerin\w*|kefen\w*|aba\w*|kaftan\w*)\b", re.IGNORECASE)
BOS_SOZCUK = re.compile(r"\b(shapes?|units?|items?|objects?|things?|elements?)\b", re.IGNORECASE)
_ISIK_SIZINTI_RE = re.compile(
    r"\b(buildings?|architecture|architectural|towers?|houses?|towns?|villages?|city|cities|skyline|landscape|"
    r"streets?|alleys?|alleyways?|shipyards?|harbou?rs?|wharfs?|wharves|cabins?|decks?|ships?|galleons?|"
    r"moon\s+disc|full\s+moon\s+disc|visible\s+moon|bina\w*|kule\w*|kasaba\w*|sehir\w*|sokak\w*|ay\s+disk\w*|"
    r"koy(?:ler\w*|de|den|e)?(?=\s|$|[.,;]))\b",
    re.IGNORECASE,
)


def _isik_temiz(ham: dict[str, Any]) -> bool:
    """time_of_day karti yalniz isik/renk/kontrast/hava tasir; bina/mekan/peyzaj/ay diski sizintisini reddeder."""
    birlesik = " ".join(str(v) for k, v in ham.items() if k != "title_tr").translate(_TR_KATLA).lower()
    return not bool(_ISIK_SIZINTI_RE.search(birlesik))
LLM_HATALARI = (OSError, ValueError, KeyError, IndexError, TypeError, RuntimeError)

_TR_KATLA = str.maketrans("çğıöşüâîÇĞİÖŞÜ", "cgiosuaicgiosu")


def _kelimeler(*metinler: str) -> set[str]:
    """Anlamli (4+ harf) kucuk harfli, Turkce karakterleri sadelestirilmis sozcuk kumesi."""
    sade = " ".join(str(m or "") for m in metinler).translate(_TR_KATLA).lower()
    return {w for w in re.findall(r"[a-z0-9]{4,}", sade) if w not in DURAK}


def _govde(kelimeler: set[str]) -> set[str]:
    """Turkce ekleri tolere etmek icin ilk 5 harf (kalyon ~ kalyonu ~ kalyonun)."""
    return {w[:5] for w in kelimeler}


def _kayit(cont: dict[str, Any], group: str, item_id: str) -> dict[str, Any]:
    k = (cont.get(group) or {}).get(item_id)
    return k if isinstance(k, dict) else {"description": str(k or "")}


def _etiket(cont: dict[str, Any], group: str, item_id: str) -> str:
    return str(_kayit(cont, group, item_id).get("tr") or "").split(",")[0].strip()


def _okunur(yol: Path) -> str:
    return yol.read_text(encoding="utf-8", errors="replace") if yol.is_file() else ""


def _json(yol: Path) -> dict[str, Any]:
    try:
        veri = json.loads(_okunur(yol) or "{}")
    except ValueError:
        return {}
    return veri if isinstance(veri, dict) else {}


def _liste(deger: Any) -> list[str]:
    return [deger] if isinstance(deger, str) else [str(d) for d in deger or []]


def _sahne_satiri(sahne: dict[str, Any], group: str) -> str:
    """Bir senaryo sahnesinin bu kart icin kaniti: diger gruplardaki baglari, olay, replik ve ortam."""
    baglar = [f"{ad}: {', '.join(_liste(sahne.get(alan)))}" for g, (alan, ad) in SAHNE_ALANI.items()
              if g != group and _liste(sahne.get(alan))]
    satir = f"{sahne.get('id', '')} [{' · '.join(baglar)}] {str(sahne.get('olay') or sahne.get('ozet') or '').strip()[:180]}"
    replik = "; ".join(str(r)[:90] for r in (sahne.get("replik") or [])[:2])
    ortam = str((sahne.get("ses") or {}).get("ortam") or "").strip()
    return satir + (f" | lines: {replik}" if replik else "") + (f" | ambience: {ortam}" if ortam else "")


def _sahneler(film: Path, group: str, item_id: str) -> list[str]:
    alan = SAHNE_ALANI[group][0]
    sahneler = _json(film / "02_senaryo" / "senaryo.json").get("sahneler") or []
    return [_sahne_satiri(s, group) for s in sahneler if isinstance(s, dict) and item_id in _liste(s.get(alan))][:MAX_SAHNE]


def _bagli_nesneler(film: Path, item_id: str) -> list[str]:
    """Bir mekanin sahnelerine ve planlarina bagli nesne kimlikleri (plaka bostur: bunlar tarifte anilmaz)."""
    sahneler = _json(film / "02_senaryo" / "senaryo.json").get("sahneler") or []
    planlar = _json(film / "03_previz" / "shotlist.json").get("shots") or []
    idler = [n for s in sahneler if isinstance(s, dict) and item_id in _liste(s.get("mekan")) for n in _liste(s.get("nesneler"))]
    idler += [n for s in planlar if isinstance(s, dict) and item_id in _liste(s.get("location")) for n in _liste(s.get("props"))]
    return list(dict.fromkeys(idler))


def _yasak_adlar(cont: dict[str, Any], nesneler: list[str]) -> tuple[list[str], list[str]]:
    """(Ingilizce adlar, Turkce kokler): her bagli nesnenin ana adi (kimligin son sozcugu); gemi ise es anlamlilari da."""
    en: list[str] = []
    tr: list[str] = []
    for oid in nesneler:
        ana = [w for w in oid.split("_") if len(w) >= 3][-1:]
        gemi = _sureklilik.gemi_mi(oid.replace("_", " "), _kayit(cont, "objects", oid).get("description"))
        en += [*ana, *(GEMI_ADLARI if gemi else ())]
        tr += GEMI_KOKLERI_TR if gemi else ()
    return list(dict.fromkeys(en)), list(dict.fromkeys(tr))


def _plaka_temiz(ham: dict[str, Any], yasak_en: list[str], yasak_tr: list[str]) -> bool:
    """Mekan plakasi tarifinde bagli nesnenin adi gecmiyor mu? ('shipyard' serbest: sozcuk sinirina bakilir.)"""
    ingilizce = " ".join(str(v) for k, v in ham.items() if k != "title_tr" and not k.endswith("_tr")).lower()
    turkce = " ".join(str(v) for k, v in ham.items() if k == "title_tr" or k.endswith("_tr")).translate(_TR_KATLA).lower()
    if yasak_en and re.search(r"\b(?:" + "|".join(re.escape(w.rstrip("s")) for w in yasak_en) + r")(?:s|es)?\b", ingilizce):
        return False
    return not (yasak_tr and re.search(r"\b(?:" + "|".join(yasak_tr) + r")\w*", turkce))


def _look_dna_yasaklari(film: Path) -> list[str]:
    try:
        dna = _look_dna.yukle(film) or {}
    except Exception:  # noqa: BLE001
        return []
    ham = dna.get("yasakli_terimler") if isinstance(dna, dict) else None
    return [str(x).strip() for x in ham if str(x).strip()] if isinstance(ham, list) else []


def _mekan_atmosfer_baglami(film: Path, cont: dict[str, Any], item_id: str) -> str:
    """Mekan onerisi icin brief + continuity (look/capture_lock/grade_lock/time_of_day) + Look DNA atmosfer ozeti."""
    parcalar: list[str] = []
    brief = _okunur(film / "00_brief" / "brief.md")
    for satir in brief.splitlines():
        s = satir.strip()
        low = s.translate(_TR_KATLA).lower()
        if any(k in low for k in ("ton", "duygu", "atmosfer", "isik", "gece", "sis", "karanlik", "chiaroscuro", "stil", "goruntu", "amac")):
            parcalar.append(s[:180])
    for k in ("capture_lock", "grade_lock", "look"):
        val = cont.get(k)
        if isinstance(val, str) and val.strip():
            parcalar.append(val.strip()[:180])
    try:
        dna_p = _look_dna.dna_prompt_parca(film)
        if dna_p:
            parcalar.append(dna_p[:200])
    except Exception:  # noqa: BLE001
        pass
    saatler = cont.get("time_of_day") if isinstance(cont.get("time_of_day"), dict) else {}
    bagli_saatler: list[str] = []
    for sc in _json(film / "02_senaryo" / "senaryo.json").get("sahneler") or []:
        if isinstance(sc, dict) and item_id in _liste(sc.get("mekan")) and sc.get("saat") in saatler:
            bagli_saatler.append(str(sc["saat"]))
    for pl in _json(film / "03_previz" / "shotlist.json").get("shots") or []:
        if isinstance(pl, dict) and item_id in _liste(pl.get("location")) and pl.get("time") in saatler:
            bagli_saatler.append(str(pl["time"]))
    hedef_saatler = list(dict.fromkeys(bagli_saatler)) or list(saatler)[:3]
    for tid in hedef_saatler:
        k = _kayit(cont, "time_of_day", tid)
        tarif = str(k.get("description") or "").strip()
        if tarif:
            parcalar.append(f"{tid}: {tarif[:140]}")
    return " | ".join(dict.fromkeys(p for p in parcalar if p))[:700]


def baglam_topla(film: Path, cont: dict[str, Any], group: str, item_id: str) -> dict[str, Any]:
    """Kartin kimligi, senaryo sahneleri, plan satirlari, hikaye cumleleri, donem, Look DNA yasaklari ve kardes kartlar."""
    kayit = _kayit(cont, group, item_id)
    etiket = _etiket(cont, group, item_id)
    kardes_idleri = [k for k in cont.get(group) or {} if k != item_id]
    kardes_adlari = set().union(*[_kelimeler(k.replace("_", " "), _etiket(cont, group, k)) for k in kardes_idleri] or [set()])
    adlar = (_kelimeler(item_id.replace("_", " "), etiket) - kardes_adlari) or _kelimeler(item_id.replace("_", " "))
    alan = PLAN_ALANI[group]
    planlar = [f"{s.get('purpose', s.get('id', ''))}: {s.get('action') or s.get('start_state') or ''}".strip(": ")[:200]
               for s in _json(film / "03_previz" / "shotlist.json").get("shots") or [] if item_id in _liste(s.get(alan))]
    metin = _okunur(film / "00_brief" / "anlatim.md").splitlines() + re.split(r"(?<=[.!?])\s+", _okunur(film / "02_senaryo" / "sinopsis.md"))
    hikaye = [c.strip()[:220] for c in metin if c.strip() and adlar & _kelimeler(c)][:MAX_HIKAYE]
    kardes = {k: str(_kayit(cont, group, k).get("description") or "")[:80] for k in kardes_idleri[:MAX_KARDES]}
    kardes_kartlar = {k: (cont.get(group) or {}).get(k) for k in kardes_idleri}
    return {"sahneler": _sahneler(film, group, item_id), "planlar": planlar[:MAX_PLAN], "hikaye": hikaye,
            "donem": str(cont.get("donem") or "").strip(), "mevcut_en": str(kayit.get("description") or "").strip(),
            "etiket_tr": etiket, "tur": str(kayit.get("tur") or "").strip(), "kardesler": kardes,
            "kardes_kartlar": kardes_kartlar,
            "mevcut_alanlar": profil.karakter_alanlari(kayit) if group == "characters" else {},
            "yasakli_terimler": _look_dna_yasaklari(film) if group == "characters" else [],
            "mekan_kartlari": (cont.get("locations") or {}) if group == "characters" else {},
            "atmosfer_baglam": _mekan_atmosfer_baglami(film, cont, item_id) if group == "locations" else "",
            "kayitli": str(kayit.get("kayitli") or "").strip(),
            "yasak_adlar": _yasak_adlar(cont, _bagli_nesneler(film, item_id)) if group == "locations" else ([], [])}


def kullanici_mesaji(group: str, item_id: str, b: dict[str, Any], uyari: str = "") -> str:
    tur = f" | kind: {b['tur']}" if b.get("tur") else ""
    satirlar = [f"ITEM: {item_id} ({profil.profil(group).rol}){tur} | Turkish label: {b['etiket_tr'] or '-'}",
                f"CURRENT ENGLISH DESCRIPTION: {b['mevcut_en'] or '(empty)'}"]
    if b.get("kayitli"):
        satirlar.append(f"SAVED CARD (facts the director already approved; keep every one and never contradict them): {b['kayitli']}")
    if b["donem"]:
        satirlar.append(f"FILM ERA (clothing, architecture and objects must belong to this era): {b['donem']}")
        if group == "characters":
            kiyafet_kural = _tarif_denetim.donem_kiyafet_yonergesi(b["donem"])
            if kiyafet_kural:
                satirlar.append(f"PERIOD COSTUME LAYER (MANDATORY): {kiyafet_kural}")
    if group == "characters" and b.get("yasakli_terimler"):
        satirlar.append("FORBIDDEN TERMS (never use in any field): " + ", ".join(b["yasakli_terimler"]))
    for baslik, anahtar in (("SCREENPLAY SCENES LINKED TO THIS ITEM", "sahneler"), ("PLANS WHERE THIS ITEM APPEARS", "planlar"),
                            ("STORY SENTENCES ABOUT THIS ITEM", "hikaye")):
        if b.get(anahtar):
            satirlar.append(f"{baslik}:\n- " + "\n- ".join(b[anahtar]))
    if b["kardesler"]:
        satirlar.append("OTHER ITEMS IN THE SAME GROUP (do NOT describe or name these):\n- "
                        + "\n- ".join(f"{k}: {v}" for k, v in b["kardesler"].items()))
    if b.get("yasak_adlar") and b["yasak_adlar"][0]:
        satirlar.append("DO NOT NAME these in any field, in English or Turkish (the plate is empty; describe space by size only): "
                        + ", ".join(b["yasak_adlar"][0]))
    if group == "locations":
        if b.get("atmosfer_baglam"):
            satirlar.append(
                "TIME AND LIGHTING MOOD (match the film's brief, look lock and scene time_of_day; "
                f"in night/fog/chiaroscuro stories NEVER write sunny daylight or bright blue skies): {b['atmosfer_baglam']}"
            )
        satirlar.append(
            "LOCATION FIDELITY: Keep exact proper place names from the source (e.g. Halic = Golden Horn, NEVER replace with "
            "Bosphorus or Sea of Marmara; keep Kasimpasa exact) and preserve historic Ottoman domes and minarets whenever "
            "the source/era names Ottoman Istanbul or Galata skyline, plus the exact physical setting (wet waterfront quay vs dry-dock)."
        )
    satirlar.append(f"Write the 3 alternative designs for {item_id} ONLY. Fill every field.")
    return "\n\n".join(satirlar + ([uyari] if uyari else []))


def _yabanci(cont: dict[str, Any], group: str, item_id: str, donem: str) -> list[set[str]]:
    """Ayni gruptaki her kardes kartin ad govdeleri (kart basina bir kume). Kimlikteki sozcukler cogu kez genel sifattir
    ('black_crow_rats', 'heavy_manuscript'): kardes ancak adinin TUM sozcukleri gecerse anilmis sayilir. Karakterde kisa
    Turkce etiket de addir ('Suleyman Reis'); mekan ve nesnede etiket aciklamadir, ad sayilmaz. Kartin kendi adinda, etiketinde
    ya da donemde gecen, ya da kendi sozcukleriyle ic ice olan ('night' ~ 'midnight') sozcukler disarida kalir."""
    kendi = _kelimeler(item_id.replace("_", " "), _etiket(cont, group, item_id), donem)

    def govdeler(metin: str) -> set[str]:
        return _govde({w for w in _kelimeler(metin) if not any(w in o or o in w for o in kendi)})

    adlar: list[set[str]] = []
    for k in cont.get(group) or {}:
        if k == item_id:
            continue
        etiket = _etiket(cont, group, k)
        kisa_etiket = etiket if group == "characters" and 0 < len(etiket.split()) <= MAX_AD_SOZCUK else ""
        adlar = [*adlar, *(g for g in (govdeler(k.replace("_", " ")), govdeler(kisa_etiket)) if g)]
    return adlar


def _uygun(ham: dict[str, Any], derlenen: dict[str, Any], yabanci: list[set[str]], sayilar: set[str]) -> bool:
    """Kardes kartin adini anmamali; kartin mevcut tarifindeki sayilar (58 top gibi) tarifte korunmali."""
    govdeler = _govde(_kelimeler(*(str(v) for v in ham.values())))
    if any(ad <= govdeler for ad in yabanci):
        return False
    return sayilar <= set(re.findall(r"\d+", derlenen["desc_en"]))


def _parca_sayilari(tarif: str, donem: str) -> set[str]:
    """Tarifteki parca adetleri (58 top). Sira sayilari ('17th') ve donemde gecen sayilar (yil, yuzyil) adet degildir."""
    return set(re.findall(r"\b\d+\b", tarif)) - set(re.findall(r"\d+", donem))


def _anahtar(oneri: dict[str, Any]) -> str:
    return re.sub(r"\W+", " ", str(oneri["desc_en"]).lower()).strip()


def _donem_kisa(donem: str) -> str:
    """Donem anahtarinin ilk iki parcasi (cag + yer/donem), kostum ve genel ifadeler olmadan."""
    return ", ".join(p.strip() for p in donem.split(",")[:2] if p.strip())


def tek_oneri(item_id: str, current_text: str, b: dict[str, Any]) -> dict[str, str]:
    """Model gecerli secenek veremediginde: uydurma yok, yalniz kartin mevcut tarifi ve (yoksa) donem."""
    ad = item_id.replace("_", " ").strip() or "oge"
    temel = b["mevcut_en"].rstrip(". ") or ad
    donem = _donem_kisa(b["donem"])
    ilk = donem.split(",")[0].strip().lower()
    en = temel if not donem or (ilk and ilk in temel.lower()) else f"{temel}, {donem}"
    return {"title_tr": "Mevcut tarif (model öneri veremedi)",
            "desc_tr": current_text.strip() or str(b.get("etiket_tam") or b["etiket_tr"] or ad), "desc_en": en}


def _ad(group: str, item_id: str, etiket: str) -> str:
    """Karta uygulanan Turkce metnin basindaki ad. Karakter her zaman adla baslar (etiket ad degilse kimlikten);
    mekan, nesne ve saatte yalniz kisa etiket addir, yoksa metin dogrudan gorsel alanlarla baslar."""
    sozcuk = len(etiket.split())
    if group == "characters":
        return etiket if MIN_KISI_ADI_SOZCUK <= sozcuk <= MAX_AD_SOZCUK else item_id.replace("_", " ").title()
    return etiket if 0 < sozcuk <= MAX_AD_SOZCUK else ""


def _karakter_onerilen(alanlar: dict[str, str], mevcut_alanlar: dict[str, str]) -> list[str]:
    """Kart onerisinde doldurulan (ve mevcut kayitta olmayan) 12 gorsel alan anahtarlari."""
    return [
        a for a in profil.KARAKTER_GORSEL_ALANLARI
        if str(alanlar.get(a) or "").strip().lower() not in profil.BOS_DEGERLER
        and not str(mevcut_alanlar.get(a) or "").strip()
    ]


def _tasarla(film: Path, cont: dict[str, Any], group: str, item_id: str, llm: Llm | None, adet: int,
             current_text: str = "") -> tuple[list[dict[str, Any]], dict[str, Any], bool, str]:
    """(gecerli tasarimlar, baglam, model_hatasi, son_neden).
    `characters` grubunda her aday `_tarif_denetim.denetle(...)` ile denetlenir; duserse modele BIR KEZ Ingilizce
    geri bildirimle tekrar sorulur, yine duserse elenir ve neden dondurulur."""
    b = {**baglam_topla(film, cont, group, item_id), "etiket_tam": str(_kayit(cont, group, item_id).get("tr") or "").strip()}
    yabanci = _yabanci(cont, group, item_id, b["donem"])
    sayilar = _parca_sayilari(b["mevcut_en"], b["donem"]) if group == "objects" else set()
    hayvan = group == "characters" and b["tur"] == "hayvan"
    # Yaratikta giysi yalniz kartin tarifi anarsa: model kiyafet alanina 'vapor form' gibi uydurma yazar, tarife girmez.
    giysisiz_yaratik = (group == "characters" and b["tur"] == "yaratik"
                        and not GIYSI.search(" ".join((b["mevcut_en"], b["kayitli"], b["etiket_tam"], current_text))))
    atla = frozenset({"kiyafet"}) if giysisiz_yaratik else frozenset()
    yasak_en, yasak_tr = b["yasak_adlar"]
    sistem, sema = profil.sistem(group), profil.sema(group)
    ad = _ad(group, item_id, b["etiket_tr"])
    cagir = llm or (lambda *a: yerel_llm(*a))        # cagri aninda bakilir: testler `yerel_llm`i degistirebilir
    kabul: list[dict[str, Any]] = []
    denetim_geri_bildirim = ""
    son_neden = ""
    denetim_tekrar = 0

    for deneme, sicaklik in enumerate(SICAKLIKLAR):
        if deneme == 0:
            uyari = ""
        elif group == "characters" and denetim_geri_bildirim:
            uyari = denetim_geri_bildirim + (
                f"\nAlready accepted (write clearly DIFFERENT designs): {'; '.join(o['title_tr'] for o in kabul)}."
                if kabul else ""
            )
        else:
            uyari = (
                "Your previous answer had empty fields, Turkish text in an English field, repeated itself, changed a number or "
                "named another item. Plain fields are ENGLISH ONLY, `_tr` fields are Turkish. "
                "Fill EVERY field with a concrete visual phrase about this item only. "
                + (f"Already accepted (write clearly DIFFERENT designs): {'; '.join(o['title_tr'] for o in kabul)}." if kabul else "")
            )
        try:
            ham_liste = cagir(sistem, kullanici_mesaji(group, item_id, b, uyari), sicaklik, sema)
        except LLM_HATALARI:
            return kabul[:adet], b, True, "Dil modeline ulaşılamadı; öneri üretilemedi."

        gorulen = {_anahtar(o) for o in kabul}
        tur_kabul = 0
        tur_geri_bildirim: list[str] = []
        tur_nedenler: list[str] = []

        for ham in ham_liste or []:
            if group == "characters":
                derlenen = profil.derle(group, ham, atla)
                if not derlenen:
                    if isinstance(ham, dict):
                        esnek = profil.derle_karakter(ham, atla=atla, varsayilan_tur=b["tur"], baslik_gerekli=False, esnek=True)
                        if esnek:
                            d_esnek = _tarif_denetim.denetle(
                                esnek, tur=b["tur"] or esnek["tur"], donem=b["donem"],
                                yasakli_terimler=b["yasakli_terimler"], mekan_kartlari=b["mekan_kartlari"],
                                kardes_kartlar=b["kardes_kartlar"], kaynak_tarif=b["mevcut_en"],
                                item_id=item_id, etiket_tr=b["etiket_tr"], desc_tr=esnek["desc_tr"],
                                tr_tutarlilik=False,
                            )
                            if d_esnek["geri_bildirim_en"]:
                                tur_geri_bildirim.append(d_esnek["geri_bildirim_en"])
                            if d_esnek["neden_tr"]:
                                tur_nedenler.append(d_esnek["neden_tr"])
                            else:
                                tur_nedenler.append("Eksik veya geçersiz karakter alanı")
                    continue

                if _anahtar(derlenen) in gorulen:
                    continue

                etkin_tur = b["tur"] if b["tur"] in profil.KARAKTER_TURLERI else derlenen["tur"]
                desc_tr = ", ".join(p for p in (ad, derlenen["desc_tr"]) if p)
                denetim = _tarif_denetim.denetle(
                    derlenen, tur=etkin_tur, donem=b["donem"],
                    yasakli_terimler=b["yasakli_terimler"], mekan_kartlari=b["mekan_kartlari"],
                    kardes_kartlar=b["kardes_kartlar"], kaynak_tarif=b["mevcut_en"],
                    kaynak_baglam=" ".join(b.get("hikaye") or []),
                    item_id=item_id, etiket_tr=b["etiket_tr"], desc_tr=desc_tr,
                    tr_tutarlilik=False,
                )
                if not denetim["gecti"]:
                    tur_geri_bildirim.append(denetim["geri_bildirim_en"])
                    tur_nedenler.append(denetim["neden_tr"])
                    continue
                if not _uygun(ham, derlenen, yabanci, set()):
                    tur_geri_bildirim.append(
                        "Self-check failed. Fix every issue below and return the complete valid JSON again:\n"
                        "- Do not name other characters in this card. Describe ONLY this character."
                    )
                    tur_nedenler.append("Başka bir karakterin adı geçti")
                    continue

                kayit_oneri = {
                    **derlenen,
                    "tur": etkin_tur,
                    "desc_tr": desc_tr,
                    "onerilen_alanlar": _karakter_onerilen(derlenen["alanlar"], b.get("mevcut_alanlar") or {}),
                    "ayiklanan": [],
                }
                kabul = [*kabul, kayit_oneri]
                gorulen = gorulen | {_anahtar(derlenen)}
                tur_kabul += 1
                continue

            if group == "locations" and isinstance(ham, dict):
                kimlik_mekan = " ".join(
                    p for p in (
                        b["etiket_tr"],
                        b.get("etiket_tam") or "",
                        current_text,
                    ) if p
                )
                bagli_mekan = " ".join(p for p in (*b["sahneler"], *b["planlar"]) if p)
                film_mekan = " ".join(p for p in (b.get("atmosfer_baglam") or "", *b["hikaye"]) if p)
                ham, _ = _mekan_denetim.ham_mekan_duzelt(
                    ham,
                    kimlik_metni=kimlik_mekan,
                    bagli_metin=bagli_mekan,
                    film_metni=film_mekan,
                    donem=b.get("donem") or "",
                    loc_id=item_id,
                )
            derlenen = profil.derle(group, ham, atla)
            if group == "locations" and isinstance(ham, dict) and not _plaka_temiz(ham, yasak_en, yasak_tr):
                continue
            if group == "time_of_day" and isinstance(ham, dict) and not _isik_temiz(ham):
                continue
            if group == "objects" and isinstance(ham, dict) and BOS_SOZCUK.search(f"{ham.get('bicim', '')} {ham.get('parcalar', '')}"):
                continue
            if not derlenen or not _uygun(ham, derlenen, yabanci, sayilar) or _anahtar(derlenen) in gorulen:
                continue
            if group == "objects" and _sureklilik_kalite.tarihsel_donem_mi(b["donem"]):
                kaynak_obj = f"{b['mevcut_en']} {b['kayitli']} {current_text}"
                if not _sureklilik_kalite.acik_modern_cihaz_geciyor_mu(kaynak_obj):
                    if (_sureklilik_kalite.modern_nesne_mi(item_id, derlenen["desc_en"], derlenen["desc_tr"])
                            or _tarif_denetim._MODERN_RE.search(derlenen["desc_en"])):
                        continue
            if hayvan and _sureklilik.HAYVANA_YASAK.search(derlenen["desc_en"]):
                continue
            kabul = [*kabul, {**derlenen, "desc_tr": ", ".join(p for p in (ad, derlenen["desc_tr"]) if p)}]
            gorulen = gorulen | {_anahtar(derlenen)}
            tur_kabul += 1

        if tur_nedenler:
            son_neden = tur_nedenler[0]
        if len(kabul) >= adet:
            break
        if group == "characters":
            if tur_geri_bildirim:
                denetim_geri_bildirim = tur_geri_bildirim[0]
                if denetim_tekrar >= 1 and tur_kabul == 0:
                    break
                denetim_tekrar += 1
            else:
                denetim_geri_bildirim = ""

    return kabul[:adet], b, False, son_neden


def tasarimlar(film: Path, cont: dict[str, Any], group: str, item_id: str, current_text: str = "",
               llm: Llm | None = None, adet: int = MAX_ONERI) -> list[dict[str, Any]]:
    """Yalniz GECERLI tasarimlar (bos olabilir; yedek uydurulmaz). `llm` verilmezse hikaye dil modeli kullanilir."""
    with _bulut_kullanim.film_baglami(film):
        return _tasarla(film, cont, group, item_id, llm, adet, current_text)[0]


def oner_sonuc(film: Path, cont: dict[str, Any], group: str, item_id: str, current_text: str,
               llm: Llm | None = None) -> tuple[list[dict[str, Any]], str]:
    """(oneriler, neden). `characters` grubunda tum adaylar oz-denetimden elenirse bos liste + Turkce neden doner;
    diger gruplarda mevcut tek_oneri yedegi korunur."""
    with _bulut_kullanim.film_baglami(film):
        kabul, b, model_hatasi, son_neden = _tasarla(film, cont, group, item_id, llm, MAX_ONERI, current_text)
    if kabul:
        return kabul, ""
    if group == "characters":
        if son_neden:
            return [], son_neden
        if model_hatasi:
            return [], "Dil modeline ulaşılamadı; karakter önerisi üretilemedi."
        return [], "Öz-denetimden geçen geçerli karakter önerisi üretilemedi."
    return [tek_oneri(item_id, current_text, b)], ""


def oner(film: Path, cont: dict[str, Any], group: str, item_id: str, current_text: str,
         llm: Llm | None = None) -> list[dict[str, Any]]:
    """'AI ile Oner': en cok 3 tasarim; hic gecerli tasarim yoksa yalniz "mevcut tarif + donem" tek onerisi."""
    with _bulut_kullanim.film_baglami(film):
        kabul, b, _, _ = _tasarla(film, cont, group, item_id, llm, MAX_ONERI, current_text)
    return kabul or [tek_oneri(item_id, current_text, b)]


def yerel_llm(sistem: str, kullanici: str, sicaklik: float, sema: dict[str, Any],
              gonder: Callable[..., Any] | None = None) -> list[dict[str, Any]]:
    """Hikaye dil modeline (BYOK veya yerel MLX-Serve) grubun kendi semasiyla sorar; ham secenek listesini dondurur."""
    govde = {
        "model": _yorumcu.hikaye_modeli(), "temperature": sicaklik, "max_tokens": MAX_TOKEN,
        "messages": [{"role": "system", "content": sistem}, {"role": "user", "content": kullanici}],
        "response_format": {"type": "json_schema", "json_schema": {"name": "kart_tasarimlari", "strict": True, "schema": sema}},
    }
    if gonder is not None:
        raw = gonder("/v1/chat/completions", govde, timeout=ZAMAN_ASIMI_SN)
    else:
        raw = _yorumcu.hikaye_sohbet(govde, timeout=ZAMAN_ASIMI_SN)
    return json.loads(raw["choices"][0]["message"]["content"]).get("suggestions") or []


def _kayitli_ozet(kayitli: dict[str, Any], group: str, oid: str) -> str:
    """Filmin kayitli surekliligindeki ayni kartin Ingilizce + Turkce tarifi (yoksa bos)."""
    if oid not in (kayitli.get(group) or {}):
        return ""
    kayit = _kayit(kayitli, group, oid)
    return " | ".join(p for p in (str(kayit.get("description") or "").strip()[:300], str(kayit.get("tr") or "").strip()[:300]) if p)


def _taslak_sureklilik(oneri: dict[str, Any], kayitli: dict[str, Any]) -> dict[str, Any]:
    """"Brief'ten oner" taslagini (id -> tarif) baglam toplayicinin bekledigi sureklilik bicimine cevirir. Ayni kimlikle
    kayitli bir kart varsa onun tarifi kanit olarak eklenir: taslak yonetmenin onayladigi gercekle celismesin."""
    turler = {"characters": oneri.get("karakter_turleri") or {}, "objects": oneri.get("nesne_turleri") or {}}
    etiketler = oneri.get("tr_etiketler") or {}
    return {"donem": str(oneri.get("donem") or ""),
            **{g: {oid: {"description": str(tarif), "tr": str((etiketler.get(g) or {}).get(oid) or ""),
                         "tur": str((turler.get(g) or {}).get(oid) or ""), "kayitli": _kayitli_ozet(kayitli, g, oid)}
                   for oid, tarif in (oneri.get(g) or {}).items()} for g in GRUPLAR}}


def toplu_zenginlestir(film: Path, oneri: dict[str, Any], llm: Llm | None = None) -> tuple[dict[str, Any], list[str]]:
    """"Brief'ten oner" taslagindaki her karti kendi sekme profiliyle ve senaryo kanitiyla zenginlestirir.
    (yeni_oneri, uyarilar) doner; girdiyi degistirmez, hicbir sey kaydetmez. Gecerli tasarim cikmayan kart kisa tarifiyle
    kalir ve uyarilir; dil modeline ulasilamazsa ilk hatada durur (kalan kartlar kisa tarifle kalir)."""
    cont = _taslak_sureklilik(oneri, _json(Path(film) / "continuity.json"))
    tarifler = {g: dict(oneri.get(g) or {}) for g in GRUPLAR}
    etiketler = {g: dict((oneri.get("tr_etiketler") or {}).get(g) or {}) for g in GRUPLAR}
    uyarilar: list[str] = []
    with _bulut_kullanim.film_baglami(film):
        for g in GRUPLAR:
            for oid in list(tarifler[g]):
                kabul, _, model_hatasi, _ = _tasarla(film, cont, g, oid, llm, 1)
                if model_hatasi:
                    return ({**oneri, **tarifler, "tr_etiketler": {k: v for k, v in etiketler.items() if v}},
                            [*uyarilar, "Yerel dil modeline ulasilamadi; kalan kartlar kisa tarifle birakildi."])
                if not kabul:
                    uyarilar = [*uyarilar, f"{oid}: senaryoya gore zenginlestirilemedi, kisa tarifle birakildi."]
                    continue
                tarifler[g][oid] = kabul[0]["desc_en"]
                etiketler[g][oid] = kabul[0]["desc_tr"]
    return {**oneri, **tarifler, "tr_etiketler": {k: v for k, v in etiketler.items() if v}}, uyarilar

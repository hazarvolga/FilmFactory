"""'AI ile Oner': bir sureklilik kartinin (karakter, mekan, nesne, gunun saati) KENDISINE ozel en cok 3 tarif onerisi.

Her sekme kendi isine gore calisir (`cast_suggest_profil`): kanit senaryo sahnelerinden (senaryo.json), plan satirlarindan
ve hikaye cumlelerinden toplanir; model yalniz grubun kisa alanlarini doldurur, Ingilizce tarif alanlardan kodla birlesir.
Eksik alanli, kardes kartin adini anan, sayiyi bozan ya da tekrarlayan secenek elenir; en cok 3 kez sorulur. Jenerik yedek
YOKTUR: model gecerli secenek veremezse yalniz "mevcut tarif + donem" tek onerisi doner (amat-v2, 29.11.2026)."""

from __future__ import annotations

import json
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any

import _kart_profil as profil
import _sureklilik
import _yorumcu

Llm = Callable[[str, str, float, dict[str, Any]], list[dict[str, str]]]

GRUPLAR = _sureklilik.GRUPLAR
MAX_TOKEN = 2200          # 3 secenek x (baslik + 6-7 kisa alan, her biri Ingilizce + Turkce)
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


def baglam_topla(film: Path, cont: dict[str, Any], group: str, item_id: str) -> dict[str, Any]:
    """Kartin kimligi, senaryo sahneleri, plan satirlari, hikaye cumleleri, donem ve kardes kartlar."""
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
    return {"sahneler": _sahneler(film, group, item_id), "planlar": planlar[:MAX_PLAN], "hikaye": hikaye,
            "donem": str(cont.get("donem") or "").strip(), "mevcut_en": str(kayit.get("description") or "").strip(),
            "etiket_tr": etiket, "tur": str(kayit.get("tur") or "").strip(), "kardesler": kardes,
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


def _uygun(ham: dict[str, Any], derlenen: dict[str, str], yabanci: list[set[str]], sayilar: set[str]) -> bool:
    """Kardes kartin adini anmamali; kartin mevcut tarifindeki sayilar (58 top gibi) tarifte korunmali."""
    govdeler = _govde(_kelimeler(*(str(v) for v in ham.values())))
    if any(ad <= govdeler for ad in yabanci):
        return False
    return sayilar <= set(re.findall(r"\d+", derlenen["desc_en"]))


def _parca_sayilari(tarif: str, donem: str) -> set[str]:
    """Tarifteki parca adetleri (58 top). Sira sayilari ('17th') ve donemde gecen sayilar (yil, yuzyil) adet degildir."""
    return set(re.findall(r"\b\d+\b", tarif)) - set(re.findall(r"\d+", donem))


def _anahtar(oneri: dict[str, str]) -> str:
    return re.sub(r"\W+", " ", oneri["desc_en"].lower()).strip()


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


def _tasarla(film: Path, cont: dict[str, Any], group: str, item_id: str, llm: Llm | None, adet: int,
             current_text: str = "") -> tuple[list[dict[str, str]], dict[str, Any], bool]:
    """(gecerli tasarimlar, baglam, model_hatasi). En cok `adet` tasarim toplanana kadar SICAKLIKLAR boyunca sorar."""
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
    kabul: list[dict[str, str]] = []
    for deneme, sicaklik in enumerate(SICAKLIKLAR):
        uyari = "" if deneme == 0 else (
            "Your previous answer had empty fields, Turkish text in an English field, repeated itself, changed a number or "
            "named another item. Plain fields are ENGLISH ONLY, `_tr` fields are Turkish. "
            "Fill EVERY field with a concrete visual phrase about this item only. "
            + (f"Already accepted (write clearly DIFFERENT designs): {'; '.join(o['title_tr'] for o in kabul)}." if kabul else ""))
        try:
            ham_liste = cagir(sistem, kullanici_mesaji(group, item_id, b, uyari), sicaklik, sema)
        except LLM_HATALARI:
            return kabul[:adet], b, True
        gorulen = {_anahtar(o) for o in kabul}
        for ham in ham_liste or []:
            derlenen = profil.derle(group, ham, atla)
            if group == "locations" and isinstance(ham, dict) and not _plaka_temiz(ham, yasak_en, yasak_tr):
                continue
            if group == "objects" and isinstance(ham, dict) and BOS_SOZCUK.search(f"{ham.get('bicim', '')} {ham.get('parcalar', '')}"):
                continue
            if not derlenen or not _uygun(ham, derlenen, yabanci, sayilar) or _anahtar(derlenen) in gorulen:
                continue
            if hayvan and _sureklilik.HAYVANA_YASAK.search(derlenen["desc_en"]):      # hayvana giysi / insan ozelligi yazilmaz
                continue
            kabul = [*kabul, {**derlenen, "desc_tr": ", ".join(p for p in (ad, derlenen["desc_tr"]) if p)}]
            gorulen = gorulen | {_anahtar(derlenen)}
        if len(kabul) >= adet:
            break
    return kabul[:adet], b, False


def tasarimlar(film: Path, cont: dict[str, Any], group: str, item_id: str, current_text: str = "",
               llm: Llm | None = None, adet: int = MAX_ONERI) -> list[dict[str, str]]:
    """Yalniz GECERLI tasarimlar (bos olabilir; yedek uydurulmaz). `llm` verilmezse yerel dil modeli kullanilir."""
    return _tasarla(film, cont, group, item_id, llm, adet, current_text)[0]


def oner(film: Path, cont: dict[str, Any], group: str, item_id: str, current_text: str, llm: Llm | None = None) -> list[dict[str, str]]:
    """'AI ile Oner': en cok 3 tasarim; hic gecerli tasarim yoksa yalniz "mevcut tarif + donem" tek onerisi."""
    kabul, b, _ = _tasarla(film, cont, group, item_id, llm, MAX_ONERI, current_text)
    return kabul or [tek_oneri(item_id, current_text, b)]


def yerel_llm(sistem: str, kullanici: str, sicaklik: float, sema: dict[str, Any], gonder: Callable[..., Any] | None = None) -> list[dict[str, str]]:
    """Yerel dil modeline (MLX-Serve) grubun kendi semasiyla sorar; ham secenek listesini dondurur."""
    govde = {
        "model": _yorumcu._model(), "temperature": sicaklik, "max_tokens": MAX_TOKEN,
        "messages": [{"role": "system", "content": sistem}, {"role": "user", "content": kullanici}],
        "response_format": {"type": "json_schema", "json_schema": {"name": "kart_tasarimlari", "strict": True, "schema": sema}},
    }
    raw = (gonder or _yorumcu._post)("/v1/chat/completions", govde, timeout=ZAMAN_ASIMI_SN)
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
    for g in GRUPLAR:
        for oid in list(tarifler[g]):
            kabul, _, model_hatasi = _tasarla(film, cont, g, oid, llm, 1)
            if model_hatasi:
                return ({**oneri, **tarifler, "tr_etiketler": {k: v for k, v in etiketler.items() if v}},
                        [*uyarilar, "Yerel dil modeline ulasilamadi; kalan kartlar kisa tarifle birakildi."])
            if not kabul:
                uyarilar = [*uyarilar, f"{oid}: senaryoya gore zenginlestirilemedi, kisa tarifle birakildi."]
                continue
            tarifler[g][oid] = kabul[0]["desc_en"]
            etiketler[g][oid] = kabul[0]["desc_tr"]
    return {**oneri, **tarifler, "tr_etiketler": {k: v for k, v in etiketler.items() if v}}, uyarilar

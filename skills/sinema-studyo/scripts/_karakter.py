"""Karakter turu (insan | hayvan | yaratik) ve ona gore referans istemi, negatif liste, anatomi kurali.

Neden: referans istemi "the same single person ... clothing ... five fingers" ve film kurali "upright bipedal humanoid, never
four-legged" HER karakter icin gecerliydi; kedi gomlekli insan, fare orta yasli bir adam olarak cizildi (28.11.2026 uctan uca test).
Tur sunucu alanidir (GUI'den duzenlenir); kayitsiz eski karakterde tariften cikarilir.
"""
import re

import _muhendislik

TURLER = ("insan", "hayvan", "yaratik")
YARATIK = ("werewolf", "monster", "dragon", "alien", "creature", "ghost", "demon", "zombie", "vampire", "goblin", "troll", "beast",
           "hybrid", "mutant", "kurtadam*", "kurt adam*", "canavar*", "ejder*", "hayalet*", "yaratik*", "yaratık*")
HAYVAN = ("cat", "kitten", "tomcat", "mouse", "mice", "rat", "dog", "puppy", "wolf", "wolves", "horse", "bird", "crow", "eagle", "fox",
          "bear", "deer", "rabbit", "cow", "sheep", "pig", "lion", "tiger", "fish", "snake", "owl", "monkey", "duck", "chicken",
          "goat", "frog", "turtle", "squirrel", "kedi*", "fare*", "kopek*", "köpek*", "kus*", "kuş*", "tavsan*", "tavşan*")

_KART_ORTAK = ("Three full-body views on one neutral light grey seamless background, left to right: front view, three-quarter view "
               "(body turned about 45 degrees, face still turned toward the camera), back view (seen from behind). The three views "
               "are clearly different angles. Each view is its own full-frame ")


# [olculdu 28.11.2026, kedi-alti] uzuv sayisi yazmayan istemle 6 kurtadam kartinin 6'sinda yan/arka gorunuste uc kol ya da cift kuyruk.
YARATIK_UZUV = "exactly two arms and two legs in every view and at most one tail unless described otherwise, "
YARATIK_NEGATIF = "extra arms, extra legs, extra limbs, third arm, extra hands, extra feet, two tails, extra tail"


_GIYSI_KES = re.compile(r"\b(?:wearing|dressed\s+in|clad\s+in|holding|carrying|with\s+a|in\s+a|in\s+an)\b", re.IGNORECASE)
_GIYSI_ARMA = re.compile(
    r"\b(?:chest\s+frogs?|frog\s+(?:fasteners?|closures?|buttons?)|"
    r"(?:wolf|fox|bear|lion|tiger|deer|rabbit|sheep|cow|horse|snake|eagle|crow|owl|bird|fish)[\s-]+"
    r"(?:fur|pelt|skin|leather|hide|wool|coat|collar|cloak|mantle|crest|emblem|brooch|ring|motif|tattoo|eye|eyes|head|prow|figurehead))\b",
    re.IGNORECASE,
)
# Benzetme ve sifat tamlamalari ("ghost-like", "ghostly", "monstrous", "beastly", "wolf-like", "hayalet gibi", "canavar gibi")
# bir insanin gorunusunu betimler; ozne turunu hayvan/yaratik yapmaz (deli_marangoz bulgusu, 06.12.2026).
_BENZETME_TEMIZ = re.compile(
    r"\b(?:[a-zA-ZçğıöşüÇĞİÖŞÜ]+-(?:like|esque|ish|faced|eyed|haired|skinned|shaped)|"
    r"ghostly|monstrous|beastly|bestial|demonic|ghastly|vampiric|draconic|wolfish|catty|ratty|feline|canine|lupine|serpentine|"
    r"(?:ghost|monster|beast|demon|vampire|zombie|dragon|alien|creature|werewolf|goblin|troll|wolf|cat|rat|dog|fox|bear|lion|tiger|snake|bird|crow|eagle|owl|horse)\s+like\s+"
    r"(?:face|eyes|skin|figure|silhouette|voice|grin|smile|teeth|claws|hands|hair|fur|walk|gait|posture|expression|aura|appearance|features|presence|stare|gaze)|"
    r"(?:like|resembling)\s+(?:a\s+|an\s+|the\s+)?(?:\w+\s+)?(?:ghost|monster|beast|demon|vampire|zombie|dragon|alien|creature|werewolf|goblin|troll|wolf|wolves|cat|rat|dog|fox|bear|lion|tiger|snake|bird|crow|eagle|owl|horse)s?|"
    r"[a-zA-ZçğıöşüÇĞİÖŞÜ]+\s+gibi|"
    r"(?:hayalet|canavar|kurt|kedi|fare|yarat[iı]k|ejder|k[oö]pek|ku[sş]|tav[sş]an)(?:imsi|[iı]ms[iı]|si|s[iı]|ca|ce|vari))\b",
    re.IGNORECASE,
)


def _ozne_basi(metin):
    """Kiyafet/aksesuar yan cumlelerini, benzetme/sifat ifadelerini ve hayvan adli giysi/arma bilesiklerini atip ozne basini (en cok 12 sozcuk) doner."""
    parca = _GIYSI_KES.split(str(metin or ""), maxsplit=1)[0]
    parca = _BENZETME_TEMIZ.sub(" ", parca)
    parca = _GIYSI_ARMA.sub(" ", parca)
    return " ".join(parca.split()[:12])


def karakter_turu(kayit):
    """Acik `tur` kazanir; yoksa ozne basindan: yaratik > hayvan > insan (tam sozcuk eslesmesi, benzetmeler haric)."""
    if isinstance(kayit, dict) and kayit.get("tur") in TURLER:
        return kayit["tur"]
    if isinstance(kayit, dict):
        metin = kayit.get("description") or kayit.get("lock_tokens") or kayit.get("tarif") or ""
        if not metin and isinstance(kayit.get("alanlar"), dict):
            metin = kayit["alanlar"].get("yas") or ""
    else:
        metin = str(kayit or "")
    ozne = _ozne_basi(metin)
    if any(_muhendislik.sozcuk_var(k, ozne) for k in YARATIK):
        return "yaratik"
    if any(_muhendislik.sozcuk_var(k, ozne) for k in HAYVAN):
        return "hayvan"
    return "insan"


def istem(tarif, tur, donem=""):
    """Referans karti istemi. `donem` (filmin donem anahtari) doluysa sona 'Period: ...' cumlesi eklenir."""
    ek = f" Period: {str(donem).strip().rstrip('.')}." if str(donem or "").strip() else ""
    return _istem(tarif, tur) + ek


def _istem(tarif, tur):
    if tur == "hayvan":
        return (f"Animal reference sheet of the same single animal: {tarif}. " + _KART_ORTAK + "photograph of the same single animal "
                "with exactly one head per view; no dividing lines, borders, frames or text. Even soft studio light, natural pose "
                "as this species stands or sits, natural animal anatomy and proportions, fur or skin markings identical across "
                "views, no clothing, no accessories, no text, no labels.")
    if tur == "yaratik":
        return (f"Creature reference sheet of the same single creature: {tarif}. " + _KART_ORTAK + "photograph of the same single "
                "creature with exactly one head per view unless described otherwise; no dividing lines, borders, frames or text. "
                "Even soft studio light, natural pose, anatomy and proportions exactly as described, " + YARATIK_UZUV +
                "surface details identical across views, no clothing unless described, no text, no labels.")
    return (f"Character reference sheet of the same single person: {tarif}. " + _KART_ORTAK + "photograph of the same single person "
            "with exactly one head per view; no dividing lines, borders, frames or text. Even soft studio light, relaxed natural "
            "pose, arms at sides, hands visible with five fingers each, realistic proportions, clothing exactly as described "
            "and consistent across views, no text, no labels.")


def negatif_ek(tur):
    if tur == "yaratik":
        return YARATIK_NEGATIF
    return ("human, person, man, woman, human body, human hands, clothing, shirt, jeans, standing upright like a person"
            if tur == "hayvan" else "")


HAYVAN_ANATOMI = ("Animals keep their natural anatomy and posture (quadrupeds stay on four legs), never humanoid and never wearing "
                  "clothes; zero limb distortion.")
YARATIK_ANATOMI = "Creatures keep exactly the anatomy described and are never replaced by a human body; zero limb distortion."


def anatomi_kurali(cont, karakter_idleri, film_kurali):
    """Planda yalniz insan varsa film kurali aynen; hayvan/yaratik varsa onlarin anatomisi eklenir (insansiz/karaktersiz planda bos)."""
    kayitlar = (cont or {}).get("characters") or {}
    turler = {karakter_turu(kayitlar.get(c)) for c in karakter_idleri or [] if c in kayitlar}
    parca = []
    if film_kurali and "insan" in turler:
        parca.append(str(film_kurali).strip())
    if "hayvan" in turler:
        parca.append(HAYVAN_ANATOMI)
    if "yaratik" in turler:
        parca.append(YARATIK_ANATOMI)
    return " ".join(parca)


# ------------------------------------------------------------------ keyframe istemi parcalari (tur bilincli)
KELIME = {"insan": ("person", "people"), "hayvan": ("animal", "animals"), "yaratik": ("creature", "creatures")}
ZEMIN_CUMLESI = ("Each character appears once, at natural real-world size, naturally integrated into the scene environment; "
                 "no plate, platform, pedestal, studio floor or backdrop. ")


def sayi_cumlesi(sayilar):
    """{'insan': 1, 'hayvan': 2} -> 'Exactly 1 person and 2 animals in the frame. '; yalniz insanda eski metin aynen."""
    s = {t: sayilar[t] for t in TURLER if sayilar.get(t)}
    if not s:
        return ""
    if list(s) == ["insan"]:
        return "Exactly one person in the frame. " if s["insan"] == 1 else f"Exactly {s['insan']} people in the frame. "
    return "Exactly " + " and ".join(f"{n} {KELIME[t][0] if n == 1 else KELIME[t][1]}" for t, n in s.items()) + " in the frame. "


def ref_cumlesi(turler):
    """Karakter referansi birden cok aciyi gosterir; modele kopyalamamasini soyler (turune gore)."""
    if len(turler) == 1:
        tek, cok = KELIME[next(iter(turler))]
        return f"A character reference shows that same single {tek} from several angles; never copy it as several {cok}. "
    return "A character reference shows that same single character from several angles; never copy it as several characters. "


def koru_ifadesi(turler):
    if not turler:
        return ""
    if turler == {"hayvan"}:
        return "each animal's face, fur, body and markings"
    if turler == {"yaratik"}:
        return "each creature's anatomy, surface details and proportions"
    if len(turler) > 1:
        return "each character's face, hair or fur, body, clothing or markings"
    return "each person's face, hair, body and clothing"

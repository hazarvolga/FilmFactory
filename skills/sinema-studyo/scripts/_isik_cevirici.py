#!/usr/bin/env python3
"""sinema-studyo gozlenebilir isik ceviricisi (Observable Lighting Translator).

Kutuphane dayanagi:
  - references/kutuphane/09-aydinlatma-isik-tasarimi.md (bolum 4: oran/Kelvin/ekipman yasagi)
  - references/kutuphane/11-yonetmen-stilleri-ve-gorsel-diller.md (bolum 1.1: isim degil, nitelik)

Sifir dis bagimlilik, saf Python. Ham isik profili + plan isigi + gun saati bilgisini
video/gorsel modellerinin dogrudan anlayabildigi gozlenebilir Ingilizce isik tarifine cevirir.
Sayisal kontrast oranlarini (1:1..32:1), Kelvin degerlerini (2700K..10000K), set ekipmani
adlarini (HMI, ARRI, Aputure, Kessler, softbox, diffuser, bounce board, kino flo, fresnel)
ve yonetmen/goruntu yonetmeni ozel adlarini tespit edip temizler veya gozlenebilir
karsiliklarina donusturur.
"""
import re

# ------------------------------------------------------------------ Yonetmen & DP ozel ad listesi
# Cok sozcuklu tam adlar once gelir ki "Roger Deakins" tek parca yakalansin.
YONETMEN_DP_ADLARI = (
    "Stanley Kubrick",
    "Denis Villeneuve",
    "Roger Deakins",
    "David Fincher",
    "Jeff Cronenweth",
    "Andrei Tarkovsky",
    "Christopher Nolan",
    "Hoyte van Hoytema",
    "Alfred Hitchcock",
    "Akira Kurosawa",
    "Orson Welles",
    "Gregg Toland",
    "Wes Anderson",
    "Paul Thomas Anderson",
    "Robert Yeoman",
    "Wong Kar-wai",
    "Wong Kar Wai",
    "Christopher Doyle",
    "Robert Eggers",
    "Gordon Willis",
    "Emmanuel Lubezki",
    "F.W. Murnau",
    "Fritz Lang",
    "Guillermo del Toro",
    "Ridley Scott",
    "Vittorio Storaro",
    "Janusz Kaminski",
    "Darius Khondji",
    "Bruno Delbonnel",
    "Robby Muller",
    "Sven Nykvist",
    "Bradford Young",
    "Greig Fraser",
    "Linus Sandgren",
    "Rodrigo Prieto",
    # Tek soyad / kisa adlar
    "Kubrick",
    "Villeneuve",
    "Deakins",
    "Fincher",
    "Cronenweth",
    "Tarkovsky",
    "Nolan",
    "van Hoytema",
    "Hoytema",
    "Hitchcock",
    "Kurosawa",
    "Welles",
    "Toland",
    "Anderson",
    "Yeoman",
    "Eggers",
    "Willis",
    "Lubezki",
    "Murnau",
    "Lang",
    "del Toro",
    "Storaro",
    "Kaminski",
    "Khondji",
    "Delbonnel",
    "Nykvist",
)

# ------------------------------------------------------------------ Ekipman & marka cevirileri
# (regex_deseni, gozlenebilir_ingilizce_karsilik_veya_bos)
_EKIPMAN_KURALLARI = (
    (r"\b(?:(?:12x12|8x8|6x6|4x4)\s+)?soft\s*box(?:es)?\b", "large soft source with gentle falloff"),
    (r"\bdiffusion\s+(?:frame|cloth|paper|sheet|panel)s?\b", "soft diffused light with gradual shadow transitions"),
    # "silk dress", "grid cloth texture" gibi kostum/nesne kullanimlari degismez: yalniz set ekipmani baglaminda
    (r"\bdiffuser\b", "soft diffused light with gradual shadow transitions"),
    (r"\b(?:(?:4x4|6x6|8x8|12x12|20x20)\s+)?silk\s+(?:light|diffusion|frame|sheet|panel|overhead)s?\b",
     "soft diffused light with gradual shadow transitions"),
    (r"\b(?:diffusion|overhead|bounce)\s+silks?\b", "soft diffused light with gradual shadow transitions"),
    (r"\b(?:(?:full|half|quarter|1/2|1/4)\s+grid\s+cloth|grid\s+cloth\s+(?:diffusion|frame|on\s+the\s+(?:key|light)))\b",
     "soft diffused light with gradual shadow transitions"),
    (r"\b(?:bounce\s+boards?|bead\s*boards?|foam\s*core)\b", "gentle reflected fill softening the shadows"),
    (r"\bkino\s*-?\s*flo(?:s)?\b", "even soft tubular ambient light"),
    (r"\b(?:tungsten\s+)?fresnels?\b(?!\s+(?:lens|effect|reflections?|equation|term|zone|shading))", "focused hard-edged beam with crisp shadows"),
    (r"\bhmi(?:\s+(?:lamp|light|fixture|unit|spot)s?)?\b", "intense crisp daylight beam"),
    (r"\barri(?:\s+(?:skypanel|m18|m40|m90|orbiter|signature\s+primes?|master\s+primes?|alexa|mini\s+lf))?\b", ""),
    (r"\baputure(?:\s+(?:600d|1200d|300d|300x|600x|nova|amaran))?\b", "focused directional light source"),
    (r"\bkessler(?:\s+(?:crane|slider|dolly|jib))?\b", ""),
    (r"\b(?:cucoloris|gobo)\b", "patterned shadow shapes"),
    (r"\b(?:c-?stand|barn\s*doors?|c-?47|flopp(?:y|ies))\b", ""),
)

_EKIPMAN_DERLI = [(re.compile(p, re.IGNORECASE), karsilik) for p, karsilik in _EKIPMAN_KURALLARI]

# Sayisal kontrast orani: 1:1 .. 64:1 (2.39:1, 1.85:1 gibi en-boy oranlarini veya 16:9'u yakalamaz)
_ORAN_RE = re.compile(
    r"(?<!\.)\b(?P<sol>[1-9]\d?):1(?:\+)?\b(?:\s*(?:contrast|lighting|light|flat|key[- ]to[- ]fill)?\s*ratio)?",
    re.IGNORECASE,
)

_ORAN_ENBOY_SONRA_RE = re.compile(
    r"\s*(?:aspect|widescreen|wide[- ]screen|anamorphic|cinemascope|letterbox|screen\b|frame\b|odds|chance|"
    r"win|vote|majority|score|margin|ratio\s+(?:aspect|widescreen|wide[- ]screen))",
    re.IGNORECASE,
)
_ORAN_ISIK_ONCE_RE = re.compile(
    r"(?:contrast|lighting|light|fill|key[- ]to[- ]fill|key/fill)\s*(?:ratio\s*)?(?:of|at|is|=|:)?\s*$",
    re.IGNORECASE,
)
_ORAN_ISIK_SONRA_RE = re.compile(r"\s*(?:contrast|lighting|key|fill)\b", re.IGNORECASE)


_ORAN_ISIK_SOZLUK_RE = re.compile(
    r"\b(?:low|high)[- ]key\b|\b(?:noir|chiaroscuro|shadows?|backlight|kelvin|softbox|hmi|arri|aputure|key|fill|"
    r"lamp|lantern)\b|\b[1-9]\d{3,4}\s*k\b",
    re.IGNORECASE,
)


def _oran_isik_orani_mi(s: str, m: re.Match) -> bool:
    """N:1 yalniz isik/kontrast baglaminda isik orani sayilir; en-boy, bahis orani vb. korunur."""
    onceki = s[max(0, m.start() - 40):m.start()].lower()
    sonraki = s[m.end():m.end() + 30]
    if "aspect" in onceki[-20:] or _ORAN_ENBOY_SONRA_RE.match(sonraki):
        return False
    govde = m.group(0).lower()
    if "ratio" in govde or govde.endswith("+") or sonraki.startswith("+"):
        return True
    if _ORAN_ISIK_ONCE_RE.search(onceki) or _ORAN_ISIK_SONRA_RE.match(sonraki):
        return True
    pencere = (onceki + " " + sonraki.lower())
    return bool(_ORAN_ISIK_SOZLUK_RE.search(pencere))


# Kelvin renk sicakligi: 1000K .. 25000K (4K/8K cozunurluklerini yakalamaz)
_KELVIN_RE = re.compile(
    r"\b(?P<val>[1-9]\d{3,4})\s*[kK]\b(?:\s*(?:kelvin|color\s+temp(?:erature)?|tungsten|daylight|balanced?))?",
    re.IGNORECASE,
)

# Tek soyadlar karakter adiyla cakisabilir (Lang, Anderson...): yalniz stil kalibinda silinir.
_BELIRSIZ_SOYADLAR = frozenset({"lang", "anderson", "willis", "welles", "toland", "yeoman", "eggers"})
_KESIN_ADLAR = tuple(a for a in YONETMEN_DP_ADLARI if a.lower() not in _BELIRSIZ_SOYADLAR)
_BELIRSIZ_ADLAR = tuple(a for a in YONETMEN_DP_ADLARI if a.lower() in _BELIRSIZ_SOYADLAR)
_STIL_SONEK = (r"(?:\s+(?:style|aesthetic|inspired|look|lighting|cinematography|visuals?|framing|palette))?")


def _alt(adlar) -> str:
    return "|".join(re.escape(ad) for ad in sorted(adlar, key=len, reverse=True))


_YONETMEN_ALT = _alt(YONETMEN_DP_ADLARI)
# Tam adlar ve ayirt edici soyadlar: bagimsiz yakalanir
_YONETMEN_AD_RE = re.compile(rf"(?<!\w)({_alt(_KESIN_ADLAR)})(?!\w)", re.IGNORECASE)
_YONETMEN_STIL_RE = re.compile(
    rf"(?:\b(?:in\s+the\s+style\s+of|inspired\s+by|like|by|a\s+la|\u00e0\s+la)\s+)?"
    rf"(?<!\w)({_alt(_KESIN_ADLAR)})(?:'s|s')?(?!\w)" + _STIL_SONEK,
    re.IGNORECASE,
)
# Belirsiz tek soyadlar: yalniz "in the style of / shot by / a la" kalibindan sonra
_BELIRSIZ_STIL_RE = re.compile(
    rf"\b(?:in\s+the\s+style\s+of|shot\s+by|directed\s+by|lit\s+by|inspired\s+by|a\s+la|\u00e0\s+la)\s+"
    rf"(?<!\w)({_alt(_BELIRSIZ_ADLAR)})(?:'s|s')?(?!\w)" + _STIL_SONEK,
    re.IGNORECASE,
)


def _beyaz_liste_kumesi(koru_adlar) -> frozenset:
    """Karakter adlarini (tam ad ve sozcukleri) kucuk harfli kume yapar."""
    kume = set()
    for ad in koru_adlar or ():
        t = str(ad or "").strip().lower()
        if not t:
            continue
        kume.add(t)
        kume.update(x for x in re.split(r"[\s_\-]+", t) if x)
    return frozenset(kume)


# ------------------------------------------------------------------ Profil alan sozlukleri
_ANA_YON_MAP = {
    "side_45": "three-quarter 45-degree motivated key light sculpting the face",
    "rembrandt": "three-quarter 45-degree motivated key light sculpting the face",
    "three_quarter": "three-quarter 45-degree motivated key light sculpting the face",
    "uc_ceyrek": "three-quarter 45-degree motivated key light sculpting the face",
    "side_90": "90-degree cross-lighting illuminating half the face while leaving the other half in shadow",
    "side": "90-degree cross-lighting illuminating half the face while leaving the other half in shadow",
    "yan": "90-degree cross-lighting illuminating half the face while leaving the other half in shadow",
    "split": "90-degree cross-lighting illuminating half the face while leaving the other half in shadow",
    "back": "strong motivated backlight creating crisp rim separation",
    "backlight": "strong motivated backlight creating crisp rim separation",
    "rim": "strong motivated backlight creating crisp rim separation",
    "arka": "strong motivated backlight creating crisp rim separation",
    "ters": "strong motivated backlight creating crisp rim separation",
    "top": "overhead top light casting deep brow and eye-socket shadows",
    "toplight": "overhead top light casting deep brow and eye-socket shadows",
    "overhead": "overhead top light casting deep brow and eye-socket shadows",
    "tepe": "overhead top light casting deep brow and eye-socket shadows",
    "under": "unsettling upward under-lighting from below",
    "bottom": "unsettling upward under-lighting from below",
    "alt": "unsettling upward under-lighting from below",
    "frontal": "direct frontal illumination with minimal facial shadows",
    "front": "direct frontal illumination with minimal facial shadows",
    "on": "direct frontal illumination with minimal facial shadows",
}

_KONTRAST_MAP = {
    "duz": "even shadowless illumination across the entire frame",
    "flat": "even shadowless illumination across the entire frame",
    "dusuk": "bright soft high-key illumination with open luminous shadows",
    "high_key": "bright soft high-key illumination with open luminous shadows",
    "yuksek_anahtar": "bright soft high-key illumination with open luminous shadows",
    "orta": "shadow side clearly darker but detail still readable",
    "orta_sinematik": "shadow side clearly darker but detail still readable",
    "standart": "shadow side clearly darker but detail still readable",
    "yuksek": "shadow side falling into near-black, only the lit half reading",
    "yuksek_dramatik": "shadow side falling into near-black, only the lit half reading",
    "low_key": "shadow side falling into near-black, only the lit half reading",
    "asiri": "only the edge of the face reading against black, shadow side fully crushed",
    "chiaroscuro": "only the edge of the face reading against black, shadow side fully crushed",
    "extreme_low_key": "only the edge of the face reading against black, shadow side fully crushed",
}

_SICAKLIK_MAP = {
    "soguk_ay_isigi_ve_sicak_fener": "cool silver-blue moonlight balanced against warm amber lantern glow",
    "sicak_ic_mekan": "warm amber practical interior glow",
    "warm_tungsten": "warm amber practical tungsten light",
    "tungsten": "warm amber practical tungsten light",
    "dogal_gun_isigi": "crisp neutral natural daylight",
    "daylight": "crisp neutral natural daylight",
    "gun_isigi": "crisp neutral natural daylight",
    "bulutlu_soguk": "cool overcast diffused daylight",
    "overcast": "cool overcast diffused daylight",
    "mavi_saat": "deep cool twilight blue ambient light",
    "blue_hour": "deep cool twilight blue ambient light",
    "altin_saat": "low warm golden-hour sunlight with long soft shadows",
    "golden_hour": "low warm golden-hour sunlight with long soft shadows",
    "mum_isigi": "flickering warm candlelight with deep amber falloff",
    "candlelight": "flickering warm candlelight with deep amber falloff",
    "neon_gece": "saturated practical neon reflections against dark wet shadows",
    "neon": "saturated practical neon reflections against dark wet shadows",
}

_GOLGE_MAP = {
    "keskin_belirgin": "crisp hard-edged shadows with narrow penumbra",
    "sert": "crisp hard-edged shadows with narrow penumbra",
    "hard": "crisp hard-edged shadows with narrow penumbra",
    "yumusak": "soft gradual shadow transitions with gentle wrap-around falloff",
    "soft": "soft gradual shadow transitions with gentle wrap-around falloff",
    "daginik": "soft gradual shadow transitions with gentle wrap-around falloff",
    "orta": "controlled directional shadows with moderate edge falloff",
    "medium": "controlled directional shadows with moderate edge falloff",
    "yogun_kontrollu": "controlled directional shadows with moderate edge falloff",
}

_SAAT_MAP = {
    "gece": "nighttime ambient darkness",
    "night": "nighttime ambient darkness",
    "gun_dogumu": "pale low-angle dawn light",
    "gundogumu": "pale low-angle dawn light",
    "safak": "pale low-angle dawn light",
    "dawn": "pale low-angle dawn light",
    "sunrise": "pale low-angle dawn light",
    "sabah": "fresh angled morning sunlight",
    "morning": "fresh angled morning sunlight",
    "ogle": "natural daytime illumination",
    "gunduz": "natural daytime illumination",
    "noon": "natural daytime illumination",
    "midday": "natural daytime illumination",
    "day": "natural daytime illumination",
    "ikindi": "warm angled afternoon light",
    "afternoon": "warm angled afternoon light",
    "gun_batimi": "low warm golden-hour sunset light",
    "gunbatimi": "low warm golden-hour sunset light",
    "sunset": "low warm golden-hour sunset light",
    "altin_saat": "low warm golden-hour sunset light",
    "golden_hour": "low warm golden-hour sunset light",
    "alacakaranlik": "cool blue twilight ambience",
    "dusk": "cool blue twilight ambience",
    "twilight": "cool blue twilight ambience",
    "mavi_saat": "cool blue twilight ambience",
    "blue_hour": "cool blue twilight ambience",
}


def _norm_anahtar(s: str) -> str:
    return re.sub(r"[\s\-]+", "_", str(s or "").strip().lower()).strip("_")


def _oran_karsiligi(sol: int) -> str:
    if sol <= 1:
        return "even shadowless illumination across the entire frame"
    if sol <= 2:
        return "bright soft high-key illumination with open luminous shadows"
    if sol <= 5:
        return "shadow side clearly darker but detail still readable"
    if sol <= 11:
        return "shadow side falling into near-black, only the lit half reading"
    return "only the edge of the face reading against black, shadow side fully crushed"


def _kelvin_karsiligi(val: int) -> str:
    if val <= 2200:
        return "warm flickering candlelight and deep amber glow"
    if val < 3000:
        return "warm golden amber tungsten glow"
    if val <= 3800:
        return "warm amber practical tungsten light"
    if val <= 4800:
        return "neutral-warm interior light"
    if val <= 6000:
        return "crisp neutral natural daylight"
    if val <= 7500:
        return "cool overcast diffused daylight"
    return "deep cool blue twilight shade"


def _tekrar_sozcuk_sil(metin: str) -> str:
    """Art arda tekrar eden sozcugu tekille ("warm warm amber" -> "warm amber")."""
    return re.sub(r"\b(\w+)(?:\s+\1\b)+", r"\1", metin, flags=re.IGNORECASE)


def _temiz_bosluk(metin: str) -> str:
    s = _tekrar_sozcuk_sil(metin)
    s = re.sub(r"\s*,\s*,+", ", ", metin)
    s = re.sub(r"\s+([,;:.])", r"\1", s)
    s = re.sub(r"\s{2,}", " ", s)
    return s.strip(" ,;:-")


def _benzersiz_ekle(hedef: list, oge: str) -> None:
    temiz = _temiz_bosluk(oge)
    if not temiz:
        return
    anahtar = temiz.lower()
    if all(x.lower() != anahtar for x in hedef):
        hedef.append(temiz)


def yonetmen_adi_tara(metin: str, koru_adlar: list | None = None) -> list:
    """Metinde gecen yonetmen veya goruntu yonetmeni ozel adlarini dondurur.

    koru_adlar: karakter adlari beyaz listesi; bu adlarla birebir ortusen eslesmeler sayilmaz.
    """
    if not metin:
        return []
    korunan = _beyaz_liste_kumesi(koru_adlar)
    bulunan = []
    for rx in (_YONETMEN_AD_RE, _BELIRSIZ_STIL_RE):
        for m in rx.finditer(str(metin)):
            ad = m.group(1)
            if ad.lower() in korunan:
                continue
            if all(x.lower() != ad.lower() for x in bulunan):
                bulunan.append(ad)
    return bulunan


def yasakli_terim_tara(metin: str, ek_yasaklar: list | None = None, koru_adlar: list | None = None) -> list:
    """Prompt metnindeki yasakli oran, Kelvin, ekipman ve yonetmen/DP adlarini dondurur."""
    if not metin:
        return []
    s = str(metin)
    bulunan = []

    def ekle(tok: str) -> None:
        t = tok.strip()
        if t and all(x.lower() != t.lower() for x in bulunan):
            bulunan.append(t)

    # 1. Sayisal kontrast oranlari (1:1..64:1)
    for m in _ORAN_RE.finditer(s):
        if not _oran_isik_orani_mi(s, m):
            continue
        ekle(f"{m.group('sol')}:1")

    # 2. Kelvin degerleri
    for m in _KELVIN_RE.finditer(s):
        val = int(m.group("val"))
        if 1000 <= val <= 25000:
            ekle(f"{val}K")

    # 3. Set ekipmanlari ve marka adlari
    for rx, _ in _EKIPMAN_DERLI:
        for m in rx.finditer(s):
            ekle(m.group(0))

    # 4. Yonetmen / DP ozel adlari
    for ad in yonetmen_adi_tara(s, koru_adlar=koru_adlar):
        ekle(ad)

    # 5. Ek ozel yasakli terimler (look_dna.json -> yasakli_terimler)
    for terim in ek_yasaklar or ():
        t = str(terim or "").strip()
        if not t:
            continue
        rx = re.compile(rf"(?<!\w){re.escape(t)}(?!\w)", re.IGNORECASE)
        for m in rx.finditer(s):
            ekle(m.group(0))

    return bulunan


def metin_temizle(metin: str, ek_yasaklar: list | None = None, koru_adlar: list | None = None) -> dict:
    """Tek bir metin parcasindaki yasakli terimleri cevirir veya temizler."""
    if not metin or not str(metin).strip():
        return {"metin": "", "uyarilar": [], "temizlenen": []}

    s = str(metin)
    uyarilar = []
    temizlenen = []
    eklenen_tarifler = []

    def temiz_kaydet(tok: str) -> None:
        t = tok.strip()
        if t and all(x.lower() != t.lower() for x in temizlenen):
            temizlenen.append(t)

    # 1. Yonetmen / DP adlarini tespit et ve temizle
    korunan = _beyaz_liste_kumesi(koru_adlar)

    def _yonetmen_degistir(m: re.Match) -> str:
        ad = m.group(1)
        if ad.lower() in korunan:
            return m.group(0)
        temiz_kaydet(ad)
        uyari = f"Yonetmen/DP ozel adi kaldirildi ('{ad}'): prompta isim degil gozlenebilir nitelik yazilir."
        if uyari not in uyarilar:
            uyarilar.append(uyari)
        return ""

    s = _YONETMEN_STIL_RE.sub(_yonetmen_degistir, s)
    s = _BELIRSIZ_STIL_RE.sub(_yonetmen_degistir, s)

    # 2. Kontrast oranlarini gozlenebilir karsiliga cevir
    def _oran_degistir(m: re.Match) -> str:
        sol = int(m.group("sol"))
        if not _oran_isik_orani_mi(s, m):
            return m.group(0)
        tok = f"{sol}:1"
        temiz_kaydet(tok)
        karsilik = _oran_karsiligi(sol)
        _benzersiz_ekle(eklenen_tarifler, karsilik)
        return karsilik

    s = _ORAN_RE.sub(_oran_degistir, s)

    # 3. Kelvin degerlerini gozlenebilir renk sicakligina cevir
    def _kelvin_degistir(m: re.Match) -> str:
        val = int(m.group("val"))
        if not (1000 <= val <= 25000):
            return m.group(0)
        tok = f"{val}K"
        temiz_kaydet(tok)
        karsilik = _kelvin_karsiligi(val)
        _benzersiz_ekle(eklenen_tarifler, karsilik)
        return karsilik

    s = _KELVIN_RE.sub(_kelvin_degistir, s)

    # 4. Set ekipmani adlarini gozlenebilir isik niteligine cevir / temizle
    for rx, karsilik in _EKIPMAN_DERLI:
        def _ekipman_degistir(m: re.Match, _k: str = karsilik) -> str:
            temiz_kaydet(m.group(0))
            if _k:
                _benzersiz_ekle(eklenen_tarifler, _k)
            return _k

        s = rx.sub(_ekipman_degistir, s)

    # 5. Ek yasakli terimleri temizle
    for terim in ek_yasaklar or ():
        t = str(terim or "").strip()
        if not t:
            continue
        rx = re.compile(rf"(?<!\w){re.escape(t)}(?!\w)", re.IGNORECASE)
        if rx.search(s):
            def _ek_degistir(m: re.Match) -> str:
                temiz_kaydet(m.group(0))
                return ""
            s = rx.sub(_ek_degistir, s)

    # Yinelenen parcalari temizle
    parcalar = []
    for p in re.split(r"[,;]+", s):
        _benzersiz_ekle(parcalar, p)

    return {
        "metin": _tekrar_sozcuk_sil(", ".join(parcalar)) if temizlenen else ", ".join(parcalar),
        "uyarilar": uyarilar,
        "temizlenen": temizlenen,
    }


def _profil_alani_cevir(deger: str, sozluk: dict, ek_yasaklar: list | None,
                        uyarilar: list, temizlenen: list, koru_adlar: list | None = None) -> str:
    if not deger or not str(deger).strip():
        return ""
    anahtar = _norm_anahtar(deger)
    if anahtar in sozluk:
        return sozluk[anahtar]
    ham = str(deger).replace("_", " ").strip()
    sonuc = metin_temizle(ham, ek_yasaklar=ek_yasaklar, koru_adlar=koru_adlar)
    for u in sonuc["uyarilar"]:
        if u not in uyarilar:
            uyarilar.append(u)
    for t in sonuc["temizlenen"]:
        if all(x.lower() != t.lower() for x in temizlenen):
            temizlenen.append(t)
    return sonuc["metin"]


def isik_cevir(isik_profili: dict | None = None, shot_lighting: str = "",
               time_of_day: str = "", ek_yasaklar: list | None = None,
               koru_adlar: list | None = None) -> dict:
    """isik_profili + shot_lighting + time_of_day girdilerini gozlenebilir Ingilizce isik promptuna cevirir.

    Donus:
      {
        "prompt_en": str,
        "uyarilar": list[str],
        "temizlenen": list[str],
      }
    """
    profil = isik_profili if isinstance(isik_profili, dict) else {}
    parcalar = []
    uyarilar = []
    temizlenen = []

    # 1. Gun saati (time_of_day)
    if time_of_day and str(time_of_day).strip():
        saat_txt = _profil_alani_cevir(str(time_of_day), _SAAT_MAP, ek_yasaklar, uyarilar, temizlenen, koru_adlar)
        _benzersiz_ekle(parcalar, saat_txt)

    # 2. Isik profili alanlari
    for alan, sozluk in (
        ("ana_yon", _ANA_YON_MAP),
        ("kontrast_duzeyi", _KONTRAST_MAP),
        ("sicaklik_tanim", _SICAKLIK_MAP),
        ("golge_sertligi", _GOLGE_MAP),
    ):
        val = profil.get(alan)
        if val:
            txt = _profil_alani_cevir(str(val), sozluk, ek_yasaklar, uyarilar, temizlenen, koru_adlar)
            _benzersiz_ekle(parcalar, txt)

    # Pratik kaynaklar
    pratikler = profil.get("pratik_kaynaklar")
    if isinstance(pratikler, str):
        pratikler = [x.strip() for x in pratikler.split(",") if x.strip()]
    if isinstance(pratikler, (list, tuple)):
        temiz_pratik = []
        for p in pratikler:
            s = metin_temizle(str(p), ek_yasaklar=ek_yasaklar, koru_adlar=koru_adlar)
            for u in s["uyarilar"]:
                if u not in uyarilar:
                    uyarilar.append(u)
            for t in s["temizlenen"]:
                if all(x.lower() != t.lower() for x in temizlenen):
                    temizlenen.append(t)
            if s["metin"]:
                temiz_pratik.append(s["metin"])
        if temiz_pratik:
            if len(temiz_pratik) == 1:
                _benzersiz_ekle(parcalar, f"motivated by practical {temiz_pratik[0]}")
            else:
                _benzersiz_ekle(
                    parcalar,
                    f"motivated by practical {', '.join(temiz_pratik[:-1])} and {temiz_pratik[-1]}",
                )

    # 3. Plan bazli shot_lighting
    if shot_lighting and str(shot_lighting).strip():
        s = metin_temizle(str(shot_lighting), ek_yasaklar=ek_yasaklar, koru_adlar=koru_adlar)
        for u in s["uyarilar"]:
            if u not in uyarilar:
                uyarilar.append(u)
        for t in s["temizlenen"]:
            if all(x.lower() != t.lower() for x in temizlenen):
                temizlenen.append(t)
        if s["metin"]:
            for parca in s["metin"].split(", "):
                _benzersiz_ekle(parcalar, parca)

    return {
        "prompt_en": ", ".join(parcalar),
        "uyarilar": uyarilar,
        "temizlenen": temizlenen,
    }

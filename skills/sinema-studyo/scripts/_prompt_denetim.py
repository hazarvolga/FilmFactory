"""Zengin H3 promptunun stüdyo kurallari ve belirlenimci oz-denetimi.

Kurallar kopya sablon degildir: istem metni `references/capp/capp-ai-production.md` (§2 sureklilik kilidi, §3 tek
eylem, §4 baslangic/bitis durumu, §7 kayma duzeltmeleri, §8 prompt mimarisi) ve `capp-templates.md` §10 (AI Video
Prompt Card) bolumlerinden calisma aninda okunur. Oz-denetim modelin bolumlerini kurallara gore sinar; dusen kurallar
modele bir kez Ingilizce geri bildirim ve §7 duzeltme satirlariyla geri verilir.
"""
from __future__ import annotations

import functools
import re
from pathlib import Path

CAPP = Path(__file__).resolve().parent.parent / "references" / "capp"
URETIM = CAPP / "capp-ai-production.md"
SABLONLAR = CAPP / "capp-templates.md"
URETIM_BOLUMLERI = ("2", "3", "4", "7", "8")
SABLON_BOLUMLERI = ("10",)
DENETLENEN = ("kadraj", "subject_action", "environment", "camera_motion", "end_state", "lighting_atmosphere", "image_quality")
ZORUNLU = (*DENETLENEN, "avoid")
CORBA_EN_AZ_PARCA = 6
CORBA_KISA_KELIME = 3
CORBA_ORAN = 0.6              # Gemini olcut promptunda en yuksek oran 0.44 (Subject); sifat dizileri gecer
BITIS_EN_AZ_KELIME = 4
KAMERA_EN_FAZLA_AILE = 2
SIRA_EN_FAZLA = 1             # baslangic durumunu eyleme baglayan tek 'then' serbest

# Ayrinti esikleri (en az kelime, en az ayrinti ogesi): Hazar'in Gemini olcut promptunun bolum degerlerinin yarisi
# civari. Ayrinti ogesi = ayrik icerik sozcugu (4+ harf, islev ve genel sozcuk degil). camera_motion Gemini'de bitis
# cumlesini de tasir; buradaki esik bitis cumlesiz kamera metnine gore.
AYRINTI_ESIKLERI = {
    "kadraj": (30, 18),
    "subject_action": (45, 25),
    "environment": (22, 14),
    "camera_motion": (30, 16),
    "end_state": (12, 8),
    "lighting_atmosphere": (40, 22),
    "image_quality": (20, 14),
}
OZNE_EN_AZ_CUMLE = 2
AVOID_EN_AZ_MADDE = 6
AVOID_EN_AZ_OZEL = 2
# Yumusak kurallar: metin yine guvenli ve tek eylemli; yalniz ayrinti/ozgulluk az. Ikinci turdan sonra kayit uyariyla yazilir.
YUMUSAK_KURALLAR = frozenset({"ayrinti", "avoid_ozel", "ortam_hareketi", "kart_eksik"})
# Faz 1.1 (Gece Limani): duragan plan kamera sabit demektir; ozne donarsa H3 slayt gibi tek kare uretir.
# "frozen" yalniz kisiye bagliysa hareketsizliktir: "the lake is frozen" ortam betimidir (yeniden inceleme).
_KISI = (r"(?:he|she|they|(?:\w+\s+)?(?:man|men|woman|women|keeper|fisherman|fishermen|sailor|sailors|figure|person"
         r"|people|boy|girl|child|children|soldier|watcher|guard|captain|subject|character))")
_HAREKETSIZ_RE = re.compile(
    r"\b(?:motionless|unmoving|immobile|frozen in place|(?:stands?|standing|sits?|sitting) frozen"
    rf"|{_KISI}\s+(?:(?:is|are|was|were|remains?|stays?|seems?)\s+frozen|freezes|froze)"
    r"|(?:perfectly|completely|totally|absolutely|utterly) still"
    r"|(?:stands?|standing|stays?|staying|remains?|remaining|sits?|sitting|holds?) (?:perfectly |completely )?still"
    r"|does not move|doesn't move|do not move|not moving|never moves?|without (?:any )?mov\w*|no movement)\b",
    re.IGNORECASE)
# Kucuk fiziksel eylem fiilleri (nefes, bakis, el, giysi). Olumsuz cumlecikteki fiil sayilmaz.
_EYLEM_RE = re.compile(
    r"\b(?:breath\w*|exhal\w*|inhal\w*|blink\w*|glanc\w*|turn(?:s|ing|ed)?|tilt(?:s|ing)|nod(?:s|ding)?|shift\w*"
    r"|sway\w*|flutter\w*|ripple\w*|stir(?:s|ring)?|trembl\w*|twitch\w*|quiver\w*|narrow\w*|widen\w*|lift\w*"
    r"|rais\w*|lower(?:s|ing)|tighten\w*|clench\w*|swallow\w*|flick\w*|flap\w*|swing\w*|rock(?:s|ing)|bob(?:s|bing)"
    r"|lean(?:s|ing)|reach\w*|grip(?:s|ping)|step(?:s|ping)|walk\w*|mov(?:es|ing)|fog(?:s|ging)|puff\w*|rub(?:s|bing)"
    r"|wip(?:es|ing)|pull(?:s|ing)|push(?:es|ing)|open(?:s|ing)|clos(?:es|ing)|blow(?:s|ing)|drift\w*|wav(?:es|ing)"
    r"|rotat\w*|sweep\w*|flicker\w*|swirl\w*|ignit\w*|light(?:s|ing) (?:the|a|his|her)|strik(?:es|ing)|pulse\w*"
    r"|rise(?:s)?|rising|fall(?:s|ing)|dart\w*|squint\w*|purs(?:es|ing)|part(?:s|ing)|look\w*|gaz\w*|watch\w*|wait\w*)\b",
    re.IGNORECASE)
# Ortam hareketi (kar, dalga, duman, isik titremesi): environment/camera/end_state/lighting icinde aranir.
_ORTAM_HAREKET_RE = re.compile(
    r"\b(?:fall(?:s|ing)|drift\w*|swirl\w*|ripple\w*|wav(?:es|ing)|lap(?:s|ping)|splash\w*|smoke|steam\w*"
    r"|flicker\w*|sway\w*|rustl\w*|blow(?:s|ing)|gust\w*|rain\w*|snow\w*|spray\w*|flutter\w*|stir(?:s|ring)?"
    r"|puls\w*|shimmer\w*|churn\w*|surg\w*|bob(?:s|bing)|billow\w*|roll(?:s|ing)|swing\w*|trembl\w*|quiver\w*"
    r"|danc\w*|glint\w*|twinkl\w*|sweep\w*|rotat\w*|flow\w*|trickl\w*|drip\w*|float\w*|mist\w*|motes?"
    r"|embers?|sparks?|creep\w*|glid\w*|curl\w*)\b",
    re.IGNORECASE)
_GORUNUR_RE = re.compile(
    r"\b(faces?|eyes?|eyelids?|lashes|irises|iris|pupils?|brows?|eyebrows?|nose|lips?|mouth|jaw|cheeks?|chin|forehead"
    r"|hands?|fingers?|knuckles?|palms?|wrists?|expressions?|stares?|gaze|skin|pores?|creases?|wrinkles?|scars?|sweat"
    r"|beard|hair|textures?|textured|surface|weave|fibers?|fibres?|moss|lichen|bark|rust|rusted|cracks?|cracked|pitted"
    r"|splinter\w*|ripples?|droplets?|frost|dust|fabric|leather|stone|rope|feathers?|fur|scales?|petals?|leaves)\b",
    re.IGNORECASE)
# Islev sozcukleri ve her plana uyan genel sozcukler: ayrinti ogesi ya da plana ozel avoid sayilmaz.
_ISLEV = frozenset("""
about above across after again against along also although among another around away back because been before behind
being below beneath between beyond both but came come comes could does doing down during each either else even ever
every from further have having here into itself just keep keeps like made make makes many more most much must near
neither never next none only onto other over same several should since some such than that their them then there these
they this those though through throughout toward towards under until upon very what when where whether which while who
whose will with within without would your stay stays remain remains almost entire entirely completely slightly barely
""".split())
_GENEL = frozenset("""
anatomy failure anachronism wrong light lighting look looks watermark text subtitle subtitles logo logos modern style
color colour grain blur artifact artifacts deformed extra distortion distorted camera shot frame framing image scene
clip video footage cinema cinematic photo photorealistic photorealism realistic quality detail details sharp focus
glitch glitches morphing warping flicker flickering noise""".split())

_SOZCUK_RE = re.compile(r"[A-Za-z][A-Za-z'-]+")

_SIRA_RE = re.compile(r"\b(then|after that|afterwards|finally|subsequently)\b", re.IGNORECASE)
# Kamera baglami sart: "the figure stays static" ozne durumudur, kamera degil.
_SABIT_RE = re.compile(r"\bstatic (?:camera|shot|frame|framing|lock-?off)\b|camera (?:is |stays |remains )?(?:static|locked[- ]off)\b"
                       r"|locked[- ]off|fixed camera|tripod[- ]locked|no camera move(?:ment)?|camera (?:does not|doesn't) move",
                       re.IGNORECASE)
_OLUMSUZ_RE = re.compile(r"\b(no|zero|without|not|never|avoid)\b", re.IGNORECASE)
# Aileler kamera hareketinin adidir. Ozne fiilleri ("pulls back", "tilts his head") ve ayni sozcugu tasiyan nesneler
# (geminin "boom"u, "crane" halati, mutfak "pans", kamyon "truck") aile sayilmaz. "glide", "steady", "creeping" ayri
# aile degildir; push-in ile ayni hareketi tarif eder.
KAMERA_AILELERI = {
    "push": r"push(?:es|ing)?[- ]?in|pushing (?:slowly |steadily )?in|dolly[- ]in|creep(?:s|ing)? (?:in|closer)",
    "pull": r"\bpull[- ]?(?:back|out)\b|camera (?:slowly )?pulls (?:back|out)|dolly[- ]out",
    "pan": r"\bpan(?:s|ning)? (?:left|right|across|over|to)\b|\b(?:whip|slow) pan\b|camera pans?\b",
    "tilt": r"\btilt[- ](?:up|down)\b|camera (?:slowly )?tilts?\b",
    "truck": r"\btruck(?:s|ing)? (?:left|right|in|out|along)\b|camera trucks\b|trucking shot",
    "crane": r"\b(?:crane|jib|boom)(?:s|ing)?[- ](?:up|down|over|shot|move)\b",
    "orbit": r"\borbit",
    "zoom": r"\bzoom",
    "handheld": r"hand-?held",
}
TRIAGE = {"tek_eylem": "Temporal drift", "bitis_durumu": "Temporal drift", "kamera_celiski": "Camera failure",
          "kelime_corbasi": "Style drift", "ayrinti": "Style drift", "hareketsiz_ozne": "Temporal drift"}
TR_OZET = {
    "bos_bolum": "boş bölüm", "tek_eylem": "birden fazla eylem", "kamera_celiski": "çelişen kamera talimatı",
    "bitis_durumu": "bitiş durumu yok", "kelime_corbasi": "anahtar kelime çorbası",
    "ayrinti": "ayrıntı yetersiz", "avoid_ozel": "Avoid plana özel değil",
    "hareketsiz_ozne": "özne tamamen hareketsiz (durağan plan kamerayı sabitler, özneyi dondurmaz)",
    "ortam_hareketi": "ortamda hareket yok",
    "kart_eksik": "teknik kart kavramı eksik",
}


def _bolum(metin: str, no: str) -> str:
    m = re.search(rf"^## {re.escape(no)}\..*?(?=^## |\Z)", metin, re.MULTILINE | re.DOTALL)
    return m.group(0).strip() if m else ""


@functools.lru_cache(maxsize=1)
def capp_kurallari() -> str:
    """Istemin kural blogu: CAPP referanslarinin ilgili bolumleri (dosyalar degisirse yeni surecte guncel)."""
    uretim = URETIM.read_text(encoding="utf-8") if URETIM.exists() else ""
    sablon = SABLONLAR.read_text(encoding="utf-8") if SABLONLAR.exists() else ""
    parcalar = [_bolum(uretim, n) for n in URETIM_BOLUMLERI] + [_bolum(sablon, n) for n in SABLON_BOLUMLERI]
    return "\n\n".join(p for p in parcalar if p)


@functools.lru_cache(maxsize=1)
def _triage_satirlari() -> dict[str, str]:
    metin = _bolum(URETIM.read_text(encoding="utf-8"), "7") if URETIM.exists() else ""
    satirlar = {}
    for s in metin.splitlines():
        m = re.match(r"^- ([A-Za-z ]+?) failure|^- ([A-Za-z ]+?) drift", s)
        if m:
            ad = (m.group(1) + " failure") if m.group(1) else (m.group(2) + " drift")
            satirlar[ad] = s[2:].strip()
    return satirlar


def _cumlecikler(metin: str) -> list[str]:
    return [p for p in re.split(r"(?<=[.;,])\s+", metin) if p.strip()]


def kamera_aileleri(metin: str) -> set[str]:
    aileler = set()
    for c in _cumlecikler(metin):
        if _OLUMSUZ_RE.search(c):
            continue
        aileler |= {ad for ad, desen in KAMERA_AILELERI.items() if re.search(desen, c, re.IGNORECASE)}
    return aileler


def _corba_mu(metin: str) -> bool:
    parcalar = [p.strip() for p in re.split(r"[,;]", metin) if p.strip()]
    if len(parcalar) < CORBA_EN_AZ_PARCA:
        return False
    kisa = sum(1 for p in parcalar if len(p.split()) <= CORBA_KISA_KELIME)
    return kisa / len(parcalar) > CORBA_ORAN


def _kok(sozcuk: str) -> str:
    s = sozcuk.lower().strip("'-")
    s = s[:-2] if s.endswith("'s") else s
    return s[:-1] if len(s) > 4 and s.endswith("s") and not s.endswith("ss") else s


def ayrinti_ogeleri(metin: str) -> set[str]:
    """Ayrik icerik sozcukleri (kok): 4+ harf, islev ve genel sozcuk degil."""
    kokler = {_kok(w) for w in _SOZCUK_RE.findall(str(metin or ""))}
    return {k for k in kokler if len(k) >= 4 and k not in _ISLEV and k not in _GENEL}


def _cumle_sayisi(metin: str) -> int:
    return len([c for c in re.split(r"(?<=[.!?])\s+", str(metin or "").strip()) if len(c.split()) >= 3])


def _ayrinti_eksikleri(bolumler: dict[str, str]) -> list[str]:
    eksik = []
    for k, (en_az_kelime, en_az_oge) in AYRINTI_ESIKLERI.items():
        metin = str(bolumler.get(k) or "")
        kelime, oge = len(metin.split()), len(ayrinti_ogeleri(metin))
        if kelime < en_az_kelime or oge < en_az_oge:
            eksik.append(f"{k} has {kelime} words and {oge} concrete details (needs at least {en_az_kelime} words and "
                         f"{en_az_oge} concrete details)")
    ozne = str(bolumler.get("subject_action") or "")
    if _cumle_sayisi(ozne) < OZNE_EN_AZ_CUMLE:
        eksik.append(f"subject_action needs at least {OZNE_EN_AZ_CUMLE} full sentences")
    if not _GORUNUR_RE.search(ozne):
        eksik.append("subject_action needs visible detail of the subject (face, eyes, hands, expression, skin or surface "
                     "texture)")
    return eksik


def avoid_maddeleri(metin: str) -> list[str]:
    return [m.strip(" .") for m in re.split(r"[,;\n]", str(metin or "")) if m.strip(" .")]


def _avoid_eksigi(bolumler: dict[str, str]) -> str:
    """Avoid en az AVOID_EN_AZ_MADDE madde; en az AVOID_EN_AZ_OZEL tanesi plana ozel (ozne ya da ortam sozcugu tasir)."""
    maddeler = avoid_maddeleri(bolumler.get("avoid") or "")
    plan = set()
    for k in ("subject_action", "environment", "subject_etiket", "environment_etiket"):
        plan |= ayrinti_ogeleri(bolumler.get(k) or "")
    ozel = [m for m in maddeler if ayrinti_ogeleri(m) & plan]
    if len(maddeler) >= AVOID_EN_AZ_MADDE and len(ozel) >= AVOID_EN_AZ_OZEL:
        return ""
    return (f"avoid has {len(maddeler)} items, {len(ozel)} of them specific to this shot. Give at least "
            f"{AVOID_EN_AZ_MADDE} comma separated items; at least {AVOID_EN_AZ_OZEL} must be specific to this shot and "
            "name its subject or setting (for example the wrong version of this character's eyes, or a modern object "
            "that would break this place).")


def _olumlu_cumlecikler(metin: str) -> list[str]:
    return [c for c in _cumlecikler(str(metin or "")) if not _OLUMSUZ_RE.search(c)]


def hareketsiz_mi(metin: str) -> bool:
    """Tam hareketsizlik ifadesi var mi (motionless, stands still, frozen, does not move ...)."""
    return bool(_HAREKETSIZ_RE.search(str(metin or "")))


def eylem_var_mi(metin: str) -> bool:
    """Olumsuz olmayan bir cumlecikte, hareketsizlik ifadesinin disinda kucuk bir fiziksel eylem fiili var mi."""
    return any(_EYLEM_RE.search(_HAREKETSIZ_RE.sub(" ", c)) for c in _olumlu_cumlecikler(metin))


def ortam_hareketi_var_mi(bolumler: dict[str, str]) -> bool:
    metin = " ".join(str(bolumler.get(k) or "") for k in ("environment", "camera_motion", "end_state", "lighting_atmosphere"))
    return any(_ORTAM_HAREKET_RE.search(c) for c in _olumlu_cumlecikler(metin))


def _hareket_hatalari(bolumler: dict[str, str]) -> list[dict[str, str]]:
    hatalar: list[dict[str, str]] = []
    ozne = str(bolumler.get("subject_action") or "")
    if ozne.strip() and hareketsiz_mi(ozne) and not eylem_var_mi(ozne):
        hatalar.append({"kural": "hareketsiz_ozne", "mesaj": "subject_action freezes the subject (motionless / stands still / "
                        "frozen). A locked-off camera does not mean a frozen subject: give at least one small physical "
                        "action (breath fogging, a slow turn of the head, a hand tightening, clothing moving in the wind)."})
    if any(str(bolumler.get(k) or "").strip() for k in ("environment", "camera_motion")) and not ortam_hareketi_var_mi(bolumler):
        hatalar.append({"kural": "ortam_hareketi", "mesaj": "Nothing moves in the environment. Add at least one ambient motion "
                        "in environment or camera_motion (falling snow, lapping waves, drifting smoke, flickering light)."})
    return hatalar


def oz_denetim(bolumler: dict[str, str]) -> list[dict[str, str]]:
    """Dusen kurallar: [{'kural', 'mesaj' (Ingilizce, modele)}]; bos liste = gecti."""
    hatalar: list[dict[str, str]] = []
    bos = [k for k in ZORUNLU if not str(bolumler.get(k) or "").strip()]
    if bos:
        hatalar.append({"kural": "bos_bolum", "mesaj": f"Empty sections: {', '.join(bos)}. Fill every field."})
    eylem = str(bolumler.get("subject_action") or "")
    if len(_SIRA_RE.findall(eylem)) > SIRA_EN_FAZLA:
        hatalar.append({"kural": "tek_eylem", "mesaj": "subject_action chains several actions (more than one then/after that/"
                        "finally). Give the start state and ONE dominant physical change; drop the rest."})
    kamera = str(bolumler.get("camera_motion") or "")
    aileler = kamera_aileleri(kamera)
    if _SABIT_RE.search(kamera) and aileler:
        hatalar.append({"kural": "kamera_celiski", "mesaj": f"camera_motion is both static and moving ({', '.join(sorted(aileler))}). "
                        "Choose one."})
    elif len(aileler) > KAMERA_EN_FAZLA_AILE:
        hatalar.append({"kural": "kamera_celiski", "mesaj": f"camera_motion mixes {len(aileler)} camera moves "
                        f"({', '.join(sorted(aileler))}). Specify one camera move (truck + pan is the only allowed pair)."})
    if len(str(bolumler.get("end_state") or "").split()) < BITIS_EN_AZ_KELIME:
        hatalar.append({"kural": "bitis_durumu", "mesaj": "end_state must describe the observable end of the clip: changed pose, "
                        "gaze, prop position and camera state."})
    eksik = _ayrinti_eksikleri(bolumler)
    if eksik:
        hatalar.append({"kural": "ayrinti", "mesaj": "Too little concrete detail: " + "; ".join(eksik) + ". Add observable "
                        "detail (materials, textures, shapes, positions, small movements) in full sentences; keep the "
                        "single dominant action."})
    hatalar.extend(_hareket_hatalari(bolumler))
    avoid_mesaj = _avoid_eksigi(bolumler)
    if avoid_mesaj:
        hatalar.append({"kural": "avoid_ozel", "mesaj": avoid_mesaj})
    corba = [k for k in DENETLENEN if _corba_mu(str(bolumler.get(k) or ""))]
    if corba:
        hatalar.append({"kural": "kelime_corbasi", "mesaj": f"Keyword soup in {', '.join(corba)}. Rewrite as full declarative "
                        "sentences with concrete observable detail."})
    return hatalar


def yalniz_yumusak(hatalar: list[dict[str, str]]) -> bool:
    """Hatalarin hepsi yumusak kural mi (bos liste degil)."""
    return bool(hatalar) and all(h.get("kural") in YUMUSAK_KURALLAR for h in hatalar)


def geri_bildirim(hatalar: list[dict[str, str]]) -> str:
    """Modele ikinci tur icin Ingilizce geri bildirim + ilgili §7 kayma duzeltmesi."""
    triage = _triage_satirlari()
    satirlar = ["Self-check failed. Fix only these problems and return the complete JSON again:"]
    satirlar += [f"- {h['mesaj']}" for h in hatalar]
    duzeltme = list(dict.fromkeys(triage.get(TRIAGE.get(h["kural"], ""), "") for h in hatalar))
    if any(duzeltme):
        satirlar += ["Studio failure triage:"] + [f"- {d}" for d in duzeltme if d]
    return "\n".join(satirlar)


def tr_ozet(hatalar: list[dict[str, str]]) -> str:
    return ", ".join(dict.fromkeys(TR_OZET.get(h["kural"], h["kural"]) for h in hatalar))

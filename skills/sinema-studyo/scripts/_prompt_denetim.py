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
          "kelime_corbasi": "Style drift"}
TR_OZET = {
    "bos_bolum": "boş bölüm", "tek_eylem": "birden fazla eylem", "kamera_celiski": "çelişen kamera talimatı",
    "bitis_durumu": "bitiş durumu yok", "kelime_corbasi": "anahtar kelime çorbası",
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
    corba = [k for k in DENETLENEN if _corba_mu(str(bolumler.get(k) or ""))]
    if corba:
        hatalar.append({"kural": "kelime_corbasi", "mesaj": f"Keyword soup in {', '.join(corba)}. Rewrite as full declarative "
                        "sentences with concrete observable detail."})
    return hatalar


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

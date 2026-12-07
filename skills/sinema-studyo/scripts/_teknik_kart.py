"""Teknik kart secici: planin alanlarindan (move, size, angle, lighting, lens) kod ile en fazla N kart secer.

Kartlar references/teknik-dosyalari.json (kamera, isik, lens, tur, ...) ve references/plan-sozlugu.json (olcek, aci)
dosyalarindadir. Secimi model degil kod yapar: ayni plan her zaman ayni kartlari verir. Model yalniz kisa notlari
(`notlar`) bilgi olarak alir; kart plana aykiri bir sey eklemez. Varsayilan kapali: FF_TEKNIK_KART bos ya da 0 ise
girdiye hicbir sey girmez, mevcut girdi imzalari degismez.

FF_TEKNIK_KART degerleri: "" / "0" kapali, "2" iki kart, "5" bes kart, "5f" bes kart + benzerlerinden fark notu.

FF_TEKNIK_KART_KOD (Faz 3, ayni degerler): kartlarin kavramlari kodla denetlenir (`eksik_kontroller`, yumusak kural
`kart_eksik`) ve ikinci turda da eksikse kartin istem parcasi ilgili bolume kodla eklenir (`tamamla`).
"""
from __future__ import annotations

import functools
import json
import os
import re
from pathlib import Path
from typing import Any

REFERANSLAR = Path(__file__).resolve().parent.parent / "references"
ORTAM_ADI = "FF_TEKNIK_KART"
KOD_ORTAM_ADI = "FF_TEKNIK_KART_KOD"
GECERLI_YUVALAR = (2, 5)
NOT_BUTCESI_KARAKTER = 7000
ALAN_SINIRI = {"fragment": 320, "pitfall": 300, "check": 160, "differs_from": 300}
_MOD_RE = re.compile(r"^(\d)(f?)$")

# Kamera hareketi: sirali oncelik (ozel olan once). Plan "move" metninde ilk eslesen kart secilir.
KAMERA_DESENLERI: tuple[tuple[str, str], ...] = (
    ("kamera-hizli-pan", r"whip.?pan|swish"),
    ("kamera-dolly-zoom", r"dolly.?zoom|vertigo"),
    ("kamera-ani-zoom", r"crash.?zoom|snap.?zoom|(?:quick|fast|sudden|rapid|abrupt)\W+(?:\w+\W+){0,2}zoom"),
    ("kamera-ters-takip", r"reverse.?track|walk.?and.?talk|backward.?track"),
    ("kamera-alcak-takip", r"low.?track"),
    ("kamera-onden-gecis", r"push.?past"),
    ("kamera-snorricam", r"snorri|body.?mounted"),
    ("kamera-fpv-drone", r"\bfpv\b"),
    ("kamera-steadicam", r"steadicam|gimbal"),
    ("kamera-el-kamerasi", r"hand.?held"),
    ("kamera-orbit", r"orbit"),
    ("kamera-ark", r"\barc\b|arcs\b|arcing"),
    ("kamera-vinc-yukari", r"crane\W+(?:\w+\W+){0,2}(?:up|rise|rising|ascen\w+)|(?:rising|raising|ascending)\W+crane|jib\W+up"),
    ("kamera-drone-yaklasma", r"drone|aerial"),
    ("kamera-dolly-yaklasma", r"dolly.?in|push.?in|creep|slow dolly|dolly forward|glides? forward"),
    ("kamera-takip-plani", r"track|follow"),
    ("kamera-paralaks", r"parallax|slider|\bslide"),
    ("kamera-yavas-zoom", r"zoom"),
    ("kamera-yukari-tilt", r"tilt.?up|tilts? up"),
    ("kamera-yatay-egim", r"dutch.?(roll|tilt)|camera roll"),
    ("kamera-icinden-gecis", r"pass.?through"),
    ("kamera-ozne-bakis", r"first.?person|\bpov\b|point of view"),
    ("kamera-sabit-plan", r"locked.?off|static|tripod|fixed camera|still camera"),
)

# Isik: planin lighting/mood metninde gecis sirasina gore en fazla iki kart.
ISIK_DESENLERI: tuple[tuple[str, str], ...] = (
    ("isik-dusuk-anahtar", r"low.?key"),
    ("isik-yuksek-anahtar", r"high.?key"),
    ("isik-chiaroscuro", r"chiaroscuro"),
    ("isik-rembrandt", r"rembrandt"),
    ("isik-kenar-isigi", r"\brim\b|kicker"),
    ("isik-arka-isik", r"back.?light"),
    ("isik-siluet", r"silhouette"),
    ("isik-mum", r"candle"),
    ("isik-neon-pratik", r"neon"),
    ("isik-pratik", r"practical|lantern|oil.?lamp|\blamp\b"),
    ("isik-pencere", r"window light|through (?:a |the )?window"),
    ("isik-altin-saat", r"golden hour|magic hour"),
    ("isik-mavi-saat", r"blue hour"),
    ("isik-hacimsel", r"volumetric|god rays|light shafts|shafts of light"),
    ("isik-sert", r"hard light|harsh light"),
    ("isik-yumusak", r"soft light|diffused|softbox"),
    ("isik-yan", r"side.?light"),
    ("isik-ust", r"top light|overhead light"),
    ("isik-alttan", r"under.?light|lit from below"),
    ("isik-motive", r"motivated"),
    ("isik-split", r"split light"),
    ("isik-gobo", r"gobo|shadow pattern"),
)

LENS_DESENLERI: tuple[tuple[str, str], ...] = (
    ("lens-anamorfik", r"anamorphic"),
    ("lens-balikgozu", r"fisheye"),
    ("lens-makro", r"\bmacro\b"),
    ("lens-egim-kaydirma", r"tilt.?shift"),
    ("lens-bolunmus-diyopter", r"split.?diopter"),
)

# Olcek kisaltmalari (buyuk harf, kelime siniri) -> sozluk "en" adi.
OLCEK_KISALTMA = {"EWS": "Extreme wide shot", "WS": "Wide shot", "MWS": "Medium wide shot", "MS": "Medium shot",
                  "MCU": "Medium close-up", "CU": "Close-up", "ECU": "Extreme close-up", "OTS": "Over-the-shoulder"}
ACI_EK_DESENLERI: tuple[tuple[str, str], ...] = (
    ("Rear three-quarter view", r"rear three.?quarter"),
    ("Three-quarter side view", r"three.?quarter"),
    ("Point of view", r"\bpov\b"),
    ("Over-the-shoulder", r"\bots\b"),
    ("Bird's-eye view", r"bird"),
    ("Worm's-eye view", r"worm"),
    ("Overhead top-down", r"top.?down|overhead (?:shot|view|angle)"),
)


def _slug(metin: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", str(metin).lower()).strip("-")


def _sade(metin: str) -> str:
    """Kucuk harf, harf-rakam disi her sey tek bosluk, iki yanda bosluk: ' low angle '."""
    return " " + " ".join(re.findall(r"[a-z0-9]+", str(metin or "").lower())) + " "


def _kart(ham: dict[str, Any]) -> dict[str, Any]:
    return {"id": ham["id"], "kategori": ham["kategori"], "ad_en": ham["ad_en"], "ad_tr": ham["ad_tr"],
            "nasil_calisir": ham["nasil_calisir"], "benzerlerden_fark": ham["benzerlerden_fark"],
            "tuzaklar": ham["tuzaklar"], "istem_parcasi": ham.get("istem_parcasi", ""),
            "kontrol": list(ham.get("kontrol") or [])}


@functools.lru_cache(maxsize=1)
def _kartlar() -> dict[str, dict[str, Any]]:
    teknik = json.loads((REFERANSLAR / "teknik-dosyalari.json").read_text(encoding="utf-8"))["teknikler"]
    sozluk = json.loads((REFERANSLAR / "plan-sozlugu.json").read_text(encoding="utf-8"))
    sonuc: dict[str, dict[str, Any]] = {}
    for t in teknik:
        sonuc[t["id"]] = _kart(t)
    for onek, kategori, liste in (("olcek", "olcek", sozluk["olcekler"]), ("aci", "aci", sozluk["acilar"])):
        for o in liste:
            kimlik = f"{onek}-{_slug(o['en'])}"
            sonuc[kimlik] = _kart({**o, "id": kimlik, "kategori": kategori, "ad_en": o["en"]})
    return sonuc


def kartlari_yukle() -> list[dict[str, Any]]:
    """Tum kartlar (kopya), dosya sirasiyla."""
    return [dict(k) for k in _kartlar().values()]


def mod_oku(deger: str | None) -> tuple[int, bool]:
    """FF_TEKNIK_KART degeri -> (yuva sayisi, fark notu acik mi). Gecersiz ya da kapali: (0, False)."""
    eslesme = _MOD_RE.match(str(deger or "").strip().lower())
    if not eslesme or int(eslesme.group(1)) not in GECERLI_YUVALAR:
        return 0, False
    return int(eslesme.group(1)), bool(eslesme.group(2))


def _en_erken(metin: str, adaylar: list[tuple[str, str]], ham: str = "") -> str | None:
    """adaylar: (kimlik, regex). Metinde en erken eslesen, esitlikte en uzun eslesen kimlik; yoksa None."""
    en_iyi: tuple[int, int, str] | None = None
    for kimlik, desen in adaylar:
        m = re.search(desen, metin, re.IGNORECASE)
        if m:
            aday = (m.start(), -(m.end() - m.start()), kimlik)
            en_iyi = aday if en_iyi is None or aday < en_iyi else en_iyi
    return en_iyi[2] if en_iyi else None


def _sozluk_kart(metin: str, onek: str, kategori: str, kisaltma: dict[str, str], ek_desen: tuple[tuple[str, str], ...]) -> str | None:
    """Plan metninde olcek/aci kartini bulur: sozluk adi, kisaltma ya da ek desen; en erken konum kazanir."""
    adaylar: list[tuple[str, str]] = []
    for ham in _kartlar().values():
        if ham["kategori"] != kategori:
            continue
        adaylar.append((ham["id"], re.escape(_sade(ham["ad_en"]).strip()).replace(r"\ ", r"[\s\-]+")))
    sade = _sade(metin).strip()
    bulunan = _en_erken(sade, adaylar)
    konumlar: list[tuple[int, int, str]] = []
    if bulunan:
        m = re.search(dict(adaylar)[bulunan], sade)
        if m:
            konumlar.append((m.start(), -(m.end() - m.start()), bulunan))
    for kisa, ad in kisaltma.items():
        m = re.search(rf"\b{kisa}\b", metin)
        if m:
            konumlar.append((m.start(), -(m.end() - m.start()), f"{onek}-{_slug(ad)}"))
    for ad, desen in ek_desen:
        m = re.search(desen, metin, re.IGNORECASE)
        if m:
            konumlar.append((m.start(), -(m.end() - m.start()), f"{onek}-{_slug(ad)}"))
    gecerli = [k for k in konumlar if k[2] in _kartlar()]
    return min(gecerli)[2] if gecerli else None


def _lens_karti(lens_mm: int | None, metin: str) -> str | None:
    kimlik = _en_erken(metin, list(LENS_DESENLERI))
    if kimlik:
        return kimlik
    if not lens_mm:
        return None
    for ust, ad in ((17, "lens-ultra-genis"), (28, "lens-genis-24"), (40, "lens-orta-genis-35"), (65, "lens-normal-50"),
                    (110, "lens-portre-85"), (160, "lens-tele-135")):
        if lens_mm <= ust:
            return ad
    return "lens-uzun-tele-200"


def _isik_kartlari(metin: str, en_fazla: int = 2) -> list[str]:
    bulunan: list[tuple[int, str]] = []
    for kimlik, desen in ISIK_DESENLERI:
        m = re.search(desen, metin, re.IGNORECASE)
        if m:
            bulunan.append((m.start(), kimlik))
    return [k for _, k in sorted(bulunan)][:en_fazla]


def sec(plan: dict[str, Any], kilitli_lens_mm: int | None, yuva: int) -> list[str]:
    """Plandan en fazla `yuva` kart kimligi. Oncelik: kamera, olcek, aci, isik, lens, ikinci isik. Belirlenimci."""
    if yuva <= 0:
        return []
    move = str(plan.get("move") or "")
    size = str(plan.get("size") or "")
    angle = str(plan.get("angle") or "")
    isik_metni = " ".join(str(plan.get(k) or "") for k in ("lighting", "mood"))
    lens_metni = " ".join(str(plan.get(k) or "") for k in ("lens", "size", "action"))
    kamera = next((k for k, d in KAMERA_DESENLERI if re.search(d, move, re.IGNORECASE)), None)
    olcek = _sozluk_kart(size, "olcek", "olcek", OLCEK_KISALTMA, ())
    aci = _sozluk_kart(angle, "aci", "aci", {}, ACI_EK_DESENLERI)
    isik = _isik_kartlari(isik_metni)
    lens = _lens_karti(kilitli_lens_mm, lens_metni)
    sirali = [kamera, olcek, aci, isik[0] if isik else None, lens, isik[1] if len(isik) > 1 else None]
    secilen: list[str] = []
    for kimlik in sirali:
        if kimlik and kimlik in _kartlar() and kimlik not in secilen:
            secilen.append(kimlik)
    return secilen[:yuva]


def _kisalt(metin: str, sinir: int) -> str:
    metin = " ".join(str(metin or "").split())
    return metin if len(metin) <= sinir else metin[: sinir - 1].rstrip() + "…"


def notlar(kimlikler: list[str], fark: bool) -> list[dict[str, str]]:
    """Modele giden kisa notlar. Alan adlari Ingilizcedir; fragment hazir Ingilizce istem parcasidir."""
    sonuc: list[dict[str, str]] = []
    for kimlik in kimlikler:
        kart = _kartlar().get(kimlik)
        if not kart:
            continue
        not_ = {"technique": kart["ad_en"], "fragment": _kisalt(kart["istem_parcasi"], ALAN_SINIRI["fragment"]),
                "pitfall": _kisalt(kart["tuzaklar"], ALAN_SINIRI["pitfall"]),
                "check": _kisalt(" / ".join(kart["kontrol"]), ALAN_SINIRI["check"])}
        if fark:
            not_["differs_from"] = _kisalt(kart["benzerlerden_fark"], ALAN_SINIRI["differs_from"])
        sonuc.append(not_)
    return sonuc


def ayar_notlari(plan: dict[str, Any], kilitli_lens_mm: int | None, ortam: str | None = None) -> list[dict[str, str]] | None:
    """Kapaliysa None (girdiye hicbir sey eklenmez); aciksa secilen kartlarin notlari. `ortam` None ise FF_TEKNIK_KART okunur."""
    yuva, fark = mod_oku(os.environ.get(ORTAM_ADI) if ortam is None else ortam)
    if yuva == 0:
        return None
    return notlar(sec(plan, kilitli_lens_mm, yuva), fark)


# ---------------------------------------------------------------- Faz 3: kodla denetim ve ekleme

@functools.lru_cache(maxsize=1)
def kontrolleri_yukle() -> dict[str, list[dict[str, str]]]:
    """references/teknik-kontrol.json: {kart kimligi: [{bolum, desen, mesaj}]}."""
    ham = json.loads((REFERANSLAR / "teknik-kontrol.json").read_text(encoding="utf-8"))
    return {k: [dict(x) for x in v] for k, v in ham["kontroller"].items()}


def kod_kimlikleri(plan: dict[str, Any], kilitli_lens_mm: int | None, ortam: str | None = None) -> list[str]:
    """FF_TEKNIK_KART_KOD kapaliysa []; aciksa plandan secilen kart kimlikleri (yalniz kontrolu olanlar anlamlidir)."""
    yuva, _ = mod_oku(os.environ.get(KOD_ORTAM_ADI) if ortam is None else ortam)
    return sec(plan, kilitli_lens_mm, yuva) if yuva else []


def _eksik_olanlar(bolumler: dict[str, str], kimlikler: list[str]) -> list[tuple[str, dict[str, str]]]:
    sonuc = []
    for kimlik in kimlikler:
        for kontrol in kontrolleri_yukle().get(kimlik, []):
            if not re.search(kontrol["desen"], str(bolumler.get(kontrol["bolum"]) or ""), re.IGNORECASE):
                sonuc.append((kimlik, kontrol))
    return sonuc


def eksik_kontroller(bolumler: dict[str, str], kimlikler: list[str]) -> list[dict[str, str]]:
    """Kart kavrami bolumde yoksa [{'kural': 'kart_eksik', 'mesaj'}]; kontrolu olmayan ya da bilinmeyen kart sessizdir."""
    return [{"kural": "kart_eksik", "mesaj": k["mesaj"]} for _, k in _eksik_olanlar(bolumler, kimlikler)]


def _cumle(metin: str) -> str:
    metin = metin.strip()
    return metin if metin.endswith((".", "!", "?")) else metin + "."


def tamamla(bolumler: dict[str, str], kimlikler: list[str], denetle=None) -> tuple[dict[str, str], list[str]]:
    """Kavrami eksik kalan kartlarin istem parcasini ilgili bolumun sonuna ekler; (yeni bolumler, eklenen kimlikler).

    Girdi degismez. `denetle(bolumler) -> set[str]` verilirse ekleme bu kurallar kumesine yeni bir kural katiyorsa geri alinir."""
    yeni = dict(bolumler)
    eklenen: list[str] = []
    for kimlik in kimlikler:
        eksik = _eksik_olanlar(yeni, [kimlik])
        kart = _kartlar().get(kimlik)
        if not eksik or not kart or not kart["istem_parcasi"]:
            continue
        bolum = eksik[0][1]["bolum"]
        aday = {**yeni, bolum: f"{_cumle(str(yeni.get(bolum) or ''))} {_cumle(kart['istem_parcasi'])}".strip()}
        if denetle is not None and denetle(aday) - denetle(yeni):
            continue
        yeni = aday
        eklenen.append(kimlik)
    return yeni, eklenen

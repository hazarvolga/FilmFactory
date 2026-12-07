"""H3 prompt zenginlestirme: plan metninden yerel dil modeliyle bolumlu Ingilizce prompt (sinema.py prompt).

Yapi CAPP referanslarindan gelir (`_prompt_denetim.capp_kurallari`: capp-ai-production §2/3/4/7/8, capp-templates §10);
sira: continuity lock, kadraj, ozne ve tek baskin eylem, mekan, kamera (bitis durumu, sure ve en-boy icinde), isik ve
atmosfer, kalite, negatif kisitlar. Basliklar Hazar'in referans promptundaki gibidir.
Model yalniz bolum metinlerini JSON olarak yazar; metni kod birlestirir. Belirlenimci oz-denetim (_prompt_denetim)
duserse model bir kez geri bildirimle yeniden yazar; yine duserse kayit yazilmaz, cekime eski kurucu gider.
Kodun belirlenimci ekledikleri:
- "Continuity lock:" paragrafi (karakter, mekan, saat, donem, capture_lock continuity.json'dan; modele guvenilmez),
- sure ve en-boy cumlesi (Camera Motion icinde),
- LOOK=0 temiz kaynak cumlesi (Image Quality), Avoid listesine filmin kacinilacaklari,
- uzun tire temizligi, Avoid disindaki olumlu grain/renk ifadelerinin silinmesi, 7000 karakter siniri.
Kayit plandaki `prompt_zengin` alanidir; `prompt_override` yonetmenindir ve buraya hic yazilmaz.
Tazelik: kayittaki `girdi_imzasi` bugunku girdinin sha256'si ile ayniysa taze, degilse bayat.
"""
from __future__ import annotations

import datetime
import functools
import hashlib
import json
import re
import urllib.request
from pathlib import Path
from typing import Any, Callable

import _bulut_kullanim
import _google_bulut
import _isik_cevirici
import _karakter
import _kayitsiz_esya
import _look_dna
import _mlx_istemci
import _ortak
import _prompt_saglayici
import _prompt_denetim
import _senaryo
import _teknik_kart
import _yorumcu

MAKS_KARAKTER = 7000
MAX_TOKEN = 2600
ZAMAN_ASIMI_SN = 600
SICAKLIK = 0.3
# Ikinci tur (geri bildirimli) istekte tekrar cezasi: model Avoid maddelerini donguyle tekrarlayip sinira carpiyordu.
TEKRAR_CEZASI = 0.5
# Avoid dongusunde kesilen yanittan kurtarma: tekrarsiz ilk maddeler tutulur.
AVOID_EN_FAZLA_MADDE = 16
_TAM_ALAN_RE = re.compile(r'"(\w+)"\s*:\s*"((?:[^"\\]|\\.)*)"')
_KESIK_ALAN_RE = re.compile(r'"(\w+)"\s*:\s*"((?:[^"\\]|\\.)*)$')
_YINELEME_RE = re.compile(r"\b(\w+)\s+\1\b", re.IGNORECASE)
PLAN_ALANLARI = ("action", "start_state", "end_prompt", "size", "angle", "move", "slices", "audio", "lighting", "mood",
                 "lens_mm", "lens")
ORNEK_KLASORU = Path(__file__).resolve().parent.parent / "references"
ORNEK_DESENI = "prompt-ornek-*.json"
ORNEK_UYARISI = ("EXAMPLE INPUT. Do not copy this example's content (its characters, place, objects, light or action); "
                 "copy only its level of detail and its structure.")
BOLUM_ANAHTARLARI = ("kadraj", "subject_action", "environment", "camera_motion", "end_state", "lighting_atmosphere",
                     "image_quality", "avoid")
ETIKET_ANAHTARLARI = ("subject_etiket", "environment_etiket")
BASLIK = {
    "subject_action": "Subject & Action", "environment": "Environment", "lighting_atmosphere": "Lighting & Atmosphere",
    "camera_motion": "Camera Motion & Dynamics", "sureklilik": "Continuity lock", "image_quality": "Image Quality",
    "avoid": "Avoid / Negative constraints",
}
SIRA = ("sureklilik", "kadraj", "subject_action", "environment", "camera_motion", "lighting_atmosphere", "image_quality", "avoid")
# Acilis karesi (FLUX) icin durağan bolumler: subject_action bitise giden degisimi tasidigi icin girmez (I6).
DURAGAN = ("sureklilik", "kadraj", "environment", "lighting_atmosphere", "image_quality")
ETIKET_ICIN = {"subject_action": "subject_etiket", "environment": "environment_etiket"}
TEMIZ_KAYNAK = "Clean neutral source for a separate color pass: no film grain, no color filter, no LUT look, no color grade."
VARSAYILAN_YASAK = ("no watermark", "no text", "no subtitles", "no logos")

SEMA = {"type": "object", "additionalProperties": False, "required": [*BOLUM_ANAHTARLARI, *ETIKET_ANAHTARLARI],
        "properties": {k: {"type": "string"} for k in (*BOLUM_ANAHTARLARI, *ETIKET_ANAHTARLARI)}}

ALANLAR = """Return JSON only, with these string fields (they follow the studio prompt architecture below):
- kadraj: shot size and composition: size and its change, angle, lens focal length in mm, depth of field (f-stop),
  what is sharp and what melts into blur. If LOCKED_LENS_MM is given use exactly that focal length; use ASPECT_RATIO
  as the aspect ratio. Do not restate the continuity lock; the studio adds it.
- subject_etiket / environment_etiket: short title-case labels (max 8 words).
- subject_action: at least two full sentences. The character or subject state at the start with visible detail (face,
  eyes, hands, expression, skin, or the surface texture of an object or landscape); the ONE dominant physical change
  (one-action rule). Do not chain several actions. Even in a locked-off or static shot the subject is alive and
  never frozen: give at least one small physical action (breath fogging, a slow turn of the head, a hand tightening, clothing
  moving in the wind). Never write motionless, stands still, frozen or does not move as the whole action.
- environment: the place, foreground occlusion, textures and registered props.
- camera_motion: ONE camera move, its speed and stability over one continuous take. Name at least one ambient motion
  here or in environment (falling snow, lapping waves, drifting smoke, flickering light), even when the camera is
  locked-off.
- end_state: the observable end of the clip: changed pose, gaze, prop position, background and camera state.
- lighting_atmosphere: motivated light sources, direction, the observable colour and quality of the light (for example
  warm amber oil-lamp glow, cold blue moonlight), contrast described as what the eye sees, air, particles.
- image_quality: photorealism, textures, dynamic range; clean neutral source.
- avoid: at least 6 comma separated negative constraints that protect this shot; at least 2 of them must name this
  shot's own subject or setting (the wrong version of this character, creature, object or place), not only generic
  items like anatomy, anachronism or watermark.
- PERIOD AND MATERIAL REALISM: name the era of the registered setting once, then describe each prop by how it was
  actually made in that era (material, craft marks, wear, patina, small imperfections). No object, material or
  finish from a later era may appear; put the likely anachronisms for this shot into `avoid`.
- PHYSICAL INTEGRITY: for every important prop state in one sentence that it is a single intact piece, resting on a
  real surface, with nothing floating, duplicated or detached (no parts hanging in the air).
- OBJECT-ONLY SHOTS (REGISTERED has no character): no hands or people; all motion comes from the object itself and its
  surroundings (flowing material, a flame's flicker, light moving across glass or metal, slow drifting particles)
  and obeys real gravity and light.
Hard rules:
- Use ONLY the characters, place, time and objects in REGISTERED. Never invent a new character, person, crowd, creature,
  location or object. If REGISTERED has no character, show no person at all.
- The director's plan may be Turkish: translate its meaning faithfully into concrete English cinematography.
- PROPER NAME LOCK: Never idiomatically mistranslate registered character, location or object proper names (for example keep "Deli Marangoz" or "the carpenter Deli Marangoz", never "Mad Hatter"; keep "Diyavol Pasa", never "Devil Pasha").
- Never ask for film grain, colour grading, LUTs, teal-and-orange, vintage tint or a colour filter outside `avoid`;
  colour is a separate pass. No tint, palette or colour cast words.
- No Kelvin numbers, lighting ratios, light fixture or brand names, and no director or cinematographer names: describe
  what is visible instead.
- Full declarative sentences, no keyword soup, no em dashes, no camera brands, no on-screen text."""


ORNEK_ACIKLAMASI = """Two worked examples follow as earlier turns, deliberately of different kinds (a night interior with
one character, a daytime exterior landscape with no character). They show the required level of detail and the
structure only. Do not copy their content: no character, place, object, light or action from an example may appear in
your answer unless it is also in the final input. Write only about the REGISTERED identities and the PLAN of the final
input, at the same level of concrete detail."""


def sistem_metni() -> str:
    """Rol + alanlar + ornek aciklamasi + stüdyonun CAPP kurallari (referans dosyalarindan, kopya degil)."""
    return ("You write one rich, sectioned ENGLISH prompt for a photorealistic image-to-video model (MiniMax Hailuo 3).\n"
            f"{ALANLAR}\n\n{ORNEK_ACIKLAMASI}\n\nSTUDIO RULES (CAPP references):\n{_prompt_denetim.capp_kurallari()}")


@functools.lru_cache(maxsize=1)
def _ornek_ciftleri() -> tuple[tuple[str, str], ...]:
    """references/prompt-ornek-*.json: (girdi, cikti) JSON metinleri. Kod icine gomulmez; dosya yoksa ornek yok."""
    ciftler = []
    for yol in sorted(ORNEK_KLASORU.glob(ORNEK_DESENI)):
        veri = json.loads(yol.read_text(encoding="utf-8"))
        ciftler.append((json.dumps(veri["girdi"], ensure_ascii=False, indent=1),
                        json.dumps(veri["cikti"], ensure_ascii=False)))
    return tuple(ciftler)


def ornek_mesajlari() -> list[dict[str, str]]:
    mesajlar: list[dict[str, str]] = []
    for girdi, cikti in _ornek_ciftleri():
        mesajlar += [{"role": "user", "content": f"{ORNEK_UYARISI}\n{girdi}"}, {"role": "assistant", "content": cikti}]
    return mesajlar


_TIRE_RE = re.compile(r"\s*—\s*")
# grain yalniz goruntu baglaminda (ahsap/kum/pirinc "grain"i ve "grain of the oak" masumdur); renk tonu ifadeleri
# (tint, palette, desaturated, muted tones, color cast) silinir, isik rengi tarifi ("warm amber lamplight") kalir.
_RENK_RE = re.compile(
    r"\b(film grain|grainy|(?:add(?:ed)?|heavy|fine|subtle|light|organic|analog(?:ue)?|digital) (?:film )?grain(?! of\b)"
    r"|grain (?:texture|overlay|structure|effect)|tint(?:ed)?|palette|desaturat\w*|muted (?:\w+ )?tones?"
    r"|colou?r (?:tones?|cast|wash)|monochrom\w*|teal[- ]and[- ]orange|teal[- ]orange|luts?|colou?r[- ]grad(?:e|ed|ing)|vintage (?:tint|look|filter)"
    r"|sepia(?: tone)?|bleach[- ]bypass|colou?r filter|cross[- ]process(?:ed|ing)?|film (?:stock )?emulation)\b", re.IGNORECASE)
_OLUMSUZ_RE = re.compile(r"\b(no|zero|without|not|never|free of|avoid|avoids|avoiding|non|none)\b", re.IGNORECASE)
_INSAN_RE = re.compile(
    r"\b(man|men|woman|women|person|people|figure|human|humans|face|faces|eyes|hand|hands|sailor|sailors|crew|child|children"
    r"|boy|girl|soldier|soldiers|watcher|he|she|his|her|someone|crowd)\b", re.IGNORECASE)
_TR_HARF = set("ğüşıöçĞÜŞİÖÇ")


class ZenginPromptHatasi(Exception):
    """kod: 2 girdi, 409 var olan kayit, 422 bos/uzun metin, 502 model yaniti, 503 model erisimi."""

    def __init__(self, kod: int, mesaj: str) -> None:
        super().__init__(mesaj)
        self.kod = kod
        self.mesaj = mesaj


# ---------------------------------------------------------------- dosyalar

def _shotlist_yolu(film: Path) -> Path:
    return Path(film) / "03_previz" / "shotlist.json"


def _shotlist(film: Path) -> dict[str, Any]:
    return _ortak.json_oku(_shotlist_yolu(film), {"shots": []}) or {"shots": []}


def _cont(film: Path) -> dict[str, Any]:
    return _ortak.json_oku(Path(film) / "continuity.json", {}) or {}


def plan_bul(film: Path, shot_id: str) -> dict[str, Any]:
    plan = next((s for s in _shotlist(film).get("shots") or [] if s.get("id") == shot_id), None)
    if plan is None:
        raise ZenginPromptHatasi(2, f"shotlist'te plan yok: {shot_id}")
    return plan


def _simdi() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")


# ---------------------------------------------------------------- girdi ve imza

def _sahne_metni(film: Path, shot: dict[str, Any]) -> str:
    sahneler = (_senaryo.yukle(film) or {}).get("sahneler") or []
    sahne = next((s for s in sahneler if shot.get("id") in (s.get("planlar") or [])), None)
    if sahne is None and shot.get("scene") not in (None, ""):
        sahne = next((s for s in sahneler if str(s.get("no")) == str(shot["scene"]) or s.get("id") == shot["scene"]), None)
    if not sahne:
        return ""
    parca = [sahne.get(k) for k in ("baslik", "slugline", "olay") if sahne.get(k)]
    return " | ".join(str(p).strip() for p in parca)[:1200]


def _kimlik(cont: dict[str, Any], grup: str, kid: str, eksik: list[str]) -> dict[str, str] | None:
    if kid not in (cont.get(grup) or {}):
        eksik.append(f"{grup}.{kid}")
        return None
    return {"id": kid, "tarif": _ortak.sureklilik_tarifi(cont[grup][kid]).strip()}


def _kacinilacaklar(ham: Any) -> list[str]:
    """kacinilacaklar_en metindir ("no people, no crew"); eski kayitlarda liste olabilir. Metin harf harf dolasilmaz (B-04)."""
    maddeler = ham.split(",") if isinstance(ham, str) else list(ham or [])
    return [str(x).strip() for x in maddeler if str(x).strip()]


def girdi_kur(film: Path, shot: dict[str, Any], cont: dict[str, Any] | None = None,
              sl: dict[str, Any] | None = None) -> dict[str, Any]:
    """Modele giden ve imzalanan girdi. Kayitsiz kimlik ZenginPromptHatasi(2)."""
    film = Path(film)
    cont = _cont(film) if cont is None else cont
    sl = _shotlist(film) if sl is None else sl
    eksik: list[str] = []
    karakterler = [k for k in (_kimlik(cont, "characters", c, eksik) for c in shot.get("characters") or []) if k]
    nesneler = [k for k in (_kimlik(cont, "objects", p, eksik) for p in shot.get("props") or []) if k]
    mekan = _kimlik(cont, "locations", shot["location"], eksik) if shot.get("location") else None
    saat = _kimlik(cont, "time_of_day", shot["time"], eksik) if shot.get("time") else None
    if eksik:
        raise ZenginPromptHatasi(2, f"{shot.get('id')}: continuity.json'da tanimsiz kimlik(ler): {', '.join(eksik)}")
    as_raw = shot.get("asset_state")
    as_liste = [as_raw] if isinstance(as_raw, str) else list(as_raw or [])
    as_map = cont.get("asset_states") or {}
    durumlar = [(v.strip() if isinstance(v, str) else json.dumps(v, ensure_ascii=False, sort_keys=True))
                for v in (as_map.get(a) for a in as_liste) if v]
    import cekim_kuyrugu   # gec ice aktarma: cekim_kuyrugu bu modulu ice aktarir
    dna = _look_dna.yukle(film) or {}
    yasakli = dna.get("yasakli_terimler") if isinstance(dna.get("yasakli_terimler"), list) else []
    plan_alanlari = {k: shot[k] for k in PLAN_ALANLARI if shot.get(k) not in (None, "", [])}
    kilitli_lens = lens_kilidi(shot, dna)
    plan_kacin = _kacinilacaklar(shot.get("kacinilacaklar_en"))
    if shot.get("insan_yok") and not any("no people" in x.lower() for x in plan_kacin):
        plan_kacin = [*plan_kacin, "no people", "no humans", "no crew"]
    film_kacin = _kacinilacaklar(cont.get("kacinilacaklar_en"))
    tum_kacin = list(film_kacin)
    mevcut_kacin_low = {x.lower() for x in tum_kacin}
    for x in plan_kacin:
        if x.lower() not in mevcut_kacin_low:
            mevcut_kacin_low.add(x.lower())
            tum_kacin.append(x)
    girdi = {
        "plan": plan_alanlari,
        "sure_s": shot.get("duration_s"),
        "aspect": en_boy(shot, sl, dna),
        "kilitli_lens_mm": kilitli_lens,
        "sahne": _sahne_metni(film, shot),
        "look_dna": _look_dna.dna_prompt_parca(film, shot) if _look_dna.yukle(film) else "",
        "donem": _ortak.donem(cont),
        "kimlikler": {"characters": karakterler, "location": mekan, "time": saat, "objects": nesneler, "asset_states": durumlar},
        "gorsel_kurallar": cont.get("gorsel_kurallar") or {},
        "capture_lock": str(cont.get("capture_lock") or ""),
        "kacinilacaklar": tum_kacin,
        "yasakli_terimler": [str(x) for x in yasakli if str(x).strip()],
        "koru_adlar": karakter_adlari(cont),
        # Kurucunun belirlenimci kilitleri (durum, yerlesim, insan, fizik, referans): metne kodla eklenir, imzaya girer.
        "kilit_kuyrugu": cekim_kuyrugu.zengin_kilit_kuyrugu(shot, cont, film),
        "referanslar": [r["ref_mod"] for r in cekim_kuyrugu.ref_mod_ozeti(shot, cont)],
    }
    # Teknik kart notlari (FF_TEKNIK_KART): kapaliyken anahtar hic eklenmez, boylece mevcut girdi imzalari degismez.
    notlar = _teknik_kart.ayar_notlari(plan_alanlari, kilitli_lens)
    girdi = {**girdi, "teknik_notlari": notlar} if notlar else girdi
    # Kodla denetlenen/eklenen kartlar (FF_TEKNIK_KART_KOD): kapaliyken anahtar yoktur, imza degismez.
    kod_kartlari = _teknik_kart.kod_kimlikleri(plan_alanlari, kilitli_lens)
    return {**girdi, "teknik_kod": kod_kartlari} if kod_kartlari else girdi


_MM_RE = re.compile(r"\b(\d{2,3})\s?mm\b", re.IGNORECASE)
_EN_BOY_RE = re.compile(r"\b(?:\d(?:\.\d{1,2})?:1|16:9|9:16|4:3|3:2|1:1|21:9|4:5)\b")


def lens_kilidi(shot: dict[str, Any], dna: dict[str, Any]) -> int | None:
    """Plan (`lens_mm` ya da `lens`) ya da Look DNA (`dp_lens_kilidi.odak_araligi_mm`) bir odak veriyorsa o (mm)."""
    for alan in ("lens_mm", "lens"):
        v = shot.get(alan)
        if isinstance(v, (int, float)) and not isinstance(v, bool) and 8 <= v <= 400:
            return int(v)
        m = _MM_RE.search(str(v or ""))
        if m:
            return int(m.group(1))
    odaklar = ((dna or {}).get("dp_lens_kilidi") or {}).get("odak_araligi_mm") or []
    if any(isinstance(x, (int, float)) and not isinstance(x, bool) and 10 <= x <= 300 for x in odaklar):
        import _blender_sahne_kur   # gec ice aktarma: olcek/odak secimi Blender sahne kurucusuyla ayni
        return int(_blender_sahne_kur._lens_mm_sec(shot.get("size") or "", dna))
    return None


def en_boy(shot: dict[str, Any], sl: dict[str, Any], dna: dict[str, Any]) -> str:
    """Plan > shotlist > Look DNA (`dp_lens_kilidi.en_boy_orani`) > 16:9."""
    dna_oran = str(((dna or {}).get("dp_lens_kilidi") or {}).get("en_boy_orani") or "").strip()
    for aday in (shot.get("aspect"), shot.get("aspect_ratio"), sl.get("aspect"), sl.get("aspect_ratio"), dna_oran):
        if str(aday or "").strip():
            return str(aday).strip()
    return "16:9"


def kadraj_kilitle(kadraj: str, girdi: dict[str, Any]) -> tuple[str, list[str]]:
    """Kilitli lens ve en-boy kadrajda modelce degistirilemez: farkli odak ve oranlar kilitli degerle degisir, kilitli
    lens hic yoksa eklenir. (metin, uyarilar)."""
    uyarilar: list[str] = []
    lens = girdi.get("kilitli_lens_mm")
    if lens:
        farkli = sorted({m for m in _MM_RE.findall(kadraj) if int(m) != int(lens)})
        if farkli:
            kadraj = _MM_RE.sub(f"{lens}mm", kadraj)
            uyarilar.append(f"Kadraj: modelin lensi ({', '.join(m + 'mm' for m in farkli)}) plandaki/Look DNA'daki "
                            f"{lens}mm lensle değiştirildi.")
        elif not _MM_RE.search(kadraj):
            kadraj = f"{kadraj.rstrip(' .')}, {lens}mm lens."
            uyarilar.append(f"Kadraj: kilitli {lens}mm lens eklendi.")
    oran = str(girdi.get("aspect") or "")
    farkli_oran = sorted({m for m in _EN_BOY_RE.findall(kadraj) if m != oran})
    if oran and farkli_oran:
        kadraj = _EN_BOY_RE.sub(oran, kadraj)
        uyarilar.append(f"Kadraj: en-boy oranı ({', '.join(farkli_oran)}) plandaki {oran} ile değiştirildi.")
    return kadraj, uyarilar


def karakter_adlari(cont: dict[str, Any]) -> list[str]:
    """Isik ceviricisi beyaz listesi: karakter kimlikleri ve adlari (cekim_kuyrugu._karakter_adlari ile ayni)."""
    adlar: list[str] = []
    for kimlik, kayit in (cont.get("characters") or {}).items():
        adlar.append(str(kimlik))
        if isinstance(kayit, dict):
            adlar.extend(str(kayit[a]) for a in ("name", "ad", "display_name") if kayit.get(a))
    return adlar


def isik_temizle(metin: str, girdi: dict[str, Any]) -> tuple[str, list[str]]:
    """Kutuphane 09 §4: Kelvin, oran, ekipman/marka ve yonetmen/DP adlari gozlenebilir karsiliga cevrilir ya da silinir;
    filmin `yasakli_terimler` listesi temizlenir. (metin, temizlenen terimler)."""
    ek, koru = girdi.get("yasakli_terimler") or [], girdi.get("koru_adlar") or []
    if not metin or not _isik_cevirici.yasakli_terim_tara(metin, ek_yasaklar=ek, koru_adlar=koru):
        return metin, []
    sonuc = _isik_cevirici.metin_temizle(metin, ek_yasaklar=ek, koru_adlar=koru)
    temiz = re.sub(r"\s+([,.;])", r"\1", re.sub(r"\s{2,}", " ", sonuc["metin"])).strip(" ,;")
    temiz = re.sub(r"(^|[.!?]\s+)([a-z])", lambda m: m.group(1) + m.group(2).upper(), temiz)
    return temiz, list(sonuc["temizlenen"])


def girdi_imzasi(girdi: dict[str, Any]) -> str:
    kanonik = json.dumps(girdi, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(kanonik.encode("utf-8")).hexdigest()


def tazelik(film: Path, shot: dict[str, Any], cont: dict[str, Any] | None = None) -> str:
    """'yok' | 'taze' | 'bayat'. Girdi kurulamiyorsa (kayitsiz kimlik) veya `bayat=True` ise kayit bayat sayilir."""
    kayit = shot.get("prompt_zengin")
    if not isinstance(kayit, dict) or not str(kayit.get("metin") or "").strip():
        return "yok"
    if kayit.get("bayat") is True:
        return "bayat"
    cont_etkin = _cont(film) if cont is None else cont
    import _plan_bagla

    plan_imza = _plan_bagla.prompt_zengin_girdi_imzasi(shot, cont_etkin)
    kayitli_plan_imza = str(kayit.get("plan_girdi_imzasi") or "").strip()
    if kayitli_plan_imza and kayitli_plan_imza != plan_imza:
        return "bayat"
    if kayit.get("girdi_imzasi") == plan_imza:
        return "taze"
    try:
        guncel = girdi_imzasi(girdi_kur(film, shot, cont_etkin))
    except ZenginPromptHatasi:
        return "bayat"
    return "taze" if kayit.get("girdi_imzasi") == guncel else "bayat"


def taze_kayit(film: Path | None, shot: dict[str, Any], cont: dict[str, Any] | None = None) -> dict[str, Any] | None:
    if film is None or not shot.get("prompt_zengin"):
        return None
    return shot["prompt_zengin"] if tazelik(film, shot, cont) == "taze" else None


def acilis_bolumleri(kayit: dict[str, Any] | None) -> dict[str, str]:
    """Acilis karesine girebilecek bolumler: kadraj, environment, lighting_atmosphere, image_quality. Eylem
    (subject_action), kamera, bitis ve Avoid girmez; TEMIZ_KAYNAK cumlesi duser (FLUX olumsuzlamayi anlamaz, M9)."""
    bolumler = (kayit or {}).get("bolumler") or {}
    sonuc = {k: str(bolumler.get(k) or "").strip() for k in DURAGAN if k != "sureklilik"}
    sonuc["image_quality"] = re.sub(r"\s{2,}", " ", sonuc["image_quality"].replace(TEMIZ_KAYNAK, "")).strip()
    return sonuc if (sonuc["environment"] or sonuc["lighting_atmosphere"]) else {}


def duragan_metin(kayit: dict[str, Any] | None, kilit_satiri: bool = True) -> str:
    """FLUX still icin durağan bolumler (basliksiz): kilit, kadraj, mekan, isik, kalite. Yoksa ''.
    Ozne kimligi kilit satirindan gelir; eylem degisimi girmez (I6).

    kilit_satiri=False: `gorsel kare` kimligi referans gorsellerinden ve kendi kurallarindan kurar; kilit satiri girmez."""
    acilis = acilis_bolumleri(kayit)
    if not acilis:
        return ""
    bolumler = (kayit or {}).get("bolumler") or {}
    parca = list(acilis.values())
    kilit = str(bolumler.get("sureklilik") or "").strip() if kilit_satiri else ""
    if kilit:
        parca.insert(0, f"Continuity lock: {kilit}")
    return " ".join(p if p.endswith((".", "!", "?")) else p + "." for p in parca if p)


# ---------------------------------------------------------------- model

def _uc() -> _prompt_saglayici.UcAyari | None:
    """FF_PROMPT_* ortam degiskenleri birlikte verilmisse OpenAI uyumlu uc (BYOK), degilse None (yerel MLX-Serve)."""
    try:
        return _prompt_saglayici.ayar()
    except _prompt_saglayici.SaglayiciHatasi as exc:
        raise ZenginPromptHatasi(exc.kod, exc.mesaj) from None


def _google_secimi() -> str:
    """Ayarda prompt_modeli `google:<model>` ise o secim (BYOK env'den once gelir: acik secim kazanir), degilse ''."""
    secili = str(_ortak.ayarlar().get("prompt_modeli") or "").strip()
    return secili if _google_bulut.secim_mi(secili) else ""


def saglayici_adi() -> str:
    """'google' | 'openai_uyumlu' | 'mlx' (anahtar ve adres icermez)."""
    if _google_secimi():
        return "google"
    try:
        return "openai_uyumlu" if _uc() else "mlx"
    except ZenginPromptHatasi:
        return "gecersiz_ayar"


def model_durumu() -> tuple[str, bool]:
    """(model, sunucuda var mi). BYOK ucu varsa onun modeli (ag cagrisi yok). Yoksa yerel secim:
    ayar `prompt_modeli` > mevcut Qwen (`kod_modeli`) > ilk hazir sohbet modeli."""
    google = _google_secimi()
    if google:  # acik Google secimi: (secim, anahtar var mi); yerel/BYOK'a dusmez
        return google, _google_bulut.kurulu_mu()
    try:
        uc = _uc()
    except ZenginPromptHatasi:
        return "", False
    if uc:
        return uc.model, True
    ayar = _ortak.ayarlar()
    secili = str(ayar.get("prompt_modeli") or "").strip() or str(ayar.get("kod_modeli") or "")
    try:
        ms = _mlx_istemci.modeller_listele(timeout=3, urlopen_fn=urllib.request.urlopen)
    except _mlx_istemci.MlxHatasi:
        return secili, False
    sohbet = [m for m in ms if "chat" in (m.get("capabilities") or [])]
    if any(m.get("id") == secili for m in sohbet):
        return secili, True
    if not sohbet:
        return secili, False
    return sorted(sohbet, key=lambda m: m.get("state") != "ready")[0]["id"], True


def model_sec() -> str:
    return model_durumu()[0]


def llm_cagir(govde: dict[str, Any], gonder: Callable[[dict[str, Any]], dict[str, Any]] | None = None) -> dict[str, Any]:
    """Tek cagri noktasi (OpenAI uyumlu sohbet govdesi): FF_PROMPT_* verilmisse o uc, degilse yerel MLX-Serve."""
    if gonder is not None:
        return gonder(govde)
    if _google_bulut.secim_mi(govde.get("model")):
        try:
            return _google_bulut.sohbet(govde, govde["model"], is_turu="prompt")
        except _prompt_saglayici.SaglayiciHatasi as exc:
            raise ZenginPromptHatasi(exc.kod, exc.mesaj) from None
    uc = _uc()
    if uc:
        return _prompt_saglayici.sohbet(govde, uc)
    ham, _ = _mlx_istemci.post_json("/v1/chat/completions", govde, timeout=ZAMAN_ASIMI_SN, urlopen_fn=urllib.request.urlopen)
    return json.loads(ham)


def _istem(girdi: dict[str, Any]) -> str:
    k = girdi["kimlikler"]
    kayitli = {"characters": k["characters"], "location": k["location"], "time": k["time"], "objects": k["objects"],
               "asset_states": k["asset_states"]}
    plan_soz = " ".join(str(v) for v in (girdi.get("plan") or {}).values() if isinstance(v, str))
    kilitler = _yorumcu.ozel_ad_kilitleri(f"{plan_soz} {girdi.get('sahne') or ''}", baglam=k)
    govde = {"REGISTERED": kayitli, "PLAN": girdi["plan"], "SCENE": girdi["sahne"], "DURATION_S": girdi["sure_s"],
             "ASPECT_RATIO": girdi["aspect"], "LOCKED_LENS_MM": girdi.get("kilitli_lens_mm"), "LOOK_DNA": girdi["look_dna"], "PERIOD": girdi["donem"],
             "VISUAL_RULES": girdi["gorsel_kurallar"], "FILM_AVOID": girdi["kacinilacaklar"]}
    if kilitler:
        govde["PROPER_NAME_LOCK"] = kilitler
    if girdi.get("teknik_notlari"):
        govde["TECHNIQUE_NOTES"] = girdi["teknik_notlari"]
    return json.dumps(govde, ensure_ascii=False, indent=1)


TEKNIK_KURALI = """TECHNIQUE_NOTES (final input only) are reference notes for the techniques this shot's PLAN already names.
Use a note's fragment as wording inspiration written in your own sentences, never as a copied block, and guard against
its pitfall in the matching section. A note never overrides PLAN, REGISTERED, LOCKED_LENS_MM or ASPECT_RATIO and never
adds a technique, move, light, lens or colour the PLAN does not contain. Notes carry no focal length or aspect ratio."""


def _govde(model: str, girdi: dict[str, Any], ek_mesajlar: list[dict[str, str]] = ()) -> dict[str, Any]:
    sistem = sistem_metni() + (f"\n\n{TEKNIK_KURALI}" if girdi.get("teknik_notlari") else "")
    govde = {"model": model, "temperature": SICAKLIK, "max_tokens": MAX_TOKEN,
             "messages": [{"role": "system", "content": sistem}, *ornek_mesajlari(),
                          {"role": "user", "content": _istem(girdi)}, *ek_mesajlar],
             "response_format": {"type": "json_schema", "json_schema": {"name": "h3_prompt_zengin", "strict": True, "schema": SEMA}}}
    return {**govde, "frequency_penalty": TEKRAR_CEZASI} if ek_mesajlar else govde


def _cozumle(ham: str) -> str:
    try:
        return json.loads(f'"{ham}"')
    except ValueError:
        return ham.replace('\\"', '"')


COP_MADDE_EN_AZ_HARF = 3


def cop_madde_mi(madde: str) -> bool:
    """Avoid maddesi cop mu: 3 harften az ("j", "v.", "ab") ya da harfsiz ("12", "--")."""
    return sum(ch.isalpha() for ch in str(madde or "")) < COP_MADDE_EN_AZ_HARF


def avoid_kurtar(metin: str) -> str:
    """Kesik Avoid metninden tekrarsiz, yinelemesiz tam maddeler (son yarim madde atilir), en fazla AVOID_EN_FAZLA_MADDE."""
    maddeler = [m.strip() for m in metin.split(",")][:-1]
    tutulan: list[str] = []
    for m in maddeler:
        if not cop_madde_mi(m) and m.lower() not in {t.lower() for t in tutulan} and not _YINELEME_RE.search(m):
            tutulan.append(m)
    return ", ".join(tutulan[:AVOID_EN_FAZLA_MADDE]) + ("." if tutulan else "")


def kesik_kurtar(icerik: str) -> dict[str, str] | None:
    """Yanit Avoid icinde kesildiyse (diger zorunlu bolumler tam) bolum sozlugu; degilse None."""
    kesik = _KESIK_ALAN_RE.search(icerik)
    if not kesik or kesik.group(1) != "avoid":
        return None
    veri = {k: _cozumle(v) for k, v in _TAM_ALAN_RE.findall(icerik[:kesik.start()])}
    veri["avoid"] = avoid_kurtar(_cozumle(kesik.group(2)))
    if any(not str(veri.get(k) or "").strip() for k in BOLUM_ANAHTARLARI):
        return None
    return {k: str(veri.get(k) or "").strip() for k in (*BOLUM_ANAHTARLARI, *ETIKET_ANAHTARLARI)}


class KesikYanit(ValueError):
    """finish_reason=length; Avoid icinde kesildiyse `kurtarilan` dolu."""

    def __init__(self, kurtarilan: dict[str, str] | None):
        super().__init__("model yaniti kesildi")
        self.kurtarilan = kurtarilan


def dogrula(yanit: dict[str, Any]) -> dict[str, str]:
    """Model yanitindan bolum sozlugu; semaya uymazsa ValueError."""
    secim = yanit["choices"][0]
    if secim.get("finish_reason") == "length":
        raise KesikYanit(kesik_kurtar(str((secim.get("message") or {}).get("content") or "")))
    veri = json.loads(secim["message"]["content"])
    if not isinstance(veri, dict):
        raise ValueError("yanit bir nesne degil")
    bos = [k for k in BOLUM_ANAHTARLARI if not isinstance(veri.get(k), str) or not veri[k].strip()]
    if bos:
        raise ValueError(f"bos ya da eksik bolum: {', '.join(bos)}")
    return {k: str(veri.get(k) or "").strip() for k in (*BOLUM_ANAHTARLARI, *ETIKET_ANAHTARLARI)}


class OzDenetimHatasi(ZenginPromptHatasi):
    """Oz-denetim geri bildirimli ikinci turda da dustu: kayit yazilmaz, cekime eski kurucu gider.
    son_deneme: modelin son bolumleri (teshis icin; plan kaydina yazilmaz, BYOK anahtari maskeli)."""

    def __init__(self, kod: int, mesaj: str, son_deneme: dict[str, str] | None = None) -> None:
        super().__init__(kod, mesaj)
        self.son_deneme = dict(son_deneme or {})


class ElleKorunduHatasi(ZenginPromptHatasi):
    """Model cagrisi surerken yonetmen plani elle kaydetti: toplu/pilot yolu elle kaydi ezmez (409)."""


H3_ALAN_ISARETLERI = ("integrated_multimodal_description:", "overall_soundscape:", "non_diegetic_music:", "<Picture 1>",
                      "<Picture 2>")


def h3_sarmali_mi(metin: str) -> bool:
    """Metin zaten H3 alanlarini (resim basligi, ses alanlari) tasiyor mu; tasiyorsa ikinci kez sarmalanmaz."""
    return any(i in str(metin or "") for i in H3_ALAN_ISARETLERI)


def kisalt(metin: str, sinir: int) -> str:
    metin = " ".join(str(metin or "").split())
    return metin if len(metin) <= sinir else metin[: sinir - 1].rstrip() + "…"


def _maskeli(bolumler: dict[str, str]) -> dict[str, str]:
    """Teshis ciktisi icin model bolumleri; BYOK anahtari (model yansitsa bile) *** olur."""
    try:
        uc = _uc()
    except ZenginPromptHatasi:
        uc = None
    anahtarlar = [a for a in (uc.anahtar if uc else "", _google_bulut._anahtar()) if a]

    def temizle(v: Any) -> str:
        s = str(v)
        for a in anahtarlar:
            s = _prompt_saglayici._maskele(s, a)
        return s

    return {k: temizle(v) for k, v in bolumler.items()}


def model_bolumleri(model: str, girdi: dict[str, Any], gonder=None) -> tuple[dict[str, str], list[dict[str, str]], list[str]]:
    """(bolumler, ilk turun dusen kurallari, ek uyarilar). Bozuk JSON bir kez yeniden istenir (ikincisinde 502); oz-denetim
    duserse hatalar modele bir kez geri verilir. Ikinci turdan sonra yalniz yumusak kural (ayrinti, avoid_ozel) kalirsa
    kayit uyariyla yazilir; ikinci tur kesilir/bozulursa ve ilk deneme yalniz yumusak kuraldan dustuyse ilk deneme kullanilir.
    Sert kural ikinci turda da kalirsa OzDenetimHatasi 422; erisim hatasi 503."""
    ek: list[dict[str, str]] = []
    sema_hakki, ilk_hatalar = 1, []
    ilk_deneme: dict[str, str] | None = None
    kurtarma: list[str] = []
    while True:
        try:
            bolumler = dogrula(llm_cagir(_govde(model, girdi, ek), gonder))
        except KesikYanit as exc:
            if exc.kurtarilan is None:
                if ilk_deneme is not None and _prompt_denetim.yalniz_yumusak(ilk_hatalar):
                    return ilk_deneme, ilk_hatalar, [f"İkinci deneme kullanılamadı ({exc}); ilk deneme kullanıldı."]
                if sema_hakki == 0:
                    raise ZenginPromptHatasi(502, f"Dil modelinin yaniti iki denemede de semaya uymadi: {exc}") from exc
                sema_hakki -= 1
                continue
            bolumler = exc.kurtarilan
            kurtarma = ["Model yanıtı Avoid listesinde tekrar döngüsüyle kesildi; tamamlanmış bölümler kurtarıldı, "
                        "Avoid tekrarsız ilk maddelere indirildi."]
        except _prompt_saglayici.SaglayiciHatasi as exc:
            raise ZenginPromptHatasi(exc.kod, exc.mesaj) from None
        except _mlx_istemci.MlxHatasi as exc:
            raise ZenginPromptHatasi(503, exc.mesaj) from exc
        except OSError as exc:
            raise ZenginPromptHatasi(503, f"Yerel dil modeline ulasilamadi (MLX-Serve kapali olabilir): {exc}") from exc
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            if ilk_deneme is not None and _prompt_denetim.yalniz_yumusak(ilk_hatalar):
                return ilk_deneme, ilk_hatalar, [f"İkinci deneme kullanılamadı ({exc}); ilk deneme kullanıldı."]
            if sema_hakki == 0:
                raise ZenginPromptHatasi(502, f"Dil modelinin yaniti iki denemede de semaya uymadi: {exc}") from exc
            sema_hakki -= 1
            continue
        bolumler = _maskeli(bolumler)  # saglayici anahtari yansirsa geri bildirime, ciktiya ve plana hic girmez
        temiz = {k: _tire(v) for k, v in bolumler.items()}
        hatalar = [*_prompt_denetim.oz_denetim(temiz), *_teknik_kart.eksik_kontroller(temiz, girdi.get("teknik_kod") or [])]
        if not hatalar:
            return bolumler, ilk_hatalar, kurtarma
        if ilk_deneme is not None:
            if _prompt_denetim.yalniz_yumusak(hatalar):
                return bolumler, ilk_hatalar, [*kurtarma, f"Öz-denetim ikinci turda da uyardı ({_prompt_denetim.tr_ozet(hatalar)}); "
                                               "kayıt yine de yazıldı."]
            raise OzDenetimHatasi(422, f"Öz-denetim geri bildirimden sonra da düştü ({_prompt_denetim.tr_ozet(hatalar)}); "
                                       "zengin prompt yazılmadı, çekime eski kurucu prompt gider.",
                                  son_deneme=_maskeli(bolumler))
        ilk_deneme, ilk_hatalar = bolumler, hatalar
        ek = [{"role": "assistant", "content": json.dumps(bolumler, ensure_ascii=False)},
              {"role": "user", "content": _prompt_denetim.geri_bildirim(hatalar)}]


# ---------------------------------------------------------------- birlestirme

def _tire(metin: str) -> str:
    return re.sub(r"\s{2,}", " ", _TIRE_RE.sub(", ", metin)).strip()


def _cumlecikler(metin: str) -> list[str]:
    return [p for p in re.split(r"(?<=[.;,])\s+", metin) if p.strip()]


# Renk sifati bir ismin onundeyse yalniz sifat silinir ("a blurred teal haze" -> "a blurred haze"); ardindaki sozcuk
# renk/goruntu isimlerinden biriyse (palette, tones, texture...) cumlecik butunuyle silinir.
_RENK_SIFAT_RE = re.compile(r"(?:,\s*)?\b(teal(?:-tinted)?|\w+-tinted|desaturated|monochrom(?:e|atic)|sepia|grainy)\s+(\w+)",
                            re.IGNORECASE)
_RENK_ISIMLERI = frozenset({"texture", "palette", "tones", "tone", "look", "filter", "grade", "grading", "cast", "wash",
                            "effect", "overlay", "finish", "stock", "emulation", "treatment", "orange", "film",
                            "grain"})
# "teal and wet": baglacla gelen sifat renk tarifi degil, betimlemedir; dokunulmaz.
_BAGLACLAR = frozenset({"and", "or"})
DEVAM_CUMLECIK_EN_FAZLA_SOZCUK = 3


def _renk_sifati_sil(cumlecik: str) -> tuple[str, list[str], str]:
    """(yeni cumlecik, silinen sifatlar, renk ismine bagli kalan ifade ya da ''): ikincisi cumlecigi butunuyle sildirir."""
    silinen: list[str] = []
    kalici: list[str] = []

    def degistir(m: re.Match) -> str:
        ad = m.group(2).lower()
        if ad in _BAGLACLAR:
            return m.group(0)
        if ad in _RENK_ISIMLERI:
            kalici.append(m.group(0).lstrip(", "))
            return m.group(0)
        silinen.append(m.group(1))
        return (" " if m.group(0).startswith(",") else "") + m.group(2)

    yeni = _RENK_SIFAT_RE.sub(degistir, cumlecik)
    return re.sub(r"\s{2,}", " ", yeni).strip(), silinen, (kalici[0] if kalici else "")


def _cumle_sonu(c: str) -> bool:
    return c.rstrip()[-1:] in ".!?"


def renk_temizle(metin: str) -> tuple[str, list[str]]:
    """Olumsuzlanmamis grain/renk ifadesi gecen cumlecigi siler; isim onundeki renk sifatini yalniz siler.

    Cumleyi bitiren silinen cumlecik en fazla 3 sozcukse onceki cumleciklerin devamidir; cumle isimsiz kalmasin diye
    butunuyle atilir. Cumle ortasindaki cumlecik yalniz kendisi silinir.
    (temiz metin, silinen ifadeler)."""
    kalan: list[str] = []
    silinen: list[str] = []
    cumle_bas = 0
    for ham in _cumlecikler(metin):
        c = ham
        if not _OLUMSUZ_RE.search(ham):
            c, sifatlar, kalici = _renk_sifati_sil(ham)
            silinen.extend(sifatlar)
            bulunan = _RENK_RE.search(c)
            if bulunan or kalici:
                silinen.append(bulunan.group(0) if bulunan else kalici)
                if _cumle_sonu(c) and len(c.split()) <= DEVAM_CUMLECIK_EN_FAZLA_SOZCUK:
                    del kalan[cumle_bas:]
                elif kalan and _cumle_sonu(c) and kalan[-1][-1:] in ",;":
                    kalan[-1] = kalan[-1][:-1] + "."
                if _cumle_sonu(c):
                    cumle_bas = len(kalan)
                continue
            if sifatlar and ham.lstrip().lower().startswith(sifatlar[0].lower()) and len(kalan) > cumle_bas \
                    and kalan[-1].endswith(","):
                # "a blurred, desaturated haze" -> "a blurred haze": sifat cumlecigin basindaydi, virgul de gider
                kalan[-1] = f"{kalan[-1][:-1]} {c}"
                if _cumle_sonu(c):
                    cumle_bas = len(kalan)
                continue
        kalan.append(c)
        if _cumle_sonu(c):
            cumle_bas = len(kalan)
    temiz = " ".join(kalan).strip()
    temiz = re.sub(r"[,;]\s*$", ".", temiz)
    return temiz, silinen


def _insan_var(metin: str) -> bool:
    return any(_INSAN_RE.search(c) and not _OLUMSUZ_RE.search(c) for c in _cumlecikler(metin))


def _plan_insanli(film: Path, shot: dict[str, Any]) -> bool:
    chars = _cont(film).get("characters") or {}
    return any(_karakter.karakter_turu(chars.get(c)) == "insan" for c in shot.get("characters") or [] if c in chars)


_LENS_RE = re.compile(r"\b\d{2,3}\s?mm\b", re.IGNORECASE)


def _lens_sil(metin: str) -> str:
    """Capture kilidindeki lens odagini atar (planin kadraji kendi lensini verdiginde celiski olmasin)."""
    parcalar = [p.strip() for p in metin.split(",") if p.strip() and not _LENS_RE.search(p)]
    return ", ".join(parcalar)


def sureklilik_satiri(girdi: dict[str, Any], kadraj_lensli: bool = False) -> str:
    """CAPP §2: yalniz degismez gercekler (karakter, mekan, saat, donem, kamera ailesi); kayitlardan, modelden degil.

    kadraj_lensli: planin kadraj paragrafi lens odagi veriyorsa capture kilidindeki lens odagi atilir."""
    k = girdi["kimlikler"]
    parca = [f"character {c['id']}: {c['tarif'].rstrip('.')}" for c in k["characters"] if c["tarif"]]
    for rol, kayit in (("location", k["location"]), ("time", k["time"])):
        if kayit and kayit["tarif"]:
            parca.append(f"{rol} {kayit['id']}: {kayit['tarif'].rstrip('.')}")
    if girdi.get("donem"):
        parca.append(f"period: {girdi['donem']}")
    yakalama = renk_temizle(str(girdi.get("capture_lock") or "").strip())[0].rstrip(" .")
    if kadraj_lensli:
        yakalama = _lens_sil(yakalama)
    if yakalama:
        parca.append(f"capture: {yakalama}")
    return ("; ".join(parca) + ".") if parca else ""


def sure_cumlesi(girdi: dict[str, Any]) -> str:
    sure = girdi.get("sure_s")
    sure_metni = f"{sure:g} seconds" if isinstance(sure, (int, float)) and not isinstance(sure, bool) else ""
    return " ".join(x for x in (f"Duration: {sure_metni}." if sure_metni else "",
                                f"Aspect ratio {girdi.get('aspect') or '16:9'}, one continuous take.") if x)


def _avoid(metin: str, girdi: dict[str, Any]) -> str:
    govde = ", ".join(m.strip() for m in metin.rstrip(" .").split(",") if not cop_madde_mi(m))
    kucuk = govde.lower()
    esya = _kayitsiz_esya.kimlik_yasaklari(girdi.get("kimlikler"))
    ek = [x for x in [*girdi["kacinilacaklar"], *esya, *VARSAYILAN_YASAK] if x.lower().rstrip(".") not in kucuk]
    return (govde + (", " + ", ".join(e.rstrip(".") for e in ek) if ek else "")).strip(", ") + "."


def metin_kur(bolumler: dict[str, str]) -> str:
    paragraflar = []
    for k in SIRA:
        deger = str(bolumler.get(k) or "").strip()
        if not deger:
            continue
        if k == "kadraj":
            paragraflar.append(deger)
            continue
        etiket = str(bolumler.get(ETIKET_ICIN.get(k, "")) or "").strip()
        baslik = f"{BASLIK[k]} ({etiket})" if etiket else BASLIK[k]
        paragraflar.append(f"{baslik}: {deger}")
    return "\n\n".join(paragraflar)


def _kirp(metin: str, sinir: int) -> str:
    if len(metin) <= sinir:
        return metin
    kes = metin[:sinir]
    nokta = kes.rfind(". ")
    return kes[: nokta + 1] if nokta > sinir // 3 else kes[: kes.rfind(" ")].rstrip(",;") + "."


def _oranli_kirp(yeni: dict[str, str], anahtarlar: tuple[str, ...], sinir: int, taban: int) -> dict[str, str]:
    for _ in range(4):
        fazla = len(metin_kur(yeni)) - sinir
        if fazla <= 0:
            break
        toplam = sum(len(yeni.get(k) or "") for k in anahtarlar) or 1
        oran = max(0.0, 1 - (fazla + 40) / toplam)
        yeni = {**yeni, **{k: _kirp(yeni[k], max(taban, int(len(yeni[k]) * oran))) for k in anahtarlar if yeni.get(k)}}
    return yeni


def _sinirla(bolumler: dict[str, str], uyarilar: list[str], sinir: int = MAKS_KARAKTER) -> dict[str, str]:
    """Once esnek bolumler, gerekirse kilit ve Avoid de oranli kisalir; sonda kesin denetim (metin <= sinir)."""
    toplam = len(metin_kur(bolumler))
    if toplam <= sinir:
        return bolumler
    esnek = ("subject_action", "environment", "lighting_atmosphere", "camera_motion", "kadraj", "image_quality")
    yeni = _oranli_kirp(dict(bolumler), esnek, sinir, 60)
    if len(metin_kur(yeni)) > sinir:
        yeni = _oranli_kirp(yeni, (*esnek, "sureklilik", "avoid"), sinir, 30)
    while len(metin_kur(yeni)) > sinir:          # kesin denetim: en uzun bolum kirpilir
        k = max((k for k in SIRA if yeni.get(k)), key=lambda x: len(yeni[x]))
        kisa = _kirp(yeni[k], max(0, len(yeni[k]) - (len(metin_kur(yeni)) - sinir) - 1))
        yeni = {**yeni, k: kisa if len(kisa) < len(yeni[k]) else ""}
    uyarilar.append(f"Prompt {toplam} karakterdi; bölümler orantılı kısaltıldı (sınır {sinir}).")
    return yeni


def butceye_sigdir(kayit: dict[str, Any], butce: int) -> str:
    """Kaydin metnini butceye sigdirir: model kaydi bolumlerden yeniden kurulur, elle kayit cumle sinirinda kesilir.
    Sonuc her zaman <= butce."""
    metin = str(kayit.get("metin") or "").strip()
    butce = max(0, int(butce))
    if len(metin) <= butce:
        return metin
    bolumler = kayit.get("bolumler")
    if kayit.get("kaynak") == "model" and isinstance(bolumler, dict) and bolumler:
        metin = metin_kur(_sinirla(dict(bolumler), [], sinir=butce))
    return _kirp(metin, butce) if len(metin) > butce else metin


_EYLEM_TR_ASCII = str.maketrans("çğıöşüâîûÇĞİÖŞÜÂÎÛ", "cgiosuaiucgiosuaiu")

_GEMI_NESNE_RE = re.compile(
    r"\b(?:gemi\w*|kalyon\w*|govde\w*|pruva\w*|tekne\w*|amat|ship\w*|galleon\w*|vessel\w*|hull\w*|prow\w*)\b",
    re.IGNORECASE,
)
_ALEV_EYLEM_RE = re.compile(
    r"\b(?:alevlere\s+teslim|alevler(?:in|i|le|de|den)?|alev\s+al\w*|alev\s+icinde|"
    r"yanan|yaniyor\w*|tutusan|engulfed\s+in\s+flames|on\s+fire|ablaze|burning|flames?)\b",
    re.IGNORECASE,
)
_YANGIN_OLUMSUZ_RE = re.compile(
    r"\b(?:degil\w*|yok\w*|olmadan|olmayan|olmasin|not|never|without|no\s+(?:fire|flames?))\b",
    re.IGNORECASE,
)
_BASKA_ALEV_KAYNAGI_RE = re.compile(
    r"\b(?:somine\w*|mum\w*|fener\w*|ocak\w*|mesale\w*|fitil\w*|"
    r"fireplace\w*|hearth\w*|candle\w*|lantern\w*|torch\w*|stove\w*|fuse\w*|linstock\w*)\b",
    re.IGNORECASE,
)
_ACIK_GEMI_YANGIN_RE = re.compile(
    r"\b(?:alevlere\s+teslim|yanan\s+(?:kalyon\w*|gemi\w*|ahsap\s+gemi\w*|govde\w*)|"
    r"engulfed\s+in\s+flames|burning\s+(?:galleon|ship|hull))\b",
    re.IGNORECASE,
)
_ALEV_EN_VAR_RE = re.compile(r"\b(?:flames?|fire|blazing|burning|inferno|ablaze)\b", re.IGNORECASE)


def _gemi_yangini_var_mi(kaynak_ascii: str) -> bool:
    """SK-5 P2: Yalniz gemi/kalyon/govde/pruva ve yanma/alev eylemi AYNI olumlu cumlede bagliysa True.
    Olumsuzlama (degil/yok/not/without) veya baska nesneye ait alev (somine/mum/fener/ocak/mesale/fitil) reddedilir."""
    for cumle in re.split(r"[.!?;:\n]+", kaynak_ascii):
        c = cumle.strip()
        if not c:
            continue
        if not (_GEMI_NESNE_RE.search(c) and _ALEV_EYLEM_RE.search(c)):
            continue
        if _YANGIN_OLUMSUZ_RE.search(c):
            continue
        if _BASKA_ALEV_KAYNAGI_RE.search(c) and not _ACIK_GEMI_YANGIN_RE.search(c):
            continue
        return True
    return False


_EYLEM_KORUMA_KURALLARI: tuple[tuple[str, re.Pattern[str], re.Pattern[str], str], ...] = (
    (
        "kameraya_hucum",
        re.compile(
            r"\b(?:kameraya\s+hucum\w*|kamerayi\s+yutan\b[^.\n]{0,40}\bpruva\w*|"
            r"charging\s+(?:directly\s+)?toward(?:s)?\s+(?:the\s+)?camera)\b",
            re.IGNORECASE,
        ),
        re.compile(
            r"\b(?:charging\s+(?:directly\s+)?toward(?:s)?\s+(?:the\s+)?camera|"
            r"lunging\s+toward(?:s)?\s+(?:the\s+)?camera|ramming\s+toward(?:s)?\s+(?:the\s+)?camera)\b",
            re.IGNORECASE,
        ),
        "colossal black ship prow charging directly toward the camera through towering dark waves",
    ),
    (
        "kara_sancak_direk",
        re.compile(
            r"(?=.*\bkara\s+sanca[gk]\w*)(?=.*\b(?:dire[gk]\w*|civi\w*|cakil\w*|cekic\w*))",
            re.IGNORECASE | re.DOTALL,
        ),
        re.compile(
            r"(?=.*\bblack\s+(?:banner|flag|pennant)\b)(?=.*\b(?:iron\s+spike|nail(?:ed|ing)?|hammer)\b)",
            re.IGNORECASE | re.DOTALL,
        ),
        "thick black forged iron spike driven by hammer blows pinning the black banner onto the heavy wooden main mast",
    ),
    (
        "bronz_toplar_fitil",
        re.compile(
            r"(?=.*\bbronz\s+top\w*)(?=.*\b(?:fitil\w*|guverte\w*|tavlon\w*|kor\s+gibi))",
            re.IGNORECASE | re.DOTALL,
        ),
        re.compile(
            r"(?=.*\bbronze\b)(?=.*\bcannons?\b)(?=.*\bfuses?\b)",
            re.IGNORECASE | re.DOTALL,
        ),
        "heavy cast-bronze naval cannons lined along the smoky lower gun deck with ember-glowing burning cannon fuses",
    ),
)
_ACIK_DENIZ_EN_VAR_RE = re.compile(
    r"\b(?:open\s+(?:stormy\s+)?sea|open\s+ocean|stormy\s+sea|towering\s+(?:dark\s+)?waves)\b",
    re.IGNORECASE,
)


def eylem_koru(metin: str, kaynak_metin: str, *, kontrol_metni: str | None = None) -> tuple[str, list[str]]:
    """SK-5: Kaynak metindeki doruk eylem anlarinin (gemi yangini, kameraya hucum, acik deniz, kara sancak, bronz toplar/fitil)
    Ingilizce istemden dusmesini deterministik olarak engeller. Donus: (metin, eklenen_kodlar)."""
    s = str(metin or "").strip()
    kaynak = str(kaynak_metin or "").strip()
    if not kaynak:
        return s, []
    import _plan_bagla

    kaynak_ascii = kaynak.translate(_EYLEM_TR_ASCII)
    bakilan = str(kontrol_metni if kontrol_metni is not None else s)
    eklenen_parcalar: list[str] = []
    eklenen_kodlar: list[str] = []

    if _gemi_yangini_var_mi(kaynak_ascii) and not _ALEV_EN_VAR_RE.search(bakilan):
        eklenen_parcalar.append("massive wooden hull engulfed in roaring orange flames and billowing dark smoke")
        eklenen_kodlar.append("alevler")

    for kod, tetik_re, var_re, enjeksiyon in _EYLEM_KORUMA_KURALLARI:
        if tetik_re.search(kaynak_ascii) and not var_re.search(bakilan):
            eklenen_parcalar.append(enjeksiyon)
            eklenen_kodlar.append(kod)

    if _plan_bagla.acik_deniz_plani_mi(kaynak) and not _ACIK_DENIZ_EN_VAR_RE.search(bakilan):
        eklenen_parcalar.append("vast open stormy sea with towering dark waves and no shoreline, pier, or wharf")
        eklenen_kodlar.append("acik_deniz")

    if not eklenen_parcalar:
        return s, []
    ek_str = ", ".join(eklenen_parcalar)
    if not s:
        return ek_str + ".", eklenen_kodlar
    nokta = "." if s.endswith(".") else ""
    return f"{s.rstrip(' .')}, {ek_str}{nokta}", eklenen_kodlar


def birlestir(ham: dict[str, str], girdi: dict[str, Any], insanli: bool) -> tuple[str, dict[str, str], list[str]]:
    """Model bolumlerine kodun belirlenimci eklerini uygular: (metin, bolumler, uyarilar)."""
    uyarilar: list[str] = []
    bolumler = {k: _tire(str(ham.get(k) or "")) for k in (*BOLUM_ANAHTARLARI, *ETIKET_ANAHTARLARI)}
    plan_kaynak = " ".join(str(v) for v in (girdi.get("plan") or {}).values() if isinstance(v, str)) + " " + str(girdi.get("sahne") or "")
    for k in (*BOLUM_ANAHTARLARI, *ETIKET_ANAHTARLARI):
        temiz_ad, ad_notlari = _yorumcu.ozel_ad_duzelt(bolumler[k], soz=plan_kaynak, baglam=girdi.get("kimlikler"))
        if ad_notlari:
            bolumler[k] = temiz_ad
            uyarilar.append(f"{BASLIK.get(k, k)}: hatalı özel ad çevirisi düzeltildi ({', '.join(ad_notlari)}).")
    for k in BOLUM_ANAHTARLARI:
        if k == "avoid":
            continue
        temiz, silinen = renk_temizle(bolumler[k])
        if silinen:
            uyarilar.append(f"{BASLIK.get(k, 'Kadraj')}: olumlu renk/grain ifadesi silindi ({', '.join(silinen)}); renk ayrı katmandadır.")
        temiz, cevrilen = isik_temizle(temiz, girdi)
        if cevrilen:
            uyarilar.append(f"{BASLIK.get(k, 'Kadraj')}: yasaklı terim gözlenebilir karşılığa çevrildi ya da silindi "
                            f"({', '.join(cevrilen)}).")
        bolumler[k] = temiz
    bolumler["kadraj"], kilit_uyarilari = kadraj_kilitle(bolumler["kadraj"], girdi)
    uyarilar.extend(kilit_uyarilari)
    # SK-5: Kaynak metindeki doruk eylem anlari subject_action/environment icinden dusmesin
    birlesik_eylem = f"{bolumler.get('subject_action') or ''} {bolumler.get('environment') or ''}"
    korunan_eylem, eylem_ek = eylem_koru(bolumler.get("subject_action") or "", plan_kaynak, kontrol_metni=birlesik_eylem)
    if eylem_ek:
        bolumler["subject_action"] = korunan_eylem
        uyarilar.append(f"Subject & Action: kaynak metindeki doruk eylem korunarak eklendi ({', '.join(eylem_ek)}).")
    if TEMIZ_KAYNAK not in bolumler["image_quality"]:
        bolumler["image_quality"] = f"{bolumler['image_quality'].rstrip(' .')}. {TEMIZ_KAYNAK}".lstrip(". ")
    bolumler["avoid"] = _avoid(bolumler["avoid"], girdi)
    bolumler["sureklilik"] = _tire(sureklilik_satiri(girdi, kadraj_lensli=bool(_LENS_RE.search(bolumler["kadraj"]))))
    bolumler["camera_motion"] = " ".join(x for x in (bolumler["camera_motion"].rstrip(" .") + ".",
                                                    f"End state: {bolumler['end_state'].rstrip(' .')}.",
                                                    sure_cumlesi(girdi)) if x)
    if not insanli and any(_insan_var(bolumler[k]) for k in ("kadraj", "subject_action", "environment", "camera_motion")):
        uyarilar.append("Planda insan karakter yok ama model bir insan figürü yazdı; metni gözden geçirin.")
    if any(_TR_HARF & set(bolumler[k]) for k in BOLUM_ANAHTARLARI):
        uyarilar.append("Metinde Türkçe harf kaldı; İngilizce olmayan sözcükleri gözden geçirin.")
    bolumler = _sinirla(bolumler, uyarilar)
    return metin_kur(bolumler), bolumler, uyarilar


# ---------------------------------------------------------------- uretim ve kayit

def _kart_denetle(bolumler: dict[str, str]) -> set[str]:
    """Kod eklemesinin yeni bir kural dusurup dusurmedigini anlamak icin: dusen kural adlari (kart_eksik haric)."""
    hatalar = _prompt_denetim.oz_denetim({k: _tire(v) for k, v in bolumler.items()})
    return {h["kural"] for h in hatalar} - {"kart_eksik"}


def uret(film: Path, shot_id: str, gonder=None, model: str | None = None) -> dict[str, Any]:
    """Kaydi uretir, YAZMAZ."""
    film = Path(film)
    with _bulut_kullanim.film_baglami(film):
        shot = plan_bul(film, shot_id)
        if not shot.get("action") and not shot.get("slices"):
            raise ZenginPromptHatasi(2, f"{shot_id}: 'action' ya da 'slices' bos; zenginlestirilecek plan metni yok.")
        girdi = girdi_kur(film, shot)
        secili = model or model_sec()
        ham, ilk_hatalar, ek_uyarilar = model_bolumleri(secili, girdi, gonder)
        ham, eklenen_kartlar = _teknik_kart.tamamla(ham, girdi.get("teknik_kod") or [], _kart_denetle)
        metin, bolumler, uyarilar = birlestir(ham, girdi, _plan_insanli(film, shot))
        uyarilar[:0] = ek_uyarilar
        if eklenen_kartlar:
            uyarilar.append(f"Teknik kart kavramı modelde eksik kaldı; kart parçası koda eklendi: {', '.join(eklenen_kartlar)}.")
        if ilk_hatalar:
            uyarilar.insert(0, f"Öz-denetim ilk turda düştü ({_prompt_denetim.tr_ozet(ilk_hatalar)}); model geri bildirimle yeniden yazdı.")
        if gonder is None and _prompt_saglayici.eksik_uyarisi():
            uyarilar.append(_prompt_saglayici.eksik_uyarisi())
        import _plan_bagla

        return {"metin": metin, "bolumler": bolumler, "girdi_imzasi": girdi_imzasi(girdi),
                "plan_girdi_imzasi": _plan_bagla.prompt_zengin_girdi_imzasi(shot, _cont(film)),
                "bayat": False, "bayat_neden": "", "model": secili,
                "tarih": _simdi(), "uyarilar": uyarilar, "kaynak": "model",
                "oz_denetim": {"tur": 2 if ilk_hatalar else 1, "ilk_tur_hatalari": [h["kural"] for h in ilk_hatalar]}}


def kaydet(film: Path, shot_id: str, kayit: dict[str, Any], yeniden: bool = True, var_olani_koru: bool = False,
           elle_koru: bool = False) -> dict[str, Any]:
    """`prompt_zengin` alanini kilit altinda yazar; once zaman damgali v1 yedegi alinir. prompt_override'a dokunmaz.

    elle_koru: (pilot ve toplu --bayat yolu) kilit altinda guncel kayit `kaynak: elle` ise yazmaz (ElleKorunduHatasi);
    hedefler model cagrisindan dakikalar once secildigi icin yonetmenin araya giren elle kaydi boylece korunur."""
    import _plan_bagla

    yol = _shotlist_yolu(film)
    with _ortak.dosya_kilidi(yol):
        veri = _ortak.json_oku(yol, {"shots": []}) or {"shots": []}
        hedef = next((s for s in veri.get("shots") or [] if s.get("id") == shot_id), None)
        if hedef is None:
            raise ZenginPromptHatasi(2, f"shotlist'te plan yok: {shot_id}")
        mevcut = hedef.get("prompt_zengin") if isinstance(hedef.get("prompt_zengin"), dict) else {}
        if elle_koru and mevcut.get("kaynak") == "elle":
            raise ElleKorunduHatasi(409, f"{shot_id}: model çağrısı sürerken plan elle kaydedildi; elle kayıt ezilmedi.")
        if var_olani_koru and hedef.get("prompt_zengin") and not yeniden:
            raise ZenginPromptHatasi(409, f"{shot_id}: zengin prompt zaten var; ezmek için --yeniden.")
        kaydedilecek = dict(kayit)
        if not str(kaydedilecek.get("plan_girdi_imzasi") or "").strip():
            kaydedilecek["plan_girdi_imzasi"] = _plan_bagla.prompt_zengin_girdi_imzasi(hedef, _cont(film))
        kaydedilecek.setdefault("bayat", False)
        kaydedilecek.setdefault("bayat_neden", "")
        _senaryo.yedekle_v1(yol)
        yeni = {**veri, "shots": [{**s, "prompt_zengin": kaydedilecek} if s.get("id") == shot_id else s
                                  for s in veri.get("shots") or []]}
        _ortak.json_yaz(yol, yeni)
    return dict(kaydedilecek)


def bolumlere_ayir(metin: str) -> dict[str, str]:
    """Elle yazilmis metni basliklarindan bolumlere ayirir (ilk basliksiz paragraf kadraj)."""
    ters = {v: k for k, v in BASLIK.items()}
    bolumler: dict[str, str] = {}
    for paragraf in [p.strip() for p in re.split(r"\n\s*\n", metin) if p.strip()]:
        m = re.match(r"^([A-Za-z &/]+?)(?:\s*\(([^)]*)\))?:\s*(.*)$", paragraf, re.DOTALL)
        anahtar = ters.get(m.group(1).strip()) if m else None
        if anahtar:
            bolumler[anahtar] = m.group(3).strip()
            if m.group(2) and anahtar in ETIKET_ICIN:
                bolumler[ETIKET_ICIN[anahtar]] = m.group(2).strip()
        elif "kadraj" not in bolumler and set(bolumler) <= {"sureklilik"}:
            bolumler["kadraj"] = paragraf
    return bolumler


def elle_kaydet(film: Path, shot_id: str, metin: str) -> dict[str, Any]:
    """Yonetmenin elle duzenledigi metin: kaynak 'elle', imza guncel girdiden. Pilot bunu ezmez."""
    paragraflar = re.split(r"\n\s*\n", str(metin or "").replace("\r\n", "\n"))
    metin = "\n\n".join(_tire(p) for p in paragraflar if p.strip())
    if not metin.strip():
        raise ZenginPromptHatasi(422, "Prompt metni boş olamaz.")
    if h3_sarmali_mi(metin):
        raise ZenginPromptHatasi(422, "Elle metin H3 alanlarını taşıyor (integrated_multimodal_description, "
                                      "overall_soundscape, non_diegetic_music ya da <Picture N> başlığı). Yalnız gövdeyi "
                                      "yazın; H3 sarmalayıcısını çekim kendisi ekler.")
    if len(metin) > MAKS_KARAKTER:
        raise ZenginPromptHatasi(422, f"Prompt en fazla {MAKS_KARAKTER} karakter olabilir ({len(metin)}).")
    import _plan_bagla

    film = Path(film)
    hedef_plan = plan_bul(film, shot_id)
    girdi = girdi_kur(film, hedef_plan)
    kayit = {"metin": metin.strip(), "bolumler": bolumlere_ayir(metin), "girdi_imzasi": girdi_imzasi(girdi),
             "plan_girdi_imzasi": _plan_bagla.prompt_zengin_girdi_imzasi(hedef_plan, _cont(film)),
             "bayat": False, "bayat_neden": "", "model": "", "tarih": _simdi(), "uyarilar": [], "kaynak": "elle"}
    return kaydet(film, shot_id, kayit)


def h3_plani_mi(shot: dict[str, Any]) -> bool:
    return str(shot.get("engine") or "h3").lower() == "h3" and bool(shot.get("action") or shot.get("slices"))


def hedefler(film: Path, plan: str | None = None, hepsi: bool = False, bayat: bool = False) -> tuple[list[dict], list[str]]:
    """(hedef planlar, atlanan nedenleri). bayat=True: kaydi olmayan ya da bayat MODEL kaydi olan H3 planlari; elle kayit atlanir."""
    shots = _shotlist(film).get("shots") or []
    if plan:
        return [plan_bul(film, plan)], []
    if not hepsi:
        raise ZenginPromptHatasi(2, "--plan ID ya da --hepsi verin.")
    secilen, atlanan = [], []
    cont = _cont(film)
    for s in shots:
        if not h3_plani_mi(s):
            continue
        if not bayat:
            secilen.append(s)
            continue
        durum = tazelik(film, s, cont)
        if durum == "taze":
            continue
        if durum == "bayat" and (s.get("prompt_zengin") or {}).get("kaynak") == "elle":
            atlanan.append(f"{s['id']}: elle düzenlenmiş zengin prompt bayat; pilot ezmez (yeniden üretmek için --plan {s['id']} --yeniden).")
            continue
        secilen.append(s)
    return secilen, atlanan


def film_ozeti(film: Path) -> dict[str, list[str]]:
    """H3 planlarinin zengin prompt tazeligi: {'yok': [...], 'taze': [...], 'bayat': [...]}."""
    cont = _cont(film)
    ozet: dict[str, list[str]] = {"yok": [], "taze": [], "bayat": []}
    for s in _shotlist(film).get("shots") or []:
        if h3_plani_mi(s):
            ozet[tazelik(film, s, cont)].append(s["id"])
    return ozet


def bayat_uyarisi(film: Path) -> str:
    """durum/doctor icin tek satir; bayat yoksa ''."""
    bayat = film_ozeti(film)["bayat"]
    if not bayat:
        return ""
    return (f"{len(bayat)} planın zengin promptu bayat ({', '.join(bayat)}); çekime eski kurucu prompt gider. "
            "Yenilemek için: sinema.py prompt zenginlestir <film> --hepsi --bayat --yaz --yeniden")

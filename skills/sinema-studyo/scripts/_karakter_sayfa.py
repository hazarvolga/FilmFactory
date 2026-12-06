"""Karakter sayfasi saf kurallari (Faz C): 4 tam boy gorunum + 6 detay paneli, sabit yerlesim, sayfa.json.

Neden ayri paneller: tek istemli pano (2026-11-26 olcumu) bolme cizgisi ve tutarsiz yuz verdi, profil 3/4 ile ayni cikti.
Tutarlilik zincirle saglanir: `on` metinden (t2i), kalan 9 panel `on.png`'den duzenleme (edit). Istemler pozitif fiziksel
kamera dili kullanir (ogrenilenler 2). 3B yolunda turntable kareleri yalniz poz/siluet/aci referansidir, sayfaya ham konmaz.

Depolama: 01_bible/referans/karakter/<ad>__sayfa__s<S>[_r<n>]/ (10 panel + sayfa.json), birlesik PNG klasorun yaninda.
"""
from __future__ import annotations

import copy
import hashlib
import json
import re
from pathlib import Path
from typing import Callable

import _karakter

PANELLER = ("on", "uc_ceyrek", "profil", "arka", "yuz_on", "goz", "yuz_profil", "eller", "prop", "ayakkabi")
UST = PANELLER[:4]
ALT = PANELLER[4:]
BIRINCIL = ("on", "uc_ceyrek", "yuz_on")
BOYUT = {"tam": (704, 1408), "detay": (832, 1152)}
FON = (128, 128, 128)
TUVAL = (2048, 1488)
KENAR, ARA = 32, 16
UST_YUKSEKLIK = 968
SAYFA_RE = re.compile(r"^[a-z0-9_]{1,40}__sayfa__s\d{1,6}(_r\d{1,3})?$")
AD_RE = re.compile(r"^[a-z0-9_]{1,40}$")
YOLLAR = ("otomatik", "flux", "3b")
TOHUM_BAS, TOHUM_ADIM = 42, 10
PROP_KOSTUM = "belt, buckle and costume texture detail"
SAYFA_SURUM = 1

ORTAK = "neutral mid-grey seamless studio background, even soft studio light"
_YAZISIZ = "no text, no labels, no borders, no dividing lines"
_KELIME = {"insan": "person", "hayvan": "animal", "yaratik": "creature"}
_KILIT = {
    "insan": "same person, same face, hair, clothing and accessories",
    "hayvan": "same animal, same face, fur, markings and proportions",
    "yaratik": "same creature, same face, anatomy, surface details and proportions",
}
_TAM_BOY = "whole body from head to feet visible in frame"
_ACI = {
    "on": f"front view, standing straight and facing the camera, arms relaxed at the sides, {_TAM_BOY}",
    "uc_ceyrek": f"three-quarter view, body turned about 45 degrees to the left, face still turned toward the camera, {_TAM_BOY}",
    "profil": ("exact side profile, body and face turned 90 degrees to the left, nose pointing at the left frame edge, "
               f"only one eye visible, {_TAM_BOY}"),
    "arka": f"seen from behind, back turned to the camera, face not visible, {_TAM_BOY}",
    "yuz_on": "close-up portrait of the face, head and shoulders, front view, looking into the camera",
    "goz": "extreme macro close-up of one eye, iris, eyelashes and surrounding skin texture filling the frame",
    "yuz_profil": ("close-up exact side profile of the head and shoulders, face turned 90 degrees to the left, "
                   "nose pointing at the left frame edge, only one eye visible"),
    "eller": "close-up of both hands side by side, backs of the hands toward the camera, five fingers each, wrists visible",
    "ayakkabi": "close-up of the footwear on both feet, three-quarter angle, laces, soles and wear details visible",
}
_HAYVAN_ACI = {"eller": "close-up of the front paws / hands exactly as described, both side by side",
               "ayakkabi": "close-up of the feet or paws, both side by side, claws and pads visible"}


def _tur(tur: str) -> str:
    if tur not in _KELIME:
        raise ValueError(f"bilinmeyen karakter turu: {tur!r}")
    return tur


def _aci(panel: str, tur: str, prop: str) -> str:
    if panel not in PANELLER:
        raise ValueError(f"bilinmeyen panel: {panel!r}")
    if panel == "prop":
        return f"close-up detail of the carried item: {prop or PROP_KOSTUM}, exactly as worn or held"
    if tur != "insan" and panel in _HAYVAN_ACI:
        return _HAYVAN_ACI[panel]
    return _ACI[panel]


def _tur_eki(tur: str) -> str:
    if tur == "hayvan":
        return "Natural animal anatomy and proportions, bare animal with no accessories."
    if tur == "yaratik":
        return "Anatomy exactly as described, " + _karakter.YARATIK_UZUV.rstrip(", ") + "."
    return "Realistic proportions, garments exactly as described."


_BOS_ALAN = frozenset({"", "none", "n/a", "na", "nothing", "-", "yok", "no clothing", "null"})


def _alan_degeri(alanlar: dict | None, anahtar: str) -> str:
    if not isinstance(alanlar, dict):
        return ""
    deger = str(alanlar.get(anahtar) or "").strip().rstrip(".")
    return "" if deger.lower() in _BOS_ALAN else deger


def _panel_odagi(panel: str, tarif: str, prop: str, alanlar: dict | None) -> tuple[str, str]:
    """(panel_tarif, etkin_prop): alanlar verilmisse detay panellerini kendi gorsel alanina odaklar;
    tam boy paneller ve eksik alanlar tam `tarif` ile bugunku davranisi korur."""
    etkin_prop = str(prop or "").strip()
    if panel in UST or not isinstance(alanlar, dict):
        return tarif, etkin_prop
    if panel == "prop":
        tasinan = _alan_degeri(alanlar, "tasinan")
        if etkin_prop:
            return (tasinan if tasinan and etkin_prop == tasinan else tarif), etkin_prop
        if tasinan:
            return tasinan, tasinan
        return tarif, ""
    if panel in ("goz", "eller", "ayakkabi"):
        return _alan_degeri(alanlar, panel) or tarif, etkin_prop
    if panel in ("yuz_on", "yuz_profil"):
        parcalar = [p for k in ("yuz", "sac", "ten") if (p := _alan_degeri(alanlar, k))]
        return (", ".join(parcalar) if parcalar else tarif), etkin_prop
    return tarif, etkin_prop


def panel_istemi(
    panel: str,
    tarif: str,
    tur: str,
    donem: str = "",
    prop: str = "",
    yapi: bool = False,
    alanlar: dict | None = None,
) -> str:
    """Panel istemi. `on` (yapi=False) metinden uretimdir; digerleri image 1 (`on.png`) kilidiyle duzenlemedir.
    yapi=True (3B yolu): image 1 turntable acisi (poz/siluet/aci), `on` disinda image 2 = `on.png` (yuz ve kostum).
    `alanlar` (12 gorsel alan sozlugu) verilmisse detay panelleri kendi odak alanini kullanir."""
    tur = _tur(tur)
    kelime = _KELIME[tur]
    tarif = str(tarif or "").strip().rstrip(".")
    panel_tarif, etkin_prop = _panel_odagi(panel, tarif, prop, alanlar)
    aci = _aci(panel, tur, etkin_prop)
    donem_eki = f" Period: {str(donem).strip().rstrip('.')}." if str(donem or "").strip() else ""
    son = f" {_tur_eki(tur)} {ORTAK}, {_YAZISIZ}.{donem_eki}"
    if yapi and panel in UST:
        bas = (f"Use image 1 only as the pose, silhouette, proportion and camera angle reference (a plain grey 3D render); "
               f"render it as a photorealistic photograph of the single {kelime}: {tarif}.")
        kimlik = "" if panel == "on" else f" Keep the {_KILIT[tur]} as in image 2."
        return f"{bas}{kimlik} Camera framing: {aci}.{son}"
    if panel == "on":
        return f"Full-body photograph of the same single {kelime}: {tarif}. {aci[0].upper() + aci[1:]}.{son}"
    return (f"Using the {kelime} in image 1: the {_KILIT[tur]} as in image 1 ({panel_tarif}). "
            f"New camera framing: {aci}.{son}")


_YAN_CUMLE = re.compile(r"\b(?:holding|carrying)\b\s+(.+)", re.IGNORECASE)


def prop_sec(tarif: str, prop: str = "", alanlar: dict | None = None) -> tuple[str, str]:
    """(metin, kaynak): --prop > alanlar['tasinan'] > tarifteki holding|carrying yan cumlesi > kostum detayi."""
    if str(prop or "").strip():
        return str(prop).strip(), "arg"
    tasinan = _alan_degeri(alanlar, "tasinan")
    if tasinan:
        return tasinan, "alanlar"
    m = _YAN_CUMLE.search(str(tarif or ""))
    if m:
        parca = _karakter._GIYSI_KES.split(m.group(1), maxsplit=1)[0]
        parca = re.split(r"[.,;:]", parca, maxsplit=1)[0].strip()
        parca = re.sub(r"\s+(?:and|while)$", "", parca).strip()
        if parca:
            return parca, "tarif"
    return PROP_KOSTUM, "kostum"


def _dagit(toplam: int, adet: int) -> list[int]:
    taban, kalan = divmod(toplam, adet)
    return [taban + (1 if i < kalan else 0) for i in range(adet)]


def yerlesim(surum: int = 1) -> dict:
    """{surum, w, h, hucreler: {panel: (x, y, w, h)}}; ust 4 tam boy, alt 6 detay, kalan pikseller soldan dagitilir."""
    if surum != 1:
        raise ValueError(f"bilinmeyen yerlesim surumu: {surum}")
    w, h = TUVAL
    ic = w - 2 * KENAR
    hucreler: dict[str, tuple[int, int, int, int]] = {}
    for sira, adlar, y, yuk in ((UST, UST, KENAR, UST_YUKSEKLIK),
                                (ALT, ALT, KENAR + UST_YUKSEKLIK + ARA, h - 2 * KENAR - UST_YUKSEKLIK - ARA)):
        x = KENAR
        for ad, gen in zip(adlar, _dagit(ic - ARA * (len(sira) - 1), len(sira))):
            hucreler[ad] = (x, y, gen, yuk)
            x += gen + ARA
    return {"surum": surum, "w": w, "h": h, "hucreler": hucreler}


def sayfa_adi(ad: str, seed: int, rev: int = 0) -> str:
    adi = f"{ad}__sayfa__s{int(seed)}" + (f"_r{int(rev)}" if rev else "")
    if not AD_RE.fullmatch(str(ad)) or not SAYFA_RE.fullmatch(adi):
        raise ValueError(f"gecersiz sayfa adi: {adi!r}")
    return adi


def sayfa_adi_gecerli(sayfa: str, ad: str) -> bool:
    return bool(SAYFA_RE.fullmatch(str(sayfa))) and str(sayfa).startswith(f"{ad}__sayfa__s")


def taban_ad(sayfa: str) -> str:
    return re.sub(r"_r\d{1,3}$", "", str(sayfa))


def _dolu(kok: Path, adi: str) -> bool:
    return any((kok / f"{adi}{ek}").exists() for ek in ("", ".yarim", ".png"))


def sonraki_rev(klasor_koku, taban: str) -> int:
    kok, taban = Path(klasor_koku), taban_ad(taban)
    n = 1
    while _dolu(kok, f"{taban}_r{n}"):
        n += 1
    return n


def sonraki_tohum(klasor_koku, ad: str) -> int:
    """42 + 10 x (bu kimligin sayfa sayisi); ad doluysa bir adim daha (GUI belirteci bu degere baglidir)."""
    kok = Path(klasor_koku)
    desen = re.compile(rf"^{re.escape(ad)}__sayfa__s(\d+)(?:\.yarim|\.png)?$")
    tohumlar = {m.group(1) for p in (kok.iterdir() if kok.is_dir() else []) if (m := desen.match(p.name))}
    tohum = TOHUM_BAS + TOHUM_ADIM * len(tohumlar)
    while _dolu(kok, f"{ad}__sayfa__s{tohum}"):
        tohum += TOHUM_ADIM
    return tohum


def tarif_sha(tarif: str) -> str:
    return hashlib.sha256(str(tarif or "").strip().encode("utf-8")).hexdigest()


def sayfa_json_kur(*, kimlik: str, tur: str, seed: int, yol: str, yol_neden: str, tarif: str, paneller: dict,
                   prop_kaynak: str, kaynak_sayfa: str | None = None) -> dict:
    """Yeni sozluk (girdi degismez)."""
    y = yerlesim()
    return {"surum": SAYFA_SURUM, "kimlik": kimlik, "tur": tur, "seed": int(seed), "yol": yol, "yol_neden": yol_neden,
            "tarif_sha": tarif_sha(tarif), "kaynak_sayfa": kaynak_sayfa, "prop_kaynak": prop_kaynak,
            "paneller": copy.deepcopy(paneller), "birincil": list(BIRINCIL),
            "yerlesim": {"surum": y["surum"], "w": y["w"], "h": y["h"]}}


def sayfa_kok(film) -> Path:
    return Path(film) / "01_bible" / "referans" / "karakter"


def sayfa_dogrula(film, yol, ad: str) -> dict:
    """Sayfa klasoru (ya da birlesik PNG) karakter referans kokunde, ad deseni tutuyor, kimlik == ad, 10 panel klasor icinde.
    Aksi halde ValueError. Donus: sayfa.json icerigi."""
    yol = Path(yol)
    klasor = yol.with_suffix("") if yol.suffix.lower() == ".png" else yol
    kok = sayfa_kok(film).resolve()
    if not sayfa_adi_gecerli(klasor.name, ad):
        raise ValueError(f"gecersiz sayfa adi: {klasor.name!r}")
    gercek = klasor.resolve()
    if klasor.parent.resolve() != kok or gercek != kok / klasor.name or not gercek.is_dir():
        raise ValueError("sayfa klasoru karakter referans klasorunun icinde degil")
    try:
        veri = json.loads((gercek / "sayfa.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ValueError(f"sayfa.json okunamadi: {exc}") from exc
    if not isinstance(veri, dict) or veri.get("kimlik") != ad:
        raise ValueError("sayfa bu kimlige ait degil")
    paneller = veri.get("paneller")
    if not isinstance(paneller, dict) or set(PANELLER) - set(paneller):
        raise ValueError("sayfada eksik panel var")
    for p in PANELLER:
        dosya = (paneller.get(p) or {}).get("dosya") if isinstance(paneller.get(p), dict) else None
        if not isinstance(dosya, str) or not dosya or Path(dosya).is_absolute():
            raise ValueError(f"panel dosyasi gecersiz: {p}")
        hedef = (gercek / dosya).resolve()
        if not hedef.is_relative_to(gercek) or not hedef.is_file():
            raise ValueError(f"panel dosyasi klasor disinda ya da yok: {p}")
    return veri


def kilit_denetle(film, grup: str, ad: str, yol) -> None:
    """Kilit ve taslak secim kapisi: `__sayfa__` dosyasi yalniz karakter grubunda ve dogrulanmis haliyle ref olabilir.
    Sayfa olmayan dosyaya dokunmaz. Aksi halde ValueError."""
    if "__sayfa__" not in Path(yol).name:
        return
    if grup not in ("characters", "karakter"):
        raise ValueError("karakter sayfasi yalniz karakter referansi olabilir")
    sayfa_dogrula(film, yol, ad)


Planla = Callable[[], dict]


def _varsayilan_planla(film, ad: str) -> Planla:
    def planla() -> dict:
        import _blender_paket
        return _blender_paket.plan_kur(film, "turntable", grup="karakter", ad=ad, sadece_plan=True)
    return planla


def _turntable_durum(film, ad: str, planla: Planla | None) -> tuple[dict | None, str]:
    plan = (planla or _varsayilan_planla(film, ad))()
    job = plan.get("job_veri") or {}
    render = job.get("render") or {}
    klasor, adlar = Path(str(render.get("klasor") or "")), list(render.get("adlar") or [])
    kareler = {a: klasor / f"{a}.png" for a in adlar if a in UST}
    eksik = [a for a in UST if a not in kareler or not kareler[a].is_file()]
    if eksik:
        return None, f"turntable karesi eksik: {', '.join(eksik)}"
    girdi = Path(str(job.get("girdi") or ""))
    if girdi.is_file() and min(p.stat().st_mtime for p in kareler.values()) < girdi.stat().st_mtime:
        return None, "turntable kareleri 3B modelden eski"
    return kareler, "4 turntable karesi hazir"


def turntable_kareleri(film, ad: str, planla: Planla | None = None) -> dict | None:
    """{on|uc_ceyrek|profil|arka: Path} ya da None; yollar Faz B plan ciktisindan okunur (elle yazilmaz)."""
    return _turntable_durum(film, ad, planla)[0]


def yol_sec(film, ad: str, tercih: str, planla: Planla | None = None) -> dict:
    """{yol: flux|3b, neden, kareler}. otomatik: kareler hazir ve guncelse 3b, yoksa flux (neden yazilir)."""
    if tercih not in YOLLAR:
        raise ValueError(f"bilinmeyen yol: {tercih!r}")
    if tercih == "flux":
        return {"yol": "flux", "neden": "FLUX yolu secildi", "kareler": None}
    try:
        kareler, neden = _turntable_durum(film, ad, planla)
    except Exception as exc:  # noqa: BLE001 - plan hatasi flux'a duser, neden yazilir
        kareler, neden = None, f"3B plan kurulamadi: {exc}"
    if kareler:
        return {"yol": "3b", "neden": neden, "kareler": kareler}
    if tercih == "3b":
        raise ValueError(f"3B yolu kullanilamaz: {neden}")
    return {"yol": "flux", "neden": neden, "kareler": None}

"""sinema-studyo renk katmani: tek dosya `07_renk/grade.json` (okuma, dogrulama, yazma, katman cozumu).

Kaynak goruntu her zaman temiz kalir (LOOK=0); renk yalniz bu katmanda durur ve geri alinabilir.
Sema: {"kaynak": "otomatik|yonetmen", "teslim": "ic|davinci",
       "default": {...}, "scenes": {"<no>": {...}}, "shots": {"<shot_id>": {...}}}
Oge anahtarlari: lut (07_renk/luts/ altinda .cube), strength (0..1), extra (yalniz eq/colorbalance, sayisal).
Cozum sirasi: default < sahne < plan. Guc LUT'a gomulur (karisik_lut): kurguda her klibe tek lut3d yeter.
"""
from __future__ import annotations

import json
import re
import shutil
import unicodedata
from pathlib import Path
from typing import Any

import _ortak

GRADE_REL = "07_renk/grade.json"
LUT_REL = "07_renk/luts"
ONBELLEK_REL = "07_renk/luts/.onbellek"
UST_ANAHTARLAR = ("kaynak", "teslim", "default", "scenes", "shots")
OGE_ANAHTARLARI = ("lut", "strength", "extra")
KAYNAKLAR = ("otomatik", "yonetmen")
TESLIMLER = ("ic", "davinci")
BOS_KATMAN_MESAJI = "Renk katmanı boş: önce Renk ekranında LUT seçin."

# extra: yalniz bu filtreler ve parametreler, sayisal ve sinirli (color.py match ciktisini kapsar)
EXTRA_SINIRLARI: dict[str, dict[str, tuple[float, float]]] = {
    "eq": {"contrast": (0.0, 3.0), "brightness": (-1.0, 1.0), "saturation": (0.0, 3.0), "gamma": (0.1, 10.0)},
    "colorbalance": {k: (-1.0, 1.0) for k in ("rs", "gs", "bs", "rm", "gm", "bm", "rh", "gh", "bh")},
}
_SAYI = re.compile(r"^-?\d+(\.\d+)?$")
_SHOT_ID = re.compile(r"^[A-Za-z0-9_.-]{1,80}$")

# Look DNA referans etiketi -> color.py hazir ayari (deterministik, AI yok)
ETIKET_HAZIR_AYAR = {
    "barok_chiaroscuro": "overcast_drama",
    "siirsel_uzun_plan": "filmic_soft",
    "dogal_el_kamerasi": "neutral",
    "simetrik_mimari": "filmic_soft",
    "yuksek_kinetik": "music_video_punch",
    "belgesel_gozlemci": "neutral",
}
VARSAYILAN_GUC = 0.8
BASLANGIC_LUT = "07_renk/luts/baslangic.cube"


class RenkHatasi(ValueError):
    """grade.json okunamadi ya da gecersiz. kod: "bozuk" (JSON) | "gecersiz" (sema/deger)."""

    def __init__(self, mesaj: str, kod: str = "gecersiz") -> None:
        super().__init__(mesaj)
        self.kod = kod


def lut_yolu_dogrula(lut: Any) -> str:
    """LUT yolunu film-goreli `07_renk/luts/...cube` bicimine getirir; disari cikan her yol reddedilir."""
    if not isinstance(lut, str) or not lut.strip():
        raise RenkHatasi("LUT yolu bos ya da metin degil.")
    yol = lut.strip()
    if "\\" in yol or yol.startswith("/") or ":" in yol:
        raise RenkHatasi(f"LUT yolu film-goreli olmali (07_renk/luts/ altinda): {yol!r}")
    if "/" not in yol:
        yol = f"{LUT_REL}/{yol}"
    parcalar = yol.split("/")
    if not yol.startswith(LUT_REL + "/") or any(p in ("", ".", "..") or p.startswith(".") for p in parcalar):
        raise RenkHatasi(f"LUT yolu 07_renk/luts/ disina cikamaz: {lut!r}")
    if not yol.lower().endswith(".cube"):
        raise RenkHatasi(f"LUT .cube dosyasi olmali: {lut!r}")
    return yol


def extra_ayristir(extra: str) -> dict[str, dict[str, float]]:
    """`eq=k=v:k=v,colorbalance=k=v` metnini dogrulayip ayristirir; izinli olmayan her sey RenkHatasi."""
    if not isinstance(extra, str):
        raise RenkHatasi("extra metin olmali.")
    sonuc: dict[str, dict[str, float]] = {}
    if not extra.strip():
        return sonuc
    for parca in extra.strip().split(","):
        ad, _, govde = parca.partition("=")
        if ad not in EXTRA_SINIRLARI or not govde:
            raise RenkHatasi(f"extra yalniz eq= ve colorbalance= kabul eder: {parca!r}")
        if ad in sonuc:
            raise RenkHatasi(f"extra icinde {ad} birden fazla.")
        degerler: dict[str, float] = {}
        for ayar in govde.split(":"):
            k, esit, v = ayar.partition("=")
            if not esit or k not in EXTRA_SINIRLARI[ad] or not _SAYI.fullmatch(v) or k in degerler:
                raise RenkHatasi(f"extra {ad} icin gecersiz ayar: {ayar!r}")
            alt, ust = EXTRA_SINIRLARI[ad][k]
            sayi = float(v)
            if not alt <= sayi <= ust:
                raise RenkHatasi(f"extra {ad}.{k}={v} sinir disi ({alt:g}..{ust:g}).")
            degerler[k] = sayi
        sonuc[ad] = degerler
    return sonuc


def extra_dogrula(extra: str) -> str:
    """Dogrulanmis extra metnini normal bicimde dondurur (sira korunur)."""
    ayrik = extra_ayristir(extra)
    return ",".join(f"{ad}=" + ":".join(f"{k}={format(v, 'g')}" for k, v in d.items()) for ad, d in ayrik.items())


def _oge_dogrula(oge: Any, yer: str) -> dict:
    if not isinstance(oge, dict):
        raise RenkHatasi(f"{yer} bir nesne olmali.")
    fazla = [k for k in oge if k not in OGE_ANAHTARLARI]
    if fazla:
        raise RenkHatasi(f"{yer}: bilinmeyen anahtar {fazla} (izinli: lut, strength, extra).")
    temiz: dict[str, Any] = {}
    if oge.get("lut") is not None:
        temiz["lut"] = lut_yolu_dogrula(oge["lut"])
    if "strength" in oge and oge["strength"] is not None:
        s = oge["strength"]
        if isinstance(s, bool) or not isinstance(s, (int, float)) or not 0.0 <= float(s) <= 1.0:
            raise RenkHatasi(f"{yer}.strength 0 ile 1 arasinda sayi olmali.")
        temiz["strength"] = float(s)
    if oge.get("extra"):
        temiz["extra"] = extra_dogrula(oge["extra"])
    return temiz


def _shotlist(film: Path) -> list[dict]:
    try:
        sl = json.loads((Path(film) / "03_previz" / "shotlist.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [s for s in (sl.get("shots") or []) if isinstance(s, dict) and s.get("id")] if isinstance(sl, dict) else []


def dogrula(grade: Any, film: Path | None = None) -> tuple[dict, list[str]]:
    """Semayi denetler, temiz kopya ve uyarilari dondurur. Kayitsiz plan/sahne ve eksik LUT dosyasi uyaridir."""
    if not isinstance(grade, dict):
        raise RenkHatasi("grade.json bir nesne olmali.")
    fazla = [k for k in grade if k not in UST_ANAHTARLAR]
    if fazla:
        raise RenkHatasi(f"grade.json bilinmeyen anahtar: {fazla}.")
    temiz: dict[str, Any] = {}
    if grade.get("kaynak") is not None:
        if grade["kaynak"] not in KAYNAKLAR:
            raise RenkHatasi("kaynak 'otomatik' ya da 'yonetmen' olmali.")
        temiz["kaynak"] = grade["kaynak"]
    if grade.get("teslim") is not None:
        if grade["teslim"] not in TESLIMLER:
            raise RenkHatasi("teslim 'ic' ya da 'davinci' olmali.")
        temiz["teslim"] = grade["teslim"]
    temiz["default"] = _oge_dogrula({} if grade.get("default") is None else grade["default"], "default")
    for alan, desen, ad in (("scenes", re.compile(r"^\d{1,4}$"), "sahne"), ("shots", _SHOT_ID, "plan")):
        harita = grade.get(alan)
        harita = {} if harita is None else harita
        if not isinstance(harita, dict):
            raise RenkHatasi(f"{alan} bir nesne olmali.")
        for k in harita:
            if not isinstance(k, str) or not desen.fullmatch(k):
                raise RenkHatasi(f"{alan} icinde gecersiz {ad} anahtari: {k!r}")
        temiz[alan] = {k: _oge_dogrula(v, f"{alan}.{k}") for k, v in harita.items()}
    return temiz, (_uyarilar(temiz, Path(film)) if film is not None else [])


def _uyarilar(grade: dict, film: Path) -> list[str]:
    uyarilar = []
    shots = _shotlist(film)
    if shots:
        idler = {s["id"] for s in shots}
        sahneler = {str(s.get("scene")) for s in shots}
        uyarilar += [f"Kayitli olmayan plan: {k} (shotlist.json'da yok; yok sayilir)." for k in grade["shots"] if k not in idler]
        uyarilar += [f"Kayitli olmayan sahne: {k} (shotlist.json'da yok)." for k in grade["scenes"] if k not in sahneler]
    for oge in _ogeler(grade):
        lut = oge.get("lut")
        if lut and not (film / lut).is_file():
            uyarilar.append(f"LUT dosyasi yok: {lut}")
    return list(dict.fromkeys(uyarilar))


def _ogeler(grade: dict) -> list[dict]:
    return [grade.get("default") or {}, *(grade.get("scenes") or {}).values(), *(grade.get("shots") or {}).values()]


def oku(film: Path) -> tuple[dict | None, list[str]]:
    """grade.json yoksa (None, []). Bozuk JSON ya da gecersiz sema RenkHatasi (cagiran anlasilir hata verir)."""
    yol = Path(film) / GRADE_REL
    if not yol.is_file():
        return None, []
    try:
        veri = json.loads(yol.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise RenkHatasi(f"07_renk/grade.json okunamadi (bozuk JSON): {e}", kod="bozuk") from e
    return dogrula(veri, film)


def yaz(film: Path, grade: Any) -> tuple[dict, list[str]]:
    """Dogrular, var olan dosyayi grade.json.bak'a kopyalar ve atomik yazar."""
    temiz, uyarilar = dogrula(grade, film)
    yol = Path(film) / GRADE_REL
    with _ortak.dosya_kilidi(yol):
        if yol.is_file():
            shutil.copy2(yol, yol.with_name("grade.json.bak"))
        _ortak.json_yaz(yol, temiz)
    return temiz, uyarilar


def guncelle(film: Path, fn) -> tuple[dict, list[str]]:
    """Mevcut grade'i (yoksa bos) okuyup fn(kopya) ile degistirir ve yazar."""
    mevcut, _ = oku(film)
    yeni = json.loads(json.dumps(mevcut or {"kaynak": "yonetmen"}))
    fn(yeni)
    return yaz(film, yeni)


def coz(grade: dict | None, shot_id: str, scene: Any) -> dict:
    """default < sahne < plan; katman: degeri veren en ust kaynak (default|sahne|plan) ya da None."""
    grade = grade or {}
    sonuc: dict[str, Any] = {"lut": None, "strength": 1.0, "extra": "", "katman": None}
    katmanlar = (("default", grade.get("default") or {}),
                 ("sahne", (grade.get("scenes") or {}).get(str(scene), {})),
                 ("plan", (grade.get("shots") or {}).get(shot_id, {})))
    for ad, oge in katmanlar:
        if oge:
            sonuc.update({k: v for k, v in oge.items() if k in OGE_ANAHTARLARI})
            sonuc["katman"] = ad
    return sonuc


def planlar(film: Path, grade: dict | None) -> list[dict]:
    """shotlist sirasiyla her planin cozulmus renk degeri (GUI satirlari ve DaVinci tablosu)."""
    return [{"shot_id": s["id"], "sahne": s.get("scene"), **coz(grade, s["id"], s.get("scene"))} for s in _shotlist(film)]


def lut_var(grade: dict | None) -> bool:
    return bool(grade) and any(o.get("lut") for o in _ogeler(grade))


def teslim_coz(grade: dict | None) -> str:
    return (grade or {}).get("teslim") or "ic"


def _cube_oku(yol: Path) -> tuple[list[str], int, list[list[float]], tuple[float, float]]:
    baslik, veri, n, alt, ust = [], [], 0, 0.0, 1.0
    for satir in yol.read_text(encoding="utf-8").splitlines():
        parca = satir.split()
        if not parca or parca[0].startswith("#"):
            continue
        if parca[0] == "LUT_1D_SIZE":
            raise RenkHatasi(f"1B LUT desteklenmez: {yol.name}")
        if parca[0] == "LUT_3D_SIZE":
            n = int(parca[1])
        if parca[0] == "DOMAIN_MIN":
            alt = float(parca[1])
        if parca[0] == "DOMAIN_MAX":
            ust = float(parca[1])
        try:
            veri.append([float(x) for x in parca[:3]])
        except ValueError:
            baslik.append(satir)
    if n < 2 or len(veri) != n ** 3:
        raise RenkHatasi(f"LUT okunamadi (LUT_3D_SIZE ve veri sayisi uyusmuyor): {yol.name}")
    return baslik, n, veri, (alt, ust)


def karisik_lut(film: Path, lut_rel: str, strength: float) -> Path:
    """Gucu LUT'a gomer: cikti = s*LUT + (1-s)*ozdeslik -> 07_renk/luts/.onbellek/<ad>_s<NNN>.cube.
    strength >= 0.999 ise asil dosya doner. Kaynak degismedikce onbellek yeniden yazilmaz."""
    film = Path(film)
    lut_rel = lut_yolu_dogrula(lut_rel)
    kaynak = film / lut_rel
    if not kaynak.is_file():
        raise RenkHatasi(f"LUT dosyasi yok: {lut_rel}")
    if strength >= 0.999:
        return kaynak
    s = max(0.0, float(strength))
    ad = Path(lut_rel[len(LUT_REL) + 1:]).with_suffix("").as_posix().replace("/", "__")
    hedef = film / ONBELLEK_REL / f"{ad}_s{round(s * 100):03d}.cube"
    if hedef.is_file() and hedef.stat().st_mtime >= kaynak.stat().st_mtime:
        return hedef
    baslik, n, veri, (alt, ust) = _cube_oku(kaynak)
    satirlar = list(baslik)
    for i, (r, g, b) in enumerate(veri):
        oz = [alt + (ust - alt) * x / (n - 1) for x in (i % n, (i // n) % n, i // (n * n))]
        satirlar.append(" ".join(f"{s * v + (1 - s) * o:.6f}" for v, o in zip((r, g, b), oz)))
    hedef.parent.mkdir(parents=True, exist_ok=True)
    gecici = hedef.with_suffix(".tmp")
    gecici.write_text("\n".join(satirlar) + "\n", encoding="utf-8")
    gecici.replace(hedef)
    return hedef


def _sade(metin: Any) -> str:
    m = str(metin or "").lower().replace("ı", "i")
    return "".join(c for c in unicodedata.normalize("NFKD", m) if not unicodedata.combining(c))


def baslangic_oner(film: Path) -> dict:
    """Look DNA ve continuity.grade_lock'tan deterministik baslangic LUT ayarlari onerir; diske yazmaz."""
    import color  # dongusel ice aktarimi onlemek icin gec yuklenir (color.py _renk'i kullanir)
    import _look_dna

    film = Path(film)
    gerekce: list[str] = []
    try:
        dna = _look_dna.yukle(film) or {}
    except SystemExit:
        dna, gerekce = {}, ["look_dna.json okunamadi (bozuk JSON); varsayilan kullanildi."]
    try:
        grade_lock = json.loads((film / _ortak.CONTINUITY_DOSYA).read_text(encoding="utf-8")).get("grade_lock", "")
    except (OSError, ValueError, AttributeError):
        grade_lock = ""
    etiket = str((dna.get("yonetmen_dili") or {}).get("referans_etiket") or "").strip()
    if etiket in ETIKET_HAZIR_AYAR:
        preset = ETIKET_HAZIR_AYAR[etiket]
        gerekce.append(f"referans_etiket {etiket} -> {preset}")
    elif any(k in _sade(grade_lock) for k in ("neutral", "natural", "notr")):
        preset = "neutral"
        gerekce.append("continuity.grade_lock notr renk istiyor -> neutral")
    else:
        preset = "filmic_soft"
        gerekce.append("etiket ve notr kilit yok -> filmic_soft")
    params: dict[str, Any] = {"contrast": 1.0, "temp": 0.0}
    params.update({k: list(v) if isinstance(v, tuple) else v for k, v in color.PRESETS[preset].items()})
    isik = dna.get("isik_profili") or {}
    sicaklik, kontrast = _sade(isik.get("sicaklik_tanim")), _sade(isik.get("kontrast_duzeyi"))
    if "sicak" in sicaklik or "warm" in sicaklik:
        params["temp"] = round(params["temp"] + 0.04, 4)
        gerekce.append("sicak isik -> temp +0.04")
    elif any(k in sicaklik for k in ("soguk", "cool", "cold")):
        params["temp"] = round(params["temp"] - 0.04, 4)
        gerekce.append("soguk isik -> temp -0.04")
    if "yuksek" in kontrast or "high" in kontrast:
        params["contrast"] = round(params["contrast"] + 0.08, 4)
        gerekce.append("yuksek kontrast -> contrast +0.08")
    elif "dusuk" in kontrast or "low" in kontrast:
        params["contrast"] = round(params["contrast"] - 0.08, 4)
        gerekce.append("dusuk kontrast -> contrast -0.08")
    return {"preset": preset, "params": params, "strength": VARSAYILAN_GUC, "lut": BASLANGIC_LUT, "gerekce": gerekce}

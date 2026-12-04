"""Code ile Uret sablon katmani: sahne tarifi (S4) semasi, dogrulayici ve set birlesimi.

Yapay zeka kod yazmaz; dogrulanmis bir tarif doldurur, kod_runtime render eder. Kimlikler
`kod_runtime/katalog.json`'dan gelir. Aralik disi sayi sinirlanmaz, Turkce hata olur.
Set dosyasi: `<film>/03_previz/kod/setler/<set_id>.json`. Birlesim: plan, sete yalniz
kamera, zaman, isik ve donusum alanlarinda ezer.
"""

from __future__ import annotations

import copy
import json
import os
import re
from pathlib import Path
from typing import Any

import _blender_kamera
import _ortak

TARIF_SURUM = 1
SET_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")
SERBEST_MODUL_RE = re.compile(r"^setler/[a-z0-9][a-z0-9_-]{0,31}\.mjs$")
METIN_RE = re.compile(r"^[a-z0-9_]{1,32}$")
KATMANLAR = ("2b", "3b")
OZNE_TURLERI = ("prosedurel", "glb", "yok")
PLAN_EZER = ("kamera", "zaman", "isik", "donusum")
SET_ALANLARI = ("katman", "atmosfer", "ozne", "isik", "stil", "seed")

_UST_ALANLAR = ("surum", "katman", "set_id", "sure_s", "seed", "atmosfer", "ozne", "donusum", "kamera", "isik",
                "stil", "zaman")
_VARSAYILAN: dict[str, Any] = {
    "surum": TARIF_SURUM, "katman": "3b", "set_id": None, "sure_s": 4.0, "seed": 42,
    "atmosfer": {"ad": "yok", "yogunluk": 0.5, "ruzgar": None},  # None: atmosferin kendi ruzgari (JS)
    "ozne": {"tur": "prosedurel", "ad": "heykel", "glb_id": None, "olcek": 1.0, "konum": [0.0, 0.0, 0.0]},
    "donusum": {"ad": "yok", "baslangic_s": 0.0, "bitis_s": None, "malzeme": "altin", "yon": None,  # None: efektin kendi yonu (JS)
                "parca_sayisi": 20000, "gecikme_payi": None},  # gecikme_payi None: efektin kendi varsayilani
    "kamera": {"hareket": "sabit", "lens_mm": 50.0, "baslangic_mesafe": 6.0, "bitis_mesafe": 6.0,
               "yukselme_derece": 4.0, "dof": {"acik": False, "f_stop": 2.8, "odak_m": 4.5}, "rack_focus": None,
               "salinim": 0.0},
    "isik": {"anahtar_derece": [35.0, 40.0], "anahtar_guc": 1.0, "dolgu_orani": 0.3, "arka_isik": True},
    "stil": None,
    "zaman": {"baslangic_s": 0.0},
}
# alan -> (alt, ust, tam sayi mi)
_SINIR: dict[str, tuple[float, float, bool]] = {
    "sure_s": (0.5, 60.0, False), "seed": (0, 2147483647, True),
    "atmosfer.yogunluk": (0.0, 1.0, False), "atmosfer.ruzgar": (-5.0, 5.0, False),
    "ozne.olcek": (0.01, 100.0, False), "ozne.konum": (-1000.0, 1000.0, False),
    "donusum.baslangic_s": (0.0, 60.0, False), "donusum.bitis_s": (0.0, 60.0, False),
    "donusum.parca_sayisi": (100, 200000, True), "donusum.gecikme_payi": (0.2, 0.9, False),
    "kamera.lens_mm": (12.0, 200.0, False), "kamera.baslangic_mesafe": (0.1, 1000.0, False),
    "kamera.bitis_mesafe": (0.1, 1000.0, False), "kamera.yukselme_derece": (-89.0, 89.0, False),
    "kamera.salinim": (0.0, 1.0, False), "kamera.dof.f_stop": (1.2, 22.0, False),
    "kamera.dof.odak_m": (0.05, 1000.0, False), "kamera.rack_focus.odak_baslangic_m": (0.05, 1000.0, False),
    "kamera.rack_focus.odak_bitis_m": (0.05, 1000.0, False),
    "isik.anahtar_derece": (-360.0, 360.0, False), "isik.anahtar_guc": (0.0, 10.0, False),
    "isik.dolgu_orani": (0.0, 1.0, False), "zaman.baslangic_s": (0.0, 3600.0, False),
}
_HAREKET_ESLEME = (
    (("handheld", "hand-held", "el kamera"), "el_kamerasi"),
    (("rack focus", "rack"), "rack_focus"),
    (("fly through", "fly-through", "flythrough"), "fly_through"),
    (("crane", "jib", "boom"), "crane"),
    (("track", "follow", "takip"), "takip"),
    (("orbit", "arc", "circle"), "orbit"),
    (("dolly in",), "dolly_in"),
    (("push", "zoom in"), "push_in"),
    (("pull", "dolly out", "zoom out"), "dolly_out"),
)
_LENS_RE = re.compile(r"(\d{2,3})\s*mm")


def _runtime_kok_varsayilan() -> Path:
    env = os.environ.get("FF_KOD_RUNTIME_KOK")
    return Path(env).expanduser() if env else Path(__file__).resolve().parents[1] / "kod_runtime"


def katalog_yukle(kok: Path | None = None) -> dict[str, Any]:
    """`kod_runtime/katalog.json`'u okur (kok verilmezse FF_KOD_RUNTIME_KOK, yoksa skill ici kod_runtime)."""
    yol = Path(kok or _runtime_kok_varsayilan()) / "katalog.json"
    if not yol.is_file():
        raise FileNotFoundError(f"Parça kataloğu bulunamadı: {yol}")
    veri = json.loads(yol.read_text(encoding="utf-8"))
    if not isinstance(veri, dict):
        raise ValueError(f"Parça kataloğu bozuk: {yol}")
    return veri


def _kimlikler(katalog: dict[str, Any], grup: str) -> list[str]:
    g = katalog.get(grup)
    return list(g.keys()) if isinstance(g, dict) else []


class _Denetci:
    """Tek dogrulama gecisinin hata listesini toplar (yalniz bu fonksiyon icinde yasar)."""

    def __init__(self) -> None:
        self.hatalar: list[str] = []

    def sayi(self, alan: str, deger: Any) -> Any:
        alt, ust, tam = _SINIR[alan]
        if isinstance(deger, bool) or not isinstance(deger, (int, float)):
            self.hatalar.append(f"{alan} sayı olmalı (verilen {deger!r}).")
            return deger
        if tam and float(deger) != int(deger):
            self.hatalar.append(f"{alan} tam sayı olmalı (verilen {deger!r}).")
            return deger
        if not alt <= deger <= ust:
            self.hatalar.append(f"{alan} {alt:g} ile {ust:g} arasında olmalı (verilen {deger!r}).")
        return int(deger) if tam else float(deger)

    def vektor(self, alan: str, deger: Any, uzunluk: int) -> Any:
        if not isinstance(deger, list) or len(deger) != uzunluk:
            self.hatalar.append(f"{alan} {uzunluk} sayılık liste olmalı (verilen {deger!r}).")
            return deger
        return [self.sayi(alan, x) for x in deger]

    def kimlik(self, alan: str, deger: Any, secenekler: list[str], bos_olur: bool = False) -> Any:
        if deger is None and bos_olur:
            return None
        if deger not in secenekler:
            self.hatalar.append(f"{alan} bilinmiyor: {deger!r}. Seçenekler: {', '.join(secenekler)}.")
        return deger

    def bilinmeyen(self, alan: str, ham: dict[str, Any], izinli: tuple[str, ...] | list[str]) -> None:
        for k in ham:
            if k not in izinli:
                self.hatalar.append(f"{alan}{'.' if alan else ''}{k} bilinmeyen alan.")

    def sozluk(self, alan: str, ham: Any) -> dict[str, Any]:
        if ham is None:
            return {}
        if not isinstance(ham, dict):
            self.hatalar.append(f"{alan} nesne olmalı.")
            return {}
        return ham


def _birlestir(varsayilan: dict[str, Any], ham: dict[str, Any]) -> dict[str, Any]:
    return {**copy.deepcopy(varsayilan), **copy.deepcopy(ham)}


def _atmosfer(d: _Denetci, ham: Any, katalog: dict[str, Any]) -> dict[str, Any]:
    a = _birlestir(_VARSAYILAN["atmosfer"], d.sozluk("atmosfer", ham))
    d.bilinmeyen("atmosfer", a, tuple(_VARSAYILAN["atmosfer"]))
    return {"ad": d.kimlik("atmosfer.ad", a["ad"], _kimlikler(katalog, "atmosfer")),
            "yogunluk": d.sayi("atmosfer.yogunluk", a["yogunluk"]),
            "ruzgar": None if a["ruzgar"] is None else d.vektor("atmosfer.ruzgar", a["ruzgar"], 3)}


def _ozne(d: _Denetci, ham: Any, katalog: dict[str, Any]) -> dict[str, Any]:
    o = _birlestir(_VARSAYILAN["ozne"], d.sozluk("ozne", ham))
    d.bilinmeyen("ozne", o, tuple(_VARSAYILAN["ozne"]))
    tur = d.kimlik("ozne.tur", o["tur"], list(OZNE_TURLERI))
    ad = o["ad"]
    if tur == "prosedurel":
        ad = d.kimlik("ozne.ad", ad, _kimlikler(katalog, "ozne"))
    glb_id = o["glb_id"]
    if tur == "glb" and not (isinstance(glb_id, str) and METIN_RE.fullmatch(glb_id)):
        d.hatalar.append(f"ozne.glb_id kayıtlı bir continuity kimliği olmalı (verilen {glb_id!r}).")
    return {"tur": tur, "ad": ad, "glb_id": glb_id, "olcek": d.sayi("ozne.olcek", o["olcek"]),
            "konum": d.vektor("ozne.konum", o["konum"], 3)}


def _donusum_yonleri(katalog: dict[str, Any], ad: Any) -> list[str]:
    """Katalogda efektin `yon` secenekleri (yoksa bos liste: yalniz kimlik deseni denetlenir)."""
    girdi = (katalog.get("donusum") or {}).get(ad) if isinstance(ad, str) else None
    yon = ((girdi or {}).get("parametreler") or {}).get("yon") or {}
    return list(yon.get("secenekler") or [])


def _donusum(d: _Denetci, ham: Any, katalog: dict[str, Any], sure: Any) -> dict[str, Any]:
    t = _birlestir(_VARSAYILAN["donusum"], d.sozluk("donusum", ham))
    d.bilinmeyen("donusum", t, tuple(_VARSAYILAN["donusum"]))
    if t["bitis_s"] is None:
        t = {**t, "bitis_s": sure if isinstance(sure, (int, float)) and not isinstance(sure, bool) else 4.0}
    bas = d.sayi("donusum.baslangic_s", t["baslangic_s"])
    bit = d.sayi("donusum.bitis_s", t["bitis_s"])
    if isinstance(bas, float) and isinstance(bit, float) and bas > bit:
        d.hatalar.append(f"donusum.baslangic_s ({bas:g}) bitis_s'den ({bit:g}) büyük olamaz.")
    for alan in ("malzeme", "yon"):
        if alan == "yon" and t[alan] is None:
            continue
        if not (isinstance(t[alan], str) and METIN_RE.fullmatch(t[alan])):
            d.hatalar.append(f"donusum.{alan} küçük harfli kısa bir kimlik olmalı (verilen {t[alan]!r}).")
    yonler = _donusum_yonleri(katalog, t["ad"])
    if t["yon"] is not None and yonler and t["yon"] not in yonler:
        d.hatalar.append(f"donusum.yon bu efekt için geçersiz: {t['yon']!r}. Seçenekler: {', '.join(yonler)}.")
    return {"ad": d.kimlik("donusum.ad", t["ad"], _kimlikler(katalog, "donusum")), "baslangic_s": bas,
            "bitis_s": bit, "malzeme": t["malzeme"], "yon": t["yon"],
            "parca_sayisi": d.sayi("donusum.parca_sayisi", t["parca_sayisi"]),
            "gecikme_payi": None if t["gecikme_payi"] is None else d.sayi("donusum.gecikme_payi", t["gecikme_payi"])}


def _kamera(d: _Denetci, ham: Any, katalog: dict[str, Any]) -> dict[str, Any]:
    k = _birlestir(_VARSAYILAN["kamera"], d.sozluk("kamera", ham))
    d.bilinmeyen("kamera", k, tuple(_VARSAYILAN["kamera"]))
    dof = _birlestir(_VARSAYILAN["kamera"]["dof"], d.sozluk("kamera.dof", k["dof"]))
    d.bilinmeyen("kamera.dof", dof, ("acik", "f_stop", "odak_m"))
    if not isinstance(dof["acik"], bool):
        d.hatalar.append("kamera.dof.acik doğru ya da yanlış olmalı.")
    rack = None
    if k["rack_focus"] is not None:
        r = d.sozluk("kamera.rack_focus", k["rack_focus"])
        d.bilinmeyen("kamera.rack_focus", r, ("odak_baslangic_m", "odak_bitis_m"))
        rack = {a: d.sayi(f"kamera.rack_focus.{a}", r.get(a)) for a in ("odak_baslangic_m", "odak_bitis_m")}
    return {
        "hareket": d.kimlik("kamera.hareket", k["hareket"], _kimlikler(katalog, "kamera")),
        "lens_mm": d.sayi("kamera.lens_mm", k["lens_mm"]),
        "baslangic_mesafe": d.sayi("kamera.baslangic_mesafe", k["baslangic_mesafe"]),
        "bitis_mesafe": d.sayi("kamera.bitis_mesafe", k["bitis_mesafe"]),
        "yukselme_derece": d.sayi("kamera.yukselme_derece", k["yukselme_derece"]),
        "dof": {"acik": dof["acik"], "f_stop": d.sayi("kamera.dof.f_stop", dof["f_stop"]),
                "odak_m": d.sayi("kamera.dof.odak_m", dof["odak_m"])},
        "rack_focus": rack,
        "salinim": d.sayi("kamera.salinim", k["salinim"]),
    }


def _isik(d: _Denetci, ham: Any) -> dict[str, Any]:
    i = _birlestir(_VARSAYILAN["isik"], d.sozluk("isik", ham))
    d.bilinmeyen("isik", i, tuple(_VARSAYILAN["isik"]))
    if not isinstance(i["arka_isik"], bool):
        d.hatalar.append("isik.arka_isik doğru ya da yanlış olmalı.")
    return {"anahtar_derece": d.vektor("isik.anahtar_derece", i["anahtar_derece"], 2),
            "anahtar_guc": d.sayi("isik.anahtar_guc", i["anahtar_guc"]),
            "dolgu_orani": d.sayi("isik.dolgu_orani", i["dolgu_orani"]), "arka_isik": i["arka_isik"]}


def _ortak_alanlar(d: _Denetci, h: dict[str, Any], katalog: dict[str, Any]) -> dict[str, Any]:
    set_id = h.get("set_id")
    if set_id is not None and not (isinstance(set_id, str) and SET_ID_RE.fullmatch(set_id)):
        d.hatalar.append(f"set_id geçersiz: {set_id!r} (küçük harf, rakam, alt çizgi ve tire; en fazla 32).")
    zaman = _birlestir(_VARSAYILAN["zaman"], d.sozluk("zaman", h.get("zaman")))
    d.bilinmeyen("zaman", zaman, ("baslangic_s",))
    return {
        "surum": TARIF_SURUM,
        "katman": d.kimlik("katman", h.get("katman", "3b"), list(KATMANLAR)),
        "set_id": set_id,
        "seed": d.sayi("seed", h.get("seed", _VARSAYILAN["seed"])),
        "atmosfer": _atmosfer(d, h.get("atmosfer"), katalog),
        "ozne": _ozne(d, h.get("ozne"), katalog),
        "isik": _isik(d, h.get("isik")),
        "stil": d.kimlik("stil", h.get("stil"), _kimlikler(katalog, "stil"), bos_olur=True),
        "zaman": {"baslangic_s": d.sayi("zaman.baslangic_s", zaman["baslangic_s"])},
    }


def tarif_dogrula(ham: dict[str, Any], katalog: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """Tarifi S4'e gore dogrular ve varsayilanlarla doldurur: (normalize tarif, Turkce hata listesi)."""
    d = _Denetci()
    h = d.sozluk("tarif", ham)
    d.bilinmeyen("", h, _UST_ALANLAR)
    if h.get("surum", TARIF_SURUM) != TARIF_SURUM:
        d.hatalar.append(f"surum {TARIF_SURUM} olmalı (verilen {h.get('surum')!r}).")
    sure = d.sayi("sure_s", h.get("sure_s", _VARSAYILAN["sure_s"]))
    ortak = _ortak_alanlar(d, h, katalog)
    tarif = {
        **ortak,
        "sure_s": sure,
        "donusum": _donusum(d, h.get("donusum"), katalog, sure),
        "kamera": _kamera(d, h.get("kamera"), katalog),
    }
    sirali = {k: tarif[k] for k in _UST_ALANLAR}
    return sirali, d.hatalar


def set_dogrula(ham: dict[str, Any], katalog: dict[str, Any]) -> tuple[dict[str, Any], list[str]]:
    """Set dosyasini dogrular: {surum, set_id, katman, atmosfer, ozne, isik, stil, seed, serbest_modul, continuity}."""
    d = _Denetci()
    h = d.sozluk("set", ham)
    izinli = ("surum", "set_id", *SET_ALANLARI, "kamera", "zaman", "donusum", "serbest_modul", "continuity")
    d.bilinmeyen("", h, izinli)
    set_id = h.get("set_id")
    if not (isinstance(set_id, str) and SET_ID_RE.fullmatch(set_id)):
        d.hatalar.append(f"set_id geçersiz: {set_id!r}.")
    ortak = _ortak_alanlar(d, h, katalog)
    modul = h.get("serbest_modul")
    if modul is not None and not (isinstance(modul, str) and SERBEST_MODUL_RE.fullmatch(modul)):
        d.hatalar.append(f"serbest_modul 'setler/<set_id>.mjs' biçiminde olmalı (verilen {modul!r}).")
    cont = d.sozluk("continuity", h.get("continuity"))
    d.bilinmeyen("continuity", cont, ("location", "objects"))
    konum = cont.get("location")
    nesneler = cont.get("objects") or []
    if konum is not None and not isinstance(konum, str):
        d.hatalar.append("continuity.location metin olmalı.")
    if not (isinstance(nesneler, list) and all(isinstance(x, str) for x in nesneler)):
        d.hatalar.append("continuity.objects metin listesi olmalı.")
        nesneler = []
    veri = {"surum": TARIF_SURUM, "set_id": set_id, **{k: ortak[k] for k in SET_ALANLARI},
            "serbest_modul": modul, "continuity": {"location": konum, "objects": list(nesneler)}}
    ezen = {k: copy.deepcopy(h[k]) for k in PLAN_EZER if k in h}
    return {**veri, **ezen}, d.hatalar


def _set_yolu(film: Path, set_id: Any) -> Path:
    if not (isinstance(set_id, str) and SET_ID_RE.fullmatch(set_id)):
        raise ValueError(f"Geçersiz set kimliği: {set_id!r}")
    return Path(film) / "03_previz" / "kod" / "setler" / f"{set_id}.json"


def set_oku(film: Path, set_id: str) -> dict[str, Any] | None:
    """Set dosyasini okur; yoksa None. Gecersiz kimlik ValueError (yol kacisi yok)."""
    yol = _set_yolu(film, set_id)
    if not yol.is_file():
        return None
    veri = json.loads(yol.read_text(encoding="utf-8"))
    return veri if isinstance(veri, dict) else None


def set_yaz(film: Path, veri: dict[str, Any]) -> Path:
    """Set dosyasini atomik yazar (_ortak.json_yaz); surum alani eklenir."""
    yol = _set_yolu(film, veri.get("set_id") if isinstance(veri, dict) else None)
    _ortak.json_yaz(yol, {**veri, "surum": TARIF_SURUM})
    return yol


def _hareket_coz(move: Any) -> str:
    m = str(move or "").lower()
    return next((hedef for anahtarlar, hedef in _HAREKET_ESLEME if any(a in m for a in anahtarlar)), "sabit")


def _lens_coz(shot: dict[str, Any]) -> float:
    for alan in ("lens_mm", "lens"):
        v = shot.get(alan)
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            return float(min(200.0, max(12.0, v)))
        m = _LENS_RE.search(str(v or "").lower())
        if m:
            return float(min(200.0, max(12.0, int(m.group(1)))))
    return 50.0


def kamera_varsayilan(shot: dict[str, Any], kare: int) -> dict[str, Any]:
    """Planin size/angle/move alanlarini Blender kamera kokleriyle (kamera_plani) S4 kamera alanlarina cevirir."""
    kp = _blender_kamera.kamera_plani(shot.get("size"), shot.get("angle"), shot.get("move"), kare)
    hareket = _hareket_coz(shot.get("move"))
    return {
        "hareket": hareket,
        "lens_mm": _lens_coz(shot),
        "baslangic_mesafe": float(kp["baslangic_mesafe"]),
        "bitis_mesafe": float(kp["bitis_mesafe"]),
        "yukselme_derece": float(kp["yukselme_derece"]),
        "dof": copy.deepcopy(_VARSAYILAN["kamera"]["dof"]),
        "rack_focus": None,
        "salinim": 0.35 if hareket == "el_kamerasi" else 0.0,
    }


def _ic_birlestir(alt: Any, ust: Any) -> Any:
    if isinstance(alt, dict) and isinstance(ust, dict):
        return {**alt, **{k: _ic_birlestir(alt.get(k), v) for k, v in ust.items()}}
    return copy.deepcopy(ust)


def birlesik_tarif(shot: dict[str, Any], film: Path, katalog: dict[str, Any]) -> dict[str, Any]:
    """Plan tarifi ile seti birlestirip dogrular (S4). Gecersizse ValueError (Turkce hatalarla)."""
    plan = shot.get("kod_tarif") if isinstance(shot.get("kod_tarif"), dict) else {}
    set_id = shot.get("kod_set") or plan.get("set_id")
    sure = plan.get("sure_s", max(0.5, float(shot.get("duration_s") or 4.0)))
    taban: dict[str, Any] = {k: copy.deepcopy(v) for k, v in plan.items()}
    if set_id:
        set_veri = set_oku(film, set_id)
        if set_veri is None:
            raise ValueError(f"Set bulunamadı: {set_id}")
        taban = {**taban, **{k: copy.deepcopy(set_veri[k]) for k in SET_ALANLARI if k in set_veri}}
        for k in PLAN_EZER:
            if k in set_veri:
                taban = {**taban, k: _ic_birlestir(set_veri[k], plan[k]) if k in plan else copy.deepcopy(set_veri[k])}
        taban = {**taban, "set_id": set_id}
    if not taban.get("stil") and shot.get("kod_stil"):
        taban = {**taban, "stil": shot.get("kod_stil")}
    if "kamera" not in plan and not (set_id and "kamera" in taban):
        kare = max(1, round(float(sure) * 24)) if isinstance(sure, (int, float)) else 96
        taban = {**taban, "kamera": kamera_varsayilan(shot, kare)}
    tarif, hatalar = tarif_dogrula({**taban, "sure_s": sure}, katalog)
    if hatalar:
        raise ValueError("Tarif geçersiz: " + " ".join(hatalar))
    return tarif

#!/usr/bin/env python3
"""Uretim durumu (spec 2026-12-01 uretim-13-adim, bolum 8): 13 adimlik seridin salt okunur sinyalleri.

`hesapla(film)` DOSYA YAZMAZ: onay kayitlari, tahta, niyet, tema, Look DNA, kurgu/miks imzasi ve lisans raporundan tek sozluk
kurar. Bozuk bir dosya tum sonucu dusurmez: ilgili alan None olur, neden `hatalar` listesine eklenir.

Yazan yalniz iki kucuk kayit vardir, ikisi de yonetmenin tiklamasindan gelen uclardan cagrilir:
  - `muzik_modu_yaz`   -> 00_brief/muzik_modu.json   {mod, zaman, kaynak: "yonetmen"}
  - `kilit_gecmisi_yaz` -> 00_brief/kilit_gecmisi.json {"kilit_1": {"kaldirildi": iso}, ...}
Picture lock danisma niteligindedir (R14): burada yalniz okunur, hicbir kapi onu beklemez.
"""
import csv
import json
import threading
from pathlib import Path

import _kapi
import _look_dna
import _miks_kaynak
import _ortak

MUZIK_MODLARI = ("music_first", "picture_first")
VARSAYILAN_MUZIK_MODU = "music_first"
KILITLER = ("kilit_1", "kilit_2")
MUZIK_MODU_REL = Path("00_brief") / "muzik_modu.json"
KILIT_GECMISI_REL = Path("00_brief") / "kilit_gecmisi.json"
CUE_SHEET_RELS = (Path("06_ses") / "cue_sheet.json", Path("06_ses") / "muzik" / "cue_sheet.json")
ANIMATIK_KLASORLERI = ("03_previz/animatic", "05_kurgu")
LISANS_REL = Path("08_teslim") / "LICENSE_REPORT.md"
EDIT_REL = Path("05_kurgu") / "edit.json"

_ONBELLEK_SINIR = 64
_ONBELLEK = {}  # (tur, yollarin (yol, boyut, mtime_ns) demeti) -> deger; en eski girdi atilir
_ONBELLEK_KILIT = threading.Lock()


# ---------------------------------------------------------------- yardimcilar (salt okunur)
def _json(yol, varsayilan):
    """Yoksa varsayilan; bozuksa ValueError (hesapla bunu alana None + hata olarak cevirir)."""
    yol = Path(yol)
    if not yol.is_file():
        return varsayilan
    return json.loads(yol.read_text(encoding="utf-8"))


def _imza_anahtari(yollar):
    out = []
    for p in yollar:
        st = Path(p).stat()
        out.append((str(p), st.st_size, st.st_mtime_ns))
    return tuple(out)


def _onbellekli(tur, yollar, hesap):
    anahtar = (tur, _imza_anahtari(yollar))
    with _ONBELLEK_KILIT:
        if anahtar in _ONBELLEK:
            return _ONBELLEK[anahtar]
    deger = hesap()
    with _ONBELLEK_KILIT:
        _ONBELLEK[anahtar] = deger
        while len(_ONBELLEK) > _ONBELLEK_SINIR:
            _ONBELLEK.pop(next(iter(_ONBELLEK)))
    return deger


def _tahta_ozeti(film):
    tahta = _kapi.storyboard_dosyalari(film)
    if not tahta:
        return None
    return _onbellekli("tahta", tahta, lambda: _kapi.dosya_ozeti(tahta))


def _kurgu_imzasi(film):
    ed = _json(Path(film) / EDIT_REL, {})
    bagli = [Path(film) / k["take"] for k in ed.get("klipler") or [] if isinstance(k, dict) and k.get("take")]
    bagli += [Path(film) / s["dosya"] for s in ed.get("ses") or [] if isinstance(s, dict) and s.get("dosya")]
    yollar = [p for p in [Path(film) / EDIT_REL, *bagli] if p.is_file()]
    return _onbellekli("kurgu", yollar, lambda: _miks_kaynak.imza(film))


# ---------------------------------------------------------------- muzik modu
def muzik_modu_oku(film):
    """(mod, kayitli). Dosya yoksa ya da gecersizse ('music_first', False); dosya yazilmaz."""
    try:
        kayit = _json(Path(film) / MUZIK_MODU_REL, None)
    except (OSError, ValueError):
        return VARSAYILAN_MUZIK_MODU, False
    mod = kayit.get("mod") if isinstance(kayit, dict) else None
    return (mod, True) if mod in MUZIK_MODLARI else (VARSAYILAN_MUZIK_MODU, False)


def muzik_modu_yaz(film, mod):
    """Yonetmenin Brief'teki secimi. Gecersiz mod ValueError."""
    if mod not in MUZIK_MODLARI:
        raise ValueError(f"gecersiz muzik modu: {mod!r} (beklenen: {', '.join(MUZIK_MODLARI)})")
    kayit = {"mod": mod, "zaman": _kapi.simdi(), "kaynak": "yonetmen"}
    _ortak.json_yaz(Path(film) / MUZIK_MODU_REL, kayit)
    return kayit


# ---------------------------------------------------------------- kilit gecmisi
def _kilit_gecmisi_oku(film):
    veri = _json(Path(film) / KILIT_GECMISI_REL, {})
    return veri if isinstance(veri, dict) else {}


def kilit_gecmisi_yaz(film, kilit, kaldirildi):
    """kaldirildi=True: kilidin kaldirilma anini yazar; False: anahtari siler (kilit yeniden verildi)."""
    if kilit not in KILITLER:
        raise ValueError(f"gecersiz kilit: {kilit!r} (beklenen: {', '.join(KILITLER)})")
    try:
        gecmis = _kilit_gecmisi_oku(film)
    except ValueError:
        gecmis = {}  # bozuk gecmis dosyasi yonetmenin tiklamasini engellemez; yeniden yazilir
    if kaldirildi:
        yeni = {**gecmis, kilit: {"kaldirildi": _kapi.simdi()}}
    elif kilit in gecmis:
        yeni = {k: v for k, v in gecmis.items() if k != kilit}
    else:
        return
    _ortak.json_yaz(Path(film) / KILIT_GECMISI_REL, yeni)


def _kaldirilma(gecmis, kilit):
    k = gecmis.get(kilit)
    return k.get("kaldirildi") if isinstance(k, dict) else None


def _kilit_satiri(durum, kayit=None, zaman=None):
    kayit = kayit if isinstance(kayit, dict) else {}
    return {"durum": durum, "zaman": zaman or kayit.get("zaman"), "not": kayit.get("not")}


def _kilit_1(film, onaylar, gecmis):
    kayit = onaylar.get("storyboard")
    if not isinstance(kayit, dict):
        zaman = _kaldirilma(gecmis, "kilit_1")
        return _kilit_satiri("kaldirildi", zaman=zaman) if zaman else _kilit_satiri("yok")
    ozet = _tahta_ozeti(film)
    if ozet is None or kayit.get("ozet") != ozet:
        return _kilit_satiri("bayat", kayit)
    return _kilit_satiri("otomatik" if _kapi.onay_kaynagi(kayit) == "otomatik" else "ok", kayit)


def _kilit_2(film, onaylar, gecmis):
    kayit = onaylar.get("picture_lock")
    if not isinstance(kayit, dict):
        zaman = _kaldirilma(gecmis, "kilit_2")
        return _kilit_satiri("kaldirildi", zaman=zaman) if zaman else _kilit_satiri("yok")
    return _kilit_satiri("ok" if kayit.get("ozet") == _kurgu_imzasi(film) else "bayat", kayit)


def _kilitler(film):
    onaylar = _kapi.onay_oku(film)["onaylar"]
    gecmis = _kilit_gecmisi_oku(film)
    return {"kilit_1": _kilit_1(film, onaylar, gecmis), "kilit_2": _kilit_2(film, onaylar, gecmis)}


# ---------------------------------------------------------------- diger sinyaller
def _look_dna_ozeti(film):
    yol = Path(film) / _look_dna.DNA_REL
    if yol.is_file():
        json.loads(yol.read_text(encoding="utf-8"))  # bozuksa ValueError (yukle sys.exit eder)
    dna = _look_dna.yukle(film)
    return {"var": bool(dna), "kilitli": bool(dna.get("kilitli")) if isinstance(dna, dict) else False,
            "uyari_sayisi": len(_look_dna.dogrula(dna))}


def _niyet_bayat(film):
    return sorted(sid for sid, d in _kapi.niyet_durumlari(film).items() if d == "bayat")


def _tema_bayat(film):
    sp = _json(Path(film) / "06_ses" / "score_plan.json", {})
    temalar = sp.get("temalar") if isinstance(sp, dict) else None
    return sorted(ad for ad in (temalar or {}) if "bayat" in _kapi.tema_sorunu(film, ad))


def _sayimlar(film):
    film = Path(film)
    previz = film / "03_previz"
    tahta = len(list(previz.glob("storyboard*.png"))) if previz.is_dir() else 0
    animatik = sum(len(list((film / k).glob("*animatic*.mp4"))) for k in ANIMATIK_KLASORLERI if (film / k).is_dir())
    return {"tahta_sayisi": tahta, "animatik_sayisi": animatik}


def _maketli_cue_sayisi(film):
    for rel in CUE_SHEET_RELS:
        yol = Path(film) / rel
        if yol.is_file():
            cues = (_json(yol, {}) or {}).get("cues") or []
            return sum(1 for c in cues if isinstance(c, dict) and c.get("maket"))
    return 0


def _take_sayisi(film):
    yol = Path(film) / "04_cekim" / "take-log.csv"
    if not yol.is_file():
        return 0
    try:
        with yol.open("r", encoding="utf-8", newline="") as f:
            return sum(1 for _ in csv.DictReader(f))
    except csv.Error as exc:
        raise ValueError(f"take-log.csv okunamadi: {exc}") from exc


def _klip_sayisi(film):
    ed = _json(Path(film) / EDIT_REL, {})
    return len(ed.get("klipler") or []) if isinstance(ed, dict) else 0


def _en_yeni_kurgu(film):
    miks = _miks_kaynak.en_yeni_miks(film)
    if miks is not None:
        return miks
    klasor = Path(film) / "05_kurgu" / "rough"
    adaylar = [p for p in klasor.glob("*.mp4") if "animatic" not in p.name] if klasor.is_dir() else []
    return max(adaylar, key=lambda p: p.stat().st_mtime) if adaylar else None


def _miks(film):
    mp4 = _en_yeni_kurgu(film)
    return "yok" if mp4 is None else _miks_kaynak.denetle(film, mp4)[0]


def _lisans(film):
    """_core.py lisans kurali ile ayni: rapor yok -> yok; edit.json rapordan yeni -> eski; aksi guncel."""
    rapor, edit = Path(film) / LISANS_REL, Path(film) / EDIT_REL
    if not rapor.is_file():
        return "yok"
    return "eski" if edit.is_file() and edit.stat().st_mtime > rapor.stat().st_mtime else "guncel"


HATA_TURLERI = (SystemExit, OSError, ValueError)


def _bolum(film, ad, hesap, hatalar):
    try:
        return hesap(film)
    except HATA_TURLERI as exc:
        neden = str(exc) or type(exc).__name__
        hatalar.append(f"{ad}: {neden}")
        return None


def hesapla(film):
    """Spec 8 semasi. Salt okunur; her bolum ayri korunur (hata -> alan None + `hatalar`)."""
    film = Path(film)
    hatalar = []
    mod, kayitli = muzik_modu_oku(film)
    kilitler = _bolum(film, "kilitler", _kilitler, hatalar) or {"kilit_1": None, "kilit_2": None}
    sayim = _bolum(film, "sayim", _sayimlar, hatalar) or {"tahta_sayisi": None, "animatik_sayisi": None}
    return {
        "muzik_modu": mod, "muzik_modu_kayitli": kayitli, **kilitler,
        "look_dna": _bolum(film, "look_dna", _look_dna_ozeti, hatalar),
        "niyet_bayat": _bolum(film, "niyet", _niyet_bayat, hatalar),
        **sayim,
        "maketli_cue_sayisi": _bolum(film, "cue_sheet", _maketli_cue_sayisi, hatalar),
        "take_sayisi": _bolum(film, "take_log", _take_sayisi, hatalar),
        "klip_sayisi": _bolum(film, "edit", _klip_sayisi, hatalar),
        "tema_bayat": _bolum(film, "tema", _tema_bayat, hatalar),
        "miks": _bolum(film, "miks", _miks, hatalar),
        "lisans": _bolum(film, "lisans", _lisans, hatalar),
        "hatalar": hatalar,
    }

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
import datetime
import json
import logging
import shutil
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

logger = logging.getLogger(__name__)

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


def _edit_oku(film):
    """05_kurgu/edit.json; yoksa {}. Bicimi bozuksa (sozluk degil, klipler/ses liste degil) ValueError."""
    ed = _json(Path(film) / EDIT_REL, {})
    if not isinstance(ed, dict):
        raise ValueError("edit.json sozluk degil")
    for alan in ("klipler", "ses"):
        if not isinstance(ed.get(alan) or [], list):
            raise ValueError(f"edit.json '{alan}' liste degil")
    return ed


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
    ed = _edit_oku(film)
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
        raise ValueError(f"Geçersiz müzik modu: {mod!r} (beklenen: {', '.join(MUZIK_MODLARI)})")
    kayit = {"mod": mod, "zaman": _kapi.simdi(), "kaynak": "yonetmen"}
    _ortak.json_yaz(Path(film) / MUZIK_MODU_REL, kayit)
    return kayit


# ---------------------------------------------------------------- kilit gecmisi
def _gecmis_degistir(film, kilit, yeni_deger_fn):
    """Kilit altinda oku-degistir-yaz. yeni_deger_fn(onceki_kayit) -> yeni kayit (None: anahtar silinir).
    Bozuk dosya once `<ad>.<zaman>.bak` olarak yedeklenir, sonra ayni kilit altinda temiz yeniden yazilir. Onceki kaydi doner."""
    if kilit not in KILITLER:
        raise ValueError(f"gecersiz kilit: {kilit!r} (beklenen: {', '.join(KILITLER)})")
    yol = Path(film) / KILIT_GECMISI_REL
    with _ortak.dosya_kilidi(yol):
        try:
            gecmis = _json(yol, {})
        except ValueError:
            damga = datetime.datetime.now().strftime("%Y%m%d-%H%M%S-%f")
            shutil.copy2(yol, yol.with_name(f"{yol.name}.{damga}.bak"))
            gecmis = None
        gecmis = gecmis if isinstance(gecmis, dict) else {}
        onceki = gecmis.get(kilit)
        yeni = yeni_deger_fn(onceki)
        if yeni is _KORU:
            return onceki
        digerleri = {k: v for k, v in gecmis.items() if k != kilit}
        _ortak.json_yaz(yol, digerleri if yeni is None else {**digerleri, kilit: yeni})
    return onceki


_KORU = object()  # yeni_deger_fn bunu donerse dosyaya dokunulmaz


def kilit_kaldir(film, kilit):
    """Kaldirma anini yazar; (onceki_kayit, yazilan_kayit) doner (geri alma yalniz yazilan hala duruyorsa yapilir)."""
    yazilan = {"kaldirildi": _kapi.simdi()}
    return _gecmis_degistir(film, kilit, lambda _o: yazilan), yazilan


def kilit_gecmisi_yaz(film, kilit, kaldirildi):
    """kaldirildi=True: kilidin kaldirilma anini yazar; False: anahtari siler (kilit yeniden verildi).
    Onceki kaydi doner (geri alma icin); dosya yokken False hicbir sey yazmaz."""
    if kilit in KILITLER and not kaldirildi and not (Path(film) / KILIT_GECMISI_REL).is_file():
        return None
    if kaldirildi:
        return kilit_kaldir(film, kilit)[0]
    return _gecmis_degistir(film, kilit, lambda _o: None)


def kilit_gecmisi_geri_yukle(film, kilit, onceki, yazilan=None):
    """Basarisiz bir kaldirmanin ardindan anahtari onceki degerine dondurur (onceki None ise anahtar silinir).
    `yazilan` verilirse yalniz bugunku deger hala o ise geri yukler (araya giren bir onay/kaldirma ezilmez)."""
    _gecmis_degistir(film, kilit, lambda simdi: onceki if yazilan is None or simdi == yazilan else _KORU)


KILIT_GECMISI_BOZUK = ("Kilit geçmişi (00_brief/kilit_gecmisi.json) okunamadı; kilit kaldırılmış sayıldı, "
                       "otomatik onay yazılmaz. Storyboard'u yönetmen olarak onaylayın.")


def kilit_gecmisi_durumu(film, kilit):
    """Pilotla (oto._kilit1_durumu) paylasilan tek okuyucu: (None | 'kaldirildi' | 'okunamadi', zaman).
    Dosya yok ya da anahtar yok = kaldirilmadi; dosya okunamiyor ya da kayit bicimi bozuk = guvenli taraf, kaldirilmis."""
    yol = Path(film) / KILIT_GECMISI_REL
    if not yol.exists():
        return None, None
    try:
        gecmis = json.loads(yol.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "okunamadi", None
    if not isinstance(gecmis, dict):
        return "okunamadi", None
    k = gecmis.get(kilit)
    if k is None:
        return None, None
    if isinstance(k, dict) and k.get("kaldirildi"):
        return "kaldirildi", k["kaldirildi"]
    return "okunamadi", None


def _kaldirildi_satiri(film, kilit):
    durum, zaman = kilit_gecmisi_durumu(film, kilit)
    return _kilit_satiri("kaldirildi", zaman=zaman) if durum else _kilit_satiri("yok")


def _kilit_satiri(durum, kayit=None, zaman=None):
    kayit = kayit if isinstance(kayit, dict) else {}
    kaynak = _kapi.onay_kaynagi(kayit) if kayit else None
    return {"durum": durum, "zaman": zaman or kayit.get("zaman"), "not": kayit.get("not"), "kaynak": kaynak}


def _kilit_1(film, onaylar):
    kayit = onaylar.get("storyboard")
    if not isinstance(kayit, dict):
        return _kaldirildi_satiri(film, "kilit_1")
    ozet = _tahta_ozeti(film)
    if ozet is None or kayit.get("ozet") != ozet:
        return _kilit_satiri("bayat", kayit)
    return _kilit_satiri("otomatik" if _kapi.onay_kaynagi(kayit) == "otomatik" else "ok", kayit)


def _kilit_2(film, onaylar):
    kayit = onaylar.get("picture_lock")
    if not isinstance(kayit, dict):
        return _kaldirildi_satiri(film, "kilit_2")
    return _kilit_satiri("ok" if kayit.get("ozet") == _kurgu_imzasi(film) else "bayat", kayit)


def _onaylar(film):
    veri = _json(_kapi.onay_yolu(film), {})
    onaylar = veri.get("onaylar", {}) if isinstance(veri, dict) else None
    if not isinstance(onaylar, dict):
        raise ValueError("onaylar.json okunamadı: beklenen biçimde değil")
    return onaylar


def _kilit_1_bolumu(film):
    return _kilit_1(film, _onaylar(film))


def _kilit_2_bolumu(film):
    return _kilit_2(film, _onaylar(film))


def _gecmis_hatalari(film):
    """Kilit gecmisi okunamiyorsa (pilot bunu kaldirilmis sayar) yonetmene ayni anlamla soylenir."""
    return [KILIT_GECMISI_BOZUK] if any(kilit_gecmisi_durumu(film, k)[0] == "okunamadi" for k in KILITLER) else []


# ---------------------------------------------------------------- diger sinyaller
def _look_dna_ozeti(film):
    yol = Path(film) / _look_dna.DNA_REL
    if yol.is_file():
        json.loads(yol.read_text(encoding="utf-8"))  # bozuksa ValueError (yukle sys.exit eder)
    dna = _look_dna.yukle(film)
    yd = dna.get("yonetmen_dili") if isinstance(dna, dict) else None
    profil = yd.get("referans_etiket") if isinstance(yd, dict) else None
    return {"var": bool(dna), "kilitli": bool(dna.get("kilitli")) if isinstance(dna, dict) else False,
            "uyari_sayisi": len(_look_dna.dogrula(dna)),
            "profil": profil if isinstance(profil, str) and profil.strip() else None}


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
            veri = _json(yol, {})
            cues = veri.get("cues") or [] if isinstance(veri, dict) else None
            if not isinstance(cues, list):
                raise ValueError("cue_sheet.json bicimi beklenen gibi degil")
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
    return len(_edit_oku(film).get("klipler") or [])


def _en_yeni_kurgu(film):
    miks = _miks_kaynak.en_yeni_miks(film)
    if miks is not None:
        return miks
    klasor = Path(film) / "05_kurgu" / "rough"
    adaylar = [p for p in klasor.glob("*.mp4") if "animatic" not in p.name] if klasor.is_dir() else []
    return max(adaylar, key=lambda p: p.stat().st_mtime) if adaylar else None


def _kesim_ozeti(film):
    """K2 (picture lock) icin kesim ozeti: tum kliplerin giris/cikis'i biliniyorsa toplam sure (sn) ve son kurgu
    ciktisinin dosya adi (dissolve/fade gecis bindirmesi ortak.ts/klip_baslari kuraliyla dusulur). Salt okunur."""
    ed = _edit_oku(film)
    klipler = ed.get("klipler") or []
    ham_fps = ed.get("fps")
    fps = float(ham_fps) if isinstance(ham_fps, (int, float)) and ham_fps > 0 else 24.0
    sure, tam = 0.0, bool(klipler)
    for idx, k in enumerate(klipler):
        c = k.get("cikis") if isinstance(k, dict) else None
        g = (k.get("giris") or 0) if isinstance(k, dict) else 0
        if isinstance(c, (int, float)) and isinstance(g, (int, float)) and c > g:
            d = (c - g) / fps
            bindirme = 0.0
            if idx > 0 and k.get("gecis") in ("dissolve", "fade"):
                gsn = k.get("gecis_sn")
                gsn_f = float(gsn) if isinstance(gsn, (int, float)) and gsn > 0 else 0.0
                bindirme = min(gsn_f, min(sure, d) * 0.4)
            sure += d - (bindirme if bindirme >= 1.0 / fps else 0.0)
        else:
            tam = False
    cikti = _en_yeni_kurgu(film)
    return {"sure_sn": round(sure, 1) if tam else None, "cikti": Path(cikti).name if cikti else None}


def _miks(film):
    mp4 = _en_yeni_kurgu(film)
    return "yok" if mp4 is None else _miks_kaynak.denetle(film, mp4)[0]


def _lisans(film):
    """_core.py lisans kurali ile ayni: rapor yok -> yok; edit.json rapordan yeni -> eski; aksi guncel."""
    rapor, edit = Path(film) / LISANS_REL, Path(film) / EDIT_REL
    if not rapor.is_file():
        return "yok"
    return "eski" if edit.is_file() and edit.stat().st_mtime > rapor.stat().st_mtime else "guncel"


# Bolum -> okudugu kaynak (hata metni yonetmene bunu soyler)
KAYNAKLAR = {
    "kilit_1": "KİLİT 1: onaylar.json ya da storyboard tahtası okunamadı",
    "kilit_2": "KİLİT 2: onaylar.json ya da 05_kurgu/edit.json okunamadı",
    "look_dna": "Look DNA: 01_bible/look_dna.json okunamadı",
    "niyet": "Niyet: 03_previz/shotlist.json ya da onaylar.json okunamadı",
    "sayim": "Sayım: 03_previz ya da animatik klasörü okunamadı",
    "cue_sheet": "Müzik: 06_ses/cue_sheet.json okunamadı",
    "take_log": "Çekim: 04_cekim/take-log.csv okunamadı",
    "edit": "Kurgu: 05_kurgu/edit.json okunamadı",
    "kesim": "Kurgu: 05_kurgu/edit.json okunamadı",
    "tema": "Tema: 06_ses/score_plan.json ya da onaylar.json okunamadı",
    "miks": "Miks: kurgu imzası (.kaynak.json) ya da 05_kurgu/edit.json okunamadı",
    "lisans": "Lisans: 08_teslim/LICENSE_REPORT.md okunamadı",
}


def _bolum(film, ad, hesap, hatalar):
    """Bir bolumun her hatasi (bicimi bozuk JSON dahil) yalniz o alani None yapar; uc hic dusmez."""
    try:
        return hesap(film)
    except (Exception, SystemExit) as exc:  # noqa: BLE001  (bozuk dosyanin her bicimi alan duzeyinde yutulur)
        logger.warning("uretim durumu bolumu okunamadi (%s, %s): %r", ad, film, exc)  # ayrinti yalniz gunlukte
        msg = KAYNAKLAR.get(ad, f"{ad} okunamadı")
        if msg not in hatalar:
            hatalar.append(msg)
        return None


def hesapla(film):
    """Spec 8 semasi. Salt okunur; her bolum ayri korunur (hata -> alan None + `hatalar`)."""
    film = Path(film)
    hatalar = []
    mod, kayitli = muzik_modu_oku(film)
    sayim = _bolum(film, "sayim", _sayimlar, hatalar) or {"tahta_sayisi": None, "animatik_sayisi": None}
    return {
        "muzik_modu": mod, "muzik_modu_kayitli": kayitli,
        "kilit_1": _bolum(film, "kilit_1", _kilit_1_bolumu, hatalar),
        "kilit_2": _bolum(film, "kilit_2", _kilit_2_bolumu, hatalar),
        "look_dna": _bolum(film, "look_dna", _look_dna_ozeti, hatalar),
        "niyet_bayat": _bolum(film, "niyet", _niyet_bayat, hatalar),
        **sayim,
        "maketli_cue_sayisi": _bolum(film, "cue_sheet", _maketli_cue_sayisi, hatalar),
        "take_sayisi": _bolum(film, "take_log", _take_sayisi, hatalar),
        "klip_sayisi": _bolum(film, "edit", _klip_sayisi, hatalar),
        "kesim": _bolum(film, "kesim", _kesim_ozeti, hatalar),
        "tema_bayat": _bolum(film, "tema", _tema_bayat, hatalar),
        "miks": _bolum(film, "miks", _miks, hatalar),
        "lisans": _bolum(film, "lisans", _lisans, hatalar),
        "hatalar": [*hatalar, *_gecmis_hatalari(film)],
    }

"""Nesne muhendisligi tablosu: gerceklik kritik nesne turlerinin (tasit, yapi, silah, donem esyasi) zorunlu alanlari.

Tablo `references/nesne_muhendisligi.json`: tur -> alt tur -> alanlar (modele sorulacaklar + tarifte gecmesi gerekenler) ve
kaynakli gercekler. Yalniz `dogrulandi: true` gercekler modele verilir; digerleri yonetmen/uzman onayini bekler.
Tablo tarifi ve denetimi guclendirir; yerel modelin gorsel tutarliligini (ip duzeni vb.) garanti etmez.
"""
import json
import re
from functools import lru_cache
from pathlib import Path

VARSAYILAN = Path(__file__).resolve().parent.parent / "references" / "nesne_muhendisligi.json"
ALT_ZORUNLU = ("id", "ad", "anahtar", "min_kelime", "alanlar", "gerceklar")
ALAN_ZORUNLU = ("id", "soru", "anahtar")
GERCEK_ZORUNLU = ("metin", "kaynak", "dogrulandi")


def _dogrula(tablo):
    if not isinstance(tablo, dict) or not isinstance(tablo.get("turler"), dict) or not tablo["turler"] or "surum" not in tablo:
        raise ValueError("muhendislik tablosu: 'surum' ve bos olmayan 'turler' gerekli")
    for tur, ic in tablo["turler"].items():
        alt_turler = ic.get("alt_turler") if isinstance(ic, dict) else None
        if not isinstance(alt_turler, list) or not alt_turler:
            raise ValueError(f"muhendislik tablosu: {tur} icin alt_turler bos")
        for a in alt_turler:
            if not isinstance(a, dict):
                raise ValueError(f"muhendislik tablosu: {tur} alt turu sozluk olmali")
            eksik = [k for k in ALT_ZORUNLU if k not in a]
            if eksik:
                raise ValueError(f"muhendislik tablosu: {tur}/{a.get('id')} eksik alan: {eksik}")
            if not a["alanlar"] and not a.get("varsayilan"):
                raise ValueError(f"muhendislik tablosu: {tur}/{a['id']} alani yok")
            for al in a["alanlar"]:
                if any(k not in al for k in ALAN_ZORUNLU) or not al["anahtar"]:
                    raise ValueError(f"muhendislik tablosu: {tur}/{a['id']} alani gecersiz: {al}")
            for g in a["gerceklar"]:
                if any(k not in g for k in GERCEK_ZORUNLU):
                    raise ValueError(f"muhendislik tablosu: {tur}/{a['id']} gercegi gecersiz: {g}")
    return tablo


@lru_cache(maxsize=4)
def _oku(yol):
    return _dogrula(json.loads(Path(yol).read_text(encoding="utf-8")))


def yukle(yol=None):
    """Tabloyu okur ve semayi dogrular (hatali tabloda ValueError)."""
    try:
        return _oku(str(yol or VARSAYILAN))
    except json.JSONDecodeError as exc:
        raise ValueError(f"muhendislik tablosu okunamadi: {exc}") from exc


def sozcuk_var(anahtar, metin):
    """Anahtar sozcuk metinde TAM SOZCUK olarak (ve -s/-es cogul ekiyle) gecer mi. Sonu '*' olan govde (Turkce ekler icin) sozcuk
    BASINDA aranir. Alt dizge eslesmez: 'car' -> 'carved/scarf', 'ship' -> 'friendship' yanlis pozitif vermez."""
    a = str(anahtar).lower().strip()
    t = str(metin or "").lower()
    if a.endswith("*"):
        return re.search(r"\b" + re.escape(a[:-1]), t) is not None
    return re.search(r"\b" + re.escape(a) + r"(?:s|es)?\b", t) is not None


def alt_tur(tablo, tur, *metinler):
    """Turun, metinlerde anahtar sozcugu gecen ilk alt turu; yoksa varsayilan alt tur; tur tabloda yoksa None."""
    ic = (tablo.get("turler") or {}).get(tur)
    if not ic:
        return None
    t = " ".join(str(x or "") for x in metinler).lower()
    for a in ic["alt_turler"]:
        if any(sozcuk_var(k, t) for k in a["anahtar"]):
            return a
    return next((a for a in ic["alt_turler"] if a.get("varsayilan")), ic["alt_turler"][-1])


def eksikler(metin, alt):
    """Tarifte eksik kalanlar (Ingilizce; modele geri bildirim olarak gider). Bos liste = yeterli."""
    t = str(metin or "").lower()
    sonuc = []
    kelime = len(t.split())
    if kelime < alt["min_kelime"]:
        sonuc.append(f"only {kelime} words; write at least {alt['min_kelime']}")
    for a in alt["alanlar"]:
        if not any(sozcuk_var(k, t) for k in a["anahtar"]):
            sonuc.append(f"{a['id']} is missing: {a['soru']}")
    return sonuc


def dogrulanmis_gercekler(alt):
    return [g["metin"] for g in alt["gerceklar"] if g["dogrulandi"] is True]


def istem_blogu(alt):
    """Zenginlestirme sistem isteminin sonuna eklenecek kontrol listesi + dogrulanmis gercekler."""
    satirlar = [f"ENGINEERING CHECKLIST for a {alt['ad']}: the specification must cover every item below."]
    satirlar += [f"- {a['id']}: {a['soru']}" for a in alt["alanlar"]]
    gercekler = dogrulanmis_gercekler(alt)
    if gercekler:
        satirlar.append("VERIFIED FACTS (true for this kind of object; do not contradict them):")
        satirlar += [f"- {g}" for g in gercekler]
    return "\n".join(satirlar)


def denetim_alanlari(alt):
    """Kareden sayilabilir/gozlenebilir alanlar (gorme modeli denetimi)."""
    return [a for a in alt["alanlar"] if a.get("sayilabilir")]


def dogrulanmamis(tablo):
    """Onay bekleyen gercekler: [{tur, alt_tur, metin, kaynak}]."""
    cikti = []
    for tur, ic in tablo["turler"].items():
        for a in ic["alt_turler"]:
            cikti += [{"tur": tur, "alt_tur": a["id"], "metin": g["metin"], "kaynak": g["kaynak"]}
                      for g in a["gerceklar"] if g["dogrulandi"] is not True]
    return cikti


def alan_durumu(alt, ogeler):
    """Yapi karti maddelerine gore her alan icin {id, soru, var}: madde adi alan kimligi ise ya da degeri anahtar sozcuk iceriyorsa var."""
    adlar = {str(o.get("ad") or "").lower() for o in ogeler or []}
    metin = " ".join(f"{o.get('ad', '')} {o.get('deger', '')}" for o in ogeler or []).lower()
    return [{"id": a["id"], "soru": a["soru"], "var": a["id"] in adlar or any(sozcuk_var(k, metin) for k in a["anahtar"])}
            for a in alt["alanlar"]]

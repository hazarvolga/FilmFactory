"""Brief'in "Temel Bilgiler" satirlari (F7): Tur, Yayin hedefi, Tahmini plan sayisi + olcek denetimi + bayat isareti.

Satirlar duz markdown: '- Tur: Kisa film', '- Yayin hedefi: TikTok', '- Tahmini plan sayisi: 17'. Eski filmlerde yoktur;
yoklugu hicbir davranisi degistirmez. Bu modul brief.md'ye ASLA yazmaz; hikaye.json'a yalniz `temel_kaynak_yaz` yazar (kilit altinda).

Acik API:
  brief_alan / brief_tur / brief_plan_sayisi   ham alan okuma (satir yoksa None)
  etkin_veri(film, veri)                        acik paket secimi yoksa Tur'den turetilmis paketli KOPYA (yazmaz)
  temel_hash(film)                              Tur, Sure hedefi, Platform, Tahmini plan sayisi icin normalize ozet
  olcek_hesapla / olcek(film)                   sure ve plan sayisi tutarliligi (OLCEK_SAPMASI uyarisi)
  temel_kaynak_yaz / temel_kaynak_oku           hikaye zinciri en son hangi temel bilgilerle kuruldu
  temel_durum(film)                             GET /story icin dort alan
"""
import hashlib
import re
from pathlib import Path

import _dramaturji_yuvasi
import _ortak

OLCEK_SAPMA_ESIK_YUZDE = 15.0   # |toplam - hedef| / hedef bunu asarsa uyari
ORTALAMA_MIN_SN = 2.0           # ortalama plan suresi alt siniri
ORTALAMA_MAX_SN = 8.0           # ortalama plan suresi ust siniri
OLCEK_KODU = "OLCEK_SAPMASI"
TURLER = ("Fragman", "Kısa film", "Reklam", "Klip", "Belgesel", "Sosyal medya")
YAYIN_HEDEFLERI = ("Instagram Reels", "YouTube Shorts", "TikTok", "X", "LinkedIn")


def _sade(metin):
    """Kucuk harf, Turkce karaktersiz, bosluklar tekil."""
    return re.sub(r"\s+", " ", str(metin or "").translate(_ortak._TR_ASCII).lower()).strip()


def _oku_satirlar(film):
    p = Path(film) / "00_brief" / "brief.md"
    return p.read_text(encoding="utf-8").splitlines() if p.exists() else []


def _deger(satir):
    v = satir.split(":", 1)[1].strip().strip("*").strip() if ":" in satir else ""
    return "" if (v.startswith("(") and v.endswith(")")) else v


def brief_alan(film, etiket_baslangici):
    """Etiketi (sade) verilen onekle baslayan ilk '- ' satirinin degeri; satir yoksa None, bos deger ''."""
    for satir in _oku_satirlar(film):
        if satir.lstrip().startswith("-") and ":" in satir and _ortak.brief_etiket_sade(satir).startswith(etiket_baslangici):
            return _deger(satir)
    return None


def brief_tur(film):
    """'- Tur:' satirinin degeri (satir yoksa None: eski film; bos satir ''); tam etiket 'tur' olmali ('tur/format' degil)."""
    for satir in _oku_satirlar(film):
        if satir.lstrip().startswith("-") and ":" in satir and _ortak.brief_etiket_sade(satir) == "tur":
            return _deger(satir)
    return None


def brief_plan_sayisi(film):
    v = brief_alan(film, "tahmini plan sayisi")
    m = re.search(r"\d+", v or "")
    return int(m.group(0)) if m and int(m.group(0)) > 0 else None


# ---------------------------------------------------------------- dramaturji paketi (Tur'den turetme)
def etkin_veri(film, veri):
    """Senaryoda acik `dramaturji_paket` varsa veri aynen; yoksa ve brief'te Tur satiri varsa Tur'den turetilmis paketli KOPYA.
    Eski film (Tur satiri yok) ya da acik secim: degismez. Hicbir yere yazmaz."""
    veri = veri if isinstance(veri, dict) else {}
    if _dramaturji_yuvasi.secili(veri):
        return veri
    tur = brief_tur(film)
    if tur is None:
        return veri
    return {**veri, "dramaturji_paket": [_dramaturji_yuvasi.paket_icin_tur(tur)]}


# ---------------------------------------------------------------- bayat isareti
def temel_hash(film):
    """Tur, Sure hedefi, Platform ve en-boy, Tahmini plan sayisi: bosluk/buyuk-kucuk harf farki hash'i degistirmez."""
    parcalar = [
        _sade(brief_tur(film)),
        _sade(brief_alan(film, "sure hedefi")),
        _sade(brief_alan(film, "platform")),
        str(brief_plan_sayisi(film) or ""),
    ]
    return hashlib.sha256("|".join(parcalar).encode("utf-8")).hexdigest()[:16]


def _hikaye_yolu(film):
    return Path(film) / "02_senaryo" / "hikaye.json"


def temel_kaynak_oku(film):
    v = (_ortak.json_oku(_hikaye_yolu(film), {}) or {}).get("temel_kaynak")
    return v if isinstance(v, str) and v else None


def temel_kaynak_yaz(film):
    """Hikaye zinciri (plan-ice-aktar, sahneler, senaryo) tamamlandi: guncel temel hash'i hikaye.json'a (kilit altinda) yazar."""
    h = temel_hash(film)
    _ortak.json_guncelle(_hikaye_yolu(film), lambda st: {**st, "temel_kaynak": h}, {})
    return h


# ---------------------------------------------------------------- olcek
def olcek_hesapla(sureler, hedef_sn, tahmini_plan=None):
    """Saf hesap. `sureler`: shotlist planlarinin duration_s listesi (plan basina; bos/0 olabilir). -> olcek sozlugu."""
    sureler = [float(s or 0) for s in (sureler or [])]
    pozitif = [s for s in sureler if s > 0]
    plan_sayisi = len(sureler) if sureler else int(tahmini_plan or 0)
    toplam = round(sum(pozitif), 2)
    if pozitif:
        ortalama = round(toplam / len(pozitif), 2)
    elif hedef_sn and tahmini_plan:
        ortalama = round(float(hedef_sn) / int(tahmini_plan), 2)      # henuz plan yok: beklenen tempo
    else:
        ortalama = None
    sapma = round((toplam - hedef_sn) / hedef_sn * 100.0, 1) if (hedef_sn and pozitif) else None
    nedenler = []
    if sapma is not None and abs(sapma) > OLCEK_SAPMA_ESIK_YUZDE:
        nedenler.append(f"toplam {toplam:g} sn, hedef {hedef_sn:g} sn ({sapma:+.0f}%; en fazla %{OLCEK_SAPMA_ESIK_YUZDE:g})")
    if ortalama is not None and not (ORTALAMA_MIN_SN <= ortalama <= ORTALAMA_MAX_SN):
        nedenler.append(f"ortalama plan {ortalama:g} sn ({ORTALAMA_MIN_SN:g}-{ORTALAMA_MAX_SN:g} sn disi)")
    return {"sure_hedef_sn": float(hedef_sn) if hedef_sn else None, "plan_sayisi": plan_sayisi, "toplam_sn": toplam,
            "ortalama_sn": ortalama, "sapma_yuzde": sapma,
            "uyari": f"{OLCEK_KODU}: {'; '.join(nedenler)}" if nedenler else None}


def olcek(film):
    """Shotlist + brief'ten olcek sozlugu (hedef yoksa uyari None; hicbir sey yazmaz)."""
    import _senaryo     # gec ice aktarim: _senaryo bu modulu yukler
    film = Path(film)
    sl = _ortak.json_oku(film / "03_previz" / "shotlist.json", {}) or {}
    planlar = [p for p in (sl.get("shots") or []) if isinstance(p, dict)]
    return olcek_hesapla([p.get("duration_s") for p in planlar], _senaryo.brief_hedef_sure(film), brief_plan_sayisi(film))


def temel_durum(film):
    """GET /story'ye eklenen alanlar."""
    tur = brief_tur(film)
    return {"temel_hash": temel_hash(film), "temel_kaynak": temel_kaynak_oku(film),
            "dramaturji_paket_onerisi": _dramaturji_yuvasi.paket_icin_tur(tur), "olcek": olcek(film)}

"""Brief'in "Temel Bilgiler" satirlari (F7): Tur, Yayin hedefi, Tahmini plan sayisi + olcek denetimi + bayat isareti.

Satirlar duz markdown: '- Tur: Kisa film', '- Yayin hedefi: TikTok', '- Tahmini plan sayisi: 17'. Eski filmlerde yoktur;
yoklugu hicbir davranisi degistirmez. Bu modul brief.md'ye ASLA yazmaz; hikaye.json'a yalniz `temel_kaynak_yaz` yazar (kilit altinda).

Acik API:
  brief_alan / brief_tur / brief_plan_sayisi   ham alan okuma (satir yoksa None)
  etkin_veri(film, veri)                        acik paket secimi yoksa Tur'den turetilmis paketli KOPYA (yazmaz)
  temel_hash(film)                              Tur, Sure hedefi, Platform, Tahmini plan sayisi icin normalize ozet
  olcek_hesapla / olcek(film)                   sure ve plan sayisi tutarliligi (OLCEK_SAPMASI uyarisi)
  temel_kaynak_yaz / temel_kaynak_oku           hikaye zinciri en son hangi temel bilgilerle kuruldu
  temel_durum(film)                             GET /story icin alanlar (sosyal_profil dahil)
  sosyal_profil_bul / sosyal_uygula / sosyal_durum   Tur=Sosyal medya: Yayin hedefinden en-boy, sure ve Platform satiri (F20)
"""
import hashlib
import os
import re
import tempfile
from pathlib import Path

import _dramaturji_yuvasi
import _ortak
import _sosyal_profil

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
    """Etiketi (sade) verilen onekle baslayan (yoksa tam kelime olarak iceren) ilk '- ' satirinin degeri; satir yoksa None."""
    satirlar = [s for s in _oku_satirlar(film) if s.lstrip().startswith("-") and ":" in s]
    for satir in satirlar:
        if _ortak.brief_etiket_sade(satir).startswith(etiket_baslangici):
            return _deger(satir)
    desen = re.compile(rf"\b{re.escape(etiket_baslangici)}\b")
    for satir in satirlar:
        if desen.search(_ortak.brief_etiket_sade(satir)):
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
    """Senaryoda acik `dramaturji_paket` varsa paket aynen; yoksa ve brief'te Tur satiri varsa Tur'den turetilmis paketli KOPYA.
    Tur=Sosyal medya ise `dramaturji_ayar.format` yonetmen yazmadiysa filmin en-boyundan (shotlist aspect) turetilir (F20).
    Eski film (Tur satiri yok) ya da acik secim: degismez. Hicbir yere yazmaz."""
    veri = veri if isinstance(veri, dict) else {}
    if not _dramaturji_yuvasi.secili(veri):
        tur = brief_tur(film)
        if tur is None:
            return veri
        veri = {**veri, "dramaturji_paket": [_dramaturji_yuvasi.paket_icin_tur(tur)]}
    if sosyal_mi(film):
        ayar = veri.get("dramaturji_ayar") if isinstance(veri.get("dramaturji_ayar"), dict) else {}
        if not str(ayar.get("format") or "").strip():
            veri = {**veri, "dramaturji_ayar": {**ayar, "format": _film_aspect(film)}}
    return veri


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
def _sosyal_nedenler(profil, hedef_sn, toplam, ilk_sn):
    ad, azami, kanca = profil.get("hedef") or "Sosyal medya", profil.get("max_sure_sn"), profil.get("kanca_sn")
    nedenler = []
    if azami and hedef_sn and hedef_sn > azami:
        nedenler.append(f"hedef {hedef_sn:g} sn, {ad} icin onerilen en fazla {azami:g} sn")
    elif azami and toplam and toplam > azami:
        nedenler.append(f"toplam {toplam:g} sn, {ad} icin onerilen en fazla {azami:g} sn")
    if kanca and hedef_sn and hedef_sn < 2 * kanca:
        nedenler.append(f"hedef {hedef_sn:g} sn, ilk {kanca:g} sn kancasina yetmeyecek kadar kisa")
    if kanca and ilk_sn and ilk_sn > 2 * kanca:
        nedenler.append(f"ilk plan {ilk_sn:g} sn; kanca ilk {kanca:g} sn icinde oturmali")
    return nedenler


def olcek_hesapla(sureler, hedef_sn, tahmini_plan=None, profil=None):
    """Saf hesap. `sureler`: shotlist planlarinin duration_s listesi (plan basina; bos/0 olabilir). -> olcek sozlugu.
    `profil` (sosyal medya profili) verilirse platformun onerilen azami suresi ve kanca sigmasi da YUMUSAK uyaridir."""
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
    if profil:
        nedenler += _sosyal_nedenler(profil, hedef_sn, toplam if pozitif else None, sureler[0] if sureler else None)
    return {"sure_hedef_sn": float(hedef_sn) if hedef_sn else None, "plan_sayisi": plan_sayisi, "toplam_sn": toplam,
            "ortalama_sn": ortalama, "sapma_yuzde": sapma,
            "uyari": f"{OLCEK_KODU}: {'; '.join(nedenler)}" if nedenler else None}


def olcek(film):
    """Shotlist + brief'ten olcek sozlugu (hedef yoksa uyari None; hicbir sey yazmaz)."""
    import _senaryo     # gec ice aktarim: _senaryo bu modulu yukler
    film = Path(film)
    sl = _ortak.json_oku(film / "03_previz" / "shotlist.json", {}) or {}
    planlar = [p for p in (sl.get("shots") or []) if isinstance(p, dict)]
    return olcek_hesapla([p.get("duration_s") for p in planlar], _senaryo.brief_hedef_sure(film), brief_plan_sayisi(film),
                         profil=sosyal_profil_bul(film))


def temel_durum(film):
    """GET /story'ye eklenen alanlar."""
    tur = brief_tur(film)
    return {"temel_hash": temel_hash(film), "temel_kaynak": temel_kaynak_oku(film),
            "dramaturji_paket_onerisi": _dramaturji_yuvasi.paket_icin_tur(tur), "olcek": olcek(film),
            "sosyal_profil": sosyal_durum(film)}


# ---------------------------------------------------------------- sosyal medya profili (F20)
def sosyal_mi(film):
    return _sade(brief_tur(film)) == "sosyal medya"


def sosyal_profil_bul(film):
    """Tur Sosyal medya degilse None; degilse Yayin hedefine gore profil (hedefsizse varsayilan)."""
    return _sosyal_profil.profil_bul(brief_alan(film, "yayin hedefi")) if sosyal_mi(film) else None


def _shotlist_yolu(film):
    return Path(film) / "03_previz" / "shotlist.json"


def _film_aspect(film):
    sl = _ortak.json_oku(_shotlist_yolu(film), {}) or {}
    return str(sl.get("aspect") or "16:9")


def _dondurulmus_neden(film):
    """Kare ya da take varsa en-boy artik degistirilemez: gerekce, yoksa None."""
    kf = Path(film) / "03_previz" / "keyframes"
    if kf.is_dir() and any(kf.glob("*.png")):
        return "Filmde kare (keyframe) var; en-boy orani artik degistirilemez."
    log = Path(film) / "04_cekim" / "take-log.csv"
    if log.exists() and len([x for x in log.read_text(encoding="utf-8").splitlines() if x.strip()]) > 1:
        return "Filmde take var; en-boy orani artik degistirilemez."
    return None


def sosyal_durum(film):
    """GET /story `sosyal_profil`: Tur Sosyal medya degilse None; yoksa profil + uygulandi/uygulanmadi_nedeni (salt okuma)."""
    p = sosyal_profil_bul(film)
    if p is None:
        return None
    uygulandi = _film_aspect(film) == p["aspect"]
    neden = None
    if not uygulandi:
        neden = _dondurulmus_neden(film) or f"Filmin en-boyu {_film_aspect(film)}; brief kaydedilince {p['aspect']} olarak ayarlanir."
    return {**p, "hedef": p["hedef"] or None, "uygulandi": uygulandi, "uygulanmadi_nedeni": neden}


def _bos_satir_doldur(satirlar, onek, deger):
    """Etiketi `onek` ile baslayan satir VARSA ve degeri bos/yer tutucuysa doldurur; (satirlar, doldu_mu). Dolu satira dokunmaz."""
    for i, satir in enumerate(satirlar):
        if satir.lstrip().startswith("-") and ":" in satir and _ortak.brief_etiket_sade(satir).startswith(onek):
            if _deger(satir):
                return satirlar, False
            bas = satir.split(":", 1)[0]
            return [*satirlar[:i], f"{bas}: {deger}", *satirlar[i + 1:]], True
    return satirlar, False


def _brief_yaz(film, satirlar):
    yol = Path(film) / "00_brief" / "brief.md"
    with _ortak.dosya_kilidi(yol):
        fd, tmp = tempfile.mkstemp(dir=str(yol.parent), prefix=".brief-", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write("\n".join(satirlar) + "\n")
            os.replace(tmp, yol)
        finally:
            if os.path.exists(tmp):
                os.unlink(tmp)


def sosyal_uygula(film):
    """Tur=Sosyal medya: profili OTOMATIK uygular (idempotent, hicbir zaman hata firlatmaz).
    - shotlist `aspect`: kare/take yoksa profilin en-boyuna ayarlanir; varsa DOKUNULMAZ ve neden doner.
    - Bos `Platform` satiri '<hedef> 9:16', bos `Sure hedefi` satiri varsayilan sure ile doldurulur (dolu satira asla dokunulmaz).
    - AI/telif beyanlari (ai_kullanimi, ai_etiket_onay, telif_onay) ASLA doldurulmaz.
    -> {"uygulandi": bool, "uygulanmadi_nedeni": str|None, "doldurulan": [..], "aspect_degisti": bool}; sosyal degilse None."""
    film = Path(film)
    p = sosyal_profil_bul(film)
    if p is None:
        return None
    sonuc = {"uygulandi": False, "uygulanmadi_nedeni": None, "doldurulan": [], "aspect_degisti": False}
    try:
        mevcut = _film_aspect(film) if _shotlist_yolu(film).exists() else None
        if mevcut == p["aspect"]:
            sonuc["uygulandi"] = True
        elif (neden := _dondurulmus_neden(film)):
            sonuc["uygulanmadi_nedeni"] = neden
        else:
            _ortak.json_guncelle(_shotlist_yolu(film), lambda sl: {**sl, "aspect": p["aspect"]}, {"fps": 24, "shots": []})
            sonuc.update(uygulandi=True, aspect_degisti=True)
        if not (film / "00_brief" / "brief.md").exists():
            return sonuc
        satirlar = _oku_satirlar(film)
        yeni = satirlar
        if sonuc["uygulandi"]:
            yeni, d1 = _bos_satir_doldur(yeni, "platform", f"{p['hedef'] or 'Sosyal medya'} {p['aspect']}")
            if d1:
                sonuc["doldurulan"].append("platform")
        yeni, d2 = _bos_satir_doldur(yeni, "sure hedefi", f"{p['varsayilan_sure_sn']:g} sn")
        if d2:
            sonuc["doldurulan"].append("sure_hedefi")
        if yeni is not satirlar and sonuc["doldurulan"]:
            _brief_yaz(film, yeni)
    except (OSError, ValueError) as e:      # uygulanamayan film: sessizce bozma, nedeni don
        sonuc["uygulanmadi_nedeni"] = sonuc["uygulanmadi_nedeni"] or f"Uygulanamadi: {e}"
    return sonuc

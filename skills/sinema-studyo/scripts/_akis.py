"""Yonlendirici akis: workflow.json'daki adimlarin durumunu gercek dosyalardan hesaplar. Hicbir sey yazmaz.

Durum: yapildi (simdi'den onceki) | simdi (ilk bitmeyen adim) | kilitli (simdi'den sonrakiler; neden: 'Once: <adim>').
Ayri bir durum dosyasi yoktur; brief.md, anlatim, senaryo.json, continuity.json ve kapilar tek doğruluk kaynagidir.
"""
import hashlib
import json
from datetime import datetime
from pathlib import Path

import _brief_temel
import _kapi
import _ortak
import _senaryo
import _sureklilik
import hikaye

WORKFLOW_YOLU = Path(__file__).resolve().parent.parent / "workflow.json"
KIMLIK_GRUPLARI = (("characters", "karakter"), ("locations", "mekân"), ("time_of_day", "saat"), ("objects", "nesne"))
ZORUNLU_ADIM_ALANLARI = ("id", "ad", "grup", "neden", "eylem", "hedef")
ONAY_DOSYASI = "00_brief/akis_onay.json"
# Ton ve stil onayinin ozeti: bunlardan biri onaydan sonra degisirse onay bayatlar (yonetmen yeniden onaylar).
ONAY_KILIT_ALANLARI = ("capture_lock", "grade_lock", "donem", "kacinilacaklar", "kacinilacaklar_en", "gorsel_kurallar", "audio_default", "kurallar_tr")
ONAY_BRIEF_ALANLARI = ("ton", "kurgu", "referans", "yasak", "ses", "muzik", "zorunlu", "izleyici")


def tanim():
    """workflow.json'u okur ve dogrular: benzersiz kimlik, zorunlu alanlar."""
    veri = json.loads(WORKFLOW_YOLU.read_text(encoding="utf-8"))
    kimlikler = [a.get("id") for a in veri.get("adimlar", [])]
    if not kimlikler or len(set(kimlikler)) != len(kimlikler):
        raise ValueError("workflow.json: adim kimlikleri bos ya da tekrarli")
    for a in veri["adimlar"]:
        eksik = [k for k in ZORUNLU_ADIM_ALANLARI if not a.get(k)]
        if eksik:
            raise ValueError(f"workflow.json: {a.get('id')} adiminda eksik alan: {', '.join(eksik)}")
    return veri


def _adim(adim_id):
    return next((a for a in tanim()["adimlar"] if a["id"] == adim_id), None)


def onay_oku(film):
    """00_brief/akis_onay.json: {onaylar: {adim: {zaman, not, ozet}}}. Yoksa bos."""
    veri = _ortak.json_oku(Path(film) / ONAY_DOSYASI, {}) or {}
    return {"onaylar": dict(veri.get("onaylar") or {})}


def onay_ozeti(film):
    """Ton ve stil kararinin ozeti: kilitler (continuity) + brief yaratici satirlari. Degisirse onay bayatlar."""
    film = Path(film)
    cont = _ortak.json_oku(film / "continuity.json", {}) or {}
    kilitler = {k: cont.get(k) for k in ONAY_KILIT_ALANLARI}
    satirlar = {k: (_brief_temel.brief_alan(film, ad) or "") for k, ad in
                (("ton", "ton"), ("kurgu", "kurgu"), ("referans", "referans"), ("yasak", "yasak"), ("ses", "ses"), ("muzik", "muzik"),
                 ("zorunlu", "zorunlu"), ("izleyici", "izleyici"))}
    return hashlib.sha256(json.dumps({"k": kilitler, "b": satirlar}, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")).hexdigest()[:16]


def onay_ver(film, adim_id, not_=""):
    """Yonetmenin acik onayi (yalniz workflow.json'da `onay: true` olan adimlar). Onay anindaki ozeti saklar."""
    a = _adim(adim_id)
    if not a or not a.get("onay"):
        raise ValueError(f"{adim_id}: bu adim acik onay istemez")
    kayit = {"zaman": datetime.now().isoformat(timespec="seconds"), "not": str(not_ or "").strip(), "ozet": onay_ozeti(film)}
    yol = Path(film) / ONAY_DOSYASI
    yol.parent.mkdir(parents=True, exist_ok=True)
    _ortak.json_guncelle(yol, lambda eski: {"onaylar": {**((eski or {}).get("onaylar") or {}), adim_id: kayit}}, {})
    return kayit


def onay_geri_al(film, adim_id):
    yol = Path(film) / ONAY_DOSYASI
    if yol.is_file():
        _ortak.json_guncelle(yol, lambda eski: {"onaylar": {k: v for k, v in ((eski or {}).get("onaylar") or {}).items() if k != adim_id}}, {})


def _kimlikler(film):
    cont = _ortak.json_oku(Path(film) / "continuity.json", {}) or {}
    out = []
    for grup, ad in KIMLIK_GRUPLARI:
        for kid, kayit in (cont.get(grup) or {}).items():
            k = kayit if isinstance(kayit, dict) else {}
            if _sureklilik.placeholder_mi(kid, _ortak.sureklilik_tarifi(k)):
                continue
            out.append({"grup": grup, "ad": ad, "id": kid, "ref": k.get("ref")})
    return out, cont


def _say(kimlikler):
    sayilar = {ad: sum(1 for k in kimlikler if k["ad"] == ad) for _, ad in KIMLIK_GRUPLARI}
    return ", ".join(f"{n} {ad}" for ad, n in sayilar.items() if n)


def _temel(film):
    tur = _brief_temel.brief_tur(film)
    alanlar = {"amaç": _brief_temel.brief_alan(film, "amac"), "süre": _brief_temel.brief_alan(film, "sure"),
               "platform": _brief_temel.brief_alan(film, "platform")}
    eksik = [ad for ad, v in alanlar.items() if not v]
    if tur is not None and not tur:
        eksik.insert(0, "tür")
    ozet = " · ".join(x for x in (tur, alanlar["süre"], alanlar["platform"]) if x)
    return not eksik, ozet if not eksik else f"Eksik: {', '.join(eksik)}"


def _kapilar(film):
    sl = _ortak.json_oku(Path(film) / "03_previz" / "shotlist.json", {"shots": []}) or {}
    bolgeler = _ortak.bolge_listesi(sl.get("territory"))
    h3 = any(s.get("engine", _ortak.varsayilan_motor()) == "h3" for s in sl.get("shots", []))
    sorun = _kapi.brief_sorunu(film) or (not bolgeler and "gösterim bölgesi yok") or \
        (h3 and sl.get("h3_lisans_kabul") is not True and "H3 lisansı kabul edilmedi") or ""
    if sorun:
        return False, f"Eksik: {sorun}"
    return True, f"{', '.join(bolgeler)}" + (" · H3 lisansı kabul" if h3 else "")


def _ton_ve_stil(film, cont, kilit_tamam):
    """Yonetmenin kararidir: acik onay ister. Onay yoksa ya da onaydan sonra kilit/ton degistiyse tamam degil."""
    kayit = onay_oku(film)["onaylar"].get("gorsel_kurallar")
    if kayit and kayit.get("ozet") == onay_ozeti(film):
        donem = str(cont.get("donem") or "").strip()
        return True, "Onaylandı" + (f": {donem}" if donem else "")
    if kayit:
        return False, "Kurallar onaydan sonra değişti, yeniden onaylayın"
    return False, "Kurallar belirlendi, onayınızı bekliyor" if kilit_tamam else "Şablon kurallar, film için belirlenmedi"


def _sinopsis_bekler(hk):
    """Ham fikir (anlatim_tur=fikir) ve sinopsis henuz onaylanmadiysa ton ve stil beklemeli: ton, onayli sinopsisten
    dogar. Taslak sinopsis yazilinca da sira Sinopsis'te kalir (yonetmen onayi beklenir), Look'a atlanmaz.
    Sinopsis/plan listesi/tam senaryo yazilmis anlatimda sinopsis duzeyi zaten vardir; yine de anlatimdan bir sinopsis
    taslagi turetilmis ve onay bekliyorsa (taslak/bayat) sira ayni sekilde Sinopsis'te kalir: senaryo onayli sinopsisten
    yazilir ve arayuzun 13 adimi Senaryo'yu Look'tan once gosterir. Plan listesi/tam senaryo haric: arayuz orada
    sinopsis onay dugmesi gostermez (`yapisalMi`), bekletmek akisi kilitlerdi."""
    tur = (hk.get("anlatim_tur") or {}).get("tur")
    durum = hk["sinopsis"]["durum"]
    if durum in ("taslak", "bayat") and tur not in _YAPISAL_TURLER:
        return True
    return tur == "fikir" and durum != "onayli"


# Arayuzde sinopsis onay satiri gizlenen turler (gui/frontend/src/lib/story.ts `yapisalMi`).
_YAPISAL_TURLER = frozenset({"plan_listesi", "tam_senaryo"})


_SAHNESIZ_OZET = {
    "taslak": "Sinopsis taslağı onayınızı bekliyor",
    "bayat": "Sinopsis eskidi: anlatım değişti, yeniden yazın",
    "onayli": "Sinopsis onaylı, sahne listesi bekleniyor",
}


def _sirala(adimlar, hk):
    """workflow.json sirasi; sinopsis bekleniyorsa 'sahneler' (sinopsisi ve sahneleri uretir) 'gorsel_kurallar'dan once gelir."""
    if not _sinopsis_bekler(hk):
        return list(adimlar)
    ids = [a["id"] for a in adimlar]
    if "sahneler" not in ids or "gorsel_kurallar" not in ids or ids.index("sahneler") < ids.index("gorsel_kurallar"):
        return list(adimlar)
    sirali = list(adimlar)
    sirali.insert(ids.index("gorsel_kurallar"), sirali.pop(ids.index("sahneler")))
    return sirali


def _h3_plani_yok(film):
    """Gercek planlar var ve hicbiri H3 degil (Blender/kod/still): kimlik referans onizlemesi (AI video girdisi) gerekmez.
    Plan hic yoksa muhafazakar: H3 sayilir (eski davranis)."""
    sl = _ortak.json_oku(Path(film) / "03_previz" / "shotlist.json", {"shots": []}) or {}
    shots = [s for s in sl.get("shots") or [] if isinstance(s, dict) and s.get("id")]
    return bool(shots) and all(str(s.get("engine") or _ortak.varsayilan_motor()).strip().lower() != "h3" for s in shots)


def _olc(film, hk=None):
    """adim kimligi -> (tamam, ozet)."""
    film = Path(film)
    hk = hk or hikaye.durum_hesapla(film)
    sahne = _senaryo.yukle(film).get("sahneler") or []
    kimlikler, cont = _kimlikler(film)
    anlatim_var = bool(hk["anlatim"]["var"])
    tur = (hk.get("anlatim_tur") or {}).get("tur") or ""
    sen = hk["senaryo"]
    kilit_tamam = all(str(cont.get(k) or "").strip() and not _sureklilik._sablon_kilit_mi(cont.get(k)) for k in ("capture_lock", "grade_lock"))
    kilitli_ref = sum(1 for k in kimlikler if k["ref"])
    baglanan = sum(1 for s in sahne if s.get("mekan"))
    ayrintisiz = sum(1 for s in sahne if s.get("zenginlestirildi") is False)
    return {
        "temel": _temel(film),
        "anlatim": (anlatim_var, f"{tur.replace('_', ' ') or 'metin'}, {hk['anlatim']['karakter']} karakter" if anlatim_var else "Henüz yazılmadı"),
        "sahneler": (bool(sahne), f"{len(sahne)} sahne" if sahne
                     else _SAHNESIZ_OZET.get(hk["sinopsis"]["durum"], "Henüz sahne yok")),
        "kimlikler": (bool(kimlikler), _say(kimlikler) if kimlikler else "Henüz çıkarılmadı"),
        "senaryo": (sen["durum"] == "onayli",
                    "Onaylandı" if sen["durum"] == "onayli"
                    else f"{ayrintisiz}/{len(sahne)} sahnenin ayrıntısı yok: Sahne ayrıntılarını yaz" if ayrintisiz
                    else f"Taslak, {baglanan}/{len(sahne)} sahneye kimlik bağlı" if sahne else "Henüz yok"),
        "gorsel_kurallar": _ton_ve_stil(film, cont, kilit_tamam),
        "gorsel_kimlik": ((True, "H3 planı yok: referans önizlemesi gerekmez") if kimlikler and _h3_plani_yok(film)
                          else (bool(kimlikler) and kilitli_ref == len(kimlikler),
                                f"{kilitli_ref}/{len(kimlikler)} kimlik kilitli" if kimlikler else "Önce kimlikler gerekli")),
        "kapilar": _kapilar(film),
    }


def hesapla(film):
    """{adimlar: [...], simdi, sonra, ilerleme, bitti, sonraki_ekran}. Hicbir dosya yazmaz."""
    film = Path(film)
    tan = tanim()
    hk = hikaye.durum_hesapla(film)
    olcum = _olc(film, hk)
    sirali_adimlar = _sirala(tan["adimlar"], hk)
    simdi = next((a["id"] for a in sirali_adimlar if not olcum[a["id"]][0]), None)
    simdi_ad = next((a["ad"] for a in sirali_adimlar if a["id"] == simdi), "")
    temel_bayat = bool(_brief_temel.temel_kaynak_oku(film)) and _brief_temel.temel_hash(film) != _brief_temel.temel_kaynak_oku(film)
    adimlar = []
    simdi_goruldu = False
    for a in sirali_adimlar:
        tamam, ozet = olcum[a["id"]]
        # Simdi'den sonraki adimlar kendi dosyalari hazir olsa bile kilitli gorunur: sira bozulmaz, gelince otomatik gecilir.
        durum = "simdi" if a["id"] == simdi else "kilitli" if simdi_goruldu else "yapildi"
        simdi_goruldu = simdi_goruldu or a["id"] == simdi
        adimlar.append({
            "id": a["id"], "ad": a["ad"], "grup": a["grup"], "durum": durum, "ozet": ozet, "neden": a["neden"],
            "eylem": a["eylem"], "hedef": a["hedef"], "onay": bool(a.get("onay")), "onay_eylem": a.get("onay_eylem", ""),
            "kilit_nedeni": f"Önce: {simdi_ad}" if durum == "kilitli" else "",
            "bayat": bool((durum == "yapildi" and temel_bayat and a.get("temele_bagli")) or (a.get("onay") and "yeniden onaylayın" in ozet)),
        })
    sirali = [a["id"] for a in adimlar]
    sonra = sirali[sirali.index(simdi) + 1] if simdi and sirali.index(simdi) + 1 < len(sirali) else None
    return {"film": film.name, "adimlar": adimlar, "simdi": simdi, "sonra": sonra,
            "ilerleme": {"yapildi": sum(1 for a in adimlar if a["durum"] == "yapildi"), "toplam": len(adimlar)},
            "bitti": simdi is None, "sonraki_ekran": tan["sonraki_ekran"]}

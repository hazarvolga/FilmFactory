"""Omurga A1: tek adim kaydi (workflow.json "omurga") ve durust durum hesabi.

Dort durum motorunu (oto.durum_hesapla, _akis.hesapla, dort_kapi_raporu, _uretim_durum kilitleri) tek modelde birlestirir.
Kurallar: "tamam" yalniz gecti/onayli; kapi bloku veya uyarisi "kaldi"; pilotun otomatik on-onayi yonetmen onayi sayilmaz;
denetimi (kaynagi) olmayan adim "tanimsiz" kalir ve film bitmis gorunmez. Hicbir dosya yazmaz.
"""
import copy
import json
from pathlib import Path

WORKFLOW = Path(__file__).resolve().parent.parent / "workflow.json"

DURUMLAR = ("bekliyor", "sirada", "kaldi", "gecti", "onay_bekliyor", "onayli", "bayat", "tanimsiz")
TAMAM = frozenset({"gecti", "onayli"})
URETILMIS = frozenset({"gecti", "onayli", "onay_bekliyor", "kaldi", "bayat"})
KAYNAK_TURLERI = ("oto", "akis", "kapi", "kilit")
KAPILAR = ("script_gate", "look_gate", "production_gate", "editorial_gate")


# ---------------------------------------------------------------- kayit

def ham_tanim():
    """workflow.json 'omurga' bolumunun kopyasi (dogrulanmamis)."""
    veri = json.loads(WORKFLOW.read_text(encoding="utf-8"))
    if "omurga" not in veri:
        raise ValueError("workflow.json icinde 'omurga' bolumu yok")
    return copy.deepcopy(veri["omurga"])


def _kimlik_denetle(adimlar):
    sira = {}
    for i, a in enumerate(adimlar):
        if not a.get("id") or not a.get("ad"):
            raise ValueError(f"{i}. adimda id veya ad eksik")
        if a["id"] in sira:
            raise ValueError(f"adim kimligi tekrar ediyor: {a['id']}")
        sira[a["id"]] = i
    return sira


def _adim_denetle(a, i, sira, kararlar):
    for g in a.get("girdiler") or []:
        if g not in sira:
            raise ValueError(f"{a['id']}: bilinmeyen girdi: {g}")
        if sira[g] >= i:
            raise ValueError(f"{a['id']}: girdi {g} bu adimdan sonra geliyor")
    if a.get("karar") is not None and a["karar"] not in kararlar:
        raise ValueError(f"{a['id']}: tanimsiz karar: {a['karar']}")
    kaynak = a.get("kaynak")
    if kaynak and kaynak.partition(":")[0] not in KAYNAK_TURLERI:
        raise ValueError(f"{a['id']}: bilinmeyen kaynak turu: {kaynak}")
    if a.get("onay", "yok") not in ("yok", "yonetmen"):
        raise ValueError(f"{a['id']}: gecersiz onay: {a.get('onay')}")


def dogrula(veri):
    """Kaydi denetler; hatada ValueError. Girdiler her zaman kendinden once gelir (dongu yok)."""
    adimlar = veri.get("adimlar") or []
    sira = _kimlik_denetle(adimlar)
    kararlar = {a["id"] for a in adimlar if a.get("tur") == "karar"}
    for i, a in enumerate(adimlar):
        _adim_denetle(a, i, sira, kararlar)
    return veri


def tanim():
    """Dogrulanmis kayit; her adima onundeki son karar ('karar') ve ekran adi ('ekran') eklenir."""
    veri = dogrula(ham_tanim())
    ekranlar = veri.get("ekranlar") or {}
    adimlar, son_karar = [], None
    for a in veri["adimlar"]:
        no = a.get("no")
        adimlar.append({**a, "karar": a.get("karar", son_karar), "ekran": ekranlar.get(str(no), "Karar") if no else "Karar"})
        if a.get("tur") == "karar":
            son_karar = a["id"]
    kararlar = [{"id": a["id"], "ad": a["ad"]} for a in adimlar if a.get("tur") == "karar"]
    return {"ekranlar": ekranlar, "kararlar": kararlar, "adimlar": adimlar}


# ---------------------------------------------------------------- kaynak okuma

def _ham_oto(a, kayit):
    if not kayit or kayit.get("durum") != "tamam":
        return None, ""
    ozet = kayit.get("ozet") or ""
    if a.get("onay") != "yonetmen":
        return "gecti", ozet
    kaynak = kayit.get("kaynak")
    if kaynak == "otomatik":
        return "onay_bekliyor", "Pilotun otomatik ön-onayı var; yönetmen onayı gerekir."
    # kaynak yok = onaylanacak bir sey yok (ornek: AI plani yoksa niyet); onayli yalniz yonetmen kaydiyla
    return ("onayli" if kaynak == "yonetmen" else "gecti"), ozet


def _ham_akis(a, kayit):
    if not kayit or kayit.get("durum") != "yapildi":
        return None, ""
    ozet = kayit.get("ozet") or ""
    if a.get("onay") != "yonetmen":
        return "gecti", ozet
    if kayit.get("onay"):
        return "onayli", ozet
    return "onay_bekliyor", f"Dosya var ama yönetmen onayı kaydı yok ({ozet})." if ozet else "Yönetmen onayı kaydı yok."


def _ham_kapi(kayit):
    if not kayit:
        return None, ""
    return ("gecti" if kayit.get("durum") == "ok" else "kaldi"), kayit.get("detay") or ""


_KILIT_DURUMU = {"ok": ("onayli", "Kilit verildi."),
                 "otomatik": ("onay_bekliyor", "Kilit pilotun otomatik ön-onayı; yönetmen onayı gerekir."),
                 "bayat": ("bayat", "Kilitten sonra girdiler değişti; yeniden onay gerekir.")}


def _ham_kilit(kayit):
    return _KILIT_DURUMU.get((kayit or {}).get("durum"), (None, ""))


def _ham_durum(a, kaynaklar):
    """(durum|None, neden, dogrulandi). None = henuz uretilmemis."""
    kaynak = a.get("kaynak")
    if not kaynak:
        return "tanimsiz", "Bu adımın denetimi henüz yok; tamam sayılmaz.", False
    tur, _, ad = kaynak.partition(":")
    kayit = (kaynaklar.get(tur) or {}).get(ad)
    if tur == "oto":
        return (*_ham_oto(a, kayit), False)
    if tur == "akis":
        return (*_ham_akis(a, kayit), False)
    if tur == "kapi":
        durum, neden = _ham_kapi(kayit)
        return durum, neden, durum is not None
    return (*_ham_kilit(kayit), False)


# ---------------------------------------------------------------- birlestirme

def _adim_sonucu(a, kaynaklar, durumlar, gecilebilir):
    """gecilebilir: tamam olan ya da girdileri hazir olan tanimsiz adimlar (zincir denetimsiz adimdan atlamaz)."""
    ham, neden, dogrulandi = _ham_durum(a, kaynaklar)
    girdiler_hazir = all(g in gecilebilir for g in a.get("girdiler") or [])
    if ham == "tanimsiz":
        durum = ham
    elif ham is None:
        durum = ("onay_bekliyor" if a.get("tur") == "karar" else "sirada") if girdiler_hazir else "bekliyor"
    elif not girdiler_hazir and (ham not in TAMAM or a["kaynak"].startswith("kapi:")):
        durum, neden, dogrulandi = "bekliyor", "", False  # girdisi olmayan kapi sonucu anlamsiz
    else:
        durum = ham
    if durum == "onay_bekliyor" and not neden:
        neden = "Yönetmen kararı bekleniyor."
    karar = a.get("karar")
    sira_disi = bool(karar) and durum in URETILMIS and durumlar.get(karar) not in TAMAM
    if durum in TAMAM or (durum == "tanimsiz" and girdiler_hazir):
        gecilebilir.add(a["id"])
    return {"id": a["id"], "ad": a["ad"], "no": a.get("no"), "ekran": a.get("ekran"), "tur": a.get("tur", "adim"),
            "durum": durum, "neden": neden, "karar": karar, "dogrulandi": dogrulandi, "sira_disi": sira_disi}


def _kosu(adimlar, siradaki):
    if siradaki is None:
        return {"hedef_karar": None, "kalan": 0}
    ids = [a["id"] for a in adimlar]
    bas = ids.index(siradaki)
    hedef = next((a["id"] for a in adimlar[bas:] if a["tur"] == "karar"), None)
    son = ids.index(hedef) + 1 if hedef else len(adimlar)
    kalan = sum(1 for a in adimlar[bas:son] if a["durum"] not in TAMAM)
    return {"hedef_karar": hedef, "kalan": kalan}


def _ozet(adimlar, siradaki, bitti):
    if bitti:
        return "Tüm adımlar geçti ve onaylandı. Film teslime hazır."
    adlar = {a["id"]: a["ad"] for a in adimlar}
    parcalar = []
    kalan = [a for a in adimlar if a["durum"] == "kaldi"]
    if kalan:
        parcalar.append(f"{len(kalan)} adım kaldı: " + ", ".join(a["ad"] for a in kalan[:3]) + ".")
    if siradaki:
        parcalar.append(f"Sıradaki: {adlar[siradaki]}.")
    tanimsiz = sum(1 for a in adimlar if a["durum"] == "tanimsiz")
    if tanimsiz:
        parcalar.append(f"{tanimsiz} adımın denetimi yok; film bitmiş sayılmaz.")
    return " ".join(parcalar)


def birlestir(tan, kaynaklar):
    """Saf fonksiyon: kayit + kaynak sozlukleri ({oto, akis, kapi, kilit}) -> durum modeli."""
    durumlar, adimlar, gecilebilir = {}, [], set()
    for a in tan["adimlar"]:
        sonuc = _adim_sonucu(a, kaynaklar, durumlar, gecilebilir)
        durumlar[a["id"]] = sonuc["durum"]
        adimlar.append(sonuc)
    siradaki = next((a["id"] for a in adimlar if a["id"] not in gecilebilir and a["durum"] != "tanimsiz"), None)
    bitti = all(a["durum"] in TAMAM for a in adimlar)
    return {"kararlar": tan["kararlar"], "adimlar": adimlar, "siradaki": siradaki,
            "kosu": _kosu(adimlar, siradaki), "bitti": bitti, "ozet": _ozet(adimlar, siradaki, bitti)}


# ---------------------------------------------------------------- gercek film

def _oto_kaynagi(film):
    import oto
    return {a["id"]: a for a in oto.durum_hesapla(film).get("adimlar") or []}


def _akis_kaynagi(film):
    import _akis
    return {a["id"]: a for a in _akis.hesapla(film).get("adimlar") or []}


def _kapi_kaynagi(film):
    import _uretim_kapilari
    rapor = _uretim_kapilari.dort_kapi_raporu(film)
    return {f"{k}/{m['id']}": m for k in KAPILAR for m in (rapor.get(k) or {}).get("maddeler") or []}


def _kilit_kaynagi(film):
    import _uretim_durum
    r = _uretim_durum.hesapla(film)
    return {k: r.get(k) or {} for k in ("kilit_1", "kilit_2")}


_OKUYUCULAR = {"oto": _oto_kaynagi, "akis": _akis_kaynagi, "kapi": _kapi_kaynagi, "kilit": _kilit_kaynagi}


def kaynaklari_oku(film):
    """Her motoru ayri korur: biri cokerse o kaynak bos kalir ve hata listelenir (adimlar 'tamam' sanilmaz)."""
    kaynaklar, hatalar = {}, []
    for ad, okuyucu in _OKUYUCULAR.items():
        try:
            kaynaklar[ad] = okuyucu(film)
        except Exception as e:  # noqa: BLE001 - motor hatasi raporlanir, durum hesabi surer
            kaynaklar[ad] = {}
            hatalar.append(f"{ad}: {e}")
    return kaynaklar, hatalar


def hesapla(film):
    """Filmin omurga durumu. Salt okunur."""
    film = Path(film).resolve()
    kaynaklar, hatalar = kaynaklari_oku(film)
    return {"film": film.name, **birlestir(tanim(), kaynaklar), "hatalar": hatalar}

"""Omurga A1/A2: tek adim kaydi (workflow.json "omurga") ve durust durum hesabi.

Dort durum motorunu (oto.durum_hesapla, _akis.hesapla, dort_kapi_raporu, _uretim_durum kilitleri) tek modelde birlestirir.
Kurallar: "tamam" yalniz gecti/onayli; kapi bloku veya uyarisi "kaldi"; pilotun otomatik on-onayi yonetmen onayi sayilmaz;
denetimi (kaynagi) olmayan adim "tanimsiz" kalir ve film bitmis gorunmez. A2: adimin dogrulayicilari
(_dogrulayici) ciktinin icerigini olcer; dosya var ama icerik yanlissa adim "kaldi" olur ve duzeltme onerisi tasir.
Hicbir dosya yazmaz.
"""
import copy
import hashlib
import json
from pathlib import Path

WORKFLOW = Path(__file__).resolve().parent.parent / "workflow.json"

DURUMLAR = ("bekliyor", "sirada", "kaldi", "gecti", "onay_bekliyor", "onayli", "bayat", "sira_disi", "tanimsiz", "uygulanmaz")
TAMAM = frozenset({"gecti", "onayli"})
BITMIS = TAMAM | {"uygulanmaz"}  # uygulanmaz: bu filmde denetlenecek sey yok; akisi tutmaz ama "gecti" de denmez
URETILMIS = frozenset({"gecti", "onayli", "onay_bekliyor", "kaldi", "bayat"})
KAYNAK_TURLERI = ("oto", "akis", "kapi", "kilit", "karar")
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
    import _dogrulayici
    for d in a.get("dogrulayicilar") or []:
        if d not in _dogrulayici.DOGRULAYICILAR:
            raise ValueError(f"{a['id']}: bilinmeyen dogrulayici: {d}")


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
    if not kayit:
        return None, ""
    if kayit.get("durum") == "hazir" and a["id"] == "sinopsis":
        return "onay_bekliyor", kayit.get("ozet") or "Taslak hazır, yönetmen onayı bekleniyor."
    if kayit.get("durum") != "tamam":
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
    if kayit.get("durum") == "ok":
        return "gecti", kayit.get("detay") or ""
    # Otomatik kipte uyariya donen kapi maddesi (goz denetimi): gercek eksik degil, yonetmen sozu bekleyen adim.
    # Ertelenebilir kapi (yalniz H3 lisansi eksik): yonetmen sozu bekler, cekim kapisi yine durdurur.
    return ("onay_bekliyor" if kayit.get("otomatik") or kayit.get("ertelenebilir") else "kaldi"), kayit.get("detay") or ""


_KILIT_DURUMU = {"ok": ("onayli", "Kilit verildi."),
                 "otomatik": ("onay_bekliyor", "Kilit pilotun otomatik ön-onayı; yönetmen onayı gerekir."),
                 "bayat": ("bayat", "Kilitten sonra girdiler değişti; yeniden onay gerekir.")}


def _ham_kilit(kayit):
    return _KILIT_DURUMU.get((kayit or {}).get("durum"), (None, ""))


# ---------------------------------------------------------------- Karar A (A4)

KARAR_KIMLIK_GRUPLARI = ("characters", "locations", "objects", "time_of_day")


def _json_sessiz(yol, varsayilan):
    try:
        veri = json.loads(Path(yol).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return varsayilan
    return veri if isinstance(veri, type(varsayilan)) else varsayilan


def karar_a_ozeti(film):
    """Karar A'nin onayladigi icerigin ozeti: senaryo sahneleri (planlar haric), look DNA (meta haric) ve kimliklerin
    ad/tarifi. Pilotun is bayraklari (kontrol_gerekli, planlar, kilit alanlari) karari bayatlatmaz."""
    import _dogrulayici
    import _look_dna
    film = Path(film)
    sen = _json_sessiz(film / "02_senaryo" / "senaryo.json", {})
    sahneler = [{k: v for k, v in s.items() if k != "planlar"} for s in sen.get("sahneler") or [] if isinstance(s, dict)]
    cont = _json_sessiz(film / "continuity.json", {})
    kimlik = {g: {k: {"tr": (v or {}).get("tr"), "description": (v or {}).get("description")}
                  for k, v in (cont.get(g) or {}).items() if isinstance(v, dict)}
              for g in KARAR_KIMLIK_GRUPLARI}
    look = _dogrulayici._look_yapraklari(_look_dna.yukle(film))
    metin = json.dumps({"sahneler": sahneler, "kimlik": kimlik, "look": look}, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(metin.encode("utf-8")).hexdigest()[:16]


def _k3_durumu(onaylar):
    kayit = onaylar.get("teslim") or onaylar.get("k3")
    if not isinstance(kayit, dict):
        return {"durum": None}
    kaynak = kayit.get("kaynak")
    if kaynak == "yonetmen":
        return {"durum": "ok", "not": kayit.get("not"), "zaman": kayit.get("zaman")}
    if kaynak == "otomatik":
        return {"durum": "otomatik", "not": kayit.get("not"), "zaman": kayit.get("zaman")}
    return {"durum": None}


def karar_durumu(film):
    """{'karar_a': {durum: 'ok'|'bayat'|None, ...}, 'k3': {durum: 'ok'|'otomatik'|'bayat'|None, ...}}."""
    onaylar = _json_sessiz(Path(film) / "onaylar.json", {}).get("onaylar") or {}
    if not isinstance(onaylar, dict):
        onaylar = {}
    kayit = onaylar.get("karar_a")
    if not isinstance(kayit, dict) or kayit.get("kaynak") != "yonetmen":
        karar_a = {"durum": None}
    else:
        durum = "ok" if kayit.get("ozet") == karar_a_ozeti(film) else "bayat"
        karar_a = {"durum": durum, "not": kayit.get("not"), "zaman": kayit.get("zaman")}
    return {"karar_a": karar_a, "k3": _k3_durumu(onaylar)}


def _eski_karar_a_parcalari(kaynaklar):
    """Eski filmde ayri verilmis uc onay: senaryo (yonetmen), ton/stil (gorsel_kurallar), kimlik referanslari."""
    senaryo = ((kaynaklar.get("oto") or {}).get("senaryo") or {}).get("kaynak") == "yonetmen"
    akis = kaynaklar.get("akis") or {}
    look = bool((akis.get("gorsel_kurallar") or {}).get("onay"))
    kimlik = (akis.get("gorsel_kimlik") or {}).get("durum") == "yapildi"
    return {"senaryo onayı": senaryo, "look onayı": look, "kimlik referansları": kimlik}


def _ham_karar(kayit, kaynaklar, ad="karar_a"):
    durum = (kayit or {}).get("durum")
    if durum == "ok":
        return "onayli", f"Yönetmen kararı: {kayit.get('not') or ''}".strip()
    if durum == "otomatik":
        return "onay_bekliyor", "Pilotun otomatik ön-onayı var; yönetmen onayı gerekir."
    if ad == "k3":
        if durum == "bayat":
            return "bayat", "Teslim onayından sonra master değişti; yeniden onay gerekir."
        return None, "Teslim onayı (K3) bekleniyor."
    if durum == "bayat":
        return "bayat", "Karar A'dan sonra hikâye, look ya da kimlikler değişti; yeniden onay gerekir."
    if (kaynaklar.get("karar") or {}).get("_kipi") == "engelle":
        # Yeni film: Karar A yalniz yonetmenin kendi sozudur; eski uc ayri onay onun yerine gecmez.
        return None, "Karar A bekleniyor: hikâyeyi, look'u ve kimlikleri inceleyip kendi sözünüzle onaylayın."
    parcalar = _eski_karar_a_parcalari(kaynaklar)
    if all(parcalar.values()):
        return "onayli", "Eski onaylardan eşlendi (senaryo, look ve kimlik ayrı ayrı onaylanmış)."
    eksik = [k for k, var in parcalar.items() if not var]
    return None, "Karar A bekleniyor; eski onaylarda eksik: " + ", ".join(eksik) + "."


def _ham_durum(a, kaynaklar):
    """(durum|None, neden, dogrulandi). None = henuz uretilmemis."""
    kaynak = a.get("kaynak")
    if not kaynak:
        if a.get("dogrulayicilar"):
            return None, "", False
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
    if tur == "karar":
        return (*_ham_karar(kayit, kaynaklar, ad=ad), False)
    return (*_ham_kilit(kayit), False)


def _dogrulama_sonuclari(a, kaynaklar):
    hazir = kaynaklar.get("dogrulama") or {}
    bos = {"durum": "eksik", "neden": "", "oneri": None}
    return [{"ad": d, **{k: (hazir.get(d) or bos).get(k) for k in ("durum", "neden", "oneri")}}
            for d in a.get("dogrulayicilar") or []]


def _dogrulayici_uygula(a, sonuclar, ham, neden, dogrulandi):
    """Kaynak sonucunu dogrulayicilarla birlestirir -> (durum, neden, dogrulandi, oneri)."""
    if not sonuclar:
        return ham, neden, dogrulandi, None
    kaldi = [r for r in sonuclar if r["durum"] == "kaldi"]
    if kaldi:
        return "kaldi", " ".join(r["neden"] for r in kaldi), True, kaldi[0]["oneri"]
    hata = [r for r in sonuclar if r["durum"] == "hata"]
    if hata:
        return "tanimsiz", "Denetim çalışamadı: " + " ".join(r["neden"] for r in hata), False, None
    durumlar = {r["durum"] for r in sonuclar}
    notlar = " ".join(r["neden"] for r in sonuclar if r["neden"])
    if a.get("kaynak"):
        if ham in TAMAM and durumlar <= {"gecti", "uygulanmaz"}:
            return ham, " ".join(x for x in (neden, notlar) if x), True, None
        return ham, neden, dogrulandi, None
    if "eksik" in durumlar:
        return None, "", False, None
    return ("uygulanmaz" if durumlar == {"uygulanmaz"} else "gecti"), notlar, True, None


# ---------------------------------------------------------------- birlestirme

def _sonrasi_kumesi(adimlar, kok_id):
    """kok_id adimina dogrudan veya dolayli bagli tum asagi-akis adim kimlikleri (topolojik sirada)."""
    bagli = set()
    for a in adimlar:
        girdiler = a.get("girdiler") or []
        if kok_id in girdiler or any(g in bagli for g in girdiler):
            bagli.add(a["id"])
    return bagli


def _adim_sonucu(a, kaynaklar, durumlar, gecilebilir, gecilmis=frozenset(), cekim_sonrasi=frozenset()):
    """gecilebilir: girdileri hazir ve tamam olan, tanimsiz ya da gecilmis icindeki onay_bekliyor adimlar."""
    sonuclar = _dogrulama_sonuclari(a, kaynaklar)
    ham, neden, dogrulandi, oneri = _dogrulayici_uygula(a, sonuclar, *_ham_durum(a, kaynaklar))
    girdiler_hazir = all(g in gecilebilir for g in a.get("girdiler") or [])
    cekim_eksik = (a["id"] in cekim_sonrasi) and ("cekim" in durumlar) and (durumlar["cekim"] not in BITMIS)
    if ham == "tanimsiz":
        durum = ham
    elif cekim_eksik:
        # PV-2 kapisi: cekim henuz tamamlanmamisken asagi-akis adimlar gecti veya kilitleyici kaldi sayilmaz.
        if ham in TAMAM:
            durum = "sira_disi"
            neden = "Çekim tamamlanmadan üretildi; çekimden sonra yeniden değerlendirilir."
            dogrulandi, oneri = False, None
        else:
            durum, neden, dogrulandi, oneri = "bekliyor", "", False, None
    elif ham is None:
        durum = ("onay_bekliyor" if a.get("tur") == "karar" else "sirada") if girdiler_hazir else "bekliyor"
    elif not girdiler_hazir and (ham not in TAMAM or (a.get("kaynak") or "kapi:").startswith("kapi:")):
        durum, neden, dogrulandi, oneri = "bekliyor", "", False, None  # girdisi olmayan denetim sonucu anlamsiz
    else:
        durum = ham
    if durum == "onay_bekliyor" and not neden:
        neden = "Yönetmen kararı bekleniyor."
    karar = a.get("karar")
    sira_disi = (durum == "sira_disi") or (bool(karar) and durum in URETILMIS and durumlar.get(karar) not in TAMAM)
    if girdiler_hazir and (durum in BITMIS or durum == "tanimsiz" or (durum == "onay_bekliyor" and a["id"] in gecilmis)):
        gecilebilir.add(a["id"])
    return {"id": a["id"], "ad": a["ad"], "no": a.get("no"), "ekran": a.get("ekran"), "tur": a.get("tur", "adim"),
            "durum": durum, "neden": neden, "karar": karar, "dogrulandi": dogrulandi, "sira_disi": sira_disi,
            "oneri": oneri, "dogrulayicilar": sonuclar}


def _kosu(adimlar, siradaki):
    if siradaki is None:
        return {"hedef_karar": None, "kalan": 0}
    ids = [a["id"] for a in adimlar]
    bas = ids.index(siradaki)
    hedef = next((a["id"] for a in adimlar[bas:] if a["tur"] == "karar"), None)
    son = ids.index(hedef) + 1 if hedef else len(adimlar)
    kalan = sum(1 for a in adimlar[bas:son] if a["durum"] not in BITMIS)
    return {"hedef_karar": hedef, "kalan": kalan}


def _ozet(adimlar, siradaki, bitti):
    if bitti:
        return "Tüm adımlar geçti ve onaylandı. Film teslime hazır."
    adlar = {a["id"]: a["ad"] for a in adimlar}
    ids = [a["id"] for a in adimlar]
    siradaki_idx = ids.index(siradaki) if siradaki in ids else len(adimlar)
    parcalar = []
    kalan = [a for i, a in enumerate(adimlar) if a["durum"] == "kaldi" and i <= siradaki_idx]
    if kalan:
        parcalar.append(f"{len(kalan)} adım kaldı: " + ", ".join(a["ad"] for a in kalan[:3]) + ".")
    if siradaki:
        parcalar.append(f"Sıradaki: {adlar[siradaki]}.")
    tanimsiz = sum(1 for a in adimlar if a["durum"] == "tanimsiz")
    if tanimsiz:
        parcalar.append(f"{tanimsiz} adımın denetimi yok; film bitmiş sayılmaz.")
    return " ".join(parcalar)


def birlestir(tan, kaynaklar, gecilmis=frozenset()):
    """Saf fonksiyon: kayit + kaynak sozlukleri ({oto, akis, kapi, kilit}) -> durum modeli."""
    gecilmis = frozenset(gecilmis or ())
    cekim_sonrasi = _sonrasi_kumesi(tan["adimlar"], "cekim")
    durumlar, adimlar, gecilebilir = {}, [], set()
    for a in tan["adimlar"]:
        sonuc = _adim_sonucu(a, kaynaklar, durumlar, gecilebilir, gecilmis, cekim_sonrasi)
        durumlar[a["id"]] = sonuc["durum"]
        adimlar.append(sonuc)
    siradaki = next((a["id"] for a in adimlar if a["id"] not in gecilebilir and a["durum"] != "tanimsiz"), None)
    bitti = all(a["durum"] in BITMIS for a in adimlar)
    return {"kararlar": tan["kararlar"], "adimlar": adimlar, "siradaki": siradaki,
            "kosu": _kosu(adimlar, siradaki), "bitti": bitti, "ozet": _ozet(adimlar, siradaki, bitti)}


# ---------------------------------------------------------------- gercek film

def _oto_kaynagi(film):
    import hikaye
    import oto

    kaynak = {a["id"]: a for a in oto.durum_hesapla(film).get("adimlar") or []}
    # İlk geçiş, kimliklerle tamamlanacak ikinci geçişin onayını beklemez.
    senaryo = hikaye.durum_hesapla(film)["senaryo"]
    adet, detayli = senaryo["sahne"], senaryo["detayli"]
    hazir = adet > 0 and adet == detayli and senaryo["durum"] in {"taslak", "onayli"}
    kaynak["senaryo_gecis1"] = {"durum": "tamam" if hazir else "bekliyor",
                                "ozet": f"{detayli}/{adet} sahnenin ilk geçişi tamamlandı." if hazir else ""}
    return kaynak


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


def _dogrulama_kaynagi(film):
    import _dogrulayici
    adlar = list(dict.fromkeys(d for a in tanim()["adimlar"] for d in a.get("dogrulayicilar") or []))
    return _dogrulayici.calistir(film, adlar)


def _karar_kaynagi(film):
    import _adim_durumu as kendi  # testler karar_durumu'nu degistirebilsin diye modul uzerinden
    return {**kendi.karar_durumu(film), "_kipi": kendi.kapi_kipi(film)}


_OKUYUCULAR = {"oto": _oto_kaynagi, "akis": _akis_kaynagi, "kapi": _kapi_kaynagi, "kilit": _kilit_kaynagi,
               "karar": _karar_kaynagi, "dogrulama": _dogrulama_kaynagi}


def kaynaklari_oku(film):
    """Her motoru ayri korur: biri cokerse o kaynak bos kalir ve hata listelenir (adimlar 'tamam' sanilmaz)."""
    kaynaklar, hatalar = {}, []
    for ad, okuyucu in _OKUYUCULAR.items():
        try:
            kaynaklar[ad] = okuyucu(film)
        except (Exception, SystemExit) as e:  # noqa: BLE001 - motor hatasi (ya da _ortak.hata cikisi) raporlanir, durum hesabi surer
            kaynaklar[ad] = {}
            hatalar.append(f"{ad}: {e}")
    return kaynaklar, hatalar


def kapi_kipi(film):
    """'engelle': film omurga kapili acildi (onaylar.json omurga_kapi); 'uyar': eski film, kapilar yalniz uyarir."""
    yol = Path(film) / "onaylar.json"
    try:
        veri = json.loads(yol.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "uyar"
    return "engelle" if isinstance(veri, dict) and veri.get("omurga_kapi") == "engelle" else "uyar"


KARAR_KIPLERI = ("otomatik", "yonetmen")


def karar_kipi(film):
    """'otomatik': onay bekleyen yonetmen kararlari pilotu durdurmaz, uyari olur (Faz B). 'yonetmen' (varsayilan,
    eski filmler): kararlar durak. Her iki kipte H3 lisansi ve GPU onayi otomatiklesmez."""
    try:
        veri = json.loads((Path(film) / "onaylar.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return "yonetmen"
    return "otomatik" if isinstance(veri, dict) and veri.get("kip") == "otomatik" else "yonetmen"


def hesapla(film, gecilmis=frozenset()):
    """Filmin omurga durumu. Salt okunur."""
    film = Path(film).resolve()
    kaynaklar, hatalar = kaynaklari_oku(film)
    return {"film": film.name, **birlestir(tanim(), kaynaklar, gecilmis), "kip": karar_kipi(film), "hatalar": hatalar}

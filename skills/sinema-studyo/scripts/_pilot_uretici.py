"""Karar kuyrugu uretici koprusu: omurga adimi -> bugunku oto.py ureticileri (yalniz sinema.py alt komutlari).

  calistir      uretir, onay vermez (sinopsis yalniz taslak; onaylar oto_karar / karar_uygula'nin isi)
  oto_karar     pilotun on-onayi: oto.py'nin otomatik kipte izledigi yol (`--kaynak otomatik`)
  karar_uygula  yonetmen karari (`--kaynak yonetmen`); bos not ve liste disi secim ValueError
  teslim        secilen codec/boyutla master (durak 3 plani)
  karar_verisi  on yuzun cizecegi veri

`runner_fn(komut, args) -> (rc, stdout, stderr)` oto.baslat ile ayni sozlesmedir. h3_lisans_kabul ve --kapi-atla
burada asla kullanilmaz; tanimsiz eslemeler KeyError verir (sessiz gecis yok).
"""
import csv
import os
import re
import tempfile
from pathlib import Path

import _adim_durumu
import _dogrulayici
import _kapi
import _look_dna
import _omurga_kapi
import _ortak
import _pilot_kare
import _pilot_kayit
import _motor_dagit
import _zirve_rolu
import oto

# omurga adimi -> oto.py Durak 1 adimi (yalniz ureticisi olanlar; digerleri dogrulayici/kapi ile denetlenir)
DURAK1_URETICI = {
    "temel": "brief", "anlatim": "brief", "sinopsis": "sinopsis", "sahneler": "sahneler",
    "senaryo_gecis1": "senaryo", "senaryo_gecis2": "senaryo", "look_oneri": "look", "sureklilik": "sureklilik",
    "kaynaklar": "kaynaklar", "referanslar": "referanslar", "baglanti": "baglanti", "plan_taslagi": "plan_taslagi",
    "niyet": "niyet", "keyframes": "keyframes", "storyboard_tahta": "storyboard_tahta", "ses_taslagi": "ses_taslagi",
}
_DURAK1 = ("temel", "bolge_lisans", "anlatim", "sinopsis", "sahneler", "senaryo_gecis1", "look_oneri", "look_tutarlilik",
           "sureklilik", "kaynaklar", "gercek_boy", "referanslar", "senaryo_gecis2", "baglanti", "plan_taslagi",
           "motor_secimi", "niyet", "keyframes", "goz_denetimi", "storyboard_tahta", "animatik", "ses_taslagi")
_DURAK2 = ("cekim", "take_qc", "dailies", "kurgu", "kesilemez_an", "muzik", "sfx", "miks")
_DURAK3 = ("master", "master_olcum", "lisans_raporu")
SEGMENT = {**dict.fromkeys(_DURAK1, "durak1"), **dict.fromkeys(_DURAK2, "durak2"), **dict.fromkeys(_DURAK3, "durak3")}
# calistir'da onay komutu suzulecek Durak 1 adimlari (sinopsis taslak kalir; niyet onayi oto_karar'da)
ONAYSIZ_ADIMLAR = ("sinopsis", "niyet")

CEKIM_KATMANI = "orta"
SECIM_KATMANLARI = ("orta", "kilit")
CODECLER = ("hevc10", "prores", "h264")
BOYUTLAR = {"16:9": ("1920x1080", "2560x1440", "3840x2160"), "21:9": ("1920x804", "3840x1608")}
GENIS_ORANLAR = ("21:9", "2.39:1")
VARSAYILAN_TESLIM = {"codec": "hevc10", "boyut": "3840x2160"}
TAKE_KARARLARI = ("SECILDI", "YEDEK", "RED")
PILOT_NOTU = "Otomatik pilot (karar kuyrugu)"
_SAYI = re.compile(r"\d+(?:[.,]\d+)?")


# ---------------------------------------------------------------- ortak yardimcilar

def _adim_adi(adim):
    return next((a["ad"] for a in _adim_durumu.tanim()["adimlar"] if a["id"] == adim), adim)


def _kos(runner_fn, komut, args):
    """Komutu kosar; hata verirse RuntimeError (karar sessizce yazilmamis sayilmaz)."""
    rc, out, err = runner_fn(komut, args)
    if rc != 0:
        raise RuntimeError((err or out or f"{komut} cikis {rc}").strip()[-400:])
    return out


def _not_zorunlu(deger, ne):
    metin = str(deger or "").strip()
    if not metin:
        raise ValueError(f"{ne} için yönetmenin notu gerekli.")
    return metin


def _onaylar(film):
    return _kapi.onay_oku(film)["onaylar"]


def _sinopsis_metni(film):
    p = Path(film) / "02_senaryo" / "sinopsis.md"
    return p.read_text(encoding="utf-8").strip() if p.exists() else ""


def _shotlist(film):
    return _ortak.json_oku(Path(film) / "03_previz" / "shotlist.json", {"shots": []})


def _rapor_uyarilari(rc, rapor):
    uyarilar = list((rapor or {}).get("uyarilar") or [])
    neden = (rapor or {}).get("son_hata") or (rapor or {}).get("ozet")
    return [*uyarilar, neden] if rc != 0 and neden else uyarilar


# ---------------------------------------------------------------- GPU butcesi ve teslim secenekleri

def gpu_butcesi_dk(film):
    """brief.md 'GPU butcesi (...)' satirindaki degeri dakikaya cevirir ('dk'/'dakika' -> x1, 'saat'/birimsiz -> x60)."""
    p = Path(film) / "00_brief" / "brief.md"
    if not p.exists():
        return None
    for satir in p.read_text(encoding="utf-8").splitlines():
        if ":" not in satir or _ortak.brief_etiket_sade(satir) != "gpu butcesi":
            continue
        deger = satir.split(":", 1)[1]
        m = _SAYI.search(deger)
        if not m:
            return None
        sayi = float(m.group().replace(",", "."))
        sonra = deger[m.end():].strip().lower()
        if re.match(r"^(dk|dakika|min)\b", sonra):
            return round(sayi)
        return round(sayi * 60)
    return None


def _boyutlar(film):
    oran = oto._aspect_coz(_shotlist(film))
    return BOYUTLAR["21:9"] if oran in GENIS_ORANLAR else BOYUTLAR["16:9"]


def onizleme_boyutu(film):
    """Master duragindaki onizleme: filmin en-boy oranindaki ilk (kurgu) cozunurlugu (spec 8.1; 21:9 -> 1920x804)."""
    return _boyutlar(film)[0]


def _teslim_dogrula(film, codec, boyut):
    if codec not in CODECLER:
        raise ValueError(f"geçersiz codec: {codec!r} (seçenekler: {', '.join(CODECLER)})")
    if boyut not in _boyutlar(film):
        raise ValueError(f"geçersiz hedef çözünürlük: {boyut!r} (seçenekler: {', '.join(_boyutlar(film))})")
    return codec, boyut


# ---------------------------------------------------------------- calistir

def _onay_komutu_mu(komut, args):
    a = [str(x) for x in args]
    return komut == "onay" or (komut == "hikaye" and a[:1] == ["onayla"] and a[2:3] == ["sinopsis"])


def _onaysiz(runner_fn):
    """Onay komutlarini kosmayan runner: uretim calisir, karar pilotun/yonetmenin ayri adimina kalir."""
    def kos(komut, args):
        return (0, "", "") if _onay_komutu_mu(komut, args) else runner_fn(komut, args)
    return kos


def _durak1_calistir(film, adim, runner_fn):
    if adim == "animatik":
        rc, out, err = runner_fn("storyboard", ["animatic", str(film)])
        return (rc, [(err or out or f"storyboard animatic cikis {rc}").strip()[-400:]]) if rc != 0 else (0, [])
    if adim == "motor_secimi":
        # Faz 1.5b: brief'teki H3 plan siniri (yonetmenin sectigi motor korunur)
        return 0, _motor_dagit.uygula(film)
    hedef = DURAK1_URETICI.get(adim)
    if hedef is None:
        return 0, [f"{_adim_adi(adim)}: ayrı üreticisi yok; doğrulayıcı/kapı denetler."]
    nesne = oto._durak1_adim_nesnesi(film, hedef) or {}
    kos = _onaysiz(runner_fn) if hedef in ONAYSIZ_ADIMLAR else runner_fn
    uyarilar = []
    hata = oto._durak1_adim_yurut(film, hedef, nesne.get("durum"), kos, [], uyarilar, otomatik_onay=False)
    if hata:
        return 1, [*uyarilar, hata]
    if adim == "plan_taslagi":
        # Faz 1.5b (inceleme I2): plan ureticileri engine yazdigi icin motor_secimi adimi hep "gecti" sayilir;
        # brief'teki H3 siniri plan taslagi bittiginde uygulanir (yonetmenin sectigi motor korunur)
        uyarilar = [*uyarilar, *_motor_dagit.uygula(film)]
    if adim == "niyet":
        # Faz 1.5c: doruk plani iki kareli zirve turune (on-onaydan once; kartlar bayatlamaz)
        uyarilar = [*uyarilar, *_zirve_rolu.uygula(film)]
    return 0, uyarilar


class LisansBekliyor(RuntimeError):
    """H3 disi kalemler cekildi; H3 cekimi yonetmenin lisans onayini bekliyor (hata degil, Faz 1.5a inceleme I1)."""

    def __init__(self, uyarilar):
        super().__init__(oto.LISANS_BEKLIYOR_UYARI)
        self.uyarilar = list(uyarilar or [])


class MuzikBekliyor(RuntimeError):
    """Muzik adimi MLX-Serve erisilemedigi icin bekleme kapisinda duruyor (hata degil, DZ-10)."""

    def __init__(self, neden, uyarilar=None):
        super().__init__(neden)
        self.neden = neden
        self.uyarilar = list(uyarilar or [])


def _durak2_engeli(film, katman):
    """Cekim kendiliginden baslamadan: brief'teki GPU butcesi. H3 lisansi burada degil, oto'da yalniz H3 cekim
    kaleminin hemen onunde denetlenir (asla otomatik gecmez); kod ve Blender planlari lisansi beklemez."""
    butce = gpu_butcesi_dk(film)
    if butce is None:
        return "Brief'te GPU bütçesi (saat) okunamadı; çekim bütçesiz kendiliğinden başlamaz."
    _, tahmin = oto._durak2_plan(film, katman, oto._adim_varsayilan(katman, None))
    if tahmin > butce:
        return (f"Brief'teki {butce / 60:g} saatlik GPU bütçesi yetmiyor (tahmin ~{tahmin:g} dk); "
                "bütçeyi artırın ya da plan sayısını düşürün.")
    return None


def _durak2_calistir(film, katman, runner_fn):
    engel = _durak2_engeli(film, katman)
    if engel:
        return 2, [engel]
    rc, rapor = oto.baslat(film, durak=2, calistir=runner_fn, katman=katman, yalniz_h3_disi=True)
    if rc == 0 and (rapor or {}).get("durum") == oto.LISANS_BEKLIYOR:
        raise LisansBekliyor([u for u in _rapor_uyarilari(rc, rapor) if u != oto.LISANS_BEKLIYOR_UYARI])
    if rc == 0 and (rapor or {}).get("durum") == oto.MUZIK_BEKLIYOR:
        neden = (rapor or {}).get("bekleme_nedeni") or f"{oto.MUZIK_BEKLIYOR_ONEK} MLX-Serve erişilemiyor."
        raise MuzikBekliyor(neden, [u for u in _rapor_uyarilari(rc, rapor) if u != neden])
    return rc, _rapor_uyarilari(rc, rapor)


def _muzik_calistir(film, runner_fn):
    """Muzik adimini H3 cekiminden bagimsiz yurutur; MLX-Serve erisilemiyorsa MuzikBekliyor firlatir."""
    rc, rapor = oto.muzik_adimi_yurut(film, calistir=runner_fn)
    if rc == 0 and (rapor or {}).get("durum") == oto.MUZIK_BEKLIYOR:
        neden = (rapor or {}).get("bekleme_nedeni") or f"{oto.MUZIK_BEKLIYOR_ONEK} MLX-Serve erişilemiyor."
        raise MuzikBekliyor(neden, [u for u in _rapor_uyarilari(rc, rapor) if u != neden])
    return rc, _rapor_uyarilari(rc, rapor)


def calistir(film, adim, runner_fn):
    """Omurga adimini ureten birimi kosar: (cikis kodu, uyari metinleri). Muzik bagimsiz adim olarak yurur."""
    birim = SEGMENT[adim]
    film = Path(film)
    if birim == "durak1":
        return _durak1_calistir(film, adim, runner_fn)
    if adim == "muzik":
        return _muzik_calistir(film, runner_fn)
    if birim == "durak2":
        return _durak2_calistir(film, CEKIM_KATMANI, runner_fn)
    rc, rapor = oto.baslat(film, durak=3, calistir=runner_fn, boyut=onizleme_boyutu(film))
    return rc, _rapor_uyarilari(rc, rapor)


# ---------------------------------------------------------------- oto_karar (pilotun on-onayi)

def _oto_karar_a(film, runner_fn):
    """Karar A onaylar.json'a yalniz yonetmen sozuyle yazilir: otomatik kipte oto.py gibi uyariyla gecer."""
    if oto._adim_durumu_kipi(film) == "engelle":
        sorun = _omurga_kapi.karar_a_sorunu(film)
        if sorun:
            raise RuntimeError(" ".join(sorun.get("mesajlar") or ["Karar A bekliyor."]))
    uyarilar = []
    bekle = oto._karar_a_kapisi(film, [], uyarilar)
    if bekle is not None:
        raise RuntimeError((bekle[1] or {}).get("ozet") or "Karar A bekliyor.")
    return "; ".join(uyarilar) or "Pilot: Karar A otomatik geçti."


def _oto_niyet(film, runner_fn):
    calistirilan, uyarilar = [], []
    oto._niyet_yurut(film, runner_fn, calistirilan, uyarilar)
    onaylar = [c for c in calistirilan if c["komut"][:1] == ["onay"]]
    hatali = [c for c in onaylar if c.get("cikis") != 0]
    if hatali:
        raise RuntimeError(f"niyet ön-onayı yazılamadı: {' '.join(map(str, hatali[0]['komut']))}")
    return "; ".join([f"Pilot: {len(onaylar)} niyet kartı otomatik ön-onaylandı.", *uyarilar])


class KareKarariGerekli(RuntimeError):
    """Otomatik denetim kareye 'kontrol gerekli' dedi: hata degil, yonetmenin keyframe karari beklenir."""

    def __init__(self, neden):
        super().__init__(f"Göz denetimi engeli: {neden}")
        self.neden = neden


def _oto_goz(film, runner_fn):
    """Goz denetimi (bakis/anatomi/fizik) denetlenmeden asla 'ok' damgalanmaz; otomatik on-kayit yonetmen onayi sayilmaz."""
    blok, uyari = _kapi.keyframe_sorunu_kipe_gore(film)
    if blok:
        raise KareKarariGerekli(blok)
    if uyari:
        return f"Pilot: göz denetimi yönetmen onayı bekliyor ({uyari})."
    if not _kapi.keyframe_durumlari(film):
        return "Göz denetimi bekliyor (henüz kayıtlı kare yok)."
    return "Göz denetimi kayıtları tamam."


def _oto_k1(film, runner_fn):
    if oto._kilit1_kaldirildi(film):
        raise RuntimeError(oto._kilit1_uyarisi(film))
    mevcut = _onaylar(film).get("storyboard")
    if isinstance(mevcut, dict) and _kapi.onay_kaynagi(mevcut) == "yonetmen":
        return "Storyboard yönetmen onaylı; pilot ön-onay yazmadı."
    _kos(runner_fn, "onay", ["ver", str(film), "--kapi", "storyboard", "--not", PILOT_NOTU, "--kaynak", "otomatik"])
    return "Pilot: storyboard (K1) otomatik ön-onaylandı."


def _oto_k2(film, runner_fn):
    """picture_lock otomatik kaynagi reddeder: otomatik kipte oto.py gibi uyariyla gecer, kayit yazilmaz."""
    if _adim_durumu.karar_kipi(film) != "otomatik":
        raise RuntimeError("K2 (kurgu kilidi) yönetmen kipinde yalnız yönetmenin sözüyle verilir.")
    uyarilar = _omurga_kapi.otomatik_uyarilari(film, 3)
    return "; ".join(uyarilar) or "Pilot: K2 otomatik geçti (picture lock yalnız yönetmen sözüyle yazılır)."


def _oto_k3(film, runner_fn):
    teslim_secimi = _pilot_kayit.oku(film).get("teslim")
    if not isinstance(teslim_secimi, dict) or not teslim_secimi.get("codec"):
        raise ValueError("Teslim biçimi seçilmedi; K3 otomatik geçmez.")
    return f"Pilot: teslim onayı ({teslim_secimi.get('codec')}, {teslim_secimi.get('boyut')})."


_OTO_KARAR = {"karar_a": _oto_karar_a, "niyet": _oto_niyet, "goz_denetimi": _oto_goz,
              "k1": _oto_k1, "k2": _oto_k2, "k3": _oto_k3}


def oto_karar(film, adim, runner_fn):
    """Pilotun karari: (ad, soz). Tanimsiz adim KeyError; yonetmen kipinde oto_karar reddedilir."""
    yurut = _OTO_KARAR[adim]
    film = Path(film)
    if _adim_durumu.karar_kipi(film) != "otomatik":
        raise RuntimeError(f"{_adim_adi(adim)} yönetmen kipinde otomatik geçilemez.")
    return _adim_adi(adim), yurut(film, runner_fn)


# ---------------------------------------------------------------- karar_uygula (yonetmen karari)

def _sinopsis_uygula(film, veri, runner_fn):
    not_ = _not_zorunlu(veri.get("not"), "Sinopsis onayı")
    metin = str(veri.get("metin") or "").strip()
    if metin and metin != _sinopsis_metni(film):
        _kos(runner_fn, "hikaye", ["kaydet", str(film), "sinopsis", "--metin", metin])
    _kos(runner_fn, "hikaye", ["onayla", str(film), "sinopsis", "--not", not_])
    return _adim_adi("sinopsis"), not_


def _master_teslim_uygula(film, veri, runner_fn):
    codec, boyut = _teslim_dogrula(film, veri.get("codec"), veri.get("boyut"))
    return "Master teslim", f"{codec}, {boyut}"


def _look_uygula(film, veri, runner_fn):
    not_ = _not_zorunlu(veri.get("kilit_notu"), "Look kilidi")
    _kos(runner_fn, "dna", ["kilitle", str(film), "--not", not_])
    return _adim_adi("look_oneri"), not_


def _film_ici_kare(film, ham):
    """aday yolu 03_previz/keyframes altinda var olan bir dosya olmali; film kokune gore posix yol doner."""
    kok = film.resolve()
    yol = (kok / str(ham or "")).resolve()
    klasor = kok / "03_previz" / "keyframes"
    if not ham or not yol.is_relative_to(klasor) or not yol.is_file():
        raise ValueError(f"geçersiz keyframe adayı: {ham!r}")
    return yol.relative_to(kok).as_posix()


def _kare_sec(shot, rel):
    temiz = {k: v for k, v in shot.items() if k not in _kapi.KARE_DENETIM_IZLERI}
    return {**temiz, "keyframe": rel, "keyframe_kaynak": "yonetmen"}


def _keyframe_uygula(film, veri, runner_fn):
    rel = _film_ici_kare(film, veri.get("aday"))
    dosya_shot = Path(rel).name.split("__")[0]
    istenen_shot = str(veri.get("shot") or "").strip()
    if istenen_shot and istenen_shot != dosya_shot:
        raise ValueError(f"keyframe adayı planla uyuşmuyor: {istenen_shot!r} != {dosya_shot!r}")
    shot_id = istenen_shot or dosya_shot
    yol = film / "03_previz" / "shotlist.json"
    sl = _ortak.json_oku(yol, {"shots": []})
    shots = sl.get("shots") or []
    hedef = next((s for s in shots if s.get("id") == shot_id), None)
    if hedef is None:
        raise ValueError(f"shotlist'te plan yok: {shot_id}")
    kabul = _pilot_kare.kabul_dogrula(veri, hedef, rel)   # kabul yalniz yonetmen kararindan (karar_ver) gelir
    nedenler = _kare_nedenleri(hedef)
    _ortak.json_yaz(yol, {**sl, "shots": [_kare_sec(s, rel) if s.get("id") == shot_id else s for s in shots]})
    if kabul:
        return _adim_adi("keyframes"), _pilot_kare.kabul_sozu(shot_id, Path(rel).name, nedenler)
    return _adim_adi("keyframes"), f"{shot_id}: {Path(rel).name}"


def _csv_oku(p):
    with p.open(newline="", encoding="utf-8") as fh:
        okuyucu = csv.DictReader(fh)
        return list(okuyucu.fieldnames or []), list(okuyucu)


def _csv_yaz(p, sutunlar, satirlar):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp_yol = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", newline="", dir=p.parent, delete=False, encoding="utf-8") as fh:
            tmp_yol = fh.name
            w = csv.DictWriter(fh, fieldnames=sutunlar)
            w.writeheader()
            for r in satirlar:
                w.writerow({k: r.get(k, "") for k in sutunlar})
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_yol, p)
    except BaseException:
        if tmp_yol and os.path.exists(tmp_yol):
            try:
                os.unlink(tmp_yol)
            except OSError:
                pass
        raise


def _take_karari(r, hedef, durum, not_):
    if r is hedef:
        return {**r, "karar": durum, **({"not": not_} if not_ else {})}
    ayni_plan = r.get("shot") == hedef.get("shot") and r.get("katman") == hedef.get("katman")
    if durum == "SECILDI" and ayni_plan and str(r.get("karar") or "").upper() == "SECILDI":
        return {**r, "karar": "YEDEK"}      # plan+katman basina tek SECILDI (Studio dailies oyu ile ayni)
    return r


def _dailies_uygula(film, veri, runner_fn):
    take = str(veri.get("take") or "").strip()
    durum = str(veri.get("durum") or "").strip().upper()
    if durum not in TAKE_KARARLARI:
        raise ValueError(f"geçersiz take kararı: {durum!r} (seçenekler: {', '.join(TAKE_KARARLARI)})")
    p = film / "04_cekim" / "take-log.csv"
    if not p.exists():
        raise ValueError("take-log.csv yok")
    with _ortak.dosya_kilidi(p):
        sutunlar, satirlar = _csv_oku(p)
        hedef = next((r for r in satirlar if r.get("take") == take), None)
        if hedef is None:
            raise ValueError(f"take bulunamadı: {take!r}")
        not_ = str(veri.get("not") or "").strip() if "not" in sutunlar else ""
        _csv_yaz(p, sutunlar, [_take_karari(r, hedef, durum, not_) for r in satirlar])
    return _adim_adi("dailies"), f"{take}: {durum}"


def _cekim_uygula(film, veri, runner_fn):
    """orta: mevcut cekim kabul; kilit: yonetmenin acik secimiyle kilit katmani cekilir (lisans ve butce kapisi gecerli)."""
    katman = str(veri.get("katman") or "").strip()
    if katman not in SECIM_KATMANLARI:
        raise ValueError(f"geçersiz katman: {katman!r} (seçenekler: {', '.join(SECIM_KATMANLARI)})")
    if katman == CEKIM_KATMANI:
        return _adim_adi("cekim"), f"Katman: {katman} (mevcut çekim kabul edildi)"
    rc, uyarilar = _durak2_calistir(film, katman, runner_fn)
    if rc != 0:
        raise RuntimeError("; ".join(uyarilar) or f"cekim cikis {rc}")
    return _adim_adi("cekim"), f"Katman: {katman}"


def _onay_uygula(adim, kapi):
    def uygula(film, veri, runner_fn):
        not_ = _not_zorunlu(veri.get("not"), _adim_adi(adim))
        _kos(runner_fn, "onay", ["ver", str(film), "--kapi", kapi, "--not", not_, "--kaynak", "yonetmen"])
        return _adim_adi(adim), not_
    return uygula


def _niyet_uygula(film, veri, runner_fn):
    not_ = _not_zorunlu(veri.get("not"), "Niyet kartları onayı")
    planlar = [s["id"] for s in _shotlist(film).get("shots") or []
               if s.get("id") and s.get("niyet") and not oto._sablon_plan(s) and str(s.get("engine") or "h3").lower() == "h3"]
    if not planlar:
        raise ValueError("niyet kartı olan AI planı yok")
    for sid in planlar:
        _kos(runner_fn, "onay", ["ver", str(film), "--kapi", "niyet", "--shot", sid, "--not", not_, "--kaynak", "yonetmen"])
    return _adim_adi("niyet"), not_


def _k3_uygula(film, veri, runner_fn):
    """K3'un onaylar.json kaynagi yok (spec 6): yonetmen sozu pilot gecmisine yazilir."""
    return _adim_adi("k3"), _not_zorunlu(veri.get("not"), "Teslim onayı")


_KARAR_UYGULA = {
    "sinopsis": _sinopsis_uygula, "master_teslim": _master_teslim_uygula, "look_oneri": _look_uygula,
    "keyframes": _keyframe_uygula, "cekim": _cekim_uygula, "dailies": _dailies_uygula,
    "karar_a": _onay_uygula("karar_a", "karar_a"), "k1": _onay_uygula("k1", "storyboard"),
    "k2": _onay_uygula("k2", "picture_lock"), "niyet": _niyet_uygula, "k3": _k3_uygula,
}


def karar_uygula(film, karar, veri, runner_fn):
    """Yonetmen kararini kaydeder: (ad, soz). Tanimsiz karar KeyError; eksik not / liste disi secim ValueError."""
    uygula = _KARAR_UYGULA[karar]
    return uygula(Path(film), dict(veri or {}), runner_fn)


# ---------------------------------------------------------------- teslim

def teslim(film, codec, boyut, runner_fn):
    """Secilen codec ve boyutla durak 3 plani (master, -14 LUFS qc, lisans); ilk hatada cikis kodu doner."""
    film = Path(film)
    codec, boyut = _teslim_dogrula(film, codec, boyut)
    plan, src, hedef = oto._durak3_plan(film, boyut, codec)
    if not src:
        raise RuntimeError("Master teslim için kaynak kurgu bulunamadı.")
    renk_sorunu = oto._durak3_renk_onkontrol(film)
    if renk_sorunu:
        raise RuntimeError(renk_sorunu)
    hedef.parent.mkdir(parents=True, exist_ok=True)
    for _, komut, args in plan:
        rc, _, _ = runner_fn(komut, args)
        if rc != 0:
            return rc
    return 0


# ---------------------------------------------------------------- karar_verisi

def _onizleme_master(film):
    """Yalniz onizleme masteri: <film>_<onizleme etiketi>_<ai|optical>_LOOK0.mp4; codec ekli ya da baska boyutlu teslim secilmez."""
    etiket = oto.BOYUT_ETIKET.get(onizleme_boyutu(film), "1080p")
    desen = re.compile(rf"^{re.escape(film.name)}_{etiket}_(ai|optical)_LOOK0\.mp4$")
    adaylar = [p for p in (film / "08_teslim" / "masters").glob("*.mp4") if p.is_file() and desen.match(p.name)]
    if not adaylar:
        return None
    return max(adaylar, key=lambda p: p.stat().st_mtime_ns).relative_to(film).as_posix()


def _olcum(film):
    try:
        return _dogrulayici.master_olcum(film)
    except Exception as e:  # noqa: BLE001 - olcum araci yoksa ekran hatayi gosterir
        return {"ad": "master_olcum", "durum": "eksik", "neden": f"ölçülemedi: {e}"}


_kare_nedenleri = _pilot_kare.kare_nedenleri


def _kare_sorunlari(shot):
    """Eski alan (aday basina metin listesi): plan nedenlerinin metinleri."""
    return [n["metin"] for n in _kare_nedenleri(shot)]


def _keyframe_adaylari(film):
    adaylar = []
    for shot in _shotlist(film).get("shots") or []:
        sid = str(shot.get("id") or "")
        if not sid:
            continue
        for p in sorted((film / "03_previz" / "keyframes").glob(f"{sid}__*.png")):
            rel = p.relative_to(film).as_posix()
            secili = rel == shot.get("keyframe")
            adaylar.append({"shot": sid, "yol": rel, "secili": secili, "sorunlar": _kare_sorunlari(shot) if secili else []})
    return adaylar


def _takeler(film):
    return [{"take": r.get("take"), "yol": f"04_cekim/takes/{r.get('take')}.mp4", "shot": r.get("shot"),
             "kapi": r.get("kapi"), "katman": r.get("katman"), "karar": r.get("karar")}
            for r in oto._take_log_satirlari(film) if r.get("take")]


def _keyframe_veri(film):
    """Goz karar karti: adaylar (eski), neden (eski, CLI ipucusuz), ozet, plan bazinda nedenler ve goz kaynaklari."""
    planlar = _pilot_kare.planlar(_shotlist(film).get("shots"))
    return {"adaylar": _keyframe_adaylari(film), "neden": _pilot_kare.ipucusuz(_kapi.keyframe_sorunu_kademeli(film)[0]),
            "ozet": _pilot_kare.ozet(planlar), "planlar": planlar,
            "goz_durumlari": _kapi.keyframe_durumlari(film),
            "goz_kaynaklari": _kapi.keyframe_kaynaklari(film)}


def _onay_ozeti(film, adim):
    a = next((x for x in _adim_durumu.hesapla(film).get("adimlar") or [] if x["id"] == adim), None)
    return {"ozet": f"{a['ad']}: {a.get('neden') or a.get('durum')}" if a else _adim_adi(adim)}


_VERI = {
    "sinopsis": lambda f: {"metin": _sinopsis_metni(f)},
    "master_teslim": lambda f: {"master": _onizleme_master(f), "olcum": _olcum(f), "codecler": list(CODECLER),
                                "boyutlar": list(_boyutlar(f))},
    "look_oneri": lambda f: {"look_dna": _look_dna.yukle(f)},
    "keyframes": lambda f: _keyframe_veri(f),
    "dailies": lambda f: {"takeler": _takeler(f)},
    "cekim": lambda f: {"katmanlar": list(SECIM_KATMANLARI), "gpu_butcesi_dk": gpu_butcesi_dk(f),
                        "gpu_tahmin_dk": {k: oto._durak2_plan(f, k, oto._adim_varsayilan(k, None))[1]
                                          for k in SECIM_KATMANLARI}},
    **{a: (lambda f, a=a: _onay_ozeti(f, a)) for a in ("karar_a", "niyet", "k1", "k2", "k3")},
}


def karar_verisi(film, karar):
    """On yuzun karar ekrani icin veri. Tanimsiz karar KeyError."""
    return _VERI[karar](Path(film))

#!/usr/bin/env python3
"""sinema-studyo tarif defteri (2.6.0): plan turune gore soru, Ingilizce istem kaliplari ve kesilemez pencere.

Icerik references/tarifler.json'dadir. Kart (`_niyet`) bu modulde plan alanlarina cevrilir.
`plana_uygula` girdiyi degistirmez; dolu ve `niyet_urettigi` listesinde olmayan alan yonetmenindir.
"""
import copy
import functools
import re
from pathlib import Path

import _kamera
import _ortak

TARIF_YOLU = Path(__file__).resolve().parent.parent / "references" / "tarifler.json"

# (plan alani, tarif kalibi anahtari)
_PLAN_ALANLARI = (
    ("action", "eylem_kalip"),
    ("start_state", "baslangic_kalip"),
    ("end_prompt", "bitis_kalip"),
)

# Kamera hareketi es anlam gruplari (kucuk harfli kokler); `_gramer` bir planin `move` metninde bunlari sayar.
# Kaynak: references/kamera-hareketleri.json (`kok_gruplari`); ilk dokuz grup 2.6'daki sirayla durur.
KAMERA_HAREKETLERI = _kamera.kok_gruplari()
# Adinda iki kok gecen ama tek hareket olan terimler (dolly zoom): tek grup sayilir.
BILESIK_HAREKETLER = _kamera.bilesik()


class _Bos(dict):
    """format_map icin: eksik en anahtari bos dize olur."""

    def __missing__(self, anahtar):
        return ""


@functools.lru_cache(maxsize=1)
def _defter():
    return _ortak.json_oku(TARIF_YOLU)


def tarif(plan_turu):
    """Plan turunun tarifi (kopya). Bilinmeyen tur fatal hata."""
    defter = _defter()
    if plan_turu not in defter:
        _ortak.hata(f"tarif yok: {plan_turu!r}")
    return copy.deepcopy(defter[plan_turu])


def tur_var_mi(plan_turu):
    """Plan turu tarif defterinde var mi (bilinmeyen turde `tarif` cikar; once bunu sor)."""
    return plan_turu in _defter()


def eksik_soru(kart):
    """Tarifin zorunlu alani bossa tarifin sabit sorusu, yoksa ''. Bilinmeyen tur de bir sorudur (cikis yok)."""
    if not tur_var_mi(kart.get("plan_turu")):
        return (f"plan turu taninmiyor: {kart.get('plan_turu')!r}. Bu plan hangisi: "
                f"{', '.join(_defter())}? ('niyet duzelt' ile yaz)")
    t = tarif(kart.get("plan_turu"))
    if any(not str(kart.get(alan, "")).strip() for alan in t["zorunlu"]):
        return t["soru"]
    return ""


def _secmeli(kalip, en):
    """`[ ... {x} ...]` parcasi, icindeki her anahtar doluysa kalir (koseli parantezsiz), yoksa duser."""
    def tut(m):
        dolu = all(str(en.get(k, "")).strip() for k in re.findall(r"{(\w+)}", m.group(1)))
        return m.group(1) if dolu else ""
    return re.sub(r"\[([^\[\]]*)\]", tut, kalip)


def _doldur(kalip, en):
    kalip = _secmeli(kalip, en)
    metin = kalip.format_map(_Bos({k: v for k, v in en.items() if isinstance(v, str)}))
    metin = re.sub(r"\s+", " ", metin).strip()
    return re.sub(r"\s+([,.;])", r"\1", metin)


# plan_turu -> varsayilan kamera hizalamasi (taslak/celisen kamera degerlerini duzeltmek icin)
_TUR_KAMERA = {
    "duragan": ("Medium shot", "eye level", "locked-off static frame"),
    "takip": ("Medium shot", "eye level", "tracking shot, truck alongside the subject"),
    "yaklasma": ("Medium close-up", "eye level", "slow dolly in"),
    "acilis": ("Wide shot", "low angle", "slow tilt up reveal"),
    "darbe": ("Close-up", "low angle", "locked-off close-up on the point of impact"),
    "zirve": ("Medium close-up", "low angle", "slow dolly in toward the peak"),
    "kalabalik": ("Wide shot", "high angle", "slow orbit around the crowd"),
}
_KAMERA_CELISKI = {
    "duragan": re.compile(r"\b(dolly|push|pull|track|truck|handheld|sway|drift|orbit|pan|crane|zoom)\b", re.I),
    "yaklasma": re.compile(r"\b(dolly out|pull back|pull out|static|locked[- ]?off)\b", re.I),
    "takip": re.compile(r"\b(static|locked[- ]?off|dolly out|pull back)\b", re.I),
    "darbe": re.compile(r"\b(dolly out|pull back|drift)\b", re.I),
}


def _kamera_celisir_mi(plan_turu, move):
    desen = _KAMERA_CELISKI.get(plan_turu)
    return bool(desen and desen.search(str(move or "")))


def _cumle_norm(metin):
    return re.sub(r"\s+", " ", str(metin or "").strip().casefold()).strip(" .,;:")


def _cumle_tekrar_at(metin, tekil_parcalar=()):
    """Tekrar eden cumleleri atar; uzun karakter/nesne tarifi (tekil_parcalar) metinde en cok bir kez gecsin."""
    ham = [c.strip() for c in re.split(r"(?<=[.!?])\s+", str(metin or "").strip()) if c.strip()]
    if not ham:
        return ""
    gorulen_cumle = []
    gorulen_parca = set()
    kalan = []
    parcalar = [p.strip() for p in tekil_parcalar if isinstance(p, str) and len(p.strip()) >= 12]
    dolgu = {"grounded", "within", "inside", "in", "on", "at", "the", "a", "an", "and", "with", "of", "to", "by", "from", "near"}
    for cumle in ham:
        norm = _cumle_norm(cumle)
        if not norm or any(norm == g or norm in g for g in gorulen_cumle):
            continue
        cumle_cf = cumle.casefold()
        tekrarli = [p for p in parcalar if p.casefold() in gorulen_parca and p.casefold() in cumle_cf]
        if tekrarli:
            artik = cumle_cf
            for p in tekrarli:
                artik = artik.replace(p.casefold(), " ")
            kalan_sozcuk = [w for w in re.findall(r"[a-z]+", artik) if w not in dolgu]
            if len(kalan_sozcuk) <= 2:
                continue
        gorulen_cumle.append(norm)
        for p in parcalar:
            if p.casefold() in cumle_cf:
                gorulen_parca.add(p.casefold())
        kalan.append(cumle)
    return " ".join(kalan)


def _gorsel_zenginlestir(start_state, en):
    """`en` icindeki somut gorsel alanlari (staging, gaze_direction, lighting, relative_scale) tekrar etmeden `start_state`'e ekler."""
    parcalar = [start_state] if start_state else []
    mevcut = start_state.lower()
    tekil = [str(en.get(k) or "").strip() for k in ("ozne", "hedef") if str(en.get(k) or "").strip()]
    for anahtar in ("staging", "gaze_direction", "relative_scale", "lighting"):
        deger = str(en.get(anahtar) or "").strip().rstrip(".")
        if not deger:
            continue
        if deger.lower() in mevcut:
            continue
        if anahtar == "staging" and mevcut:
            artik = deger.lower()
            for p in tekil:
                if p.lower() in mevcut:
                    artik = artik.replace(p.lower(), " ")
            # Mekan tarifi zaten start_state'teyse yalniz baglac kalan staging'i at
            artik = re.sub(r"\b(grounded|within|inside|in|on|at|the|a|an|and|with|of|to|by|from|near)\b", " ", artik)
            if not any(w not in mevcut for w in re.findall(r"[a-z]{3,}", artik)):
                continue
        parcalar.append(deger)
        mevcut += " " + deger.lower()
    birlesik = ". ".join(p.rstrip(".") for p in parcalar if p) if parcalar else ""
    return _cumle_tekrar_at(birlesik, tekil_parcalar=tekil) if birlesik else ""


def _uretilenler(t, kart):
    """Kartin `en` karsiliklarindan uretilen plan alanlari; bos cikan alan atlanir."""
    en = dict(kart.get("en") or {})
    ozne = str(en.get("ozne") or "").strip()
    eylem = str(en.get("eylem") or "").strip()
    hedef = str(en.get("hedef") or "").strip()
    if ozne and eylem and eylem.casefold().startswith(ozne.casefold() + " "):
        en["eylem"] = eylem[len(ozne):].strip()
    if ozne and hedef and hedef.casefold() == ozne.casefold():
        en["hedef"] = ""
    uretilen = {}
    tekil = [p for p in (ozne, en.get("hedef") or "") if p]
    for alan, anahtar in _PLAN_ALANLARI:
        if alan == "end_prompt" and not t["iki_kare"]:
            continue
        if not any(en.get(k) for k in re.findall(r"{(\w+)}", t[anahtar]) if k != "hedef"):
            continue
        metin = _doldur(t[anahtar], en)
        if metin:
            uretilen[alan] = _cumle_tekrar_at(metin, tekil_parcalar=tekil) if alan in ("action", "start_state") else metin
    if uretilen.get("start_state") or any(str(en.get(k) or "").strip() for k in ("staging", "gaze_direction", "relative_scale", "lighting")):
        zengin = _gorsel_zenginlestir(uretilen.get("start_state", ""), en)
        if zengin:
            uretilen["start_state"] = zengin
    if str(en.get("ses", "")).strip():
        uretilen["audio"] = en["ses"].strip()
    for plan_alani, en_alani in (("size", "camera_size"), ("angle", "camera_angle"), ("move", "camera_move")):
        if str(en.get(en_alani, "")).strip():
            uretilen[plan_alani] = str(en[en_alani]).strip()
    return uretilen


KAMERA_ALANLARI = ("size", "angle", "move")


def yonetmen_kamera_alanlari(shot):
    """Yonetmenin elle sectigi kamera alanlari (alan duzeyi `kamera_yonetmen`). Eski plan duzeyi
    `kamera_kaynak == "yonetmen"` kaydi uc alani da kilitli sayar (geriye uyumluluk)."""
    if shot.get("kamera_kaynak") == "yonetmen":
        return frozenset(KAMERA_ALANLARI)
    secili = shot.get("kamera_yonetmen") or []
    return frozenset(a for a in secili if a in KAMERA_ALANLARI) if isinstance(secili, list) else frozenset()


def plana_uygula(shot, kart):
    """Karti plana uygular; YENI plan doner. Doldurulan alanlar `niyet_urettigi` listesindedir.
    Kartin onceden urettigi ama yeni tarifin uretmedigi alan silinir (tur/hedef duzeltmesi); yonetmenin alani kalir.
    Taslak/celisen kamera alanlari plan_turu ile hizalanir."""
    yeni = copy.deepcopy(shot)
    onceki = list(yeni.get("niyet_urettigi", []))
    plan_turu = kart["plan_turu"]
    uretilen = _uretilenler(tarif(plan_turu), kart)
    kilitli = yonetmen_kamera_alanlari(yeni)
    if kilitli:
        # yonetmenin sectigi kamera alanlari kartla ezilmez ve kartin urettigi sayilmaz; digerleri hizalanir
        uretilen = {k: v for k, v in uretilen.items() if k not in kilitli}
        onceki = [a for a in onceki if a not in kilitli]
    tam_kilit = kilitli == frozenset(KAMERA_ALANLARI)
    taslak_kamera = not tam_kilit and bool(yeni.get("taslak") or yeni.get("kamera_kaynak") == "taslak")
    vars_size, vars_angle, vars_move = _TUR_KAMERA.get(plan_turu, ("", "", ""))
    if not tam_kilit and (taslak_kamera or _kamera_celisir_mi(plan_turu, yeni.get("move"))):
        bos = {a: not str(yeni.get(a, "")).strip() for a in KAMERA_ALANLARI}
        if "size" not in kilitli and "size" not in uretilen and vars_size and (taslak_kamera or bos["size"]):
            uretilen["size"] = vars_size
        if "angle" not in kilitli and "angle" not in uretilen and vars_angle and (taslak_kamera or bos["angle"]):
            uretilen["angle"] = vars_angle
        if ("move" not in kilitli and "move" not in uretilen and vars_move
                and (taslak_kamera or _kamera_celisir_mi(plan_turu, yeni.get("move")))):
            uretilen["move"] = vars_move
    for alan in [a for a in onceki if a not in uretilen]:
        yeni.pop(alan, None)
        onceki.remove(alan)
    for alan, metin in uretilen.items():
        kamera_ezilebilir = alan in ("size", "angle", "move") and (
            taslak_kamera or (alan == "move" and _kamera_celisir_mi(plan_turu, yeni.get("move")))
        )
        if str(yeni.get(alan, "")).strip() and alan not in onceki and not kamera_ezilebilir:
            continue
        yeni[alan] = metin
        if alan not in onceki:
            onceki.append(alan)
    yeni["niyet_urettigi"] = onceki
    return yeni


def kesilemez_penceresi(kart):
    """Kesilemez kartin an cevresindeki (bas, bit) saniye penceresi; an ya da pencere yoksa None."""
    if not tur_var_mi(kart.get("plan_turu")):
        return None
    sn = (kart.get("an") or {}).get("sn")
    pencere = tarif(kart["plan_turu"])["pencere_sn"]
    if not kart.get("kesilemez") or isinstance(sn, bool) or not isinstance(sn, (int, float)) or not pencere:
        return None
    return (round(max(0.0, sn - pencere), 3), round(sn + pencere, 3))


YER_TUTUCU_START = frozenset({
    "establish the place and the scale",
    "establish the scene",
    "establishing shot",
    "the scene",
    "none",
    "n/a",
})

_TUR_BELIRLE = (
    ("darbe", re.compile(r"\b(sald[iı]r|vuru[sş]|vurur|[cç]arp|patla|at[iı]l|s[iı][cç]ra|yakala|impact|strike|crash|slam|pounce|attack)\w*", re.I)),
    ("zirve", re.compile(r"\b(zirve|doruk|patlama|climax|finale|showdown)\w*", re.I)),
    ("takip", re.compile(r"\b(kovala|ko[sş]|ka[cç]|takip|pe[sş]inden|chase|pursuit|flee|run|track|race|speeding)\w*", re.I)),
    ("acilis", re.compile(r"\b(belir|ortaya\s+[cç][iı]k|sisten|karanl[iı]ktan|reveal|emerge|tilt\s+up)\w*", re.I)),
    ("yaklasma", re.compile(r"\b(yak[iı]n|y[uü]z[uü]|g[oö]z[uü]|bak[iı][sş]|f[iı]s[iı]lt|d[oö]n[uü][sş][uü]m|d[oö]n[uü][sş][uü]r|d[oö]n[uü][sş]t[uü]|close|face|eye|whisper|transform|dolly\s+in|push)\w*", re.I)),
    ("kalabalik", re.compile(r"\b(kalabal[iı]k|s[uü]r[uü]|tayfa|crowd|swarm|fleet)\w*", re.I)),
)
_TUR_EYLEM_EN = {
    "duragan": "waits, breathing slowly, with a slight turn of the head as the air stirs around",
    "takip": "moves rapidly through the environment",
    "yaklasma": "remains clearly framed as physical motion unfolds",
    "acilis": "emerges clearly into view",
    "darbe": "collides with sudden physical force",
    "zirve": "reaches the decisive dramatic climax",
    "kalabalik": "moves together with offset energy",
}

_FIZIKSEL_EYLEM = (
    # Isik KAYNAGI (fener, lamba, projektor) gerekir: "Simsegin isiginda gemiyi aydinlatir" fener degildir (K21/K14)
    (re.compile(r"(?=.*(?:fener|lighthouse|beacon|lantern|searchlight|projekt[oö]r|beam|lamba|huzme))"
                r"(?=.*(?:d[oö]n[eü]|rotat|sweep|revolv|tarar))", re.I),
     "slowly rotates its bright golden light beam, sweeping dramatically across the dark foggy waves"),
    (re.compile(r"\b(fener|lighthouse)\b.*\b(d[oö]n[uü][sş]|d[oö]nerek|s[uü]p[uü]r|ayd[iı]nlat)\w*", re.I),
     "slowly rotates its bright golden light beam, sweeping dramatically across the dark foggy waves"),
    (re.compile(r"\b([sş]im[sş]ek|y[iı]ld[iı]r[iı]m|lightning)\w*", re.I),
     "flashes starkly as sudden lightning illuminates the silhouette against the dark stormy sky"),
    (re.compile(r"(?=.*(?:dalga|waves?|swell))(?=.*(?:t[iı]rman|g[oö]m[uü]l|k[oö]p[uü]k|patla|[cç]arp|surge|crash))", re.I),
     "surges through towering dark storm waves, sending white sea spray crashing across the hull"),
    (re.compile(r"(?=.*(?:araba|otomobil|polis|car|vehicle))(?=.*(?:kovala|ka[cç]|h[iı]zla|chase|pursuit|race))", re.I),
     "races at high speed down the rain-slicked urban avenue with flashing lights"),
    (re.compile(r"\b(d[oö]nerek|d[oö]n[uü][sş][uü]|d[oö]ner|rotat\w*|revolv\w*|sweep\w*)\b", re.I),
     "rotates steadily with continuous sweeping physical motion across the scene"),
)


def _fiziksel_eylem_coz(metin, tur):
    """Turkce/Ingilizce sahne notundan somut fiziksel H3 eylemini korur; bulamazsa _TUR_EYLEM_EN'e duser."""
    s = str(metin or "").strip()
    for desen, en in _FIZIKSEL_EYLEM:
        if desen.search(s):
            return en
    return _TUR_EYLEM_EN.get(tur, _TUR_EYLEM_EN["duragan"])


def yer_tutucu_mu(metin):
    """start_state/baslangic bos ya da jenerik sablon yer tutucusuysa True."""
    s = str(metin or "").strip().lower().rstrip(".")
    return not s or s in YER_TUTUCU_START


def _kimlik_tarifleri(cont, grup, idler):
    kayitlar = (cont or {}).get(grup) or {}
    out = []
    for oid in idler or []:
        t = _ortak.sureklilik_tarifi(kayitlar.get(oid)) if oid in kayitlar else ""
        t = t.strip().rstrip(".")
        out.append(t if t else str(oid).replace("_", " "))
    return [x for x in out if x]


def _plan_turu_tahmin(metin, move=""):
    """Once sahne metnine bakar; taslak 'slow push-in' yuzunden her plani yaklasma yapmaz."""
    for tur, desen in _TUR_BELIRLE:
        if desen.search(str(metin or "")):
            return tur
    m = str(move or "").strip().lower()
    if m and m not in ("slow push-in", "slow push in"):
        for tur, desen in _TUR_BELIRLE:
            if desen.search(m):
                return tur
    return "duragan"


def _kelime_sinirinda_kes(metin, sinir=160):
    """Metni en fazla `sinir` karakterde kelime sinirindan keser; sozcuk ortasinda bolmez."""
    s = " ".join(str(metin or "").split())
    if len(s) <= sinir:
        return s
    kes = s[:sinir]
    if not s[sinir].isspace() and s[sinir] not in ",.;:!?":
        bosluk = kes.rfind(" ")
        if bosluk > 0:
            kes = kes[:bosluk]
    return kes.rstrip(" ,;:-")


def niyet_tekrar_temizle(kart):
    """ne/asil_an/baslangic birebir ayniysa (ya da duraganda ne==baslangic) tekrarlayan alanlari bosaltip 'doldur' uyarisi ekler."""
    yeni = copy.deepcopy(kart)
    ne = str(yeni.get("ne") or "").strip()
    asil = str(yeni.get("asil_an") or "").strip()
    bas = str(yeni.get("baslangic") or "").strip()
    if not ne:
        return yeni
    temizlenen = []
    if asil and bas and ne == asil == bas:
        yeni["asil_an"] = ""
        yeni["baslangic"] = ""
        temizlenen = ["asil_an", "baslangic"]
    elif not asil and bas and ne == bas:
        yeni["baslangic"] = ""
        temizlenen = ["baslangic"]
    elif asil and not bas and ne == asil:
        yeni["asil_an"] = ""
        temizlenen = ["asil_an"]
    if temizlenen:
        uyari = f"{', '.join(temizlenen)} alanını doldur (ne alanıyla birebir aynıydı)."
        mevcut = list(yeni.get("uyarilar") or [])
        if uyari not in mevcut:
            mevcut.append(uyari)
        yeni["uyarilar"] = mevcut
        yeni["uyari"] = uyari
    return yeni


def varsayilan_niyet_karti(shot, sahne=None, cont=None, soz=""):
    """Sahne + continuity verisinden deterministik, gecerli ve somut bir niyet karti kurar (asla bos/yer tutucu birakmaz)."""
    shot = shot or {}
    sahne = sahne or {}
    cont = cont or {}
    ham_soz = (
        str(soz or "").strip()
        or str(shot.get("notes_tr") or "").strip()
        or str(sahne.get("olay") or "").strip()
        or str(sahne.get("ozet") or "").strip()
        or str(sahne.get("baslik") or "").strip()
        or str(shot.get("purpose") or "").strip()
        or str(shot.get("id") or "Sahne plani")
    )
    tur = _plan_turu_tahmin(f"{ham_soz} {sahne.get('baslik', '')}", shot.get("move", ""))
    size, angle, move = _TUR_KAMERA.get(tur, ("Medium shot", "eye level", "locked-off static frame"))
    size = str(shot.get("size") or size).strip()
    angle = str(shot.get("angle") or angle).strip()
    move = str(shot.get("move") or move).strip()
    if _kamera_celisir_mi(tur, move):
        move = _TUR_KAMERA[tur][2]

    chars = _kimlik_tarifleri(cont, "characters", shot.get("characters") or sahne.get("karakterler") or [])
    # ayni varligin iki kaydi (amat, amat_kalyonu) ozne + hedef olmaz (K20)
    props = _kimlik_tarifleri(cont, "objects", _ortak.tekil_kimlikler(shot.get("props") or sahne.get("nesneler") or []))
    loc_id = shot.get("location") or sahne.get("mekan") or ""
    loc_t = (_kimlik_tarifleri(cont, "locations", [loc_id]) or ["detailed cinematic environment"])[0]
    time_id = shot.get("time") or sahne.get("saat") or ""
    time_t = (_kimlik_tarifleri(cont, "time_of_day", [time_id]) or [""])[0]

    ozneler = []
    for t in chars + props:
        if t.casefold() not in {x.casefold() for x in ozneler}:
            ozneler.append(t)
    ozne_en = ozneler[0] if ozneler else loc_t
    hedef_en = ozneler[1] if len(ozneler) > 1 else ""
    eylem_en = _fiziksel_eylem_coz(f"{ham_soz} {sahne.get('baslik', '')}", tur)

    # 25+ kelimelik somut acilis sahnelemesi; her karakter/nesne tarifi yalniz bir kez girer (hedef tekrarlanmaz)
    ana_ozneler = [x for x in ozneler[:3] if not hedef_en or x != hedef_en]
    ozne_blok = ", ".join(ana_ozneler) if ana_ozneler else f"the open expanse of {loc_t}"
    zaman_blok = f" under {time_t} lighting and atmosphere" if time_t else " with natural directional lighting and realistic depth"
    hedef_blok = f", positioned in clear spatial tension with {hedef_en}" if hedef_en else ""
    baslangic_en = (
        f"{size} from {angle} capturing {ozne_blok} positioned clearly inside {loc_t}{hedef_blok}{zaman_blok}, "
        f"with grounded physical scale, crisp foreground-to-background separation and authentic environmental textures"
    )
    bitis_en = (
        f"{size} closing beat as {ozne_en} completes the motion inside {loc_t}{zaman_blok}"
        if tarif(tur)["iki_kare"] else ""
    )

    ses_tr = str(shot.get("audio_tr") or "").strip()
    if not ses_tr and isinstance(sahne.get("ses"), dict):
        ses_tr = ", ".join(v for v in (sahne["ses"].get("efekt"), sahne["ses"].get("ortam")) if v)
    if tur == "darbe" and not ses_tr:
        ses_tr = "sert fiziksel temas sesi"
    ses_en = "impact sound and environmental ambience" if tur == "darbe" else ""

    kisa_soz = _kelime_sinirinda_kes(ham_soz, 160)
    asil_an_tr = "" if tur == "duragan" else kisa_soz
    baslangic_tr = kisa_soz
    bitis_tr = f"Son kare: {_kelime_sinirinda_kes(ham_soz, 140)}" if tarif(tur)["iki_kare"] else ""
    kamera_fikri = f"{size}, {angle}, {move}"

    kart = {
        "soz": ham_soz,
        "ne": kisa_soz,
        "plan_turu": tur,
        "asil_an": asil_an_tr,
        "baslangic": baslangic_tr,
        "bitis": bitis_tr,
        "ses_olayi": ses_tr,
        "kesilemez": tur in ("darbe", "zirve"),
        "kamera_fikri": kamera_fikri,
        "durum": "tamam",
        "en": {
            "ozne": ozne_en,
            "hedef": hedef_en,
            "eylem": eylem_en,
            "baslangic": baslangic_en,
            "bitis": bitis_en,
            "ses": ses_en,
            "staging": "",
            "lighting": time_t or "natural directional cinematic lighting",
            "camera_size": size,
            "camera_angle": angle,
            "camera_move": move,
        },
        "kaynak": {a: "taslak" for a in ("plan_turu", "asil_an", "baslangic", "bitis", "ses_olayi", "kesilemez")},
        "duzeltmeler": [],
    }
    return kart

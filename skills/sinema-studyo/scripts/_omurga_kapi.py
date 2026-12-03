"""Omurga A3: pilotun giris/cikis kapilari ve durust ozet.

Giris: Durak 2/3 baslamadan once omurgaya bakilir; onceki adimlarda 'kaldi' varsa ya da gerekli karar
(Durak 2 icin K1, Durak 3 icin K2) verilmemisse durak baslamaz. Cikis: durak bitince kendi araliginda 'kaldi'
olan adim varsa pilot 'tamam' demez. Karar A (henuz arayuzu yok) beklenmez.
Kip: omurga kapili (yeni) filmde engeller, eski filmde yalniz uyari uretir. Hicbir dosya yazmaz.
"""
import _adim_durumu

GEREKLI_KARAR = {2: ("karar_a", "k1"), 3: ("k2",)}
# Otomatik kipte uyariya donen (karar olmayan) adimlar: goz denetimi kaydi eksik/bayat ise "onay_bekliyor" olur.
OTOMATIK_ADIMLAR = {2: ("goz_denetimi",)}
# Durak araliklari (yari acik, adim kimligine gore): durak1 [bas, k1), durak2 (k1, master), durak3 [master, son]
_ARALIK = {1: (None, "k1"), 2: ("k1", "master"), 3: ("master", None)}


def _indeks(adimlar, kimlik, varsayilan):
    if kimlik is None:
        return varsayilan
    return next((i for i, a in enumerate(adimlar) if a["id"] == kimlik), varsayilan)


def _sorun_metni(adim, adlar):
    metin = f"{adim['ad']} kaldı"
    if adim.get("neden"):
        metin += f" ({adim['neden']})"
    hedef = (adim.get("oneri") or {}).get("hedef_adim")
    if hedef and hedef != adim["id"]:
        metin += f"; dönülecek adım: {adlar.get(hedef, hedef)}"
    return metin + "."


def _sonuc(sorunlar, omurga, durak, yer):
    if not sorunlar:
        return None
    ilk = sorunlar[0]
    return {"durak": durak, "yer": yer, "adim": ilk["adim"],
            "hedef_adim": ilk.get("hedef_adim"), "mesajlar": [s["mesaj"] for s in sorunlar],
            "omurga_ozet": omurga.get("ozet")}


def _kaldi_sorunlari(adimlar, bas, son):
    adlar = {a["id"]: a["ad"] for a in adimlar}
    return [{"adim": a["id"], "hedef_adim": (a.get("oneri") or {}).get("hedef_adim") or a["id"],
             "mesaj": _sorun_metni(a, adlar)}
            for a in adimlar[bas:son] if a["durum"] == "kaldi"]


# Otomatik kipte uyariya donen karar durumlari. 'bekliyor' (girdileri hazir degil) yine durur: once adimlar biter.
OTOMATIK_GECER = frozenset({"onay_bekliyor", "bayat"})


def _otomatik_metni(karar):
    return (f"[omurga:otomatik] {karar['ad']} otomatik geçildi (otomatik kip); "
            "isterseniz kendi sözünüzle onaylayın ya da geri dönün.")


def otomatik_uyarilari(film, durak):
    """Otomatik kipte bu durak icin uyariya donen kararlar (metin listesi). Yonetmen kipinde bos."""
    if durak not in GEREKLI_KARAR or _adim_durumu.karar_kipi(film) != "otomatik":
        return []
    adimlar = _adim_durumu.hesapla(film).get("adimlar") or []
    izlenen = (*OTOMATIK_ADIMLAR.get(durak, ()), *GEREKLI_KARAR[durak])
    return [_otomatik_metni(a) for a in adimlar if a["id"] in izlenen and a["durum"] in OTOMATIK_GECER]


def karar_a_otomatik_uyarisi(film):
    """Otomatik kipte Karar A onay bekliyorsa uyari metni; yoksa None. Pilot Karar A'yi yazmaz."""
    if _adim_durumu.karar_kipi(film) != "otomatik":
        return None
    karar = next((a for a in _adim_durumu.hesapla(film).get("adimlar") or [] if a["id"] == "karar_a"), None)
    return _otomatik_metni(karar) if karar and karar["durum"] in OTOMATIK_GECER else None


def giris(film, durak):
    """Durak baslamadan: sorun varsa {durak, adim, hedef_adim, mesajlar}, yoksa None."""
    if durak not in GEREKLI_KARAR:
        return None
    omurga = _adim_durumu.hesapla(film)
    adimlar = omurga.get("adimlar") or []
    son = _indeks(adimlar, _ARALIK[durak][0], len(adimlar))
    sorunlar = _kaldi_sorunlari(adimlar, 0, son)
    otomatik = _adim_durumu.karar_kipi(film) == "otomatik"
    for karar_id in GEREKLI_KARAR[durak]:
        karar = next((a for a in adimlar if a["id"] == karar_id), None)
        if karar and otomatik and karar["durum"] in OTOMATIK_GECER:
            continue  # otomatik kip: uyari (otomatik_uyarilari), durak degil
        if karar and karar["durum"] not in _adim_durumu.TAMAM:
            ne = "bayatladı" if karar["durum"] == "bayat" else "verilmedi"
            sorunlar.append({"adim": karar_id, "hedef_adim": karar_id,
                             "mesaj": f"{karar['ad']} {ne}; Durak {durak} bu karar olmadan başlamaz."})
    return _sonuc(sorunlar, omurga, durak, "giris")


def cikis(film, durak):
    """Durak bittikten sonra: kendi araligindaki 'kaldi' adimlar. Sorun yoksa None."""
    omurga = _adim_durumu.hesapla(film)
    adimlar = omurga.get("adimlar") or []
    bas_id, son_id = _ARALIK.get(durak, (None, None))
    bas = 0 if bas_id is None else _indeks(adimlar, bas_id, -1) + (0 if durak == 3 else 1)
    son = _indeks(adimlar, son_id, len(adimlar))
    return _sonuc(_kaldi_sorunlari(adimlar, bas, son), omurga, durak, "cikis")


def karar_a_sorunu(film):
    """Pilot plan taslagina gecmeden: Karar A yonetmen sozuyle verilmis ve guncel mi? Degilse sorun, yoksa None."""
    durum = (_adim_durumu.karar_durumu(film).get("karar_a") or {}).get("durum")
    if durum == "ok" or karar_a_otomatik_uyarisi(film):
        return None
    neden = ("Karar A'dan sonra hikâye, look ya da kimlikler değişti; yeniden onaylayın." if durum == "bayat"
             else "Karar A bekliyor: hikâyeyi, look'u ve kimlikleri inceleyip kendi sözünüzle onaylayın.")
    eksik = _karar_a_oncesi_eksik(film)
    mesajlar = [neden]
    if eksik:
        mesajlar.append("Karardan önce bitmesi gerekenler: "
                        + "; ".join(f"{a['ad']} ({a['neden']})" if a.get("neden") else a["ad"] for a in eksik) + ".")
    return {"durak": 1, "yer": "karar", "adim": "karar_a", "hedef_adim": eksik[0]["id"] if eksik else "karar_a",
            "mesajlar": mesajlar, "omurga_ozet": None}


def _karar_a_oncesi_eksik(film):
    """Karar A'dan once bitmemis adimlar (sira ile). Omurga okunamazsa bos liste: mesaj yine Karar A'yi soyler."""
    try:
        adimlar = _adim_durumu.hesapla(film)["adimlar"]
    except (Exception, SystemExit):  # noqa: BLE001 - eksik listesi yardimcidir, karari engellemez
        return []
    son = next((i for i, a in enumerate(adimlar) if a["id"] == "karar_a"), len(adimlar))
    return [a for a in adimlar[:son] if a.get("tur", "adim") == "adim" and a["durum"] not in _adim_durumu.BITMIS]


def ozet_metni(sorun):
    if sorun["yer"] == "karar":
        return "Pilot durdu: " + " ".join(sorun["mesajlar"])
    ne = "başlamadı" if sorun["yer"] == "giris" else "tamamlanmadı"
    return f"Pilot durdu: Durak {sorun['durak']} {ne}. " + " ".join(sorun["mesajlar"])


def uyari_metinleri(sorun):
    return [f"[omurga:durak{sorun['durak']}_{sorun['yer']}] {m}" for m in sorun["mesajlar"]]


def ozet_ekle(film, rapor):
    """rapor['omurga'] ekler; omurga bitmemisken 'tamam'/'teslime hazir' denmez. Hesap cokerse rapor bozulmaz."""
    try:
        omurga = _adim_durumu.hesapla(film)
    except (Exception, SystemExit) as e:  # noqa: BLE001 - durum raporu omurga hatasiyla dusmemeli
        return {**rapor, "omurga": {"hata": str(e)}}
    adimlar = omurga.get("adimlar") or []
    kaldi = [{"id": a["id"], "ad": a["ad"], "neden": a.get("neden"), "oneri": a.get("oneri")}
             for a in adimlar if a["durum"] == "kaldi"]
    ozet_alani = {"bitti": bool(omurga.get("bitti")), "ozet": omurga.get("ozet"), "siradaki": omurga.get("siradaki"),
                  "kaldi": kaldi}
    yeni = {**rapor, "omurga": ozet_alani}
    if omurga.get("bitti") or rapor.get("durum") != "tamam":
        return yeni
    adlar = {a["id"]: a["ad"] for a in adimlar}
    if kaldi:
        metinler = [_sorun_metni(a, adlar) for a in adimlar if a["durum"] == "kaldi"][:3]
        return {**yeni, "durum": "duraklatildi", "ozet": "Pilot adımları bitti ama film teslime uygun değil: " + " ".join(metinler)}
    return {**yeni, "durum": "hazir", "ozet": f"Pilot adımları bitti; omurga sürüyor. {omurga.get('ozet') or ''}".strip()}

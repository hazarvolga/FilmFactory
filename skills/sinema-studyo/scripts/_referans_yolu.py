"""Nesne referans yonlendirici: kritik taşıt icin iskelet (kural tabanli yapi + FLUX boyama) / sahne karesi / 3 gorunumlu pano.

Karar gorunur ve degistirilebilir: her aday yan dosyasina `yol`, `guvence` (yuksek | orta | dusuk), kullanilan parametreler ve (varsa)
denetim sonucu yazilir; GUI bunlari rozet olarak gosterir. Yol sirasi (otomatik): iskelet (uretici + bilesenler hazirsa) > sahne karesi.
Hat internetsiz calisir; bilesen eksikse sahne karesine duser ve nedenini soyler.
"""
import json
from pathlib import Path

import _iskelet
import _muhendislik
import _referans
import _sureklilik

YOLLAR = ("otomatik", "iskelet", "sahne", "pano")
YENIDEN_DENEME_ARTIS = 17
MIN_DENETIM = 3      # 'yuksek' guvence icin denetlenen en az sayilabilir madde (tek maddeyle gecen kare 'yuksek' olmaz)
SIRA = {"yuksek": 0, "orta": 1, "dusuk": 2}
KAMERA_ADLARI = _iskelet.KAMERA_AD
TASIT = ("ship", "galleon", "boat", "vessel", "frigate", "sail", "car", "truck", "bus", "train", "tram", "aircraft",
         "airplane", "plane", "helicopter", "motorcycle", "bicycle", "gemi*", "kalyon*", "tekne*", "araba*", "araç*", "tren*", "uçak*")
_denetle = _referans.nesne_denetle          # testlerde taklit edilir


def tasit_mi(tarif):
    return any(_muhendislik.sozcuk_var(k, tarif) for k in TASIT)


def yol_sec(ad, tarif, tur, kart, tercih="otomatik"):
    """{yol, aile, alt_tur, neden}: tasit degilse pano; tasitta iskelet (uretici + bilesen varsa) ya da sahne karesi."""
    tercih = tercih if tercih in YOLLAR else "otomatik"
    if tercih == "pano" or not (tur == "tasit" or tasit_mi(tarif)):
        return {"yol": "pano", "aile": None, "alt_tur": None, "neden": ""}
    if tercih == "sahne":
        return {"yol": "sahne", "aile": None, "alt_tur": None, "neden": ""}
    alt = _sureklilik.alt_tur(tur, ad, tarif, "; ".join(f"{o.get('ad')}: {o.get('deger')}" for o in kart or []))
    aile = _iskelet.aile_icin(alt["id"]) if alt else None
    if aile is None:
        return {"yol": "sahne", "aile": None, "alt_tur": alt["id"] if alt else None, "neden": "bu nesne turu icin iskelet uretici yok"}
    ok, neden = _iskelet.hazir()
    if not ok:
        return {"yol": "sahne", "aile": None, "alt_tur": alt["id"], "neden": f"iskelet kullanilamadi: {neden}"}
    return {"yol": "iskelet", "aile": aile, "alt_tur": alt["id"], "neden": ""}


def yan_yaz(cikti, ek):
    """Adayin yan dosyasina (<dosya>.json) alan ekler; dosya yoksa olusturur."""
    yol = Path(str(cikti) + ".json")
    try:
        veri = json.loads(yol.read_text(encoding="utf-8")) if yol.exists() else {}
    except ValueError:
        veri = {}
    yol.write_text(json.dumps({**veri, **ek}, ensure_ascii=False, indent=1), encoding="utf-8")


def iskelet_istem(aile, tarif, baglam):
    sahne = baglam or "dark open water under a heavy overcast sky"
    return (f"Using the {aile['ad']} in image 1 as the exact structural reference, render it as a photorealistic cinematic film frame: "
            f"{tarif.strip().rstrip('. ')}. Keep the exact structure and every part where it is: {aile['koru']}. "
            f"Ropes and lines stay straight, parallel and untangled. Set in {sahne}, dramatic low-key lighting, sharp detail.")


def denetim_ogeleri(alt_tur_id, kart):
    """Kart maddelerinden tabloda `sayilabilir` olan alanlarin maddeleri (ip duzeni gibi ince seyler denetlenmez)."""
    alt = next((a for ic in _muhendislik.yukle()["turler"].values() for a in ic["alt_turler"] if a["id"] == alt_tur_id), None)
    ids = {a["id"] for a in _muhendislik.denetim_alanlari(alt)} if alt else set()
    return [o for o in kart or [] if o.get("ad") in ids]


def _denetim_yap(cikti, ogeler):
    """('gecti' | 'kaldi' | 'yapilamadi', sonuc). Gorme modeli yoksa ya da yaniti bozuksa yapilamadi."""
    if not ogeler:
        return "yapilamadi", None
    try:
        s = _denetle(cikti, ogeler)
    except (OSError, ValueError, KeyError, IndexError, TypeError):
        return "yapilamadi", None
    return ("gecti" if s.get("gecti") else "kaldi"), s


def uret(klasor, ad, tarif, kart, aile, alt_tur_id, aday, seed, dry, motor, baglam, param_ek=None):
    """Iskeleti render eder, her adayi FLUX ile boyar (aday i -> kamera i % 3), denetler; basarisiz denetimde bir kez yeniden dener.
    IskeletHatasi cagirana yukselir (sahne karesine dusmek cagirana ait). Donus: uretilen aday yollari (en guvenli once)."""
    klasor = Path(klasor)
    param = _iskelet.dogrula(aile, {**_iskelet.parametre_coz(aile, kart, tarif), **(param_ek or {})})
    ham = klasor / "_iskelet"
    kareler = ({k: ham / "kareler" / f"{k:06d}.png" for k in range(3)} if dry else _iskelet.render(aile, param, ham, 1664, 928))
    istem = iskelet_istem(aile, tarif, baglam)
    ogeler = denetim_ogeleri(alt_tur_id, kart)
    mevcut = {o["ad"] for o in ogeler}
    for ad_, metin in (aile.get("param_ogeleri") or (lambda _p: {}))(param).items():      # kart yetersizse iskeletin kendi parametreleri
        if len(ogeler) >= MIN_DENETIM:
            break
        if ad_ not in mevcut:
            ogeler = [*ogeler, {"ad": ad_, "deger": metin}]
    sonuc = []

    def boya(s, aci):
        out = klasor / f"{ad}__iskelet__s{s}.png"
        motor("edit", istem, out, 1664, 928, s, [kareler[aci]], dry)
        return out

    def isle(out, aci, s, durum, denetim, guvence, kontrol=False):
        if not dry:
            yan_yaz(out, {"yol": "iskelet", "aci": KAMERA_ADLARI[aci], "iskelet_param": param, "guvence": guvence,
                          "denetim": denetim, "kontrol_gerekli": kontrol})
        sonuc.append((out, guvence))

    for i in range(aday):
        aci, s = i % len(KAMERA_ADLARI), seed + i
        out = boya(s, aci)
        durum, d = (("yapilamadi", None) if dry else _denetim_yap(out, ogeler))
        if durum != "kaldi":
            isle(out, aci, s, durum, d, "yuksek" if durum == "gecti" else "orta")
            continue
        out2 = boya(s + YENIDEN_DENEME_ARTIS, aci)                            # denetim tutmadi: bir kez farkli tohumla
        durum2, d2 = _denetim_yap(out2, ogeler)
        iki_kez = durum2 != "gecti"
        isle(out, aci, s, durum, d, "dusuk", kontrol=iki_kez)
        isle(out2, aci, s + YENIDEN_DENEME_ARTIS, durum2, d2, "yuksek" if durum2 == "gecti" else "dusuk", kontrol=iki_kez)
    return [y for y, _ in sorted(sonuc, key=lambda x: SIRA.get(x[1], 3))]      # en guvenli once: pilot ilk satiri secer

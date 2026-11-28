"""Kural tabanli nesne iskeleti: yapi mantigi (direk, seren, ratline, top sirasi, kic) KODLA kurulur, FLUX yalniz boyar.

Neden: yerel kucuk gorsel model ipin nereye baglandigini metinden kuramaz (28.11.2026 Kalyon olcumu); iskelet donanimi geometriyle kurar
(komsu sudalar arasi paralel ratline, sudalar kuvvet plakasindan direk topuna, stay'ler direkten direge), boyama yapiyi korur.

Bir "aile" (su an yalniz yelkenli gemi) = alt tur kimligi + sayisal parametre semasi + three.js sahnesi (`_iskelet_<aile>.html`).
Hat internetsiz calisir: three.js yerel node_modules'ten, render headless Chrome + cinecode capture.mjs ile (kod.py ile ayni sozlesme).
Aile yoksa ya da bilesen eksikse cagiran sahne karesine duser ve nedenini soyler (`hazir()`).
"""
import json
import re
import shutil
import subprocess
from pathlib import Path

import _kod_mimari

SABLON_DIZINI = Path(__file__).resolve().parent
RENDER_ZAMAN_ASIMI_SN = 300
ARKAPLAN = 0x7A8797
KAMERA_AD = ("kic_ceyregi", "yan", "pruva_ceyregi")      # kare indeksi -> kamera adi (aday adlandirma ve GUI)

SAYI_SOZ = {"zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}
SAYI = r"(\d+|" + "|".join(k for k in SAYI_SOZ if k != "zero") + r")"


class IskeletHatasi(RuntimeError):
    """Bilesen eksik ya da render basarisiz; cagiran sahne karesine duser."""


# ------------------------------------------------------------------ aileler
GEMI_PARAMETRELER = {            # ad -> (alt, ust, varsayilan)
    "direk_sayisi": (2, 4, 3), "top_sirasi": (1, 3, 2), "top_adedi": (4, 14, 10), "kic_fener": (1, 5, 3),
    "seren_sayisi": (1, 3, 2), "kic_pencere": (3, 7, 5), "boy_en_orani_x10": (32, 60, 43),
}
GEMI_SECENEKLER = {"yelken_durumu": ("toplanmis",)}      # acik yelken sonraki surum

ARAC_PARAMETRELER = {
    "teker_sayisi": (4, 4, 4), "kapi_sayisi": (2, 4, 4), "tepe_lambasi": (0, 1, 0),
    "uzunluk_cm": (380, 520, 460), "genislik_cm": (165, 210, 185), "yukseklik_cm": (130, 185, 145),
}
POLIS_ARAC_PARAMETRELER = {**ARAC_PARAMETRELER, "tepe_lambasi": (0, 1, 1)}
ARAC_SECENEKLER = {"govde_tipi": ("sedan", "coupe", "suv")}

_SAYI_KELIME = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five"}
_POLIS_RE = re.compile(r"\b(?:police|patrol|cruiser|squad|siren|lightbar|polis|ekip|tepe\s*lamba)", re.IGNORECASE)
_COUPE_RE = re.compile(r"\b(?:coupe|two[\s-]?door|2[\s-]?door|iki\s*kap)", re.IGNORECASE)
_SUV_RE = re.compile(r"\b(?:suv|crossover|4x4|jeep|cip)\b", re.IGNORECASE)


def gemi_param_ogeleri(param):
    """Render edilen iskeletin KESIN bildigi sayilabilir gercekler (kart bos olsa da denetim yapilabilsin): id -> madde metni."""
    n = lambda v: _SAYI_KELIME.get(int(v), str(v))  # noqa: E731
    return {"masts": f"{n(param['direk_sayisi'])} masts", "lanterns": f"{n(param['kic_fener'])} glowing stern lanterns",
            "gunports": f"{n(param['top_sirasi'])} rows of gun ports along the hull side"}


def arac_param_ogeleri(param):
    """Otomobil/polis araci iskeletinin kesin sayilabilir ogeleri."""
    ogeler = {
        "wheels": "four aligned wheels resting flat on the ground inside wheel arches",
        "headlights": "two front headlights and front grille",
        "windshield": "windshield and cabin windows",
        "doors": f"{_SAYI_KELIME.get(int(param['kapi_sayisi']), str(param['kapi_sayisi']))} side doors with mirrors",
    }
    if int(param.get("tepe_lambasi", 0)) == 1:
        ogeler["lightbar"] = "roof-mounted blue and red police lightbar"
    return ogeler


_ARAC_KORU = ("all four aligned wheels resting flat on the ground, the wheel arches, chassis proportions, "
              "windshield and cabin windows, doors, side mirrors, bumpers, headlights and taillights")

AILELER = {
    "gemi_yelkenli": {"ad": "sailing ship", "sablon": "_iskelet_gemi.html", "sayilar": GEMI_PARAMETRELER, "secenekler": GEMI_SECENEKLER, "param_ogeleri": gemi_param_ogeleri,
                      "koru": ("all masts, every yard with its furled sail, every shroud, ratline and stay, the gun ports, "
                               "the stern castle with its windows and glowing lanterns, the bowsprit")},
    "otomobil": {"ad": "automobile", "sablon": "_iskelet_arac.html", "sayilar": ARAC_PARAMETRELER, "secenekler": ARAC_SECENEKLER,
                 "param_ogeleri": arac_param_ogeleri, "koru": _ARAC_KORU},
    "polis_araci": {"ad": "police car", "sablon": "_iskelet_arac.html", "sayilar": POLIS_ARAC_PARAMETRELER, "secenekler": ARAC_SECENEKLER,
                    "param_ogeleri": arac_param_ogeleri, "koru": _ARAC_KORU + ", and the roof-mounted police lightbar"},
}


def aile_icin(alt_tur_id):
    return AILELER.get(alt_tur_id or "")


def varsayilan(aile):
    p = {k: v[2] for k, v in aile["sayilar"].items()}
    p.update({k: v[0] for k, v in aile["secenekler"].items()})
    return p


def dogrula(aile, ham):
    """Bilinen anahtarlari sinira kirpar, bozuk degeri varsayilana dondurur, bilinmeyeni atar."""
    sonuc = varsayilan(aile)
    for ad, (alt, ust, _) in aile["sayilar"].items():
        try:
            sonuc[ad] = min(ust, max(alt, int(ham[ad])))
        except (KeyError, TypeError, ValueError):
            pass
    for ad, secenek in aile["secenekler"].items():
        if (ham or {}).get(ad) in secenek:
            sonuc[ad] = ham[ad]
    return sonuc


def _sayi(metin):
    return int(metin) if metin.isdigit() else SAYI_SOZ[metin.lower()]


def _bul(desen, metin):
    m = re.search(desen, metin, re.IGNORECASE)
    return _sayi(m.group(1)) if m else None


def parametre_coz(aile, kart, tarif):
    """Sayilari ONCE yapi kartindan, sonra tariften okur (deterministik, ag/model yok); bulunamayan varsayilan kalir."""
    kaynaklar = [" ".join(f"{o.get('deger', '')} {o.get('ad', '')}" for o in kart or []).replace("_", " "), str(tarif or "")]
    ham = {}
    if "tepe_lambasi" in aile["sayilar"]:
        birlesik = " ".join(kaynaklar)
        if _POLIS_RE.search(birlesik):
            ham["tepe_lambasi"] = 1
        if _COUPE_RE.search(birlesik):
            ham["kapi_sayisi"] = 2
            ham["govde_tipi"] = "coupe"
        elif _SUV_RE.search(birlesik):
            ham["govde_tipi"] = "suv"
            ham["yukseklik_cm"] = 175
        return dogrula(aile, ham)
    desenler = {"direk_sayisi": SAYI + r"[\s-]+mast(?:s|ed)?\b", "kic_fener": SAYI + r"\s+(?:glowing\s+|warm\s+)*(?:stern\s+)?lanterns?\b",
                "top_sirasi": SAYI + r"\s+rows?\s+of\s+gun[\s-]?ports?\b"}
    for ad, desen in desenler.items():
        for metin in kaynaklar:
            n = _bul(desen, metin)
            if n is not None:
                ham[ad] = n
                break
    return dogrula(aile, ham)


# ------------------------------------------------------------------ sahne yapilandirmasi
def _direkler(n, seren):
    def kare(ad, konum, boy, taban):
        yuk = {1: [0.50], 2: [0.40, 0.74], 3: [0.36, 0.58, 0.78]}[seren]
        return {"ad": ad, "konum": konum, "boy": boy, "suda": 4 if ad == "on" else 5,
                "serenler": [{"tip": "kare", "yukseklik": y, "boy": round(taban * (1, 0.68, 0.5)[i], 1), "yelken": 1} for i, y in enumerate(yuk)]}

    def latin(ad, konum, boy, uzun):
        return {"ad": ad, "konum": konum, "boy": boy, "suda": 3,
                "serenler": [{"tip": "lateen", "yukseklik": 0.52, "boy": uzun, "egim": 30, "yelken": 1}]}
    dizi = {2: [kare("ana", 0.5, 40, 18), latin("kic", 0.24, 30, 27)],
            3: [kare("on", 0.74, 34, 15), kare("ana", 0.5, 40, 18), latin("kic", 0.24, 30, 27)],
            4: [kare("on", 0.74, 34, 15), kare("ana", 0.5, 40, 18), latin("kic", 0.24, 30, 27), latin("kic2", 0.10, 22, 19)]}
    return dizi[n]


def cfg_uret(aile, param, width, height):
    p = dogrula(aile, param)
    if aile.get("sablon") == "_iskelet_arac.html":
        uz = round(p["uzunluk_cm"] / 100.0, 2)
        gn = round(p["genislik_cm"] / 100.0, 2)
        yk = round(p["yukseklik_cm"] / 100.0, 2)
        polis = int(p["tepe_lambasi"]) == 1
        return {
            "width": int(width), "height": int(height), "fov": 32, "arkaplan": ARKAPLAN,
            "renk": {"govde": 0xE6EAF0 if polis else 0x2B3340, "tampon": 0x1E2228, "cam": 0x1A2533, "zemin": 0x454B54},
            "kameralar": [{"x": -5.8, "y": 1.75, "z": 4.2}, {"x": 0.0, "y": 1.35, "z": 7.6}, {"x": 5.6, "y": 1.65, "z": 4.4}],
            "arac": {"uzunluk": uz, "genislik": gn, "yukseklik": yk, "kapi_sayisi": p["kapi_sayisi"],
                     "tepe_lambasi": p["tepe_lambasi"], "govde_tipi": p["govde_tipi"], "hedef_y": round(yk * 0.48, 2)},
        }
    uzunluk = 64.0
    return {
        "width": int(width), "height": int(height), "fov": 30, "arkaplan": ARKAPLAN, "ip_kalinlik": 1.7 * max(1.0, width / 1664),
        "renk": {"govde": 0x2C2018, "guverte": 0x6A5436, "altin": 0xB08A3A, "direk": 0x3B2A1C, "yelken": 0xB4A589, "ip": 0x120D09, "deniz": 0x3D4A58},
        "kameralar": [{"x": -78, "y": 26, "z": 52}, {"x": 0, "y": 20, "z": 108}, {"x": 66, "y": 24, "z": 58}],
        "gemi": {"uzunluk": uzunluk, "genislik": round(uzunluk / (p["boy_en_orani_x10"] / 10), 2), "su_cekimi": 5.5, "fribord": 3.8,
                 "pupa_yukseligi": 3.0, "pruva_yukseligi": 1.5, "top_sirasi": p["top_sirasi"],
                 "top_delik": [max(2, p["top_adedi"] - r) for r in range(p["top_sirasi"])], "kic_pencere": p["kic_pencere"],
                 "fener": p["kic_fener"], "bowsprit": 15, "bowsprit_aci": 22, "ratline_aralik": 1.0, "hedef_y": 14,
                 "direkler": _direkler(p["direk_sayisi"], p["seren_sayisi"])},
    }


# ------------------------------------------------------------------ html ve render
def _three_yolu():
    return _kod_mimari.three_yolu()


def html_uret(aile, param, width, height):
    three = _three_yolu()
    if not three:
        raise IskeletHatasi(f"three.js bulunamadi: {_kod_mimari.THREE_KOK} (depo kokunde `npm install` calistirin)")
    kok = three.resolve().parents[1]
    importmap = json.dumps({"imports": {"three": three.resolve().as_uri(), "three/addons/": (kok / "examples" / "jsm").as_uri() + "/"}})
    cfg = json.dumps(cfg_uret(aile, param, width, height), ensure_ascii=False).replace("</", "<\\/")
    return (SABLON_DIZINI / aile["sablon"]).read_text(encoding="utf-8").replace("__IMPORTMAP__", importmap).replace("__CFG__", cfg)


def _capture_bul():
    import kod
    return kod.capture_bul()


def hazir():
    """(ok, neden): iskelet render'i icin three.js, node, capture.mjs ve Chrome var mi."""
    import _metin
    if not _three_yolu():
        return False, f"three.js yok ({_kod_mimari.THREE_KOK}; depo kokunde npm install)"
    if not shutil.which("node"):
        return False, "node yok"
    if not _capture_bul():
        return False, "cinecode capture.mjs yok (CINECODE_CAPTURE ya da ~/.claude/skills/cinecode/scripts/capture.mjs)"
    if not _metin.chrome_yolu():
        return False, "Chrome yok (SINEMA_CHROME ile yol verilebilir)"
    return True, ""


def render(aile, param, cikti_dir, width=1664, height=928, kareler=(0, 1, 2)):
    """Iskeleti render eder: {kare indeksi: PNG yolu}. Bilesen eksikse ya da render basarisizsa IskeletHatasi."""
    ok, neden = hazir()
    if not ok:
        raise IskeletHatasi(neden)
    cikti_dir = Path(cikti_dir)
    cikti_dir.mkdir(parents=True, exist_ok=True)
    sayfa = cikti_dir / "iskelet.html"
    sayfa.write_text(html_uret(aile, param, width, height), encoding="utf-8")
    hedef = cikti_dir / "kareler"
    komut = ["node", str(_capture_bul()), "--url", str(sayfa), "--out", str(hedef), "--frames", ",".join(str(k) for k in kareler),
             "--format", "png", "--fresh", "--params", f"w={int(width)}&h={int(height)}"]
    try:
        r = subprocess.run(komut, capture_output=True, text=True, timeout=RENDER_ZAMAN_ASIMI_SN)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise IskeletHatasi(f"iskelet render calismadi: {exc}") from exc
    if r.returncode != 0:
        raise IskeletHatasi("iskelet render basarisiz: " + (r.stderr or r.stdout or "")[-300:].strip())
    cikti = {k: hedef / f"{k:06d}.png" for k in kareler}
    eksik = [k for k, y in cikti.items() if not y.is_file()]
    if eksik:
        raise IskeletHatasi(f"iskelet karesi uretilmedi: {eksik}")
    return cikti

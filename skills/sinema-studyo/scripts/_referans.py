"""Keyframe referanslarinin yapisal duzeltmesi (ogrenilenler.md 20).

  tek_gorunum(yol)  karakter (`__kart__`) ve nesne (`__gorunum__`) panolarinin YALNIZ ilk gorunusunu kirpar.
                    Duzenleme modeli 3 gorunumlu panoyu "birkac kisi" / "buyuk nesne" olarak okuyordu: gercek
                    denemede 8/8 karede ayni kisi ikilendi. Pano galeride aynen kalir; kirpilmis kopya
                    `<ad>__tek.png` olarak yanina yazilir ve kaynaktan eskiyse yeniden uretilir.
  __sayfa__         karakter sayfasi (Faz C): kirpma yok; sayfa klasorundeki `on.png` / `yuz_on.png` kopyasi
                    `<klasor>/<sayfa>__tek.png` / `__yuz.png` doner (birlesik sayfa hicbir yolda edit'e gitmez).
  kisi_tespit(yol)  yerel goru modeliyle (MLX-Serve, 'vision' yetenekli) karedeki kisiler: {kesin, belirsiz, kisiler}.
                    Tek tamsayi semasi bos sahnede 1 uyduruyordu (Faz D); yapilandirilmis liste + dislama istemi.
  kisi_say(yol)     geriye uyumlu: kesin kisi sayisi (tamsayi).
"""
import base64
import json
import re
import shutil
from pathlib import Path

import _yorumcu

PANO_ISARETLERI = ("__kart__", "__gorunum__", "__sayfa__")
SAYFA_ISARETI = "__sayfa__"
SAYFA_PANEL = {"__tek": "on.png", "__yuz": "yuz_on.png"}
PANO_EN_BOY = 1.4        # bundan dar gorsel tek gorunumludur (foto, elle yuklenen referans)
ZEMIN_FARKI = 30         # zeminden bu kadar farkli piksel figurdur (0-255)
SUTUN_DOLULUK = 0.02     # bir sutunun figur sayilmasi icin dolu oran
KUCUK_PARCA = 0.03       # genisligin bu oranindan dar parcalar gurultudur
BIRLESTIR = 0.02         # bu kadar dar bosluklar ayni figurun parcasidir
PAY = 0.25               # figur genisliginin bu orani kadar yan bosluk birakilir
MAKS_TEK_ORAN = 0.55     # tek gorunum kirpmasi pano genisliginin bu oranini asarsa golgeler 3 gorunumu birlestirmistir


def _parcalar(dolu, w):
    """Dolu sutun dizisinden (bas, son) parcalari; yakin parcalar birlesir, gurultu elenir."""
    parcalar, bas = [], None
    for x, d in enumerate([*dolu, False]):
        if d and bas is None:
            bas = x
        elif not d and bas is not None:
            parcalar.append([bas, x])
            bas = None
    birlesik = []
    for p in parcalar:
        if birlesik and p[0] - birlesik[-1][1] < w * BIRLESTIR:
            birlesik[-1][1] = p[1]
        else:
            birlesik.append(p)
    return [p for p in birlesik if p[1] - p[0] >= w * KUCUK_PARCA]


def _ilk_figur(img):
    """(x0, x1): ilk figurun pay dahil yatay araligi; ikinci figure tasmaz. Figur bulunamazsa veya golgeler birlestirdiyse ilk ucte bir."""
    import numpy as np
    h, w = img.shape[:2]
    kenar = max(2, int(min(h, w) * 0.04))
    cerceve = np.concatenate([img[:kenar].reshape(-1, 3), img[-kenar:].reshape(-1, 3),
                              img[:, :kenar].reshape(-1, 3), img[:, -kenar:].reshape(-1, 3)])
    zemin = np.median(cerceve, axis=0)
    figur = np.abs(img.astype(np.int16) - zemin.astype(np.int16)).max(axis=2) > ZEMIN_FARKI
    parcalar = _parcalar(list(figur.mean(axis=0) > SUTUN_DOLULUK), w)
    if not parcalar:
        return 0, w // 3
    a, b = parcalar[0]
    pay = int((b - a) * PAY)
    sag_sinir = (b + parcalar[1][0]) // 2 if len(parcalar) > 1 else w
    x0, x1 = max(0, a - pay), min(sag_sinir, b + pay)
    if (x1 - x0) > w * MAKS_TEK_ORAN:
        return 0, w // 3
    return x0, x1


def pano_mi(ad):
    """Cok gorunumlu referans mi (karakter karti, nesne gorunumu, karakter sayfasi)."""
    return any(i in Path(str(ad)).name for i in PANO_ISARETLERI)


def _sayfa_paneli(yol, sonek):
    """`__sayfa__` referansinda klasordeki paneli `<klasor>/<sayfa><sonek>.png` olarak kopyalar (kaynaktan eskiyse yeniler).
    Panel yoksa ya da klasor disina cikiyorsa yerlesimdeki `on` hucresini kirpar ve uyari basar."""
    yol = Path(yol)
    klasor = yol.with_suffix("") if yol.suffix.lower() == ".png" else yol
    hedef = klasor / f"{klasor.name}{sonek}.png"
    kaynak = klasor / SAYFA_PANEL[sonek]
    gercek = klasor.resolve()
    if kaynak.is_file() and kaynak.resolve().is_relative_to(gercek):
        if not (hedef.exists() and hedef.stat().st_mtime >= kaynak.stat().st_mtime):
            shutil.copyfile(kaynak, hedef)
        return hedef
    print(f"UYARI: {klasor.name} sayfa klasoru bozuk ({SAYFA_PANEL[sonek]} yok); birlesik sayfadan on hucresi kirpiliyor.")
    import _karakter_sayfa
    import gorsel
    x, y, w, h = _karakter_sayfa.yerlesim()["hucreler"]["on"]
    # klasor varsa icine (kadro aday listesine dusmez); yoksa yanina (aday listesi `__sayfa__..__tek` dosyasini dislar)
    kirp = (klasor if klasor.is_dir() else yol.parent) / f"{klasor.name}__tek.png"
    if not (kirp.exists() and kirp.stat().st_mtime >= yol.stat().st_mtime):
        gorsel.yaz(gorsel.oku(yol)[y:y + h, x:x + w], kirp)
    return kirp


def tek_gorunum(yol):
    """Pano ise ilk gorunusun kirpilmis kopyasinin yolunu, degilse girdiyi aynen doner."""
    yol = Path(yol)
    if not pano_mi(yol.name) or yol.stem.endswith("__tek"):
        return yol
    if SAYFA_ISARETI in yol.name:
        return yol if yol.stem.endswith("__yuz") else _sayfa_paneli(yol, "__tek")
    if re.search(r"__f\d+$", yol.stem):   # fotografli turetme: tek nesneli gorsel, pano degil (kirpilirsa nesne kesilir)
        return yol
    import gorsel
    img = gorsel.oku(yol)
    h, w = img.shape[:2]
    if w / max(1, h) < PANO_EN_BOY:
        return yol
    hedef = yol.with_name(f"{yol.stem}__tek.png")
    if hedef.exists() and hedef.stat().st_mtime >= yol.stat().st_mtime:
        return hedef
    x0, x1 = _ilk_figur(img)
    gorsel.yaz(img[:, x0:x1], hedef)
    return hedef


def yuz_kirp(yol):
    """Yakin plan (CU/ECU/MCU) icin karakter referansinin ust/yuz kirpmasini (`<ad>__yuz.png`) uretir.
    Okunamayan veya cok kucuk gorsellerde guvenle `tek_gorunum` ciktisina doner. Karakter sayfasinda `yuz_on` paneli."""
    if SAYFA_ISARETI in Path(yol).name and not Path(yol).stem.endswith(("__tek", "__yuz")):
        hedef = _sayfa_paneli(yol, "__yuz")
        if Path(hedef).stem.endswith("__yuz"):
            return hedef
    tek = Path(tek_gorunum(yol))
    if tek.stem.endswith("__yuz"):
        return tek
    hedef = tek.with_name(f"{tek.stem}__yuz.png")
    try:
        if hedef.exists() and hedef.stat().st_mtime >= tek.stat().st_mtime:
            return hedef
        import numpy as np
        import gorsel
        img = gorsel.oku(tek)
    except Exception:  # noqa: BLE001
        return tek
    h, w = img.shape[:2]
    if h < 64 or w < 64:
        return tek
    kenar = max(2, int(min(h, w) * 0.04))
    cerceve = np.concatenate([img[:kenar].reshape(-1, 3), img[-kenar:].reshape(-1, 3),
                              img[:, :kenar].reshape(-1, 3), img[:, -kenar:].reshape(-1, 3)])
    zemin = np.median(cerceve, axis=0)
    figur = np.abs(img.astype(np.int16) - zemin.astype(np.int16)).max(axis=2) > ZEMIN_FARKI
    ys = np.where(figur.mean(axis=1) > SUTUN_DOLULUK)[0]
    if len(ys) >= 8:
        fig_h = int(ys[-1] - ys[0])
        y0 = max(0, int(ys[0]) - int(h * 0.04))
        y1 = min(h, y0 + max(int(h * 0.36), int(fig_h * 0.38)))
    else:
        y0, y1 = 0, int(h * 0.42)
    ust = figur[y0:y1]
    xs = np.where(ust.mean(axis=0) > SUTUN_DOLULUK)[0]
    if len(xs) >= 8:
        pay = max(12, int((xs[-1] - xs[0]) * 0.30))
        x0, x1 = max(0, int(xs[0]) - pay), min(w, int(xs[-1]) + pay)
    else:
        x0, x1 = 0, w
    if (y1 - y0) < 32 or (x1 - x0) < 32:
        return tek
    gorsel.yaz(img[y0:y1, x0:x1], hedef)
    return hedef


KISI_BOYUTLARI = ("buyuk", "orta", "kucuk", "cok_kucuk")
# Her kisi ogesi ~20-25 token; 200 token 8+ kisilik karede JSON'u yarida kesiyordu (review M1). 800 ~30 kisiye yeter.
KISI_MAX_TOKENS = 800
KISI_SEMA = {"type": "object", "additionalProperties": False, "required": ["kisiler"], "properties": {"kisiler": {
    "type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["konum", "boyut", "net"],
                               "properties": {"konum": {"type": "string"},
                                              "boyut": {"type": "string", "enum": list(KISI_BOYUTLARI)},
                                              "net": {"type": "boolean"}}}}}}
KISI_ISTEM = ("List every real, living human being visible in this film frame. Each distinct person is one item, also "
              "duplicates who look identical. Do NOT list statues, paintings, posters, mannequins, reflections, shadows, "
              "columns, posts, pillars or buildings that only resemble a silhouette, or vague distant blobs. If there is "
              "no human being at all, return an empty list. For each person give konum (short position, e.g. 'left "
              "foreground'), boyut (buyuk, orta, kucuk or cok_kucuk = a tiny figure in the far distance) and net "
              "(true only if you are sure it is a real person, false if unsure). Reply as JSON.")
ESIK_UYUM = 0.6          # yapi kartindaki maddelerin en az bu orani karede gorunmeli


def _goru_modeli():
    import mlx_medya
    return mlx_medya.model_sec("vision")


def _gorsel_mime_alt(yol, ham):
    """Magic bytes ve uzantidan data-URI MIME alt turu ('jpeg' | 'webp' | 'png')."""
    if ham.startswith(b"\xff\xd8\xff"):
        return "jpeg"
    if ham.startswith(b"RIFF") and ham[8:12] == b"WEBP":
        return "webp"
    if ham.startswith(b"\x89PNG"):
        return "png"
    ext = Path(yol).suffix.lower()
    if ext in (".jpg", ".jpeg"):
        return "jpeg"
    if ext == ".webp":
        return "webp"
    return "png"


def goru_ham(yol, istem, sema, ad, gonder=None, max_tokens=60):
    """Yerel goru modeline (MLX-Serve 'vision') bir gorsel + istem gonderir, yanitin ham metnini dondurur.
    Model yoksa OSError, yanit kabugu bozuksa KeyError/IndexError/TypeError yukselir."""
    ham = Path(yol).read_bytes()
    veri = base64.b64encode(ham).decode()
    mime = _gorsel_mime_alt(yol, ham)
    govde = {
        "model": _goru_modeli() if gonder is None else "test", "temperature": 0, "max_tokens": max_tokens,
        "messages": [{"role": "user", "content": [
            {"type": "text", "text": istem},
            {"type": "image_url", "image_url": {"url": f"data:image/{mime};base64,{veri}"}}]}],
        "response_format": {"type": "json_schema", "json_schema": {"name": ad, "strict": True, "schema": sema}},
    }
    gonder = gonder or (lambda g: _yorumcu._post("/v1/chat/completions", g))
    return gonder(govde)["choices"][0]["message"]["content"]


def goru_json(yol, istem, sema, ad, gonder=None, max_tokens=60):
    """Yerel goru modeline (MLX-Serve 'vision') bir gorsel + istem gonderir, semaya uyan JSON dondurur.
    Model yoksa / yanit bozuksa OSError, ValueError ya da KeyError yukselir."""
    return json.loads(goru_ham(yol, istem, sema, ad, gonder=gonder, max_tokens=max_tokens))


def _kisi_ogesi(ham):
    """Tek kisi ogesini dogrular; semaya uymayan oge ValueError."""
    if not isinstance(ham, dict) or ham.get("boyut") not in KISI_BOYUTLARI or not isinstance(ham.get("net"), bool):
        raise ValueError(f"kisi ogesi bozuk: {ham!r}")
    return {"konum": str(ham.get("konum") or "")[:80], "boyut": ham["boyut"], "net": ham["net"]}


def _kesik_kisiler(metin):
    """Yarida kesilmis yanittan tamamlanmis kisi ogelerini kurtarir; semaya uymayan ya da yarim oge atlanir."""
    i = str(metin or "").find("[")
    if i < 0:
        return []
    cozucu, j, ogeler = json.JSONDecoder(), i + 1, []
    while True:
        while j < len(metin) and metin[j] in " \t\r\n,":
            j += 1
        if j >= len(metin) or metin[j] != "{":
            return ogeler
        try:
            oge, j = cozucu.raw_decode(metin, j)
            ogeler.append(_kisi_ogesi(oge))
        except ValueError:
            return ogeler


def _kisi_ozeti(kisiler, kesik=False):
    kesin = sum(1 for k in kisiler if k["net"] and k["boyut"] != "cok_kucuk")
    if not kesik:
        return {"kesin": kesin, "belirsiz": len(kisiler) - kesin, "kisiler": kisiler}
    return {"kesin": kesin, "belirsiz": len(kisiler) - kesin + 1, "kisiler": kisiler, "kesik": True}


def kisi_tespit(yol, gonder=None):
    """Karedeki kisiler (yerel goru modeli): {kesin, belirsiz, kisiler}. kesin = net ve cok_kucuk olmayan figurler,
    belirsiz = geri kalani (emin olunmayan ya da cok uzak figur). Yanit yarida kesilir ya da JSON cozulemezse (kalabalik kare)
    tamamlanmis ogeler sayilir, sayilamayan kalan +1 belirsiz eklenir ve `kesik: True` doner (model yanit verdi, sayim eksik).
    Model yoksa OSError; semaya uymayan tam yanit ValueError."""
    metin = goru_ham(yol, KISI_ISTEM, KISI_SEMA, "kisi_tespit", gonder=gonder, max_tokens=KISI_MAX_TOKENS)
    try:
        ham = json.loads(metin)
    except (ValueError, TypeError):
        return _kisi_ozeti(_kesik_kisiler(metin if isinstance(metin, str) else ""), kesik=True)
    liste = ham.get("kisiler") if isinstance(ham, dict) else None
    if not isinstance(liste, list):
        raise ValueError(f"kisi listesi bozuk: {liste!r}")
    return _kisi_ozeti([_kisi_ogesi(k) for k in liste])


def kisi_say(yol, gonder=None):
    """Karedeki kesin kisi sayisi (geriye uyumlu tamsayi). Model yoksa / yanit bozuksa ValueError ya da OSError."""
    return kisi_tespit(yol, gonder=gonder)["kesin"]


DENETIM_SEMA = {"type": "object", "additionalProperties": False, "required": ["maddeler"], "properties": {"maddeler": {
    "type": "array", "items": {"type": "object", "additionalProperties": False, "required": ["ad", "uygun", "gozlem"],
                               "properties": {"ad": {"type": "string"}, "uygun": {"type": "boolean"}, "gozlem": {"type": "string"}}}}}}


def nesne_denetle(yol, ogeler, gonder=None):
    """Kareyi yapi kartina gore madde madde denetler: {gecti, uyum, maddeler}. Yanitlanmayan madde uygunsuz sayilir.
    Kucuk yerel modelle dogruluk garanti edilmez: 'karta uyuyor' demektir, 'tarihsel olarak dogru' degil."""
    liste = "\n".join(f"- {o['ad']}: {o['deger']}" for o in ogeler)
    istem = ("This is a film frame. A real-world object must match this structure card. For EACH item decide whether the "
             "object in the frame clearly matches it (uygun = true) or clearly contradicts it or is not visible (uygun = false), "
             "and give a short observation in English. Use exactly the item names given.\n" + liste + "\nReply as JSON.")
    ham = goru_json(yol, istem, DENETIM_SEMA, "nesne_denetimi", gonder=gonder, max_tokens=500).get("maddeler") or []
    cevap = {str((m or {}).get("ad")): m for m in ham if isinstance(m, dict)}
    maddeler = [{"ad": o["ad"], "uygun": bool(cevap.get(o["ad"], {}).get("uygun")),
                 "gozlem": str(cevap.get(o["ad"], {}).get("gozlem") or "yanitlanmadi")[:160]} for o in ogeler]
    uyum = round(sum(1 for m in maddeler if m["uygun"]) / max(1, len(maddeler)), 2)
    return {"gecti": uyum >= ESIK_UYUM, "uyum": uyum, "maddeler": maddeler}


TUR_SEMA = {"type": "object", "additionalProperties": False, "required": ["tur"],
            "properties": {"tur": {"type": "string", "enum": ["insan", "hayvan", "yaratik"]}}}
TUR_ISTEM = ("Look at the subject of this character reference image. Classify what it looks like: insan = a human person; hayvan = an "
             "ordinary animal (cat, mouse, dog, horse ...) with natural animal anatomy; yaratik = a monster, hybrid or fantasy creature "
             "(including an animal head on a human body, or a human-like beast such as a werewolf). Reply as JSON.")


def karakter_turu_gor(yol, gonder=None):
    """Referans karedeki ozne turu (insan | hayvan | yaratik); yerel goru modeli. Bozuk yanit ValueError (hayvan insan cizildi tespiti)."""
    tur = str(goru_json(yol, TUR_ISTEM, TUR_SEMA, "karakter_turu", gonder=gonder, max_tokens=40).get("tur") or "")
    if tur not in ("insan", "hayvan", "yaratik"):
        raise ValueError(f"karakter turu okunamadi: {tur!r}")
    return tur


GIYSI_SEMA = {"type": "object", "additionalProperties": False, "required": ["giysi_var"], "properties": {"giysi_var": {"type": "boolean"}}}
GIYSI_ISTEM = ("Look at the subject of this reference image. giysi_var: true if the subject wears ANY clothing (shirt, t-shirt, trousers, "
               "jeans, shorts, dress, jacket), false for a bare animal or creature. Reply as JSON.")


def karakter_giysili_mi(yol, gonder=None):
    """Referans karedeki ozne giysili mi. [olculdu 28.11.2026] 'hayvan' siniflamasi insan govdeli kediyi kacirir; giysi sorusu ayirt eder."""
    return bool(goru_json(yol, GIYSI_ISTEM, GIYSI_SEMA, "giysi", gonder=gonder, max_tokens=30).get("giysi_var"))

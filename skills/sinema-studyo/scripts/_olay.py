"""Goruntu olaylari: efektin ZAMANI olculen harekete, TURU goruntuye bakan yerel modele dayanir.

1) Zaman: her take'in hareket egrisinden (dinamik hareket, kare farki + parlaklik sicramasi) yuksek hareketli pencereler
   bulunur; bunlar olaylarin gercek baslangic ve bitisidir (modelin tahmin ettigi saniyeler degil).
2) Tur: her pencereden birkac kare yerel goru modeline gosterilir; model ne oldugunu ve Ingilizce SFX istemini yazar,
   sesli bir sey yoksa bos doner (alakasiz efekt yerine sessizlik).
Sonuc 05_kurgu/olaylar.json'a yazilir; sound.json ogeleri kaynak='olay' ile uretilir, kurguda klibin tutulan araligina yerlesir.
"""
import base64
import json
import urllib.error
from pathlib import Path

import _yorumcu

KARE_GENISLIK = 512
ESIK = 0.4              # pencere: normalize hareket bu degerin ustunde
BOSLUK_SN = 0.25        # bu araliktan kisa bosluklar birlestirilir
MIN_OLAY_SN = 0.4
MAKS_OLAY = 3           # klip basina
MAKS_EFEKT_SN = 6.0
MIN_KELIME = 4
MIN_HAREKET = 0.5       # klipte en yuksek ham hareket bunun altindaysa klip duragan sayilir
SFX_ETIKET = "TrackType: SFX"
GOZLEM_DURAGAN = ("largely static", "remains static", "slowly drift", "drifts", "slightly", "subtle", "no significant", "barely")   # modelin kendi gozlemi: gercek degisiklik yok
DURAGAN = ("sustain", "silent", "silence", "static", "steady", "unchanged", "no movement", "nothing happens")

SEMA = {"type": "object", "additionalProperties": False, "required": ["gozlem", "ne_tr", "ses"],
        "properties": {"gozlem": {"type": "string"}, "ne_tr": {"type": "string"}, "ses": {"type": "string"}}}
ISTEM = (
    "These frames are from {bas:.2f}-{bit:.2f} s of a video clip, the moment where measured motion is highest "
    "(the first frame is just before it). First, in `gozlem`, say in one English sentence what visibly changes between the frames "
    "(what appears, vanishes, sweeps, opens, flashes or moves, and in which direction). Then `ne_tr`: the same in one short Turkish "
    "sentence. Then `ses`: one ENGLISH sound-effect prompt (source, action, space; no music, no voices, no Turkish; at least 8 words) "
    "that follows this exact motion, for example (a different scene): \"heavy metal door sliding open on rails with a deep low rumble, "
    "large empty concrete hall\". If the change is only a slow camera drift or nothing a real sound would accompany, set `ses` to an empty "
    "string. Describe only what the frames show. Reply as JSON."
)


def hareket_pencereleri(egri, analiz_fps, esik=ESIK, bosluk=BOSLUK_SN, min_sn=MIN_OLAY_SN, maks=MAKS_OLAY):
    """Hareket egrisinden [(bas_sn, bit_sn)]: esigi asan ardisik bolgeler, kisa bosluklar birlesik, en enerjikler, zamana gore."""
    if not egri or max(egri) < MIN_HAREKET:
        return []
    tepe = max(egri)
    aralik, bas = [], None
    for i, v in enumerate([*egri, 0.0]):
        if v / tepe >= esik and bas is None:
            bas = i
        elif v / tepe < esik and bas is not None:
            aralik.append([bas / analiz_fps, i / analiz_fps])
            bas = None
    birlesik = []
    for a in aralik:
        if birlesik and a[0] - birlesik[-1][1] < bosluk:
            birlesik[-1][1] = a[1]
        else:
            birlesik.append(a)
    uzun = [(a, b) for a, b in birlesik if b - a >= min_sn]
    en_iyi = sorted(uzun, key=lambda w: -sum(egri[int(w[0] * analiz_fps):int(w[1] * analiz_fps)] or [0]))[:maks]
    return [(round(a, 2), round(b, 2)) for a, b in sorted(en_iyi)]


def kareler(video, bas_sn, bit_sn, genislik=KARE_GENISLIK):
    """Pencere icin 4 kare: baslangictan 0.3 sn once, baslangic, orta, bitis. [(saniye, jpeg_base64)]"""
    import cv2
    cap = cv2.VideoCapture(str(video))
    fps = cap.get(cv2.CAP_PROP_FPS) or 24.0
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
    sonuc = []
    for t in (max(0.0, bas_sn - 0.3), bas_sn, (bas_sn + bit_sn) / 2, bit_sn):
        cap.set(cv2.CAP_PROP_POS_FRAMES, min(n - 1, max(0, int(round(t * fps)))))
        ok, kare = cap.read()
        if not ok:
            continue
        h, w = kare.shape[:2]
        kare = cv2.resize(kare, (genislik, max(1, int(h * genislik / w))), interpolation=cv2.INTER_AREA)
        ok, jpg = cv2.imencode(".jpg", kare, [cv2.IMWRITE_JPEG_QUALITY, 80])
        if ok:
            sonuc.append((round(t, 2), base64.b64encode(jpg.tobytes()).decode()))
    cap.release()
    return sonuc


def _govde(kare_listesi, bas, bit, model):
    icerik = [{"type": "text", "text": ISTEM.format(bas=bas, bit=bit)}]
    for t, b64 in kare_listesi:
        icerik.append({"type": "text", "text": f"t={t:.2f} s"})
        icerik.append({"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}})
    return {"model": model, "temperature": 0, "max_tokens": 400, "messages": [{"role": "user", "content": icerik}],
            "response_format": {"type": "json_schema", "json_schema": {"name": "olay", "strict": True, "schema": SEMA}}}


def temizle(ham):
    """Model cevabindan sesli olay: {ne_tr, ses, gozlem} | None (kisa, Turkce, duragan ya da bos istem elenir)."""
    ses = str((ham or {}).get("ses") or "").strip().rstrip(".")
    gozlem = str((ham or {}).get("gozlem") or "").lower()
    if len(ses.split()) < MIN_KELIME or _yorumcu._turkce_kalan(ses, set()) or any(d in ses.lower() for d in DURAGAN) \
            or any(d in gozlem for d in GOZLEM_DURAGAN):
        return None
    return {"ne_tr": str(ham.get("ne_tr") or "").strip(), "gozlem": str(ham.get("gozlem") or "").strip()[:200],
            "ses": ses if SFX_ETIKET in ses else f"{ses}. {SFX_ETIKET}"}


def olaylari_cikar(film, klipler, hareket, gonder=None):
    """{take: {shot, sure, pencereler, olaylar:[{bas,bit,ne_tr,ses,gozlem}], hata?}}. `hareket`: hareket.json icerigi
    ({take: {egri, analiz_fps}}). Bir pencerede ya da takede hata olursa o kisim bos kalir, digerleri etkilenmez."""
    film = Path(film)
    if gonder is None:
        import mlx_medya
        model = mlx_medya.model_sec("vision")
        gonder = lambda g: _yorumcu._post("/v1/chat/completions", g)  # noqa: E731
    else:
        model = "test"
    veri = {}
    for k in klipler:
        take = k["take"]
        if take in veri:
            continue
        kayit = {"shot": k["shot"], "sure": 0.0, "pencereler": [], "olaylar": []}
        veri[take] = kayit
        eg = hareket.get(take) or {}
        if not eg.get("egri"):
            kayit["hata"] = "hareket analizi yok (dinamik hareket)"
            continue
        fps = eg.get("analiz_fps") or 12
        kayit["sure"] = round(len(eg["egri"]) / fps, 3)
        kayit["pencereler"] = hareket_pencereleri(eg["egri"], fps)
        for bas, bit in kayit["pencereler"]:
            try:
                kare_listesi = kareler(film / take, bas, bit)
                if not kare_listesi:
                    continue
                yanit = gonder(_govde(kare_listesi, bas, bit, model))
                olay = temizle(json.loads(yanit["choices"][0]["message"]["content"]))
            except (urllib.error.URLError, OSError, KeyError, IndexError, TypeError, ValueError) as e:
                kayit["hata"] = f"{type(e).__name__}: {str(e)[:120]}"
                continue
            if olay:
                kayit["olaylar"].append({"bas": bas, "bit": bit, **olay})
    return veri


def efekt_ogeleri(veri):
    """olaylar -> sound.json ogeleri (kaynak='olay'): sure olay suresi kadar, yerlesim kurguda klibe gore hesaplanir."""
    items = []
    for take, kayit in veri.items():
        for o in kayit.get("olaylar") or []:
            iid = f"olay{len(items) + 1:02d}"
            items.append({"id": iid, "tur": "efekt", "prompt": o["ses"], "sure": round(min(MAKS_EFEKT_SN, o["bit"] - o["bas"]), 3),
                          "seed": 42, "out": f"06_ses/sfx/{iid}.wav", "rol": "effects", "yerlesim": [], "gain_db": -6.0,
                          "not_tr": o["ne_tr"], "kaynak": "olay",
                          "olay": {"take": take, "shot": kayit["shot"], "bas": o["bas"], "bit": o["bit"]}})
    return items

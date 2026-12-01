"""Plan gecislerinde kamera/aci atlamasi: kare benzerligiyle eslesen kesme (N'in sonu) ve giris (N+1'in basi).

Her plan ayri keyframe'den uretildigi icin bir planin son karesi sonrakinin ilk karesine benzemeyebilir.
Kareler 64x36 gri olcege indirilip ortalama kare farki (0 aynisi, 1 zit) ile karsilastirilir.
Iyi gecisler ~0.0001, sert bir aci atlamasi ~0.02 ve ustu olculdu (v03, 27.11.2026).
"""
from pathlib import Path

import numpy as np

KUCUK = (64, 36)
ESIK_UYUM = 0.003          # bunun altindaki gecis kesintisiz sayilir
ESIK_IYILESME = 0.7        # yeni skor eskisinin %70'inin altinda degilse kesme degistirilmez
MIN_KALAN_SN = 1.0         # eslestirme klibi bundan kisa birakmaz
ARAMA_ORAN = 0.5           # sonraki klibin ilk yarisinda giris aranir


def kucuk_kareler(video):
    """Videonun tum karelerini 64x36 gri float32 (0..1) listesi olarak okur."""
    import cv2
    cap = cv2.VideoCapture(str(video))
    kareler = []
    while True:
        ok, kare = cap.read()
        if not ok:
            break
        gri = cv2.cvtColor(kare, cv2.COLOR_BGR2GRAY)
        kareler.append(cv2.resize(gri, KUCUK, interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0)
    cap.release()
    return kareler


def _mse_matrisi(a, b):
    x = np.stack(a).reshape(len(a), -1)
    y = np.stack(b).reshape(len(b), -1)
    n = x.shape[1]
    return ((x * x).sum(1)[:, None] + (y * y).sum(1)[None, :] - 2 * x @ y.T) / n


def en_iyi_gecis(a, b, fps, min_kalan_sn=MIN_KALAN_SN, arama_oran=ARAMA_ORAN):
    """A klibinin son kisminda kesme ve B klibinin ilk yarisinda giris icin en dusuk kare farkini bulur.
    Donus: cikis (A'da son kare+1), giris (B'de ilk kare), skor, onceki_skor (A son kare - B ilk kare)."""
    lo = min(len(a) - 1, max(0, round(min_kalan_sn * fps)))
    hb = max(1, int(len(b) * arama_oran))
    m = _mse_matrisi(a[lo:], b[:hb])
    i, j = np.unravel_index(int(np.argmin(m)), m.shape)
    onceki = float(np.mean((a[-1] - b[0]) ** 2))
    return {"cikis": int(lo + i + 1), "giris": int(j), "skor": float(max(m[i, j], 0.0)), "onceki_skor": onceki}


def karar(s, n_a):
    """Bulunan eslesmeyi uygulayip uygulamamaya karar verir. sert: uygulandiktan sonra da gecis gorunur kalir."""
    if s["onceki_skor"] <= ESIK_UYUM:
        return {**s, "uygulandi": False, "sert": False}
    iyilesti = s["skor"] < s["onceki_skor"] * ESIK_IYILESME and (s["cikis"] < n_a or s["giris"] > 0)
    return {**s, "uygulandi": bool(iyilesti), "sert": (s["skor"] if iyilesti else s["onceki_skor"]) > ESIK_UYUM}


def planla_ve_uygula(film, klipler, fps, elle=None):
    """klipler: [{shot, take, giris?, cikis?}] (take filme gore yol). Ardisik her cift icin eslesen kesme/giris bulunur,
    iyilesenler klibin giris/cikis karesine yazilir (yeni liste doner). Rapor: gecis basina bir kayit.
    `elle`: {hedef_shot_id: "kesme"|"dissolve"}: yonetmenin plan basina ACIK gecis tercihi. Bu ciftte eslestirme yapilmaz,
    klipler kirpilmaz (sure korunur); rapor kaydi `elle` alanini tasir."""
    film = Path(film)
    elle = elle or {}
    onbellek = {}

    def kareler(i):
        if i not in onbellek:
            onbellek[i] = kucuk_kareler(film / klipler[i]["take"])
        return onbellek[i]

    yeni = [dict(k) for k in klipler]
    rapor = []
    for i in range(len(yeni) - 1):
        if elle.get(yeni[i + 1]["shot"]):
            # Acik tercihte kare eslestirmesi OLCULMEZ: olculmeyen alanlar sahte 0 degil null (None) yazilir.
            rapor.append({"kimden": yeni[i]["shot"], "kime": yeni[i + 1]["shot"], "onceki_skor": None, "skor": None,
                          "uygulandi": False, "sert": False, "kesme_kare": None, "giris_kare": None,
                          "elle": elle[yeni[i + 1]["shot"]]})
            continue
        g_a = int(yeni[i].get("giris", 0))
        ka, kb = kareler(i), kareler(i + 1)
        a = ka[g_a:int(yeni[i].get("cikis", len(ka)))]
        b = kb
        if not a or not b:
            continue
        s = karar(en_iyi_gecis(a, b, fps), len(a))
        if s["uygulandi"]:
            yeni[i]["giris"], yeni[i]["cikis"] = g_a, g_a + s["cikis"]
            yeni[i + 1]["giris"] = s["giris"]
        rapor.append({"kimden": yeni[i]["shot"], "kime": yeni[i + 1]["shot"], "onceki_skor": round(s["onceki_skor"], 4),
                      "skor": round(s["skor"], 4), "uygulandi": s["uygulandi"], "sert": s["sert"],
                      "kesme_kare": s["cikis"], "giris_kare": s["giris"]})
    return yeni, rapor

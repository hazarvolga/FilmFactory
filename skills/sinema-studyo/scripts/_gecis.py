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


def planla_ve_uygula(film, klipler, fps):
    """klipler: [{shot, take, giris?, cikis?}] (take filme gore yol). Ardisik her cift icin eslesen kesme/giris bulunur,
    iyilesenler klibin giris/cikis karesine yazilir (yeni liste doner). Rapor: gecis basina bir kayit."""
    film = Path(film)
    kareler = [kucuk_kareler(film / k["take"]) for k in klipler]
    yeni = [dict(k) for k in klipler]
    rapor = []
    for i in range(len(yeni) - 1):
        g_a = int(yeni[i].get("giris", 0))
        a = kareler[i][g_a:int(yeni[i].get("cikis", len(kareler[i])))]
        b = kareler[i + 1]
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

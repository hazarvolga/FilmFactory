"""Efekt ve ortam yerlesimlerini bir zaman cizelgesinden digerine tasir (plan suresi -> gercek take suresi, duz kurgu -> ritim)."""


def ses_yeniden_yerlestir(ses, eski_sureler, yeni_sureler, tepeler=None):
    """Efekt ve ortam yerlesimlerini (`at`) kisaltilmis kurguya tasir: her ses, bagli oldugu klibin icindeki
    oransal konumunu korur. Muzik dokunulmaz. `tepeler` (klip basina klip icindeki goreli saniye ya da None) verilirse,
    klipte TEK efekt varsa o efekt hareketin tepe animdan 0.15 sn once baslar (ortam ve cok efekt oransal kalir). Eski toplamin disindakiler dusurulur, sureler yeni toplama kirpilir."""
    eski_bas, yeni_bas, t_eski, t_yeni = [], [], 0.0, 0.0
    for e, y in zip(eski_sureler, yeni_sureler):
        eski_bas.append(t_eski)
        yeni_bas.append(t_yeni)
        t_eski += e
        t_yeni += y
    tepeler = tepeler or [None] * len(eski_sureler)
    efekt_sayisi = {}
    for it in ses:
        at = float(it.get("at") or 0.0)
        if it.get("rol") == "effects" and at < t_eski:
            i = max(j for j in range(len(eski_bas)) if eski_bas[j] <= at)
            efekt_sayisi[i] = efekt_sayisi.get(i, 0) + 1
    sonuc = []
    for it in ses:
        if it.get("rol") == "music":
            sonuc.append(it)
            continue
        at = float(it.get("at") or 0.0)
        if at >= t_eski:
            continue
        i = max(j for j in range(len(eski_bas)) if eski_bas[j] <= at)
        oran = (at - eski_bas[i]) / eski_sureler[i] if eski_sureler[i] else 0.0
        yeni_at = round(yeni_bas[i] + oran * yeni_sureler[i], 3)
        if it.get("rol") == "effects" and efekt_sayisi.get(i) == 1 and tepeler[i] is not None:
            yeni_at = round(yeni_bas[i] + max(0.0, tepeler[i] - 0.15), 3)
        yeni = {**it, "at": yeni_at}
        if it.get("sure") is not None:
            yeni["sure"] = round(min(float(it["sure"]), t_yeni - yeni_at), 3)
        sonuc.append(yeni)
    return sonuc


def hareket_tepesi(egri, analiz_fps, giris_sn, cikis_sn):
    """Klibin tutulan araligindaki [giris_sn, cikis_sn) en hareketli an; araligin basina gore saniye. Duz egri: None."""
    adaylar = [(v, i) for i, v in enumerate(egri) if giris_sn <= i / analiz_fps < cikis_sn]
    if not adaylar:
        return None
    v, i = max(adaylar)
    return round(i / analiz_fps - giris_sn, 6) if v > 0 else None


def belirgin_tepe(egri, analiz_fps, giris_sn, cikis_sn, kenar_sn=0.5, en_az_oran=2.0, en_az_pencere_sn=2.0):
    """`hareket_tepesi` ama yalniz GERCEK bir darbe/tepe icin: tepe pencere ortalamasinin en az `en_az_oran` kati olmali ve
    pencere kenarlarindan en az `kenar_sn` uzakta olmali. Surekli kamera hareketinde (rampa, baslangicta ya da sonda en yuksek
    hiz) tepe yoktur: None doner, efektler oransal konumda kalir (kesmenin yanina kumelenmez). Kisa pencerede (< en_az_pencere_sn)
    eski davranis korunur."""
    tepe = hareket_tepesi(egri, analiz_fps, giris_sn, cikis_sn)
    if tepe is None:
        return None
    pencere = cikis_sn - giris_sn
    if pencere < en_az_pencere_sn:
        return tepe
    degerler = [v for i, v in enumerate(egri) if giris_sn <= i / analiz_fps < cikis_sn]
    ort = sum(degerler) / len(degerler) if degerler else 0.0
    if ort <= 0 or max(degerler) < en_az_oran * ort:
        return None
    if tepe < kenar_sn or pencere - tepe < kenar_sn:
        return None
    return tepe


def olay_yeniden_yerlestir(ses, harita, min_sn=0.3):
    """Goruntu olayina bagli efektleri (ses ogesinde `olay`: take, bas, bit) yeni kliplere tasir. harita: {take: (kurgudaki
    baslangic, klipten tutulan baslangic_sn, tutulan bitis_sn)}. Olay tutulan aralikla kesisir; baslangic kesildiyse `trim`."""
    sonuc = []
    for it in ses:
        o = it.get("olay") or {}
        if o.get("take") not in harita:
            continue
        t0, g, c = harita[o["take"]]
        bas, bit = max(o["bas"], g), min(o["bit"], c)
        if bit - bas < min_sn:
            continue
        yeni = {k: v for k, v in it.items() if k != "trim"}
        yeni.update({"at": round(t0 + (bas - g), 3), "sure": round(bit - bas, 3)})
        if bas > o["bas"]:
            yeni["trim"] = round(bas - o["bas"], 3)
        sonuc.append(yeni)
    return sonuc

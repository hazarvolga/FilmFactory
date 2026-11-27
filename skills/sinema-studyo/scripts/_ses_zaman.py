"""Efekt ve ortam yerlesimlerini bir zaman cizelgesinden digerine tasir (plan suresi -> gercek take suresi, duz kurgu -> ritim)."""


def ses_yeniden_yerlestir(ses, eski_sureler, yeni_sureler):
    """Efekt ve ortam yerlesimlerini (`at`) kisaltilmis kurguya tasir: her ses, bagli oldugu klibin icindeki
    oransal konumunu korur. Muzik dokunulmaz. Eski toplamin disindakiler dusurulur, sureler yeni toplama kirpilir."""
    eski_bas, yeni_bas, t_eski, t_yeni = [], [], 0.0, 0.0
    for e, y in zip(eski_sureler, yeni_sureler):
        eski_bas.append(t_eski)
        yeni_bas.append(t_yeni)
        t_eski += e
        t_yeni += y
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
        yeni = {**it, "at": yeni_at}
        if it.get("sure") is not None:
            yeni["sure"] = round(min(float(it["sure"]), t_yeni - yeni_at), 3)
        sonuc.append(yeni)
    return sonuc

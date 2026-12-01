#!/usr/bin/env python3
"""Gecise duyarli ses yerlesimi (saf Python, dosya/ffmpeg yok).

1. Dissolve ust uste binmesi: kurgu (`kurgu_cikar.rough_cmd`) dissolve'da sonraki klibi `gecis_sn` kadar onceye ceker; efektler
   ise art arda (ortusmesiz) zaman cizelgesinde hesaplanir. Duzeltilmezse kesmeden sonraki sesler goruntuden `gecis_sn` gec kalir.
2. Ses koprusu (J-cut): kesmeden sonra gelen ilk efekt, kesmeye `KOPRU_SN` kadar onden ve yumusak girisle baslar: ses goruntuyu onceler.
Yalniz `kaynak == "otomatik"` efektlere dokunulur; muzik, ortam ve yonetmenin elle yerlestirdigi ses aynen kalir.
"""
import re

KOPRU_SN = 0.25          # kesmeden sonraki ilk efekt bu kadar onden baslar
KOPRU_PENCERE_SN = 1.0   # klip basindan bu kadar sonrasina kadar baslayan efekt "kesmeyi izleyen" sayilir
KOPRU_FADE_IN = 0.3      # kopru efektinin giris yumusamasi (sn)
SESSIZLIK_ESIK_DB = -50
BAS_KIRPMA_ALT, BAS_KIRPMA_UST = 0.15, 2.5   # bu aralikta olmayan bas sessizligi kirpilmaz (sessiz dosya/uzun kasitli bosluk)


def klip_baslari(sureler, klipler, fps):
    """kurgu_cikar.rough_cmd ile AYNI kural: dissolve/fade bindirmesi `gecis_sn`, min(onceki toplam, klip)*0.4 ile sinirli,
    bir kareden kisaysa yok. Dondurur: (klip_baslari_sn, bindirmeler_sn) (bindirme[i]: i. kliple onceki arasi)."""
    bas, bindirme = [0.0], [0.0]
    t_cur = float(sureler[0]) if sureler else 0.0
    for i in range(1, len(sureler)):
        k = klipler[i] if i < len(klipler) else {}
        g = float(k.get("gecis_sn") or 0.0) if k.get("gecis") in ("dissolve", "fade") else 0.0
        g = min(g, max(0.0, min(t_cur, float(sureler[i])) * 0.4))
        if g < 1.0 / fps:
            g = 0.0
        bas.append(round(t_cur - g, 6))
        bindirme.append(round(g, 6))
        t_cur = t_cur + float(sureler[i]) - g
    return bas, bindirme


def _otomatik_efekt(s):
    return s.get("kaynak") == "otomatik" and s.get("rol") == "effects"


def hizala(ses, klipler, sureler, fps, kopru_sn=KOPRU_SN):
    """Ses seritlerini YENI listeyle doner (girdi degismez): dissolve bindirmesi duzeltmesi + kesme koprusu."""
    sonuc = [dict(s) for s in ses]
    if len(sureler) < 2:
        return sonuc
    bas, bindirme = klip_baslari(sureler, klipler, fps)
    ortusmesiz, toplam = [], 0.0                              # her sinirin ORTUSMESIZ zaman cizelgesindeki konumu
    for d in sureler[:-1]:
        toplam += float(d)
        ortusmesiz.append(toplam)
    for s in sonuc:
        if _otomatik_efekt(s):
            kayma = sum(bindirme[j + 1] for j, p in enumerate(ortusmesiz) if p <= float(s["at"]) + 1e-6)
            s["at"] = round(float(s["at"]) - kayma, 3)
    if kopru_sn <= 0:
        return sonuc
    for j in range(1, len(sureler)):
        aday = [s for s in sonuc if _otomatik_efekt(s) and not s.get("kopru")
                and bas[j] - 0.05 <= float(s["at"]) <= bas[j] + KOPRU_PENCERE_SN]
        if not aday:
            continue
        s = min(aday, key=lambda x: float(x["at"]))
        yeni_at = max(0.0, float(s["at"]) - kopru_sn)
        kayma = float(s["at"]) - yeni_at
        s["at"] = round(yeni_at, 3)
        if s.get("sure"):
            s["sure"] = round(float(s["sure"]) + kayma, 3)
        s["fade_in"] = max(float(s.get("fade_in") or 0.0), KOPRU_FADE_IN)
        s["kopru"] = True
    return sonuc


def sessizlik_bitisi(ffmpeg_ciktisi):
    """ffmpeg silencedetect ciktisindan DOSYA BASINDAKI sessizligin bitisi (sn); basta sessizlik yoksa None."""
    baslangic = re.search(r"silence_start:\s*(-?[\d.]+)", ffmpeg_ciktisi or "")
    if not baslangic or float(baslangic.group(1)) > 0.01:
        return None
    bitis = re.search(r"silence_end:\s*([\d.]+)", ffmpeg_ciktisi)
    return float(bitis.group(1)) if bitis else None


def bas_kirpma_sn(sessizlik_sn):
    """Muzik basindaki sessizlik icin `trim` (sn): biraz pay birakir (-0.05 sn). Aralik disinda ise None."""
    if sessizlik_sn is None or not (BAS_KIRPMA_ALT <= sessizlik_sn <= BAS_KIRPMA_UST):
        return None
    return round(sessizlik_sn - 0.05, 2)

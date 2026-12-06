"""Karar kuyrugu: omurga durumu + pilot kaydi -> pilotun sonraki eylemi. Saf fonksiyonlar, dosya/I-O yok."""
from _adim_durumu import URETILMIS

# Otomatik kipte de yonetmene sorulan kararlar: adim id -> karar turu
OTOMATIK_KARARLAR = {"sinopsis": "sinopsis", "k3": "master_teslim"}
# Yonetmen kipinde (ya da 'sor' listesinde) uretim bitince secim isteyen adimlar
SECIM_ADIMLARI = ("look_oneri", "keyframes", "cekim", "dailies")


def karar_noktalari(tan, kip, sor):
    """adim id -> karar turu. Otomatik: sabit kararlar + 'sor' listesi. Diger/eksik kip: yonetmen gibi guvenli durur."""
    noktalar = {**OTOMATIK_KARARLAR, **{a: a for a in sor}}
    if kip != "otomatik":
        noktalar.update({a: a for a in SECIM_ADIMLARI})
        noktalar.update({a["id"]: a["id"] for a in tan["adimlar"] if a.get("onay") == "yonetmen"})
    return noktalar


def _eylem(tur, adim=None, karar=None, neden=""):
    return {"tur": tur, "adim": adim, "karar": karar, "neden": neden}


def _karar_bekliyor_mu(adim, durum, noktalar):
    """Karar noktasi: onay bekleyen adim ya da uretimi bitmis secim adimi."""
    if adim not in noktalar:
        return False
    return durum == "onay_bekliyor" or (adim in SECIM_ADIMLARI and durum in URETILMIS)


def sonraki_eylem(omurga, pilot, tan):
    """Kurallar sirayla: duraklatildi, (siradakiye kadar olan) hata, bitti, teslim secimi, karar noktasi, oto karar, calistir."""
    if pilot.get("durum") == "duraklatildi":
        return _eylem("bekle", neden="Pilot duraklatıldı.")
    adimlar = omurga.get("adimlar") or []
    siradaki = omurga.get("siradaki")
    ids = [a.get("id") for a in adimlar]
    sinir = (ids.index(siradaki) + 1) if siradaki in ids else len(adimlar)
    # Ust adim bekliyor/onay_bekliyor iken asagi-akistaki bayat/sira_disi 'kaldi' pilotu ASLA kilitlemez.
    kalan = next((a for a in adimlar[:sinir] if a.get("durum") == "kaldi"), None)
    if kalan:
        return _eylem("hata", kalan["id"], neden=kalan.get("neden") or "")
    if siradaki is None and omurga.get("bitti"):
        return _eylem("bitti", neden="Tüm adımlar tamam.")
    if siradaki == "k3" and not pilot.get("teslim"):
        return _eylem("karar_bekle", siradaki, "master_teslim", "Master teslim biçimi seçilmedi.")
    durum = next((a.get("durum") for a in omurga.get("adimlar") or [] if a["id"] == siradaki), None)
    kip = omurga.get("kip")
    noktalar = karar_noktalari(tan, kip, pilot.get("sor") or [])
    if kip == "otomatik" and "k3" not in (pilot.get("sor") or []):
        noktalar.pop("k3", None)  # teslim biçimi seçildi (kural 4 geçti); otomatik kipte k3 onayını pilot verir
    if _karar_bekliyor_mu(siradaki, durum, noktalar):
        return _eylem("karar_bekle", siradaki, noktalar[siradaki], "Yönetmen kararı bekleniyor.")
    if durum == "bayat" and any(a.get("id") == siradaki and a.get("tur") == "karar" for a in tan.get("adimlar") or []):
        return _eylem("karar_bekle", siradaki, siradaki, "Girdiler değiştiği için yeniden onay bekleniyor.")
    if durum == "onay_bekliyor":
        if kip != "otomatik":
            return _eylem("karar_bekle", siradaki, siradaki, "Yönetmen kararı bekleniyor.")
        return _eylem("oto_karar", siradaki, neden="Pilot ön-onayı verir.")
    return _eylem("calistir", siradaki)

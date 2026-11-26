#!/usr/bin/env python3
"""Yorumlayici degerlendirmesi (olagan test kosusuna girmez; dosya adi test_ ile baslamaz).

Gercek MLX-Serve cagrisi yapar: 19 plan cumlesi icin tur ve sert kontrolleri olcer.
Kullanim: python tests/eval_niyet.py [model]. Esik: tur >= 17/19, sert kontrol >= 8/9; altinda cikis 1.
Sert kontrol `iki_kare` tarif defterinden (`_tarif.tarif(plan_turu)["iki_kare"]`), `_bas_icerir` baslangic
alanindan okunur. Bitince modeli bosaltir.
"""
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

import _tarif  # noqa: E402
import _yorumcu  # noqa: E402

TUR_ESIGI = 17
SERT_ESIGI = 8
# Ingilizce alan esigi: Turkce harfli `en` karti yorumla zaten reddeder (HATA satiri); burada reddedilmeden
# gecen kart sayisi olculur. Harfsiz Turkce sozcukleri (fincan, cam) yakalamak icin satirdaki en.ozne/eylem gozle okunur.
EN_ESIGI = 19

# (kimlik, yonetmenin cumlesi, kabul edilen turler, sert kontroller) -- beklenenler sonuclardan ONCE yazildi
TURLER = {"duragan", "takip", "yaklasma", "acilis", "darbe", "zirve", "kalabalik"}
PLANLAR = [
    ("sc01_sh01", "1670 Galata ve Haliç Dolunayı: Kara fırtına bulutları arasından sızan gümüş dolunay altında Galata Kulesi ve Osmanlı silüeti.", {"duragan"}, {"iki_kare": False}),
    ("sc01_sh02", "Deli Marangoz'un Gece Yürüyüşü: Islak Galata taş sokaklarında yalınayak, yırtık kara abasıyla sisten süzülen Deli Marangoz (arkadan takip).", {"takip"}, {}),
    ("sc01_sh03", "58 Toplu Kara Kalyon AMAT: Kasımpaşa tersane rıhtımında gece yarısı sise gömülü dev ziftli meşe savaş kalyonu.", {"duragan"}, {"iki_kare": False}),
    ("sc01_sh04", "Kırbaç Süleyman Reis'in Gemiye Binişi: İskele tahtasından kararlı ve gergin adımlarla karanlık güverteye çıkış.", {"takip", "acilis"}, {}),
    ("sc02_sh01", "Kaptan Diyavol Paşa ve Harita: Gerçek alevli çok loş gaz lambası altında solgun kaptanın parşömen haritada karanlık rotayı çizmesi.", {"duragan", "yaklasma"}, {}),
    ("sc02_sh02", "15 Dakikalık Kum Saati: Kaptan kamarasında dökülen altın kum taneleri ve yaklaşan kaderin ritmi.", {"duragan", "yaklasma"}, {}),
    ("sc02_sh03", "Direğe Çivilenen Kara Sancak: Kalın siyah dövme demir çivinin çekiç darbeleriyle ana direğe ve kara sancağa çakılması (geri dönüşsüzlük anı).", {"darbe"}, {"kesilemez": True, "iki_kare": True}),
    ("sc02_sh04", "Yasaklı Altın Varaklı Kitap: Süleyman Reis'in ellerinin mum ışığında yasaklı kitabın ağır parşömen sayfasını çevirmesi.", {"duragan", "yaklasma"}, {}),
    ("sc02_sh05", "Kutu/Örtü Ardından Bakan Tekinsiz Gözler: Zifiri karanlık yarığın içinden doğrudan izleyiciye hinlik ve sırla bakan gölgeli figürün gözlerine doğru kamera yaklaşımı.", {"yaklasma"}, {}),
    ("sc03_sh01", "Sis Duvarından Çıkan Hayalet Kalyon: Beyaz deniz sisi duvarının derinliklerinden yavaşça yarılarak beliren dev altın aslan pruvalı hayalet gemi.", {"acilis"}, {"iki_kare": True}),
    ("sc03_sh01b", "Tavlon Top Güvertesi ve Yanan Fitiller: karanlık dumanlı alt güvertede bronz toplar başında kor gibi parlayan top fitilleri.", {"kalabalik", "zirve", "duragan"}, {}),
    ("sc03_sh02", "Halatta Koşan Kara Fareler: Islak palamar halatı boyunca sise doğru kaçışan veba/felaket habercisi fareler.", {"takip", "kalabalik"}, {}),
    ("sc03_sh03", "Fırtınadaki Görkemli AMAT: kusursuz oranlı 58 toplu kara kalyonun dev Akdeniz dalgaları ve mavi şimşekler altında mücadelesi.", set(TURLER), {}),
    ("sc03_sh04", "Denizde Yanan Kalyon: Gece karanlığında kara dalgalar üzerinde alevlere teslim olan dev ahşap gemi.", {"duragan", "zirve"}, {}),
    ("sc03_sh05", "Karanlık Ambarda Mumlu Süleyman Reis: Çok loş boş ambarda tek mum aleviyle aşağı/yan tarafa dehşetle bakan üç çeyrek profil.", {"duragan", "yaklasma"}, {}),
    ("sc03_sh06", "Pirinç Boruyu Kaldıran Miço Silüeti: Alacakaranlık sisinde kıyamet borusunu dudağına götüren genç çocuk profili.", {"duragan", "yaklasma"}, {}),
    ("sc04_sh01", "AMAT Pruvasının Kameraya Hücumu: Alevler ve dalgalar arasından kamerayı yutan kara pruva, keskin siyaha kesme.", {"zirve"}, {"kesilemez": True}),
    ("sohbet_A", "Rıhtımda yürüyen bir adamın ayaklarından başlayalım çekime, sonra yüzüne ve arkasındaki gemiye çıkalım.", {"acilis"}, {"iki_kare": True, "_bas_icerir": ["ayak", "çizme", "cizme", "bot"]}),
    ("sohbet_B", "Savaş sekansının sonunda en öndeki top ateşlensin, o patlama anı sekansın en önemli yeri.", {"zirve"}, {"kesilemez": True}),
]


def _sert_gecti(alan, beklenen, kart):
    if alan == "_bas_icerir":
        return any(k in kart["baslangic"].lower() for k in beklenen)
    if alan == "iki_kare":
        return _tarif.tarif(kart["plan_turu"])["iki_kare"] == beklenen
    return kart[alan] == beklenen


def _degerlendir(model):
    tur_ok = sert_ok = sert_n = en_ok = 0
    for kimlik, cumle, turler, sert in PLANLAR:
        bas = time.time()

        def gonder(govde):
            return _yorumcu._post("/v1/chat/completions", {**govde, "model": model})

        try:
            kart = _yorumcu.yorumla(cumle, gonder=gonder)
        except _yorumcu.YorumHatasi as e:
            print(f"{kimlik}: HATA {e}")
            sert_n += len(sert)
            continue
        en_ok += 1
        tur_gecti = kart["plan_turu"] in turler
        tur_ok += tur_gecti
        hatalar = [a for a, b in sert.items() if not _sert_gecti(a, b, kart)]
        sert_n += len(sert)
        sert_ok += len(sert) - len(hatalar)
        print(f"{kimlik:11} {time.time() - bas:5.1f}s {'OK ' if tur_gecti else 'TUR'} {kart['plan_turu']:9} "
              f"kes={int(kart['kesilemez'])} {'!' + ','.join(hatalar) if hatalar else ''}"
              f"  en: {kart['en']['ozne']} / {kart['en']['eylem']}")
    return tur_ok, sert_ok, sert_n, en_ok


def main():
    model = sys.argv[1] if len(sys.argv) > 1 else _yorumcu._model()
    try:
        tur_ok, sert_ok, sert_n, en_ok = _degerlendir(model)
    finally:
        _yorumcu.bosalt(model)
    print(f"\n{model}: tur {tur_ok}/{len(PLANLAR)}, sert kontrol {sert_ok}/{sert_n}, ingilizce {en_ok}/{len(PLANLAR)}")
    return 0 if tur_ok >= TUR_ESIGI and sert_ok >= SERT_ESIGI and en_ok >= EN_ESIGI else 1


if __name__ == "__main__":
    sys.exit(main())

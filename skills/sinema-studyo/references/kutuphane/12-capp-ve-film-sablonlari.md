# 📋 CAPP & Sinema Üretim Şablonları Kütüphanesi

> **Kaynak**: Cinematic AI Production Pipeline (CAPP) Skill + NoFilmSchool 99 Free Templates + Endüstriyel Filmcilik Pratikleri

---

## 1. Film DNA Şablonu (Film DNA Template)

Her sinema projesinin ve AI üretiminin anayasası niteliğindeki çekirdek dokümandır:

```markdown
# 🧬 FILM DNA: [PROJE ADI]

## 1. Çekirdek Bilgiler (Core Metadata)
- **Logline**: [1-2 cümlelik dramatik özet: Karakter + Çatışma + Tehdit]
- **Tema**: [Merkezi felsefi/duygusal soru ve önerme]
- **Tür / Alt Tür**: [örn. Sci-Fi Neo-Noir, Psikolojik Gerilim]
- **Hedef Süre / Format**: [örn. 15 dk Kısa Film / 90 dk Uzun Metraj / 2.39:1 Anamorphic]
- **Yönetmen Referansları**: [örn. Denis Villeneuve atmosferi + Fincher kamera disiplini]

## 2. Görsel Kurallar (Visual Mandates)
- **Aspect Ratio**: [16:9 (1.78:1) / DCI 1.85:1 / Scope 2.39:1]
- **Kamera & Lens Dili**: [Sensör formatı, lens türü örn. ARRI ALEXA 35 + Anamorphic 40mm]
- **Renk Paleti**: [Baskın tonlar, vurgu renkleri, ACES ODT hedefi]
- **Işıklandırma Felsefesi**: [örn. Low-key chiaroscuro, 8:1 kontrast oranı, pratik ışıklar]
- **Kamera Hareketi Kısıtları**: [örn. Asla el kamerası yok / Sadece pürüzsüz dolly ve sabit]

## 3. Ses & İşitsel Dünya (Auditory World)
- **Müzik Tarzı & Enstrümantasyon**: [örn. Sub-bass drone'lar, yaylılar, analog synthesizer]
- **Ses Tasarımı Felsefesi**: [örn. Minimalist, diegetik detaylar ön planda, geniş dinamik alan]
- **Loudness Standardı**: [EBU R128 (-23 LUFS) / YouTube (-14 LUFS) / Netflix (-27 LKFS)]

## 4. Negatif Kısıtlar (Negative Directives / Anti-Patterns)
- [ ] Asla parlak pastel renkler kullanılmayacak
- [ ] Asla ani zoom (crash zoom) yapılmayacak
- [ ] Asla jenerik müzik ve melodramatik piyano olmayacak
```

---

## 2. Karakter İncili Şablonu (Character Bible Template)

AI süreklilik kilitleri (Continuity Locks) için tam standart:

```markdown
# 👤 KARAKTER İNCİLİ: [KARAKTER ADI]

## 1. Fiziksel Özellikler (Physical Lock)
- **Yaş / Etnisite**: [örn. 38 yaşında, Kuzey Avrupa / Akdeniz kökenli]
- **Yüz & Saç**: [Belirgin yüz kemikleri, kırlaşmış kısa dağınık saç, 3 günlük kirli sakal]
- **Göz & Bakış**: [Koyu kahverengi yorgun gözler, belirgin göz altı torbaları]
- **Ayırt Edici İşaretler**: [Sol kaş üzerinde 2 cm yara izi, boyunda ufak dövme]
- **Beden Dili**: [Hafif öne eğik, tetikte ve ekonomik hareket eden duruş]

## 2. Gardırop & Kostüm (Wardrobe Lock)
- **Ana Kostüm (Sequence A)**: [Yıpranmış koyu gri yün palto, siyah boğazlı kazak, koyu kot]
- **Aksesuarlar**: [Eski gümüş kol saati, deri eldiven]

## 3. Karakter Prompt Kilidi (AI Generation Lock String)
> "A 38-year-old weathered male detective, sharp angular cheekbones, short salt-and-pepper messy hair, 3-day stubble, subtle scar above left eyebrow, wearing a charcoal wool trench coat and black turtleneck, tired intense brown eyes, consistent character identity"
```

---

## 3. Mekan İncili Şablonu (Location Bible Template)

```markdown
# 🏛️ MEKAN İNCİLİ: [MEKAN KODU / ADI]

## 1. Mekan Parametreleri (Spatial Parameters)
- **Mekan Türü**: [İç Mekan / Dış Mekan / Sanal Set (LED Volume)]
- **Mimari Stil**: [Brutalist betonarme / Viktorya dönemi ahşap / Cyberpunk kentsel sokak]
- **Hava Durumu & Zaman**: [Gece yarısı, yoğun sis, yağmur sonrası ıslak zemin]
- **Renk & Doku**: [Ham gri beton, paslı demir trabzanlar, yansıtıcı su birikintileri]

## 2. Işık Kaynakları (Practical & Ambient Lighting)
- **Ana Işık**: [Yüksek pencerelerden vuran soğuk mavi ay ışığı (5600K)]
- **Pratik Işıklar**: [Titreyen sarı tek floresan lamba (3200K), uzaktaki kırmızı çıkış tabelası]

## 3. Mekan Prompt Kilidi (AI Generation Lock String)
> "Rain-soaked deserted industrial warehouse interior, damp reflective concrete floors, high rusted metal catwalks, cold moonlight streaming through broken skylights, single flickering yellow fluorescent practical light, atmospheric heavy haze and floating dust motes"
```

---

## 4. Sahne Çekim Listesi Şablonu (Shot List Template)

| Sahne-Plan | Shot Türü | Kamera Açısı | Lens (mm) | Kamera Hareketi | Işık & Atmosfer | Açıklama & Karakter Eylemi | Ses / Diyalog Notu |
|---|---|---|---|---|---|---|---|
| **01-01** | EWS | Eye Level | 24mm | Yavaş Push-In | Soğuk gece, sis | Şehrin ıslak silüeti görünür. | Uzak tren sesi, rüzgar uğultusu |
| **01-02** | MS | Low Angle | 35mm | Statik Tripod | Yan sarı neon ışığı | Dedektif arabadan iner, yakasını kaldırır. | Araba kapısı kapanma sesi (tok) |
| **01-03** | CU | Dutch Angle | 50mm | Hafif Handheld | Chiaroscuro gölge | Dedektif sigarasını yakar, kibrit alevi yüzünü aydınlatır. | Kibrit çakma sesi (Foley) |
| **01-04** | ECU | High Angle | 85mm Macro | Statik | Sert tepe ışığı | Yere düşen kovan detayı. | Metal çınlama sesi |

---

## 5. Beat Sheet Şablonu (Blake Snyder / Save the Cat Uyarlaması)

```
1. Opening Image (Açılış Görüntüsü)       - %0-1    : Başlangıç dünyasının görsel tonu
2. Theme Stated (Temanın Belirtilmesi)     - %5      : Filmin ana felsefi sorusu
3. Set-Up (Kurulum)                       - %1-10   : Karakterin statükosu ve eksikliği
4. Catalyst (Tetikleyici Olay)             - %10     : Dünyayı değiştiren olay
5. Debate (Tereddüt / Tartışma)           - %10-20  : Karakterin gitme korkusu
6. Break into Two (2. Perdeye Geçiş)      - %20     : Yeni dünyaya adım
7. B Story (B Hikayesi / İlişki)          - %22     : Aşk / mentor / ayna karakter
8. Fun and Games (Vaat Edilen Eğlence)    - %20-50  : Filmin fragman anları
9. Midpoint (Orta Nokta)                  - %50     : Sahte zafer veya sahte yenilgi
10. Bad Guys Close In (Baskının Artması)  - %50-75  : İç ve dış çatışmaların sıkışması
11. All Is Lost (Her Şeyin Kaybı)         - %75     : Ölüm kokusu, mutlak dip
12. Dark Night of the Soul (Ruhun Karanlığı)- %75-80: Karakterin son dersi kavraması
13. Break into Three (3. Perdeye Geçiş)   - %80     : Nihai çözüm fikrinin doğuşu
14. Climax (Doruk Noktası / Final Savaşı) - %80-99  : Eski ve yeni benliğin hesaplaşması
15. Final Image (Kapanış Görüntüsü)       - %100    : Açılışın zıddı, dönüşmüş dünya
```

---

## 6. Üretim Kapısı Değerlendirme Kontrol Listesi (Production Gate Checklist)

```
AŞAMA 1: GELİŞTİRME & SENARYO (Script Gate)
[ ] Film DNA tam olarak dolduruldu mu?
[ ] Beat sheet dramatik yapı kurallarına uygun mu?
[ ] Her sahne bir değer değişimi (Value Change: + to - veya - to +) içeriyor mu?

AŞAMA 2: GÖRSEL KONSEPT & ÖN PRODÜKSİYON (Look Gate)
[ ] Karakter İncili ve kilit promptları hazır mı?
[ ] Mekan İncili hazırlandı mı?
[ ] Shot list hazır ve lens/kamera hareketleri tanımlandı mı?
[ ] Renk paleti ve ACES profili belirlendi mi?

AŞAMA 3: ÜRETİM & ÇEKİM (Production Gate)
[ ] Çekilen veya üretilen tüm klipler Karakter Kilidine uyuyor mu?
[ ] Kamera açıları 180 derece aks kuralını ihlal ediyor mu?
[ ] Room tone her sahne için kaydedildi / arşivlendi mi?

AŞAMA 4: POST-PRODÜKSİYON & KURGU (Editorial Gate)
[ ] Kurgu Walter Murch'ün 6 kriterine göre gözden geçirildi mi?
[ ] ACES renk yönetimi (IDT -> ODT) hatasız bağlandı mı?
[ ] Ses miksajı platform loudness standardına (-23 LUFS / -14 LUFS) oturtuldu mu?
[ ] Teslimat formatı (Master ProRes / H.264 / DCP) doğrulandı mı?
```

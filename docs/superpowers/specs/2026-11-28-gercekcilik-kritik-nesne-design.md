# Tasarım Belgesi: "Gerçekçilik Kritik Nesne" Hattı (kaynaktan referans, yapı kartı, denetim)

**Durum:** Kullanıcı planı 28.11.2026'da onayladı. **Kapsam:** `sinema-studyo` skill + GUI. **Üretim yalnız GUI'den** (kalıcı kural).

## 1. Sorun (Kalyon kabul denemesi, 27.11 gece)
Kullanıcı: "ne tarihsel ne mühendislikle alakası yok", "karikatürize bir cisim", "son kullanıcı her nesne için araştırma mı yapacak?",
"kontrol edemediğim bir üretimin bin manası yok". Kök neden: görsel model (FLUX.2 klein 4B) gemi yapısını bilmiyor; nesne referansı
aynı modelle **sıfırdan** çizildiği için karikatür her kareye kopyalanıyor. Tarif/istem düzeltmesi çözmedi (3 deneme, bkz. ders 20).

## 2. İlkeler
1. **Kaynak > üretim:** gerçekçilik kritik nesnede referans, gerçek bir kaynak görselden **düzenleme** ile türetilir (sıfırdan değil).
2. **Kontrol görünürlüğü:** her otomatik karar (kritik işareti, kaynak seçimi, yapı kartı, denetim sonucu) GUI'de görünür, gerekçeli,
   tek tıkla değiştirilebilir. Tek tuş modunda sistem seçer; yönetmen isterse üzerine yazar (`kaynak: otomatik` → `yonetmen`).
3. **Lisans:** yalnız Public Domain / CC0 / CC BY / CC BY-SA. Her kaynağın başlık, yazar, lisans, sayfa URL'si kaydedilir ve
   lisans raporuna girer. Lisansı doğrulanamayan aday listelenmez.
4. **Dürüst sınır:** yerel küçük modelle (gemma-4 vision, FLUX.2 klein) tarihsel/mühendislik doğruluğu **garanti edilmez**. Sistem
   "kaynağa benzer ve yapı kartına uyar" der, "doğrudur" demez. Kalıcı yol: ölçülü 3B model (ayrı aşama, lisans onayı bekliyor).
5. **Gizlilik:** dış servise (Wikimedia Commons) yalnız nesne sorgusu gider; film adı, kullanıcı bilgisi, brief metni gitmez.

## 3. Veri modeli (continuity.json `objects.<id>`; hepsi isteğe bağlı, eski filmler bozulmaz)
```json
{ "description": "...", "kritik": true, "kritik_neden": "tarihi tasit: gemi", "tur": "tasit",
  "kritik_kaynak": "model|yonetmen",
  "yapi_karti": {"ogeler": [{"ad": "masts", "deger": "three masts, square-rigged"}], "kaynak": "kaynak|model|yonetmen"},
  "kaynak_secili": "01_bible/referans/nesne/galleon__foto__1.jpg", "ref": "..." }
```
Kaynak künyesi görselin yanında `<dosya>.kaynak.json`: `{baslik, sayfa_url, dosya_url, yazar, lisans, lisans_url, sorgu, puan, gerekce, durum}`.

## 4. Bileşenler
| # | Parça | Dosya | Özet |
|---|---|---|---|
| 1 | Kritik işaretleme | `_sureklilik.py` | Öneri şeması nesne başına `kritik` + `tur` + `neden` döner (gemi, araç, yapı, silah, dönem eşyası = kritik). Deterministik tür listesi modeli doğrular: tablet/kalem gibi sıradan nesne kritik sayılmaz. |
| 2 | Kaynak bulma ve eleme | `_kaynak.py` (+ `gorsel kaynak`) | Dil modeli 2-3 İngilizce sorgu → Commons API (`generator=search`, ns=6, `extmetadata`) → lisans süzgeci → 1024 px önizleme indir → gemma-4 vision 0-10 puan + gerekçe (tek nesne, net, gerçek fotoğraf/gravür, tarifle uyum) → en çok 4 aday. |
| 3 | Yapı kartı | `_yapi.py` | Seçili kaynağın başlık/açıklaması + vision gözleminden 4-8 maddelik İngilizce yapı kartı (ör. direk sayısı, güverte düzeni, gövde oranı, dönem işaretleri). Düzenlenebilir; istemlere ve denetime girer. |
| 4 | Referans türetme | `gorsel.py` (`revize --foto`, mevcut) | Seçili kaynaktan düzenleme ile 3 görünüşlü referans; sıfırdan çizim yok. Yan profil önce (taşıt). |
| 5 | Denetim kapısı | `_referans.py` (`gorsel denetle --kart`) | Vision modeli kareyi yapı kartına göre madde madde denetler; tutmazsa 1 yeniden üretim (seed +1), sonra `keyframe_kontrol: gerekli` + neden. |
| 6 | Kamera başa | `gorsel.py` `_kare_uret` | Kadraj/açı/hareket cümlesi istemin başına alınır (şu an "Compose ..." ortasında kayboluyor). |

## 5. Pilot akışı (Durak 1, kritik nesne varsa)
`sureklilik` → (kritik nesne: **kaynak** → seçim `kaynak: otomatik` → **yapı kartı** → türetilmiş **referans** + on-kilit) →
`referanslar` → `keyframes` (kişi kapısı + **nesne denetimi**). Kaynak bulunamazsa (ağ yok, lisans yok, puan < eşik) pilot durmaz:
nesne **sıradan** akışa düşer ve GUI'de "kaynak bulunamadı: fotoğraf ekleyin" uyarısı çıkar.

## 6. GUI
- Nesne kartında **"Gerçekçilik kritik"** rozeti (tür + neden; tıkla: kritik ↔ sıradan).
- **Kaynak adayları:** 3-4 küçük görsel, kaynak/lisans/puan/gerekçe, "Bunu kullan" (yönetmen seçimi) ve kaynak sayfası bağlantısı.
- **Yapı kartı:** madde listesi, satır düzenle/ekle/sil, "Karttan yeniden denetle".
- Keyframe kartında **denetim durumu** (geçti / neden geçmedi).

## 7. Kabul ölçütleri
1. Birim testleri: lisans süzgeci, sorgu üretimi, Commons yanıt ayrıştırma (kayıtlı yanıtlarla, ağsız), puan eşiği, yapı kartı ayrıştırma,
   denetim kararı, kamera istemin başında, eski filmlerin değişmemesi.
2. **Kalyon kabul testi** (kullanıcı hiçbir şey araştırmadan, GUI'den): kaynak adayları geldi, lisans ve gerekçe görünür, yapı kartı
   üretildi, referans karikatür değil, 4 kadraj farklı, denetim sonucu görünür. Sonuç kontakt şeridiyle kullanıcıya gösterilir;
   "doğru mu" kararı kullanıcıdadır.

## 8. Kapsam dışı
Gerçek ölçülü 3B model (GLB/IFC içe aktarma), kaynak görsellerin yerel önbellek paylaşımı, Wikimedia dışı kaynaklar.

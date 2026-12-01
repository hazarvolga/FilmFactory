# Kabul Tablosu: Tek Sayfa Üretim Adımları

Plan: `docs/superpowers/plans/2026-12-01-tek-sayfa-uretim-adimlari.md`
Tur: 01.12.2026, denetleyici (Claude), önizleme `http://localhost:5173` (Vite dev, `/api` → 8742), ayrı arka plan sekmesi, salt okunur. Hiçbir iş başlatılmadı, hiçbir onay verilmedi, hiçbir film dosyası yazılmadı.

Not: canlı 8742 sunucusu bu turda sınanmadı; hâlâ eski `dist` ve eski arka uç kodunu sunuyor.

## 1. Adımların açılması

Yöntem: her filmde menüdeki 16 adım sırayla tıklandı; çalışma alanında görünen içerik uzunluğu, "Yükleniyor" takılması ve hata metni ("Failed to fetch", "TypeError", "yüklenemedi") arandı.

| Film | Açılan adım | Hata metni | Takılı yükleme | Sonuç |
|---|---|---|---|---|
| amat | 16 / 16 | yok | yok | Geçti |
| sessiz-yorunge-silent-orbit | 16 / 16 | yok | yok | Geçti |
| sektor-09 | 16 / 16 | yok | yok | Geçti |
| olmayan film (`demo-10sn`) | yok | "Akış yüklenemedi: Film klasoru bulunamadi" + "Yeniden dene" | yok | Geçti (hata durumu düzgün) |
| ALLPLAN_2027_3D_Prodüksiyon_Paketi | yok | "Gecersiz film kodu" + "Yeniden dene" | yok | Bulgu B2 |

amat filminde üretim adımlarının ilk satırları: Storyboard (17 Plan), Besteci (Cue 1M1), Seslendirme ve -14 LUFS miksi, Çekim ve gece GPU kuyruğu, Dailies (44 take), Kurgu masası, 4K Rec.709 Master, Lisans raporu. Hepsi eski sekmeli çalışma alanındaki ekranların aynısıdır.

## 2. Plan maddeleri

| Madde | Beklenen | Gözlenen | Sonuç |
|---|---|---|---|
| Menü iki fazlı (Hazırlık 8 + Üretim 8) | 16 adım, durum rozetleriyle | 16 adım; rozetler: sizden bekleniyor, sırada, tamam, atlandı, sıradaki, bekliyor | Geçti |
| Üretim ekranları tek sayfada | Sekme değiştirmeden açılır | 8 üretim adımı çalışma alanında açıldı | Geçti |
| Başlık ve alt çubuk 16 adımı sayar | Film bilgisi üst çubukta | Görüldü (önceki turda ölçüldü: satırlar 46/113/41/51/798/56) | Geçti |
| Otomatik pilot çubuğu sayfada | Çubuk görünür, taşma yok | Görünür; pilot başlatılmadı | Geçti (başlatma sınanmadı) |
| Ton ve stil onayını geri al | Düğme var, tıklayınca geri alır | Birim testlerle doğrulandı; canlıda tıklanmadı (onay kaydı değişirdi) | Testle geçti |
| Blender ilk+son kare hata nedeni | Bildirimde neden görünür | Birim testlerle doğrulandı; canlıda iş başlatılmadı | Testle geçti |
| Blender planı için tekil çekim | Prova, onay penceresi, başlat | Kod ve testler `6ad0c15`; canlıda iş başlatılmadı | Testle geçti, inceleme sürüyor |
| Konsol hatası | Yok | Yok (yalnız olmayan filmin 404'leri) | Geçti |

## 3. Bulgular

| No | Önem | Bulgu | Durum |
|---|---|---|---|
| B1 | Önemli | Adım menüsündeki ekran okuyucu metni (`.sr-only`, mutlak konumlu) sayfanın kaydırılabilir genişliğini 30 piksel artırıyor. Fareyle yatay kaydırma kapalı ama klavye odağı ya da `scrollIntoView` sayfayı 30 piksel kaydırabilir. | Düzeltme dalgasına alındı |
| B2 | Bilgi (bu işten önce de vardı) | `ALLPLAN_2027_3D_Prodüksiyon_Paketi` klasörü proje listesinde görünüyor ama adı kurala uymuyor (büyük harf, ü); akış sayfası açılmıyor. Kod değişmedi. | Hazar'ın kararı: klasörü yeniden adlandırmak ya da listeden gizlemek |
| B3 | Küçük | Yeni temada RAM göstergesi ve pilot ilerleme çubuğu yuvarlak köşeli kalıyor (999 piksel). | Ertelendi |

## 4. Sınanmayanlar

- Gerçek iş başlatma (çekim, müzik, miks, master, Blender): GPU işi ve film dosyası yazımı gerektirir, kural gereği yapılmadı.
- Onay verme ve geri alma tıklamaları: yönetmen kaydı değişirdi.
- Canlı 8742 sunucusu: derleme ve yeniden başlatma Hazar'ın onayını bekliyor.

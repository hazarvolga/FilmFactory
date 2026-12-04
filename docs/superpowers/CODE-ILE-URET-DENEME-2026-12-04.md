# Code ile Üret: deneme notu (2026-12-04)

Serbest motion paketi iki depoda main'de: FilmFactory `011ec3d`, SPA `d368e56`. Plan: `plans/2026-12-04-serbest-motion.md`. Faz 0 kararı: `kararlar/2026-12-serbest-motion-faz0.md`.

## Nerede, nasıl denenir

Storyboard'da bir plan seç, "Kodla üret" motorunu seç. Altında üç parça açılır:

| Parça | Ne yapar |
|---|---|
| **Code ile Üret** | Üretim modu (Şablon: doğrulanmış tarif, Serbest: yerel kod modeli yazar), stil paketi (manga, hologram), atmosfer (9), dönüşüm efekti (4), kamera hareketi (10), lens. "Önerilen" rozeti yönlendiricinin önerisidir. "Seçimleri kaydet" plana tarifi yazar. "Sahne üret" ön kontrol ve onay penceresiyle yerel kod modelini çalıştırır (en fazla 3 düzeltme turu). Metinle düzeltme isteği ve "Şablona dön" (eski dosyalar arşive taşınır, silinmez). |
| **Önizleme** | Sahne, uygulamadan yalıtılmış bir çerçevede oynar; oynat, durdur, kare sürgüsü. Tarif ya da serbest modül olan planda görünür. |
| **Kod render** | Şablon listesine "tarif" eklendi. "Videonun üstüne bindir (saydam katman)" açıksa arka plan çizilmez; kurgu katmanı planın videosunun üstüne bindirir, DaVinci paketinde ayrı katmandır. 3B sahne ve mimari şablonlarında parametre formları açılır. |

## Kurallar
- Her sahne render öncesi denetimden geçer (yasak zaman kaynakları, ağ, dış dosya, renk tonu). Denetimden geçmemiş serbest sahne render edilmez.
- Aynı sahne iki render'da bayt bayt aynı çıkar. Kaynak temizdir (LOOK=0); renk Renk aşamasında verilir.
- Çalışma zamanı değişirse serbest sahnelerin denetimi yenilenmelidir.
- Sahne üretimi ve tarif ya da serbest render GPU işidir; H3 çekimiyle aynı anda başlamaz.

## Gerçek veriyle henüz denenmeyen
1. Yerel Qwen3-Coder ile gerçek "Sahne üret" (testler kayıtlı model yanıtıyla).
2. Görsel eleştirmen (VLM) kararı gerçek modelle.
3. Önizlemenin SPA içinden canlı oynatılması: uygulama içi tarayıcı paneli alt çerçeve isteklerini göndermediği için yalnız başsız Chrome probuyla doğrulandı; kendi tarayıcınızda görünür.
4. Bindirmenin gerçek bir H3 ya da Blender planı üstünde kurgulanması (sentetik videoda doğrulandı).

## Bilinen sınırlar ve ertelenenler
- Görsel kalite temel düzeyde: özneler basit prosedürel, ışık ön ayarları sade. Sıradaki iş için bir görsel kalite turu önerildi.
- Bindirmede `bulut_ustu` boş çıkar (yalnız gök ve bulut altlığından oluşur); sis uzak nesnelerin saydamlığını düşürmez; DOF kenar alfası keskindir.
- `sahne-uret --set` (sekans seti modülü) yok; set tarifleri çalışır.
- SPA `[::1]` adresinden açılırsa önizleme çalışmaz; plan değişince bitmiş iş bildirimi öbür planda görünebilir.
- Denetim kaydı olmayan planda denetim ucu 404 döner (beklenen; konsolda görünür).
- MCP `kod_render_baslat` aracında bindirme parametresi yok.

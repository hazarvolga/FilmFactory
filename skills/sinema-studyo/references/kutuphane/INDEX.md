# Sinema Stüdyo Tam Bilgi Kütüphanesi (`kutuphane/`)

Bu klasör, `cinema-make` kaynak kütüphanesinin **sıfır kırpmayla** (tam metin, MODE C denetiminden geçmiş) `sinema-studyo` içine alınmış eksiksiz başvuru rafıdır.
Kural: Bağlamı boğmamak için her aşamada tüm klasör değil, **aktif aşamanın tam kitabı** okunur. Yeni senaryo/dramaturji kitapları eklendikçe bu indekse doğrudan işlenir.

## Aşama -> Tam Kitap Yönlendirme Haritası

| Aşama | Zorunlu Tam Kitap(lar) | İçerdiği Kritik Stüdyo Bilgisi |
|---|---|---|
| **0. Brief & Yönetmen/Akım Seçimi** | `11-yonetmen-stilleri-ve-gorsel-diller.md`, `01-sinema-tarihi-ve-akimlar.md`, `12-capp-ve-film-sablonlari.md` | Yönetmen Karşılaştırma Matrisi (§3), isim değil gözlenebilir nitelik kuralı, Alman Dışavurumculuğu / Auteur / Montaj teorileri, Film DNA & Production Gate şablonları |
| **1-3. Senaryo, Beat Sheet & Mizansen** | `06-senaryo-storyboard-mizansen.md` *(+ eklenecek senaryo derinlik kitapları)* | Üç perde, değer değişimi, Want/Need/Wound/Contradiction, 7 temel dramatik değişim, Mizansen, Floor Plan (kuş bakışı blocking), Shot Priority, **Script Lining ve Coverage Map (§10)** |
| **2. Look Bible & Işık Tasarımı** | `09-aydinlatma-isik-tasarimi.md`, `02-goruntu-yonetimi-ve-kamera.md` | 4 ışık niteliği, oran <-> stop tablosu (`1:1..16:1`), 3 noktalı ışık, Kicker vs Eye Light, **sayısal oransız gözlenebilir ışık prompt çeviri tablosu (§4)**, ekipman adı yasağı, 8 kademeli shot ölçeği (`ECU..EWS`), **Z-ekseni bloklama (§8.3)** |
| **4. Previz, Blender 3B & Storyboard** | `06-senaryo-storyboard-mizansen.md`, `02-goruntu-yonetimi-ve-kamera.md`, `05-sanal-produksiyon-icvfx.md` | Floor plan & 180°/30°/Eyeline/Screen Direction, derin odak vs derin mekân (Deep Space), Motion Parallax & kamera frustum prensipleri |
| **5. AI Çekim, Süreklilik & Kurtarma** | `07-ai-video-uretimi-prompt-sistemi.md`, `10-uretim-araclari-ve-workflow.md` | Character/Location/Capture/Direction kilitleri, **Asset State** ve **`GEO SPATIAL LAYOUT` (§11)**, **6 Recovery Shot türü (§6)**, **3-deneme + Minimal Diff kurtarma protokolü (§8)**, oynatılmış insan kabulü |
| **6. Kurgu, Pickup & Post-Prodüksiyon** | `08-kurgu-ve-post-produksiyon.md` | Murch 6 kriter **feda hiyerarşisi**, J/L kesme ilkesi, Paper Edit, kare hassas FFmpeg, **Rough Cut -> Pickup geri besleme döngüsü (§10)**, DCP / Netflix / YouTube teslimat spec'leri |
| **7 & 9. Ses Tasarımı, Foley & Müzik** | `04-film-ses-tasarimi.md` | Diegetik/non-diegetik/anempatik ses, **Michel Chion kavramları (akuzmatik, synchresis, eklenen değer, rendering)**, Murch ses felsefesi, Foley/ADR, Room Tone, Spotting Session & Leitmotif |
| **8 & 9. Renk Bilimi (ACES & DI)** | `03-renk-bilimi-aces-ve-color-grading.md` | ACES 1.x ve ACES 2.0 (IDT/LMT/ODT), DaVinci Resolve ACES kurulumu, HDR master -> SDR trim pass yönü, LUT zinciri |
| **Yönetişim & Kalite Denetimi** | `13-nofilmschool-nyfa-kaynaklar.md`, `ICERIK-DENETIMI.md` | Kaynak güvenilirliği sözleşmesi (§10), Project Look -> Scene Look -> Shot Override renk mirası, hızla eskiyen bilgi politikası, doğrulama kayıtları |
| **1-3. Film & Reklam Senaryo Dramaturjisi (Faz 5)** | `14-film-ve-reklam-senaryo-yazimi.md` (+ `14-senaryo-gorseller/`) | Akademik ve sektörel senaryo araştırması (11.112 kelime, sıfır kırpma): yapısal paradigmalar, karakter arkı, geliştirme belgeleri hiyerarşisi, Master Scene formatı, 1 sayfa = 1 dakika testi; reklam: ELM, FCB matrisi, anlatısal taşınma, göstergebilim, iki sütunlu AV formatı ve saniye-kelime matematiği, YouTube ABCD, dikey 9:16; markalı içerik; yapay zekâ, telif ve şeffaflık (2023-2026) |

> **Çalışma zamanı notu (B15 kararı, 30.11.2026):** Bu klasör şu an betikler tarafından çalışma zamanında okunmaz; kurallar ilgili modüllere (`_isik_cevirici`, `_gramer`, `_lining`, `_renk_mirasi`, `_uretim_kapilari`) elle damıtılmıştır. Ajanlar aşamaya göre bu tam kitapları okur. Faz 5 (`_dramaturji_yuvasi.py`) `14-*` dosyasından damıtılan kurallarla kurulacaktır.

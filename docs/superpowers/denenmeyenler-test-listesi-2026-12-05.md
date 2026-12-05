# Yeni projede denenecekler (2026-12-05)

Bu özellikler ana dalda ve testleri geçiyor, ama gerçek model ya da gerçek film verisiyle hiç çalıştırılmadı.
Yeni bir test projesinde sırayla denenmesi önerilir. Sunucu: 8756 yeniden başlatıldı (Faz 4 uçları canlı), arayüz 5182.

## A. Gerçek modelle hiç çalışmayanlar

| # | Özellik | Nerede | Neye bakılacak |
|---|---|---|---|
| A1 | Pilotta karakter sayfası (10 panel, FLUX) | Brief'ten otomatik ilerle → kimlik referansları | Sayfa üretiliyor mu, süre; tür kapısı önden panelde doğru çalışıyor mu; başarısız olursa tek görüntülü referansa düşüş uyarısı |
| A2 | Dudak senkronu (MuseTalk 1.5) | Skor ve ses → Dudak senkronu | Yeni take `<take>_dudakN.mp4` oluşuyor mu, kaynak take ezilmiyor mu, Dailies'te görünüyor mu; başlamadan dil modeli boşaltılıyor mu |
| A3 | SFX üretimi (Stable Audio) | Skor ve ses → Efekt | Öneri üret, istemle üret, dinle, "Mikse ekle"; `rights.json` içine model yazılıyor mu |
| A4 | Pilot keyframe istemi | Pilot keyframe adımı | Zengin metin değil `still_prompt` kullanıyor (bilinen açık, ogrenilenler 53) |

## B. Canlı uçtan uca denenmeyen arayüz akışları

| # | Akış | Neye bakılacak |
|---|---|---|
| B1 | Ducking paneli | Açık/kapalı ve değerler kaydediliyor mu; miks render sonrası müzik diyalogda bastırılıyor mu |
| B2 | Ana çıkış kanalı | Mute final miksi susturuyor mu (gain_db −14 LUFS normalleştirmesinde duyulmaz, beklenen) |
| B3 | Dinleme profili önizleme | 4 profil için `06_ses/onizleme/<profil>.wav` oluşuyor mu; master değişmiyor mu |
| B4 | Canlı VU ve seviye şeridi | Oynatınca çubuklar hareket ediyor mu; seviye şeridi doğru mu |
| B5 | Künye | Rol/isim ekle, kaydet; AI etiketi satırı değiştirilemiyor mu; jenerik üret |
| B6 | Teslim paketi | Master önerisi (iç renk / DaVinci tercihi), zorunlu öğeler, lisans kapısı engeli; `08_teslim/paket-<tarih>/` ve `manifest.json`; Finder'da açılıyor mu |
| B7 | Kinetik yazı bindirmesi | Yazı alanı olan cinecode planında "Yalnız kinetik yazı bindirmesi üret" |
| B8 | Çekim ekranında motor seçimi | Seçim Storyboard ile aynı kaydı değiştiriyor mu |
| B9 | Başlangıç, Hikâye, Operasyon ekranları | Brief taslağı, H3 lisans ayrı kaydı, sinopsis/senaryo üret ve onay (yönetmen tıklaması), RAM/MLX boşalt |

## C. Bilinen sınırlar (hata değil, ayrı iş)

- Teslim paketi sonucu iş günlüğünden okunuyor; kalıcı çözüm arka uçta `--json`/manifest ucu.
- Teslim master çözünürlüğü dosya adından okunuyor (`2160p`, `1080p`, `4k`); adında çözünürlük olmayan master sıralamada geri düşer.
- Ducking açıkken MX stemi bastırma öncesidir; teslim manifesti bunu uyarı olarak yazar.
- Telemetri bir kez yanıt vermezse üst çubukta son "GPU meşgul" etiketi kalır.
- SFX: aynı anda iki serbest istem aynı kimliği alabilir (düşük olasılık).
- Kuyrukta bekleyen iş: "Deneme Bosta" sc01_sh01 (karar yönetmenin).
- Gece Limanı take kaydında bir take iki kez yazılı (`sc01_sh01__orta__s558969__p7b623ea`); arayüz artık tekilleştiriyor.

## Test sırasında not alınacaklar

Her denemede: ekran, düğme, beklenen, olan, ekran görüntüsü ya da iş günlüğü satırı. Bu dosyanın altına ya da yeni bir
`docs/superpowers/test-geri-bildirim-<tarih>.md` dosyasına yazılabilir.

## D. Kapanış denetiminde açık kalan küçük işler (kod henüz yapılmadı)

P1 yok. Denetimin P1 satırlarının hepsi kodda var.

- P2: Ses masasında kaydırınca yapışkan şerit adı ("Skor cue") pilot çubuğunun üstüne biniyor (z-index).
- P2: Stem listesi ve stem indirme yok.
- P2: Kurgu'da S (böl) ve Delete kısayolları doğrulanmadı.
- P2: Storyboard çok planlı ızgarası eski GUI'deki gibi sekansı bir bakışta gösteriyor mu, gözle bakılmalı.
- P3: Animatik, Dailies ve Kurgu'da "Finder'da göster" düğmesi yok.
- P3: Dailies'te A/B/C yan yana karşılaştırma yalnız A/B.
- P3: Kurulum sekmelerinde role="tab" yok.
- P3: Plan süresi 0,5-120 sn aralık denetimi yok.
- P3: Brief önerisinde Koru/Değiştir tek tek alan seçtirmiyor, toplu karar.
- Süreç notu: Operasyon paketinin (5) düzeltme turu kapsamlı yeniden incelenmedi.

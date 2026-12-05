# Test geri bildirimi (2026-12-05, proje: arka-sokak)

Hazar 5182'de test ediyor; ajan 8756 günlüğünü izliyor. Düzeltmeler testten sonra topluca yapılacak.

| # | Ekran | Ne oldu | Neden | Öncelik |
|---|---|---|---|---|
| 1 | Başlangıç | "Senaryodan ton ve kurgu öner" 422 döndü | Arka uç senaryo/sinopsis istiyor (`brief_draft.py:254`); yeni projede yok. Düğme yalnız `data.brief` varken açılıyor (`brief-screen.tsx:238`), senaryo/sinopsis yokken kapalı olmalı + nedeni yazmalı | P3 |
| 2 | Başlangıç/Hikâye (pilot açıkken) | Anlatım ve Sinopsis kutuları boş göründü; Hazar elle yazdı | Pilot 11:03'te anlatımı brief'ten türetip (`anlatim.md.bak`) sinopsisi yazdı (`sinopsis.md.bak`), ama ekran yenilenmedi: `pilot.tsx:260` ekranı yalnız pilot **durumu** değişince tazeliyor; durum `calisiyor` kaldı, yalnız **adım** değişti. Sonuç: pilotun yazdığı metin elle ezildi (11:04 anlatım, 11:05 sinopsis) | P1 |
| 3 | Hikâye (pilot açıkken) | Pilot çalışırken elle sinopsis/sahne/senaryo üret ve onay düğmeleri açık; iki yazar aynı zincire yazdı, senaryo iki kez yeniden yazıldı (`senaryo.json` 11:05:36, 11:05:54, 11:07:19) | Pilot çalışırken elle üretim kilitli değil ve uyarı yok | P1 |
| 4 | Hikâye sahneleri / süreklilik | 8 sahnenin hepsinde `karakterler: []` (Hüsnü Usta kayıtlı ama sahnelere bağlanmadı); `nesneler` içinde plan kimliği `sc01_sh01` nesne olarak duruyor; aynı dükkân 4 ayrı mekân kaydı, `aksam`/`evening` iki saat kaydı, `pirinc_masa_saat`/`pirinc_masa_saati` iki nesne; ekranda "Hüsnü Usta (kayıtlı değil)" çipleri | Kimlik taslağı (`continuity/draft`, gemma-4-e4b) tekilleştirmiyor ve sahne bağlama karakteri eşlemiyor; keyframe'lere karakter referansı gitmeyebilir | P1 |
| 5 | Hikâye sekansları | Sekanslar için ayrıca "Brief'ten öner"e basmak gerekti | Pilot (`oto.py`) sekans adımı üretmiyor (bilinen açık: sekans paketi pilota bağlı değil) | P2 |
| 6 | Pilot | 11:04 `pilot/olay` 400 | Muhtemelen pilot zaten çalışırken ikinci başlatma; ekranda neden yazıyorsa iyi, yazmıyorsa P3 | P3 |

Durum 11:10: pilot `referanslar` adımında, Hüsnü Usta karakter sayfası FLUX ile üretiliyor (Faz 2'nin ilk gerçek denemesi; `husnu_usta__sayfa__s42.yarim/` 10 panel).
| 7 | Arka plan işleri | "Sahneler: arka-sokak" Hata | Pilot sahneleri 11:05:36'da yazmıştı; elle "sahne üret" 11:05:48'de "senaryo zaten var; ezmek için --yeniden" ile reddedildi (veri korunmuş, doğru davranış). Kök neden #3 (pilot çalışırken elle düğme açık) | P1 (#3 ile kapanır) |
| 8 | Arka plan işleri | "Pilot: arka-sokak" Hata | Pilot 11:13:42'de SIGTERM (çıkış -15) ile durdu, pilot.json `bosta`; Durdur ile kapatılan iş "Hata" diye gösteriliyor, "Durduruldu" olmalı. Karakter sayfası yarım kaldı (`husnu_usta__sayfa__s42.yarim/`) | P2 |

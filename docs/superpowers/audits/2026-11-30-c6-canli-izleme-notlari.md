# C6 Canlı İzleme Notları (yeni film, v3 hattı)

Başlangıç: 2026-11-30. Yönetmen yeni bir filmi sıfırdan, arayüzden (GUI, http://127.0.0.1:8742) yürütüyor. Claude izliyor ve notlar alıyor, üretim adımlarına müdahale etmiyor.

Kural: Buradaki "Beklenen" sütunu kod okumasından çıkarıldı (`oto.py` DURAK1_ADIMLAR ve Dalga A/B/C değişiklikleri), henüz canlı doğrulanmadı. "Gerçekleşen" sütunu yalnızca gözlemle doldurulur.

## Beklenen akış (Durak 1)

| # | Adım | Beklenen davranış | Gerçekleşen | Durum |
|---|---|---|---|---|
| 1 | brief | Anlatım + temel bilgiler kaydedilir, Brief ilerleme rozetleri dolar | | |
| 2 | sinopsis | Anlatımdan sinopsis üretilir, yönetmen onaylar (ajan onay uydurmaz) | | |
| 3 | sahneler | Sahne listesi üretilir | | |
| 4 | senaryo | Sıra: gecis 1 -> oneri-terfi -> süreklilik -> gecis 2 -> onay. Terfi boş istekte hiçbir şey eklemez, seçim ister | | |
| 5 | baglanti | Bağlantı denetimi + lining; `SAHNE_DERINLIGI_BOS` uyarısı yalnız boş alanlarda | | |
| 6 | plan_taslagi | Planlar sahnelerden türer | | |
| 7 | niyet | Türkçe not -> İngilizce kadraj/aksiyon | | |
| 8 | kaynaklar / referanslar | Kimlik başına önizleme adayı, otomatik ön-kilit | | |
| 9 | keyframes | AI plan başına keyframe adayı | | |
| 10 | ses_taslagi / storyboard_tahta | Taslaklar, tahta için yönetmen onayı gerekir | | |

Look DNA: yeni film şablonu boş gelmeli (prompta "LOOK=0" sızmamalı). Kilit notunu yalnız yönetmen söyler.

## Özellikle izlenecekler (bugünkü değişikliklerden)

- Terfi arayüzü: boş seçimle istek gitmemeli, "Hepsini terfi et" onay istemeli.
- Blender / Poly Haven paneli: GPU meşgulse "GPU meşgul" mesajı, set kurulumu uzun sürer (3 dk'ya kadar).
- TopBar sağlık rozeti: ok iken gizli, degraded/error iken görünür.
- Look DNA paneli: rota yanıt vermezse sonsuz "okunuyor..." kalmamalı (bilinen kusur, B12).
- Çekim: `RED` take varsayılan olarak 3 ek yeniden deneme tetikler (B8). GPU süresi uzayabilir.
- RAM: çekim öncesi MLX-Serve modellerini boşaltmak gerekir (boş RAM ~4 GB idi).
- Tarif zenginleştirmesi (oto): yerel MLX-Serve'e istek atar, model yüklenirken uzun sürebilir.

## Gözlem günlüğü

(Claude buraya zaman damgalı gözlemleri ekler: ne yapıldı, ne olması bekleniyordu, ne oldu, sorun varsa ekran/dosya kanıtı.)

- **16:51** Yeni film `amat-v03` açılmış. GPU kuyruğunda aktif iş: "Brief taslagi: amat-v03" (tür `mlx`, 40 sn sürmüş). Yani Brief adımı çalışıyor, yerel dil modeli kullanılıyor.
- **16:51** RAM: toplam 48 GB, kullanılan 44,1 GB, boş 3,9 GB. MLX-Serve süreci (pid 90192) 30,4 GB tutuyor, ama 6 modelin altısı da `unloaded` görünüyor. Yani modeller "boşaltılmış" ama süreç belleği geri vermemiş. `h3_preflight_ok: false`. H3 çekimi için en az 24 GB boş gerekiyor.
- **16:51** RAM boşaltma, brief taslağı sürerken çalıştırılmadı (çalışan LLM işini yarıda keserdi).
- **16:52 Adım 1 (brief), anlatım kaydedildi.** `00_brief/anlatim.md` yazıldı (407 kelime, 17 numaralı pik nokta, "spoiler-free"). `anlatim.md.bak` aynı içerikle oluştu (ilk kayıtta yedek = kendisi, beklenen). Anlatımın her maddesi `sc01_sh01 · ...` biçiminde plan kimliği taşıyor; yani yönetmen hikâyeyi zaten plan listesi olarak yazmış.
- **16:52 Adım 2 (sinopsis), kullanıcı istemeden/tetikleyerek taslak çıktı.** `02_senaryo/sinopsis.md` (1323 bayt) ve `hikaye.json` aynı dakika yazıldı: durum `taslak`, model `gemma-4-e4b-it-4bit`, 16:52:31. Onay yok (`onaylar.json` boş), beklenen davranış bu: onayı yalnız yönetmen verir. Kontrol edilecek: sinopsis 17 pik noktayı mı özetliyor yoksa yalnız ilk perdeyi mi? (İlk iki paragraf Perde 1 ve Süleyman Reis'in kitabıyla ilgili görünüyor.)
- **16:52 Brief temel bilgileri henüz doldurulmadı.** `00_brief/brief.md` hâlâ boş şablon (16:49'dan beri değişmedi: amaç, izleyici, süre, bölge, ton, GPU bütçesi, vb.). Gösterim bölgesi ve H3 lisans kabulü bu aşamada gerekli. Beklenen: "Brief'i kaydet" ile dolar.
- **16:52 `continuity.json` şablon varsayılanı:** `characters/locations/time_of_day` boş, `grade_lock: "neutral natural color..."` (LOOK=0 ile uyumlu). Sorun yok.

## Bulgular

(Sorunlar önem sırasıyla: P0-P3, konum, kanıt, etki.)

### F1 (P2, akış/UX): Brief sekme sırası, yaratıcı kararları hikâyeden önce soruyor
- **Gözlem (yönetmen, 16:5x):** "Yaratıcı Ayrıntılar" sekmesi (Görsel & Anlatı Anayasası: ton, kurgu tarzı, zorunlu içerik, yasaklar, ses, müzik, teslim, izleyici) Hikâye Zinciri'nden önce geliyor. Hikâye ve senaryo henüz yokken bu kararlar isteniyor. Yönetmenin beklentisi: bu alanlar brife ve senaryoya göre önerilerle dolu gelmeli.
- **Kod kanıtı:** Sekme sırası `gui/frontend/src/components/BriefView.tsx:42-46` içinde sabit: anlatım, temel, ayrıntı, lisans, hikâye. "Taslaktan" rozeti `gui/backend/brief_draft.py` ile yalnız anlatım metninden tek seferde üretiliyor (10 alan: amaç, izleyici, süre, platform, ton, yasaklar, ses, müzik, teslim, gpu). Metinde dayanağı olmayan alanlar bilerek boşaltılıyor (`_DAYANAK` filtresi: ses, müzik, izleyici, teslim, yasaklar). Bu yüzden Ses, Müzik, İzleyici boş geldi. Senaryo oluştuktan sonra ikinci bir öneri geçişi yok. Kurgu/yönetmen tarzı ve Zorunlu içerik taslak alanları arasında hiç yok.
- **Etki:** Yönetmen senaryo yokken ses/müzik/kurgu tarzı kararı vermek zorunda kalıyor ya da boş bırakıyor. Alanlar sonradan değişen senaryoyla bayatlıyor.
- **Önerilen çözüm (onay bekliyor):** (A) sekme sırası: Anlatım, Temel, Hikâye Zinciri, Yaratıcı Ayrıntılar, Lisans. (B) senaryo onaylanınca "Senaryodan öner" ikinci geçişi: kurgu tarzı, ses, müzik, zorunlu içerik, izleyici alanları senaryodan "Taslaktan" rozetiyle doldurulur, yönetmen onaylar. (C) senaryo değişince bu alanlar "güncelle?" diye işaretlenir.
- **Durum:** Yönetmen A+B+C'yi onayladı, uygulama ajanı çalışıyor (henüz doğrulanmadı).

### F2 (P1 kısmen hipotez, akış): 10 adımlı çubuk bayat durum gösteriyor ve yeni filmde yanlış "Sıradaki" veriyor
- **Gözlem (canlı, amat-v03, rev de47c29):** `GET /api/projects/amat-v03/state` Brief için `bekliyor`, **5. adım "Ses ve Miks" için `SIRADAKI`** ("Miks bekleniyor") döndürüyor. Brief'in kendisi eksikleri doğru söylüyor (Gösterim bölgesi, H3 lisansı) ama çubuk yönetmene yanlış yönü gösteriyor.
- **Neden 1 (kanıtlı, P2):** `gui/backend/readers/_core.py:322` Ses adımını `06_ses/mix/mix.json` dosyası **var diye** `SIRADAKI` yapıyor. `film_baslat` bu dosyayı film açılırken boş şablonla (`katmanlar: []`) yazıyor, yani her yeni filmde Ses&Miks "Sıradaki" çıkıyor.
- **Neden 2 (kısmen kanıtlı, P1):** Çubuğun durumları `STATE.md` otomatik bloğundan okunuyor (`readers/_core.py:_parse_state_md`), bu blok yalnız `sinema.py durum` çalışınca güncelleniyor. `state` uç noktası okuyunca `STATE.md` değişmiyor (mtime 16:49 sabit, ölçüldü). GUI backend `durum`'u yalnız bir çekim işi bitince çağırıyor (`routes/shoot.py:306`), `oto.py` ise hiç çağırmıyor. Yani elle GUI akışında (brief, sinopsis, senaryo, süreklilik) çubuk bayat kalıyor. **Hipotez:** Brief kaydedilince bile Brief adımı `bekliyor` kalacak. En küçük güvenli kontrol: yönetmen "Brief'i kaydet" dedikten sonra state çıktısına bakmak.
- **Etki:** Akıcı akışın temeli olan "şimdi ne yapmalıyım" göstergesi yanlış/bayat. Yönetmen çubuğa güvenemez.
- **Önerilen çözüm (onay bekliyor):** (a) `mix.json` yalnız `katmanlar` doluysa sayılsın. (b) `state` okunurken adımlar canlı hesaplansın (`durum.py` hesabı yazmadan, salt okunur) ya da her GUI yazma rotasından sonra `durum` kısa süreli (debounce) çağrılsın. Yeniden test: yeni film Brief'i `Sıradaki` göstermeli, Brief kaydı sonrası CLI çalıştırmadan çubuk güncellenmeli.

### F3 (P2, keşfedilebilirlik): Otomatik pilot çubuğu ve uyarılar varsayılan olarak gizli
- **Kanıt:** `gui/frontend/src/pages/FilmWorkspace.tsx:44-46` `ff_show_pilot` yoksa `false`. Sayfada yalnız "Üst Alanı Göster ▾" düğmesi var (canlı doğrulandı, `find "pilot"` yalnız "Otomatik pilot çubuğunu göster" düğmesini buldu). Spesifikasyonun (otonom-studyo-design) kuzey yıldızı "her sekmede Onayla → İleri çubuğu + AI ile Üret" idi. Yeni kullanıcı bunu hiç görmez, çıkan uyarılar da gizlenir.
- **Önerilen çözüm:** Çubuk, kullanıcı gizleyene kadar varsayılan açık olsun (ya da yeni film Durak 1 bitene kadar açık). Düğme etiketi "Otomatik pilot" desin.

### F4 (P3, hipotez): "Hikâye Zinciri" rozeti "Yok" gösteriyor, oysa sinopsis taslağı üretilmiş
- Gözlem: `hikaye.json` sinopsis `taslak` (16:52:31), sekme rozeti "Yok". Büyük olasılıkla rozet yalnız onaylı öğeleri sayıyor. Doğrulanmadı. Önerilen: "Taslak" rozeti.

### Olumlu gözlem
- Brief sayfası engel nedenini açıkça yazıyor ("2 eksik adım: Gösterim bölgesi, H3 lisansı"), bir sonraki adım düğmesi var ("Yayın & Lisans →"), kaydedilmemiş durum rozeti var. UI/UX denetim ölçütüne uyuyor.

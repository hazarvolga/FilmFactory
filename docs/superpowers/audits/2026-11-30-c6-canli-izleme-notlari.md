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

- **17:04 Sunucu yeniden başlatıldı, `dist` derlendi (rev 29b9b11).** Canlı doğrulama: `state` Brief=`SIRADAKI`, Ses=`bekliyor` (F2a). `GET /state` sonrası `STATE.md` mtime sabit 16:49:09 (F2b, yazmıyor). `story` yanıtı `senaryo_hash` döndürüyor, `oneri_kaynak` henüz `null`. `look-dna`, `kapilar`, `pickup` rotaları 200. Pilot çubuğu varsayılan açık, "Sıradaki adım: Brief (Durak 1)" gösteriyor (F3). MLX-Serve belleği bırakmış: boş RAM 30,9 GB, "H3 Güvenli".
- **17:04 Dikkat, kayıp:** Yeniden başlatma sırasında sayfa yenilendi. Brief formunda "Kaydedilmemiş" olan taslak öneriler (Ton, Yasaklar, Teslim, Temel Bilgiler 4/4) kayboldu; `brief.md` diskte hâlâ boş şablon. Anlatım (`anlatim.md`) kayıtlıydı, korundu. Çıkarım: yeniden başlatmadan önce formun kaydedilmiş olup olmadığı kontrol edilmeliydi (bu kontrolü yapmadım).
- **17:04 Araç davranışı:** `preview_start` "sunucu zaten çalışıyor, yeniden kullanıldı" dedi, oysa port kapalıydı (eski kayda bakıyor). Önce `preview_stop` sonra `preview_start` gerekti.

- **17:06 Brief kaydedildi (yönetmen, GUI).** Aynı saniyede `brief.md`, `03_previz/shotlist.json` ve `STATE.md` yazıldı. **F2 hipotezi kısmen çürüdü:** Brief kaydı `durum`'u tetikliyor (STATE.md "17:06, durum.py" ile yenilendi), yani Brief kaydında çubuk bayat kalmıyor. Bayatlık yalnız diğer GUI yazmalarında olabilir (doğrulanmadı). Canlı hesap yine de sağlam bir sigorta.
- **17:06 `brief.md` içeriği:** Amaç, İzleyici, Süre (1 dk), Platform (Sinema 21:9), Ton, Yasaklar, Teslim, GPU bütçesi (4 saat) dolu. **Gösterim bölgesi boş**, `shotlist.json` `territory: []`, `h3_lisans_kabul: false`. H3 kapısı kapalı: "belirsiz bölgede H3 kullanılmaz" (beklenen, yönetmenin kararı).
- **17:06 Olası yazım sorunu:** Amaç satırında boşluklar yok: "...anlatansinemafirmininfragmanı". Diskte gerçekten bitişik. Yönetmen yazmış olabilir ya da form/taslak yolu boşlukları yutmuş olabilir. Doğrulanmadı, yönetmene soruldu.
- **17:06 STATE.md uyarısı:** "hikaye zinciri atlandı: senaryo yok ama 0 keyframe / 1 plan üretilmiş". Sebep: yeni film şablonu `shotlist.json` içinde boş bir yer tutucu plan (`sc01_sh01`, HERO, 6 sn, action boş) yazıyor ve sistem bunu "üretilmiş plan" sayıyor (bkz. F5).

- **17:06 Adım 2 (sinopsis) yeniden üretildi.** `02_senaryo/sinopsis.md` 17:06:49'da 1462 bayta yenilendi (önceki 1323), `hikaye.json` durum hâlâ `taslak`, model `gemma-4-e4b-it-4bit`, onay yok. İçerik kontrolü: 17 pik noktanın **hepsi** iki paragrafta geçiyor (Galata dolunayı, Marangoz, AMAT, Süleyman Reis'in biniş, Diyavol Paşa haritası, kum saati, kara sancak, yasaklı kitap, gözler, sis, fitiller, fareler, fırtına, yanan kalyon, ambar, boru, pruva). Önceki not'taki "yalnız ilk perde olabilir" kaygısı bu sürüm için geçersiz. Yeni olay/karakter uydurma görünmüyor.
- **17:06 Anlatım yeniden yazıldı, içerik aynı** (`anlatim.md` 17:06:45, `.bak` ile fark yok). Beklenen (kayıtta yedek güncelleniyor).
- **17:06 Gözlemlenen sınır:** Sinopsis üretimi sırasında izleyici `/api/jobs`'ta iş görmedi (6 sn aralıkla yoklandı): LLM üretimleri "Arka plan işleri" panelinde görünmüyor, yalnız GPU koordinatöründe. Yönetmen üretim sürerken panelde "İş yok" görür.
- **Risk (izlenecek):** Anlatımda `sc03_sh01b (Yeni Pik)` gibi harf sonekli kimlik ve "10./11." gibi tutarsız numaralama var. `plan_taslagi` bunu nasıl işleyecek?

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

### F5 (P2, akış): Yeni film şablonundaki yer tutucu plan, yanlış "hikaye zinciri atlandı" uyarısı üretiyor ve yönetmenin `sc01_sh01` kimliğiyle çakışabilir
- **Kanıt (canlı, amat-v03):** `03_previz/shotlist.json` film açılırken 1 plan içeriyor: `sc01_sh01`, HERO, 6 sn, `action/location/characters` boş. `STATE.md`: "UYARI: hikaye zinciri atlandı: senaryo yok ama 0 keyframe / 1 plan üretilmiş", adım çubuğu "1 plan, niyet 0/1".
- **Risk:** Yönetmenin anlatımı zaten `sc01_sh01 · ...` kimlikleriyle yazılı. `plan_taslagi` adımı bu yer tutucuyla çakışabilir (ezme mi, birleştirme mi?). **Canlı izlenecek:** `plan_taslagi` çalışınca `sc01_sh01` ne olacak?
- **Önerilen çözüm (onay bekliyor):** Şablon plan listesini boş (`shots: []`) yazsın ya da plan sayacı `action` boş yer tutucuları saymasın.

### F6 (P1, akış/veri kaybı): Hat, girdi türünü tanımıyor; yapılandırılmış plan listesini fikir gibi sinopsise sıkıştırıyor
- **Yönetmen geri bildirimi:** Yönetmen anlatım alanına 17 maddelik, her biri `sc01_sh01 · Başlık: açıklama` biçiminde, neredeyse tüm sekansları tarif eden bir liste verdi. Sistem bunu doğrudan sinopsise çevirip kısalttı, "tarif edilmiş olduğunu algılamadı". Yönetmen: "kullanıcı kendi senaryosunu yüklemek isterse kafa karışıklığı olabilir".
- **Kanıt:**
  - `hikaye.py:43-49` sinopsis promptu sabit: "150-300 kelime, düz paragraflar, madde işareti yok". Girdi ne olursa olsun sıkıştırır. Ölçüm (amat-v03): anlatım 407 kelime -> sinopsis 182 kelime. Anlatımdaki 22 çekim/kadraj/süre/ses ipucundan **21'i sinopsiste yok** (arkadan takip, üç çeyrek profil, yalınayak, 3.75 sn süre, bas gong, keskin siyah, final kartı, kemansız ambar, çekiç/çivi, altın aslan pruva...).
  - Sistem tanıma kodunu zaten taşıyor: `_senaryo.PIK` düzenli ifadesi anlatımın **17/17 satırını** tanıyor (`sc03_sh01b` ve "(Revize · Uzun 3.75 sn)" dahil). `hikaye ice-aktar` ("mevcut plan + anlatım pik satırlarından sahneler kurar") bu biçim için yazılmış. Ama `oto.py` hiçbir adımda `ice-aktar`'ı çağırmıyor, `sahneler` adımı hep `hikaye sahneler` (LLM, onaylı sinopsisten). `ice_aktar` ayrıca yalnız zaten `shotlist.json`'da olan planları sahneye çeviriyor (yeni filmde yalnız yer tutucu 1 plan var, F5), pik satırlarından plan **oluşturmuyor**.
  - Hafifletici: `sahne_listesi_uret(sin, anlatim, ...)` anlatımı da modele veriyor, yani yönetmenin metni aşağı akışta tamamen kaybolmuyor olabilir. Ama bu LLM'in anlatımı kullanmasına bağlı, ve sinopsis onayı (yönetmen "kısalmış metni onaylıyor") zinciri bağlıyor. **Hipotez, canlı izlenecek:** Sahne listesinde 17 pik noktanın ipuçları (özellikle süre, kadraj) korunuyor mu?
  - UI sözü: "Anlatım & Özet" sekmesi "bir cümle, bir paragraf, sinopsis ya da tam senaryo yazabilir veya yapıştırabilirsiniz" diyor, ama dört tür için tek yol var.
- **Etki:** Yönetmenin kendi planını yazdığı (ya da kendi senaryosunu yüklediği) en değerli durumda hat bilgi kaybediyor ve yönetmeni, yazdığının küçük bir özetini onaylamaya zorluyor. Güvensizlik ve emek kaybı.
- **Önerilen çözüm (onay bekliyor):**
  1. Anlatım kaydında **girdi türü algılama** ve görünür rozet: Fikir / Sinopsis / Plan listesi (N satır, N kimlikli) / Tam senaryo (slugline sayısı). Yönetmen değiştirebilir.
  2. Türe göre yol: Plan listesi ve tam senaryo için sinopsis **sıkıştırma adımı yok**: kaynak metin değişmez kalır, pik satırlarından doğrudan plan ve sahne oluşturulur (kimlik, başlık, açıklama, "X sn" süre, "(Revize)" notu). Yönetmen sinopsis yerine **sahne/plan listesini** onaylar. Sinopsis yalnız türetilmiş kısa özet olarak kalır. Fikir türü bugünkü yoldan gider.
  3. Sekmede açık metin: "Algılandı: 17 maddelik plan listesi. Metniniz özetlenmeyecek, doğrudan plan ve sahneye çevrilecek."
  4. Bir koruma testi: yapılandırılmış girdideki çekim ipuçları (süre, kadraj, ses) plana ulaşmalı.
- **Yeniden test:** Bu filmin anlatımı yapıştırılınca "Plan listesi 17/17" rozeti, 17 plan (sh01b dahil), `sc03_sh01` süresi 3.75 sn, 22 ipucundan en az 20'si planlarda.

### F7 (P2, akış; yönetmen önerisi): Brief sırası "Temel Bilgiler -> Hikâye Zinciri (anlatım dahil) -> Yaratıcı Ayrıntılar -> Lisans" olmalı
- **Yönetmen önerisi:** Önce temel bilgiler sorulmalı, sonra "Filminizi anlatın" gelmeli ve hikâye zinciri bunun tamamını kapsamalı.
- **Kanıt (kısıtlar hikâyeden önce bilinmeli):**
  - Hikâye hattı Brief'ten **Süre hedefi**'ni okuyor (`_senaryo.py:516-570`, `brief_hedef_sure`).
  - Brief kaydı `shotlist.json` içindeki **en-boy oranını** da yazıyor (canlı: 17:06'da `aspect: 21:9`).
  - **Canlı kanıt:** amat-v03'te ilk sinopsis 16:52:31'de üretildi; Süre hedefi 17:06'ya kadar boştu (`brief.md` şablondu). Yani ilk sinopsis, kısıtlar bilinmeden üretildi.
  - Gösterim bölgesi/H3 kapısı çekimi kilitliyor.
- **Denge:** "Brief'ten öner" (anlatımdan temel bilgileri doldurmak) uzman olmayan kullanıcı için tek-tuş hedefinin parçası. Temel Bilgiler öne alınırsa bu kolaylık kaybolmamalı: alanlar akıllı varsayılanla gelsin, anlatımdan sonra "Anlatımdan öner" yalnız boşları doldursun.
- **Yönetmen eki (17:2x):** "Temel Bilgiler zaten ilk ve en önemli kapıyı oluşturuyor: tür, ölçek vb." Doğrulama: brief şablonunda **açık bir "Tür/Format" alanı yok** (Amaç serbest metin, "Platform ve en-boy" tek satır). B16 dramaturji paketi (film-3-perde, reklam-av, dikey-9-16) `senaryo.json`'da tutuluyor ve **arayüzde seçilemiyor**. Yani "tür" bugün hiçbir şeyi yönlendirmiyor.
- **Genişletilmiş öneri:** Temel Bilgiler'e **Tür** (fragman, kısa film, reklam, klip, belgesel) ve **Ölçek** (süre, en-boy, tahmini plan sayısı/tempo) eklensin. Seçim aşağı akışı belirlesin: dramaturji paketi otomatik seçilsin, süre bütçesi (süre / ortalama plan süresi) hikâye üretimine ve plan listesi denetimine girsin ("1 dk, 17 plan: ortalama 3,5 sn" tutarlı mı?), bölge/H3 kapısı erken görünsün.
- **Tasarım onaylandı (yönetmen, F6 bitince geliştirilecek):** Etkileşimli taslak sunuldu ve beğenildi. Kararlar: (1) Gösterim bölgesi Temel Bilgiler'e taşınır, H3 lisans kabulü Lisans sekmesinde kalır. (2) Tür listesi: Fragman, Kısa film, Reklam, Klip, Belgesel, **Sosyal medya** (yönetmen isteği). Sosyal medya: en-boy 9:16, dramaturji paketi `dikey-9-16` otomatik, "Yayın hedefi" seçici (Instagram Reels, YouTube Shorts, TikTok, X, LinkedIn) varsayılan en-boy ve süre sınırı getirir; platform sınırları düzenlenebilir ve uygulamadan önce güncel değerler doğrulanmalı. Gelecek fikri (F7 dışı): film bitince `sosyal-merkez` bağlayıcısına taslak gönderme, her seferinde yönetmen onayıyla. (3) Eski filmlerde yeni alanlar boşsa varsayılan "Kısa film", hiçbir şey değişmez. (4) Tür seçimi dramaturji paketini otomatik seçer. (5) Süre bölü plan sayısı ortalama plan süresini gösterir, sıra dışıysa uyarır. (6) Temel bilgiler (özellikle süre) sonradan değişirse hikâye zinciri "güncelle?" işareti alır.
- **Önerilen çözüm (onay bekliyor):** Sekmeler: 1 Temel Bilgiler (amaç, süre, platform/en-boy, GPU bütçesi, gösterim bölgesi), 2 Hikâye Zinciri ("Filminizi anlatın" + tür algılama + sinopsis/plan listesi + sahneler + senaryo + bağlantı, tek adım göstergesiyle), 3 Yaratıcı Ayrıntılar ("Senaryodan öner"), 4 Yayın & Lisans (H3 kabulü). Temel bilgiler sonradan değişirse (özellikle süre) hikâye zinciri "güncelle?" işareti alsın.

### F8 (fikir, fizibilite değerlendirildi, onay bekliyor): Sosyal Merkez entegrasyonu
- **Kaynak (salt okunur incelendi):** `~/dev/lab/SosyalMedyaManagement` (git 79d055b). Tauri masaüstü uygulaması (Rust `src-tauri` + Vite/React), 3 ikili: `sosyal-merkez`, `sosyal-merkez-cli` (accounts, connect, schedule, publish, comments, analytics, report), `sosyal-merkez-mcp` (stdio, 13 araç). SQLite, zamanlayıcı, platformlar (YouTube, Instagram, Facebook, LinkedIn, TikTok), platform başına prompt dosyaları (`prompts/*.md`), yerel MLX asistanı, `audit_log` ve `agent_actions` (ajan atfı), insan onayı (`approve_post`), `dry_run` ve toplu işte `confirm`. Sırlar Keychain/kasada, ajana verilmiyor.
- **Sözleşme:** `create_draft(account_id, kind, body, media_paths[], scheduled_at?, dry_run)`; `kind`: post|video|reel|short.
- **Uyarı (uygulamanın kendi belgesi `docs/manual-gates.md`):** TikTok scope adı, Meta Graph API sürümü (v19.0) ve Meta yayın kimliği canlı doğrulanmamış. "Bağlandı/çalışıyor" iddiası canlı doğrulama olmadan üretilmemeli.
- **Önerilen yol (Faz 1, gevşek bağlantı):** FilmFactory son adımında (Lisans ve Teslim) "Sosyal Merkez'e taslak gönder" düğmesi: 9:16 kesim + FilmFactory'nin ürettiği başlık/açıklama + AI etiketi ile `create_draft` (MCP stdio, varsayılan `dry_run`). FilmFactory **asla `publish_post` veya CLI `publish`/`schedule` çağırmaz**; yayın ve onay Sosyal Merkez'de, yönetmende kalır. Hesap sırları FilmFactory'ye girmez.
- **Kapılar:** B16 `ai-seffaflik` ve lisans raporu geçmeden gönderim yok; her gönderim açık yönetmen tıklaması (dış sisteme yazma). `h3_lisans_kabul`/`--kapi-atla` otomatik geçilmez.
- **Faz 2 (isteğe bağlı):** Sosyal Merkez analizlerini salt okunur geri okuyup `ogrenilenler.md` önerisine çevirmek (hangi kanca tuttu).
- **Önerilmeyen:** İki uygulamanın modüllerini birleştirmek (Rust/Tauri ile Python/FastAPI, çift sır yönetimi, iki arayüz).
- **Risk:** Her iki taraf yerel MLX-Serve'i (11234) kullanıyor, RAM dar (48 GB). Başlık üretimini aynı anda çalıştırmamak gerek.

### Canlı ürün doğrulaması (izole, 17:25-17:40; 8744 portu, geçici `smoke-test` filmi, yönetmenin 8742 sunucusu ve `amat-v03` filmi etkilenmedi)
- **F1/F2/F3 yeni filmde doğrulandı:** yeni film Brief=`Sıradaki`, Ses ve Miks=`Bekliyor`, pilot çubuğu varsayılan açık ("Otomatik pilot ▴").
- **F6 uçtan uca doğrulandı (gerçek arayüz):** 17 maddelik plan yapıştırılınca anlatım diske kaydoldu ve tür `plan_listesi` (otomatik) yazıldı; rozet "Algılandı: Plan listesi (17 satır, 17 kimlikli)". Hikâye Zinciri'nde "Metniniz özetlenmeyecek" açıklaması, önizleme "17 plan, 17 sahne yazılacak" (`sc03_sh01b` dahil, atlanan yok), onayla-ve-yaz sonrası diskte: 17 plan, `sc03_sh01` süre 3,75 sn (anlatımdaki not), `kaynak_satir` korunmuş, 17 sahne `kaynak: plan_listesi`, `onaylar: {}`, zaman damgalı `.v1.bak` yedeği. Adım çubuğu güncellendi (3/13).
- **Gözlem (P3):** Hikâye paneli açılırken hikâye yüklenene kadar kısa süre eski eylemi ("Sinopsisi yaz") gösteriyor, sonra doğru eyleme dönüyor.
- **Gözlem (P2, F7 ile ilgili):** Açıklaması olmayan satırlara varsayılan 4,0 sn veriliyor. Toplam 67,75 sn; "1 dk" hedefiyle %13 sapma. Ölçek/tempo denetimi (F7) bunu yakalamalı.
- **F6 sonrası tuzak (P2):** Anlatımı F6'dan önce kaydedilmiş filmlerde (ör. `amat-v03`) kayıtlı tür yok: rozet anlık algılayıp "Plan listesi" gösterir, ama otomatik pilot kayıtlı tür arar ve eski (sıkıştıran) yoldan gider. F7 backend ajanı bunu giderecek: taze zincirde tür yoksa pilot başlangıcında algıla ve kaydet.
- **Test düzeltmesi:** `gui/backend/tests/conftest.py` dış GPU süreci algılamasını makineden bağımsız yapıyor (`pgrep -f sd-cli` komut satırında o kelime geçen her süreci yakalar; tam koşuda `oto/start` sahte 409 verebiliyordu). Gerçek algılamayı sınayan test `gpu_algilama_gercek` işaretiyle istisna.

### Uçtan uca deneme: "Yedi Saniye" (gerçek arayüz, 8742, `Filmler/yedi-saniye`, yönetmen yokken, yetki: "izin almana gerek yok, süreci sen tamamla")
- **Akış:** Yeni film, Temel Bilgiler 5/5 (Tür Kısa film, 7 sn, 1 plan, YouTube 16:9, TR, 1 saat), anlatım (tek cümle, 29 kelime), "AI ile Üret (Durak 1)". H3 lisansı bilerek verilmedi; çekim motoru "Kodla üret (CPU Canvas)" seçildi.
- **F10 (P1, bulundu ve düzeltildi): Pilot her taze filmde `baglanti` adımında duruyordu.** `oto._baglanti_sorunu_var` "plansız sahne"yi `sayilar.plan > 0` ise hata sayar (plan taslağı sonra üretileceği için hiç plan yokken değil), ama yeni film şablonundaki **yer tutucu plan** sayıyı 1 yapıyordu (F5'in yarım kalan hâli). Düzeltme: `_senaryo.baglanti` yeni üst düzey `gercek_plan` (şablon planlar hariç) döndürür, `oto` onu kullanır. Canlıda doğrulandı: `baglanti` geçti.
- **F11 (P1, düzeltildi): Sahne listesi Süre hedefini ve Tahmini plan sayısını görmüyordu.** 7 sn, 1 plan için 6 sahne (toplam 38 sn) üretildi. Düzeltme: `sahne_tavani(olcek)` (plan sayısı, yoksa süre/2 sn) ve modele ölçek ipucu. Canlıda doğrulandı: 1 sahne.
- **F12 (P1, düzeltildi): Kod motorlu plan pilotta storyboard kapısını hiç geçemiyordu.** `_kapi.niyet_durumlari` her planın niyet onayını arıyor, pilotun otomatik niyet adımı yalnız `h3` planlarına yazıyor. Düzeltme: h3 olmayan planlar niyet kapısından muaf.
- **F9 (P1, kök neden bulundu ve düzeltildi): "GPU meşgul: sd-cli (MiniMax H3) (PID …)" yanlış alarmı.** `pgrep -f "sd-cli"` komut satırında o kelime geçen **her süreci** yakalar (komutu çalıştıran kabuk dahil) ve yalnız kendisini dışlar. Eşzamanlı sorgularda ve metinde "sd-cli" geçen komutlarda 200/200 sahte alarm, canlıda Durak 2 başlatılamadı. Düzeltme: desenler bracket hilesi ve ikili adına sabit (`(^|/)[s]d-cli( |$)`), eski desen 200/200, yeni 0/200. Testler `gpu_algilama_gercek` işaretiyle.
- **F13 (P2): Süreklilik aynı varlığı iki kimlikle kaydediyor** (`turuncu_kure`+`orange_sphere`, `karanlik_studyo`+`dark_studio`, `gece`+`night`); ikisi için ayrı referans görseli ve ayrı 3B model (`.glb`) üretildi, GPU işi iki kez. Sebep (hipotez): `oneri-terfi` geçiş 1 TR serbest beyanlarını terfi ettiriyor, `sureklilik` adımı LLM ile EN kimlikleri ayrıca ekliyor. Düzeltilmedi.
- **F14 (P3): Durak 2 onay kartı "tahmini GPU ~0,0 dk, GPU gerektiren adım yok" diyor** oysa `besteci uret` (ACE-Step) GPU kullanır.
- **F15 (P2): Bellek ön kontrolü (412) H3 eşiğini H3 olmayan filmde de uyguluyor** ("kullanılabilir RAM en az 24 GB", "MLX-Serve en fazla 4 GB"). MLX-Serve modeller `unloaded` olduğu hâlde 5,5 GB tutuyordu; "RAM/Modelleri Boşalt" (0 model) serbest bırakmadı, çözüm sunucuyu yeniden başlatmaktı. Öneri: "Boşalt" modeller bitince süreci de geri başlatsın ya da kapı H3 olmayan planda gevşesin.
- **F16 (P3): Pilot çubuğu anlatım kaydından sonra kendiliğinden yenilenmiyor** ("Yenile" gerekir). **F17 (P2): Projeler listesi kartları `STATE.md` özetini okuyor** ("1 plan, Aşama 0 Brief" bayat).
- **Operasyon notu:** MLX-Serve sunucu süreci (uygulamanın çocuğu) öldürülünce uygulama onu yeniden başlatmadı; `mlx-serve serve --port 11234 --host 127.0.0.1 --log-level info --model-dir ~/.mlx-serve/models` ile elle başlatıldı (35 MB). Uygulama arayüzü (MLXCore) açık.

#### Uçtan uca sonuç (Yedi Saniye, 18:19): teknik olarak GEÇTİ, içerik brife TAM UYMUYOR
- **Zincir:** Brief -> sinopsis -> sahneler (1) -> senaryo -> süreklilik -> bağlantı -> plan -> niyet -> kaynaklar -> referanslar -> keyframe -> ses taslağı -> storyboard tahtası (Durak 1, `kaynak: otomatik` onaylar) -> müzik (ACE-Step, 1 cue) -> ses efektleri -> kod çekimi (3B) -> kurgu (Durak 2) -> master -> lisans (Durak 3). H3 lisansı verilmedi (motor: kod).
- **Ölçülen çıktılar:** take 1920×1080 24 fps **7,000 sn**; kaba kurgu v2 görüntü+ses 7,0 sn; **master `08_teslim/masters/yedi-saniye_1080p_ai_LOOK0.mp4`: HEVC 10-bit, 1920×1080, bt709, 7,000 sn, görüntü+ses, -14,2 LUFS, tepe -2,6 dBFS**; `LICENSE_REPORT.md` ("kritik engel yok", H3: HAYIR, müzik MIT ticari OK), `rights.json`, `kunye.txt`, `13-delivery-checklist.md`.
- **İçerik (dürüst):** İlk take ("pafta" varsayılan şablonu) bir bilgi kartıydı (başlık, açıklama, tel kafes), anlatılan sahne değil. `sahne3d` şablonuna geçince gerçek 3B sahne çıktı (karanlık stüdyo, zemin, gölge, yavaş yakınlaşma) ama **iki küre** (yinelenen süreklilik kimlikleri, F13 görsel kanıtı), küreler **bej, turuncu değil**, ışık saçmıyor, **yükselmiyor**. `sahne3d` ayarları (`kamera`, `ortam`, `kadraj`) nesne rengi/emisyonu/hareketi sunmuyor. Yani kod motoru bu anlatımı (hareket + ışık) karşılayamıyor; bunun için AI motoru (H3, lisans yönetmende) gerekir.
- **F18 (P2):** "Kodla üret" varsayılan `pafta` şablonu içerik filmi için yanıltıcı; plan anlatımlıysa varsayılan `sahne3d` olmalı ya da arayüz şablon seçtirmeli. **F19 (P2):** `sahne3d` nesne rengi, emisyon ve plan `action`'ındaki hareketi (yükselme) kullanmıyor.
- **B13 (kapı raporları) canlıda doğrulandı:** pilot çubuğunda "kapılar" uyarıları (Look DNA kilitsiz, keyframe yok, take seçimi blok, edit.json boş, teslim master yok) göründü.
- **Düzeltilen ve canlıda doğrulanan:** F9 (pgrep sahte "GPU meşgul"), F10 (`baglanti` yer tutucu plan), F11 (sahne sayısı ölçeği), F12 (kod planı niyet kapısı). Düzeltilmeyen: F13 (yinelenen kimlikler), F14, F15, F16, F17, F18, F19.

### F9 (P2, hipotez): Dış GPU süreci algılaması gevşek eşleşiyor
- `guards.py:35-40` `pgrep -f "sd-cli"` ve `"mflux-generate"`: komut satırında bu kelimeler geçen **herhangi** bir süreci (bir kabuk, bir ajan oturumu) GPU işi sanabilir ve `oto/start` ya da GPU kirası için 409 verebilir. Tam koşuda tekrarlı sahte 409 gözlendi (üç farklı oturumda). Kök neden canlıda doğrulanmadı (şu an eşleşme 0). Önerilen düzeltme: ikili adına bağlı eşleşme (`pgrep -x` ya da `(^|/)sd-cli( |$)`). Onay bekliyor.

### Olumlu gözlem
- Brief sayfası engel nedenini açıkça yazıyor ("2 eksik adım: Gösterim bölgesi, H3 lisansı"), bir sonraki adım düğmesi var ("Yayın & Lisans →"), kaydedilmemiş durum rozeti var. UI/UX denetim ölçütüne uyuyor.

## Kapanış: F13–F21 (2026-11-30)
- F13–F19 + F8 (mock) kodla kapatıldı; tam pytest rc=0, frontend tsc/vitest 181/build temiz, ruff temiz.
- F15 bellek mesajı, F17 proje kartları, F21 aşağı açılan özel Select canlı doğrulandı.
- F20: Tür=Sosyal medya + Yayın hedefi=Instagram Reels seçilip kaydedilince en-boy 9:16, Platform ve Süre (30 sn) otomatik yazıldı, shotlist aspect=9:16 (canlı kanıt).
- Açık: F8 gerçek Sosyal Merkez ile canlı kullanım yapılmadı (yalnız mock); Reels/TikTok/X/LinkedIn limitleri `dogrulandi:false`.

## F22 (not, uygulanmadı): Brief "1. Filminizi anlatın" + "Hikâye" alanı dağınık
- Kaynak: yönetmenin AMAT v3 testi, ekran görüntüsü (2026-11-30).
- Gözlem: Anlatım kutusu, Tür rozeti, "Metniniz özetlenmeyecek" açıklaması, ardından Hikâye kartı (Sinopsis/Senaryo/Bağlantılar sekmeleri), PlanIceAktar kutusu (onay kutusu + düğme) ve sinopsis metni alt alta yığılıyor. Aynı uyarı metni iki yerde tekrar ediyor ("özetlenmeyecek"). Plan listesi algılandığında sinopsis sekmesi hâlâ model özeti gibi görünüyor, kafa karıştırıcı.
- İstek: bu alan derli toplu olmalı; sekmeli tek bir yapı kurulabilir (örn. Anlatım | Sinopsis | Senaryo | Plan | Bağlantılar), girdi türüne göre ilgili sekme öne çıksın, tekrar eden açıklamalar tek yerde toplansın.
- Durum: yalnız not. Yönetmen testini bitirene kadar hiçbir değişiklik yapılmayacak.

## F23 (not, uygulanmadı): Plan listesinden gelen sekans kartları yetersiz (amat-v03, salt okuma analizi)
- Kaynak: yönetmenin ekran görüntüsü (sahne kartları: başlık + özet + boş Ortam/Müzik/Efekt) ve `amat-v03/02_senaryo/senaryo.json`, `03_previz/shotlist.json` incelemesi.
- Bulgu: 17 sahne kartının hepsinde yalnız `baslik` ve tek cümlelik `ozet`/`olay` dolu (plan listesi satırı kelimesi kelimesine, tasarım gereği). `mekan`, `saat`, `slugline` 17/17 boş; `karakterler`, `nesneler` 17/17 boş; `ses.ortam/muzik/efekt` 17/17 boş; `replik` yok; `sure_sn` 16/17 sıfır. Shotlist'te `location`/`characters` 17/17 boş; süre hepsi 4.0 sn (varsayılan), kullanıcı süresi değil. `continuity.json` içinde `characters`/`locations`/`time_of_day` boş.
- Sonuç: Metin, sahneyi anlatmak için yeterli ama üretim hattı için yetersiz. Plan listesi metinde adı geçen kimlikleri (Deli Marangoz, Süleyman Reis, Diyavol Paşa, Miço, AMAT, Galata Kulesi, Kasımpaşa rıhtımı, ambar, kaptan kamarası) sahne alanlarına ve süreklilik kaydına taşımıyor. "17 kimlik" rozeti kimlik saydığını söylüyor ama sahne kartlarında kimlik alanı boş kalıyor. Sonraki adımlar (süreklilik, keyframe, bağlantı denetimi) bu yüzden boş kimlikle ilerler.
- Eksikler (öncelik sırasıyla):
  1. Karakter/mekan/saat/nesne çıkarımı: plan metninden yalnız metinde geçen adları `yeni_oneriler`e yazmak (uydurma yok), yönetmen onayıyla `continuity.json` kimliğine bağlamak.
  2. Yönetmenin yazdığı kamera/ışık ipuçlarını ("arkadan takip", "üç çeyrek profil", "gerçek alevli çok loş gaz lambası", "kamera yaklaşımı") ayrıştırmak: şu an `size/angle/move` "taslak" varsayılan (Wide shot, eye level, slow push-in) ve bu ipuçlarını yok sayıyor.
  3. "(Revize)", "(Yeni Pik)", "Uzun 3.75 sn" gibi etiketleri yorumlamak: 3.75 sn yalnız plan 10'a yansımış, diğer etiketler yalnız başlıkta kalmış.
  4. Süre: kaynakta açık süre yoksa 4.0 sn varsayılan olduğunu kartta açıkça göstermek.
  5. Ses alanları boş kalabilir (kaynakta yok), ama kartta "kaynakta yok" diye işaretlenmeli ki yönetmen doldurması gerektiğini anlasın.
- Durum: yalnız not. Yönetmenin toplu değerlendirmesinde ele alınacak; testi bitene kadar değişiklik yok.

## F24 (not, uygulanmadı): Görsel süreklilik sayfası UI/UX gözlemleri (amat-v03, yalnız ekran görüntüsü, kodda doğrulanmadı)
- Kaynak: yönetmenin ekran görüntüsü (Karakterler sekmesi, Look DNA, 3B Set / Kat Planı / Poly Haven).
- G1. Kimlik sekmeleri boş: Karakterler 0, Mekânlar 0, Nesneler 0, Günün saatleri 0, çünkü plan listesi girdisi adları süreklilik kaydına taşımıyor (bkz. F23). Kullanıcı 17 adı kendisi yazdığı hâlde sayfa "henüz yok" diyor.
- G2. Boş durum metni "Yukarıdaki 'Brief'ten öner' ile doldurulabilir" diyor; öneri düğmesi ve bilgi şeridi sayfanın üstünde, görüntüde kırpık. Boş durumda ana eylem ("Brief'ten öner") metnin içinde bir cümle olarak kalıyor, düğme olarak yanında değil.
- G3. Dört sıfır sayaç (kayıt, kilitli, seçim bekliyor, önizlemesiz) + soluk "Tüm önizlemeleri üret (0)" düğmesi boş durumda gürültü; kayıt yokken gizlenmeli ya da tek satıra inmeli.
- G4. Look DNA 9+ alanın hepsi boş ve "Taslak": brief/senaryodan (dönem 1670, gece, sis, loş mum ışığı) öneri gelmiyor. En-boy oranı örneği "2.39:1" sabit ipucu; filmin brief'teki en-boy oranıyla çelişebilir, ipucu brief'ten gelmeli.
- G5. "Kaydet" ile "Kilitle" arasındaki tek kilit notu alanı iki eylemi ayırt ettirmiyor; Kilitle soluk (pasif) görünüyor, nedeni (not yok / kayıt yok) yazılmıyor.
- G6. Sağ kolonda 3B Set, Sahne Kat Planı ve Poly Haven aynı görsel ağırlıkta; "Kayıtlı mekân yok" iken Sahne Kat Planı s01 seçimi ve "SVG kat planı / SVG + Blender" düğmeleri etkin görünüyor (mekânsız plan üretilir mi?). İleri düzey araçlar ana akışı gölgeliyor; katlanır "Gelişmiş" grubu daha uygun.
- G7. Düzen: iki sütunun yükseklikleri dengesiz (Poly Haven kartı kısa, sağ alt boş), sayfa altında büyük boş alan; görüntünün sağ kenarında ikinci bir panel/kaydırma çubuğu kırpık görünüyor (genişlik taşması olabilir, doğrulanmalı).
- Durum: yalnız not. Yönetmenin toplu değerlendirmesinde ele alınacak; testi bitene kadar değişiklik yok.

## F25 (not, uygulanmadı): "Brief'ten öner" (Görsel süreklilik) 17 planlık filmde sessizce başarısız (amat-v03)
- Belirti: yönetmen "Brief'ten öner"e tıkladı, sonuç yok. 8742 günlüğü: `POST /api/projects/amat-v03/continuity/draft` iki kez 502 Bad Gateway.
- Kod izi: `ContinuitySuggest.ask` -> `routes/projects.py::post_continuity_draft` -> `continuity_draft.draft_continuity` -> `_sureklilik.oner`. `oner` modele `max_tokens: 2400` sabitiyle JSON şema (`SEMA`) isteği gönderiyor; yanıt `json.loads` ile okunuyor, `ValueError` yakalanınca `OneriHatasi(502, "Dil modelinin yaniti okunamadi; tekrar deneyin.")`.
- Kök neden (aynı istek elle yeniden üretildi, salt okuma): model yanıtı `finish_reason = length`, completion_tokens = 2400/2400. JSON `plan_baglari` bölümünün ortasında (sc03_sh01b civarı) kesiliyor, bu yüzden ayrıştırma düşüyor. Kimlik grupları (3 karakter, 7 mekân, 5 nesne, 2 zaman) kesilmeden önce eksiksiz yazılmıştı; kayıp yalnız son bölümde. `finish_reason` hiçbir yerde kontrol edilmiyor (`_sureklilik.py`, `_yorumcu.py`, `_mlx_istemci.py`'de eşleşme yok).
- Neden şimdi: bütçe plan sayısına göre ölçeklenmiyor. Her kimlik için İngilizce `tarif` + Türkçe `tr` (~100-130 token), artı 17 planın her biri için `plan_baglari` satırı (~40 token), artı kilitler, `gorsel_kurallar`, `kurallar_tr`. 17 planlı filmde toplam 2400'ü aşıyor. Önceki 7 sn ve 3-5 planlık denemeler sığdığı için görünmedi. Sıcaklık 0 olduğundan "tekrar deneyin" tavsiyesi hiç işe yaramaz (aynı sonuç).
- Kullanıcıya yansıma: hata `notify` ile geçici bildirim olarak çıkıyor ve metin ("yanıtı okunamadı, tekrar deneyin") gerçek nedeni (kesilme) söylemiyor; kalıcı bir hata/boş durum kartı yok.
- Ek içerik gözlemleri (kesilmiş yanıttan): "Miço" (sc03_sh06) karakter olarak çıkmadı; "Altin_Kum_Saati" ASCII yazım; "Gemi_Güverte", "Kalyon_İç_Alanları" ve "58_Toplu_Kara_Kalyon" birbirine yakın/yinelenebilir kimlikler; "Galata_Kulesi_ve_Haliç" iki mekânı tek kimliğe birleştiriyor.
- Önerilen düzeltmeler (yapılmadı): (1) `max_tokens`'ı plan ve kimlik sayısına göre hesapla (örn. taban + n_plan x ~60 + kimlik x ~150, bağlam sınırına kadar). (2) `finish_reason == "length"` kontrolü: dürüst mesaj ("yanıt kesildi") ve otomatik ikinci deneme, ya da çağrıyı ikiye böl (önce kimlikler, sonra yalnız `plan_baglari`). (3) Kimlik grupları tamsa kesik JSON'dan kurtarma: `plan_baglari`ı at, uyarı ekle, kimlikleri sun. (4) Arayüzde hatayı geçici bildirim yerine kartta kalıcı göster. (5) 17 planlı fixture ile regresyon testi (sahte `gonder` `finish_reason: length` döndürsün).
- Durum: yalnız not; yönetmenin testi bitene kadar kod değişikliği yok. Etkilenen akış yönetmenin elle ekleme yoluyla (+ Karakter ekle) geçici olarak aşılabilir.

## F26 (not, uygulanmadı): Toptan süreç analizi, "akış yok, deneme yanılma ile buluyorum" (amat-v03, 2026-11-30)
Kanıt: `amat-v03/STATE.md` (durum.py), `GET /api/projects/amat-v03/oto` (19 adım), `onaylar.json`, `hikaye.json`, `senaryo.json`, `shotlist.json`, 8742 günlüğü, F1-F25.

### Çekirdek bulgu
Üç ayrı "neredeyim" modeli elle ayrı ayrı tutuluyor ve birbiriyle çelişiyor:
1. STATE.md / durum.py: 11 aşama (0 Brief ... 10 Arşiv). Şu an "Sıradaki tek adım: 1 Mimari: logline ve karakter bible'ini yönetmenle doldur" diyor ve "hikaye zinciri atlandı: senaryo taslak ama 0 keyframe / 17 plan üretilmiş" uyarısı veriyor (F5'in plan listesi yolundaki tekrarı: planlar yönetmenin listesinden geldi, atlanan bir şey yok).
2. Pilot (oto.py): 19 adım, 3 durak (D1: 13, D2: 4, D3: 2). Aynı anda "Öneri hazır (Senaryo)... onaylayabilirsiniz" diyor. Sıra: senaryo -> süreklilik -> bağlantı -> plan taslağı..., oysa `_sureklilik.py` başlığı süreklilik önerisinin senaryodan ÖNCE çalıştığını söylüyor.
3. Arayüz üst çubuk: 10 adım (Brief, Görsel süreklilik, Niyet & Storyboard, Müzik, Ses & Miks, Çekim, Dailies, Kurgu, 4K Master, Lisans) + Brief sayfasında kendi 4 sekmesi + "Hikâye Zinciri ->" ve "Görsel Sürekliliğe Geç ->" düğmeleri.
Adlar da tutmuyor (Süreklilik önerisi = pilotta "mimari" sekmesi = çubukta "Görsel süreklilik" = STATE'te "2 Görünüm ve ses dünyası"). Sonuç: yönetmen "şimdi ne yapmalıyım" sorusuna üç farklı cevap alıyor.

### Bu oturumda yaşanan kırılmalar (kanıtlı)
- Girdi: plan listesi doğru algılandı (F6) ama yalnız metni taşıdı; mekân/saat/karakter/nesne/ses/süre 17/17 boş (F23). Yani yeni giriş yolu eklendi, onu sonraki adımların beklediği zenginliğe çeviren köprü adım eklenmedi.
- Süreklilik: "Brief'ten öner" 17 planda token sınırı yüzünden 502 (F25); hata nedeni söylenmiyor, "tekrar deneyin" aynı sonucu verir.
- Zincirleme tıkanma: süreklilik boş -> `kaynaklar` "Süreklilik bekleniyor", `referanslar` "Kimlik yok", `niyet` 0/17, `keyframes` 0/17, `storyboard_tahta` hepsi bekliyor. Tek bir LLM çağrısı 7 adımı kilitliyor ve ekranda kurtarma yolu görünmüyor (elle ekleme gizli).
- Onay: `onaylar.json` boş; "senaryo hazır, onay bekliyor", "niyet 0/17 onaylı"; neyi, nerede, hangi sırayla onaylayacağınız belli değil.
- Gürültü: "19 yaratıcı gramer uyarısı (engellemez)", yanlış "zincir atlandı" uyarısı; gerçek engelle sahte uyarı ayırt edilemiyor.
- Sayfa düzeni: Brief tek sayfada yığın (F22), süreklilik sayfası boş durumda sayaç/araç gürültüsü (F24).

### Kök nedenler (süreç düzeyi)
K1. Tek doğruluk kaynağı yok: adım tanımı üç yerde (durum.py, oto.py, frontend) elle yazılı.
K2. Yan girişler ana hatta bağlanmadı: plan listesi, tam senaryo, sosyal profil gibi girişler eklendi; her biri için "hangi adımlar atlanır, hangi alanlar nasıl doldurulur" tablosu yok.
K3. LLM adımları dürüst başarısızlık/kısmi sonuç sözleşmesine sahip değil (sabit bütçe, finish_reason kontrolsüz, geçici bildirim).
K4. Bağımlılık tıkanması: bir adım başarısızsa aşağıdakiler "bekliyor" kalıyor; elle geçiş/atla seçeneği ve nedeni görünmüyor.
K5. Arayüz araç/artifact odaklı (sekmeler), yönetmen görev odaklı değil ("Şimdi: X. Neden: Y. Sonra: Z.").
K6. Doğrulama kapsamı: benim uçtan uca denemem 7 sn, tek planlı sentetik filmdi; 17 planlı Türkçe plan listesi gerçek yolunu ve ölçek davranışını sınamadı. F13-F21'i "kapandı" derken bu açık vardı.

### Önerilen onarım sırası (yapılmadı; yönetmen testini bitirince tasarım gösterilecek)
0. Acil: F25 (bütçe+finish_reason+kalıcı hata), F23 (plan listesinden kimlik/kamera çıkarma, kaynakta yoksa "kaynakta yok" işareti).
1. Tek iş akışı tanımı: `workflow.json` (adım id, ad, kapı, girdi, çıktı, sahibi: yönetmen/AI/otomatik, sekme, atlanabilir mi, girdi türüne göre atlama kuralı). durum.py, oto.py ve arayüz çubuğu bundan türesin; ad çelişkileri biter.
2. "Şimdi ne yapmalıyım" kartı: tek sıradaki eylem, neden, neyi bekliyor, alternatif (elle/atla).
3. Her LLM adımı için standart sözleşme: bütçe ölçekleme, kesilme tespiti, kısmi sonuç, kalıcı hata kartı, elle devam yolu.
4. Brief sayfası sekmeli yeniden düzen (F22) ve süreklilik boş durumu (F24).
5. Kabul testi: AMAT benzeri 17 planlı plan listesi fixture'ı, sahte modelle CI'da uçtan uca; "tüm adımlar bir kez ilerler" ve "tek adım düşerse elle devam edilebilir".
- Durum: yalnız not.

## F27 (not, uygulanmadı): Görsel süreklilik sayfası sekme sırası ve çift "çekim dili" yeri
- Kod: `ContinuityForm.tsx` TABS = Karakterler, Mekânlar, Nesneler, Günün saatleri, Çekim dili ve kurallar (en sonda). `BriefView.tsx` sayfa altında, sekmeden bağımsız her zaman `LookDnaPanel` + `Blender3DPanel`(3B Set, Kat Planı, Poly Haven) gösteriyor.
- Bulgu 1 (sıra): "Çekim dili ve kurallar" sekmesi `Dönem ve dünya`, `Kamera dili`, `Renk dili`, `Ses`, "hiç görünmemesi gerekenler" ve kare denetim kurallarını (bakış yönü, anatomi, fizik) içeriyor. `Dönem ve dünya` yardım metni kendi başına "karakter, mekân, nesne ve karelerin hepsine eklenir" diyor; yani diğer sekmelerin girdisi. Ama en sonda ve gizli. İlk karar olması gereken şey son sırada (F1/F7 ile aynı ilke: temel kapılar önce).
- Bulgu 2 (çift yer): Kamera/ışık/renk iki ayrı yerde, iki ayrı kayıt düğmesiyle: sekmedeki `capture_lock`/`grade_lock` ve sayfa altındaki Look DNA (kamera mizacı, alan derinliği, en-boy, hareket sınırı, renk nötrlüğü, ışık yönü, kontrast, sıcaklık, gölge). Üretim yolunda ikisi de okunuyor (`cekim_kuyrugu.py` hem Look DNA hem `capture_lock`). Hangisinin öncelikli olduğu kullanıcıya gösterilmiyor (kod düzeyinde öncelik ayrıntısı doğrulanmadı).
- Bulgu 3 (en-boy üç yerde): Brief "Platform ve en-boy oranı" (Sinema 21:9), Look DNA "En-boy oranı" (ipucu 2.39:1) ve pilot `aspect_ratio` (21:9).
- Bulgu 4: 3B Set/Kat Planı/Poly Haven mekân gerektiriyor ama mekân yokken de görünür (F24 G6).
- Öneri (yapılmadı): sıra = 1 Dünya ve çekim dili (Dönem, Kamera dili, Renk dili, Ses, Yasaklar, Look DNA tek bölümde) -> 2 Karakterler -> 3 Mekânlar (3B/Poly Haven "Gelişmiş" altında) -> 4 Günün saatleri -> 5 Nesneler -> 6 Kare denetimi (bakış yönü, anatomi, fizik). Boş filmde ilk sekme açılır. Look DNA ile kilitleri tek yerde birleştir, öncelik etiketi göster, en-boy tek kaynaktan (brief) okunsun.

## Dalga 1 uygulama kaydı (2026-11-30, onaylı kontrat; commit bekliyor)
- F25: `_sureklilik.cikti_butcesi(n)` (2400 + 130 x (plan-6), tavan 8000; 17 planda 3830). `finish_reason=length` algılanır: kimlikler tamsa `plan_baglari` atılıp uyarıyla kurtarılır, değilse bütçe 2 katına çıkarılıp bir kez yeniden denenir, hâlâ kesilirse "yanıt kesildi" 502 (yanıltıcı "tekrar deneyin" yok). Arayüz: hata `ContinuitySuggest` içinde kalıcı `role=alert` kartı + "Yeniden dene". Canlı kanıt (amat-v03 girdisi, gerçek model, hiçbir şey kaydedilmedi): 32 sn, 3 karakter, 5 mekân, 6 nesne, 1 saat, plan_baglari 17/17, uyarı yok.
- F23: `_senaryo.kimlikleri_sahnelere_yay` + `link_shots` bağlantısı: plana bağlanan mekân/saat/karakter, planlarını içeren sahnenin BOŞ alanlarına yazılır; dolu alana ve onaylı senaryoya dokunmaz, v1 yedek alır. Kapsam dışı kaldı: kamera ipucu ayrıştırma (mevcut `sahne_kapsama` takip/yakın/darbe anahtar kelimelerini zaten kullanıyor; "üç çeyrek profil" gibi ifadeler eklenmedi) ve "kaynakta yok" işareti (arayüz).
- F26 (kısmi): `durum.py` plan listesi/tam senaryo girdisinde plan sayısı yüzünden "hikaye zinciri atlandi" demez (keyframe varsa yine uyarır); hikaye zinciri varsa "1 Mimari" bible dosyası beklemez. Pilot sırası (senaryo önce, süreklilik sonra) ile durum.py sırası (görünüm önce, senaryo sonra) çelişkisi AÇIK (tam çözüm Dalga 2: workflow.json).
- F27: `ContinuityForm` sekme sırası Dünya ve çekim dili, Karakterler, Mekânlar, Günün saatleri, Nesneler; boş filmde ilk sekme açılır, kimlik varsa Karakterler. Look DNA bu sekmeye taşındı; en-boy ipucu brief'ten. 3B set/kat planı/Poly Haven "Gelişmiş" `<details>` altına alındı (mekân varsa açık). Kare denetim kuralları (bakış/anatomi/fizik) ayrı sekmeye taşınmadı, kural kartlarında kaldı.
- Testler: yeni `test_sureklilik_kesilme.py` (5), `test_kimlik_sahne_yayma.py` (4), `test_durum_plan_listesi.py` (3), `test_continuity_draft.py` (+1), frontend `ContinuitySuggest.test.tsx` (1), `ContinuityForm.test.tsx` (4). Frontend tsc temiz, vitest 186/186, build temiz.

## Dalga 2a uygulama kaydı: Brief sayfası sadeleştirme (F22, onaylı kontrat; commit bekliyor)
- Başlık: "Kapı açık" rozeti ve "Sekmelerden ilerleyin" alt yazısı kalktı; yerine tek durum cümlesi (`siradakiHikaye`: örn. "17 sahne hazır. Sıradaki: senaryoyu inceleyip onaylamanız.") ve tek ana eylem ("Senaryoyu incele" / "Görsel sürekliliğe geç" / "Sinopsise git" / "Anlatıma git"). Birincil düğme tek: kaydedilmemiş değişiklik varsa "Brief'i kaydet", yoksa ana eylem.
- Adım şeridi tıklanabilir; Bağlantı adımı "Kontroller sekmesinde". Bayat uyarısı eyleme döndü: "Gözden geçir" ve "Şimdilik yoksay".
- Hikâye kartı: plan listesi girdisinde sekmeler Plan listesi, Sahneler ve senaryo, Kontroller (diğer girdilerde Sinopsis, Senaryo, Kontroller); sahne varsa ilk açılan sekme sahneler. Dışarıdan sekme isteği (`tabIstegi`).
- Anlatım kartı: tek kısa açıklama + bilgi ipucu (ayrıntı), uzun metinde 6 satır + "Tamamını göster/Küçült"; tekrar eden "özetlenmeyecek" cümlesi bir yerde kaldı.
- Kontroller: kimlik sayıları sıfırken neden + "Görsel sürekliliğe geç"; "Ses notu olmayan sahneler" ve tam kapsama 17 düğmesi kapalı `<details>` içinde tek satır.
- Canlı doğrulama (8742, amat-v03, kayıt yapılmadı): üst cümle ve düğme, CTA ile Hikâye Zinciri/Sahneler sekmesine geçiş, yeni sekme adları, bayat uyarısı düğmeleri, Kontroller sadeleşmesi ekran görüntüsüyle görüldü. Testler: vitest 204/204 (yeni: hikayeAdim, HikayeUst, StoryPanelSekme, LinksTabSade, BriefFormAnlatimSade; güncellenen: BriefView, BriefTemel), tsc ve build temiz.
- Kalan: Kontroller sekmesindeki "Aşağı akış: senaryodan devam" bölümü hâlâ uzun ve "Görsel sürekliliğe geç" üç yerde (uyarı şeridi, kart, başlık); pilot çubuğunun "Sıradaki: Senaryo" düğmesi de ana eylemle aynı iş. Dalga 2b (workflow.json, tek "Şimdi ne yapmalıyım" kartı) bunu birleştirecek.

# Karar kuyruğu: yeni ön yüz ve pilot durum makinesi (tasarım)

**Tarih:** 03.12.2026
**Karar veren:** Hazar (yönetmen). Bu belgedeki "Hazar'ın kararı" satırları onun sözleridir; "Claude'un önerisi" satırları onaylanana kadar öneridir.
**Dal:** `claude/karar-kuyrugu-yeni-on-yuz` (taban `dd98f84`). Geri dönüş noktası: etiket `restore/2026-12-03-eski-on-yuz`.
**Çalışan prototip:** [`2026-12-03-karar-kuyrugu-prototip/index.html`](2026-12-03-karar-kuyrugu-prototip/index.html) (tek dosya, tarayıcıda açılır; backend'e bağlı değil).

## 1. Amaç ve neden

Hazar'ın sözüyle: "Gereksiz hiçbir şey görmek istemiyorum, sadece o an vermem gereken kararla ilgili ekran gelsin; kararımı verdikten sonra ileri doğru gidebilmeliyim."

Bugünkü Studio tek sayfaya çevrildi ama hâlâ akıcı değil. Test-001 denemesinde (03.12.2026) görülenler:

- Otomatik kipte açılan filmde pilot yine sinopsis ve başka onaylar için durdu. Kök neden: eski Akış rehberi (`_akis.hesapla`, `rehber_karar`, `OnayKutusu`) kipi bilmiyor; omurga ise biliyor. İki ayrı "sıradaki adım" kaynağı var.
- Storyboard çalışma alanı, o an ilgisiz sonraki aşama kapılarının uyarılarıyla doldu.
- "Otomatik ilerle" tek adım koşuyor; kullanıcı ileri geri gidip geliyor.
- `motor_secimi`, `animatik`, `k3` adımlarının kaynağı tanımsız; pilot bunları hiç "tamam" sayamıyor.

Bu belge, bu sorunları yamamak yerine ön yüzü ve pilotun durum makinesini **tek bir karar kuyruğu** etrafında yeniden kurmayı tarif eder.

## 2. Hedefler, hedef dışı, başarısızlık sayılanlar

**Hedefler**

1. Otomatik pilot brief'ten teslime yalnız **iki yerde** durur: sinopsis onayı ve master önizlemesi + teslim formatı (Hazar'ın kararı, 03.12.2026).
2. Pilot çalışırken ekranda tek bir sakin durum satırı görünür; karar anında tek bir karar ekranı ve tek ana eylem görünür.
3. Kullanıcı üstteki ekran butonlarından geçmiş bir ekrana gidip pilotun verdiği kararı görebilir, değiştirebilir; değişiklik sonrakileri bayatlatır ve pilot oradan yeniden ilerler.
4. Pilotun verdiği her karar ve otomatik geçilen her kapı kayıt altında ve tek tıkla görülebilir (uyarı çekmecesi + karar günlüğü).
5. Ekrandaki her etiket projenin gerçek adlarıdır (`workflow.json > omurga`).

**Hedef dışı**

- Yeni üretim motoru, yeni model, yeni sinema.py alt komutu (gerekirse mevcut komutlara parametre eklenir).
- Eski ön yüzü silmek. Eski ön yüz dalda kalır; yeni ön yüz ayrı giriş noktasıyla gelir, kabul edilince eskisi kaldırılır (ayrı karar).
- Mobil düzen (masaüstü öncelikli; dar ekranda tek sütuna düşmesi yeterli).

**Başarısızlık sayılanlar (çalışsa bile)**

- Pilotun iki durak dışında herhangi bir onay kutusu, kip uyarısı ya da "devam et" butonu yüzünden durması.
- Uyarıların çalışma alanını doldurması (uyarı yalnız çekmecede durur).
- Pilotun kararlarının izsiz kalması; kullanıcının "bunu kim seçti" sorusuna cevap bulamaması.
- `h3_lisans_kabul` ya da `--kapi-atla`'nın otomatik geçilmesi (proje kuralı, CLAUDE.md §5).

## 3. Kısıtlar

- Tek hat: tüm üretim `sinema.py` alt komutlarıyla, `vendor/videoturko/.venv/bin/python` ile koşar. Ön yüz yalnız GUI backend'ini çağırır.
- Üretim GUI'den yapılır; arka planda elle CLI ile film adımı koşulmaz (kullanıcı tercihi).
- Canlı sunucu (8742) çalışırken `npm run build` ve yeniden başlatma yok; geliştirme 8745 backend + ayrı Vite portu ile yapılır.
- Temiz 4K master `LOOK=0`, 10-bit HEVC `hvc1`; final miks -14 LUFS (CLAUDE.md §3).
- Onay notları yönetmenin sözüdür; ajan uydurmaz. Otomatik ön-onay yalnız kullanıcının başlattığı pilotta `--kaynak otomatik` ile kaydedilir (CLAUDE.md §5).
- GPU işi kullanıcının açık onayı olmadan başlamaz. Bu tasarımda o onay sinopsis ekranında açıkça istenir (§5.2).

## 4. Düşünülen yaklaşımlar

| Yaklaşım | Ne | Artısı | Eksisi |
|---|---|---|---|
| A. Eski ön yüzü düzelt | `OnayKutusu`, `rehber_karar`, `AutopilotBar` kip uyumuna getirilir, uyarı kutusu süzülür | En az iş; mevcut testler korunur | İki "sıradaki adım" kaynağı yaşamaya devam eder; her yeni kural iki yere yazılır; test-001 sorunlarının kökü kalır |
| B. Var olan tek sayfanın üstüne karar katmanı | Mevcut `AkisSayfa` korunur, üstüne "karar kuyruğu" modu eklenir | Görsel dil ve bileşenler aynen kalır | Ekran zaten kalabalık; katman altta kalan karmaşayı gizler ama kaldırmaz |
| **C. Sıfırdan yeni ön yüz ve durum makinesi** | Omurga tek kaynak; pilot durumu backend'de tek durum makinesi; ön yüz yalnız "şu an ne gösterilmeli" sorusunun cevabını çizer | Kök neden ortadan kalkar; ekran sade; davranış test edilebilir | En büyük iş; eski bileşenlerden yalnız gerçekten gerekenler taşınır |

**Seçilen: C** (Hazar'ın kararı: "Sıfırdan yeni ön yüz ve durum makinesi. Commit et, restore point al, başka bir branch olarak ele alalım."). Restore etiketi ve dal alındı.

## 5. Kararlaştırılan davranış

### 5.1 Ekran düzeni

Prototipteki düzen esastır.

- **Üst satır:** film adı, brief özeti (tür, süre, platform, bölge), kip etiketi, RAM durumu, "Uyarılar ve karar günlüğü" butonu.
- **Ekran şeridi:** 12 küçük, düz, keskin köşeli buton; adları `workflow.json > omurga.ekranlar` (Başlangıç, Hikâye, Look, Kimlikler, Storyboard, Animatik, Çekim, Dailies, Kurgu, Skor ve ses, Master, Teslim). 37 adım tek tek gösterilmez (Hazar: "çizgi değil, küçük flat butonlar olmalı").
  - Bitmiş ekran: dolu, tıklanır.
  - Şu anki ekran: turuncu kenar ve altında o ekranın içindeki ilerleme çubuğu.
  - Gelecek ekran: kesik kenar, sönük, tıklanmaz; üzerine gelince "Önce Storyboard tamamlanmalı" gibi neden yazar.
- **Durum satırı:** "Ekran 5 / 12: Storyboard. Adım 19 / 37: Keyframe'ler".
- **Sahne:** pilot çalışırken ortada tek satırlık durum ("Sinopsis yazılıyor", alt satırda ne yaptığı). Karar anında yalnız karar ekranı.
- **Görsel dil:** mevcut koyu sıcak tokenlar (`--bg #12100e`, vurgu `#e8a13a`), tam ekran genişliği ve yüksekliği, **köşeler keskin** (Hazar: "butonlar rounded değil flat keskin köşeli olmalı"), ekran geçişlerinde View Transitions, azaltılmış hareket tercihinde animasyon yok. three.js ve GSAP kullanılmaz (konuşuldu; bu akış için gerekmiyor).

### 5.2 Pilotun durduğu iki yer

| Durak | Ne zaman | Ekranda | Kullanıcının yaptığı |
|---|---|---|---|
| **Sinopsis** | `sinopsis` adımı bitince (adım 4) | Sinopsis metni (düzenlenebilir), zorunlu onay notu, şu açıklama: "Onaylarsanız pilot mastera kadar durmaz; H3 çekimi GPU bütçesi (brief'teki saat) içinde kendiliğinden başlar." | "Sinopsisi onayla ve mastera kadar ilerle", ya da "Yeniden yaz" / "Kaydet" |
| **Master** | `master_olcum` bitince (adım 35) | Master önizlemesi (oynatıcı), ölçüm özeti (LOOK=0, -14 LUFS), teslim formatı seçimi | Önizlemeyi **izler** (izlemeden format seçimi açılmaz), Codec ve Hedef Çözünürlük seçer, "Bu formatta teslim et". Beğenmezse "Kurguya dön" |

Teslim formatı seçenekleri, gerçek Master ve Teslim ekranının etiketleridir:

- Codec: 10-bit HEVC (hvc1, yuv420p10le) *(varsayılan)*, Apple ProRes 422 HQ, H.264 8-bit Rec.709.
- Hedef çözünürlük (16:9): 1080p (1920×1080), 1440p / 2K (2560×1440), 4K (3840×2160) *(varsayılan)*. 21:9 film için 1920×804 ve 3840×1608.

### 5.3 Pilotun kendi verdiği kararlar

Otomatik kipte bu adımlar durdurmaz; pilot karar verir, kaydı `--kaynak otomatik` ile yazar, uyarı çekmecesine "Pilot karar verdi: …" satırı düşer:

| Adım | Pilotun kararı |
|---|---|
| Look önerisi | Brief ve kurallardan önerilen Look DNA'yı kilitler |
| Karar A | Otomatik ön-onay |
| Niyet kartları | Otomatik ön-onay (`workflow.json`'da `onay: yonetmen`; otomatik kipte pilot verir) |
| Keyframe'ler | Göz denetiminden geçen adayı seçer; geçen yoksa en az sorunlu olanı seçer ve sorunu uyarıya yazar |
| K1 | Otomatik ön-onay |
| Çekim | Brief'teki GPU bütçesi içinde H3 çekimini başlatır (sinopsis onayında izin alındı) |
| Dailies ve take seçimi | Kapıdan GECTI almış take'i SECILDI yapar |
| K2: kurgu kilidi | Otomatik ön-onay |
| K3: teslim onayı | Teslim formatı seçildikten sonra otomatik |

Durdurmadan uyarıya düşen teknik maddeler: göz denetimi kaydı yok, kaynağı tanımsız adımlar, yaratıcı gramer uyarıları, kapıların engellemeyen maddeleri.

**Durmanın tek istisnası, hata:** bir adım "kaldı" olursa (doğrulayıcı geçmedi, iş hata verdi) pilot durur ve o adımın ekranını sorunla birlikte açar. Bu bir karar ekranı değil, hata ekranıdır.

### 5.4 Geçmiş ekrana gitme ve değiştirme

- Bitmiş bir ekran butonuna tıklanınca **pilot duraklar** ("Pilot duraklatıldı, adım 19 / 37 bekliyor"). Çalışan GPU işi kesilmez; iş bitince pilot sıradaki adıma geçmeden bekler.
- Açılan görünüm salt okunur: o ekranda verilen karar ve sonucu (sinopsis metni, Look DNA, seçilen kare, take), altında ekranın adımları ve her birinin durumu ("Tamam", "Kararınız: …", "Pilot, …", uyarı metni).
- **Pilota dön:** kaldığı yere döner. Şu anki ekran butonuna tıklamak da aynısını yapar.
- **Değiştir:** o ekranın ilk adımından sonrası bayat olur; sonraki ekranlar kapanır, sonraki kararlar ve uyarılar günlükten düşer. Pilot o noktadan yeniden ilerler.
  - *Claude'un önerisi:* Değiştir'e basılan ekranda karar varsa (Look, Storyboard'da keyframe, Dailies'te take), o karar bu sefer **kullanıcıya sorulur**, pilot vermez. Sonraki ekranlarda pilot yine kendisi karar verir. Prototipte bu kısım henüz yok; yeniden açılan ekran da otomatik geçiyor.

### 5.5 Uyarı çekmecesi ve karar günlüğü

- Sağ üstteki buton sayıyı gösterir: "Uyarılar (13) ve karar günlüğü".
- Çekmece iki bölüm: **Teknik uyarılar** (otomatik geçişler, pilot kararları, engellemeyen kapı maddeleri) ve **Karar günlüğü** (kullanıcının ve pilotun kararları, notlarıyla; pilotunkiler "Pilot:" önekiyle).
- Çalışma alanında uyarı kutusu yok.

### 5.6 Yönetmen kipi

*Claude'un önerisi:* Aynı ön yüz yönetmen kipinde de kullanılır. Fark yalnız durak listesidir: `workflow.json`'da `onay: yonetmen` olan her adım (Karar A, Niyet kartları, K1, K2, K3) ve §5.3'teki seçim adımları karar ekranı olarak açılır. Eski filmler (kipi olmayan) yönetmen kipinde açılır.

## 6. Durum makinesi (backend)

Bugün pilotun "şu an ne oluyor" bilgisi üç yerde: `oto.py` durak 1/2/3 akışı, `_omurga_kapi.py` giriş/çıkış kapıları ve ön yüzün kendi hesabı. Yeni yapıda tek kaynak backend'deki pilot durumudur; ön yüz yalnız onu çizer.

**Adım durumları** (omurga adımı başına, mevcut `_adim_durumu` genişletilir): `bekliyor`, `calisiyor`, `tamam`, `uyari` (otomatik geçildi, kaydı var), `karar_bekliyor`, `kaldi` (hata/doğrulayıcı), `bayat`, `tanimsiz`.

**Pilot durumu** (film başına tek kayıt, `oto.json` genişletilir):

```jsonc
{
  "kip": "otomatik",              // otomatik | yonetmen (onaylar.json'dan)
  "durum": "calisiyor",           // bosta | calisiyor | karar_bekliyor | duraklatildi | hata | bitti
  "adim": "keyframes",            // şu anki omurga adımı
  "karar": null,                  // karar_bekliyor ise: {"tur": "sinopsis" | "master_teslim", ...}
  "is": {"id": "...", "gpu": true} // çalışan iş varsa
}
```

**Olaylar** (ön yüzden backend'e): `basla`, `karar_ver {adim, secim, not}`, `duraklat` (geçmiş ekrana gidildi), `devam`, `geri_sar {adim}` (Değiştir), `durdur`.

**Akış:** pilot döngüsü omurga listesini sırayla yürür; her adım için kip ve durak listesine bakar: durak ise `karar_bekliyor` olur ve bekler, değilse üretir, doğrular, gerekiyorsa otomatik kararı kaydeder ve uyarıyı yazar. Ön yüz pilot durumunu tek uçtan okur (canlı akış ya da yoklama, kurucunun seçimi).

**Mevcut kodla ilişkisi:**

- `oto.py` durak 1/2/3 bölümlemesi kalkar, yerine adım adım yürüyen döngü gelir; her adımın üreticisi bugünkü `_durak1_adim_yurut`, `_muzik_yurut`, `_blender_cekim_yurut` gibi fonksiyonlardan taşınır.
- `_omurga_kapi.GEREKLI_KARAR` otomatik kipte "pilot ön-onay verdi mi" diye okunur, kullanıcı onayı aranmaz.
- Eski `_akis.hesapla` ve `rehber_karar` yeni ön yüz tarafından kullanılmaz.
- `/api/projects/{slug}/oto/start|step|stop` yerine olay ucu gelir; eski uçlar eski ön yüz kaldırılana kadar durur.
- `motor_secimi`, `animatik`, `k3` için kaynak tanımlanır (yoksa pilot "tamam" diyemez ve teslime varamaz).

## 7. Kurucuya bırakılanlar

- Pilot durumunun ön yüze taşınması: SSE mi yoklama mı.
- Yeni ön yüzün dosya düzeni ve giriş noktası (ayrı route ya da ayrı Vite girişi), eski bileşenlerden hangilerinin taşınacağı (ör. kare seçici, oynatıcı).
- Adım üreticilerinin `oto.py`'den taşınma sırası.
- Test ayrıntıları. Her durak, Değiştir/bayat zinciri, otomatik karar kaydı ve `h3_lisans_kabul` koruması için test şarttır.

## 8. Kurucu denetiminden gelen kararlar

Bu belge bir kurucunun gözüyle okundu. Proje ya da konuşma bunları cevaplamadığı için aşağıdakiler **Claude'un kararıdır**; Hazar okurken itiraz edebilir.

1. **Master durağında ne üretilmiş olur?** Durakta gösterilen master, kurgu çözünürlüğünde temiz (LOOK=0) ve -14 LUFS ölçülmüş önizleme masteridir. Seçilen teslim formatı (4K yükseltme dahil) "Bu formatta teslim et"ten sonra üretilir. Bu bir GPU işidir ve izni format seçimiyle verilmiş sayılır. Yükseltme motoru varsayılanı mevcut Master ekranındaki önerilendir; durakta sorulmaz.
2. **GPU bütçesi aşılırsa?** Pilot çekimi bütçe içinde tutamayacaksa (tahmin bütçeyi geçiyorsa) durur ve hata ekranı gibi açar: "Brief'teki 4 saatlik GPU bütçesi yetmiyor"; kullanıcı bütçeyi artırır ya da plan sayısını düşürür.
3. **H3 lisansı kabul edilmemiş filmde** pilot başlamaz; Başlangıç ekranında lisans kabulü istenir (otomatik geçilemez).
4. **Değiştir sırasında GPU işi çalışıyorsa** iş bitene kadar Değiştir beklemede kalır ("Çalışan çekim bitince yeniden başlar"); iş kesilmez.

## 9. Prototip ile belge arasındaki farklar

Prototip akışı ve görünüşü gösterir; şunlar prototipte yoktur ya da taklittir:

- Süreler, çekim ilerlemesi ve master oynatıcısı taklit; backend ve GPU bağlı değil.
- Keyframe, take ve master görselleri kalyon-goz projesinden yer tutucudur (test-001'de henüz keyframe yok).
- §5.4'teki "Değiştir'de karar kullanıcıya sorulur" ve §5.6 yönetmen kipi prototipte yok.
- Hata ekranı (§5.3 son madde) prototipte yok.

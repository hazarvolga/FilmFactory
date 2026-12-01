# Üretim ekranları: 13 adım, 4 faz, iki kilit, üç kolon, plan çekmecesi

Tarih: 2026-12-01 · Durum: ONAYLI YÖN (Hazar'ın 13 adımlı önerisi + "önce tek ekran" yönergesi) · Kapsam: proje (5 faz) · Taban: `682016f`
Kaynak öneri: Hazar'ın 01.12.2026 03:11Z mesajı ve diyagramı (özet: `.superpowers/sdd/13-adim-kaynak/kaynak.md`, git dışı)
Önceki belgeler (geçerli kalır): `2026-12-01-akis-tek-sayfa-design.md` (tek sayfa, durum ve kilit ilkeleri), `2026-12-01-akis-durum-modeli-design.md` (5 durum sözlüğü, fail-closed)
Plan: `docs/superpowers/plans/2026-12-01-uretim-13-adim.md`

## 1. Amaç ve neden

Tek sayfa akış (`akis2`) bugün 16 adımı iki faz altında yan yana dizer: 8 hazırlık adımı (sunucu rehberi) ve 8 üretim adımı (eski sekmelerin gömülmüş ekranları). Sıra bir film ekibinin çalışma sırası değil, eski sekme sırasıdır: Müzik, Çekim'den önce ve Ses & Miks'ten de önce gelir; Look bible "Ton ve stil" içinde gizlidir; picture lock yoktur; bir planın hangi adımda olduğunu görmek için dört ekran gezilir; Dailies'te "bu plan eksik" demenin Çekim'e dönen bir yolu yoktur.

Hazar'ın önerisi bir film ekibinin sırasını kurar: Geliştirme (1 Brief, 2 Senaryo), Ön prodüksiyon (3 Look, 4 Süreklilik, 5 Storyboard, 6 Animatik), KİLİT 1 ön prodüksiyon onayı, Prodüksiyon (7 Çekim, 8 Dailies, 9 Kurgu + Pickup), KİLİT 2 picture lock, Post (10 Skor, 11 Ses & miks, 12 Master, 13 Teslim). Her ekran aynı üç kolonu kullanır: solda önceki adımdan gelen (salt okunur), ortada bu adımın işi, sağda sonraki adımın bu adımdan kullanacağı. Altta tek eylem. Plan bazında dikey gezinme için bir çekmece.

Hazar'ın yönergesi (bağlayıcı): "Önce tek ekran ile başla ve tüm tasarımı bitir, sonuç göster bana; her başarılı fazdan sonra commit et ve handoffu güncelle, bir sonraki adıma geç." Yani B yaklaşımı: önce bir ekran (Çekim) uçtan uca yeni biçimine, sonra tüm tasarım; fazlar arasında soru için durulmaz.

## 2. Hedefler

- 13 adım + 2 kilit kapısı, 4 faz başlıklı tek satır şerit; 5 durum (boş, öneri, onaylı, kilitli, eskimiş).
- Her adım ekranı aynı üç kolon kabuğunda; orta kolon bugünkü bileşenin kendisi (işlev kaybı sıfır).
- Plan çekmecesi: "bu plan her adımda nerede" sorusunun tek yerden cevabı; ShotDetail'in bütün eylemleri çekmeceden de erişilebilir.
- Pickup döngüsü: Dailies'te eksik işaretlenen plan Çekim kuyruğuna döner; hiçbir zaman kendiliğinden çekim başlamaz.
- İki kilit kapısı (KİLİT 1 = mevcut storyboard onayı, KİLİT 2 = yeni picture lock), kilit kalkınca ya da eskiyince alt adımlar silinmez "eskimiş" görünür.
- Müzik ikiye: Animatik (ön prodüksiyon, geçici müzik) ve Skor (post); film başına Music-First / Picture-First anahtarı Brief'te.
- Eski adresler çalışmaya devam eder.

## 3. Hedef olmayanlar

- Üretim ekranlarının iç mantığını yeniden yazmak (orta kolon bileşenleri yerinde kalır; tek istisna §9'daki `CekimKuyrukView` isteğe bağlı prop'u).
- Pilotun (`oto.py`) iç sırasını değiştirmek: durak 1/2/3 olduğu gibi kalır; şerit kilitleri yalnız bu durakların sınırlarını gösterir (§7).
- Look DNA kilidini açma ucu (bugün yok: `routes/look_dna.py` yalnız GET/PUT/lock) ve Animatik üretim düğmesini `StoryboardView`'den ayırmak (§16 Ertelenenler).
- `npm run build`, 8742'nin yeniden başlatılması, push, `CODEX-HAT.md`.

## 4. Başarısızlık sayılacaklar

- Herhangi bir mevcut işlevin kaybolması (eski sekmede çalışan düğmenin yeni ekranda pasif ya da erişilemez kalması).
- Gerçek sinyal olmadan "eskimiş", "onaylı" ya da "kilitli" göstermek (fail-closed ilkesi; sinyal yoksa "izlenmiyor").
- Onayın ajan, pilot, sayfa açılışı ya da test tarafından yazılması; picture lock'un `--kaynak otomatik` ile verilebilmesi.
- Pickup ya da "yeniden çek" eyleminin GPU işi başlatması.
- Eski bir adresin boş ekrana ya da yanlış adıma düşmesi.
- 640 px genişlikte sayfa düzeyinde yatay taşma.
- Dördüncü bir sıra/sayaç icat etmek: hazırlık durumu `GET /akis-sayfa`'dan, üretim durumu `gui_stages`'ten, yeni sinyaller yalnız §8'deki salt okunur uçtan gelir.

## 5. Bugünkü durum (kodla doğrulandı)

### 5.1 16 adım
- Model: `gui/frontend/src/pages/AkisSayfa/adimModeli.ts:39-51` `birlesikAdimlar()`: önce sunucu hazırlık adımları, sonra `URETIM_SEKMELERI` (`adimModeli.ts:19-28`: storyboard "Niyet & Storyboard", besteci "Müzik", ses "Ses & Miks", cekim, dailies, kurgu, master "4K Master", lisans "Lisans"); üretim kimliği `uretim:<sekme>`.
- Hazırlık adımları `skills/sinema-studyo/workflow.json` (`temel`, `anlatim`, `gorsel_kurallar` onay: true, `sahneler`, `kimlikler`, `senaryo`, `gorsel_kimlik`, `kapilar` sert_kapi: true; `bagli_oldugu` grafiği her adımda), durum `_akis_sayfa.hesapla_sayfa` (`skills/sinema-studyo/scripts/_akis_sayfa.py:124-146`) üzerinden `GET /api/projects/{slug}/akis-sayfa` (`gui/backend/routes/akis_sayfa.py:26`): `yapildi | bekleniyor | eskimis | sirada`, yumuşak sıra kilidi `00_brief/akis_kilit.json`.
- Üretim durumu `gui/backend/readers/_core.py:419-501` `gui_stages` (10 evre; üretimde storyboard s4, besteci `music_done` :389, ses miks + `_cut_mix_status` :164, cekim s5, dailies SECILDI/take, kurgu s6, master s8, lisans rapor ve `edit.json` mtime karşılaştırması :370), ön yüzde `lib/stages.ts:39` `tabInfo()` ile `done|next|wait|skip|unknown`.
- Gömme: `UretimIcerigi.tsx:26-39` her sekmeye bugünkü bileşeni aynı prop'larla bağlar; `CalismaAlani.tsx:58-78` hazırlıkta durum şeridi + `OnayKutusu` + `AdimIcerigi` (gizli bağlı `BriefView` örnekleri), üretimde `UretimIcerigi`.
- Alt çubuk `AksiyonCubugu.tsx:17-37`: Geri, Şimdiki/Sıradaki adıma dön, İleri ya da rehber bitince ana eylem.
- Adres: `adresHedefi.ts:21-35` (`akis2`, `akis`, boş → varsayılan; adım kimliği; `pilotHedefi` ile `brief`/`mimari`/eski sekme adları), `useAdres.ts:24-42` kanonik olmayan adresi geçmişe eklemeden düzeltir.
- Pilot: `components/AutopilotBar.tsx` yalnız sekme adı gönderir (`onNavigateStage(sekme)`, :226, :248, :555); `pilotYonlendir.ts:16-31` adıma çevirir.

### 5.2 Ekranlar
| Ekran | Dosya | Okuduğu GET uçları |
|---|---|---|
| Niyet & Storyboard | `components/StoryboardView.tsx` (731 satır; `ShotDetail` yalnız burada, :596, `inline`) | `/storyboard`, `/intent` |
| Müzik | `components/BesteciView.tsx` | `/music`, cue dalga formu |
| Ses & Miks | `components/SesMiksView.tsx` | `/audio` |
| Çekim | `components/CekimKuyrukView.tsx` (plan seçimi iç durum `sadece`, :66, :89) | `/dailies`, `/storyboard`, `/api/queue`, kalite politikası, bulut API'leri |
| Dailies | `components/DailiesView.tsx` (`RecoveryPanel` :263) | `/dailies`, oy `PATCH /dailies/{take}/vote` (SECILDI/YEDEK/RED, `editors/dailies.py:37-39`) |
| Kurgu | `components/KurguView.tsx` (`PickupPanel` :7) | `/edit`, `/pickup` |
| 4K Master / Lisans | `components/MasterTeslimView.tsx` (`mode`) | `/master` |

### 5.3 Look DNA nerede
`LookDnaPanel` yalnız `ContinuityForm.tsx:124`'te, `rules` sekmesinin içinde (`:106 hidden={tab !== 'rules'}`); bu sekme `workflow.json`'da `gorsel_kurallar` ("Ton ve stil") adımının hedefidir (`mimari/rules`). Uçlar: `GET/PUT /look-dna`, `POST /look-dna/lock` (`routes/look_dna.py:43-69`); kilitliyken PUT 409, kilit açma ucu yok.

### 5.4 Kodda var olan kapılar ve onaylar
- Çekim kapıları: `gui/backend/approvals.py:19` `SHOOT_GATES = ("brief", "keyframe", "storyboard")`; kayıt `<film>/onaylar.json`, yazma yalnız `sinema.py onay` (`approvals.py:1-6`, `approve()` :121-131, not zorunlu).
- Storyboard onayı: `onay.py:64` `ver_storyboard` (not, tahta, niyet ve keyframe ön koşulu; `ozet = dosya_ozeti(tahta)`); bayatlık `_kapi.py:128-136` ("tahta onaydan sonra değişmiş"). Pilot durak 1 bu onayı `--kaynak otomatik` ile yazar (`oto.py:1215`).
- Tema onayı: `_kapi.py:150-158` (motif/akor değişince bayat). Niyet: `_kapi.py:182` plan başına `yok|eksik|onaysiz|bayat|ok`.
- Ton ve stil onayı: `POST/DELETE /akis/onay` (`routes/akis.py:35`, `:51`). Senaryo onayı: `POST /story/senaryo/approve` (`lib/akisSayfa.ts:66-74`).
- Kurgu çıktısı imzası: `_miks_kaynak.py:60 imza()`, `:109 denetle()` → `tamam|bayat|kayitsiz`.
- **Picture lock kodda yok** (arama: `picture.lock|picture_lock|kurgu_kilit` → sonuç yok). **Müzik modu kaydı yok** (arama: `muzik_modu|music_mode` → yok; "Music-First" yalnız metin; `besteci.py spot` kesimden cue çıkarır, yani Picture-First araç zaten var: `besteci.py:66-72`).
- Pilot durakları: `oto.py:374-492` adım tablosu; durak 1 = brief…storyboard tahtası + ses taslağı; durak 2 = müzik adayları, SFX, çekim, kurgu; durak 3 = master, lisans. Rota `POST /projects/{slug}/oto/start` `durak ∈ {1,2,3}` (`routes/oto.py:98-150`).

### 5.5 Pickup (var olan)
`05_kurgu/pickup_kuyrugu.json`; skill `_pickup.py` (coverage: insert, reaction, cutaway, alternate_angle, wild_line, ambience; durum: acik, planlandi, uretildi, eklendi, kabul); uçlar `GET/POST /pickup`, `PUT /pickup/{id}` (`routes/pickup.py:46-82`); arayüz `PickupPanel` yalnız Kurgu'da. Çekim koşusu bekleyen (acik/planlandi) pickup'ları kendiliğinden listeye ekler (`cekim_kuyrugu.py:468-485`, `:685`), kapıdan geçen pickup `uretildi` olur (`:944-945`). Pilot yalnız raporlar, çekim başlatmaz (`oto.py:2019-2030`). Aynı plan için yeniden çekim: take adı seed+prompt özetinden türediği için aynı ayarla koşu "var, atlandı" der (`cekim_kuyrugu.py:13`, `:915`); `POST /kurtarma/plan` (`routes/kurtarma.py:40`, salt okunur) deneme 1'de yalnız seed değiştiren minimal-diff önerir (`_kurtarma.py:209-216`).

### 5.6 Eskimişlik sinyalleri (var olan)
| Adım | Sinyal |
|---|---|
| Hazırlık | `eskimis` (temel bayrağı, onay özeti uyuşmazlığı) `_akis_sayfa` |
| Storyboard | niyet `bayat`, storyboard onayı `bayat` |
| Müzik | tema onayı `bayat` |
| Ses & miks | kurgu MP4 imzası `bayat` (`_miks_kaynak.denetle`) |
| Lisans | rapor kurgudan eski (`_core.py:370, :410-418`) |
| Animatik, Çekim, Dailies, Kurgu, Master | **yok** |

## 6. 13 adımlık model

### 6.1 Eşleme tablosu (13 adım + 2 kapı)
Kimlik = şerit kimliği; "Alt adımlar" = bugünkü birleşik adım kimlikleri (orta kolonda alt sekme olur); Adres = kanonik adres(ler).

| # | Kimlik / Ad | Faz | Alt adımlar (bugünkü) | Orta kolon bileşeni | Kanonik adres | Durum kaynağı |
|---|---|---|---|---|---|---|
| 1 | `brief` Brief | Geliştirme | `temel`, `anlatim` (+ "Bölge ve lisans" formu, §6.3) | `AdimIcerigi` (`BriefView` brief) + `MuzikModuAnahtari` | `temel`, `anlatim` | `akis-sayfa` |
| 2 | `senaryo` Senaryo | Geliştirme | `sahneler`, `senaryo` (Kontroller şeridi dahil) | `AdimIcerigi` + `OnayKutusu` (senaryo) | `sahneler`, `senaryo` | `akis-sayfa` |
| 3 | `look` Look | Ön prodüksiyon | `gorsel_kurallar` (içinde `LookDnaPanel`) | `AdimIcerigi` (`BriefView` mimari/rules) + `OnayKutusu` | `gorsel_kurallar` | `akis-sayfa` + `uretim-durum.look_dna` |
| 4 | `sureklilik` Süreklilik | Ön prodüksiyon | `kimlikler`, `gorsel_kimlik` | `AdimIcerigi` (mimari/characters) | `kimlikler`, `gorsel_kimlik` | `akis-sayfa` |
| 5 | `storyboard` Storyboard | Ön prodüksiyon | `uretim:storyboard` | `StoryboardView` | `storyboard` | `gui_stages.storyboard` + `uretim-durum` (tahta, niyet bayat) |
| 6 | `animatik` Animatik | Ön prodüksiyon | `uretim:besteci` (geçici müzik) | `BesteciView` | `animatik` | `uretim-durum` (animatik, maketli cue) |
| K1 | `kilit-1` Ön prodüksiyon onayı | (kapı) | `kapilar` | `KilitKapisi` (`AdimIcerigi` brief/lisans + not kutusu) | `kilit-1` | `uretim-durum.kilit_1` + `akis-sayfa.kapilar` |
| 7 | `cekim` Çekim | Prodüksiyon | `uretim:cekim` | `CekimKuyrukView` | `cekim` | `gui_stages.cekim` + `uretim-durum.take_sayisi` |
| 8 | `dailies` Dailies | Prodüksiyon | `uretim:dailies` | `DailiesView` | `dailies` | `gui_stages.dailies` |
| 9 | `kurgu` Kurgu | Prodüksiyon | `uretim:kurgu` (Pickup içinde) | `KurguView` | `kurgu` | `gui_stages.kurgu` + `uretim-durum.klip_sayisi` |
| K2 | `kilit-2` Picture lock | (kapı) | yok | `KilitKapisi` (kurgu özeti + not kutusu) | `kilit-2` | `uretim-durum.kilit_2` |
| 10 | `skor` Skor | Post | `uretim:besteci` (beste) | `BesteciView` | `skor` | `gui_stages.besteci` + `uretim-durum.tema_bayat` |
| 11 | `ses` Ses & miks | Post | `uretim:ses` | `SesMiksView` | `ses` | `gui_stages.ses` + `uretim-durum.miks` |
| 12 | `master` Master | Post | `uretim:master` | `MasterTeslimView mode="master"` | `master` | `gui_stages.master` |
| 13 | `teslim` Teslim | Post | `uretim:lisans` | `MasterTeslimView mode="lisans"` | `teslim` | `gui_stages.lisans` + `uretim-durum.lisans` |

### 6.2 Bugünkü 16 adım nereye gitti (hiçbiri düşmedi)
| Bugünkü adım | Yeni yeri |
|---|---|
| Temel bilgiler | 1 Brief, alt sekme "Temel bilgiler" |
| Anlatım | 1 Brief, alt sekme "Anlatım" (logline) |
| Ton ve stil | 3 Look (aynı araç, aynı onay; Look DNA paneli zaten içinde) |
| Sahneler | 2 Senaryo, alt sekme "Sahneler" |
| Kadro ve mekânlar | 4 Süreklilik, alt sekme "Kadro ve mekânlar" (Karakterler / Mekânlar / Günün saatleri / Nesneler şeridi aynen) |
| Senaryo | 2 Senaryo, alt sekme "Senaryo" ("Sahneler ve senaryo / Kontroller" şeridi aynen; senaryo onayı burada) |
| Önizleme ve kilit | 4 Süreklilik, alt sekme "Önizleme ve kilit" |
| Kapılar | KİLİT 1 (sert kapı denetimi ve form); bölge/lisans formu ayrıca 1 Brief "Bölge ve lisans" alt sekmesinde |
| Niyet & Storyboard | 5 Storyboard (plan niyet kartları burada kalır, §16) |
| Müzik | 6 Animatik ve 10 Skor (aynı bileşenin iki ayrı örneği) |
| Ses & Miks | 11 Ses & miks |
| Çekim | 7 Çekim |
| Dailies | 8 Dailies |
| Kurgu | 9 Kurgu (Pickup paneli içinde) |
| 4K Master | 12 Master |
| Lisans | 13 Teslim (rapor üretimi; bölge Brief'te sorulur) |

Kontroller (senaryo bağlantı denetimi) 2 Senaryo'da; Lisans onayı diye ayrı bir kayıt yok (rapor üretimi `MasterTeslimView` içinde, `POST /license/report`). Kapsanmayan (gelecekte `workflow.json`'a eklenecek) bir sunucu adımı, `hedef.sekme` değerine göre (brief → Geliştirme, mimari → Ön prodüksiyon) o fazın sonuna kendi adıyla ayrı adım olarak eklenir; asla düşmez.

### 6.3 Bölge ve lisans
Bölge (`territory`) ve H3 lisans beyanı bugün `BriefView` brief modunun `lisans` alt bölümündedir (`kapilar` adımının hedefi `brief/lisans`). Brief adımına üçüncü alt sekme "Bölge ve lisans" eklenir; aynı `kapilar` `SayfaAdim`'ı ile aynı gizli bağlı `BriefView` örneğini açar (yeni form yok). Kapı denetimi (sert kapı: bölge, H3 lisans kabulü, bütçe) KİLİT 1'de değerlendirilir ve orada da aynı form açılabilir. Teslim yalnız raporu üretir.

### 6.4 Eski adreslerin çözülmesi (R5)
| Adres | Hedef |
|---|---|
| `akis2`, `akis`, boş, bilinmeyen | varsayılan adım (`ilkAcikAdim13`), adres `akis2` |
| `temel`, `anlatim`, `sahneler`, `senaryo`, `gorsel_kurallar`, `kimlikler`, `gorsel_kimlik` | kapsayan adım + o alt sekme (adres değişmez, kanonik) |
| `kapilar` | `kilit-1` (adres `kilit-1` olarak düzeltilir) |
| `brief`, `mimari` | bugünkü `pilotHedefi`/`aracHedefi` kuralıyla alt adım, sonra kapsayan adım |
| `storyboard`, `cekim`, `dailies`, `kurgu`, `ses`, `master` | aynı adlı adım |
| `besteci` | 5 Storyboard "onaylı" değilse `animatik`, onaylıysa `skor` (adres buna düzeltilir) |
| `lisans` | `teslim` |
| `look`, `sureklilik` | `gorsel_kurallar`, `kimlikler` |
| `animatik`, `skor`, `teslim`, `kilit-1`, `kilit-2` | yeni kanonik adresler |

Pilot gezinmesi aynı tabloyu kullanır (`pilotHedefi13`), yalnız `otomatik=true` iken geçmişe eklemez (bugünkü davranış).

## 7. Kilit kapıları

| | KİLİT 1: Ön prodüksiyon onayı | KİLİT 2: Picture lock |
|---|---|---|
| Kayıt | **Mevcut** `onaylar.json` `storyboard` kaydı (`sinema.py onay ver --kapi storyboard`) | **Yeni** `onaylar.json` `picture_lock` kaydı: `{ozet: _miks_kaynak.imza(film), klip: n, not, kaynak: "yonetmen", zaman}` |
| Yazan | Yönetmenin tıklaması: `POST /approvals/storyboard` (mevcut uç, not zorunlu). Pilot durak 1 `--kaynak otomatik` yazabilir (mevcut kural) → şeritte "öneri" | Yalnız yönetmenin tıklaması: yeni `POST /approvals/picture-lock`; skill `--kaynak otomatik`'i reddeder; pilot hiç çağırmaz |
| Ön koşul | sunucunun mevcut ön koşulları (tahta, niyet, keyframe); ayrıca şeritte `kapilar` sert kapısı gösterilir | `edit.json` `klipler` boş değil; not boş değil |
| Açtığı | Çekim kapısı (`SHOOT_GATES` storyboard; zaten sunucuda); şeritte Prodüksiyon fazı "sırada" olmaktan çıkar | Sunucuda hiçbir şeyi kilitlemez (danışma niteliğinde, §15 açık karar); Picture-First'te Skor'un yumuşak ön koşulu |
| Eskime | tahta onaydan sonra değişti (`_kapi.storyboard_sorunu` bayat) | kurgu imzası kilit özetinden farklı |
| Kaldırma | yeni `DELETE /approvals/storyboard` → `onay geri-al --kapi storyboard` | yeni `DELETE /approvals/picture-lock` → `onay geri-al --kapi picture_lock` |
| Pilot | durak 1'in sınırı ("Pilot burada durur") | durak 2'nin sınırı |

**Kilit geçmişi (yeni, küçük):** `onay geri-al` kaydı siler; "kilit kalkınca alt adımlar eskimiş" kuralı için silme anı `00_brief/kilit_gecmisi.json`'a yazılır (`{"kilit_1": {"kaldirildi": iso}, "kilit_2": {...}}`), kilit yeniden verilince o anahtar silinir. Yazan yalnız iki DELETE/POST ucudur (yönetmen tıklaması). Böylece kilit durumu: kayıt güncel → `kilitli`; kayıt var ama özet uyuşmaz → `eskimis` ("içerik kilitten sonra değişti"); kayıt yok + geçmişte kaldırma → `eskimis` ("kilit kaldırıldı, <zaman>"); kayıt yok, geçmiş yok → `bos`; kaynak otomatik → `oneri`. Eski filmler (hiç kilit görmemiş) `bos` kalır, yanlış eskimiş üretmez.

**Kilitten türeyen eskimişlik:** Bir kapı `eskimis` ise o kapının altındaki fazlarda **çıktısı olan** (durumu öneri/onaylı) adımlar `eskimis` gösterilir, neden "KİLİT n eskidi: …". KİLİT 1 → 7, 8, 9; KİLİT 2 → 10, 11, 12, 13. Çıktı silinmez, onay silinmez. Bu, Çekim/Dailies için "kendi sinyali yok" kuralını çiğnemez: sinyal kilit kaydının kendisidir ve neden metni bunu söyler.

## 8. Yeni salt okunur durum ucu: `GET /api/projects/{slug}/uretim-durum`

Durum mantığı Python'da tek yerde (`skills/sinema-studyo/scripts/_uretim_durum.py`, saf, testli); ön yüz yalnız eşler ve çizer. Dosya yazmaz. Bozuk bir dosya tüm ucu düşürmez: ilgili alan `null`, `hatalar` listesine neden.

```json
{
  "muzik_modu": "music_first",
  "muzik_modu_kayitli": false,
  "kilit_1": {"durum": "yok|otomatik|ok|bayat|kaldirildi", "zaman": null, "not": null},
  "kilit_2": {"durum": "yok|ok|bayat|kaldirildi", "zaman": null, "not": null},
  "look_dna": {"var": true, "kilitli": false, "uyari_sayisi": 0},
  "niyet_bayat": ["sc01_sh02"],
  "tahta_sayisi": 2, "animatik_sayisi": 1, "maketli_cue_sayisi": 0,
  "take_sayisi": 14, "klip_sayisi": 9,
  "tema_bayat": ["A"],
  "miks": "yok|tamam|bayat|kayitsiz",
  "lisans": "yok|guncel|eski",
  "hatalar": []
}
```
Kaynaklar: `_kapi.onay_oku`, `_kapi.dosya_ozeti(_kapi.storyboard_dosyalari)`, `_kapi.niyet_durumlari`, `_kapi.tema_sorunu`, `_look_dna.yukle`/`dogrula`, `_miks_kaynak.imza`/`denetle` (en yeni `*_14LUFS.mp4`, yoksa en yeni kurgu MP4), `readers/storyboard.read_storyboard`'un tahta/animatik sayımıyla aynı klasör kuralı, take-log satırları, `cue_sheet` `maket` alanı, lisans kuralı `_core.py:370, :410-418` ile aynı. Pahalı özetler (tahta, kurgu imzası) `(yol, boyut, mtime)` anahtarlı önbellekle.

**Müzik modu yazma:** `PUT /api/projects/{slug}/muzik-modu` `{"mod": "music_first" | "picture_first"}` → `00_brief/muzik_modu.json` `{mod, zaman, kaynak: "yonetmen"}`; geçersiz değer 422. Yazan yalnız Brief'teki anahtarın tıklaması. Dosya yoksa `music_first` (yazılmaz).

## 9. Pickup döngüsü

Var olan (§5.5) korunur; eklenen yalnız ön yüz yolu ve bir isteğe bağlı prop:
1. **Dailies'te "eksik":** iki eylem, ikisi de plan çekmecesinde ve Dailies sağ kolonunda:
   - "Yeniden çek (aynı plan)": planın SECILDI olmayan take'leri mevcut `PATCH /dailies/{take}/vote` ile `RED` yapılır (onay penceresi: "N take RED olarak işaretlenecek"). Yeni kayıt yok: "Çekim'e dönen plan" = take'i olup hiç SECILDI'si olmayan ve en az bir RED'i olan plan (`yenidenCekilecekler()`), `GET /dailies`'ten türetilir.
   - "Ek çekim iste (pickup)": mevcut `POST /pickup` (coverage türü, gerekçe, öncelik zorunlu; seçenekler `GET /pickup` `gecerli_*` listelerinden).
2. **Çekim'e dönüş:** Çekim sol kolonu "Dailies'ten dönenler" (yeniden çekilecekler) ve "Bekleyen pickup" (acik/planlandi) listelerini gösterir. "Kuyrukta seç" düğmesi planları `CekimKuyrukView`'in mevcut plan seçimine (`sadece`) yazar: bileşene isteğe bağlı `disSecim?: { planlar: string[]; n: number }` prop'u eklenir, `n` değişince `sadece` = planlar ve `dryRun` sıfırlanır. Başka değişiklik yok. Pickup'lar seçime gerek kalmadan bir sonraki Çekim koşusuna sunucu tarafından eklenir (bilgi metni bunu söyler).
3. **Hiçbir şey kendiliğinden çekmez:** çekim yalnız `CekimKuyrukView`'in mevcut "Prova" (`/shoot/dry-run`) → onay jetonu → "Başlat" (`/shoot/start`) yolundan. Aynı seed ile koşunun "var, atlandı" diyeceği sol kolonda yazılır; `POST /kurtarma/plan` (deneme 1) önerdiği seed gösterilir, değer Çekim'in mevcut seed alanına kullanıcı tarafından girilir.

## 10. Üç kolon yerleşimi

### 10.1 Kabuk `UcKolon`
- Izgara: `grid-template-columns: var(--uk-sol, 260px) minmax(0, 1fr) var(--uk-sag, 260px)`; orta kolon `min-width: 0; overflow-x: auto` (gömülü ekranın kendi genişliği sayfayı taşırmaz).
  - Uygulama notu (Faz 1 düzeltmesi): orta kolonda `overflow-x: auto` yerine `overflow-x: clip` kullanıldı. `auto` orta kolonu kaydırma kabı yapıyor ve gömülü ekranlardaki her `position: sticky` öğeyi (Çekim `.sticky-head`, Storyboard `.storyboard-detail-pane`) öldürüyordu; `clip` taşmayı yine keser ama kaydırma kabı oluşturmaz. Yatay kayması gereken geniş bir çocuk varsa kendi `overflow-x: auto`'sunu alır.
- Kolon başlıkları sabit: sol "Önceki adımdan gelen", sağ "Sonraki adım bunu kullanacak: <N Ad>"; bölgeler `<aside aria-label>`, orta `<section aria-label="<Ad>: bu adımın işi">`.
- Daraltma: her yan kolon başlığında "Daralt/Genişlet" düğmesi (`aria-expanded`, `aria-controls`); daraltılmış kolon 32 px dikey ray, başlık yazısı döndürülmeden kısaltılmış. Tercih tarayıcı başına `localStorage` `ff.ucKolon.sol` / `ff.ucKolon.sag` (`'1'` açık, `'0'` kapalı; okuma/yazma try/catch, erişilemezse varsayılan açık).
- Kırılımlar: ≥1280 px üç kolon; 980–1279 px yan kolonlar 220 px; <980 px tek kolon: sol kolon ortanın üstünde, sağ kolon altında, ikisi de varsayılan kapalı `<details>` gibi davranır (aynı düğme, aynı tercih anahtarı değil: dar ekran tercihi `ff.ucKolon.dar.<sol|sag>`). 640 px'te sayfa `scrollWidth <= innerWidth`.
- Yan kolon içeriği: yalnız okuma ve gezinme (adım/plan bağlantıları, "Çekmecede aç"); yazan tek eylemler §9'daki pickup eylemleri ve "Kuyrukta seç"tir (yazmayan, yalnız seçim).
- Stil yalnız `pages/AkisSayfa/akisSayfa.css` (`.akis-uk-*`), düz, köşesiz, gölgesiz.

### 10.2 Alt eylem `AdimEylemi`
Tek ana düğme + solda "← Geri: <N Ad>" metin düğmesi + (şimdi başka adımdaysa) "Şimdiki adıma dön: <Ad>". Onay gerektiren adımlarda alt düğme onayı kendisi yazmaz: onay yönetmenin notuyla orta kolondaki onay kutusundan verilir; onay yokken alt düğme "Onayla → <N Ad>" yazar ve odağı o kutunun not alanına taşır; onaylıyken "Devam → <N Ad>" sonraki adımı seçer. Devre dışı düğme nedenini yanında yazar.

### 10.3 Adım başına kolonlar ve eylem
| Adım | Sol (önceki adımdan) | Sağ (sonrakinin kullanacağı) | Kaynak | Alt eylem |
|---|---|---|---|---|
| 1 Brief | Film: başlık, biçim, bölge (üst çubuktaki değerler) | Senaryo için: anlatım özeti, bölge, müzik modu | `projectState`, `akis-sayfa` `ozet`, `uretim-durum` | Devam → 2 Senaryo |
| 2 Senaryo | Anlatım ve temel özeti | Look/Süreklilik için: sahne listesi özeti, kimlik önerileri sayısı | `akis-sayfa` `ozet`/`aciklama` | Onayla → 3 Look (senaryo onayı) |
| 3 Look | Senaryo onayı, sahne özeti | Süreklilik için: kurallar onayı, Look DNA var/kilitli/uyarı | `akis-sayfa`, `uretim-durum.look_dna` | Onayla → 4 Süreklilik (Ton ve stil onayı) |
| 4 Süreklilik | Look onayı ve DNA kilidi | Storyboard için: kimlik sayısı, kilitli olanlar | `akis-sayfa` `ozet`, `uretim-durum` | Devam → 5 Storyboard |
| 5 Storyboard | Kimlik özeti, Look DNA | Animatik için: plan sayısı, toplam süre, tahta sayısı, niyet bayat planlar | `GET /storyboard`, `uretim-durum` | Devam → 6 Animatik |
| 6 Animatik | Plan süreleri, tahta | KİLİT 1 için: animatik dosyaları, maketli cue | `GET /storyboard` `animatics`, `GET /music` | Devam → KİLİT 1 |
| K1 | Kontrol listesi: senaryo, Look, kimlik kilidi, storyboard onayı, kapılar | Açılınca: Çekim'e girecek plan sayısı | `akis-sayfa`, `uretim-durum.kilit_1`, `GET /storyboard` | Onayla → 7 Çekim (storyboard onayı) |
| 7 Çekim | Planlar (keyframe, göz denetimi, niyet), Dailies'ten dönenler, bekleyen pickup | Dailies için: plan başına take sayısı, son koşu | `GET /storyboard`, `GET /approvals` `keyframe`, `GET /dailies`, `GET /pickup` | Devam → 8 Dailies (take yoksa uyarı: "Henüz take yok. Yine de geçebilirsiniz.") |
| 8 Dailies | Çekim: plan başına take, kuyrukta bekleyen | Kurgu için: seçili take'ler, seçimsiz planlar; "Yeniden çek" / "Ek çekim iste" | `GET /dailies`, `GET /api/queue` | Devam → 9 Kurgu (hiç SECILDI yoksa uyarı, düğme açık) |
| 9 Kurgu | Seçili take listesi | KİLİT 2 için: klip sayısı, süre, son çıktı ve miks durumu | `GET /dailies`, `GET /edit` | Devam → KİLİT 2 |
| K2 | Kurgu: klip, süre, çıktılar | Post'un kullanacağı kilitli kesim | `GET /edit`, `uretim-durum.kilit_2` | Onayla → 10 Skor (picture lock) |
| 10 Skor | Kesim (klip, süre), tema onayları, müzik modu | Ses için: MX_tam, seçili cue sayısı | `GET /edit`, `GET /music`, `uretim-durum` | Devam → 11 Ses & miks |
| 11 Ses & miks | MX_tam, VO dosyaları | Master için: son miks, miks durumu | `GET /music`, `GET /audio`, `uretim-durum.miks` | Devam → 12 Master |
| 12 Master | Son miks / -14 LUFS çıktısı ve imza durumu | Teslim için: master listesi, 4K klipler | `GET /edit` `exports`, `GET /master` | Devam → 13 Teslim |
| 13 Teslim | Masterlar, lisans raporu var/eski | Son adım: bölge ve rapor yolu | `GET /master`, `projectState.territory` | (düğme yok; durum metni "Film teslime hazır" ya da "Lisans raporu yok") |

- Uygulama notu (Faz 2 düzeltmesi): alt eylem hiçbir adımda devre dışı bırakılmaz; eksik veri düğmenin yanında yumuşak uyarı olur, adımın `gui_stages` durumu TAMAM/ATLANDI iken uyarı da çıkmaz. Neden: etkin bir "ileri" asla pasifleşmemeli (§4).

Her yan kolon `refreshTick` değişince ve adım açılınca kendi GET'lerini bir kez çeker (`useKolonVerisi`); yükleniyor/boş/hata halleri §14.

## 11. Plan çekmecesi

- Açılış: yan kolonlardaki her plan satırında "Çekmecede aç"; adım başlığındaki `PlanSecici` (plan kimliği listesi, `GET /storyboard`); çekmece açıkken ← / → önceki/sonraki plan. Orta kolon bileşenlerine dokunulmaz (onlar çekmeceyi açmaz; bu bilinçli: R2).
- Görünüm: sağdan açılan panel, `role="dialog"` `aria-modal="true"` `aria-labelledby`; açıkken sayfanın geri kalanı `inert`; Esc kapatır ve odağı açan öğeye döndürür; dar ekranda tam genişlik.
- İçerik (plan başına, her satır "adım · durum · Git"):
  | Satır | Kaynak |
  |---|---|
  | 5 Storyboard: keyframe var/yok, göz denetimi ok/eksik/bayat, niyet durumu | `GET /storyboard` `shots[].keyframe`, `GET /approvals` `keyframe[id]`, `GET /intent` `shots[].state` |
  | 6 Animatik | "plan bazında izlenmiyor" |
  | 7 Çekim: motor, take sayısı | `shots[].engine`, `GET /dailies` `groups[].takes` |
  | 8 Dailies: seçili take, RED/YEDEK sayısı | `groups[].selected_take`, `takes[].karar` |
  | 9 Kurgu: kurguda mı | `GET /edit` `edit_json.klipler[].shot` |
  | Pickup: bu planın kayıtları ve durumları | `GET /pickup` `kaynak_shot` |
  | 10–13 | "plan bazında izlenmiyor" |
- Eylemler: "Yeniden çek", "Ek çekim iste" (§9), "Çekim'de seç" (Çekim adımına geçer ve `disSecim` ile planı seçer), "Plan ayrıntısını düzenle": `ShotDetail` çekmecenin içinde `inline={false}` (bileşenin kendi çekmece kipi, `ShotDetail.tsx:31`) bağlanır; `intent`, `continuityOptions`, `ratioClass` (`aspect === '21:9' ? 'ratio-21x9' : 'ratio-16x9'`, `StoryboardView.tsx:274` ile aynı), `onIntent`, `onStoryboard`, `reload` çekmecenin yüklediği `GET /storyboard` ve `GET /intent` verisinden. `ShotDetail` bağlıyken Esc'i o yönetir (kendi kaydedilmemiş değişiklik sorusu), çekmece dinlemez. Böylece ShotDetail'in bütün eylemleri (niyet, kamera, bitiş karesi, an işareti, motor, Blender düğmeleri) her adımdan erişilir; `StoryboardView` içindeki yerinde kalır.

## 12. Şerit

- Tek satır; faz başlıkları (Geliştirme, Ön prodüksiyon, Prodüksiyon, Post) grup etiketi; kapılar fazlar arasında dar "K1"/"K2" öğesi (turuncu kenar, "Pilot durak 1/2" ipucu).
- 5 durum, renk + işaret + yazı (renge tek başına güvenilmez):
  | Durum | İşaret | Yazı | Renk belirteci |
  |---|---|---|---|
  | boş | ○ | "boş" (Master atlandıysa "atlandı") | `--as-sirada` |
  | öneri | ◐ | "öneri" (pilot ön-onayıysa "pilot önerisi") | `--as-siradaki` |
  | onaylı | yok (yeşil şerit) | erişilebilir adda "onaylı" ya da onay kavramı olmayan adımda "tamam" | `--as-yapildi` |
  | kilitli | ■ | "kilitli" | `--as-yapildi` + kalın kenar |
  | eskimiş | ▲ | "eskimiş" + neden `title`'da | `--as-eskimis` |
  Ek olarak "şimdi" (hazırlık `simdi` ya da ilk onaylı/kilitli olmayan adım) kırmızı alt çizgi ve "sizden bekleniyor" (bugünkü dil).
- Durum eşlemesi (saf işlev `adimDurumu13`): §6.1 kaynaklarından; kural tablosu plan G9'da test edilir. Hazırlık: `yapildi` → onaylı (Süreklilik'te `gorsel_kimlik` yapıldı → kilitli; Look'ta Look DNA kilitli → kilitli), `eskimis` → eskimiş, ilk alt adım yapıldı ikincisi değil → öneri (Senaryo, Süreklilik), aksi boş. Üretim: `gui_stages` TAMAM → onaylı; gerçek kısmi çıktı sinyali (dailies SIRADAKI = take var; besteci SIRADAKI = cue var; ses SIRADAKI = miks planı dolu; storyboard tahta>0; kurgu klip>0; çekim take>0; animatik maketli cue>0) → öneri; ATLANDI → boş "atlandı"; aksi boş. Durak modelinin SIRADAKI'si (storyboard s4, cekim s5, kurgu s6) tek başına öneri sayılmaz (fail-closed). Eskimiş: §5.6 sinyalleri + §7 kilitten türeyen; Animatik, Çekim, Dailies, Kurgu, Master kendi sinyali yok: ayrıntı panelinde "kendi eskimişliği izlenmiyor".
- Kapalı fazlar: bütün adımları onaylı/kilitli ve seçili adım içinde olmayan faz daraltılır: "Geliştirme ✓ 2/2" tek düğme (`aria-expanded="false"`), tıklayınca açılır (oturum içi durum, kalıcı değil).
- Klavye: roving tabindex, ←/→ öğeler arası (faz başlıkları ve kapılar dahil), Home/End, Enter/Space seçer; seçili öğe `aria-current="step"`; seçili öğe görünür alana kaydırılır (bugünkü davranış).
- Dar ekran (<980 px): şerit kendi içinde yatay kayar; <640 px yalnız seçili adımın fazı açık, diğer fazlar başlık düğmesi.

## 13. Erişilebilirlik
Şerit `nav aria-label="Üretim adımları"`; her öğenin erişilebilir adı "N Ad, durum[, neden]"; kolonlar `aside`/`section` etiketli; çekmece odak tuzağı (`inert`) ve odak dönüşü; daraltma düğmeleri `aria-expanded`; durum değişimi `role="status"` ile duyurulur; odak halkası `--as-odak`; hareket yok ya da `prefers-reduced-motion`'a uyar; Türkçe metin doğru diyakritikle.

## 14. Hata, boş ve yükleniyor halleri
- Kolon verisi yüklenirken satır yer tutucusu "Yükleniyor…" (`role="status"`); hata: "Okunamadı: <neden>" + "Yeniden dene"; orta kolon etkilenmez.
- `uretim-durum` alınamazsa şerit `akis-sayfa` + `gui_stages` ile çizilir, kilit ve yeni sinyaller "bilinmiyor" (asla onaylı/kilitli değil).
- Boş: "Bu adımdan henüz çıktı yok" ve ilgili adıma "Git".
- Çekmece: plan bulunamazsa "Bu plan artık plan listesinde yok"; ShotDetail verisi yüklenemezse düzenle bölümü yerine hata satırı.
- Mevcut `AkisHataSiniri` her kolonu ayrı sarar: bir yan kolonun çökmesi ortayı düşürmez.

## 15. Yaklaşımlar

### 15.1 Teslim sırası (kullanıcı seçti: B)
- **A. Katmanlı:** önce durum modeli, sonra müzik modu ve şerit, sonra kilitler, en son üç kolon ve çekmece (Hazar'ın önceki parça sırası). Erken çok altyapı, görünür sonuç geç.
- **B. Önce tek ekran (SEÇİLEN):** Çekim'i kabuk + çekmece + kolonlar + eylemle bitir, kalıbı yay, sonra şerit/sıra, sonra kilitler. Hazar'ın son yönergesi; sonuç ilk fazda görünür, kabuk gerçek bir ekranda sınanır.

### 15.2 Kolon yerleşimi için düşünülenler
- **a. Orta kolonda mevcut bileşen + yeni salt okunur yan kolonlar (SEÇİLEN):** işlev kaybı yok, yan kolonlar küçük ve testli.
- **b. Ekranları üç kolona bölmek (bileşen içini yeniden düzenlemek):** her ekranın yeniden yazımı; R2'ye aykırı, gerileme riski yüksek. Elendi.
- **c. Yan kolonlar yerine sekmeli "Girdi / İş / Çıktı":** dar ekranda iyi ama "önceki/sonraki aynı anda görünür" niyetini kaybeder; yalnız <980 px kipinde bu davranışa yaklaşılır.
- **d. Yan kolon verisini tek yeni toplu uçtan almak:** kolon başına özel uç; mevcut GET'ler zaten var, tekrar. Yalnız gerçek yeni sinyaller (§8) için tek uç.

## 16. Kararlar (denetleyici; asistanın kararları, Hazar'ın değil)
- R1 İlk ekran Çekim.
- R2 Orta kolon mevcut bileşenin kendisi; yan kolonlar yeni, salt okunur, mevcut GET'lerden. Tek bileşen davranış değişikliği: `CekimKuyrukView`'e isteğe bağlı `disSecim` prop'u (§9); ayrıca `PickupPanel`'in yerel tipleri `types.ts`'e taşınır (davranış aynı).
- R3 Kolonlar daralır; tercih tarayıcı başına `localStorage`; 640 px'te yatay taşma yok.
- R4 Sunucu doğruluğu yerinde. Yeni arka uç yalnız: `GET /uretim-durum` (salt okunur), `PUT /muzik-modu`, `POST`/`DELETE /approvals/picture-lock` (skill `onay.py` yeni `picture_lock` kapısı, `sinema.py onay` üzerinden), `DELETE /approvals/storyboard` (mevcut `onay geri-al`), `00_brief/kilit_gecmisi.json`. KİLİT 1 için mevcut `POST /approvals/storyboard`; pickup için mevcut `/pickup` ve `PATCH /dailies/{take}/vote`.
- R5 Eski adresler §6.4 tablosuyla çözülür.
- R6 Eskimiş yalnız gerçek sinyalle; Animatik/Çekim/Dailies/Kurgu/Master için kendi sinyali yok, "izlenmiyor".
- R7 GPU işi yalnız bugünkü onay yolundan; pickup/yeniden çek yalnız kuyruğa döndürür.
- R8 Her faz bağımsız gönderilir, testler yeşil + commit + devir notu.
- R9 (eklendi) Kilitten türeyen eskimişlik gerçek sinyaldir (kilit kaydı ve geçmişi); neden metniyle gösterilir.
- R10 (eklendi) KİLİT 1 yeni kayıt değil, mevcut storyboard onayıdır (zaten çekim kapısı ve pilot durak 1'in yazdığı kayıt).
- R11 (eklendi) "Yeniden çek" yeni kayıt değil: RED oyu + `GET /dailies`'ten türetilen liste.
- R12 (eklendi) Alt eylem onay yazmaz; onay orta kolondaki not kutusundan (yönetmenin sözü).
- R13 (eklendi) Müzik modu yalnız ön yüz davranışını (kopya, Skor'un yumuşak ön koşulu) değiştirir; şerit sırası (diyagram) ve pilot değişmez.
- R14 (eklendi) Picture lock danışma niteliğindedir: sunucuda hiçbir uç onu beklemez.
- R15 (eklendi) Animatik ve Skor aynı `BesteciView`'i iki ayrı örnekle (`key`) açar; Animatik üretim düğmesi `StoryboardView`'de kalır, Animatik sağ kolonu dosyaları listeler.

## 17. Hazar'a ait açık kararlar (güvenli varsayılanla, hiçbiri işi durdurmaz)
1. Varsayılan müzik modu: **Music-First** (varsayılan uygulanır).
2. Picture lock sert kapı olsun mu (Master/Skor üretimini sunucuda engellesin mi)? Varsayılan: **hayır, danışma**.
3. Pilot Picture-First'e uysun mu (durak 2'de beste yapmasın)? Varsayılan: **pilot değişmez**.
4. Erişilemeyen eski kod (ör. `BriefView` gömülü olmayan başlık dalları, `AksiyonCubugu`'nun eski "rehber bitince ana eylem" dalı, `sonraki_ekran`) silinsin mi? Varsayılan: **silinmez**, Faz 5'te listelenir.
5. Look DNA kilidini açma ucu eklensin mi? Varsayılan: **eklenmez** (bugünkü davranış).
6. Plan niyet kartları Senaryo'ya taşınsın mı? Varsayılan: **Storyboard'da kalır**.
7. `dist` derlemesi ve 8742 yeniden başlatma zamanı (değişmedi).

## 18. Ertelenenler (önerideki öğeler) ve neden
- "2 Senaryo (beat, niyet)": plan niyet kartları plan listesine bağlıdır ve `ShotDetail`/`NiyetPanel` içindedir; Senaryo'ya taşımak bileşen yeniden yazımı ister (R2). Senaryo'da sahne düzeyi niyet/beat zaten senaryo aracında.
- "6 Animatik" üretim düğmesi ayrı ekranda değil (R15).
- Animatik/Çekim/Dailies/Kurgu/Master için kendi eskimişlik sinyali (R6; yeni bağlılık izleme ayrı tasarım).
- Pilotun müzik moduna göre sıra değiştirmesi (açık karar 3).

## 19. Doğrulama ve kabul ölçütleri
1. Şerit 13 adım + 2 kapı, 4 faz başlığıyla çizilir; 16 bugünkü adımın her biri §6.2'deki yerde erişilir (vitest: her eski kimlik bir kapsayana düşer).
2. §6.4'teki her adres doğru adımı seçer ve kanonik biçime geçmişe eklemeden düzelir (vitest tablo testi, 25+ satır).
3. 15 ekranın her biri `UcKolon` içinde; orta kolon bileşeni bugünkü prop'larla bağlanır (vitest: sahte bileşenin aldığı prop'lar bugünküyle aynı, `disSecim` hariç).
4. Plan çekmecesi 7 üretim adımından ve 2 kapıdan açılır; Esc odağı geri verir; `ShotDetail` çekmecede bağlanır.
5. "Yeniden çek" yalnız `PATCH /dailies/{take}/vote` RED gönderir; "Ek çekim iste" yalnız `POST /pickup`; hiçbir testte `/shoot/start`, `/shoot/dry-run`, `/oto/start` çağrılmaz.
6. KİLİT 2 yalnız not dolu tıklamayla `POST /approvals/picture-lock`; skill `--kaynak otomatik`'i reddeder (pytest); kurgu imzası değişince `uretim-durum.kilit_2.durum == "bayat"` (pytest); `DELETE` sonrası `kaldirildi` (pytest).
7. `uretim-durum` dosya yazmaz (pytest: anlık görüntü eşit), bozuk JSON'da 200 + `hatalar`.
8. 640 px ve 1280 px'te `document.documentElement.scrollWidth <= innerWidth` (canlı kontrol, 5173).
9. `tsc` temiz; tam vitest; `gui/backend/tests` + `skills/sinema-studyo/tests` pytest; `test_onyuz_sozlesmesi.py` yeşil (her yeni rotanın ön yüz çağıranı var); yedek derleme başarılı.
10. Canlı tur (5173, `amat` ve `sektor-09`, yalnız gezinme ve okuma): her adım açılır, konsol hatası yok, hiçbir iş başlamaz.

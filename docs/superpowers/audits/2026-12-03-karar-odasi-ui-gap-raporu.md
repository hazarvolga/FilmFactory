# Karar Odası UI/UX GAP Raporu (2026-12-03)

Kapsam: Karar Odası SPA (`gui/frontend/src/karar`), dal `claude/karar-kuyrugu-yeni-on-yuz`, son commit `a530269`. `main`e alınmadı.
Yöntem: 5178'de 1440x900'de 10 ekranın tamamı gezildi (izole `deneme-bosta` filmi), her ekranın DOM'u sayıldı (select, radiogroup, görsel, başlık, tekrar eden etiketler), arayüzün çağırdığı `/api` uçları backend rotalarıyla statik eşlendi.

## 1. Karar

**Bugünkü hâli standart bir admin paneli / form dashboard'u. Cinema Studio HUB kalitesinde değil.**

Paritede hedefimiz "eski Studio'nun hiçbir kartı eksik olmasın" idi ve bu sağlandı. Ama bu, eski formların SPA kabuğuna taşınması demek. Yeni bir sinema deneyimi tasarlanmadı. Sonuç: işlev tam, his yok.

| Ölçüt | Durum |
|---|---|
| İşlev paritesi | Tam (EKSİK satırı yok) |
| Görsel dil | Koyu tema, tek tip kart yığını, sade form kontrolleri |
| Önizleme merkezli akış | Yok (video/kare ekranın yardımcı öğesi, merkezi değil) |
| Plan/çekim merkezli çalışma yüzeyi | Yok (ekranlar form + tablo) |
| Sinema görsel kimliği (kare, kadraj, ışık, ritim) | Neredeyse yok |

Önemli: "Cinema Studio HUB" için bugüne kadar özgün, yazılı bir tanım yapılmadı (Hazar teyit etti; repoda da yok). Bu yüzden aşağıdaki kıyas **proje ölçütü değil, benim referansım**: sinema stüdyosu HUB'larında ortak görülen özellikler (önizleme/tuval merkezi, plan şeridi, görsel kamera ve ışık seçicileri, tek bakışta durum). "Standart dashboard gibi mi" sorusunun cevabı bu referansa göre; "başta istenen kaliteye ulaştı mı" sorusu ise tanım olmadığı için cevaplanamaz. Önce HUB tanımının yazılması gerekir (bkz. öneri 0).

## 2. Ekran ekran bulgular

Sayılar DOM'dan: yükseklik (px), açılır liste (select), radiogroup (çip), `img`/`canvas`/`video`.

| Ekran | Yükseklik | select | çip grubu | Görsel öğe | Gözlem |
|---|---|---|---|---|---|
| Başlangıç | 1062 | 2 | 0 | yok | Düz form: Tür çipi var, "Film en-boy oranı" hâlâ açılır liste. Süre/platform/bütçe çip önerileri güzel, ama sayfa baştan sona form |
| Hikâye | 870 | 0 | 0 | yok | Metin odaklı, kabul edilebilir |
| Storyboard | 1910 | 1 | 0 | 1 video | Plan başına 3 üretim yolu (AI / Kodla / Blender) iki kez listelenir; kare önizleme küçük, storyboard "tahta" gibi değil liste gibi |
| Animatik | 1181 | 0 | 2 | yok | Zoom ve cue çipleri iyi; video, tempo, müzik kartları alt alta |
| Çekim | 2077 | 4 | 0 | 1 video | Eski kuyruk ekranı SPA kartının altına eklenmiş; "Yenile" 3 kez, "Gece Kuyruğuna Ekle" 2 kez |
| Dailies | 1815 | 0 | 2 | 1 video | Karar düğmeleri iki yerde (SECILDI/YEDEK/RED tekrarı), plan ve kaynak artık çip |
| Kurgu | 2006 | 3 | 0 | yok | Zaman çizelgesi gerçek ve iyi; ama aynı düğme kümesi iki kez, iki başlık ("Kurgu ve Resim Kilidi" ve "Kurgu ve Kinetik Fragman Masası") |
| Skor ve ses | 2462 | 0 | 0 | 1 canvas (dalga) | En uzun ekran; müzik/miks/TTS kartları peş peşe |
| Master | 2111 | 4 | 0 | yok | Yükseltme formu ekranda iki kez |
| Teslim | 2519 | 3 | 0 | yok | Lisans kartı ve onay kutusu iki kez, en uzun sayfa |

Toplam 17 açılır liste kaldı (Başlangıç 2, Storyboard 1, Çekim 4, Kurgu 3, Master 4, Teslim 3). Senin "seçenek alanları görünür çip olsun" kuralınla çelişiyor.

Ekran görüntüsü ve DOM'a göre 9 ekranda ortada duran tek bir "tuval" yok. Kullanıcı her ekranda önce bir form okuyor, sonra eylem arıyor. Tek istisna Kurgu'nun zaman çizelgesi ve Dailies'in video kartı.

## 3. Tekrar eden UI öğeleri

Eski görünümü SPA kartının altına aynen eklemek (EskiUyum) tekrar üretti. Etiket bazlı sayım:

| Ekran | Tekrar eden öğeler |
|---|---|
| Kurgu | Seçili take'lerden doldur ×2, Kaba Kurgu + EDL/FCPXML ×2, AI klip sesini sustur ×2, Hareket Analizi ×2, An Havuzu ×2, Kinetik Fragman ×2; ayrıca iki ritim stili seçici, iki pickup kartı, iki "Tipografi/Motion Graphic" onay kutusu |
| Master | QC Kontrol ×2, Seçili Videoyu Yükselt ×2, Kaynak Video ×2, Hedef Çözünürlük ×2, Yükseltme Motoru ×2, Codec ×2 |
| Dailies | RED ×3, İzledim ×2, SECILDI ×2, YEDEK ×2, plan etiketi ×2, Higgsfield ×2 |
| Çekim | Yenile ×3, Gece Kuyruğuna Ekle ×2 |
| Teslim | Lisans Raporu Oluştur / Yenile ×2, "Sosyal Merkez'e göndermeyi onaylıyorum" ×2 |
| Storyboard | AI ile üret / Kodla üret / Blender ile üret ×2 |
| Skor ve ses | -14 LUFS Master ×2 |
| Başlangıç | "30 dk" (süre ve bütçe çipi, yanlış alarm; farklı alanlar) |

Etki: kullanıcı aynı eylemin hangisinin "asıl" olduğunu bilemiyor. Çoğu çift aynı uç çağırdığı için çelişki yok, ama kafa karıştırıyor ve sayfayı uzatıyor.

## 4. Backend bağlantısı

Statik tarama: arayüzde 148 farklı `/api` uç deseni, backend'de 196 rota.
- 135 desen backend rotasıyla birebir eşleşti.
- 13 desen eşleşmedi; hepsi `base + yol` biçiminde dinamik kurulan adresler (ör. `cast/objects/${id}` + sonek) ve düz regex ile çözülemedi. Hiçbiri yetim olarak doğrulanmadı.
- Statik taramada HTTP metodu ve sonek tek tek doğrulanmadı.

Canlı doğrulanan yollar (izole kökte, gerçek veriyle): Dailies karar yazma (take-log.csv'ye yazıldı), Kurgu Sil + Kaydet (edit.json 2→1), telemetri akışı, müzik/cue okuma, tüm 10 ekranın okuma uçları. Canlı doğrulanmayanlar: GPU gerektiren çekim, 4K yükseltme, bulut video, TTS, müzik üretimi (vitest uç çağrısı düzeyinde var).

Sonuç: "Kartların hepsi backend'e bağlı mı?" sorusuna statik olarak evet, canlı olarak yazma yollarının bir kısmı için evet, ağır üretim uçları için kanıtlanmadı.

## 5. Referans HUB kıyasına göre GAP (ölçüt: benim varsayımım, onaylı tanım değil)

| # | Beklenen (referans HUB) | Şu an | GAP |
|---|---|---|---|
| G1 | Merkezde büyük önizleme/tuval, çevresinde araçlar | Her ekran kart yığını, video küçük kartta | Yüksek |
| G2 | Üstte/altta sürekli plan şeridi (kare küçük resimleri, durum rozeti) | Plan listesi tablo/liste, ekranlar arası şerit yok | Yüksek |
| G3 | Kamera, lens, ışık seçimi görsel çiplerle | Çoğu form alanı yazı etiketli, 17 açılır liste | Orta |
| G4 | Ekranlar arasında tek bakışta ilerleme ve engel göstergesi | Sekme şeridi + "Ekran 1/10" metni | Orta |
| G5 | Ekranlar kısa, tek odak | 1000-2500 px'lik uzun kaydırma | Yüksek |
| G6 | Tek eylem tek yerde | Çift kontroller (bkz. 3) | Yüksek |
| G7 | Sinematik tipografi ve ritim (boşluk, vurgu rengi hiyerarşisi) | Tek ağırlık, her kart aynı kenarlık ve dolgu | Orta |
| G8 | Boş durumda yönlendirme ve örnek kare | Düz metin uyarı kutuları | Düşük |

## 6. Güçlü yanlar

- Zaman çizelgesi (Kurgu): V1/V2/Zaman, giriş/çıkış kare, geçiş, Böl/Sil/Geri Al, yakınlaştırma. Gerçek kurgu aracı hissi veren tek yer.
- Üst şerit: telemetri (bellek, MLX, GPU), pilot kontrolleri, karar günlüğü bir bakışta.
- Çip kullanımı Başlangıç süre/platform/bütçe, Animatik ve Dailies'te doğru oturdu.
- Erişilebilirlik temeli iyi: radiogroup/radio rolleri, bölge etiketleri, hata sınırı.
- Veri bağı sağlam: tüm okuma uçları 10 ekranda hata vermedi.

## 7. Öneriler (öncelik sırasıyla)

0. **Cinema Studio HUB'ı tanımla.** Hangi ekran merkez (tuval), plan şeridi neyi gösterir, hangi seçimler görsel çip, "bitti" ölçütü ne. Tanım yokken 3-5 numaralı işlere başlamak tahmin üzerine tasarım olur. Hazar onaylarsa bir sayfalık tanım ve tek ekran (Storyboard veya Çekim) taslağı çıkarırım.
1. **Çift kontrolleri tek karta indir** (G6). En ucuz, en görünür kazanç. Eski görünümün tekrar eden parçaları gizlenir, SPA kartı tek kaynak olur. Kurgu, Master, Dailies, Çekim, Teslim.
2. **Kalan 17 açılır listeyi çipe çevir** (G3). Eski bileşenlere isteğe bağlı prop ile.
3. **Sürekli plan şeridi** (G2, G4). Tüm ekranların üstünde kare küçük resimleri ve durum rozetleriyle tek şerit.
4. **Önizleme merkezli yerleşim** (G1, G5). Her ekranda sol/üst büyük önizleme, sağda kısa araç paneli; uzun formlar katlanır bölümlere.
5. **Görsel dil** (G7, G8). Vurgu hiyerarşisi, boş durum kareleri, kamera ve ışık için görsel çipler.

Önerilen sıra: 1 ve 2 küçük işler (parite sonrası), 3-5 ayrı tasarım işi. 3-5 için önce bir HUB ekran taslağı (Storyboard veya Çekim) çizilip onaylanmalı.

## 8. Sınırlar

- Bulgular yalnız boş sayılabilecek `deneme-bosta` filmiyle görüldü: 1 plan, 1 take, 1 cue. Dolu bir filmde (çok plan, çok take, kare küçük resimleri) görünüm daha iyi olabilir; `img` sayısının 0 çıkması kısmen bundan.
- Kontrast ve dokunma hedefi ölçülmedi; yalnız rol ve etiketler görüldü.
- Backend eşlemesi statik; metot ve sonek doğrulanmadı.
- HUB ölçütü yazılı olmadığı için kıyas varsayıma dayanıyor.

---

# EK: HUB referans görselleriyle karşılaştırma (Hazar'ın `HUB/` klasörü)

Bölüm 1, 5 ve 7'deki "tanım yok, kıyas benim varsayımım" notu bu ek ile aşıldı: `FilmFactory/HUB/` içindeki 14 PNG artık proje ölçütü. Dosyalar: Pano, Projeler, Kurulum, Proje Özeti, Başlangıç, Hikâye, Storyboard, Animatik, Çekim, Dailies, Kurgu, Skor ve ses, Master, Teslim. Aşağıdaki karşılaştırma bu görsellere göredir; görseller yüksek doğrulukta konsept tasarım, koda bağlı değil.

## E1. HUB'ın tasarım dili (görsellerden çıkan kurallar)

1. **Üç kolon, ortada büyük önizleme:** sol = liste (plan/sekans/sahne/klip/cue, küçük resimli), orta = tuval (kare, video, zaman çizelgesi), sağ = seçili öğenin ayrıntısı ve tek ana eylem. Storyboard, Çekim, Dailies, Kurgu, Animatik, Skor ve ses, Hikâye bu kalıbı izliyor.
2. **Tek ana eylem, turuncu dolu düğme, sağ panelin altında:** "Kareyi onayla", "Kuyruğa ekle", "Take B'yi kurguya al", "Görüntü kilidini onayla", "Master oluştur", "Teslim paketini hazırla", "Brief'i kaydet", "Sahneyi kaydet".
3. **Her ekran bir viewport'a sığıyor.** Uzun kaydırma yok; ayrıntılar katlanır ("Yaratıcı ve teknik ayrıntılar", "Brief metni").
4. **Küçük resimler her yerde:** plan listesi, take'ler, klipler, sekanslar, karar bekleyenler, iş kuyruğu satırları.
5. **Üst gezinme tek şerit:** `Cinema Studio Hub | film seçici | Hikâye Storyboard … Teslim`; üstte `Pano / Projeler / Kurulum`; film içinde `Proje özeti / Kararlar / İş kuyruğu`.
6. **Durum dili:** Hazır / Seçili / Bekliyor rozetleri, ilerleme çubuğu, yeşil onay işaretleri, "2 iş sırada".
7. **Tek vurgu rengi (amber), koyu yüzey, büyük başlık, nefes alan boşluk.**
8. **Proje özeti:** üretim akışı 3 grupta (Hazırlık / Prodüksiyon / Post ve teslim), kilit durumları (Ön prodüksiyon kilidi, Görüntü kilidi), "Karar bekleyenler" ve "İş kuyruğu" kartları, "Son çıktı" şeridi.

## E2. Ekran ekran: şimdiki Karar Odası ↔ HUB

| Ekran | HUB'da | Şimdi | GAP |
|---|---|---|---|
| Pano | Dört özet kartı, Son projeler (kart/tablo), Aktif/Son işler | Ayrı Pano sayfası var (App), Karar Odası kabuğunda yalnız `Pano / Projeler / Kurulum` bağlantıları | Orta: dil ve yerleşim hizalanmalı |
| Projeler | Yeni film formu + kart/tablo listesi, aşama rozeti, uyarı | Mevcut sayfa var, görsel dil farklı | Orta |
| Kurulum | 4 özet kartı + sekmeli doctor tablosu | Mevcut sayfa var | Düşük-Orta |
| **Proje özeti** | Üretim akışı, kilitler, karar bekleyenler, iş kuyruğu, son çıktı | **Yok.** Film açılınca doğrudan Başlangıç gelir; "Kararlar" ve "İş kuyruğu" sekmeleri yok (karar günlüğü sağ üstte düğme olarak duruyor) | **Yüksek**: HUB'ın "karar odası" kimliği tam burada, ve eksik |
| Başlangıç | İki kolon: form + sağda görsel/brief durumu; yayın hedefi, süre, plan sayısı, platform, en-boy, GPU, fps hep açılır liste | Tek kolon uzun form, çip ağırlıklı, sağ özet kolonu yok | Orta |
| Hikâye | Sol sahne listesi, orta senaryo editörü (Anlatım/Sinopsis/Senaryo sekmeleri), sağ sahne niyeti + karakterler + yönetmen notu + kare + "Sahneyi kaydet" | Yönetim metin odaklı, sağ bağlam kolonu yok | Orta |
| Storyboard | Sol plan listesi, orta 2x2 büyük kare ızgarası, sağ plan ayrıntısı (kamera, ölçek, süre, çekim niyeti) + "Kareyi onayla" | Uzun form/liste, 1 küçük video, 3 üretim yolu düğmesi iki kez | **Yüksek** |
| Animatik | Sol sekans listesi (küçük resimli), orta önizleme, sağ tempo + geçici müzik + VU, alt plan şeridi + müzik dalga formu | Video kartı + tempo/müzik kartları alt alta, plan şeridi yok | **Yüksek** |
| Çekim | Sol plan listesi (rozetli), orta büyük kare + ilk/son kare, sağ motor/süre/kamera/seed + "Kuyruğa ekle", alt iş kuyruğu tablosu | Eski kuyruk görünümü SPA kartının altında, form + tablo, "Yenile" ×3 | **Yüksek** |
| Dailies | Sol plan listesi, orta video + 3 take küçük resmi + A/B karşılaştır, sağ yönetmen kararı + "Take B'yi kurguya al" / "Yeniden çekim iste" | Karar düğmeleri iki yerde, take'ler kart listesi | **Yüksek** |
| Kurgu | Sol klipler, orta önizleme, sağ plan ayrıntısı (kırpma, geçiş, ek çekim) + "Görüntü kilidini onayla", alt gerçek zaman çizelgesi (V2/V1/A1/A2, oynatma başlığı) | Zaman çizelgesi var ve çalışıyor; ama önizleme videosu ve klip küçük resimleri yok, aynı düğme kümesi iki kez | Orta-Yüksek (en yakın ekran) |
| Skor ve ses | Sol cue listesi, orta önizleme, sağ mikser (faderlar, VU, M/S), alt çok kanallı dalga formu, "Miksi önizle" | Kartlar peş peşe, 1 canvas | **Yüksek** |
| Master | Orta büyük oynatıcı, sağ master ayarları + kalite kontrol tik listesi + "Master oluştur", alt kaynak/aday seçici | Form kartları, yükseltme formu iki kez | **Yüksek** |
| Teslim | Sol onaylı master özeti + kare, orta teslim paketi onay kutuları + son kontroller, sağ çıktı ayarları + "Teslim paketini hazırla" | En uzun sayfa (2519 px), lisans kartı ve onay kutusu iki kez | **Yüksek** |

## E3. Revize hüküm

Referans artık yazılı olduğu için ilk hükmü netleştiriyorum: **Karar Odası, HUB kalitesinde değil; HUB'ın "karar odası" mimarisini (üç kolon, küçük resimli listeler, tek ana eylem, bir viewport'a sığan ekran, Proje özeti) henüz uygulamıyor.** İşlev tarafı (parite) HUB'dan geniş; görsel ve etkileşim tarafı HUB'ın gerisinde.

## E4. HUB görselleriyle çelişen kurallar: karar gerekiyor

Bunlar uygulama başlamadan netleşmeli, yoksa işi iki kere yaparız:

1. **Açılır liste mi, çip mi?** HUB görselleri Başlangıç, Çekim, Master, Teslim, Animatik, Kurgu'da açılır liste kullanıyor ("Yayın hedefi", "Süre hedefi", "Motor", "Kamera hareketi", "Çözünürlük", "Codec", "Çıktı formatı"…). Daha önce verdiğin kural "seçenek alanları görünür çip olsun, açılır liste olmasın". Hangisi geçerli? Öneri: az seçenekli alanlar (≤6) çip, uzun listeler (hedef konum, film seçici) açılır liste kalsın.
2. **Kırpma yok kuralı ↔ HUB'ın sade ekranları.** HUB her ekranda 5-8 kontrol gösteriyor; eski Studio ve SPA ekranlarında 25-35 düğme var (Kurgu 27, Çekim 29, Storyboard 34). Tek viewport'a sığdırmak için kartlar **kaldırılamaz, yalnız katlanabilir**: ana yüzey HUB gibi sade, kalan kartlar "Gelişmiş" katmanında. Bu, "hiçbir kart eksik olmasın" kuralını korur. Onay gerekli.
3. **Üst gezinme tutarsızlığı kendi görsellerinde:** Dailies görselinde `Geliştirme / Ön prodüksiyon / Çekim / Dailies / Kurgu / Post` + sağda "2 iş sırada" var; diğer tüm ekranlarda 10 adımlı şerit. Hangisi nihai? Öneri: 10 adımlı şerit nihai, "Geliştirme / Ön prodüksiyon / Çekim / Post" gruplaması Proje özeti'ndeki 3 grup (Hazırlık / Prodüksiyon / Post ve teslim) ile birleşsin, "iş sırada" sayacı üst şeritte sağda kalsın.
4. **Proje özeti ve "Kararlar" / "İş kuyruğu" sekmeleri:** yeni ekranlar. Mevcut `Uyarılar ve karar günlüğü` düğmesi ve pilot kontrolü bunlara taşınacak mı? Öneri: evet, Proje özeti film açılınca ilk ekran olsun.
5. **Görseller gerçek filmden değil, üretilmiş konsept.** Dalga formları, VU ölçerler, 5.1 ses, HDR (Rec. 2020), "KinoGen 2.1" motoru, "Take A/B/C", "Ek çekim (B-roll)" gibi öğelerin arka uç karşılığı yok veya belirsiz. Her biri için "bağla / sonra / çıkar" kararı lazım.

## E5. Arka uç karşılığı: HUB'ın istediği, bugünün veri ucu

| HUB öğesi | Arka uç ucu | Durum |
|---|---|---|
| Plan listesi küçük resimleri | `/api/media/...` keyframe, `/storyboard` | Var |
| Sekans listesi (Animatik) | `/storyboard` (sahne/plan), animatik dosyası | Var; sekans gruplaması türetilecek |
| Çekim ayarları (motor, süre, kamera, seed) | `ShotEngineControls` uçları, `/shots/{id}/meta` | Var |
| İş kuyruğu satırları, ilerleme | `/api/queue`, `/api/jobs/{id}/stream` | Var |
| Take A/B/C + A/B karşılaştır | `/dailies`, `takes` | Take var; A/B yan yana oynatma arayüz işi |
| "Yeniden çekim iste" | `/dailies/{shot}/vote` RED + `/kurtarma/plan` | Kısmen; tek düğmede birleştirme gerek |
| Klip listesi, kırpma, geçiş, ek çekim (B-roll) | `/edit`, `/pickup` | Kırpma/geçiş var; "Ek çekim durumu" pickup'tan türetilir |
| Mikser faderları, VU, M/S | `/audio`, `/audio/mix/*` | Fader/VU için canlı seviye ucu yok (ölçüm `/audio/measure` toplu) |
| Çok kanallı dalga formu (Diyalog/Efekt/Ortam/Müzik) | `/music/cues/{id}/waveform` yalnız müzik | Diğer kanallar için uç yok |
| Kalite kontrol tik listesi (çözünürlük, ses, konteyner, LUFS) | `/master/qc` | Var |
| Teslim paketi (master, altyazı, lisans, künye) + hedef konum | `/license/report`, `/subtitles`, `/sosyal/*`; **künye ve paket hazırlama yok** | Künye ve toplu "paketi hazırla" ucu yok |
| Proje özeti (akış durumu, karar bekleyenler, son çıktı) | `/adimlar`, `/kararlar`, `/uretim-durum`, `/pilot` | Parçalar var; tek özet ucu yok, istemcide birleştirilebilir |

## E6. Önerilen uygulama sırası (onayına sunuluyor)

Kod değişikliği yok; bu bölüm plan. Her aşama ayrı commit, mevcut test ve canlı doğrulama kuralları geçerli.

0. **Kararlar (E4'ün 5 maddesi)**: Hazar onayı.
1. **Kabuk:** HUB üst şeridi (film seçici, 10 adım, "N iş sırada"), Proje özeti ekranı (`Proje özeti / Kararlar / İş kuyruğu`).
2. **Ortak üç kolon iskeleti:** `UcKolon` yerleşimi (sol liste, orta tuval, sağ ayrıntı + tek ana eylem) ve katlanır "Gelişmiş" katmanı; mevcut eski kartlar buraya taşınır, hiçbiri silinmez.
3. **Ekranlar, HUB'a en uzak olandan başlayarak:** Storyboard → Çekim → Dailies → Animatik → Skor ve ses → Master → Teslim; ardından Başlangıç ve Hikâye. Kurgu zaten en yakın olduğundan son cila.
4. **Çift kontroller:** üç kolon iskeletine taşırken her eylem tek yerde kalır (G6 kendiliğinden kapanır).
5. **Açılır liste → çip** E4/1 kararına göre.
6. **Eksik arka uç:** künye, teslim paketi hazırlama, kanal bazlı dalga formu, canlı VU (E5); önce "çıkar/sonra/bağla" kararı.

Bu sıra tahmini 7-9 ayrı iş; her ekran kendi başına taslak, test ve 5178'de gözle doğrulama gerektirir.

---
name: sinema-studyo
version: 2.11.0
description: Yerel AI film stüdyosu (Apple Silicon). Kısa film, reklam, fragman, müzik klibi, belgesel veya çok planlı AI video için brief, senaryo, storyboard, süreklilik, Blender 3B set ve plan sahnesi (kamera, ışık, mekân referansı, blockout keyframe), MiniMax H3 ve diğer motorlarla çekim, kurgu (DaVinci FCPXML/EDL), renk (.cube LUT), film müziği bestesi (ACE-Step; cue sheet, leitmotif, tempo haritası, hit point), seslendirme (Chatterbox, Kokoro, Google TTS), dudak senkronu, miks (LUFS, stem), jenerik, AI etiketi, 4K teslim, lisans raporu, dublaj ve altyazı, sosyal medya kesimleri (9:16), afiş ve basın kiti, inceleme notları, gece GPU kuyruğu ve proje arşivi. Use when the user says film yapalım, kısa film, reklam filmi, müzik klibi, senaryo, storyboard, keyframe, süreklilik, Blender, 3B set, blockout, floorplan, previz, H3, kurgu, DaVinci, color grade, film müziği, soundtrack, besteci, score, cue, ACE-Step, seslendirme, TTS, dublaj, altyazı, lip sync, miks, LUFS, jenerik, teslim, reels, dikey video, afiş, poster, basın kiti, festival, inceleme notu, gece kuyruğu, arşiv, or when a folder has a STATE.md written by sinema-studyo.
license: Proprietary (Non-Commercial Evaluation & Testing Only - All Rights Reserved)
---

# Sinema Stüdyo

Tek çatı altında bir film stüdyosu: yönetmen beyni (CAPP), süreklilik masası, çekim motorları,
kurgu, renk, **besteci**, ses teslim ve dağıtım departmanları ile bir yapım ofisi. Hepsi tek komut satırı üzerinden çalışır (GUI de aynı komutları ve modülleri kullanır, ajanlarla aynı kurallar geçerlidir):

```bash
S="<bu SKILL.md'nin bulunduğu klasör>/scripts"      # ör. ~/.claude/skills/sinema-studyo/scripts
python3 "$S/sinema.py" <komut> [argümanlar]          # komut listesi: python3 "$S/sinema.py" yardim
```

Aynı paket Claude Code, Codex, OpenCode ve Antigravity'de değişmeden çalışır; betikler kendi yerini
bulur, yolları `~/.config/sinema-studyo/config.json` ve ortam değişkenlerinden okur. Oturumun ilk
işi, kurulumdan şüphe varsa: `python3 "$S/sinema.py" doctor`.

> **Ana ilke:** Önce hikâye. Her görüntünün ve her cue'nun dramatik bir görevi var. Her çekim
> kesilebilmeli, her müzik girişi bir nedene bağlı. Yönetmen kullanıcıdır: sen önerir, üretir ve
> kanıt gösterirsin; kararı o verir.

## Çalışma kuralları

1. **Önce plan, sonra işlem.** Brief sohbette onaylanır; `baslat` onaydan sonra çalışır. GPU harcayan
   her adımdan (çekim, 4K, müzik, TTS) önce `--dry-run` ve süre tahmini göster, onay al.
2. **Dil:** Açıklamalar kullanıcının dilinde (varsayılan Türkçe). Video, görsel ve müzik promptları **İngilizce**.
3. **GUI:** Renk stüdyo içinde ayrı katmanda verilir (`07_renk/grade.json`, Renk ekranı); varsayılan teslim iç renkli master'dır. İnce kurgu ve DaVinci teslimi seçmelidir: temiz master + aynı LUT'lar. Sen FCPXML/EDL, `.cube`, kaba fragman ve an seçimlerini hazırlarsın. Terminal komutlarını kendin çalıştır.
4. **Anti-slop:** Senaryo, anlatım ve ekran metninde "adeta", "büyüleyici", uzun tire ve jenerik AI klişeleri yok.
   Müşterinin resmi sloganı izinsiz değiştirilmez.
5. **Dürüstlük etiketleri:** Süre ve kalite iddiaları `[ölçüldü]`, `[denenmedi]`, `[tahmin]` ile ayrılır.
6. **Ücretsiz ve yerel önce:** Yerel ve ücretsiz yol varsayılandır (H3, FLUX, ACE-Step, Chatterbox, MuseTalk).
   Bulut yalnız kullanıcı açıkça isterse ve maliyet söylenerek kullanılır.
7. **Durum:** Her aşama sonunda `sinema.py durum <film>` çalıştır; aşama tablosunu, atlanan kapıları ve
   "Sıradaki tek adım"ı otomatik bloğa o yazar. Yeni oturum STATE.md'deki bu satırdan başlar.
8. **Onay kaydı:** **Onay yönetmenindir, akışı kilitlemez.** Yalnız sert kapılar (bellek, H3 bölge ve lisans, kontrol gerekli keyframe, kilit keyframe, teslim) işi durdurur. Diğer eksik ya da bayat onaylar uyarıdır; yönetmen kararını sonucu görerek sonra verebilir. Ekrandan verilen onayda not isteğe bağlıdır. Ajan onay yazmaz, not uydurmaz, `--kapi-atla` kullanmaz; `h3_lisans_kabul` asla otomatik geçmez.
   Yönetmen bir kapıyı onayladığında sözünü `sinema.py onay ver ... --not "<sözü>"` ile kaydet (komut satırında `--not` şart).
   **İstisna (`kaynak: "otomatik"`):** Yalnızca kullanıcının başlattığı `sinema.py oto` pilotu `--kaynak otomatik` ile
   otomatik ön-onay kaydedebilir (arayüzde `Otomatik Onay` rozetiyle görünür; yönetmen sözü gibi yazılmaz, istenirse
   sonradan yönetmen onayıyla ezilir). `kaynak: "otomatik"` **asla** `h3_lisans_kabul` beyanı veremez ve `--kapi-atla` kullanamaz.
9. **Plan niyeti:** Yönetmen bir planı `niyet yaz` ile bir kez anlatır; düzeltme `niyet duzelt` ile gider. Yönetmenin
   cümlesini (`soz`) asla yeniden yazma. Yerel model iş bitince bellekten boşaltılır.

## Departmanlar ve komutlar

| Departman | Komut | Oku |
|---|---|---|
| Kurulum kontrolü | `doctor` | `README.md` |
| Yapım ofisi: film klasörü, durum, mekân keşfi | `baslat <slug>`, `durum <film>` | `templates/STATE.md`, `templates/mekan-kesif.md` |
| **Onay kaydı:** keyframe göz denetimi, storyboard ve tema onayı | `onay ver --kapi keyframe|storyboard|tema`, `onay geri-al`, `onay liste [--json]` | `scripts/_kapi.py` |
| Yönetmen beyni: modlar, kapılar, CAPP şablonları | (sohbet) | `references/capp/CAPP-CORE.md`, `references/capp/` |
| **Tam Sinema Bilgi Kütüphanesi (sıfır kırpma, 15 kitap):** sinema tarihi, görüntü yönetimi, ACES renk, ses/Chion, senaryo/mizansen/coverage, AI süreklilik/recovery, kurgu/pickup, ışık, yönetmen matrisi | (aktif aşamaya göre oku) | `references/kutuphane/INDEX.md` |
| Format, yönetmenlik ve animasyon zanaatı | (sohbet) | `references/formats.md`, `references/directing-craft.md`, `references/animasyon-prensipleri.md` |
| Süreklilik masası: karakter/mekân kilidi | `continuity.json` | `references/sureklilik.md` |
| **Plan niyeti:** yönetmenin cümlesi, plan türü, asıl an, bitiş durumu, ses olayı, kesilemez bayrağı | `niyet yaz|goster|duzelt|an` | `references/tarifler.json`, `scripts/_tarif.py` |
| **Hikâye hattı:** anlatım → sinopsis → senaryo (sahneler) → bağlantı denetimi → plan ve ses taslağı; her halka onaylı | `hikaye anlatim|sinopsis|sahneler|senaryo|baglanti|ice-aktar|plan-taslagi|ses-taslagi|kaydet|onayla|durum` | `references/hikaye-akisi.md` |
| **Model seçimi:** kurulu modeller, rol bazında seçim (metin, görsel, düzenleme, video, müzik, ses efekti, konuşma, transkripsiyon) | `ayar modeller [--sec rol=deger]` | `scripts/_modeller.py` |
| **Kamera hareketi kataloğu:** 92 hareket, 8 kategori; kısa İngilizce istem, ne zaman, modelin bozduğu yer, H3 uyumu (salt okunur) | `kamera liste|ara|goster [--json]` | `references/kamera-hareketleri.json`, `scripts/_kamera.py` |
| **Görsel masası:** karakter kartı, karakter sayfası (4 tam boy + 6 detay), mekân plakası, nesne/taşıt panosu, ışık plakası, referanstan keyframe, bölgesel düzeltme, detay, ekran bindirme | `gorsel karakter|sayfa|sayfa-panel|mekan|nesne|isik|revize|kare-al|foto-ekle|nesne-plan|onayla|kare|duzelt|detay|ekran`; `gorsel kare --hangi baslangic|bitis|ikisi` (kart iki kareli türse ikisi); `gorsel sayfa --yol otomatik|flux|3b` (10 görsel çağrısı, `--dry-run` hiç yazmaz), `gorsel sayfa-panel --sayfa AD --panel P` (yeni `_r<n>` sürümü, kaynak sayfa değişmez) | `references/sureklilik.md` §6, `references/vfx-kompozit.md`, `references/endustriyel-prop-tasarimi.md` |
| **Prop ve endüstriyel tasarım:** nesne tarifi, 3B yolu seçimi, 3B kaynak, kalite kapısı | `gorsel nesne|glb`, `blender ...` | `references/endustriyel-prop-tasarimi.md` |
| Previz: storyboard tahtası, animatic | `storyboard tahta|animatic` | `references/kurgu-renk-teslim.md` §1 |
| **Blender: 3B set ve plan sahnesi** (Master Set, plan `.blend`, kamera/lens, motive ışık, HDRI, floorplan, blockout → FLUX ilk/son kare) | `blender durum|kaynak polyhaven|set-kur|floorplan|sahne-kur|kareler|cekim|ac|glb-al|donanim` | `references/blender-sahne.md` |
| **Blender paketi** (vendor blender-skills): varlık/sahne QA, gün saati ve atmosfer, yağış/ıslaklık/şimşek, kadro turntable (4 açı) | `blender qa|atmosfer|hava|turntable` (`--sadece-plan` dry-run; turntable `--onay`) | `references/blender-sahne.md` §9 |
| Kamera: MiniMax H3 kuyruğu | `cekim <film>` | `references/h3-cekim.md` |
| **Zengin H3 promptu:** yerel dil modeli plan, sahne, Look DNA ve süreklilikten bölümlü İngilizce prompt yazar; CAPP §8 sırası, öz-denetim, tek geri bildirim turu, düşerse eski kurucu. Öncelik: override > taze zengin > kurucu. Pilot keyframe ve H3 öncesi kendisi tazeler | `prompt zenginlestir <film> --plan ID|--hepsi [--bayat] [--yaz] [--yeniden] [--on-kontrol] [--json]`, `prompt durum`, `prompt kaydet --metin` | `references/prompt-zenginlestirme.md` |
| Kamera: diğer motorlar (LTX, ComfyUI, özel CLI) | `motor liste`, `motor <film> --motor <ad>` | `engines/*.json` |
| Dailies: pafta, son kare, dikiş | `kare sheet|extract|seam` | `references/sureklilik.md` §4-5 |
| Kurgu ve conform (FCPXML/EDL, 4K) | `kurgu <film>` | `references/kurgu-renk-teslim.md` |
| **Besteci: film müziği (ACE-Step)** | `besteci spot|tempo|maket|uret|qc|duzelt|sec|birlestir` | `references/film-muzigi.md`, `references/besteci-zanaati.md` |
| Ses: seslendirme, VO tedavisi, dudak senkronu | `ses tts|toplu|tedavi|dudak` | `references/ses-tasarimi.md` |
| Efekt ve ortam sesi (Stable Audio) | `medya efekt`, `medya toplu` | `references/ses-tasarimi.md` |
| **Dinamik kurgu:** hareket ölçümü, an havuzu, duygu etiketli seçim, fragman, ritim kurgusu | `dinamik hareket|anlar|fragman|ritim` | `references/dinamik-kurgu.md` |
| Kurgucu stilleri (Murch, Schoonmaker, Walker, Lee Smith, Sixel ...) | `dinamik fragman --stil <ad>` | `references/kurgucu-stilleri.md` |
| Vuruş analizi, vuruşa kesme | `vurus analyze|plan|snap` | `references/formats.md` §3 |
| Miks, stem, LUFS, ducking | `miks plan|stems|master|duck|sahne|measure` | `references/ses-tasarimi.md` §4, `references/ses-muhendisligi.md` |
| Renk katmanı: LUT, skoplar, eşleme, iç renkli master, DaVinci paketi | `renk baslangic|ayarla|teslim|davinci-paket|make|scopes|match|grade`, `kurgu <film> --surum master --renk` | `references/kurgu-renk-teslim.md` §4, `references/renk-bilimi.md` |
| Bitirme: jenerik, AI etiketi, altyazı, export, QC | `bitir ...` | `references/kurgu-renk-teslim.md` §5 |
| Hukuk: lisans ve haklar | `lisans <film>` | `references/lisans.md` |
| İnceleme turu: TC notları → iş listesi, Resolve marker | `inceleme not|ice-aktar|liste|kapat|isaretci` | `references/yapim-ofisi.md` §1 |
| Gece kuyruğu ve sabah raporu | `kuyruk ekle|liste|calistir|rapor` | `references/yapim-ofisi.md` §2 |
| Arşiv ve yeniden üretim | `arsiv paketle|dogrula` | `references/yapim-ofisi.md` §3 |
| Dağıtım: dublaj, altyazı, dil sürümü | `dublaj hazirla|yazi|uret|srt|surum|dudak` | `references/dagitim.md` §1 |
| Dağıtım: sosyal kesimler, dikey çerçeve | `sosyal cerceve|kisa|guvenli` | `references/dagitim.md` §2 |
| Dağıtım: afiş, basın kiti, festival | `afis afis|basin` | `references/dagitim.md` §3 |

## Aşamalar ve onay kapıları

Sıra atlanmaz. Kısa işlerde sıkıştırılabilir ama brief + bölge kapısı + `continuity.json` kilidi asla atlanmaz.

| # | Aşama | Çıktı | Kapı (onay olmadan geçme) |
|---|---|---|---|
| 0 | Brief | `00_brief/brief.md`, `shotlist.json → territory` | Amaç, süre, platform, **gösterim bölgesi**, dil(ler), ton, müzik yönü, marka izni, GPU bütçesi |
| 1 | Mimari | `01_bible/` | Hikâye, dünya, karakter kilidi |
| 2 | Görünüm ve ses dünyası | `05-look-bible.md`, `continuity.json`, `06_ses/score_plan.json` (felsefe + palet + ton); 3B istenirse Blender Master Set | Görsel kilit, **skor felsefesi**, varsa Master Set onayı |
| 3 | Senaryo | `02_senaryo/` | Her sahne bir değer değiştiriyor |
| 4 | Previz | storyboard tahtası, `shotlist.json`, keyframe (Blender plan sahnesinden `blender kareler` dahil), animatic | **Storyboard tahtası** (`storyboard tahta`) onaylanmadan çekim yok |
| 5 | Çekim | `04_cekim/` take'ler, paftalar, `take-log.csv` | Kullanıcı her plan için `SECILDI` take belirler |
| 6 | Kurgu | `05_kurgu/edit.json`, rough MP4, FCPXML/EDL | Picture lock |
| 7 | Müzik | `06_ses/cue_sheet.json`, tema, cue adayları, `MX_tam.wav` | **Tema onayı**, sonra her cue için `sec` |
| 8 | Kilit + 4K | `08_teslim/4k/` nötr 10-bit | Conform doğrulandı |
| 9 | Ses, renk, teslim | VO, miks, stem, LUT, jenerik, AI etiketi, `LICENSE_REPORT.md` | Teslim ve haklar listesi tamam |
| 10 | Dağıtım ve arşiv | dil sürümleri + SRT, sosyal kesimler, afiş, basın kiti, `09_arsiv/` | Her sürüm için `lisans`; arşiv `dogrula` temiz |

**Kapılar kodla uygulanır (2.4.0, `scripts/_kapi.py`, kademe tablosu `scripts/_kapi_kademe.py`):** İki kademe vardır.
**Sert** kapılar (`BELLEK`, `BOLGE`, `KEYFRAME KONTROL`, `KILIT KEYFRAME`, `TESLIM`) 2.4.0 ile `baslat` edilen filmde kapalıyken
çıkış 3 ile durur. Diğer tüm kapılar **uyarıdır**: komut `(uyari: engel degil; yonetmen isterse sonra onaylar)` yazar ve
devam eder; yönetmen kararını sonucu görüp sonra verir. Daha eski filmlerde `uygula` üzerinden giden sert kapılar da yalnız uyarır;
**istisna:** kilit keyframe çözünürlük kapısı `uygula`ya girmez ve her yaştaki filmde durdurur.

| Kapı | Kademe | Etkilediği komut | Nasıl açılır |
|---|---|---|---|
| Brief zorunlu alanları | uyarı | `cekim`, `motor` | brief.md alanlarını doldur |
| Bölge/lisans (H3) | sert (ayrı durdurma) | `cekim`, `motor` | `shotlist.json → territory`; atlanamaz |
| Keyframe kontrol (otomatik denetim "kontrol gerekli" dediği kareler) | sert | `cekim` (her kip) | kareyi (yeniden) seç: Karar Odası keyframe kararı ya da düzeltip seç; işaret kare seçilince kalkar (göz denetimi kaydı ve `gorsel duzelt` bu işareti kaldırmaz) |
| Keyframe göz denetimi kaydı (eksik ya da bayat) | uyarı | `cekim`; `onay ver --kapi storyboard` | her kare için `onay ver --kapi keyframe --shot <id> --bakis ok --anatomi ok --fizik ok` |
| Storyboard onayı | uyarı | `cekim`, `motor` | `storyboard tahta`, sonra `onay ver --kapi storyboard --not "<söz>"`; tahta değişirse onay bayatlar |
| Niyet onayı | uyarı | `cekim`, `motor`, `onay ver --kapi storyboard` | her plan için `niyet yaz`, sonra `onay ver --kapi niyet --shot <id> --not "<söz>"`; kart değişirse onay bayatlar (2.6 filmleri) |
| Bitiş karesi | uyarı | `cekim`, `motor` | iki kareli plan türünde (`acilis`, `darbe`, `zirve`) `gorsel kare --hangi bitis` ile `end_keyframe` üret (2.6 filmleri) |
| Kesilemez an | uyarı | `kurgu` | işaretli an klibin içinde kalmalı: `niyet an <film> <id> --take <take> --kare N`, kurgu aralığını genişlet (2.6 filmleri) |
| `RED` take seçimi | uyarı | `cekim --katman kilit`, `kurgu` | paftaya bak; kabul gerekçesini `take-log.csv → not` sütununa yaz veya yeniden çek |
| MLX-Serve belleği | sert (`--kapi-atla` ile geçilemez) | `cekim` (gerçek çekim) | büyük modelleri boşalt (`config.h3_mlx_rss_gb_max`, 4 GB) |
| Kilit keyframe çözünürlüğü (1000 px altı) | sert (her film yaşında) | kilit katmanı çekimi | daha yüksek çözünürlüklü keyframe kullan; `--zorla` geçer, ama bu yönetmen kararıdır, ajan kendiliğinden kullanmaz |
| Tema onayı | uyarı | `besteci uret` | `onay ver --kapi tema --tema A --not "<söz>"`; motif/akor değişirse bayatlar |
| Rec.709 (master'da 10-bit) | kalite kontrolü | `bitir qc [--master]` → `FAIL`, çıkış 2 | `bitir upscale` veya `kurgu --surum master` ile yeniden yaz |
| Teslim | sert | `arsiv paketle` | güncel `lisans`, kapalı inceleme notları, Rec.709 etiketli teslim dosyaları |

**Göz karar kartı (pilot):** Otomatik denetim bir kareye "kontrol gerekli" derse pilot hata yazmaz, `keyframes` kararında bekler. Kart plan başına nedenleri gösterir (`karar_verisi.planlar[].nedenler`: kişi, belirsiz, görü modeli yanıtsız, nesne) ve üç yol sunar: Storyboard'da yeniden üret, bölgesel düzelt ya da yönetmen olarak kabul et (`karar_ver` `kabul: true`, yalnız seçili kare). Başka aday seçmek de işareti kaldırır. Pilot kareyi kendisi kabul etmez; kişi sayımı belirsizse (`keyframe_kisi.durum = belirsiz`) ek seed denenmez, kapı yine durdurur.

`--dry-run` hiçbir kapıda durmaz, yalnız sorunu gösterir. `onay liste <film>` tüm kapıların durumunu verir.

**Yaratıcı gramer uyarıları (2.5.0, `scripts/_gramer.py`):** komut durdurmaz; `storyboard tahta`, `onay liste` ve
`durum` gösterir. Uyarıyı yönetmene söyle; düzelt ya da onun gerekçesini ilgili alana yaz, kendin susturma.

| Uyarı | Kural | Susturma |
|---|---|---|
| Ölçek merdiveni | aynı sahnede ardışık planlar en az 2 kademe farklı (ECU, CU, MCU, MS, MLS, FS, WS, EWS) | plan `olcek_kabul` |
| Coverage | çok karakterli sahnede tepki/yakın plan; her planda `beat` dolu | plan `coverage_kabul` |
| İzlenmemiş seçim | take oynatılıp izlenmeden `SECILDI` yapılmaz; pafta kareleri hareket kabulü değildir | `take-log.csv → izlendi` |
| Stres testi | referans kilitlenmeden önce en az 2 farklı poz/ışık karesi | `gorsel onayla --stres <kare> <kare>` |
| Değer değişimi | sahne dökümünde giriş ve çıkış değeri dolu ve farklı | `07-scene-breakdown.md` |
| Ses olayı zamanı | kartta `ses_olayi` olan planın `mix.json` katmanı (`olay: asil_an`) asıl andan en fazla 2 kare sapar | karta `ses_kaynagi: klip` |
| Tek kamera hareketi | tek planda birden fazla kamera hareketi (pan, dolly, orbit ...) olmaz | plan `karmasiklik_kabul` |

Reddedilen take'in nedeni `take-log.csv → hata_sinifi` sütununa yazılır (`limb-deformation`, `object-integrity`,
`identity-drift`, `eyeline`, `anatomy`, `prop-physics`, `unwanted-camera`, `quality-gate-red` ...).

**İnceleme döngüsü:** 5-9. aşamalarda yönetmen notu zaman koduyla gelir (`inceleme not` veya Resolve
marker EDL'i). `inceleme liste` notları plan ve cue'ya bağlayıp departman iş listesine çevirir; düzeltme
yapılınca `inceleme kapat`. Açık not varken aşama kapısı geçilmez.

**Uzun GPU işleri:** Onaylanan çekim, 4K, müzik ve TTS işleri `kuyruk ekle` ile sıraya konur, `kuyruk calistir
--bitis 08:00` gece çalışır. Sabah ilk iş `kuyruk rapor`: hataları, paftaları ve `qc.md`'leri yönetmene göster.

Music-First işlerde (müzik klibi, fragman, montaj reklamı) 7. aşama 4'ten önce gelir: önce parça
seçilir veya bestelenir, kurgu ızgarası müziğe göre kurulur (`references/formats.md` §3, `film-muzigi.md` §1).

## Hikâye hattı kuralları
- Zincir: **anlatım** (`00_brief/anlatim.md`) → **sinopsis** → **senaryo sahneleri** → **bağlantı denetimi** → plan ve ses taslağı. Ayrıntı: `references/hikaye-akisi.md`.
- Her halka bir öncekine bağlıdır ve **yönetmenin notlu onayıyla** ilerler (`hikaye onayla sinopsis|senaryo --not "..."`). Ajan onay veremez, notu uydurmaz.
- Üst halka değişirse alttaki **bayat** olur ve uzerine yazilmaz (`--yeniden` ve .bak yedeği gerekir).
- Senaryo sahnesinin mekân, saat, karakter ve nesnesi yalnız `continuity.json` kimlikleridir; kayıtta olmayan öğe `yeni_oneriler`e gider (ör. ikinci bir gemi ayrı nesne kaydıdır). `hikaye baglanti` bunu kuralla denetler.
- `durum` Senaryo aşamasını onaylı senaryodan okur; zincir atlanırsa **uyarır, engellemez**.
- Mevcut filmde (planlar var) sıfırdan yazma: `hikaye ice-aktar` planlardan ve anlatımdaki pik satırlarından sahne kurar.

## Görsel masası kuralları (süreklilik ve anatomi)

1. **Önce referans, sonra kare.** Her karakter için `gorsel karakter` (kart), her mekân için `gorsel mekan` (insansız plaka);
   yönetmen onaylar (`gorsel onayla`). Keyframe'ler metinden değil, bu referanslardan **düzenleme** ile üretilir
   (`gorsel kare`, Qwen-Image-Edit). Referanssız sıfırdan üretim yalnız ilk keşif içindir.
2. **Storyboard eskizdir:** onay tahtası için `gorsel kare --mod eskiz`; foto-gerçekçi kare yalnız çekime girecek planlar için.
3. **Küçük değişiklik = küçük işlem:** bir ekran, bir nesne, bir el için sahneyi yeniden üretme. Ekranlar `gorsel ekran`
   katmanıdır (plaka + içerik, GPU'suz yeniden bindirme). Diğer her şey `gorsel duzelt --bolge` (bölge dışı piksel-piksel korunur).
   Kaba/ayrıntısız bölge `gorsel detay --bolge` (kırp, 1536 px'te yeniden işle, yerine oturt).
4. **Gözle denetim zorunlu:** ajan her keyframe adayını Read ile açar; eller/parmak sayısı, eklemler, yüz, referansa
   benzerlik, ekran ve yazılar kontrol edilir. Kusur varsa bölgesel düzeltilir, kusurlu kare yönetmene "bitti" diye sunulmaz.
5. **Anatomi riskini kadrajla azalt:** el ön planda yakın çekim, çok kişili karmaşık temas, hızlı uzuv hareketi en riskli
   planlardır; mümkünse orta plan, siluet, arkadan, ellerin kadraj dışında olduğu kompozisyon seç.

## Kurgucu kuralları (dinamik kurgu)

Bir sekans tek parça değil, bir **an havuzudur**. Gerçek kurgucu gibi: `dinamik anlar` ile her sekanstan çakışmayan
anları çıkar, paftayı Read ile aç, her anı duygusuna göre etiketle (`anlar.json → duygu`), bozuk anı `yasak`, güçlü anı
`favori` yap, yönetmene onaylat. `dinamik fragman` kesmeleri müziğin vuruşuna oturtur, her bölüme duygusu uyan anları
hikâyedeki konumuna yakın sahnelerden seçer ve bölüm içinde hikâye sırasını korur. Kurgucu stili (`--stil`) türe göre
seçilir (`references/kurgucu-stilleri.md`); 2-3 stil/seed sürümü üretip yönetmenle karşılaştır. Aynı sekanstan farklı anlar farklı
yerlerde kullanılabilir; kullanılan an tekrar seçilmez. Hikâye kurgusunda `dinamik ritim` sırayı koruyup her planı en canlı
anından alır.

## Besteci kısa yol (ayrıntı `references/film-muzigi.md`)

Notaları sen yazarsın, sesi ACE-Step giydirir. Tek parça promptla film müziği yapılmaz.

1. `besteci spot <film>`: edit.json kesmelerinden cue iskeleti. Yönetmenle görev, dinamik eğri ve hit point'leri doldur.
2. `besteci tempo <film>`: hit point'leri ölçü başına oturtan BPM ve ölçü birimi; tutmayan hit raporlanır.
3. `score_plan.json`: tema (motif + akorlar), palet, yasaklar, dönüşümler. **Tema yönetmene onaylatılır.**
4. `besteci maket <film> --cue 1M1`: kesin zamanlı maket WAV + MIDI.
5. `besteci uret <film> --cue 1M1 --dry-run`, onaydan sonra `--dry-run` olmadan: ACE-Step `cover` (maket kaynaklı), ton/tempo kilitli, 3 aday.
6. `besteci qc`, dinleme, gerekirse `besteci duzelt` (repaint), `besteci sec`.
7. `besteci birlestir <film>`: `MX_tam.wav`, edit.json müzik şeridi, rights.json kaydı.

## Motor seçimi ve lisans kapıları

| Çekim tipi | Motor | Not |
|---|---|---|
| Fiziksel gerçekçi B-roll, mekân, atmosfer, yavaş kamera | `h3` (yerel MiniMax H3) | Ücretsiz, sesli. **Bölge kapısı zorunlu** |
| Hızlı önizleme, hacim planları | `ltx-mlx` (`motor.py`) | Profil doğrulanmadı; lisans gelir eşiğine bağlı |
| Wan / Hunyuan vb. | `comfyui` (`motor.py`) | Modelin lisansına bak |
| Tipografi, veri, UI, logo, ürün ekranı | `kod` (ana motor cinecode; seçmeli `--motor hyperframes` ya da `remotion`; ayrıca `bitir card`) | Piksel kontrolü, deterministik. Remotion yalnız baslik/jenerik ve yönetmenin `remotion_lisans_kabul` onayıyla |
| Durağan an, arşiv, harita | `still` (FLUX keyframe + kodla kamera) | Hızlı, tutarlı |
| Kamera yolu ve mekân geometrisi kritik (uzun yay, vinç, tutarlı set) | Blender plan sahnesi → `blender kareler` (FLUX boyama) → `h3` FLF2V (`--init-img` + `--end-img`) | Standart yol (`blender-sahne.md` §5). Blockout'u H3 `--ref-video`'ya verme |
| Blokaj/animatic önizleme, bilinçli stilize 3B plan | `blender cekim` (EEVEE; Cycles gerekçeyle) | `--onay` olmadan yalnız süre tahmini |
| Konuşan yüz | VO + arkadan/siluet/tepki planı; gerekirse `ses dudak` (MuseTalk, yerel) | Bulut yalnız açık istekle |

**Sert kurallar:**
- **MiniMax H3 (Community License V.4):** Model ve çıktıları AB, Birleşik Krallık, Güney Kore ve ABD'de kullanılamaz,
  dağıtılamaz, gösterilemez. Bölge bunlardan birini içeriyorsa veya belirsizse `h3` **kullanılmaz** (kullanıcı
  "yine de" dese bile). Yıllık >\$20M gelirde yazılı izin gerekir; kamuya açık paylaşımda **AI etiketi** zorunlu.
  Lisansı kullanıcı kabul eder (`h3_lisans_kabul: true`); sen onun adına kabul etmezsin.
- **Müzik:** Yalnız ACE-Step (MIT). MusicGen (CC-BY-NC) ticari filmde kullanılmaz. H3 promptlarında daima `no music`.
- **Ses klonlama:** Gerçek bir kişinin sesi yalnız yazılı izinle; izin `rights.json → people` içinde `consent` alanına işlenir.
- **Kişi ve marka:** Gerçek kişi benzerliği (yaşayan veya vefat etmiş) yasak. Gerçek logo yalnız izinle, kodla bindirilir.

## Ölçülmüş GPU bütçesi (Apple M5 Max 40 GPU, 48 GB) [ölçüldü, 24.11.2026]

| İş | Süre |
|---|---|
| H3 taslak `640×384`, 56 kare (2,3 sn) | ~1 dk 10 sn (i2v / zincir: ~1 dk 40 sn) |
| H3 taslak `640×384`, 209 kare (8,7 sn) | ~7 dk 10 sn |
| H3 kilit `1344×768`, 56 kare | ~9 dk 20 sn |
| Real-ESRGAN 4K, 56 kare (`640×384` → 4K) | ~1 dk |
| Real-ESRGAN 4K, 56 kare (`1344×768` → 4K) | ~3 dk 40 sn |
| Chatterbox TTS (Türkçe, 1-2 cümle) | ilk çağrı ~6 dk (model indirme), sonra ~3 sn [ölçüldü, 25.11.2026] |
| mlx-whisper large-v3-turbo, 4 sn ses | ~4 sn [ölçüldü, 25.11.2026] |
| ACE-Step 1.5 XL Turbo, 30 sn müzik adayı | ilk çağrı ~4,5 sn (model yükleme dahil), sonra ~2 sn [ölçüldü, 27.11.2026] |
| Stable Audio 3 Small SFX, 3 sn efekt / 10 sn ortam | ilk çağrı ~0,8 sn, sonra ~0,2 sn [ölçüldü, 27.11.2026] |
| Pilot Durak 2 ses efekti adımı (8-9 efekt, `hikaye sfx-oner` + `medya toplu`) | ~10 sn toplam [ölçüldü, 27.11.2026] |
| Blender EEVEE blockout, 640×384, 56 kare | ~5 sn [ölçüldü, 30.11.2026] |
| Blender Cycles, 2 kare, 32 örnek, 320×180 (Metal) | ~165 sn [ölçüldü, 29.11.2026] |
| Blender blockout → FLUX ilk/son kare → H3 FLF2V, 640×384, 56 kare | ~2 dk 8 sn toplam [ölçüldü, 30.11.2026] |
| Hunyuan3D-2.1-mlx 3B prop, `256` (2B edit kaynak + `bria-rmbg` + GLB + 3 açı önizleme) | ~64 sn toplam [ölçüldü, 02.12.2026] |
| Hunyuan3D-2.1-mlx 3B prop, `384` (varsayılan; 2B edit kaynak + `bria-rmbg` + GLB + 3 açı önizleme) | ~65 sn toplam [ölçüldü, 02.12.2026] |
| Hunyuan3D-2.1-mlx 3B prop, `512` (2B edit kaynak + `bria-rmbg` + GLB + 3 açı önizleme) | ~73 sn toplam [ölçüldü, 02.12.2026] |
| FLUX, MuseTalk | [denenmedi]: ilk çağrıda ölç, STATE.md'ye yaz |

Müzik ve efekt süreleri `medya muzik` / `medya efekt` doğrudan çağrısıyla ölçüldü; `besteci uret` zincirinin
(maket, qc, sec) toplamı bunun biraz üstündedir. MLX-Serve aynı anda tek model tutar, geçişte yükleme süresi eklenir.

**Chatterbox Türkçe notu [ölçüldü]:** test cümlesinin ilkini whisper kısmen yanlış çözdü (hızlı/bulanık
okuma). VO'yu yönetmen dinlemeden onaylama; gerekirse cümleyi kısalt, noktalama ekle veya `--ref` ile ses örneği ver.

## Kırmızı çizgiler

- Storyboard tahtası onaylanmadan video çekimine başlama (kullanıcı açıkça "atla" demedikçe).
- `continuity.json` kilidi olmadan çok planlı üretim; skor felsefesi ve ton kilidi olmadan cue üretimi.
- Taslakta onaylanmamış çekimi kilit/4K'ya gönderme; onaylanmamış temadan cue üretme.
- Grain veya stil grade'i kaynağa ya da temiz master'a gömme (`LOOK=0`). Renk yalnız `07_renk/grade.json` katmanında durur; iç renkli master ayrı dosyadır (`_RENK`), temiz master (`_LOOK0`) her zaman korunur.
- Bölge kapısını atlama; lisans kabulünü veya ses klonlama iznini kullanıcı adına verme.
- Take ve cue adaylarının üstüne yazma; kalite kapısı `RED` veren klibi paftaya bakmadan kabul/red etme.
- `lisans` çalıştırmadan filmi "teslime hazır" sayma; dil sürümü ve sosyal kesim de ayrı birer teslimdir.
- Kullanıcının onaylamadığı işi gece kuyruğuna ekleme.
- Bir ayrıntı için tüm sahneyi yeniden üretme; referanssız keyframe'i "süreklilikli" diye sunma.
- Sekansı baştan sona tek parça kullanma zorunluluğu yok: kurgu anlardan kurulur.
- Dublajda orijinal seslendirenin sesini, izni `rights.json → people`'da yoksa klonlama.
- Onaylı Blender Master Set'i yönetmene sormadan ve yedeklemeden `blender set-kur` ile yeniden kurma; plan `.blend`'ini
  `--uzerine-yaz` ile ezme (el düzeltmeleri gider). Blender blockout'unu H3 `--ref-video`'ya verme; Blender render'ını
  yönetmen seçmedikçe final take sayma.

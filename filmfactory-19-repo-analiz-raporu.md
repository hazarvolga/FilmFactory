# FilmFactory — 19 GitHub Deposu Kapsamlı Mimari & Entegrasyon Analiz Raporu

> [!NOTE]
> **Salt Okunur Denetim Onayı:** Bu analiz tamamen **salt okunur (read-only)** olarak yürütülmüştür. `<depo-koku>` içinde hiçbir kod, yapılandırma, `package.json`, `gui/` veya `skills/` dosyası değiştirilmemiştir. Tüm 19 depo canlı GitHub API, README, lisans dosyaları ve FilmFactory'nin yerel ortamı (Apple M5 Max 48 GB, Homebrew FFmpeg 9.0.2, `vendor/videoturko/.venv`, `package.json`, `gui/frontend/`) üzerinden doğrulanmıştır.

---

## 1. Yönetici Özeti ve FilmFactory Mevcut Durumu

FilmFactory iki tamamlayıcı sütun üzerinde çalışır:
1. **AI Sinema Stüdyosu (`skills/sinema-studyo`, v2.3.0):** Tüm 11 aşamalı (Brief → Bible → Senaryo → Previz/Storyboard → Çekim → Kurgu → Beste → 4K Master → Ses/Renk/Final → Dağıtım/Arşiv) üretimi tek zorunlu CLI (`skills/sinema-studyo/scripts/sinema.py`, 24 alt komut) üzerinden yürüten, `LOOK=0` temiz 10-bit HEVC 4K master ve `-14 LUFS` yayın standardına sahip yerel stüdyo.
2. **Programatik Motion Graphics (`filmfactory-pipeline`) & Studio GUI (`gui/`):** Kök `package.json` içinde halihazırda `hyperframes ^0.9.85`, `gsap ^3.15.1`, `three ^0.187.0`, `hydra-synth ^1.4.0` ve `p5 ^2.4.0` kurulu; ayrıca `gui/frontend/` tarafında sıfır üçüncü parti UI/animasyon kütüphanesiyle yazılmış React 19 + TypeScript 5.7 + Vite 6 arayüzü bulunuyor.

### Kritik Mevcut Darboğazlar (19 Deponun Değerlendirildiği Zemin)
- **Metin & Motion Graphics (`_metin.py`, `finish.py`, `afis.py`):** Homebrew FFmpeg 9.0.2 slim derlemesinde `drawtext` ve `libass` yok. Bu yüzden her başlık ve altyazı satırı için sıfırdan Headless Chrome PNG ekran görüntüsü alınıyor; kinetik tipografi, animasyonlu alt bantlar (lower-thirds) ve `sinema-studyo ↔ HyperFrames/GSAP/Three.js` köprüsü eksik.
- **Vuruş, Ses ve Dublaj Senkronu (`beats.py`, `besteci.py`, `dublaj.py`, `mix.py`):** `librosa 1.0.1` zaten `.venv` içinde kurulu ama yalnızca temel `beat_track` için kullanılıyor. `dublaj.py` yalnızca `mlx-whisper` segment zaman damgalarına sahip (kelime düzeyinde forced alignment yok) ve süre uydurma için ses transiyentlerini bozan `atempo` filtresini kullanıyor.
- **3B / VFX / Parçacık Katmanı (`dinamik.py`, `gorsel.py`, `kurgu_cikar.py`):** `three.js` kurulu olduğu halde `sinema.py` içine bağlı değil; tüm kamera/VFX efektleri 2B FFmpeg crop/zoom/jitter ile sınırlı.
- **Stok Medya & Lisans Otomasyonu (`lisans_raporu.py`):** `rights.json` elle dolduruluyor; ticari-güvenli CC0/CC-BY SFX/ambiyans/referans çekip `rights.json` içine otomatik işleyen bir kaynak hattı yok.
- **GUI & Yönetmen Parametre Kontrolü (`gui/frontend/`):** React 19 arayüzünde canlı sahne/VFX parametre ayarı (inspector HUD) veya akıcı kart/timeline geçişleri yok.

### Öncelik Dağılımı Özeti (19 Depo)

| Öncelik | Adet | Depolar |
| :--- | :---: | :--- |
| **P0 — Hemen / Çekirdek** | **4** | `FFmpeg/FFmpeg` (`ffmpeg-full`), `librosa/librosa` *(kurulu)*, `greensock/GSAP` *(kurulu)*, `mrdoob/three.js` *(kurulu)* |
| **P1 — Yüksek Kaldıraç** | **6** | `Alchemist0823/three.quarks`, `cocopon/tweakpane`, `WordPress/openverse` *(yalnızca API)*, `m-bain/whisperX` *(yalnızca alignment hibriti)*, `lottiefiles/motion-design-skill`, `motiondivision/motion` *(yalnızca GUI)* |
| **P2 — Koşullu / Niş** | **7** | `ManimCommunity/manim` *(belgesel/diyagram için P1, saf sinema için P2)*, `remotion-dev/remotion`, `remotion-dev/skills`, `pmndrs/react-three-rapier`, `pmndrs/react-postprocessing`, `wheresryan22/anatomy`, `annnguyentt/anatomy-reveal-skill` |
| **Skip — Kullanma** | **2** | `airbnb/lottie-web` *(bakımsız, dotLottie'ye geçildi)*, `lucasmarkes/hairline` *(5:4 interaktif web SVG widget'ı)* |

---

## 2. Önerilen Hibrit Mimari Akışı

```mermaid
flowchart LR
    subgraph Input["1. Hazırlık & Varlık"]
        OV["Openverse REST API\n(CC0/PDM/CC-BY)\n-> rights.json"]
        MDS["motion-design-skill\n(Ajan Yönetmenlik Kuralları)"]
    end

    subgraph Sinema["2. Zorunlu Tek Hat: sinema.py"]
        direction TB
        LIB["librosa 1.0.1 (P0)\nhpss + plp + onset + segment\n(beats.py / besteci.py QC)"]
        WX["mlx-whisper + wav2vec2 Align (P1)\nKelime Düzeyi SRT/ASS & Lip-Sync\n(dublaj.py)"]
        KOD["engine: kod / motor\nHyperFrames + GSAP 3.15 (P0)\nThree.js 0.187 (P0) + three.quarks (P1)\n[Opsiyonel: Manim / Anatomy-Reveal]"]
    end

    subgraph Master["3. Final & Mastering (LOOK=0 / -14 LUFS)"]
        FF["ffmpeg-full (P0)\nlibass + drawtext + librubberband\n+ libsoxr + zscale/libplacebo"]
        OUT["Temiz 4K 10-bit HEVC Master\n(DaVinci Resolve Hazır)"]
    end

    subgraph StudioGUI["4. Studio GUI (gui/frontend)"]
        MOT["motion (MIT) — React 19 UI Geçişleri"]
        TP["tweakpane (MIT) — Canlı 3B/VFX Parametre HUD\n-> JSON Preset -> sinema.py"]
    end

    OV --> Sinema
    MDS --> KOD
    MDS --> MOT
    LIB --> FF
    WX --> FF
    KOD --> FF
    TP --> KOD
    FF --> OUT
```

---

## 3. 19 Deponun Master Karşılaştırma Tablosu

| # | Depo | Gerçek Niteliği | Lisans (Ticari Risk) | Mevcut Durum | Öncelik | FilmFactory Hedef Modülü |
| :-: | :--- | :--- | :--- | :--- | :-: | :--- |
| 1 | [FFmpeg/FFmpeg](https://github.com/FFmpeg/FFmpeg) | C multimedya çatısı (yerelde slim 9.0.2 var) | LGPLv2.1+ / GPLv2-v3 (**Çıktı filmde sıfır kısıt**) | Slim kurulu | **P0** | `doctor.py`, `finish.py`, `dublaj.py`, `mix.py`, `color.py` |
| 2 | [librosa/librosa](https://github.com/librosa/librosa) | Python ses/müzik analizi (MIR) | **ISC** (Tam serbest) | **`.venv`'de 1.0.1 kurulu** | **P0** | `beats.py`, `besteci.py`, `ses.py`, `dinamik.py` |
| 3 | [greensock/GSAP](https://github.com/greensock/GSAP) | Deterministik JS zaman çizelgesi + tüm bonus eklentiler | **Standard "No Charge"** (Nis 2025+: ticari ücretsiz; Webflow rakibi no-code yasak) | **`package.json` 3.15.1 kurulu** | **P0** | `_metin.py`, `finish.py`, `afis.py`, HyperFrames köprüsü |
| 4 | [mrdoob/three.js](https://github.com/mrdoob/three.js) | WebGL2 / WebGPU 3B motoru | **MIT** (Tam serbest) | **`package.json` 0.187.0 kurulu** | **P0** | `motor.py` (`engine: "kod"`), 3B jenerik/parallax plakalar |
| 5 | [Alchemist0823/three.quarks](https://github.com/Alchemist0823/three.quarks) | Three.js için GPU parçacık/VFX motoru | **MIT** (Tam serbest) | Kurulu değil (`three>=0.182` uyumlu) | **P1** | Alfa kanallı kıvılcım/duman/kar/toz VFX plakaları (`kurgu`) |
| 6 | [cocopon/tweakpane](https://github.com/cocopon/tweakpane) | Sıfır bağımlılıklı parametre ayar & monitör HUD | **MIT** (Tam serbest) | Kurulu değil | **P1** | `gui/frontend` canlı VFX/kamera/LUT ayar -> JSON preset |
| 7 | [WordPress/openverse](https://github.com/WordPress/openverse) | Açık lisanslı ses & görsel arama motoru (REST API) | Kod: **MIT**; İçerik: **CC** (yalnızca `cc0,pdm,by` filtrele!) | Kurulu değil | **P1** | `ses.py`/`gorsel.py` + `08_teslim/rights.json` otomatik kayıt |
| 8 | [m-bain/whisperX](https://github.com/m-bain/whisperX) | VAD + `wav2vec2` kelime hizalama + diarizasyon | Kod: **BSD-2-Clause** (`pyannote` ağırlıkları gated) | Kurulu değil (`mlx-whisper` var) | **P1** | `dublaj.py` (yalnızca `wav2vec2` alignment; ASR `mlx-whisper` kalır) |
| 9 | [lottiefiles/motion-design-skill](https://github.com/lottiefiles/motion-design-skill) | Uygulama-bağımsız AI Ajan hareket tasarım rehberi (MD) | **MIT** (Tam serbest; bulut `creator-mcp` atlanmalı) | Kurulu değil | **P1** | `skills/` + `scripts/skills-sync.sh` |
| 10 | [motiondivision/motion](https://github.com/motiondivision/motion) | React/JS/Vue 120fps yay/geçiş animasyon kütüphanesi | **MIT** (Çekirdek serbest; Motion+ ayrı) | Kurulu değil | **P1** | **Yalnızca** `gui/frontend` (React 19); video render'da kullanılmaz |
| 11 | [ManimCommunity/manim](https://github.com/ManimCommunity/manim) | Python matematik/diyagram/vektör animasyon çatısı | **MIT** (Tam serbest) | Kurulu değil (izole venv gerekir) | **P1/P2** | Belgesel/diyagram için P1; saf sinema için P2 (`--transparent`) |
| 12 | [remotion-dev/remotion](https://github.com/remotion-dev/remotion) | React + Chromium + FFmpeg programatik video çatısı | **Özel İkili Lisans** (≤3 kişi ücretsiz; 4+ kişi ücretli!) | Kurulu değil (HyperFrames var) | **P2** | Yalnızca `.otio` Resolve aktarımı şart olursa (solo koşuluyla) |
| 13 | [remotion-dev/skills](https://github.com/remotion-dev/skills) | Resmi Remotion AI ajan skill paketi | **LICENSE dosyası yok** (Remotion lisansına bağlı) | Kurulu değil | **P2** | Yalnızca Remotion benimsenirse |
| 14 | [pmndrs/react-three-rapier](https://github.com/pmndrs/react-three-rapier) | R3F v9 için Rust/WASM Rapier3D fizik sarmalayıcısı | **MIT** (Rapier: Apache-2.0) | Kurulu değil (R3F yok) | **P2** | R3F yoksa doğrudan `@dimforge/rapier3d-compat` tercih et |
| 15 | [pmndrs/react-postprocessing](https://github.com/pmndrs/react-postprocessing) | R3F v9 için tek geçişli post-processing sarmalayıcısı | **MIT** (Tam serbest) | Kurulu değil (R3F yok) | **P2** | Vanilla `postprocessing` tercih et; **`LOOK=0` için grain/LUT yasak** |
| 16 | [wheresryan22/anatomy](https://github.com/wheresryan22/anatomy) | **İnsan anatomisi DEĞİL:** İzometrik teknik makine SVG/WebGL skill'i | **MIT** (Tam serbest) | Kurulu değil | **P2** | Belgesel/teknik cutaway veya prop şeması (daha çok *Ledger Files*) |
| 17 | [annnguyentt/anatomy-reveal-skill](https://github.com/annnguyentt/anatomy-reveal-skill) | Fiziksel nesne patlatılmış görünüm (exploded-view) 30fps MP4 skill'i | **MIT** (ImageMagick 7 + Chrome + Node 20+ gerekir) | Kurulu değil | **P2** | Ticari ürün/hero-prop tanıtımları & `sosyal.py` (24fps conform şart) |
| 18 | [airbnb/lottie-web](https://github.com/airbnb/lottie-web) | Eski After Effects Bodymovin `.json` web oynatıcısı | **MIT** | Kurulu değil (**Pasif/Bakımsız**, son push Eyl 2025) | **Skip** | Gerekirse modern `@lottiefiles/dotlottie-web` (MIT, WASM) kullan |
| 19 | [lucasmarkes/hairline](https://github.com/lucasmarkes/hairline) | **3B saç/kürk DEĞİL:** 33 adet 5:4 interaktif izometrik SVG çizgi figürü | **MIT** (Tam serbest) | Kurulu değil | **Skip** | Sabit 5:4, şeffaf değil, `seek(t)` yok; sinema hattına uymaz |

---

## 4. Kategori Bazlı Detaylı Teknik Analiz

### A. Çekirdek Medya, Ses ve Hizalama Motorları

#### 1. `FFmpeg/FFmpeg` — **P0 (Yüksek Etki, Düşük Sürtünme)**
- **Doğrulanan Mevcut Durum:** Yerel `/opt/homebrew/bin/ffmpeg` (`9.0.2_1` slim formülü) `libx264`, `libx265`, `libsvtav1`, `videotoolbox`, `audiotoolbox` destekliyor; ancak **`libass`**, **`libfreetype`/`drawtext`**, **`librubberband`**, **`libsoxr`**, **`libplacebo`/`zscale`** ve **`libvidstab`** eksik.
- **FilmFactory'ye Katkısı:** Keg-only `brew install ffmpeg-full` (`/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg`) kurulumu mevcut slim binary'yi bozmadan `doctor.py` üzerinden algılanabilir:
  - **`libass` (`subtitles`/`ass`):** Türkçe Unicode, gölge, kenar boşluğu ve kelime vurgulu (karaoke) altyazıları her satır için Chrome açmadan doğrudan yakma (`finish.py`, `dublaj.py`, `sosyal.py`).
  - **`drawtext`:** Yönetmen inceleme kopyaları (`inceleme.py`) ve animatikler için anlık timecode / shot-ID / take slate basımı (`_metin.py` karmaşık CSS başlık kartları ve afişler için kalır).
  - **`librubberband`:** `dublaj.py sigdir()` aşamasında `atempo` yerine perde koruyan stüdyo kalitesinde zaman sıkıştırma/uzatma.
  - **`libsoxr`:** `mix.py` ve `ses.py` içinde 48kHz/24-bit mastering kalitesinde örnekleme dönüşümü.
  - **`zscale` + `libplacebo`:** `LOOK=0` 4K 10-bit HEVC (`yuv420p10le`, `bt709`) master hattında 8-bit banding olmadan yüksek hassasiyetli renk uzayı dönüşümü.
  - **`libvidstab`:** MiniMax H3 çekimlerindeki mikro kamera titremelerini gidermek için opsiyonel 2 geçişli stabilizasyon.
- **Lisans:** Yerel CLI render aracı olarak GPL FFmpeg kullanmak, üretilen ticari film ve ses dosyaları üzerinde **hiçbir kısıtlama doğurmaz**.

#### 2. `librosa/librosa` — **P0 (Sıfır Kurulum — `.venv`'de v1.0.1 Kurulu)**
- **Doğrulanan Mevcut Durum:** `vendor/videoturko/.venv` içinde `librosa 1.0.1`, `scipy 1.18.1`, `numba 0.68.1`, `soundfile 0.14.0` halihazırda arm64 yerel CPU hızıyla çalışıyor; `beats.py` şu an sadece temel `beat_track` çağırıyor.
- **FilmFactory'ye Katkısı:**
  - **`beats.py` & `dinamik.py`:** `effects.hpss` ile perküsif katmanı ayırıp daha temiz vuruş yakalama; `beat.plp` ile değişken tempolu sinematik skorları takip etme; `onset.onset_detect` ile darbe/riser anlarını (`impact shake`, `punch-in zoom`) milisaniye hassasiyetiyle bulma; `segment.agglomerative` ile 3 perdeli müzik bölüm sınırlarını (intro/build/climax) otomatik çıkarma.
  - **`besteci.py qc`:** `chroma_cqt` ile ton/anahtar kontrolü, `rms` + `spectral_flatness` ile sessizlik, kırpma (clipping) ve erken sönümlenme denetimi.
  - **`ses.py` & `dublaj.py`:** `effects.trim` ile TTS (Chatterbox/Kokoro) baş/son boşluklarını otomatik temizleme.

#### 3. `m-bain/whisperX` — **P1 (Yalnızca Forced Alignment Hibriti)**
- **Apple Silicon (M5 Max) Kritik Uyarısı:** Stok `whisperX`, `faster-whisper` → **CTranslate2** kullanır ve CTranslate2'nin **Metal/MPS desteği yoktur** (CPU'ya düşer). FilmFactory'de zaten Apple Silicon GPU hızlandırmalı **`mlx-whisper 0.4.3`** kurulu.
- **Doğru Kullanım Deseni:** ASR transkripsiyonunu `mlx-whisper` ile yapmaya devam et; yalnızca `whisperx.align()` (veya `.venv`'de zaten kurulu olan `torch 2.15.0` + `wav2vec2` CTC forced aligner) katmanını ekleyerek **<100ms kelime düzeyi zaman damgası** üret.
- **FilmFactory'ye Katkısı:** `dublaj.py` için 42 karakter / 2 satır kelime-senkronlu SRT/ASS altyazılar, MuseTalk 1.5 (`dublaj.py dudak`) için hassas dudak senkronu pencereleri ve `mix.py` için kelime hassasiyetinde J/L-cut diyalog köprüleri.
- **Lisans & RAM Guardrail:** Kod BSD-2-Clause; ancak opsiyonel `pyannote-audio` diarizasyon ağırlıkları Hugging Face'te gated lisanslıdır (kullanılırsa `rights.json`'a işlenmeli). PyTorch `wav2vec2` hizalaması MiniMax H3 çekimiyle (29.3 GiB) **asla eşzamanlı çalıştırılmamalıdır**.

#### 4. `WordPress/openverse` — **P1 (Yalnızca Public REST API)**
- **Ne Değildir:** Monorepo kendi kendine barındırılmaz (self-host edilmez); Python standart kütüphanesi (`urllib`/`httpx`) ile ~100 satırlık istemci üzerinden `https://api.openverse.org/v1/audio/` ve `/v1/images/` tüketilir.
- **FilmFactory'ye Katkısı:** `mix.py` (`FX`/`FOL`/`AMB`) için Freesound/Jamendo kaynaklı SFX & ambiyans ve `gorsel.py`/FLUX için referans moodboard görselleri çekip, eser sahibi, kaynak URL ve lisans bilgisini doğrudan `08_teslim/rights.json` içine yazma.
- **Ticari Lisans Koruması (Kritik):**

> [!WARNING]
> Openverse API'de `license_type=commercial` parametresi **kullanılmamalıdır**; çünkü bu filtre **`CC-BY-SA`** (copyleft ShareAlike) ve **`CC-BY-ND`** (türev/montaj yasağı) içeren varlıkları da döndürür. FilmFactory sorguları **yalnızca `license=cc0,pdm,by`** ile kilitlenmeli; `nc`, `nd` ve `sa` otomatik reddedilmelidir.

---

### B. Motion Graphics, Kinetik Tipografi, Programatik Video ve Agent Skills

#### 5. `greensock/GSAP` — **P0 (Çekirdek — `package.json`'da v3.15.1 Kurulu)**
- **Lisans Güncellemesi:** Webflow satın alması sonrası (30 Nisan 2025, v3.13+), GSAP çekirdeği ve **tüm eski Club GSAP bonus eklentileri** (`SplitText`, `MorphSVG`, `DrawSVG`, `MotionPath`, `Flip`, `CustomEase`) ticari ve müşteri işleri için **%100 ücretsizdir** (tek yasak: Webflow rakibi no-code görsel animasyon editörü yapmak).
- **FilmFactory'ye Katkısı:** `timeline.seek(t)` ile tam deterministik kare-kare ilerleme sunar. HyperFrames (Apache-2.0) ile birleştirilerek `_metin.py`'nin statik PNG'lerinin yerine `beats.py` zaman damgalarına kilitli **kinetik başlık kartları, fragman süperleri, animasyonlu alt bantlar ve akan jenerikler** üretir (`sinema.py` alt komutu/sarmalayıcısı olarak).

#### 6. `lottiefiles/motion-design-skill` — **P1 (Ajan Yeteneği, MIT)**
- **Niteliği:** Sıfır çalışma zamanı yükü olan, yalnızca Markdown'dan oluşan uygulama-bağımsız hareket tasarımı rehberi (8 adımlı yönetmenlik kontrol listesi, Disney'in 12 ilkesi, duygu-hareket eşleştirmesi, easing/koreografi tabloları).
- **FilmFactory'ye Katkısı:** `scripts/skills-sync.sh` ile ajanlara senkronize edildiğinde, GSAP başlıkları ve `gui/frontend` geçişlerinde ucuz doğrusal solmalar (AI slop) yerine bilinçli easing ve koreografi üretilmesini sağlar. *(Not: README'deki opsiyonel bulut `creator-mcp` yerel gizlilik için atlanmalıdır.)*

#### 7. `motiondivision/motion` — **P1 (Yalnızca Studio GUI — Video Hattında Kullanılmaz)**
- **Niteliği:** Eski Framer Motion; MIT lisanslı çekirdek, React 19 ile tam uyumlu 120fps hibrit WAAPI + yay (spring) motoru.
- **FilmFactory'ye Katkısı:** `gui/frontend/` (React 19 + Vite 6) içinde storyboard kart sürükle-bırak (`Reorder`), inspector çekmece geçişleri (`AnimatePresence`), ortak eleman animasyonları (`layoutId`) ve render kuyruğu durum geçişleri için idealdir.
- **Neden Video Render'da Kullanılmaz?** Gerçek zamanlı saat (clock-driven) tabanlıdır; offline 24fps kare yakalama için deterministik `seek(t)` sunan GSAP/HyperFrames tercih edilir.

#### 8 & 9. `remotion-dev/remotion` ve `remotion-dev/skills` — **P2 (Koşullu / İkincil)**
- **Çakışma ve Lisans Riski:** FilmFactory'de halihazırda **Apache-2.0 lisanslı `hyperframes`** kurulu. Remotion ise **özel ikili lisanslıdır**: bireyler ve ≤3 kişilik şirketler için ücretsizdir (dikkat: yüklenici/freelancer ve müşteri IP sahipleri kişi sayısına dahildir); 4+ kişide ücretli *Company License* ($25/koltuk/ay veya $100/ay min.) gerekir. `remotion-dev/skills` deposunda ayrı bir `LICENSE` dosyası yoktur.
- **Ne Zaman Düşünülmeli?** Yalnızca solo (≤3 kişi) sınırında kalınıp **OpenTimelineIO (`.otio`)** ile doğrudan DaVinci Resolve zaman çizelgesi dışa aktarımı veya karmaşık React bileşenli video şablonları vazgeçilmez hale gelirse. Aksi halde HyperFrames + GSAP + Three.js hattında kalmak çok daha temiz ve sıfır lisans risklidir.

#### 10. `airbnb/lottie-web` — **Skip (Önerilmez)**
- **Neden Skip?** Son push Eylül 2025, 863 açık issue ile fiilen bakımsız; ekosistem `dotLottie` (`.lottie`) ve `@lottiefiles/dotlottie-web` (MIT, Rust/WASM) tarafına taşındı. Üstelik LLM ajanları ham Bodymovin JSON yazmakta zorlanırken GSAP + SVG üretiminde çok daha başarılıdır. Gelecekte `.lottie` oynatmak gerekirse `airbnb/lottie-web` yerine `@lottiefiles/dotlottie-web` kullanılmalıdır.

---

### C. 3B, WebGL, VFX, Fizik, Parametre Arayüzü ve Teknik Diyagramlar

#### 11. `mrdoob/three.js` — **P0 (Çekirdek — `package.json`'da v0.187.0 Kurulu, MIT)**
- **FilmFactory'ye Katkısı:** Halihazırda kurulu ancak `sinema-studyo` içine bağlı değil. `shotlist.json` içinde `engine: "kod"` olarak resmi bir `sinema.py motor` köprüsü kurulduğunda; 3B jenerik sekansları, kamera uçuşları, derinlik/parallax plakaları ve WebGPU/TSL shader katmanları 24fps deterministik + şeffaf alfa ile üretilip `kurgu` hattına beslenebilir.

#### 12. `Alchemist0823/three.quarks` — **P1 (Yüksek Kaldıraçlı VFX, MIT)**
- **Uyumluluk:** `three >= 0.182.0` peer bağımlılığı ile mevcut `three@0.187.0` kurulumuna React/R3F gerekmeden doğrudan oturur.
- **FilmFactory'ye Katkısı:** Yapay zeka videolarının en zayıf noktası olan tutarsız kıvılcım, kor, duman, kar, toz ve enerji izlerini **deterministik `dt = 1/24` alfa kanallı VFX plakaları** olarak üretip MiniMax H3 çekimlerinin üzerine bindirme (`ogrenilenler.md` #4'teki "sahte kaynak kıvılcımı" sorununa kalıcı çözüm). JSON preset yapısı `sinema.py` ile tam uyumludur.

#### 13. `cocopon/tweakpane` — **P1 (Yönetmen Görsel Parametre HUD'u, MIT)**
- **FilmFactory'ye Katkısı:** Sıfır bağımlılıklı, React `useRef` içine kolayca gömülen kontrol paneli. `gui/frontend` veya yerel Three.js/HyperFrames önizleme penceresinde kamera FOV, `three.quarks` parçacık yoğunluğu, başlık güvenli alanları veya `dinamik.py` punch-in şiddetini görsel olarak ayarlayıp `exportState()` ile doğrudan `sinema.py` JSON yapılandırmasına kaydetme. Kullanıcının GUI önceliğine birebir uyar.

#### 14 & 15. `pmndrs/react-three-rapier` ve `pmndrs/react-postprocessing` — **P2 (R3F Yükü Nedeniyle Vanilla Alternatif Tercih Edilmeli)**
- **Ortak Kısıt:** İkisi de MIT lisanslı ve aktif, ancak **`@react-three/fiber` v9** gerektiriyor. FilmFactory'nin 3B/HyperFrames sahneleri vanilla JS/TS olduğu için R3F eklemek gereksiz katman yaratır:
  - Fizik (düşen moloz, 3B logo çarpışması) gerekirse doğrudan **`@dimforge/rapier3d-compat`** (Apache-2.0) kullanılmalı.
  - CGI optik parıltı (Bloom, N8AO temas gölgesi, 3B DOF) gerekirse doğrudan vanilla **`pmndrs/postprocessing`** (MIT) kullanılmalı.
- **`LOOK=0` Kırmızı Çizgisi:** Post-processing kullanılsa bile film grain, vinyet veya renk LUT'u **asla** temiz 4K DaVinci Resolve master'ına basılmamalı; yalnızca CGI katmanının optik ışığıyla sınırlı tutulmalıdır.

#### 16. `ManimCommunity/manim` — **P1 (Belgesel/Diyagram) / P2 (Saf Sinema), MIT**
- **FilmFactory'ye Katkısı:** `ARAC-CANTASI-LISANS-ANALIZI.md` Katman 4'te zaten onaylı. Python tabanlı, `--transparent` ile doğrudan şeffaf PNG/MOV üretebilen, vektör morphing (`Transform`), harita/grafik ve teknik diyagramlarda tarayıcı gerektirmeyen güçlü motor.
- **İzolasyon Kuralı:** `cairo` ve `pango` yerel bağımlılıkları yüzünden `vendor/videoturko/.venv` içine değil, ayrı bir izole venv'e kurulup `sinema.py` alt süreci olarak çağrılmalıdır.

#### 17 & 18. `wheresryan22/anatomy` ve `annnguyentt/anatomy-reveal-skill` — **P2 (Niş Ticari / Açıklayıcı İçerik, MIT)**
- **Doğrulanan Gerçek Kimlikleri:** İkisi de insan anatomisi aracı **değildir**.
  - **`wheresryan22/anatomy` (29.3k★):** Teknik kavramları ve makineleri gölgeli izometrik SVG + opsiyonel WebGL diyagramlarına çeviren sıfır-bağımlılıklı AI Ajan Skill'i. Anlatı sinemasından çok *Ledger Files* veya teknik belgesel ara kesitleri için parlar.
  - **`annnguyentt/anatomy-reveal-skill` (132★):** `anatomy` kiti üzerine kurulu, fiziksel bir nesneyi (saat, drone, kamera, bilimkurgu cihazı) patlatılmış görünüm (exploded-view) ve adaptif motion blur ile **30fps MP4** tanıtım filmine dönüştüren skill (Node 20+, Chrome, FFmpeg, **ImageMagick 7** gerektirir). FilmFactory'de ticari ürün tanıtımları veya `sosyal.py` dikey (9:16) fragmanları için `sinema.py` alt süreci + 24fps conform ile kullanılabilir.

#### 19. `lucasmarkes/hairline` — **Skip (Sinema/VFX İçin Uygun Değil, MIT)**
- **Doğrulanan Gerçek Kimlik:** 3B saç/kürk simülasyonu **değildir**. Web siteleri ve React uygulamaları için 33 adet fare-duyarlı, sabit **5:4 oranlı**, opak arka planlı (`--hairline-plate`), `requestAnimationFrame` tabanlı izometrik SVG çizgi illüstrasyon kütüphanesidir. Deterministik `seek(t)` ve alfa şeffaflığı olmadığı için sinema render hattına uymaz.

---

## 5. `AGENTS.md` ve Donanım Güvenlik Kısıtları (Uygulama Kuralları)

İleride onayınızla entegrasyona geçilirse uyulması zorunlu 4 mimari kural:
1. **Tek Hat (`sinema.py`) Kuralı:** HyperFrames/GSAP/Three.js (`engine: "kod"`), `three.quarks`, `manim` veya `anatomy-reveal-skill` hiçbir zaman bağımsız tek seferlik script olarak çalıştırılmaz; `sinema.py` alt komutları (`motor`, `bitir`, `vurus`, `dublaj`, `ses`) üzerinden çağrılır.
2. **48 GB Unified Memory (M5 Max) Sıralılığı:** Headless Chrome/WebGL (`three.js`/`three.quarks`/HyperFrames) render'ları ve PyTorch `wav2vec2` hizalaması, 29.3 GiB bellek tüketen MiniMax H3 `cekim` işlemiyle **asla aynı anda** çalıştırılmaz.
3. **Temiz 4K Master (`LOOK=0`) & `-14 LUFS`:** `ffmpeg-full` ile gelen `zscale`/`libplacebo` 10-bit Rec.709 doğruluğunu artırır; ancak `postprocessing` veya FFmpeg üzerinden grain/LUT basımı kesinlikle kapalı kalır.
4. **Ticari Lisans Otomasyonu:** Openverse yalnızca `license=cc0,pdm,by` ile sorgulanır; `pyannote` veya Remotion gibi koşullu lisanslar kullanılırsa `lisans_raporu.py` kapılarına eklenir.

---

## 6. Önerilen Aşamalı Yol Haritası (Onayınıza Sunulmak Üzere)

| Faz | Kapsam | Tahmini Efor | Somut Kazanç |
| :--- | :--- | :---: | :--- |
| **Faz 1 — Hızlı P0 Kazanımları** | `ffmpeg-full` keg-only kurulumu + `doctor.py` algılama; `librosa 1.0.1` ileri analizlerini (`hpss`, `plp`, `onset_detect`, `agglomerative`, `trim`) `beats.py`/`besteci.py`/`ses.py`'ye ekleme | Düşük (1–2 gün) | `libass` altyazı, `librubberband` dublaj kalitesi, `libsoxr` 48kHz mastering, `zscale` 10-bit Rec.709, akıllı vuruş/darbe senkronu |
| **Faz 2 — Kod & VFX Köprüsü** | Kurulu `GSAP 3.15` + `Three.js 0.187` + `HyperFrames`'i `sinema.py` (`engine: "kod"` / kinetik başlık) içine bağlama; `three.quarks` alfa VFX plakaları ekleme; `motion-design-skill` senkronizasyonu | Orta (3–4 gün) | Statik `_metin.py` PNG'lerinden kinetik tipografiye geçiş; yapay zeka çekimlerinin üzerine gerçekçi 3B parçacık/VFX bindirme |
| **Faz 3 — Ses/Varlık & Studio GUI** | `Openverse` CC0/CC-BY REST istemcisi + `rights.json` otomatik kayıt; `mlx-whisper` + `wav2vec2` kelime hizalama (`dublaj.py`); `gui/frontend`'e `motion` (UI geçişleri) + `tweakpane` (canlı VFX/kamera HUD) | Orta (3–5 gün) | Sıfır manuel lisans girişiyle SFX/referans çekimi, kelime hassasiyetinde altyazı/lip-sync, yönetmen dostu görsel ayar paneli |
| **Faz 4 — İsteğe Bağlı Niş Modüller** | Belgesel/ürün projeleri çıkarsa izole venv'de `manim` (`--transparent`), `anatomy-reveal-skill` veya solo `.otio` ihtiyacı olursa `remotion` | İhtiyaca Bağlı | Teknik diyagram, patlatılmış ürün tanıtımı veya doğrudan `.otio` Resolve aktarımı |

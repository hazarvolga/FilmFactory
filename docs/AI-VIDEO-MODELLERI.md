# Yerel AI Video — Karar ve Gerekçe

**Sonuç (Güncelleme: 24 Kasım 2026):** Ana video üretimi hâlâ kodla (HyperFrames + GSAP + three.js) yapılır; buna ek olarak **yalnızca Türkiye kapsamlı / bölge kısıtı dışı projeler için** opsiyonel bir yerel AI B-roll katmanı (`VideoTurko` + `stable-diffusion.cpp` Metal + MiniMax H3 GGUF) kuruldu ve M5 Max üzerinde doğrulandı.

## Neden MLX-Serve değil, `stable-diffusion.cpp` Metal?

### 1. MLX-Serve'de OOM sebebi
- `ddalcu/MiniMax-H3-FL2VA-MLX-Serve-4bit` = **41.1 GB** → 48 GB RAM'de OOM verdi.
- `ddalcu/LTX-2.5-MLX-Serve-4bit` = 38.8 GB → aynı bellek riski.
- ComfyUI + WAN / LTX → çok yavaş.

### 2. VideoTurko (`sd-cli` Metal + GGUF Q4_K_M) ile doğrulanan çözüm
- **Konum:** Tek izole klasör `vendor/videoturko/` (toplam **~30 GiB**, `npm run videoturko:size` ile takip edilir, `npm run videoturko:clean` ile tek seferde silinir).
- **Motor:** `stable-diffusion.cpp` resmî macOS ARM64 Metal derlemesi (`master-1111-6874e49`, `MTL0 Apple M5 Max`, Metal 4 + tensor desteği).
- **Modeller (toplam ~29,3 GiB, SHA-256 doğrulamalı):**
  - `minimax_h3_fl2va_hyperflow_flash_14b-Q4_K_M.gguf` (8,4 GiB)
  - `qwen3vl_32b_minimax_h3-Q4_K_M.gguf` (17,0 GiB)
  - `minimax_h3_sol_vae_fp16.safetensors` (3,4 GiB)
  - `minimax_h3_audio_vae_fp32.safetensors` (593 MiB)
- **M5 Max (40-Core GPU, 48 GB) Gerçek Benchmark Ölçümleri (`TAM_METAL=1`, 24 fps, 6 adım, parçasız VAE, gömülü ses, 0 OOM):**

| Test | Çözünürlük | Kare (Süre) | `ChunkBudget` | Metin | 6 Adım Örnekleme | Video VAE | Toplam | Kalite Kapısı | Çıktı |
|---|---|---|---:|---:|---:|---:|---:|---|---|
| Referans (R0) | `640×384` | 56 (2,33 sn) | `0` | 5,93 sn | 51,25 sn | 10,25 sn | **69,03 sn** (1 dk 9 sn) | `KAPI GECTI` (`0.68`) | `out/videoturko-bench-56k.mp4` |
| Mimari B-Roll | `640×384` | 209 (8,71 sn) | `0` | 4,02 sn | 402,08 sn | 19,34 sn | **428,52 sn** (7 dk 8 sn) | Gözle OK *(yoğun doku `3.22`)* | `out/videoturko-mimari-209k.mp4` |
| Mimari 768p HD+ | `1344×768` | 56 (2,33 sn) | `0.5` | 4,10 sn | 532,72 sn | 22,19 sn | **560,26 sn** (9 dk 20 sn) | `KAPI GECTI` (`1.49`) | `out/videoturko-mimari-768p.mp4` |

- **Standart 4K Mastering Akışı (`scripts/videoturko-upscale.sh`):**
  1. Tüm sekansları `640×384` taslak olarak hızlıca üretip kurgu ve kamera hareketine karar ver.
  2. Onaylanan kilit sahneleri `960×544` veya `1344×768` (768p) olarak kilitle.
  3. Final klipleri `npm run videoturko:upscale -- <klip>` ile **temiz ve nötr 4K UHD (`3840×2160`, 10-bit HEVC `hvc1`, color-grade ready: grain ve renk müdahalesi yok)** master'a yükselt (`realesrgan-x4plus`, 56 kare ~3 dk 39 sn). Doğrudan paylaşım için istenirse `LOOK=1` ile hafif kontrast + film grain açılabilir.

### 3. Lisans Sınırı (Çok Kritik)
- VideoTurko betikleri **MIT** lisanslıdır.
- **MiniMax H3 Community License (Madde V.4):** Model, türevleri ve **üretilen video çıktıları** AB, Birleşik Krallık, Güney Kore ve ABD'de kullanılamaz, dağıtılamaz veya gösterilemez.
- **Kural:** Yalnızca Türkiye kapsamlı projelerde (`bimmetraj-promo`, `Arsa-Video`, yerel reklam/tanıtım B-roll'ları) kullanılır; global (ABD/AB/UK) yayınlarda kullanılmaz.

## Ne kullanılıyor?

**Video = kod.** `projects/smoke-test/` içinde kanıtlandığı gibi:

- HyperFrames (HTML → MP4, Apache-2.0)
- GSAP (zamanlama, ücretsiz)
- three.js / Canvas 2D / WebGL (3B ve generatif, MIT)
- FFmpeg (encode + `-14 LUFS` mastering, LGPL)

**Görseller ve ses = MLX-Serve.** Sistemde zaten kurulu ve çalışan modeller:

- `Runpod/FLUX.2-klein-4B-mflux-4bit` → image
- `ddalcu/ACE-Step-1.5-XL-Turbo-MLX-Serve-4bit` → music
- `ddalcu/Kokoro-82M-MLX-Serve` → TTS
- `ddalcu/Stable-Audio-3-Small-SFX-MLX-Serve` → sound effects
- `mlx-community/whisper-large-v3-turbo` → transcription

Bu modeller 48 GB'a rahat sığar ve üretim hattına varlık olarak beslenir. Video kareleri ise kodla çizilir — deterministik `seek(t)`, lisans riski yok, GPU video modeli gerekmez.

## İleriye dönüş

Eğer ileride daha büyük bir makineye geçilirse (64+ GB unified memory), `ddalcu/LTX-2.5-MLX-Serve-4bit` (38.8 GB) ilk aday olur. O zamana kadar bu katman kapalıdır.

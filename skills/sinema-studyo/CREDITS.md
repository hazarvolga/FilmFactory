# Atıflar

Sinema Stüdyo kendi kodunu (MIT) şu açık projelerin üzerine kurar. Model ağırlıkları pakete dahil değildir;
her biri kendi lisansıyla kullanıcı tarafından indirilir (`references/lisans.md`).

| Proje | Rol | Bağlantı |
|---|---|---|
| ACE-Step 1.5 (ACE Studio, StepFun) | Film müziği üretimi, cover, repaint, extract | https://github.com/ACE-Step/ACE-Step-1.5 |
| MiniMax H3 | Yerel video modeli | MiniMax H3 Community License V.4 |
| VideoTurko | H3'ün Apple Silicon üretim hattı, `timed_slices` prompt standardı, dikiş denetimi | (VideoTurko projesi) |
| stable-diffusion.cpp | Metal üzerinde H3 çıkarımı (`sd-cli`) | https://github.com/leejet/stable-diffusion.cpp |
| MLX / MLX-Serve | Apple Silicon üzerinde FLUX, ACE-Step, Stable Audio, Kokoro sunumu | https://github.com/ml-explore/mlx |
| mlx-audio | Chatterbox ve diğer TTS modellerinin MLX çıkarımı | https://github.com/Blaizzy/mlx-audio |
| Chatterbox (Resemble AI) | Çok dilli konuşma sentezi | https://github.com/resemble-ai/chatterbox |
| mlx-whisper / OpenAI Whisper | Yerel transkripsiyon (dublaj, altyazı) | https://github.com/ml-explore/mlx-examples |
| Kokoro | İngilizce konuşma sentezi | https://huggingface.co/hexgrad/Kokoro-82M |
| MuseTalk (Tencent Music Lyra Lab) | Dudak senkronu | https://github.com/TMElyralab/MuseTalk |
| mflux | Apple Silicon üzerinde Qwen-Image-Edit, Z-Image, FLUX çıkarımı | https://github.com/filipstrand/mflux |
| Qwen-Image-Edit-2511 (Qwen) | Referanstan üretim ve düzenleme | https://huggingface.co/Qwen/Qwen-Image-Edit-2511 |
| Z-Image-Turbo (Tongyi-MAI) | Metinden görsel | https://huggingface.co/Tongyi-MAI/Z-Image-Turbo |
| FLUX.1-schnell (Black Forest Labs) | Keyframe görselleri | https://huggingface.co/black-forest-labs/FLUX.1-schnell |
| Stable Audio Open (Stability AI) | Efekt ve ortam sesi | https://huggingface.co/stabilityai/stable-audio-open-1.0 |
| LTX-2 (Lightricks), mlx-video | Opsiyonel video motoru | https://github.com/Lightricks/LTX-2 |
| ComfyUI | Opsiyonel motor sunucusu | https://github.com/comfyanonymous/ComfyUI |
| Real-ESRGAN | 4K yükseltme | https://github.com/xinntao/Real-ESRGAN |
| RIFE (ncnn-vulkan) | Ara kare üretimi | https://github.com/nihui/rife-ncnn-vulkan |
| FFmpeg | Tüm medya işlemleri | https://ffmpeg.org |
| librosa (opsiyonel) | Vuruş analizi | https://librosa.org |
| DaVinci Resolve | Kurgu ve renk (GUI, kullanıcıda) | https://www.blackmagicdesign.com |
| CAPP (Cinematic AI Production Pipeline) | Yönetmen beyni ve sinema referansları | `references/capp/` |

Kod parçası kopyalanmamış, yalnız bu araçların komut satırı ve HTTP arayüzleri çağrılmıştır.
Bir atıf eksikse veya yanlışsa lütfen issue açın.

## Yaratıcı gramer kuralları (2.5.0)

`scripts/_gramer.py` içindeki ölçek merdiveni, coverage, iterasyon kanıtı, kilit öncesi stres testi ve değer değişimi
kuralları, paket sahibinin kendi derlediği `cinema-make` sinema bilgi kütüphanesinden kendi sözlerimizle uyarlandı.
Kütüphane metni pakete kopyalanmadı.

## Kamera hareketi kataloğu (2.8.0)

`references/kamera-hareketleri.json` içindeki 92 hareketlik liste ve sekiz kategori, OpenDirector'ın
"Every Camera Movement for AI Video" rehberindeki sıralamadan yola çıkar
(https://opendirector.co/learn/camera-movements-for-ai-video-prompts/). Türkçe adlar, istem ifadeleri, kullanım ve
tuzak notları kendi sözlerimizle yazıldı; rehberin metni, örnek istemleri ve videoları pakete kopyalanmadı.

## Bütünlük paketleri: bellek devri, diyalog kilidi, geçiş kuyruğu, uzun metraj

`_bellek_devri.py`, `_diyalog_kilidi.py`, `chain_tail_s` geçiş kuyruğu ve `_uzun_metraj.py` (sekans paketi, uzak
süreklilik, tamamlanma denetimi) fikir olarak badgids/Story-Film-Skills (Apache-2.0,
https://github.com/badgids/Story-Film-Skills) iş akışından esinlendi. Kod sıfırdan yazıldı; o depodan kod ya da
metin kopyalanmadı.

## Code ile Üret çalışma zamanı (`kod_runtime/`)

| Proje | Rol | Lisans | Bağlantı |
|---|---|---|---|
| three.js 0.187.0 | WebGPURenderer (WebGL arka ucu), TSL düğümleri, bloom/DOF, MeshSurfaceSampler | MIT | https://github.com/mrdoob/three.js |
| acorn 8, acorn-walk 8 | Sahne modüllerinin statik denetimi (ayrıştırma ve AST gezinme) | MIT | https://github.com/acornjs/acorn |

Bu projelerden kod kopyalanmadı; kökteki `node_modules/` üzerinden yüklenir. PRNG (mulberry32), simplex gürültüsü,
parça kütüphanesi, stil paketleri ve örnek sahneler kendi kodumuzdur. Ayrıntı ve lisans metinleri:
`kod_runtime/ATIF.md`, `kod_runtime/LICENSES/`. Stil paketi klasör düzeni papercraft'tan (MIT) esinlenir.

## Teknik dosyaları (`references/teknik-dosyalari.json`, `references/plan-sozlugu.json`)

Sinema tekniklerinin derin kartları iki kamuya açık katalogdaki **olgulardan** (teknik adı, ne işe yaradığı, yaygın
hata) yararlanılarak, tamamen kendi cümlelerimizle yeniden yazıldı:

- **Melies** (melies.co, sinematik teknikler kataloğu)
- **VVSVS** (vvsvs.pro, cinematique kataloğu)

Kaynakların ham metni, görseli ve videosu bu depoda tutulmaz. Melies kullanım şartları kazımayı yasakladığı için kart
metinleri kaynaktan kopyalanmaz; yedi kelimelik ortak diziler `tests/test_teknik_dosyalari.py` ile denetlenir.
`istem_parcasi` alanları kendi İngilizce cümlelerimizdir. Renk ve mercek/oran bilgisi istem parçalarına girmez
(`LOOK=0`, renk ayrı katmanda).

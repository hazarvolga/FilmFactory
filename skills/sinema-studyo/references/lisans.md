# Lisans ve haklar özeti

Bu dosya kontrol listesidir, hukuki tavsiye değildir. Koşullar değişebilir: ticari bir işten önce
her modelin güncel lisans metnini aç ve tarihini `08_teslim/rights.json`'a yaz. `sinema.py lisans <film>`
bu bilgileri `08_teslim/LICENSE_REPORT.md`'de toplar ve KRİTİK durumlarda çıkış kodu 2 verir.

## Modeller ve araçlar

| Bileşen | Kullanım | Lisans (özet) | Dikkat |
|---|---|---|---|
| MiniMax H3 (VideoTurko) | Video | MiniMax H3 Community License V.4 | AB, Birleşik Krallık, Güney Kore, ABD'de kullanım/dağıtım/gösterim yok; >\$20M yıllık gelirde yazılı izin; kamuya açık paylaşımda görünür AI etiketi; ticari üründe "MiniMax H3" atfı. Kabulü kullanıcı verir (`h3_lisans_kabul`) |
| ACE-Step 1.5 | Müzik | MIT | Ticari serbest. Üretilen her dosyanın yan kaydı (`.wav.json`) saklanır |
| Chatterbox Multilingual (Resemble AI) | Konuşma | MIT | Çıktılara görünmez PerTh filigranı gömülür; ses klonlamada yazılı rıza şart |
| Kokoro | İngilizce konuşma | Apache-2.0 | |
| Google Cloud TTS | Yedek konuşma | Google Cloud hizmet şartları | Ücretli hizmet; aylık ücretsiz kota aşılınca faturalanır |
| Whisper (mlx-whisper) | Transkripsiyon | MIT | |
| MuseTalk 1.5 | Dudak senkronu | MIT (kod ve ağırlıklar) | Bağımlı modellerin (whisper, dwpose, VAE) lisanslarına da uy |
| Qwen-Image-Edit-2511 | Referanstan keyframe, bölgesel düzeltme | Apache-2.0 | |
| Z-Image-Turbo | Metinden görsel (opsiyonel) | Apache-2.0 | |
| FLUX.1-schnell | Keyframe | Apache-2.0 | FLUX.1-dev ticari değildir; schnell olduğunu doğrula |
| Stable Audio Open | Efekt / ortam | Stability AI Community License | Gelir eşiği vardır; güncel eşiği kontrol et |
| LTX-2 | Video (motor.py) | LTX-2 Community License | Gelir kademeleri; güncel koşulları kontrol et |
| Wan 2.x (ComfyUI) | Video (motor.py) | Apache-2.0 (Wan 2.2) | Workflow'daki diğer düğümlerin lisansları |
| Real-ESRGAN | 4K upscale | BSD-3-Clause | |
| MusicGen | — | CC-BY-NC | **Bu pakette kullanılmaz** (ticari yasak) |

## Kişi, ses, marka

- Gerçek kişi benzerliği (yaşayan veya vefat etmiş) üretilmez.
- **Ses klonlama:** referans ses sahibinin yazılı izni olmadan klonlama yapılmaz. `sound.json` öğesine
  `"izin": "<tarih/belge>"` yaz; `ses toplu` bunu `rights.json → people → consent`'e işler, boşsa `lisans` KRİTİK verir.
- Gerçek marka ve logo yalnız izinle, kodla bindirilir (model logo çizdirilmez); izin `rights.json → brands`.
- Fontlar: jenerik ve kartlarda kullanılan fontun lisansı `rights.json → fonts`.

## Açık kaynak dağıtımı (bu paket)

Paketin kodu MIT'tir; model ağırlıkları pakete dahil değildir. Paketi paylaşırken `CREDITS.md`'deki
atıfları koru; kullanıcının indirdiği her modelin lisansı kendi sorumluluğundadır.

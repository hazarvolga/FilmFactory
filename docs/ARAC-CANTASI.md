# FilmFactory, Araç Çantası (eski ana README)

> Bu belge eski ana README'dir (HyperFrames tabanlı araç çantası). Güncel giriş: [README.md](../README.md) (English) ve [README.tr.md](../README.tr.md) (Türkçe). Üçüncü taraf lisanslar: [THIRD_PARTY.md](../THIRD_PARTY.md). Katkı: [CONTRIBUTING.md](../CONTRIBUTING.md).

**Hızlı başlangıç:** `git clone <bu-depo> && cd FilmFactory && ./scripts/bootstrap.sh`, sonra [docs/KURULUM.md](KURULUM.md). `FILMFACTORY_ROOT` ortam değişkenini depo köküne ayarlayın.

Motion Graphics, tanıtım filmleri, animasyon ve video art üretimi için **lisansı doğrulanmış** araç ve ajan skill'lerinin merkezi.

> Son doğrulama: **23 Kasım 2026** · Sistem çalışır durumda, uçtan uca MP4 render doğrulandı.
> Kural: **Ticari üretimde yalnızca `docs/LISANS-MATRISI.md` içinde "✅" işaretli araçlar kullanılır.**

---

## Yapı Haritası

```
FilmFactory/
├── README.md                              ← Bu dosya (giriş)
├── ARAC-CANTASI-LISANS-ANALIZI.md         ← Lisans analizi raporu
├── KURULUM-DURUMU.md                      ← Ne kuruldu, ne doğrulandı
├── docs/
│   ├── LISANS-MATRISI.md                  ← 17 repo + alternatiflerin lisans kararı
│   ├── KATMAN-MIMARISI.md                 ← Üretim mimarisi
│   ├── KURULUM.md                         ← GUI öncelikli kurulum rehberi
│   ├── KACINILACAKLAR.md                  ← Yasaklı / kısıtlı araçlar
│   └── AI-VIDEO-MODELLERI.md              ← Yerel AI video kararı (neden devre dışı)
├── configs/pipeline.env.example            ← FFmpeg / ses / render ayarları (sırsız)
├── scripts/
│   ├── install-toolkit.sh                 ← Seçici repo kurulumu
│   └── start-comfyui.sh                   ← Opsiyonel ComfyUI başlatıcı (kaynak hazır)
├── vendor/                                ← 11 üçüncü taraf repo: depoda YOK, `scripts/bootstrap.sh` indirir (`vendor.lock`)
├── projects/smoke-test/                   ← Doğrulama kompozisyonu
├── skills/filmfactory-pipeline/SKILL.md    ← Kod tabanlı motion graphics (HyperFrames) skill'i
├── skills/sinema-studyo/                   ← AI film stüdyosu: tüm film/fragman üretimi buradan (`sinema.py`)
├── Filmler/<slug>/                         ← sinema-studyo film klasörleri (STATE.md, 00_brief … 09_arsiv)
├── gui/                                    ← FilmFactory Studio arayüzü (`gui/start.sh`, http://127.0.0.1:8742)
└── _archive/                               ← Eski skill sürümleri ve düzeltme öncesi yedekler
```

## Film Stüdyosu (`skills/sinema-studyo`)

> **v2.7.0:** hikâye hattı (`hikaye`), görsel süreklilik masası (`gorsel nesne|isik|revize|kare-al|foto-ekle`) ve model seçimi (`ayar modeller`) skill'dedir; Studio arayüzü ve ajanlar aynı komutları kullanır. Ayrıntı: `skills/sinema-studyo/references/hikaye-akisi.md`.

Tüm film, fragman, kısa film ve sinematik AI video işleri **yalnızca** `sinema-studyo` hattıyla yürür
(bkz. `CLAUDE.md`). Tek giriş noktası `skills/sinema-studyo/scripts/sinema.py`, Python ortamı
`vendor/videoturko/.venv/bin/python`.

| Departman | Komut |
|---|---|
| Kurulum kontrolü, film klasörü, durum | `doctor`, `baslat <slug>`, `durum <film>` |
| Onay kaydı ve kapılar (keyframe göz denetimi, storyboard, tema) | `onay ver`, `onay liste` |
| Görsel masası, storyboard tahtası, animatic | `gorsel …`, `storyboard tahta|animatic` |
| Çekim (MiniMax H3, bölge + brief kapısı) | `cekim <film>`, `motor <film> --motor <ad>` |
| Kurgu, dinamik kurgu, vuruş | `kurgu`, `dinamik`, `vurus` |
| Besteci, ses, miks (-14 LUFS) | `besteci`, `ses`, `miks` |
| Renk, bitirme (4K optik upscale, kart, jenerik, AI etiketi, altyazı) | `renk`, `bitir` |
| Lisans, dağıtım, arşiv | `lisans`, `dublaj`, `sosyal`, `afis`, `arsiv` |

Ayrıntı: `skills/sinema-studyo/SKILL.md`. Ders defteri: `skills/sinema-studyo/references/ogrenilenler.md`.
Ajanlara kurulum: `npm run skills:sync`. Yeni film: `npm run film:yeni -- <slug> --baslik "Film Adı"`.

## Üretim Mimarisi (4 Katman)

| Katman | Ana Araç | Lisans | Görev |
|---|---|---|---|
| 1. Render | **HyperFrames** + GSAP + three.js + FFmpeg | Apache-2.0 / ücretsiz / MIT / LGPL | HTML → MP4, easing, 3B, mastering |
| 2. Ajan skill'leri | huashu-motion, motion-pack, opus-visual-motion-engine, HyperFrames 9'lu set | MIT / Apache-2.0 | Lansman filmi, 7 kapılı promo, QA |
| 3. Anti-slop tasarım | impeccable, hallmark, design-taste-frontend | Apache-2.0 / MIT | Tasarım dili, "AI slop" engelleme |
| 4. Video art + medya | Hydra, p5.js, cables.gl, ossia score + **MLX-Serve** (görsel/ses) | AGPL / LGPL / MIT / GPL3 | Live coding, generatif, görsel-ses varlıkları |

### Yerel AI video katmanı (Opsiyonel / Koşullu)

Ana video üretimi **kod tabanlı** (HyperFrames + GSAP + three.js) olarak devam eder. Ek olarak 24 Kasım 2026'da `vendor/videoturko/` altında `stable-diffusion.cpp` Metal + MiniMax H3 GGUF (~30 GiB) doğrulandı (M5 Max `TAM_METAL=1`: 56 kare `640x384` **69 sn**, kalite kapısı geçti). MiniMax H3 bölge kısıtı nedeniyle **yalnızca Türkiye kapsamlı / AB-UK-GK-ABD dışı** B-roll işlerinde kullanılır. Detay: [`docs/AI-VIDEO-MODELLERI.md`](AI-VIDEO-MODELLERI.md).

## Hızlı Kararlar

- **Ana motor = HyperFrames.** Lisans riski sıfır, kurumsal ölçekte de ücretsiz.
- **GSAP artık tamamen ücretsiz** (Webflow, 30.04.2025), SplitText/MorphSVG dahil.
- **Ticari işte kullanılmayacaklar:** `anything2explainer`, `onetake` (PolyForm NC), `lemo-opuscar` stilleri (CC BY-NC).
- **Gölge repo:** `effectcraft-app/effectcraft` yerine `storytold/effectcraft`.

## Kullanılabilir Komutlar

```bash
npm run doctor          # sistem kontrolü
npm run check:smoke     # QA kapısı (0 hata beklenir)
npm run render:smoke    # test MP4
npm run verify:smoke    # check + render + ffprobe
npm run install:list    # repo listesi
npm run videoturko:size # yerel AI video disk kullanımı (~30 GiB)
npm run videoturko:test # M5 Max 56 kare test üretimi (TR-only)
npm run videoturko:upscale -- <video> # (eski yol) tercihen: sinema.py bitir upscale <video> -o <out> --size 3840x2160
npm run videoturko:clean # vendor/videoturko klasörünü tek seferde siler
npm run skills:sync     # sinema-studyo paketini tüm ajan skill klasörlerine kopyalar
npm run sinema:doctor   # sinema-studyo kurulum kontrolü
npm run sinema:test     # sinema-studyo duman testi (GPU gerektirmez)
npm run film:yeni -- <slug> --baslik "Film Adı"   # Filmler/<slug> klasör standardını kurar
```

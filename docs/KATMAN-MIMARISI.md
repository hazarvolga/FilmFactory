# 5 Katmanlı Üretim Mimarisi

Mevcut medya hattını bozmadan-genişleterek kurulan yapı:

```
[Katman 3: Anti-slop tasarım dili]  →  her üretimin başında devrede
        │
        ▼
[Katman 2: Ajan skill'leri]  →  brief, hikâye, sahne kartları, QA kapıları
        │
        ▼
[Katman 1: Render]  cinecode (ana) + seçmeli HyperFrames / Remotion + three.js
        │
        ▼
[FFmpeg / -14 LUFS]  →  mastering, teslim
        │
        └── [Katman 4: Video art + medya]
              Hydra / p5.js / ossia score  → generatif ham görsel
              MLX-Serve (FLUX / ACE-Step / Kokoro / SFX) → görsel + ses varlığı
                      │
                      └──► Katman 1'e geri besleme

[Katman 5: Yerel AI video] → KAPALI (bkz. AI-VIDEO-MODELLERI.md)
```

---

## Katman 1 — Render Motorları

| Araç | Lisans | Rol | Neden |
|---|---|---|---|
| **cinecode** (`kod.py` + `capture.mjs`) | Proje içi | Ana kod motoru | Deterministik Canvas 2D / three.js sahneleri, tüm şablonlar ve bindirme (`--overlay`, `--yazi`) |
| HyperFrames | Apache-2.0 | Seçmeli kod motoru | 2B şablonlar (pafta, baslik, veri, jenerik); `kod.py --motor hyperframes` |
| Remotion | 4+ çalışanlı şirkette ücretli | Seçmeli kod motoru | Yalnız baslik ve jenerik; yönetmen `remotion_lisans_kabul` işaretlemeden çalışmaz |
| GSAP | No Charge | Zamanlama / easing | Ücretsiz, tüm eklentiler açık, AI kodu üretimi izinli |
| three.js | MIT | 3B katmanı | WebGL/WebGPU, mevcut bilgi birikimi |
| FFmpeg | LGPL | Final encode + mastering | Sabit yol: `/opt/homebrew/bin/ffmpeg` |

**Kural:** Ana kod motoru cinecode'dur. HyperFrames ve Remotion seçmelidir: yönetmen plan (`kod_motoru`) ya da proje bazında projenin ihtiyacına göre seçer; öncelik `--motor` > plan > proje > cinecode. Remotion lisansını yalnız yönetmen Başlangıç ekranından kabul eder; ajan ve pilot yazmaz.

## Katman 2 — Ajan Skill'leri

| Skill | Lisans | Ne zaman |
|---|---|---|
| `huashu-motion` | MIT | Ürün lansman filmi, görsel üzerinde revizyon isteği |
| `unclejobs-ai/motion-video-skill` | MIT | 15–90 sn promo; referans video analizi + 7 kapı |
| `ANVEAI/motion-pack` | MIT / CC0 | Ritme senkron geçişler, kinetik tipografi, synthesised ses |
| `Lob0Garou/opus-visual-motion-engine` | MIT | Final QA: donmuş timeline, metin çakışması, boş kare, cut kontrolü |
| `Sunwood/hyperframes-motion-reel-skill` | MIT | Showreel / 120 BPM ritimli tanıtım |

**Kural:** Her sahne `seek(t)` ile çizilir; clock/animation-loop/simülasyona bağlı hareket yasaktır. QA kapısı geçmeden tam render başlatılmaz.

## Katman 3 — Anti-Slop Tasarım

| Skill | Lisans | Görev |
|---|---|---|
| `impeccable` | Apache-2.0 | Tasarım vocabulary, polish, critique/audit |
| `hallmark` | MIT | AI klışelerini yakalar |
| `taste-skill` | MIT | Sanat yönetimi, referans görsel, tarayıcı kontrolü |

**Yasaklı görsel dil** (AGENTS.md ile aynı): neon/glow/bloom, cam efekti (glassmorphism), mor-cyan gradyan, jenerik "ai/saas" kart görselleri, ucuz AI stoğu, klişe ifadeler ("adeta", "büyüleyici"), uzun tire.

## Katman 4 — Video Art / Generatif

| Araç | Lisans | Kullanım |
|---|---|---|
| Hydra | AGPL-3.0 | Live coding, mikrofon/audio reaktif, geri besleme |
| cables.gl | MIT | Tarayıcıda node tabanlı patch |
| p5.js | LGPL-2.1 | 2B generative sketch |
| openFrameworks / nannou | MIT | Performance-critical kurulum |
| ossia score | GPLv3 | Shader + 3B + ses, frame-by-frame render |
| Manim / Motion Canvas / Revideo | MIT | Teknik animasyon / kodla 2B |

## Katman 5 — Yerel AI Video (KAPALI)

48 GB RAM'de MiniMax-H3 (41 GB) OOM verdi; ComfyUI + WAN/LTX çok yavaştı; MLX-Serve'de 4–8 GB video modeli yok (en küçüğü 38.8 GB). Bu katman bilinçli olarak devre dışı bırakıldı.

**Yerine:** video koduyla üretilir (Katman 1), görsel/ses varlıkları MLX-Serve'deki mevcut modellerden alınır (Katman 4). Gerekçe ve katalog: [`AI-VIDEO-MODELLERI.md`](AI-VIDEO-MODELLERI.md).

ComfyUI ve Wan 2.2 kaynak kodları `vendor/` altında referans için duruyor; model ağırlığı indirilmedi.

## Katman 6 — Medya Kaynakları

Pexels · Coverr · Pixabay · Mixkit (madde bazlı lisans) · Freesound (CC0/CC BY filtrele) · Google Fonts (OFL).

---

## Teslim Akışı (Standart)

1. Brief + referans → Katman 3 ile dil sabitlenir.
2. Katman 2 → hikâye, BPM, sahne kartları, `edit.json`.
3. Katman 1 → `composition.html` + `seek(t)` + GSAP.
4. Katman 4/5'ten ham görsel gerekirse eklenir (lisans kontrolü ile).
5. `qa.mjs` → FFprobe → `-14 LUFS` mastering → MP4 teslim.

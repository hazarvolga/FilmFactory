# Araç Çantası — Lisans Analizi ve Öneri Raporu

**Tarih:** 23 Kasım 2026
**Kapsam:** 17 GitHub reposu + internetten bulunan alternatifler
**Doğrulama yöntemi:** GitHub API meta verisi, `LICENSE` / `REUSE.toml` / `LICENSES/` dosyaları, gsap.com ve remotion.dev lisans sayfaları.

---

## 1. Verilen 17 Repo — Karar Özeti

### ✅ Kısıtlama yok (ticari kullanım serbest)

| Repo | Lisans | Yıldız | Not |
|---|---|---:|---|
| `alchaincyf/huashu-motion` | MIT | 3.0k | Ürün lansman filmi; frame'e işaret edip revizyon |
| `getopenscreen/openscreen` | MIT | 7.9k | Ekran kaydı/demo, GPU hızlandırmalı, filigransız |
| `mrdoob/three.js` | MIT | 119k | 3B render |
| `ahujasid/mcp-for-blender` | MIT | 35k | Blender ↔ LLM kontrolü |
| `heygen-com/hyperframes` | Apache-2.0 | 88.6k | HTML → MP4; şirket ölçeği fark etmeksizin ücretsiz |
| `Comfy-Org/ComfyUI` | GPL-3.0 | 148k | Copyleft; kullanım/çıktı serbest, dağıtımda kaynak açma yükümlülüğü |
| `pbakaus/impeccable` | Apache-2.0 | 115k | Anti-slop tasarım vocabulary + audit |
| `Leonxlnx/taste-skill` | MIT | 120k | Sanat yönetimi, referans, anti-slop |
| `Nutlope/hallmark` | MIT | 59.8k | Anti-AI-slop tasarım skill'i |
| `nexu-io/open-design` | Apache-2.0 | 109k | Yerel öncelikli açık kaynak tasarım workspace'i |
| `greensock/GSAP` | Standard "No Charge" | 31k | 30.04.2025'ten beri tüm eklentiler ücretsiz |
| `FFmpeg/FFmpeg` | LGPL v2.1+ | 68k | Araç olarak kullanımda çıktı size ait |

### ⚠️ Koşullu

| Repo | Gerçek durum | Karar |
|---|---|---|
| `remotion-dev/skills` | LICENSE dosyası yok; resmi CLI ile dağıtılır. Asıl kısıt **Remotion motorunda**: bireysel / ≤3 kişi = ücretsiz, 4+ kişi = Company License ($25/koltuk/ay veya $0.01/render) | Bu projede (1 kişi) ücretsiz. Büyüme planı varsa HyperFrames'e geç. |
| `lemomo-ai/lemo-opuscar` | REUSE: **kod MIT**, **`STYLE.md` + dokümanlar CC-BY-NC-4.0**, demo stilleri CC-BY-4.0, bazı demolar 3. taraf footage (beIN SPORTS, Wikimedia) | **Ücretli işte stil promptları kullanılamaz.** 99 stilin değeri NC lisanslı. |

### ❌ Ticari kullanım yasak / güvenilmez

| Repo | Sebep |
|---|---|
| `Vincentwei1021/anything2explainer` | **PolyForm Noncommercial 1.0** — çıktı sizin olsa da araç setinin ticari kullanımı yazar iznine tabi |
| `feitangyuan/onetake` | **PolyForm Noncommercial 1.0** — aynı kısıt |
| `effectcraft-app/effectcraft` | 0 yıldız, "download/installer" SEO etiketli **gölge repo**. Gerçek proje: `storytold/effectcraft` (Apache-2.0, 9.1k★) |

---

## 2. Önerilen Araç Çantası

### Katman 1 — Render motorları
- **HyperFrames** (Apache-2.0): ana motor. Mevcut HTML/Canvas 2D kod birikimiyle uyumlu; kurumsal ölçekte lisans ücreti yok.
- **GSAP** (ücretsiz): easing/timing. AI ile GSAP kodu üretmek lisans sayfasında açıkça izinli.
- **three.js** (MIT): 3B katmanı.
- **FFmpeg** (LGPL): final mastering, `-14 LUFS`, codec dönüşümü.

### Katman 2 — Ajan skill'leri (hepsi MIT)
- `huashu-motion` — lansman filmi, frame bazlı revizyon
- `unclejobs-ai/motion-video-skill` — 15–90 sn promo, 7 aşamalı kalite kapısı
- `ANVEAI/motion-pack` — deterministik `seek(t)` parçaları, MIT kod + CC0 medya
- `Lob0Garou/opus-visual-motion-engine` — `qa.mjs` ile donmuş timeline / metin çakışması / cut kontrolü
- `Sunwood-ai-labs/hyperframes-motion-reel-skill` — 120 BPM / 60 fps ritim senkronu

### Katman 3 — Anti-slop tasarım
`impeccable` + `hallmark` + `taste-skill` → AGENTS.md'deki "Anti-Slop" kuralının kodlaşmış hali.

### Katman 4 — Video art / generatif
Hydra (AGPL-3.0), cables.gl (MIT), p5.js (LGPL-2.1), openFrameworks (MIT), nannou, ossia score (GPLv3), Manim (MIT), Motion Canvas (MIT), Revideo (MIT).

### Katman 5 — Yerel AI video
**Wan 2.2** (Apache-2.0) birinci tercih — yazar üretilen içerik üzerinde hak iddia etmiyor.
Diğer temiz lisanslılar: LongCat-Video (MIT), Kandinsky 6.0 (MIT), Mochi 1 (Apache), Open-Sora (Apache), CogVideoX 2B (Apache).
Koşullu: LTX-2.x ($10M altı ücretsiz), HunyuanVideo (AB/UK/GK yok), MiniMax H3 (ABD/AB/UK/GK yok).

### Katman 6 — Lisanssız medya
Pexels, Coverr, Pixabay, Mixkit (madde bazlı — "Restricted" olanlar var), Freesound (CC0/CC BY filtrele), Google Fonts (OFL).

---

## 3. Uygulama Önceliği

1. HyperFrames ana motor olarak sabitlendi → lisans riski sıfır.
2. PolyForm NC araçları (anything2explainer, onetake) ve lemo stilleri çantaya alınmadı.
3. Anti-slop skill'leri her üretimin başına konumlandırıldı.
4. `qa.mjs` + FFprobe final kapısı olarak eklendi.
5. Wan 2.2, ComfyUI üzerinden AI görüntü katmanı olarak seçildi.

> Bu rapor, kullanıcı onayıyla `FilmFactory/` içine kalıcı olarak kaydedilmiştir.

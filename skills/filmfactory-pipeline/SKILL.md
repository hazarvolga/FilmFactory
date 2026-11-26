---
name: filmfactory-pipeline
description: FilmFactory kod tabanlı motion graphics hattı (HyperFrames + GSAP + three.js). Tipografi, veri görselleştirme, UI/ürün ekranı, logo animasyonu ve video art işlerinde lisans koruması, anti-slop tasarım dili ve HyperFrames QA kapılarını uygular. AI film, fragman, kısa film, storyboard, H3 çekimi veya film müziği için KULLANMA; onlar sinema-studyo skill'ine aittir.
---

# FilmFactory Pipeline

Bu skill, FilmFactory araç çantasının çalışma kurallarını uygular. Kullanıcı video, motion graphics, tanıtım filmi, animasyon veya video art istediğinde devreye girer.

## 0. Lisans koruması (en önce)

Üretime başlamadan önce araç seçimini doğrula:

- **Yasaklı:** `anything2explainer`, `onetake` (PolyForm NC), `lemo-opuscar` stil promptları (CC BY-NC), `effectcraft-app/effectcraft` (gölge repo).
- **Varsayılan motor:** HyperFrames (Apache-2.0). Remotion yalnızca mevcut bir projeyi sürdürüyorsan ve ekip ≤3 kişiyse.
- **Kaynak:** `docs/LISANS-MATRISI.md` ve `docs/KACINILACAKLAR.md`.

Kullanıcı yasaklı bir araç isterse: kısaca nedenini söyle ve lisansı temiz alternatifi öner. Sessizce kullanma.

## 1. Görsel dil (Anti-Slop)

Yasaklı: neon/glow/bloom, glassmorphism, mor-cyan gradyan, radyal renk yıkama, jenerik AI/SaaS kartları, ucuz AI stoğu, klişe ifadeler ("adeta", "büyüleyici"), uzun tire.

Zorunlu: tek bir stil seç ve koru; referans görseller kullan; brief'i sayılarla yaz (BPM, süre, renk kodu, easing); kareleri koda göre değil görüntüye göre kontrol et.

## 2. Üretim akışı

1. **Brief** — hedef platform, süre, en-boy oranı, BPM, referans, yapılmayacaklar.
2. **Hikâye** — sahne kartları + mutlak zaman çizelgesi + imza anı.
3. **Ses** — Kokoro (`am_michael`, 48 kHz/24-bit) → `voice_treat.py` (`-20 LUFS`); müzik hattı ayrı.
4. **Kod** — `composition.html`, her kare `seek(t)` ile çizilir. Clock/animation-loop/canlı simülasyon kullanma.
5. **Varlıklar** — Görsel/ses MLX-Serve'den alınır (FLUX image, ACE-Step music, Kokoro TTS, Stable Audio SFX). Yerel AI video modeli kullanılmaz; detay: `docs/AI-VIDEO-MODELLERI.md`.
6. **QA** — `qa.mjs` + FFprobe: donmuş timeline, boş kare, metin çakışması, cut bütünlüğü, süre/frame sayısı.
7. **Master** — FFmpeg `-11 dB` ducking (`amix`) → `master_audio.py` (`-14 LUFS`) → MP4.

## 3. Sabit yollar

```
FFmpeg   /opt/homebrew/bin/ffmpeg
FFprobe  /opt/homebrew/bin/ffprobe
Çıktı    ./out/
Ayar     configs/pipeline.env.example
```

## 4. Teslim öncesi kontrol listesi

- [ ] Kullanılan her aracın lisansı `LISANS-MATRISI.md`'de ✅
- [ ] Referans/altyazı/müzik kaynakları kaydedildi
- [ ] `qa.mjs` exit 0
- [ ] FFprobe süre ve kare hızı doğru
- [ ] Final `-14 LUFS`
- [ ] Logo/filigran yok, marka izni varsa belgelendi

## 5. Dil

Kullanıcı Türkçe yazıyorsa tüm açıklamalar Türkçe. İngilizce içerik üretilen projelerde (ör. Ledger Files) çıktı metni İngilizce, açıklamalar Türkçe olur.

# Kurulum Rehberi (GUI Öncelikli)

Kural: Görsel arayüz tercih edilir; terminal komutları yalnızca arka plan işleri için kullanılır.
**`scripts/install-toolkit.sh` hazırır ama bilinçli olarak çalıştırılmadı** — repo boyutlarına siz karar verin.

---

## 1. Ana Motor — HyperFrames

**GUI:** `hyperframes.studio` adresinden Studio uygulamasını indirin (Mac/Windows/Linux, ücretsiz plan).

**Agent skill'leri (OpenCode / Claude Code / Codex):**
```bash
npx skills add heygen-com/hyperframes --skill hyperframes
npx skills add heygen-com/hyperframes --skill hyperframes-cli
npx skills add heygen-com/hyperframes --skill hyperframes-registry
```
Core set için: `npx hyperframes skills update`

## 2. Güvenli Ajan Skill'leri

```bash
npx skills add alchaincyf/huashu-motion
npx skills add unclejobs-ai/motion-video-skill --skill motion-video-production
npx skills add ANVEAI/motion-pack
npx skills add Lob0Garou/opus-visual-motion-engine
npx skills add Sunwood-ai-labs/hyperframes-motion-reel-skill
npx skills add ItsssssJack/claude-video-2
```

Yerel orkestrasyon skill'i (bu repo içinde, zaten hazır):
```bash
cp -r "$FILMFACTORY_ROOT/skills/filmfactory-pipeline" ~/.config/opencode/skills/
```

## 3. Anti-Slop Tasarım Skill'leri

```bash
npx skills add pbakaus/impeccable
npx skills add Nutlope/hallmark
npx skills add Leonxlnx/taste-skill
```

## 4. FFmpeg (zorunlu)

Homebrew ile GUI üzerinden: `brew install ffmpeg` veya mevcut kurulumu kullan.
Bu projede sabit yollar kullanılır:

```bash
export PATH="/opt/homebrew/bin:$PATH"
/opt/homebrew/bin/ffmpeg -version
```

Ayar şablonu: [`configs/pipeline.env.example`](../configs/pipeline.env.example)

## 5. Masaüstü Uygulamaları

| Uygulama | Kaynak | Lisans | Boyut notu |
|---|---|---|---|
| EffectCraft | https://github.com/storytold/effectcraft/releases | Apache-2.0 | İmzalı universal DMG; `.aep` açmıyor |
| OpenScreen | https://getopenscreen.com/ | MIT | Ekran kaydı |
| Blender | https://blender.org | GPL | 3B + VSE; `sinema.py blender durum\|cekim` ile headless cekim koprusu (`BLENDER_PATH` ile yol degisir; Blender 5.3 dogrulandi) |
| Natron | https://natron.fr | GPL-2.0 | Node kompozisyon |
| DaVinci Resolve | blackmagicdesign.com | Ücretsiz (kapalı) | Fusion node comp |
| Cavalry | cavalry.scenegroup.co | Bireysel ücretsiz | Kapalı kaynak |

> ⚠️ `effectcraft-app/effectcraft` bağlantısını **kullanmayın** — gölge repo.

## 6. Yerel AI Video — KAPALI

Bu katman kurulmadı. Gerekçe: MiniMax-H3 (41 GB) 48 GB RAM'de OOM verdi; ComfyUI + WAN/LTX çok yavaştı; MLX-Serve'de 4–8 GB video modeli yok. Detay: [`AI-VIDEO-MODELLERI.md`](AI-VIDEO-MODELLERI.md).

ComfyUI ve Wan 2.2 kaynakları `vendor/` altında referans için duruyor. İsterseniz `npm run comfyui` ile başlatabilirsiniz ama model ağırlığı indirilmedi.

**Yerine MLX-Serve kullanılır** (görsel ve ses varlıkları için):

```bash
curl -s http://127.0.0.1:11234/health
curl -s http://127.0.0.1:11234/v1/models | jq -r '.data[] | [.id, (.capabilities|join(",")), .state] | @tsv'
```

Mevcut modeller: FLUX.2-klein-4B (image), ACE-Step 1.5 XL Turbo (music), Kokoro-82M (TTS), Stable Audio 3 (SFX), whisper-large-v3-turbo (transcription). Video kareleri HyperFrames ile kodla üretilir.

## 7. Video Art / Generatif

```bash
npm i hydra-synth          # AGPL-3.0
# Tarayıcı: https://hydra.ojack.xyz
# p5.js: https://p5js.org  (LGPL-2.1)
# ossia score: https://ossia.io  (GPLv3)
```

## 8. Lisans Kontrolleri

Yeni bir araç eklemeden önce:
```bash
curl -s https://api.github.com/repos/<owner>/<repo> | grep -A3 '"license"'
```
Sonuç `NOASSERTION` veya `null` ise [`KACINILACAKLAR.md`](KACINILACAKLAR.md) ve [`LISANS-MATRISI.md`](LISANS-MATRISI.md) içinde manuel doğrulama yap.

---

## 9. Nesne İskeleti (çevrimdışı, isteğe bağlı güçlendirme)

Kritik taşıt (şimdilik yelkenli gemi) referansı için yapı kodla kurulur, yerel FLUX yalnız boyar. Çalışma sırasında internet gerekmez; bir kerelik kurulum:

- **three.js:** depo kökünde `npm install` (yerel `node_modules/three`).
- **Chrome/Chromium** (`SINEMA_CHROME` ile yol verilebilir) ve **Node 22+**.
- **cinecode `capture.mjs`:** `~/.claude/skills/cinecode/scripts/capture.mjs` (ya da `CINECODE_CAPTURE`).

Eksik olan varsa hat sahne karesine düşer ve nedenini söyler. Kontrol: `python skills/sinema-studyo/scripts/doctor.py` ("nesne iskeleti" satırı).

## Kurulum Sonrası Doğrulama

```bash
test -x /opt/homebrew/bin/ffmpeg && echo "FFmpeg OK"
npx hyperframes --version
npx skills list | grep -E 'filmfactory|hyperframes|huashu|impeccable'
```

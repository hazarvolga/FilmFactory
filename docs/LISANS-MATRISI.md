# Lisans Matrisi — Karar Tablosu

> Bir aracı projeye almadan önce **mutlaka** buraya bak.
> Son doğrulama: 23 Kasım 2026. Lisansler değişebilir; kritik bir ticari iş öncesi bağlantıyı tekrar aç.

## 1. İncelenen 17 Repo

| # | Repo | Lisans (doğrulanmış) | Ticari | Karar |
|---:|---|---|:---:|---|
| 1 | `alchaincyf/huashu-motion` | MIT | ✅ | Al — lansman filmi skill'i |
| 2 | `Vincentwei1021/anything2explainer` | PolyForm Noncommercial 1.0 | ❌ | **Red** — yazar izni gerekli |
| 3 | `getopenscreen/openscreen` | MIT | ✅ | Al — ekran kaydı/demo |
| 4 | `feitangyuan/onetake` | PolyForm Noncommercial 1.0 | ❌ | **Red** — yazar izni gerekli |
| 5 | `lemomo-ai/lemo-opuscar` | Kod MIT / **docs + STYLE.md CC-BY-NC-4.0** / stiller CC-BY-4.0 | ⚠️ | **Kısmen** — kod alınabilir, stil promptları ücretli işte yasak |
| 6 | `effectcraft-app/effectcraft` | Gölge repo (MIT/Apache görünümlü) | ⚠️ | **Red** — `storytold/effectcraft` kullan |
| 7 | `greensock/GSAP` | Standard "No Charge" (Webflow) | ✅ | Al — tüm eklentiler ücretsiz |
| 8 | `mrdoob/three.js` | MIT | ✅ | Al |
| 9 | `ahujasid/mcp-for-blender` | MIT | ✅ | Al |
| 10 | `Comfy-Org/ComfyUI` | GPL-3.0 | ✅ | Al — dağıtımda copyleft hatırla |
| 11 | `heygen-com/hyperframes` | Apache-2.0 | ✅ | **Al — ana motor** |
| 12 | `remotion-dev/skills` | LICENSE yok / resmi CLI | ⚠️ | ≤3 kişi ✅, 4+ kişi lisanslı |
| 13 | `pbakaus/impeccable` | Apache-2.0 | ✅ | Al — anti-slop |
| 14 | `Leonxlnx/taste-skill` | MIT | ✅ | Al — anti-slop |
| 15 | `Nutlope/hallmark` | MIT | ✅ | Al — anti-slop |
| 16 | `nexu-io/open-design` | Apache-2.0 | ✅ | Al (repo ~3.6 GB — dikkat) |
| 17 | `FFmpeg/FFmpeg` | LGPL v2.1+ (varsayılan) | ✅ | Al — araç kullanımında çıktı size ait |

## 2. Lisans Kategorilerinin Anlamı (bu proje açısından)

| Kategori | Ticari film üretimi | Dağıtım / kaynak açma | Not |
|---|---|---|---|
| MIT / Apache-2.0 | ✅ Serbest | Hayır (atıf yeterli) | Tercih edilen |
| GPL-2/3 | ✅ Serbest | **Evet** — değiştirilmiş motoru dağıtırsan | Kullanmak ve çıktı satmak serbest |
| LGPL-2.1+ | ✅ Serbest | Kütüphaneyi değiştirip dağıtırsan | FFmpeg'i CLI olarak kullanmak sorunsuz |
| AGPL-3.0 | ✅ Serbest | Ağ üzerinden hizmet verirsen kaynak aç | Hydra, Premation |
| CC-BY-4.0 | ✅ Serbest | Atıf zorunlu | Demo stiller |
| CC-BY-NC-4.0 | ❌ Ticari yasak | — | lemo-opuscar stilleri |
| PolyForm Noncommercial | ❌ Ticari yasak | — | anything2explainer, onetake |
| GSAP No Charge | ✅ Serbest | Hayır | Webflow ile yarışan görsel builder yapma |
| Remotion Free | ✅ ≤3 kişi | Hayır | 4+ kişi → Company License |

## 3. İnternetten Bulunan Alternatifler

### Güvenli (ticari kullanıma uygun)

| Araç | Lisans | Yıldız | Not |
|---|---|---:|---|
| `storytold/effectcraft` | Apache-2.0 | 9.1k | Rust, AE benzeri, 308 efekt, Lottie. `.aep` açmıyor (alpha) |
| `redotvideo/revideo` | MIT | 4.2k | Kodla video, Motion Canvas kökenli |
| `motion-canvas/motion-canvas` | MIT | 20.2k | Kodla 2B motion graphics |
| `ManimCommunity/manim` | MIT | 42.8k | Matematiksel/teknik animasyon |
| `NatronGitHub/Natron` | GPL-2.0 | 5.8k | Node tabanlı kompozisyon (Nuke benzeri) |
| `hydra-synth/hydra` | AGPL-3.0 | 2.8k | Live-coding video synth, ses reaktif |
| `processing/p5.js` | LGPL-2.1 | 24.4k | Generatif 2B / tarayıcı |
| `ossia/score` | GPLv3 | 2.1k | Intermedia, shader + 3B + ses, frame-by-frame render |
| `Sunwood-ai-labs/hyperframes-motion-reel-skill` | MIT | 206 | 120 BPM showreel, sadece Apache-2.0/ücretsiz stack |
| `unclejobs-ai/motion-video-skill` | MIT | 143 | 15–90 sn promo, 7 kapı |
| `ANVEAI/motion-pack` | MIT (kod) / CC0 (medya) | 7 | Deterministik parçalar, HyperFrames + three.js + Blender |
| `Lob0Garou/opus-visual-motion-engine` | MIT | 5 | `qa.mjs` otomatik render QA |
| `ItsssssJack/claude-video-2` | MIT | 197 | 21 hazır "look" |
| `Liamrjohnston/remotion-motion-graphics-skill` | MIT | 176 | Anti-slop Remotion skill'i |
| `ardha27/motion-superpowers` | MIT | 1 | Disiplinli üretim metodolojisi |
| `nihui/rife-ncnn-vulkan` | MIT (kod ve paketlenen RIFE modelleri) | n/a | Ara kare üretimi (16/24 → 24/48/60 fps); `sinema.py bitir interp`. Hazır macOS ikilisi `vendor/videoturko/tools/rife/` altına kurulur (git dışı, 466 MB) |
| `Breakthrough/PySceneDetect` | BSD-3-Clause | n/a | Kesim (sahne) tespiti; `sinema.py kare split` ve Dailies "sahnelere böl" bununla çalışır |
| `tkarabela/pysubs2` | MIT | n/a | Saf Python altyazı kütüphanesi; `dublaj.py srt --kelime` kelime vurgulu `.ass` yan dosyasını bununla yazar |
| Space Grotesk (`floriankarsten/space-grotesk`), IBM Plex Mono (`IBM/plex`) | SIL OFL 1.1 | n/a | Kinetik yazı bindirmesinin (`sinema.py kod --yazi`) yazı tipleri; `skills/sinema-studyo/templates/fonts/` altında lisans metinleriyle birlikte depoda, üretilen HTML'e gömülür |
| `alexturkey/VideoTurko` (betikler) | MIT | 131 | `mac_uret.sh`, `dikis_denetim.py`, `zincir.py` (kod MIT; indirdiği MiniMax H3 modeli bölge kısıtlı: AB/UK/GK/ABD hariç) |

### Ücretsiz ama ticari olmayan / dikkatli

| Araç | Durum |
|---|---|
| Cavalry | Bireysel kullanım ücretsiz (Canva satın aldı, Nisan 2026) — kapalı kaynak |
| Autograph (Maxon) | Bireysel/stüdyo ücretsiz — kapalı kaynak |
| DaVinci Resolve / Fusion | Ücretsiz sürüm (filigran yok) — kapalı kaynak |
| Premation | AGPL-3.0, `.aep` açar, MCP entegrasyonu |
| TouchDesigner | Non-commercial ücretsiz, 1280×1280 ile sınırlı |
| KodeLife | €34.99 tek seferlik (ücretli ama lisans temiz) |
| vvvv | Non-commercial ücretsiz |

## 4. Kaynaklar

- GSAP lisansı: https://gsap.com/licensing/
- Remotion lisansı: https://remotion.dev/license
- FFmpeg lisansı: https://github.com/FFmpeg/FFmpeg/blob/master/LICENSE.md
- lemo-opuscar REUSE: https://github.com/lemomo-ai/lemo-opuscar/blob/main/REUSE.toml
- PolyForm NC 1.0: https://polyformproject.org/licenses/noncommercial/1.0.0/

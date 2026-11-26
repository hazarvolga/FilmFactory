# Cinematography — Cameras, Lenses, Formats

Real camera vocabulary gives AI prompts credible cinematic DNA and gives real shoots correct
specs. One coherent package per project (declared in the look bible).

## 1. Camera systems (style anchors)

| System | Signature | Use |
|---|---|---|
| **ARRI Alexa 35 / Mini LF** | industry-standard color science, gentle highlight rolloff, filmic skin | drama, premium commercial — the safe default |
| **RED V-Raptor / Komodo** | crisp high-res, punchy | action, music videos, VFX-heavy |
| **Sony Venice 2** | dual-ISO night king, clean lowlight | night scenes, neon noir |
| **IMAX / 65mm (Alexa 65)** | monumental clarity, shallow-yet-vast | epic scale, landscapes |
| **16mm film (Bolex/ARRI SR)** | heavy organic grain, nostalgic texture | indie, memory sequences, music video |
| **35mm film (Panavision/Arricam)** | THE cinema look: grain, halation, latitude | period authenticity, prestige drama |
| **Super 8** | home-movie grain, gate weave | flashbacks, intimacy, lo-fi |
| **iPhone/DV camcorder** | diaristic immediacy, digital artifacts | found footage, vérité, Y2K nostalgia |

Prompt phrasing: `shot on 35mm film with visible grain and halation`, `ARRI Alexa cinematic
color science`, `grainy Super 8 home movie footage`.

## 2. Lenses

| Lens family | Character | Prompt terms |
|---|---|---|
| **Spherical primes (Master Prime/Zeiss)** | clean, neutral, modern | `clean spherical prime lens look` |
| **Anamorphic (Panavision C/Lomo)** | oval bokeh, horizontal blue flares, 2.39:1 width, edge waterfall | `anamorphic lens, oval bokeh, horizontal lens flare, cinemascope width` |
| **Vintage glass (Cooke Speed Panchro, Helios)** | soft blooming highlights, character aberrations, swirly bokeh | `vintage lens character, soft blooming highlights, gentle aberrations` |
| **Macro/probe** | impossible proximity | `probe lens macro traveling through the scene` |
| **Zoom (Angenieux)** | 70s crash-zoom & creep-zoom culture | `slow creeping zoom`, `sudden crash zoom` |

### Focal length psychology (Alexa/35mm equivalents)
- **12–18mm ultra-wide**: distortion, unease, architecture swallowing people.
- **21–27mm wide**: immersive proximity (Lubezki zone), environments with subjects.
- **32–40mm**: natural cinema standard — invisible storytelling.
- **50mm**: honest portrait distance.
- **75–100mm**: intimate close-ups, compressed empathy, interview standard.
- **135–300mm telephoto**: voyeur distance, compressed crowds/traffic (Kurosawa frieze),
  surveillance feel, isolating bokeh walls.
Rule: emotional proximity = physical proximity + wide lens; observational distance = long lens.
State it: `shot on a 25mm wide lens close to the subject` vs `long 135mm telephoto compression`.

## 3. Exposure & depth vocabulary
- **Shallow (T1.3–T2.8)**: subjective isolation, romance, dream. `razor thin depth of field,
  subject isolated against melting bokeh`.
- **Deep focus (T5.6–T11)**: objective staging, layered meaning (Welles). `deep focus, all
  planes sharp, layered staging`.
- **Rack focus** = attention edit inside a shot: `slow rack focus from foreground glass to
  her face`.
- Shutter: 180° rule = natural motion blur (default). 45–90° = staccato war-film crispness
  (`choppy staccato motion, reduced motion blur`). 360° = dreamy smear.
- **Frame rates**: 24fps cinema truth · 48–120fps slow-motion lyricism (`captured in slow
  motion, 96fps`) · 12–18fps undercrank urgency.

## 4. Aspect ratios (meaning, not decoration)
- **2.39:1 anamorphic scope**: epic horizontality, landscapes, two-shots in tension.
- **1.85:1**: modern standard drama.
- **16:9**: TV/streaming/web native.
- **4:3 / 1.37 Academy**: portrait pressure, nostalgia, trapped characters (modern art-house
  favorite). `4:3 academy ratio, boxed intimate framing`.
- **1:1**: diaristic, social.
- **9:16 vertical**: native social grammar (center-punch, headroom tight).
- **IMAX 1.43**: vertical monumentality.
Ratio changes MID-film = narrative device (memory, scale shift) — motivate it.

## 5. Film stock & texture vocabulary (for prompts/grades)
- `Kodak Vision3 500T tungsten night grain` — modern film night standard.
- `Kodak Portra-like warm skin tones` (photo stock language borrowed for grade feel).
- `Ektachrome reversal saturated 60s look` · `bleach bypass harsh desaturated contrast` ·
  `2-strip / 3-strip Technicolor jewel tones` · `faded 70s print, magenta-shifted` ·
  `pristine digital clarity, zero grain` (clinical/sci-fi).
- Texture layers: `film grain, subtle halation around highlights, gate weave` (organic) vs
  `clean digital, no grain` (sterile intent).

## 6. Coherence traps (prevent in prompts & specs)
- ❌ `IMAX Super 8 anamorphic` — pick one format family.
- ❌ shallow-DOF wide landscape masters — wides carry deep focus unless dream logic.
- ❌ anamorphic flares on a 4:3 nostalgic piece (format grammar mismatch).
- ❌ 120fps slow motion + handheld panic energy — slow-mo reads flowing, choose intent.
- ❌ vintage-lens softness + clinical sci-fi grade in one look bible.

## 7. Optik Fizik, Sensör Mimarisi ve Kamera Hareketi Disiplini

- **T-Stop vs F-Stop:** `f-stop = f / D` alan derinliğini (DoF) belirler; `T-stop = f-stop / sqrt(t)` (cam geçirgenliği `t`, ör. `f/1.8` @ %67 = `T2.2`) lensler arası gerçek fotometrik pozlama tutarlılığını garanti eder.
- **5 Seidel Sapması ve MTF/Strehl:** Küresel sapma (parlak haleler, diyafram kısıldıkça azalır), koma (köşelerde kuyruklu yıldız parlama), astigmatizm, Petzval alan eğriliği (merkez net, köşeler yumuşak) ve fıçı/yastık bozulması. Düşük frekans MTF (`10-20 lp/mm`) mikro-kontrast ve 3B derinlik; yüksek frekans (`40-80+ lp/mm`) saf keskinlik verir; **Strehl >= 0.8** (Maréchal) kırınım sınırlı keskinliktir.
- **Cooke Look (Bilinçli Sapma Dengeleme):** Küresel sapmanın en keskin düzlemi ile yeşil/macenta akromatik odak düzlemi çakıştırılır; asferik "soğan halkası" bokeh yerine tamamen küresel elemanlarla organik focus fall-off elde edilir.
- **Anamorfik (DPSOS):** Yatay/dikey farklı eğrilikli silindirik elemanlar (`2x`, `1.5x`, `1.33x` sıkıştırma) klasik 5 Seidel yerine **16 birincil anamorfik sapma katsayısı** üretir: dikey oval bokeh, yatay iç-yansıma flare, kenar fıçı geometrisi.
- **CMOS Sensör Fiziği:** Asal Işın Açısı (**CRA**) uyumsuzluğu köşe kararması ve renk kayması yaratır (çözüm: radyal **Microlens Shift**). Piksel arası elektriksel sızıntı **DTI** (Derin Siper İzolasyonu) ile engellenir. **Dual Conversion Gain (Dual Native ISO)** düşük kazançta maksimum highlight dinamik aralığı, yüksek kazançta temiz gölge gürültü zemini verir. **OLPF** (çift kırılımlı kuvars filtresi) Nyquist üstü ince dokulardaki dijital Moiré/Aliasing'i kırar (AI promptta: `organic optical texture, zero digital sharpening or Moire`).
- **Dolly Zoom (2 Zıt Varyant - Belirsiz Yazma):** Promptta tek başına `"vertigo effect"` kullanma; optik yönü açıkça yaz:
  - *Sıkışma / Kuşatılma:* `subject stays the same size while the background looms larger and closes in, dolly out with simultaneous zoom in`
  - *Zemin Kayması / Baş Dönmesi:* `subject stays the same size while the background expands and pulls away, dolly in with simultaneous zoom out`

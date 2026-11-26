# AI Video Prompt Engineering (MODE V)

Video prompts = a SHOT described the way a director calls it: one subject, one action, one
camera behavior, one light/look — per clip. Engines generate 5–10s; films are sequences of
disciplined single shots + a consistency system.

## 1. Universal shot-prompt architecture

```
1. SHOT CALL        → size + angle + (static/move): "Medium close-up, slow dolly push-in"
2. SUBJECT (locked) → character/product tokens VERBATIM from the look bible
3. ACTION (one!)    → single clear physical action with a beginning and end
4. SETTING & TIME   → location tokens + explicit time of day
5. LIGHTING         → named cinematic setup (lighting-color ref) + light direction
6. LOOK/FORMAT      → camera/format/texture tokens (cinematography ref) + palette/grade phrase
7. MOOD             → 2–3 words max
8. TECH             → duration, aspect ratio, (engine params)
```

### Example (single shot)
```
Medium close-up, slow dolly push-in. A woman in her 40s with short grey hair and a worn
green wool coat reads a letter at a kitchen table. Her hands tremble slightly, she lowers
the letter and stares ahead. Small dim kitchen, late afternoon, low sun through a side
window as the only source, soft shadows, dust in the light beam. Shot on 35mm film, subtle
grain and halation, warm faded palette with deep soft blacks. Quiet, heavy, intimate.
8 seconds, 2.39:1.
```

## 2. The iron rules
- **One action per clip.** "She stands, walks to the door, opens it and cries" = 4 shots.
  Compound actions cause morphing and time-warps.
- **Describe motion explicitly** — subject motion AND camera motion, with speed words
  (slow/deliberate/sudden). Motionless prompts yield dead or hallucinated movement.
- **Name an end state**: "...she lowers the letter and stares" gives the clip an arc and a
  cut point.
- Physics-friendly actions win: walking, turning, pouring, wind, rain, fire, fabric, driving.
  Avoid (current-gen weakness): complex hand-object manipulation, fast fight choreography,
  text on screens, crowds with individual behavior, lip-synced dialogue lines.
- **Negative space for graphics**: if titles/supers will overlay, reserve it: `clean sky
  occupying the upper third`.
- No real-person likenesses; no copyrighted characters.

## 3. Consistency system (the film-making core)
1. **Token discipline**: look bible phrases (character, location, format, grade) reused
   VERBATIM in every prompt — paraphrasing = drift.
2. **Keyframe pipeline (strongest)**: generate approved STILLS first (storyboard-previz ref)
   → image-to-video each still with a motion prompt. The still carries identity; the video
   prompt then describes ONLY motion + camera: `From this frame: she slowly lowers the
   letter; camera holds static; light unchanged; 6 seconds.`
3. **Reference/character features**: use engine's character-reference / ingredient features
   when available (Veo reference images, Runway references, Kling elements) — feed the same
   character sheet stills each time.
4. **Batch by scene**: generate all shots of one scene consecutively, same tokens, same
   stated time-of-day, same light direction (continuity failure #1 is time drift).
5. **Take log**: `sc/shot → prompt → seed/ref → verdict` table; winning seeds/refs become
   the scene's anchors.

## 4. Engine notes (verify current capabilities before big projects — this space moves fast)
- **Google Veo (3.x family)**: strong prompt adherence, native audio generation (ambience/
  SFX/short lines), good physics; prose shot-calls work; supports image-conditioning.
  Dialogue: keep lines short, quote them.
- **OpenAI Sora**: strong world coherence and longer clips; storyboard-style multi-beat
  input; watch identity drift across regenerations — keyframe pipeline recommended.
- **Runway (Gen-4 family)**: excellent image-to-video + camera-control parameters; director-
  friendly iteration; keep prompts motion-focused when seeding from stills.
- **Kling**: strong motion/physicality and character reference "elements"; good with
  expressive human movement.
- **Luma Dream Machine**: fluid motion, good keyframe interpolation (start+end frame = in-
  between shot — useful for match cuts).
- **Pika / Hailuo(MiniMax)**: fast iteration, effects-driven; good for previz passes.
- General: engines reward FILM LANGUAGE (shot sizes, moves, lighting terms) over adjective
  spam ("epic, cinematic, 8k" adds noise — the architecture above IS "cinematic").

## 5. Sequence workflow (short film / ad in practice)
1. Script beats → shot list with durations (storyboard-previz ref).
2. Look bible tokens locked; character/location sheet stills approved.
3. Keyframes per shot (stills) → animatic cut from stills → fix rhythm CHEAP.
4. Image-to-video generation in scene batches; 2–3 takes per shot, log seeds.
5. Edit per editing grammar (shot-language ref): cut on action, J/L-cut the sound.
6. Grade for coherence (one grade phrase across the film); add foley/ambience/music
   (sound-music ref) — this step is where AI clips become a FILM.
7. Deliverables: master 16:9 + social re-frames (design 9:16 crops at shot-list stage,
   center-punch critical action).

## 6. Iteration diagnosis (what broke → what to change)
Identity drift → strengthen tokens / switch to keyframe path · unwanted camera move → state
`camera locked, no movement` explicitly · morphing action → split into two shots · flat
lifeless clip → add micro-motion (wind, steam, flicker, breathing) · style drift → move
format/grade tokens earlier in the prompt · time-of-day drift → explicit sun position every
prompt. Change ONE block per retake and log it.

## 7. Bağlayıcı Saha Kuralları (Süreklilik, Rol Ayrımı ve Kabul)
- **Yaşayan yönetmen / sanatçı adı yasaktır:** Promptlarda yaşayan yönetmen veya korunan eser adı
  kullanılmaz; bunun yerine gözlemlenebilir optik, ışık, kamera ritmi ve materyal dokusu yazılır.
- **Çoklu durum (`asset_state`):** Islak, yaralı, kostümü değişmiş veya farklı ışık koşulundaki karakter
  ve mekânlar tek statik metinde karıştırılmaz; `continuity.json` içinde ayrı durum anahtarı (`storm_wet`,
  `cabin_dry` vb.) olarak tutulur.
- **Mekânsal düzen (`GEO SPATIAL LAYOUT` / `direction_lock`):** Sahne boyunca değişmeyen kadraj-sol/sağ
  nirengileri, bakış yönü (eyeline), baskın el, aksesuar eli ve kamera aksı açıkça kilitlenir.
- **Referans rol ayrımı:** Çoklu görsel beslemede her referansın rolü açık yazılır: `kimlik` (yüz/kostüm),
  `doku/mekân (kadrajı miras alma)` veya `başlangıç karesi`. Modelin rolü tahmin etmesine bırakılmaz.
- **Gözlemlenebilir davranış önce gelir:** Soyut duygu etiketi yerine fiziksel davranış yazılır (nefes,
  omuz gerilimi, bakış kayması, el kavrayışı). Diyalog yalnız `audio` alanında tutulur.
- **3 deneme -> Recovery Shot:** Minimal-diff ile tek katman değiştirerek 3 denemede çözülmeyen plan
  zorlanmaz; siluet, omuz üstü, tepki, insert veya atmosfer kurtarma planına (recovery shot) geçilir.
- **Oynatılmış kabul ve deneme kanıtı:** Tek kare veya pafta, hareket/fizik/ses/dudak kabulü değildir;
  take mutlaka oynatılarak onaylanır. `take-log.csv` üzerinde hata sınıfı (`failure_class`) ve değişen
  parametre özeti (`diff_summary`) kayıt altına alınır.

# Storyboard, Shot Lists & Previz

The bridge between script and shots — and in AI filmmaking, the storyboard frame often
BECOMES the generation seed (image-to-video). Plan accordingly.

## 1. Shot list (the master planning table)
Standard columns — deliver as markdown table:

| # | Scene beat | Size | Angle | Move | Lens | Dur | Light/Time | Intent (one line) |
|---|---|---|---|---|---|---|---|---|
| 3A | She finds the letter | CU | eye level | slow push-in | 50mm | 6s | window key, late day | realization lands |

Rules: number by scene+letter (3A, 3B...) · every row's INTENT column filled — a shot without
intent gets cut · mark the scene's **special** (the one designed shot) with ★ · note
coverage pairs (5C/5D matching OTS) · duration column doubles as AI-clip length plan.

## 2. Storyboard conventions
- Frame in the project's aspect ratio ALWAYS (2.39 boards for a 2.39 film).
- Arrows grammar: solid arrow = subject movement; double-line arrow = camera movement;
  arrow into/out of frame edge = entries/exits; zoom = corner brackets inward/outward.
- Under each frame: shot #, size, move, one-line action, dialogue cue.
- Board the BEATS, not every second: key poses (start/turn/end of shot) — 1–3 frames per shot.
- Fidelity levels: thumbnail scribbles (director thinking) → clean boards (crew communication)
  → AI-rendered boards (client/look development). Choose per audience.

## 3. AI-assisted storyboarding (the modern pipeline)
Generate boards as STILLS using the image domain, then animate:
1. Write the shot's video prompt first (ai-video-prompting.md architecture).
2. Derive a still prompt from it = same tokens, add `cinematic film still` + storyboard
   simplification if wanted (`rough storyboard sketch style, loose pencil lines` for boards;
   full look-bible render for keyframes).
3. Approve stills FAST (cheap iteration) before spending video generations.
4. Approved keyframe → **image-to-video** seed with a motion prompt (this is the highest-
   consistency AI filmmaking path).
Consistency at board stage: lock character sheet stills (front/profile/3-4 view, wardrobe
notes) + location establishing stills FIRST; reference them in every subsequent frame.

## 4. Previz & animatic
- **Animatic** = boards cut to length with temp sound: the FIRST edit of the film. Assemble
  board stills at planned durations; if rhythm fails in the animatic, no generation quality
  will save it — fix timing here (cheapest possible edit room).
- Temp audio layers: scratch dialogue (even TTS), temp music with the target BPM/mood, key SFX.
- For music-driven work: build the animatic ON the track; mark cut points on beats first,
  fill visuals second.
- Previz camera tests: for complex moves (oners, orbits), generate 2–3 cheap motion variants
  of the same beat and pick — treat generations as previz, not finals.

## 5. Look bible (the project's visual contract)
One page, written BEFORE mass generation (SKILL.md Step 2 expanded):
```
LOOK BIBLE — [Project]
Movement/era vocabulary: [one, from history/directors refs]
Format & lens feel:      [e.g., 35mm film grain, anamorphic 2.39, vintage glass]
Movement personality:    [e.g., locked-off formalism; handheld only at breakdown]
Light logic:             [e.g., motivated practicals, 8:1 night interiors]
Palette & grade:         [act-mapped color script + grade phrase]
Texture tokens:          [grain/halation/clean — exact reusable phrase]
Character locks:         [name: age, look, wardrobe — exact reusable phrase each]
Location locks:          [per location: exact reusable establishing phrase]
```
The "exact reusable phrase" fields are copy-paste tokens for every prompt — verbatim reuse
is the consistency mechanism.

## 6. Production docs quick formats
- **Beat sheet** → numbered beats with value turns (from screenwriting ref).
- **Shooting/generation order** ≠ story order: batch by location/look to keep tokens hot;
  generate all Scene-5-kitchen shots together.
- **Coverage checklist** per scene: master ✓ / pairs ✓ / inserts ✓ / special ★ ✓.
- **Versioning** (production workflow): name clips `sc03_shA_v2_seed1234.mp4`; keep a take-log
  table (prompt hash → seed → verdict) — the AI equivalent of camera reports.

## 7. Script Lining, Coverage Map ve Blocking Kuralları
- **Script Lining ve Coverage Map:** Her planın hangi senaryo satırını/beat aralığını kapsadığını
  izle: `beat_araligi` | `coverage_turu` (master, two-shot, CU, reaction, insert, cutaway) |
  `oncelik` (HERO, ESSENTIAL, COVERAGE, EXPENDABLE) | `durum` (planlandi, previz, uretildi,
  onaylandi, pickup) | `eksik_neden`.
- **Coverage uyarı disiplini:** Kapsanmayan dramatik beat, eksik dinleyici tepkisi (reaction) veya
  eyeline/aks riski için **yumuşak uyarı** üret; yaratıcı tercihle kabul edildiyse gerekçeyi kaydet
  (tarihçeden silme).
- **Blocking güç ve mesafe dili:** Yüksekte/önde duran karakter otorite, alçakta/arkada duran
  savunmasızlık, merkez odak, kenar izolasyon taşır. Yakın mesafe mahremiyet veya tehdit, uzak
  mesafe yabancılaşma kurar.
- **Kuş bakışı yerleşim (Floor Plan):** Karmaşık sahnelerde çekim öncesi kamera (`□`), oyuncu
  başlangıç/bitiş (`○`), hareket yönü (`→`) ve kamera aksını çiz; 180°/30° kurallarını ve sabit
  sol/sağ nirengileri bu plana göre kilitle.
- **Animasyon ve sahneleme ilkeleri:** Siluet okunurluğu, hazırlık (anticipation), hareket yayları
  ve match-cut geçişleri için bkz. `references/animasyon-prensipleri.md`.

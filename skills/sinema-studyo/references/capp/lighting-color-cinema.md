# Cinematic Lighting & Color

Film lighting ≠ product lighting (that's creative-visual-master territory). Here light and
color serve DRAMA over time: mood, POV, character arc, continuity across shots.

## 1. Lighting foundations
- **Three-point** (key/fill/backlight) is the grammar to deviate from, not the goal. Back light sits **behind the subject, opposite the camera**; fill is weaker and closer to the lens axis (symmetric key=fill flattens to 1:1).
- **Kicker != Eye Light:** `kicker` is a rear-side edge rim light separating cheek/jaw from a dark background; `eye light` is a tiny low-level catchlight near the lens axis (vital to prevent dead/uncanny eyes in low-key close-ups without lifting shadows).
- **Key ratio = look bible dial (NEVER write numeric ratios or fixture names in AI prompts):** Video models do not compute stops, and hardware words like `softbox` can spawn a literal softbox inside the frame. Keep numeric ratios in `01_bible/` and translate them into **observable shadow results** in prompts:
  - `2:1` (1 stop, high-key): `soft even light with gentle shadow detail`
  - `4:1` (2 stops, drama): `shadow side clearly darker but detail still readable`
  - `8:1` (3 stops, low-key): `shadow side falling into near-black, only the lit half reading`
  - `16:1+` (4-5+ stops, chiaroscuro): `only the edge of the face reading against black, shadow side fully crushed`
  - Instead of `softbox`: write `large soft source, gentle falloff`.
- **Spectral Separation (Kelvin & AMPAS SSI):** Mixed light sources can trigger camera metameric green/magenta drift; anchor mixed scenes with explicit physical temperatures (`~2000K` beeswax/oil-lantern, `3200K` tungsten, `5600K` daylight, `6500K+` cool moonlight/overcast).
- **Motivated light**: every source justified in-world (window, lamp, fire, neon sign,
  phone screen). Name the source in prompts: `lit only by the blue glow of a phone screen`,
  `single practical desk lamp as key`.
- **Hard vs soft**: hard = truth/cruelty/noon/interrogation; soft = memory/romance/overcast.
- **Direction meaning**: front=exposition/beauty · side=character conflict (half-lit face) ·
  back=silhouette/mystery/divinity · top=judgment, shadowed eyes (Willis) · under=horror
  wrongness.

## 2. Named cinematic setups (prompt-ready)
- **Window key + negative fill**: `soft window light from camera left, deep unfilled shadows
  on the far side` — the drama default.
- **Silhouette doorway**: `figure in full silhouette against a bright doorway, interior in
  darkness`.
- **Firelight**: `flickering warm firelight dancing on faces, darkness beyond`.
- **Neon practical night**: `face washed by alternating pink and cyan neon from the sign
  outside, wet street reflections`.
- **Venetian noir**: `hard slatted shadows from venetian blinds raking across the room`.
- **Magic hour**: `low golden hour sun, long shadows, warm rim on hair, sky as giant soft fill`.
- **Blue hour / moonlight convention**: `cool blue moonlight through the window, pools of
  darkness` (cinema moonlight = blue by convention).
- **Overcast naturalism**: `soft overcast daylight, gentle shadowless realism`.
- **Interrogation top light**: `single hard overhead lamp, eyes lost in shadow, smoke in the
  beam`.
- **Headlights/flashlight beams**: `sweeping car headlights raking the walls`, `flashlight
  beams cutting through dust`.
- **God rays**: `volumetric light shafts through haze` — use atmosphere (haze/dust/rain) to
  make light visible; atmosphere is a lighting tool.

## 3. Color as narrative system

### Palette strategies (declare ONE in the look bible)
- **Complementary tension**: teal-orange (industry default — use knowingly or subvert),
  green-magenta (toxic/uncanny), blue-amber (night/warmth conflict).
- **Analogous mood bath**: one temperature family = unified emotional state.
- **Monochrome + accent**: drained world, one meaningful color (the red-coat device — assign
  a color to a theme/character and guard it).
- **Color arc**: palette EVOLVES with the story (Storaro logic): e.g., warm saturated →
  cold desaturated as innocence dies. Map act → palette in 3 lines.

### Color scripting
For any multi-scene project, write a mini color script: `Act 1: golden domestic warmth /
Act 2: sodium-vapor sickly night / Act 3: bleached white dawn`. Every shot prompt then
inherits its act's palette tokens.

## 4. Grading vocabulary (prompt & post language)
- Contrast shapes: `lifted milky blacks` (memory/indie) · `crushed blacks, glossy contrast`
  (thriller/commercial) · `soft filmic S-curve` (default drama).
- Saturation: `muted desaturated palette` · `richly saturated technicolor` · `selective
  desaturation, skin tones preserved`.
- Temperature/tint pushes: `cold clinical blue-grey grade` · `warm nostalgic amber grade` ·
  `sickly green fluorescent tint` (institutional dread) · `magenta-shifted faded film print`.
- Stock emulations: `Kodak 2383 print film emulation look` · `bleach bypass grade` ·
  `cross-processed shifted colors`.
- Skin priority rule: grades bend AROUND believable skin; if a look breaks skin, isolate it.
- Screen-time realities: dark scenes need protected midtone detail (`dark but readable,
  detail preserved in shadows`) — pure crush dies on phone screens.

## 5. Light + color per genre quick map
Horror: underlight/toplight, green-cyan sickness, darkness with readable pockets ·
Romance: soft backlit haze, golden analogous warmth · Thriller: hard sources, steel blue +
sodium · Sci-fi: single-color environments, clinical whites or neon saturation · Drama:
motivated window naturalism, filmic S-curve · Nostalgia: halation, faded warm print, gate
weave · Documentary/vérité: available light honesty, minimal grade.

## 6. Continuity & coherence (multi-shot AI work)
- Lock in the look bible: light direction per location, time-of-day, palette tokens, grade
  phrase — reuse VERBATIM across that scene's prompts.
- Sun/moon direction stays consistent within a scene (key from the same side in coverage).
- Time-of-day drift is the #1 AI continuity failure: state explicit time (`late afternoon,
  sun low from the west`) in every shot of the scene.
- Emotional relight is allowed BETWEEN scenes (that's the color arc), not within one.

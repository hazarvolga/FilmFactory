# Directing craft, translated for AI production

## Contents
1. Scene analysis  2. Blocking & coverage  3. Performance  4. Rhythm & tone  5. Visual storytelling rules
6. Genre notes  7. Review: giving notes on takes

## 1. Scene analysis (do this before any shot list)
For every scene write four lines in the shot list header (`purpose` field of the first shot):
- **Want**: what the point-of-view character wants in this scene.
- **Obstacle**: who/what is against it.
- **Turn**: what changes by the end (value shift: safe→danger, trust→doubt...). A scene without a turn is cut or merged.
- **Audience**: what the audience must know/feel leaving the scene.
Then choose the *one image* that sums up the scene; build coverage around getting that image right.

## 2. Blocking & coverage
- Decide where characters stand and move first, then where the camera goes. Draw a top-down sketch in text
  (positions, eyeline, the 180° line) in `bible/continuity.md` for each dialogue scene.
- Standard dialogue coverage: establishing wide → two-shot/OTS → singles (MCU) → close-ups for the turn →
  inserts (hands, objects) → reactions. With AI, render the wide and the reactions first: they reveal
  identity problems early and are the most reusable in the edit.
- Each AI clip should contain one action and one camera move per time slice; do not stage complex
  multi-character choreography in one clip — split into shots.
- Inserts and cutaways are cheap and hide continuity seams: plan 10–20 % extra.
- Respect the 180° rule and screen direction (left-to-right = going forward/away from home, by convention).

## 3. Performance
- AI performance is controlled by verbs and micro-actions, not adjectives. "she hesitates, lowers her eyes,
  then looks straight into the lens" beats "she is sad".
- One emotion change per shot at most. Put the turn in a close-up.
- Silence and reaction are performance: reaction shots rescue weak dialogue.
- Lip sync is the weakest point of most models: prefer off-screen lines, profiles, backs, wide shots,
  and voice-over for long speech (see film-dialogue).

## 4. Rhythm & tone
- Vary shot lengths: a run of equal-length shots feels mechanical. Accelerate toward climaxes, breathe after them.
- Contrast scales: wide after a run of close-ups resets the audience.
- Tone is consistency: palette, lens choices, camera behaviour (handheld vs locked off), sound world.
  Write the tone rules once in `bible/look.md` and `bible/sound.md`, then never break them by accident.

## 5. Visual storytelling rules
- Show, don't tell: every expository line should be tested against "could an image do this?"
- Motivate camera movement: the camera moves because a character moves, a revelation happens, or tension rises.
- Foreground layers give depth (doorframes, foliage, rain on glass) and hide AI weaknesses.
- Light tells time and mood: keep time-of-day continuous within a scene.
- Symbols and motifs: pick 1–3 recurring images (an object, a colour, a sound) and plant/pay them off.

## 6. Genre notes
- **Drama**: longer takes, eye-level, natural light, close-ups for turns.
- **Thriller/horror**: negative space, slow push-ins, off-screen sound, darkness that hides model artifacts.
- **Action**: clear geography first (wide), then fragments; keep direction of travel consistent; 1.5–3 s shots.
- **Comedy**: wider frames, timing in the edit, reaction shots.
- **Sci-fi/fantasy**: establish the rules of the world visually early; consistent design language from production-design.
- **Music-driven**: the cut follows the song (film-editor beats).

## 7. Reviewing takes (notes that a renderer can act on)
Review every take from its contact sheet (film-continuity `frames.py sheet`) and, for finalists, the whole clip.
Write notes as concrete changes to shot fields:
- identity drift → strengthen `IDENTITY:` line, switch to i2v with an approved still;
- wrong action → rewrite that beat's event with a clear verb and object;
- camera wrong → rewrite the beat's camera clause (one move only);
- artifact at clip end → trim in the edit or shorten the shot (`frames`);
- sound wrong → adjust the `audio` layers or plan replacement in post.
Approve (`status: approved`, `approved_take`) only takes that work in context of the neighbouring shots.

# Format playbooks

Numbers are working starting points for AI production, not rules. Adjust to the story and the engine.

## Contents
1. Feature film
2. Short film
3. Music video
4. Commercial / ad
5. Trailer & teaser
6. Series episode / web series
7. Documentary-style & brand film
8. Shot-count & render-budget rules of thumb

---

## 1. Feature film (70–120 min)

**Structure:** 8-sequence model (each ~10–15 min, its own mini-goal and turn) on top of three acts:
1. Status quo + inciting incident · 2. Lock-in (protagonist commits) · 3. First obstacles · 4. Midpoint
(false win/loss, stakes raise) · 5. Complications · 6. All is lost · 7. Climax build · 8. Resolution.

**Production approach for AI:**
- Write the full script first, but **produce sequence by sequence** (reels). Lock casting and look on
  sequence 1, then reuse the bible for all others. This catches identity drift early and lets editing,
  grading and rendering overlap.
- Average shot length (ASL) in contemporary features: 3–6 s; dialogue scenes 4–8 s; action 1.5–3 s.
  At ASL 4.5 s, 100 min ≈ 1,330 shots. With ~1.6 takes per shot, ~2,100 renders.
- Make a **render budget** with film-producer before pre-production ends. If it is too large: longer takes
  (fewer, richer shots), reuse of establishing shots, montage instead of coverage, voice-over over fewer images.
- Dialogue-heavy features are the hardest for AI video (lip sync, acting nuance). Favour visual storytelling,
  voice-over, over-the-shoulder and back-to-camera angles, and reaction shots; use film-dialogue for lines.
- Keep a continuity log per sequence (film-continuity) — features fail on continuity before they fail on beauty.

**Delivery:** ProRes/H.264 master, stereo mix (5.1 optional), subtitles (TR/EN), credits, AI disclosure,
license report. Festivals: check each festival's AI rules and DCP needs.

## 2. Short film (3–20 min)

- One dramatic question, one protagonist, at most 2–3 locations. 1 page ≈ 1 minute.
- Openings matter: festival programmers decide in the first 2 minutes.
- 3 min ≈ 40–60 shots; 10 min ≈ 120–200 shots.
- Ideal first AI project: proves the bible and pipeline before a feature.

## 3. Music video

The song is the master clock. Workflow:
1. Get the final master (WAV) and lyrics. `beats.py analyze song.wav --meter 4` → tempo, beats, downbeat-aligned bars, energy sections.
2. Map the song: intro / verse / pre / chorus / bridge / outro with timecodes; mark the 3–5 peak moments.
3. Choose the concept layers (often mixed): **performance** (artist/band; with AI: a performer character,
   lip sync is limited, so favour wide/side/silhouette/hands shots or real performance plates), **narrative**
   (a mini story across the song), **concept/visual** (images that embody the lyrics or sound).
4. Cut grid: verses cut every 2–4 bars (slower), choruses every 1–2 bars or on beats (faster), drops/accents on
   single beats. `beats.py plan --every N` gives shot lengths; split anything longer than the engine cap.
5. Render shots with `"audio": "natural ambience only, no dialogue, no speech, no voices, no music."` in the shot list
   (the engine's own sound is muted under the song, keep foley-like accents where they help). Final audio = the master track, untouched.
6. Edit: in `05_kurgu/edit.json` set `"klip_sesi_db": null` and add the song as `{"dosya": "06_ses/muzik/song.wav", "at": 0, "rol": "music"}`
   in `"ses"`; `beats.py snap <film> --beats beats.json --grid beat|bar` moves cuts to beats.
   If the song is composed in the studio, write it with `besteci` (one cue = the whole song) before the shot list.
7. Delivery: 16:9 for YouTube and 9:16 cut-downs (15–30 s chorus clips) for Reels/TikTok/Shorts.

Shot count: 3.5 min at ~2 s average ≈ 100–120 shots.

## 4. Commercial / ad (6, 15, 30, 60 s)

- **Hook in 0–2 s**, single message, product/brand hero shot, end card (logo, tagline, CTA, legal line).
- 15 s ≈ 5–8 shots; 30 s ≈ 10–15 shots; 60 s ≈ 18–30 shots. Make a 6 s bumper from the 15 s.
- Get from the client/user: product facts, mandatory lines, brand colours and fonts, logo files, forbidden claims.
  Never invent product claims. Real logos/packaging: composite real assets in finishing rather than asking the model to draw them
  (models garble text and logos).
- Versioning: 16:9, 9:16, 1:1, 4:5; with and without supers; language versions.
- AI disclosure and platform ad policies apply.

## 5. Trailer & teaser

- Teaser 30–60 s (mood, one question), trailer 1.5–2.5 min (three movements: world → conflict → escalation
  montage → title → button).
- Build from approved film footage; render only missing "trailer moments".
- Music and sound design drive it: risers, hits, silences before the title.

## 6. Series episode / web series

- Series bible: characters, worlds, tone, episode structure (cold open, acts, tag).
- Lock recurring sets and characters as reusable bible entries and reference stills; reuse establishing shots.
- Keep a shared `bible/` across episodes (symlink or copy) so identities never drift between episodes.

## 7. Documentary-style & brand film

- AI is used for reconstructions, illustrations, b-roll; real interviews/archive carry truth. Label
  reconstructions clearly; never fabricate real events or real people's statements.

## 8. Rules of thumb

| Format | Typical ASL | Shots per minute | Takes per shot |
|---|---|---|---|
| Feature drama | 4–6 s | 10–15 | 1.5 |
| Action sequence | 1.5–3 s | 20–40 | 2 |
| Music video | 1.5–3 s | 20–40 | 1.5 |
| Commercial | 1.5–3 s | 20–40 | 2–3 (hero shots more) |
| Short film | 3–6 s | 10–20 | 1.5 |

Render hours ≈ shots × takes × (frames per shot × measured sec/frame) / 3600. Get sec/frame from
`render.py estimate` after one real test render on the user's machine.

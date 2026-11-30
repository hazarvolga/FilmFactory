# FilmFactory

**English** | [Türkçe](README.tr.md)

[![License: Non-Commercial Evaluation](https://img.shields.io/badge/license-Non--Commercial%20Evaluation%20Only-red.svg)](LICENSE)
![Platform: macOS, Apple Silicon](https://img.shields.io/badge/platform-macOS%20%C2%B7%20Apple%20Silicon-lightgrey)
![Status: alpha](https://img.shields.io/badge/status-alpha-orange)

A local-first AI cinema studio for Apple Silicon. Describe a short film, trailer or promo; FilmFactory proposes the
story, characters, locations, objects, keyframes, music, sound effects and a first cut, shows every proposal with a
preview, and lets you approve or change each one. If you change nothing and keep pressing "approve", it still
delivers a clean, broadcast-level master.

Everything runs on your machine: planning, image, music and sound generation, editing and mastering. One pipeline
(`skills/sinema-studyo/scripts/sinema.py`) and one calm web UI (`gui/`) share the same commands.

> **Status: alpha.** Developed by one person on one machine (Apple M5 Max, 48 GB). Model quality is limited by the
> small local models it uses, and several parts are not yet verified on a clean machine (see [Limits](#limits)).
> Most documentation is in Turkish; this README and `THIRD_PARTY.md` are bilingual.

## What it does

- **Ten-step Studio UI** (Brief → Continuity → Storyboard → Music → Sound → Shoot → Dailies → Edit → Master → License).
  Every step opens with a ready proposal and a preview. Automatic decisions are labelled (`otomatik`) and any of them
  can be replaced by the director with one click.
- **Autopilot in three stops:** pre-production (brief to storyboard), production (music, shots, edit), delivery
  (master, QC, license report). You can stop and edit at any stop.
- **Continuity desk:** characters, locations, objects and times of day with generated previews, locked references and
  per-shot links. Keyframes are generated from the locked references, not from text alone.
- **Quality gates, not just prompts:** a local vision model counts people in each keyframe and retries a frame that
  duplicates a character. Objects whose realism matters (ships, vehicles, buildings, weapons, period pieces) get a
  *reality-critical* path: a licensed real source image is found on Wikimedia Commons, scored by the vision model,
  turned into a structure card, used to derive the reference, and every frame is audited against that card.
- **Sound:** music cues with several candidates and automatic QC (ACE-Step), sound effects timed to measured motion
  peaks in the picture (Stable Audio), ambience beds, a level-aware mix at -14 LUFS.
- **Style-aware editing:** editor-style presets (Murch, Schoonmaker, Menke and others) drive take selection and a
  beat-synced cut; shot-to-shot transitions are matched by frame similarity.
- **Clean masters:** 10-bit HEVC, Rec.709, no baked-in look, made for grading in DaVinci Resolve. AI upscaling is
  applied to the raw takes (Real-ESRGAN), and the cut is rebuilt at final resolution afterwards.
- **Code-made shots:** HTML Canvas and three.js scenes through [cinecode](THIRD_PARTY.md), including an architectural
  template whose vertical lines stay perfectly straight (video models tend to wobble them).
- **License and territory gate:** the MiniMax H3 video model restricts some regions; the Studio asks for the display
  territory and the license acknowledgment before any shooting step opens, and writes a license report.

## Requirements

- A Mac with Apple Silicon. 48 GB unified memory is what the project is developed on; smaller machines are untested.
- Tools: Homebrew FFmpeg (`/opt/homebrew/bin/ffmpeg`, 9+), Node (22+ for the optional cinecode frame capture; the UI build uses npm), Git.
- MLX-Serve (macOS app) running locally on `http://127.0.0.1:11234` with the models you choose (chat + vision, image,
  music, sound, speech). No model weights or third-party source are shipped in this repository.
- A Python 3.12 virtual environment at `vendor/videoturko/.venv` with NumPy and OpenCV. It comes from the separate
  `videoturko` H3 pipeline, which is **not** part of this repository (see `docs/KURULUM.md`).

## Quick start

```bash
git clone https://github.com/hazarvolga/FilmFactory.git && cd FilmFactory
export FILMFACTORY_ROOT="$PWD"
./scripts/bootstrap.sh                 # pinned third-party repos from vendor.lock (optional)
(cd gui/frontend && npm install && npm run build)
./gui/start.sh                         # then open http://127.0.0.1:8742
```

Command line, same pipeline the UI uses:

```bash
PY=vendor/videoturko/.venv/bin/python
$PY skills/sinema-studyo/scripts/sinema.py doctor                 # check the setup
$PY skills/sinema-studyo/scripts/sinema.py baslat my-film --baslik "My Film"
$PY skills/sinema-studyo/scripts/sinema.py oto baslat Filmler/my-film --durak 1
```

Film folders (`Filmler/<slug>/`) are your work and are deliberately not versioned.

## Repository layout

```
skills/sinema-studyo/   the pipeline: sinema.py, tests, references (lessons learned: references/ogrenilenler.md)
gui/backend/            FastAPI service (http://127.0.0.1:8742)
gui/frontend/           React + TypeScript + Vite UI
docs/                   install guide, license matrix, architecture, design specs (docs/superpowers/specs)
scripts/                bootstrap, skill sync, helpers
vendor.lock             pinned third-party repositories (downloaded, never committed)
```

## Tests

```bash
vendor/videoturko/.venv/bin/python -m pytest gui/backend/tests skills/sinema-studyo/tests -q   # unit + integration
vendor/videoturko/.venv/bin/python skills/sinema-studyo/tests/smoke.py                          # smoke checks, no GPU
(cd gui/frontend && npm test && npx tsc -b && npm run build)   # UI component tests (vitest)
```

## Limits

- Small local models cannot guarantee historical or engineering accuracy. The reality-critical path says "resembles
  the source and matches the card", not "is correct". For exact geometry the plan is measured 3D models.
- Not yet verified on a clean machine; the bootstrap and install guide may need fixes.
- Some automatic quality checks (vision scoring, structure-card audit) rely on a 4B-class vision model and their
  thresholds are first estimates.
- The project owner's workflow and rules live in `CLAUDE.md` and `AGENTS.md`; they are written for AI coding agents.

## Network and privacy

Everything is local by default. The network is used only for: `scripts/bootstrap.sh` (git clones of pinned
repositories), the Wikimedia Commons lookup for reality-critical objects (the object search query only; no film
title, brief or personal data leaves your machine), and an optional Google text-to-speech provider if you configure it.

## Licenses

FilmFactory's own code is licensed under a [Non-Commercial Evaluation & Testing License (All Rights Reserved)](LICENSE): developers may run it locally for personal testing and evaluation only; commercial use and redistribution are strictly prohibited without written permission. Third-party tools and models keep their own licenses: see
[THIRD_PARTY.md](THIRD_PARTY.md) and [docs/LISANS-MATRISI.md](docs/LISANS-MATRISI.md). Models are downloaded by you
under their own terms; check commercial terms before paid work. Noncommercial-only tools are not accepted
(see [CONTRIBUTING.md](CONTRIBUTING.md)).

The previous HyperFrames-based tool chest README is kept as [docs/ARAC-CANTASI.md](docs/ARAC-CANTASI.md).

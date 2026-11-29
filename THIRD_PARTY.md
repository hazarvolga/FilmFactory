# Third-party software and models / Üçüncü taraf yazılım ve modeller

FilmFactory's own code is MIT (see `LICENSE`). This repository does **not** contain third-party source or model
weights. `scripts/bootstrap.sh` downloads the repositories listed in `vendor.lock` (pinned commits) into `vendor/`
on your machine; each keeps its own license. Decisions per tool: `docs/LISANS-MATRISI.md`, `ARAC-CANTASI-LISANS-ANALIZI.md`.

FilmFactory'nin kendi kodu MIT'tir. Üçüncü taraf kaynak ve model ağırlıkları bu depoda **yoktur**; her biri kendi
lisansıyla sizin makinenize inen ayrı bileşendir.

| Component | License | Note |
|---|---|---|
| ComfyUI | GPL-3.0 | Optional, separate install; not linked into FilmFactory code. |
| HyperFrames, huashu-motion, others in `vendor.lock` | see each repo | Pinned in `vendor.lock`. |
| MiniMax H3 model weights | MiniMax H3 Community License V.4 | Not redistributed. You accept the license yourself; usage in EU, UK, South Korea and the USA is restricted by that license (the Studio enforces a territory gate). |
| Qwen-Image-Edit, FLUX, ACE-Step, Kokoro, Chatterbox and other models | each model's own license | Downloaded by you; check commercial terms before paid work. |
| PolyForm Noncommercial tools (anything2explainer, onetake) | PolyForm NC 1.0 | **Not used.** Listed so nobody adds them by mistake. |
| Remotion | Remotion License | Free for individuals and teams of up to 3; larger companies need a license. |
| rife-ncnn-vulkan | MIT | Optional prebuilt binary and RIFE models from the author's GitHub release, unpacked by you into `vendor/videoturko/tools/rife/`; used by `sinema.py bitir interp`. Not redistributed. Without it frame interpolation falls back to ffmpeg `minterpolate`. |
| PySceneDetect (`scenedetect`) | BSD-3-Clause | Optional Python package (`pip install scenedetect`) used by `sinema.py kare split` to find cuts in an uploaded external clip. |
| pysubs2 | MIT | Optional Python package (`pip install pysubs2`) used by `sinema.py dublaj srt --kelime` to write the word-highlighted `.ass` sidecar; without it only the `.srt` is written. |
| Space Grotesk, IBM Plex Mono (fonts) | SIL Open Font License 1.1 | Bundled unmodified in `skills/sinema-studyo/templates/fonts/` with their `OFL.txt` files (from the Google Fonts repository); embedded into the generated HTML by `sinema.py kod --yazi` for kinetic title overlays. "Plex" is a Reserved Font Name of IBM Corp. |
| cinecode (`capture.mjs`) | MIT | Optional external HTML Canvas 2D frame-capture script (`~/.claude/skills/cinecode/scripts/capture.mjs` or `CINECODE_CAPTURE`) invoked by `sinema.py kod`; not copied or bundled into FilmFactory. |

`vendor/videoturko` (the Apple Silicon H3 pipeline) is a separate project and is not part of this repository.
See `docs/KURULUM.md` for how to set it up and which license notices apply.

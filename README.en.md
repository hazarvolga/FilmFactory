# FilmFactory

Local-first AI cinema studio for Apple Silicon: plan a short film or trailer, generate keyframes, music and
sound, shoot with local video models, edit and master (-14 LUFS, clean 4K for grading), all from one pipeline
(`skills/sinema-studyo/scripts/sinema.py`) and a calm web UI (`gui/`).

- **Studio UI:** `gui/start.sh` then open http://127.0.0.1:8742. Ten numbered steps from Brief to License.
- **Pipeline skill:** `skills/sinema-studyo/` (MIT). Works with Claude Code, Codex, Gemini and OpenCode skill folders
  (`scripts/skills-sync.sh`).
- **Bring your own models:** no weights or third-party source are shipped. `scripts/bootstrap.sh` fetches pinned
  third-party repos; models are downloaded by you under their own licenses (see `THIRD_PARTY.md`).
- **Territory gate:** the MiniMax H3 license restricts some regions; the Studio asks for the display territory and
  the license acknowledgment before any shooting step opens.

Docs are mostly in Turkish: start with `README.md` and `docs/KURULUM.md`. Contributions welcome (`CONTRIBUTING.md`).

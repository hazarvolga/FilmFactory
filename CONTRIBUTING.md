# Contributing / Katkı

Thanks for helping. Short rules:

1. **One pipeline.** Film work goes through `skills/sinema-studyo/scripts/sinema.py` (see `CLAUDE.md`). Do not add
   one-off scripts that bypass it.
2. **No secrets, no personal data, no media.** Never commit `.env`, tokens, absolute home paths, film folders
   (`Filmler/`), renders, or model weights. `.gitignore` is an allow-list on purpose: new top-level files need an
   explicit `!` line.
3. **Tests first.** Skill: `vendor/videoturko/.venv/bin/python -m pytest skills/sinema-studyo/tests -q` and
   `skills/sinema-studyo/tests/smoke.py`. GUI backend: `python -m pytest gui/backend/tests -q`. GUI frontend:
   `cd gui/frontend && npm install && npm test && npm run build` (vitest + Testing Library; UI hataları için regresyon testi ekleyin).
4. **Licenses.** Before adding a tool or model, add it to `docs/LISANS-MATRISI.md` and `THIRD_PARTY.md`.
   Noncommercial-only tools are not accepted.
5. **Commit style.** `type: description` (feat, fix, refactor, docs, test, chore).

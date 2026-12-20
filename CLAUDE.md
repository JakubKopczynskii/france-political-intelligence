# CLAUDE.md

Read `docs/ENGINEERING_HANDOFF.md` first: architecture, models, known issues (ranked) and roadmap (ranked by utility and shareability).

- Run: `bash start.sh`. Tests: `cd backend && python3 -m pytest -q`. Frontend checks: `cd frontend && npx tsc --noEmit && npx next lint`.
- Secrets only in `backend/.env`. Never stage `.env`, the root `data/` folder (local DB, caches) or `rough_notes*`; `frontend/public/data/` (published, derived data) is meant to be committed. Scan `git diff --cached` for `ghp_|gsk_|sk-` before committing.
- Portfolio holdings must never be sent to any external service.
- CAC 40 constituents come only from `backend/cac40.py`.
- `political_scenarios.prior_probability` is immutable; only the daily job persists blended probabilities.
- To check UI without clicking: `/france/scenarios?tab=heatmap&method=historical` (also `replay`, `history`, `sentiment`).
- Meridian engine: `cd backend && python -m meridian.publish` writes `frontend/public/data/`. `forecasts/*.jsonl` is append-only: never edit or delete lines (CI checks). Static site: `cd frontend && npm run build:static`.
- Yahoo series are `derived_only`: never publish their levels.
- Company coverage (NVDA, AAPL, MBG.DE): research lives in `research/company_*.yaml`, `research/companies/*.yaml`, `research/bigcycle.yaml`; every event needs at least two sources and an entry in `company_event_meta.yaml` (tests enforce this). `company_event_candidates.yaml` is unverified and must never feed a statistic. Count independent clusters (`events_meta.effective_n`), not observations. Do not claim a company model is validated: `forecast_validation.promotion_status` decides, and none passes. Company event-study estimates are not registered in `forecasts/`; only next-news forecasts are (see below). Details: `docs/PHASE2_AUDIT.md`, `docs/NEWS_METHODOLOGY.md`.
- Static build on Windows: `NEXT_PUBLIC_DATA_MODE=static npx next build` (the npm script uses Unix env syntax). Do not run `next dev` with that variable set.
- News Evolution (next-news forecasts): `forecasts/news_predictions.jsonl` is an append-only hash-chained ledger like `registry.jsonl`; never edit or delete lines. Forecast the *reporting* of a catalogued development, not the underlying event or price. Fewer than 5 independent triggers means no estimate. Tests use synthetic fixtures only; set `MERIDIAN_LEDGER_FILE` to a scratch path for dry runs so real predictions are not created. Details: `docs/NEWS_EVOLUTION.md`.

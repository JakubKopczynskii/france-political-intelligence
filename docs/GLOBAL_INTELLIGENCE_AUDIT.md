# Phase 0 — Repository Audit

Audited 2026-12-12 at commit `e547963` (branch `main`). Every finding below was checked against the code or by running it. Nothing was assumed from the older docs.

Working name for the new product in all Phase 1 documents: **Project Meridian** (internal placeholder, not a brand decision).

---

## 1. Summary for the owner

The codebase is **small, clean and in good health**: about 6,000 lines of Python and TypeScript, every test passes, the frontend type-checks and lints cleanly, and no secrets are in the Git history. It does one thing well: it models the 2027 French presidential election and connects it to real CAC 40 stock reactions from past French political shocks.

That "real historical reaction" idea is exactly the core of the new product, so the right move is to **evolve, not rewrite**. About 60% of the backend can be reused directly or generalised.

What it is *not* yet:
- It is France-only, election-only, and runs only on your own computer.
- Two of its numbers would not survive public scrutiny today: the 92% win probability (polling error is assumed, not calibrated) and the 4-scenario "blend" (40% of it is a fixed guess, 10% comes from Reddit and Google Trends).
- It has no forecast record-keeping. A `forecasts` table exists but nothing writes to it.
- It has no historical knowledge base beyond 8 French market episodes from 2017–2025.
- On a fresh install the historical model silently fails, because a required library (`yfinance`) is missing from the dependency list.

---

## 2. Test and build status (before any change)

| Check | Command | Result |
|---|---|---|
| Backend tests | `cd backend && python3 -m pytest -q` | **55 passed**, 0 failed (4 harmless deprecation warnings) |
| Type check | `cd frontend && npx tsc --noEmit` | **Pass** |
| Lint | `cd frontend && npx next lint` (the `lint` script in `package.json`) | **Pass**, no warnings |
| Production build | `cd frontend && npx next build` | **Pass**. All 10 routes are pre-rendered static pages that fetch data in the browser. This matters for free static hosting (section 7). |
| Backend start-up | `uvicorn main:app` | Starts, creates the DB, seeds demo data, serves every endpoint tested. External jobs fail gracefully (see below). |
| `bash start.sh` | not run to completion | It launches two long-running dev servers. Each half was started separately instead. |

Environment notes, so these results can be reproduced:
- Python 3.13, Node 22. On this machine `pip3 install -r backend/requirements.txt` failed into the system Python (a Debian `setuptools` quirk building `sgmllib3k`, which `feedparser` needs). It installed cleanly inside a virtual environment. **Recommend documenting `python3 -m venv .venv` in the README.**
- This audit ran in a sandbox whose network blocks Wikipedia, Yahoo, the ECB, RSS publishers, Reddit and Google Trends. **No external data source could be verified live from here.** The jobs logged their failures and the API kept serving, which is the correct behaviour.

---

## 3. What works today

| Area | Status | Evidence |
|---|---|---|
| Presidential poll parser and Monte Carlo (`services/presidential.py`) | Works; tested with fixtures | 4 dedicated tests; handles row/col spans and runoff aliases |
| Historical event study (`services/historical.py`) | Sound method: β-adjusted abnormal returns vs DAX, β from 250 pre-event days | Code reviewed. Needs `yfinance`, which is **not** in `requirements.txt` |
| Market stress gauge (`services/market_risk.py`) | Works when online: percentile ranks from ECB yields and Yahoo proxies | Code reviewed |
| Job scheduler and fetch log (`services/jobs.py`, `cache_guard.py`) | Works; failed jobs are retried, successful ones run once a day | Observed at start-up |
| Probability snapshots and revision audit log | Works (daily snapshot rows plus `probability_revision`) | Code reviewed |
| RSS parsing, fingerprint dedup, keyword topic tags | Works; 164 lines of tests | `test_rss_ingestion.py` |
| Portfolio CSV import, exposure, Monte Carlo VaR | Works locally | Tests in `test_scenario_engine.py` |
| Optional Groq AI extraction, with keyword fallback | Works without a key (fallback path observed) | Start-up log: "AI extraction skipped — GROQ_API_KEY not set" |
| Frontend: 10 pages, consistent dark design tokens | Works; builds statically | Build output |
| Local MCP server (`mcp_server.py`) | Read-only wrapper over the local API | Code reviewed |

## 4. What is incomplete or broken

| # | Finding | Severity | Where |
|---|---|---|---|
| 1 | **`yfinance` missing from `requirements.txt`.** Fresh installs lose prices, covariance, the historical analog model and the stress gauge. The failures are only printed to the log. | High | `backend/requirements.txt` |
| 2 | **News is never ingested automatically.** There is no RSS job in the scheduler; ingestion only happens on `POST /api/news/refresh`. A fresh install shows the 5 synthetic demo articles. | High | `services/jobs.py` |
| 3 | **One configured feed is dead.** `feeds.reuters.com` was discontinued by Reuters in 2020. The other feeds (Le Monde, ECB, gouvernement.fr, Les Echos) could not be checked from this sandbox. | Medium | `seed_data.py:48-52` |
| 4 | **The `forecasts` table is unused.** There is no prediction registry, resolution or scoring. Snapshots exist, but only as daily JSON blobs that can be overwritten. | High for the new product | `models.py:271` |
| 5 | The win probability (92%) uses an **assumed polling error** with independent candidate errors. It is likely overconfident (handoff issue #3). It must not enter a public scored record until it is backtested on 2017/2022. | High (credibility) | `presidential.simulate` |
| 6 | The 4-scenario probability blend is **not a defensible forecast**: 40% fixed analyst prior, 10% Reddit/Trends, arbitrary weights, plus a "hung parliament" bucket that is not a presidential outcome. | High (credibility) | `probability_engine.py` |
| 7 | The factor model uses **hard-coded sector sensitivities** (`_SECTOR_SENSITIVITIES`). They are labelled illustrative, but they are guesses, not estimates. | Medium | `scenario_engine.py:54` |
| 8 | Stale configuration. `.env.example` says the default Groq model is the retired `llama-3.1-8b-instant`. `start.sh` copies `.env.example` to the *root* `.env`, while secrets are documented to live in `backend/.env`. The methodology endpoint hard-codes `data_cutoff: 2024-11-08`. | Low | `.env.example`, `start.sh`, `routers/methodology.py:26` |
| 9 | Not mobile-responsive (fixed 200 px sidebar, wide tables). | High for a public launch | `components/layout/Sidebar.tsx` |
| 10 | Schema migrations are hand-written `ALTER TABLE` statements on start-up. That is fine now and fragile later. | Low | `main.py:_migrate_db` |
| 11 | `scenarios/page.tsx` is 986 lines. There are no frontend tests and no API integration tests. | Medium | frontend |
| 12 | The Polymarket fetcher finds no markets. Reddit and Trends are weak signals, and they are blocked or rate-limited in many hosting environments. | Low | `probability_fetcher.py` |

## 5. Data sources: status and licensing risk

| Source | Used for | Live check | Licence / terms concern |
|---|---|---|---|
| fr.wikipedia.org poll tables | Presidential polls | Not reachable from sandbox | CC BY-SA 4.0. Fine with attribution; derived poll tables should credit Wikipedia and the pollsters. |
| Yahoo Finance via `yfinance` | Prices, episodes, gauge | Not reachable; library not installed | **Material risk for a public site.** `yfinance` is an unofficial scraper. Yahoo's terms restrict redistribution of its data. Acceptable for local research; for public pages, publish only derived statistics (returns, percentiles) or switch sources (Architecture §6). |
| ECB Data Portal | OAT/Bund 10y yields | Not reachable | Reuse permitted with source attribution. Good public source. |
| RSS (Le Monde, Les Echos, ECB, gouvernement.fr, Reuters) | News | Not reachable; Reuters dead | Publisher RSS is typically licensed for personal, non-commercial reading. Showing headline + link + source is the conservative norm. **Republishing summaries or snippets on a public site needs a per-publisher terms check.** |
| Groq (optional) | AI summaries | Not configured | Free tier, needs a key. Sends article titles and snippets only. Keep it optional. |
| Reddit, Google Trends | Minor signals | Blocked | Reddit's API terms changed in 2023. `pytrends` is unofficial. Recommend dropping both from any published forecast. |

## 6. Security and privacy

- **No secrets in Git**: all 4 commits scanned for `gsk_`, `ghp_`, `sk-` patterns and for `.env`/`.db` files; none found. The repository is **public**.
- `.gitignore` correctly covers `.env`, `data/`, `*.db` and `rough_notes*`.
- No `dangerouslySetInnerHTML` in the frontend. RSS HTML is stripped server-side with a regex. This is acceptable because React escapes the output, but a public build should also validate URLs (only allow `https:` links).
- `POST /api/portfolio/import` writes uploaded holdings to the database. **It must not exist on any public server.** The static-first plan removes the server entirely, and portfolio analysis moves into the browser.
- CORS is restricted to localhost, which is correct for local use.

## 7. Deployment constraints found

- All frontend pages already pre-render as static shells and fetch JSON in the browser. **A static export is a small change, not a rewrite.** One blocker: `next.config.mjs` uses `rewrites()`, which static export does not support. Pages call `NEXT_PUBLIC_API_URL` directly, so the rewrite can be dropped.
- All heavy work (scraping, Monte Carlo, event studies) is batch work that runs at most daily. This suits scheduled GitHub Actions that publish JSON files, with no always-on server.

## 8. What to reuse, refactor or replace

| Keep as-is | Generalise | Replace or retire |
|---|---|---|
| `presidential.py` (after calibration fix) · `cac40.py` · `cache_guard` / `DataFetchLog` · `store.py` · RSS parsing and fingerprinting · design tokens · Monte Carlo VaR | `historical.py` event study → a generic multi-asset, multi-region event-study engine · `market_risk.py` percentile gauge → per-region stress gauges · `Source`/`Feed`/`Article`/`Event` → global news pipeline with clustering · `ai_adapter`/`groq_extractor` → provider interface · Sidebar → responsive navigation | Unused `Forecast` table → append-only forecast registry · 4-bucket blend as a *published* forecast → research-only view · Reddit/Trends signals · hard-coded sector sensitivities → estimated betas (or clearly labelled) · dead Reuters feed |

## 9. Highest-value priorities (input to the roadmap)

1. Fix the silent failures (`yfinance` dependency, scheduled RSS job, dead feed). Small effort, high reliability gain.
2. Forecast registry with immutable snapshots. This is the credibility backbone, and every other section feeds it.
3. Static-first publishing pipeline (Actions → JSON → GitHub Pages). This is what makes it a public product at £0.
4. Historical case-study knowledge base and mechanism-based matching. This is the central differentiator.
5. Calibrate the French presidential model before the April 2027 vote. It is the platform's first high-profile forecast that resolves.

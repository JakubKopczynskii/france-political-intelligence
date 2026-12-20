# Meridian — global economic intelligence

**What is happening in the world economy, what history suggests, and how confident anyone should be.**

An independent research tool that links today's economic events to the mechanisms behind them, to comparable episodes from antiquity to 2022, to scenarios and their estimated market impact, and to a public, scored record of probabilistic forecasts.

> Research and educational tool. Not investment advice. Runs on free, public data at £0 cost. The original France 2027 election × CAC 40 module is kept intact under `/france`.

| Area | What it shows |
|---|---|
| **Today's Intelligence** | Items from official central-bank and government feeds (ECB, Bank of England, Federal Reserve, HM Treasury, UK Department for Business and Trade, US Treasury OFAC), grouped by event, classified by category and region, ranked by a transparent significance formula and linked to themes. |
| **Themes** | Six lasting situations (UK fiscal and gilts, euro spreads and France, US tariffs, US inflation and the Fed, China property and deflation, Middle East energy), each in three layers: *At a glance*, *Investor view*, *Research view*. |
| **Historical Echoes** | 17 structured cases from Roman debasement to COVID-19, each with 15 sections, evidence levels and citations. Matched to themes on shared economic mechanisms, with the differences that limit each match. Dates support BCE and uncertain precision. |
| **Economic Scenarios** | Upside, central and downside paths per theme. Every step is tagged *observed*, *historical* or *assumption*. Likelihood in words, not invented numbers. |
| **Market Impact** | Two independent methods per theme: an event study of past episodes and a factor model of measured sensitivities, with an explicit agree / disagree / inconclusive cross-check. A market board of 25 series. |
| **Probability Radar** | Forecasts with method, baseline, inputs, drivers, evidence for and against, and what would change them. Tiers: A model, B reference class, C market comparator, D qualitative (no number). |
| **Prediction Tracker** | Append-only, hash-chained forecast registry in `forecasts/`. Brier score, log loss and calibration against baselines; a warning until 30 forecasts have resolved. |
| **Company Brief** (`/coverage`) | For NVIDIA, Apple and Mercedes-Benz: a one-paragraph situation, news tone kept separate from expected financial direction, news flow, observed market reaction against the benchmark, and the three stories that matter (repeats removed). |
| **News Evolution** (`/news-evolution`) | What kind of news history says tends to be *reported* next after a story, as separate probability bars with intervals and an evidence grade, plus a branching first-development scenario set. Every forecast is written to a permanent ledger, `forecasts/news_predictions.jsonl`. |
| **Backtest** (`/news-evolution/backtest`) | Two tests kept apart: the news-sequence backtest and the stock-reaction backtest, plus the live track record. Counts rows, unique events and independent clusters separately; labelled insufficient data until enough independent evidence exists. |

---

## Screenshots

Taken from the static build of the current data (20 Dec 2026).

**Company Brief** — situation, tone vs financial direction, three things to know, and what may be reported next.

![Company Brief for NVIDIA](docs/images/brief-nvda.png)

**Story page** — executive brief first, then forecasts, the news, the mechanism and the stock-reaction evidence.

![Story page: Lutnick grilled in US Senate over Nvidia scandal](docs/images/story-lutnick.png)

**News Evolution** — current situation, open forecasts, evolution map and the prediction track record.

![News Evolution](docs/images/news-evolution.png)

**Backtest** — what the sequence backtest does and does not show. Its 280 rows come from only 5 independent clusters, so it is marked insufficient data, not validated.

![Backtest](docs/images/backtest.png)

**Home** — today's official-source intelligence, open forecasts, themes and key prices.

![Home](docs/images/home.png)

---

## Quick start

Requires Python 3.10+ and Node.js 18+.

```bash
git clone https://github.com/JakubKopczynskii/france-political-intelligence.git
cd france-political-intelligence
python3 -m venv .venv && . .venv/bin/activate
pip install -r backend/requirements.txt
cd frontend && npm install && cd ..
```

### 1. Build the data

```bash
cd backend && python -m meridian.publish
```

This fetches the official series and feeds, runs the models, appends any new forecast snapshots to `forecasts/registry.jsonl`, resolves due forecasts and writes static JSON to `frontend/public/data/`. It also snapshots the France module's API (demo portfolio only, headlines only) so that module works on a static site. A full run takes about 4 minutes.

Useful flags: `--offline` (rebuild from cached downloads only), `--no-forecast-update` (never touch the registry), `--no-france`, `--no-gdelt`.

### 2. Run the site

```bash
bash start.sh
```

Open **http://localhost:3000**. The Meridian pages read the published JSON; the France module talks to the local FastAPI backend (API docs at http://localhost:8000/docs), including portfolio upload and stress tests.

### 3. Build the public, read-only site

```bash
cd frontend && npm run build:static
```

Writes a plain static site to `frontend/out/` with no server and no running costs. In this mode the France module reads the JSON snapshots, and anything that writes data (portfolio upload, stress tests, feed refresh) is disabled with a message. For a GitHub Pages project site set `NEXT_PUBLIC_BASE_PATH=/france-political-intelligence`. A ready-made scheduled update and deploy workflow is in [`docs/deploy/`](docs/deploy/README.md); it is **not enabled** until the owner approves.

### Tests and checks

```bash
cd backend && python -m pytest -q
cd backend && python scripts/check_registry.py origin/main
cd backend && python scripts/scan_secrets.py --staged
cd frontend && npx tsc --noEmit && npx next lint
```

CI (`.github/workflows/ci.yml`) runs all of these plus the static build on every pull request.

### Optional: AI news extraction (France module only)

Create `backend/.env`:

```bash
GROQ_API_KEY=your_key_here
# GROQ_MODEL=openai/gpt-oss-20b   # default
```

`.env` files are gitignored. Nothing in Meridian needs a key.

---

## Data sources

Every source, its licence, terms status and redistribution rule is in [`research/sources/data_sources.yaml`](research/sources/data_sources.yaml) and shown on the site's *Data sources* page.

| Source | Used for | Published as |
|---|---|---|
| Federal Reserve H.15 | US Treasury yields | Values |
| Bank of England IADB | Gilt yields, Bank Rate | Values |
| ECB Data Portal | Euro yields, FX, euro-area HICP | Values |
| ONS | UK CPI | Values |
| US EIA | Brent spot | Values |
| Yahoo Finance (yfinance, unofficial) | Equity indices, an equal-weight S&P 500 ETF, gold, prices of NVDA, AAPL and MBG.DE | Changes and indexed paths only, never levels |
| Official RSS/Atom feeds | Today's Intelligence | Headline, link and official summary |
| GDELT (optional) | Discovery of publisher coverage | Headline and link only |

No paywalled content is collected, nothing is sent to external services beyond the requests needed to download public data, and private portfolio holdings never leave the machine (only the built-in demo portfolio is published).

---

## How it is built

- `backend/meridian/`: the engine. `series.py` (data providers with polite caching), `news.py`, `research.py` (knowledge base, validation, matching), `markets.py` (board, event study, factor model), `forecasting.py` (models, resolution, scoring), `registry.py` (append-only hash chain), `publish.py` (static JSON).
- News Evolution (`/news-evolution`): `newsseq.py`, `newsclass.py` (classification and the brief-v1 financial-tilt rules), `nextnews.py`, `ledger.py`, `outcomes.py`, `prediction_eval.py`. Forecasts are about a development being *reported*, never about price. Fewer than 5 independent triggers gives no estimate. See `docs/NEWS_EVOLUTION.md`.
- Company coverage (NVDA, AAPL, MBG.DE, `/coverage`): `equity.py` (event studies, baselines, factor models), `events_meta.py` (event metadata, independence clusters, effective sample size), `similarity.py` (analogue scoring), `coverage.py` (relevance, importance, impact tiers), `forecast_validation.py` (walk-forward tests and promotion thresholds), `dataquality.py`, `bigcycle.py`, `sessions.py`. See `docs/NEWS_METHODOLOGY.md` and `docs/PHASE2_AUDIT.md`. No company model is validated; every number is labelled experimental or descriptive.
- `research/`: content as code. Mechanisms, attributes, cases, themes, bibliography and source register in YAML, validated by tests.
- `forecasts/`: the public forecast registry. Lines are only ever appended.
- `frontend/`: Next.js 14. Meridian pages are rendered from the published JSON at build time.
- `docs/GLOBAL_INTELLIGENCE_*.md`: audit, product spec, architecture and roadmap.

## Limitations

- Historical case write-ups and theme analysis are AI-assisted drafts; their citations have not yet been independently checked. Every page says so.
- News comes only from official feeds; commercial news coverage is limited to optional headline discovery (GDELT, often rate-limited).
- The US recession model does not beat its base-rate baseline in backtests and is labelled experimental. Other forecasts are simple reference-class or random-walk baselines with wide uncertainty.
- Market estimates use linear sensitivities from the last ten years and a handful of past episodes; crises are non-linear.
- Some sources' terms are still marked “to verify”. Euro-area HICP from the ECB currently lags (last observation December 2025) and is marked stale.
- Without the scheduled workflow, the public data only changes when someone runs the publisher. The site shows a banner when data is older than 36 hours.

---

## France 2027 module

**What happens to French stocks if Le Pen, Philippe, Glucksmann or Mélenchon wins in 2027?**

This app turns every published French presidential poll into win probabilities, then estimates how each of the 40 CAC 40 companies (and your own portfolio) would move under each outcome. The estimates come from how those same stocks actually reacted to past French political shocks.

> Research tool. Not investment advice. Runs locally; portfolio data never leaves your machine.

![Election 2027 page](docs/images/election-2027.jpg)

---

### What it does

| Feature | How it works |
|---|---|
| **Presidential 2027 simulation** | Parses every first-round and head-to-head poll on the French Wikipedia poll list, then runs 20,000 two-round Monte Carlo simulations with polling error that widens with time to the vote. Outputs P(reach runoff), P(win), likely runoffs and win odds by political bloc. |
| **Historical calibration** | Event study of 8 real shocks (2017 and 2022 presidentials, June 2024 dissolution, 2024 legislatives, Barnier, Bayrou and Lecornu government collapses). Each stock's move is measured against the DAX (β-adjusted) so global market noise is removed. |
| **Two impact models, side by side** | *Factor model*: sector sensitivities × macro shocks, scaled by each company's French/European/global revenue mix. *Historical analog*: what actually happened in comparable episodes. They often disagree, which is the useful part. |
| **Replay past shocks** | CAC 40 tile map of how every stock moved in each episode, e.g. June 2024: CAC −6.2%, Société Générale −14.9%, BNP −12%. |
| **What markets are pricing** | Stress gauge from the OAT–Bund 10y spread (ECB), CAC 40 vs DAX and French vs European banks, benchmarked against the June 2024 dissolution. |
| **Portfolio election exposure** | Upload a CSV and see your P&L under each scenario, the poll-weighted expectation and your biggest drags. Computed locally. |
| **News intelligence** | RSS feeds from French and international press, ranked by importance, with an AI one-line summary and scenario signal per article (Groq). |
| **Scenario probabilities** | 40% fixed analyst prior + 35% poll simulation + 15% news + 5% Reddit + 5% Google Trends, refreshed daily with a full audit log and history chart. |

| | |
|---|---|
| ![Impact heatmap](docs/images/impact-heatmap.jpg) | ![Replay June 2024](docs/images/replay-june-2024.jpg) |
| ![Portfolio exposure](docs/images/portfolio-exposure.jpg) | ![Probability history](docs/images/probability-history.jpg) |

---

### France module: data sources and what leaves your machine

| Source | Used for | Sent out |
|---|---|---|
| Wikipedia (fr) poll list | Presidential simulation | Nothing (page download only) |
| Yahoo Finance (yfinance) | Prices, historical episodes, stress gauge | Ticker symbols |
| ECB Data Portal | French and German 10y yields | Series identifiers |
| RSS feeds | News | Nothing |
| Groq (optional) | Article summaries and signals | Article title and snippet only |
| Reddit, Google Trends | Minor sentiment signals | Search keywords |

Portfolio holdings are never sent to any external service.

---

### France module limitations

- Poll-based, not a calibrated forecast: polling error is an explicit assumption, and candidacy uncertainty only enters through which line-ups pollsters test.
- Historical analogs assume markets react as they did in 2017–2025. Episode choice and scaling are analyst judgements, shown in the app.
- Index weights and revenue geography are approximate (2023–24 data).
- Local, single-user MVP: no authentication, SQLite.

## Stack

Python · pandas/numpy/scipy · httpx · feedparser · PyYAML · FastAPI · SQLAlchemy · SQLite · yfinance · Next.js 14 · React 18 · TypeScript · Tailwind · Recharts

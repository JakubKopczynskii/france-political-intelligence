# Company intelligence (NVDA, AAPL, MBG.DE): audit, design and limits

Scope: three companies only. Everything here reuses the existing Meridian engine (`backend/meridian/`); there is no second news or forecasting framework.

## 1. Audit of the existing system

| Area | Reused as is | Modified / extended | Missing before this work |
|---|---|---|---|
| News ingest, clustering, scoring | `news.py` (RSS, GDELT, dedupe, cluster) | publisher feeds, snippets (never published) | company relevance, importance score |
| Story analysis | `story_analysis.py` (local Qwen, keyword rules) | none | company exposure logic |
| Market series | `series.py`, `markets.py` event study / OLS | 7 new series (NVDA, AAPL, MBG.DE, NDX, SOX, EXV5, VIX) | company event library, baselines |
| Forecast registry | `forecasts/*.jsonl` append-only | untouched | no company forecast is registered |
| Publishing | `publish.py` | new `coverage` step writes `coverage/*.json` | |
| UI | Meridian layout, `ui.tsx`, recharts | `/coverage`, `/coverage/story`, `/coverage/[ticker]`, `/coverage/validation` | |

## 2. What was built

- `research/companies/*.yaml`: exposure profiles with sourced evidence (status `verified_primary`, `verified_secondary`, `to_verify`), evidence against, and what is missing.
- `research/company_channels.yaml`: 14 transmission channels. `research/company_events.yaml`: 16 verified events (only date, timing and facts are recorded; **reactions are always computed**, never typed).
- `research/company_scenarios.yaml`: qualitative scenario templates. No probabilities. AI-assisted drafts.
- `backend/meridian/equity.py`: event studies, market model, baselines (block bootstrap), factor models, Bayesian update, tiers, backtests.
- `backend/meridian/coverage.py`: relevance gating, importance score, analogue matching, impact per horizon.

### Event-study conventions
Adjusted closes. Event day = first trading day on which the news was tradable; after-close news moves to the next trading day only when the event date is a trading day; weekends and holidays roll forward. Base = previous close. Abnormal = stock − β × benchmark, β from OLS on the 250 trading days ending 10 days before the base (no look-ahead). Windows: day 0, +1, +2, +3, +5 trading days; 7, 14, 30, 60, 90, 180, 365 calendar days.

### Tiers
- **A**: validated out of sample. Never awarded; no model qualifies.
- **B**: at least 8 independent events (distinct event ids) in the company's own or the pooled reference class; short and medium horizons only.
- **C**: unconditional baseline (how the stock usually moves). Always the case at 180 to 365 days.
- **D**: descriptive history only.

## 3. Findings that matter

- With 16 events and 19 observations, almost no (company, channel) class reaches 8 independent events. Most impact panels are Tier D plus the Tier C baseline. That is deliberate.
- Reference-class backtest: 4 predictions per horizon, verdict `insufficient_sample`. No claim of skill.
- Baseline backtest: beats a zero-return guess on pinball loss and MAE nearly everywhere; 90% interval coverage is about 0.87 to 0.97 for AAPL and MBG.DE, but NVDA under-covers at long horizons (0.81 at 180 days, 0.70 at 365 days). Shown on the validation page.
- Factor models: AAPL R² 0.55, NVDA 0.54, MBG.DE 0.87 (the European autos ETF absorbs the market, DAX is unstable). Experimental.
- NVDA +31.5% on 2026-11-23 was checked against several reports (board reinstated Jensen Huang as CEO) and is real, not a data error. The S&P 500 contains NVDA and AAPL, which slightly understates abnormal moves.

## 4. Data providers

| Source | Use | Limit |
|---|---|---|
| Yahoo Finance via yfinance | adjusted prices, benchmarks, VIX, FX | unofficial; terms restrict redistribution, so series are `derived_only` and only returns and indexed paths (100 at base) are published, never price levels |
| Company newsrooms (NVIDIA, Apple RSS) | primary news | Mercedes-Benz has no reachable feed |
| Federal Register, EU Commission | regulatory primary sources | |
| BBC, CNBC, FT, Politico, Al Jazeera, DW, France 24, NPR, MarketWatch RSS | headlines and links | headline and link only; snippets used locally, never published |
| GDELT | discovery only | rate limited; Reuters and AP appear only through it |
| Reuters, Bloomberg, FT full text | not used | licensed; Reuters RSS is discontinued |
| SEC EDGAR | filings | needs a contact User-Agent; not configured, so figures came from search summaries of filings and are labelled |
| Guardian, Euronews, Les Echos, Commerce.gov | not used | refuse automated access; not worked around |

Recommended paid upgrade if this becomes more than a prototype: a licensed price vendor (also fixes redistribution) and a consensus-estimates feed (needed to measure "already priced in").

## 5. Not done, said plainly

- No Tier A model; no company forecast registered; no live track record.
- Surprise and priced-in are "not assessed" (no consensus or options data).
- No verified calendar of earnings dates; the UI points to official sources instead.
- Ray Dalio Big Cycle context is **not implemented**. It should be added only as a labelled context block on events where long-debt, internal-order or external-order variables are actually relevant.
- Exposure figures partly rest on search summaries of filings; `to_verify` items remain.
- Scenario text and company profiles are AI-assisted drafts awaiting human review.

## 6. Phase two: daily email (architecture only, nothing built)

A scheduled job (GitHub Action or local task) would read `coverage/stories.json`, select the top stories by importance for each subscriber's chosen companies, render an HTML and plain-text digest with the same headline, link, tier and "uncertain" labels as the site, and send through a transactional provider. Requirements before building: consent and unsubscribe handling, no portfolio data, the same disclaimer, and a review step because stories are machine-selected. Subscriber storage must live outside the public static data.

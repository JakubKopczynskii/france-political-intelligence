# Phase 2 audit and change record: NVDA, AAPL, MBG.DE

Date: 2026-12-20. Scope: the three-company study only. Baseline before this phase: 134 Python tests passing, `tsc` and
`next lint` clean, 16 verified events, 19 observations.

## 1. Audit of the previous implementation (findings)

| # | Finding | Consequence | Status now |
|---|---|---|---|
| 1 | Market regime used the same three US variables (10-year yield, VIX, S&P 500 year) for every company | A Mercedes precedent was matched on US conditions | Fixed: company-specific regime (`equity.regime_for`) |
| 2 | Counts, Bayesian updates and summaries used observations, so a three-company event counted three times | Sample size overstated | Fixed: independence clusters and effective N (`events_meta.py`) |
| 3 | Related announcements (the 2025 tariff steps) were treated as independent | Same | Fixed: cluster rule (same event, same group within 30 days, or any two events within 7 days) |
| 4 | Pooling across companies for any channel | An NVIDIA export rule was evidence for Mercedes | Fixed: pooling only for tariffs, US-China trade, China demand, rates (`POOLABLE_CHANNELS`) |
| 5 | S&P 500 and Nasdaq-100 contain NVDA and AAPL; DAX and the auto ETF contain MBG; one primary benchmark each | Own news effect understated; no robustness check | Partly fixed: contamination documented per benchmark; less-contaminated benchmarks added (equal-weight S&P 500 ETF `rsp` for NVDA/AAPL, already-present STOXX 600 for MBG); sensitivity reported. Constituent-weight (leave-one-out) adjustment is **not** done: historical index weights are not held. |
| 6 | Events carried a date and a three-way label only | No timestamps, no session logic | Partly fixed: `sessions.py` converts a documented timestamp to the first tradable session; **no event has a documented timestamp yet**, so every event still uses its label. The metadata states `timing_basis` (documented/assumed). |
| 7 | Windows only to +5 trading days | No longer-horizon or anticipation check | Fixed: `t10`, `t30`, pre-event `pre1`/`pre5` anticipation, window-sensitivity table |
| 8 | Backtests had no RMSE, Brier, log loss, calibration, market or volatility baselines, or breakdowns | Could not judge skill | Fixed: `forecast_validation.py` |
| 9 | No model-promotion rule | Nothing stopped a small-sample model being shown as validated | Fixed: explicit `PROMOTION` thresholds; no model qualifies |
| 10 | Analogue similarity used 4 generic dimensions; no sensitivity analysis | Opaque, same for every company | Fixed: `similarity.py` |
| 11 | No data-quality monitor; Yahoo is unofficial | Silent breakage | Fixed: `dataquality.py` reports gaps, jumps, stale series, currency and benchmark coverage. Adjusted-close **accuracy** remains unverified (no second source). |
| 12 | Known flaws not addressed: official notices outrank company-named stories; a local-model summary once added an unrelated sentence | Not in scope | Unchanged |

## 2. What changed

- **Events**: 27 new verified events (NVDA 9, AAPL 10, MBG.DE 8), each confirmed by at least two sources; 3 new channels
  (`china_manufacturing`, `semiconductor_shortage`, `product_cycle`). The original 16 are untouched. Structured metadata for all 43 is in
  `research/company_event_meta.yaml` (group, country, region, primary and secondary mechanism, magnitude with basis, geopolitical and
  political tags, timing basis, expectations, evidence quality A/B/C, why, afterwards). Unverified candidates (24) are in
  `research/company_event_candidates.yaml` and are used nowhere.
- **Independence** (`events_meta.py`): 43 events form 36 clusters. Tier, Bayes and bootstrap use clusters; the raw count is shown beside the
  effective count.
- **Similarity** (`similarity.py`): six dimensions (mechanism, exposure, macro, regime, political setting, magnitude) with company-specific
  weights and rationale, missing dimensions renormalised, supporting and contradicting evidence, three alternative weightings and rank
  changes. Quality classes strong / moderate / weak / insufficient are structural and heuristic, not statistically calibrated.
- **Event studies**: windows d0, t1, t2, t3, t5, t10, t30 and calendar windows; anticipation; company regime; benchmark policy.
- **Data**: `dataquality.py` -> `coverage/data_quality.json`; `docs/DATA_PROVIDER_ASSESSMENT.md` (nothing subscribed or integrated).
- **Big Cycle** (`bigcycle.py`, `research/bigcycle.yaml`): five dimensions, measured indicators from held series, a separate hand-written
  interpretation per company, no score; shown on a story only for the dimensions its channels link to.
- **Company drivers** (`research/company_fundamentals.yaml`): disclosed facts with sources and watch-lists. No fundamentals model.
- **Validation** (`forecast_validation.py`): strict chronological test, five forecasters, MAE, RMSE, volatility-scaled MAE, directional accuracy,
  Brier, log loss, calibration bands, 90% interval coverage, breakdowns by company, category, mechanism, horizon and model type.

## 3. Results (from the code as run on 2026-12-20)

| | NVDA | AAPL | MBG.DE |
|---|---|---|---|
| Unverified candidates | 9 | 7 | 8 |
| Verified events | 16 | 17 | 14 |
| With usable price data | 16 | 17 | 14 |
| Reference-class eligible (direction known, evidence A/B) | 14 | 16 | 12 |
| Independent clusters among eligible | 13 | 14 | 11 |

Totals: 47 observations, 43 events, 36 independent clusters. **The target of 20 verified events per company was not met** (NVDA 16, AAPL 17, MBG.DE 14).
Candidates were left out rather than guessed.

Walk-forward validation produced only 9 predictions (3 per horizon, from 3 clusters): far below the 30 predictions and 20 clusters the promotion
rule requires, so **no model is validated** and every output stays experimental. Nine predictions describe the test; they show no skill.

## 4. Limitations that remain

- No documented event timestamps, so session assignment is by label. A few labels are assumptions and flagged `assumed`.
- No consensus or options data: surprise is not measured, only qualitative expectation status.
- Benchmarks still contain the stocks; leave-one-out by weight is not done.
- Yahoo prices are unofficial and unverified against a second source; the Daimler Truck spin-off adjustment is unverified.
- The cluster rule is a conservative heuristic, not a statistical test. A 7-day chain can merge unrelated events (for example the 2025 tariff steps and export-control rules form one cluster).
- Direction for mixed events cannot join a directional class.
- Analogue weights are judgements, not fitted.
- Big Cycle: internal order is not measured at all; other dimensions have 2-4 indicators.

## 5. Recommended next phase

1. Obtain a licensed second price source and run the cross-check (see the provider assessment).
2. Add SEC filing timestamps (NVDA, AAPL) and Mercedes ad-hoc disclosure times to document event timestamps.
3. Grow to at least 20 verified events per company by verifying the candidates, prioritising mechanisms with few events.
4. Register company forecasts in the append-only registry only after a model passes the promotion rule.

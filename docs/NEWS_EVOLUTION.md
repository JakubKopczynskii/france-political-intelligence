# News Evolution: next-news probabilities and prediction accountability

Add-on to the three-company coverage (NVDA, AAPL, MBG.DE). Everything here is **experimental**. Nothing is validated, and no live performance exists yet.

## Architecture review (Phase A)
- Persistence is flat files: the static publish pipeline (`python -m meridian.publish`) writes JSON under `frontend/public/data/`; durable history lives in append-only hash-chained JSONL under `forecasts/`. The new ledger `forecasts/news_predictions.jsonl` follows the same pattern and reuses `registry.canonical`/`record_hash`. `scripts/check_registry.py` verifies it (hash, sequence, chain, unique ids, references, model config).
- Reused, not duplicated: the event catalogue and metadata (`events_meta`), independence clusters, event studies, Big Cycle context, story relevance and importance. New: `research/news_taxonomy.yaml` (14 categories, `taxonomy-v1`), `newsseq.py`, `newsclass.py`, `nextnews.py`, `ledger.py`, `outcomes.py`, `prediction_eval.py`.
- The France module and all existing outputs are unchanged. Stories gain `classification`, `available_at`, `next_news`.

## What is predicted
A **catalogued or reported development**, not the underlying event. The probability that the underlying event occurs is recorded as `not_estimated`. Market impact is a separate conditional model and is never multiplied into the occurrence probability. No price targets.

## Method (`nextnews-km-jeffreys-v1`)
1. Classify each story per company: mechanism, direction, taxonomy category, expected financial direction (separate from linguistic tone), magnitude, segments, horizon, conflicting effects, novelty (new/continuation/repeat), kind of statement. Market surprise and "already priced in" are `not_assessed` because no consensus data is held.
2. Triggers = earlier catalogued episodes of the same category, one per independence cluster, same company, or pooled across companies only for mechanisms judged comparable (tariffs, US-China trade, China demand, guidance).
3. P(follow-up category within 7/30/90/180 days) by Kaplan-Meier with censoring, Jeffreys smoothing, rounded to 5 points, clamped to 5-95%. Fewer than 5 independent triggers: **no estimate** ("insufficient evidence"). Grades: experimental 5-11, provisional 12+, never "validated". 24 hours is not offered (catalogue dates have one-day resolution).
4. A mutually exclusive scenario set (first catalogued development within 90 days, or none; sums to 100%) is stored separately from overlapping binary forecasts, which are never added together.
5. The unconditional rate is shown next to every forecast so the value of the trigger is visible.

## Accountability
- Every forecast is written to the ledger at creation with a deterministic id (`NP-` + hash of company, trigger, target, horizon, model version), so reruns add nothing. Records are never edited or deleted; updates, evaluations and reviews are new linked records with reason, actor and timestamp. The original probability is always kept.
- Statuses: `pending`, `occurred` (category match, official source or two publishers, different episode from the trigger), `partially_occurred` (mechanism matched, direction unknown), `inconclusive` (single publisher; flagged for review), `not_observed_by_expiry`, `cancelled_or_invalidated` (reviews only).
- Absence is not proof. `not_observed_by_expiry` is scored as a miss only if daily feed heartbeats cover at least 80% of the window and the category is one an official feed would carry. Otherwise it is listed, not scored.
- Evaluation errors cannot touch forecasts: evaluation only appends, and publish catches failures separately from generation.
- Model versions are registered with a config hash; changing the config under the same version is refused.

## Evaluation
`prediction_eval.py`: Brier, log loss, multiclass Brier/log loss, reliability bins, calibration error, cluster bootstrap intervals, breakdowns by company, horizon, category and model version; labels `insufficient_data` (<30 independent triggers), `provisional` (<100), `evaluated`.
The catalogue **backtest** is walk-forward (only events dated at or before each trigger; windows not fully observable are excluded, not counted as misses) and is labelled backtest, not live. Current result: 280 forecasts from only **5 independent trigger clusters**, so `insufficient_data`; the model's Brier score was slightly below the any-trigger baseline, but the constant-rate baseline (which uses the whole sample) was lower, and predictions averaged 7.7% against a 2.1% observed rate (overprediction). Treat this as a test of the machinery, not evidence of skill.

## Known limits
- The catalogue is a selection of notable verified events (43). "No catalogued follow-up" is not "nothing happened". Many triggers have too few precedents; NVDA export-control tightening has 4.
- Taxonomy rules and pooling choices are judgement. Classification is rule-based (`rules-v1`), not a trained model.
- Volume, consensus, options, and scheduled catalysts are not collected.
- Outcome matching is deterministic and conservative; real matching needs manual review through `add_review`.
- Live track record starts empty; only forecasts created after the first publish exist.

## Not implemented
24-hour forecasts, time-to-event survival evaluation on live data (needs matured forecasts), trained or complex models, a review UI, reactions at 365 trading days in the conditional impact (uses d1 and c30).
